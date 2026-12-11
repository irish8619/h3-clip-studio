"""One native Geiru shot per invocation; the desktop UI owns no render state."""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

from geiru_models import (DEFAULT_MODEL, FAST_H3_OMNI_CHECKPOINT, HER_LORA, HER_LORA_STRENGTH,
                          HER_MODEL, HER_TRIGGER, MODEL_LABELS, W6A8_MODEL, W6A8_CHECKPOINT, resolve_model)
from geiru_production import apply_engine_env_defaults, load_production_defaults

STUDIO = Path(__file__).resolve().parent
OUTPUT = STUDIO / "clips"
INPUT = STUDIO / "input"
SESSION = STUDIO / "session"
BASE_URL = "http://127.0.0.1:8206"
W6A8_LAB = STUDIO.parent / "Geiru W6A8 Lab"
W6A8_PORT = 8227
W6A8_URL = f"http://127.0.0.1:{W6A8_PORT}"
FRAME_CHOICES = (141, 192, 243, 277, 294, 345)
# One clip is retried in place. The next clip starts only after this one has saved.
SHOT_ATTEMPTS = 10
SHOT_RETRY_SECONDS = 20
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))
# Apply config/production_defaults.json into GEIRU_* env when unset (env wins).
_PRODUCTION_APPLIED = apply_engine_env_defaults()


def status(message: str) -> None:
    print("STATUS " + message.replace("\n", " "), flush=True)


def api(path: str, data=None, *, base=BASE_URL, timeout=10):
    body = None if data is None else json.dumps(data).encode("utf-8")
    request = urllib.request.Request(base + path, data=body,
                                     headers={"Content-Type": "application/json"})
    with LOCAL.open(request, timeout=timeout) as response:
        body = response.read()
        return json.loads(body) if body else {}


def api_if_ready(path: str, *, base=BASE_URL, timeout=10):
    """None when the renderer is busy. A stopped server still raises."""
    try:
        return api(path, base=base, timeout=timeout)
    except TimeoutError:
        return None
    except urllib.error.URLError as error:
        if isinstance(getattr(error, "reason", None), TimeoutError):
            return None
        raise


def _arg_path(argv, flag):
    try:
        return Path(argv[argv.index(flag) + 1]).resolve()
    except (ValueError, IndexError, TypeError):
        return None


def check_server(stats, base=BASE_URL):
    argv = stats.get("system", {}).get("argv", [])
    user = SESSION / "w6a8-server" / "user" if base == W6A8_URL else STUDIO / "user"
    if (_arg_path(argv, "--user-directory") != user.resolve()
            or _arg_path(argv, "--input-directory") != INPUT.resolve()
            or _arg_path(argv, "--output-directory") != OUTPUT.resolve()
            or (base == W6A8_URL and Path(argv[0]).resolve() != (W6A8_LAB / "ComfyUI" / "main.py").resolve())
            or "--cpu" in argv):
        raise RuntimeError(f"{base} belongs to a different server; check it before rendering.")


def start_w6a8_server(log):
    config = json.loads((W6A8_LAB / "launch_config.json").read_text(encoding="utf-8-sig"))
    args = list(config["args"])
    private = SESSION / "w6a8-server"
    for directory in (private / "user", private / "temp"):
        directory.mkdir(parents=True, exist_ok=True)
    for option, value in (("--port", W6A8_PORT), ("--user-directory", private / "user"),
                          ("--temp-directory", private / "temp"), ("--input-directory", INPUT),
                          ("--output-directory", OUTPUT)):
        args[args.index(option) + 1] = str(value)
    # Windows error 1450 kills a long chain while reading the 27GB text encoder
    # through a locked host buffer. A normal read survives that, and sampling is unchanged.
    if "--disable-pinned-memory" not in args:
        args.append("--disable-pinned-memory")
    # VHS strict paths resolve against cwd. The app's saved media lives under STUDIO.
    return subprocess.Popen([config["python"], *args], cwd=STUDIO, env={**os.environ, **config["env"]},
                            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def ensure_server(base=BASE_URL):
    try:
        stats = api("/system_stats", base=base, timeout=3)
    except urllib.error.URLError as error:
        reason = error.reason
        if not (isinstance(reason, ConnectionRefusedError)
                or getattr(reason, "winerror", None) == 10061):
            raise RuntimeError(f"Cannot contact {base}: {reason}") from error
        status("Starting H3 Clip Studio in the background")
        log_path = SESSION / ("w6a8-server.log" if base == W6A8_URL else "desktop-server.log")
        process = None
        with log_path.open("ab") as log:
            if base == W6A8_URL:
                process = start_w6a8_server(log)
            else:
                subprocess.Popen(
                    f'cmd.exe /d /s /c ""{STUDIO / "Start H3 Clip Studio.cmd"}" headless"',
                    cwd=STUDIO, stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
        deadline = time.monotonic() + 180
        while True:
            try:
                stats = api("/system_stats", base=base, timeout=3)
                break
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                if time.monotonic() > deadline or (process is not None and process.poll() is not None):
                    raise RuntimeError(f"Server did not start. See {log_path}") from None
                time.sleep(2)
    check_server(stats, base)


def queue_idle(base=BASE_URL):
    queue = api("/queue", base=base)
    return not queue.get("queue_running") and not queue.get("queue_pending")


def wait_for_gpu(port=8206):
    # Use the installed engines' queue-aware policy for this shared GPU.
    sys.path.insert(0, str(STUDIO.parent / "Photo Video Tools"))
    from photo_video_chain import wait_for_gpu as shared_wait_for_gpu
    original = sys.stdout

    class StatusStream:
        def write(self, text):
            return original.write(("STATUS " if text.strip() else "") + text)

        def flush(self):
            original.flush()

    with contextlib.redirect_stdout(StatusStream()):
        shared_wait_for_gpu(port)


def _relative(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise ValueError(f"Managed path must be under {root}: {path}") from None


def _reference_file(path, suffix: str) -> Path:
    path = Path(path).resolve()
    _relative(path, INPUT)
    if not path.is_file() or path.suffix.lower() != suffix:
        raise ValueError(f"A managed {suffix} reference is missing or not normalized: {path}")
    return path


def _wire_references(graph, take, frames):
    """Keep native conditioning and the IDE's preview labels in exactly the same order."""
    selection = getattr(take, "references", None)
    pictures = tuple(selection.pictures) if selection else ()
    videos = tuple(selection.videos) if selection else ()
    silent = getattr(take, "audio_mode", None) == "silent"
    audios = tuple(selection.audios) if selection and not silent else ()
    if len(pictures) > 8 or len(videos) > 3 or len(audios) > 3:
        raise ValueError("H3 supports eight extra pictures, three videos and three audio references.")
    native = graph["27"]["inputs"]
    for name in list(native):
        if name.startswith(("ref_images.", "ref_videos.", "ref_video_audios.", "ref_audios.")):
            del native[name]
    native["ref_images.ref_image_0"] = ["65", 0]
    previews = graph["78"]["inputs"] = {"pictures.<Picture 1>": ["65", 0]}
    graph["77"]["inputs"]["references"] = ["78", 0]

    def add(node_id, kind, inputs):
        if node_id in graph:
            raise ValueError(f"Saved workflow already uses reserved reference node {node_id}.")
        graph[node_id] = {"class_type": kind, "inputs": inputs}
        return [node_id, 0]

    for index, path in enumerate(pictures, 1):
        path = _reference_file(path, ".png")
        link = add(f"ref_picture_{index + 1}", "LoadImage", {"image": _relative(path, INPUT)})
        native[f"ref_images.ref_image_{index}"] = link
        previews[f"pictures.<Picture {index + 1}>"] = link

    # Decode only the portion H3 can condition on, at its native 24 fps. The
    # eager audio loader deliberately avoids VHS's lazy Mapping AUDIO output.
    frame_cap = max(5, min(int(frames), 360))
    audio_number = 0
    for index, reference in enumerate(videos):
        path = _reference_file(reference.path, ".mp4")
        link = add(f"ref_video_{index + 1}", "VHS_LoadVideoFFmpegPath", {
            "video": str(path), "force_rate": 24, "custom_width": 0,
            "custom_height": 0, "frame_load_cap": frame_cap, "start_time": 0.0,
        })
        native[f"ref_videos.ref_video_{index}"] = link
        previews[f"videos.<Video {index + 1}>"] = link
        if reference.soundtrack and not silent:
            audio_link = add(f"ref_video_audio_{index + 1}", "VHS_LoadAudio", {
                "audio_file": str(path), "seek_seconds": 0.0, "duration": frame_cap / 24.0,
            })
            native[f"ref_video_audios.ref_video_audio_{index}"] = audio_link
            audio_number += 1
            previews[f"audios.<Audio {audio_number}>"] = audio_link
    for index, path in enumerate(audios):
        path = _reference_file(path, ".wav")
        link = add(f"ref_audio_{index + 1}", "VHS_LoadAudio", {
            "audio_file": str(path), "seek_seconds": 0.0, "duration": 15.0,
        })
        native[f"ref_audios.ref_audio_{index}"] = link
        audio_number += 1
        previews[f"audios.<Audio {audio_number}>"] = link


def _wire_opening_guide(graph, take):
    if (int(take.shot_number) != 1 or getattr(take, "parent", None) is not None
            or not getattr(take, "anchor_opening", True)):
        return
    guider = graph.get("14", {})
    if (guider.get("class_type") != "BasicGuider"
            or guider.get("inputs", {}).get("conditioning") != ["27", 0]):
        raise ValueError("Saved Geiru workflow changed at the opening guide's conditioning path.")
    for node_id in ("opening_fit", "opening_guide"):
        if node_id in graph:
            raise ValueError(f"Saved workflow already uses reserved opening-guide node {node_id}.")
    native = graph["27"]["inputs"]
    # Match the native canvas exactly before AddGuide's internal center resize,
    # keeping the whole uploaded scene instead of cropping it to the canvas.
    graph["opening_fit"] = {"class_type": "ResizeAndPadImage", "inputs": {
        "image": ["65", 0], "target_width": native["width"],
        "target_height": native["height"], "padding_color": "black", "interpolation": "lanczos",
    }}
    graph["opening_guide"] = {"class_type": "MiniMaxH3AddGuide", "inputs": {
        "positive": ["27", 0], "latent": ["27", 1], "vae": native["vae"],
        "image": ["opening_fit", 0], "frame_idx": 0,
    }}
    guider["inputs"]["conditioning"] = ["opening_guide", 0]


# Sparse attention on the W6A8 model. On the 9 Dec bedroom test shot it gave the
# same speech and picture as normal attention in about a third less time
# (467.6 s against 709.7 s). False puts W6A8 back on normal attention.
W6A8_SPARSE = True
# 0.0 = VSA across the whole schedule (default). 0.25 = keep dense for the first
# quarter of steps (protects airlock + mouth shapes), then VSA 10% afterward.
# Override per process with GEIRU_SPARSE_START=0.25 for A/B tests.
# Production GEIRU_* env was applied at import from config/production_defaults.json.
W6A8_SPARSE_START_PERCENT = float((os.environ.get("GEIRU_SPARSE_START") or "0").strip() or 0)
ATTENTION_LOADED = "unset"


def _wire_sparse(graph):
    """Put ComfyUI's sparse attention on the model line the sampler reads."""
    if "omni_vsa" in graph:
        raise ValueError("Saved workflow already uses reserved model node omni_vsa.")
    for node_id in ("17", "99"):
        if graph[node_id]["inputs"].get("model") != ["92:83", 0]:
            raise ValueError(f"Saved Geiru workflow changed at node {node_id}'s model input.")
    start = max(0.0, min(0.95, float(W6A8_SPARSE_START_PERCENT)))
    # Follow Comfy-Org's OmniRef template: VSA 10%. Default start_percent 0 keeps
    # sparse across the full schedule. A positive start (e.g. 0.25) leaves early
    # steps dense to protect airlock frames and dialogue mouth shapes.
    graph["omni_vsa"] = {"class_type": "BlockSparseAttention", "inputs": {
        "model": ["92:83", 0], "selection": "vsa", "selection.keep_percent": 10.0,
        "start_percent": start, "end_percent": 1.0, "dense_blocks": "",
        "min_tokens": 12288, "extra_tokens": 0,
        "sink_conditioning": "exact_kv_and_rows", "verbose": False,
    }}
    graph["17"]["inputs"]["model"] = ["omni_vsa", 0]
    graph["99"]["inputs"]["model"] = ["omni_vsa", 0]


def _extra_lora_specs() -> list[dict]:
    raw = (os.environ.get("GEIRU_EXTRA_LORAS") or "").strip()
    if raw:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as error:
            raise ValueError(f"GEIRU_EXTRA_LORAS must be JSON: {error}") from error
        if not isinstance(payload, list):
            raise ValueError("GEIRU_EXTRA_LORAS must be a JSON list of {name, strength}.")
        return [
            {"name": str(item["name"]).strip(), "strength": float(item.get("strength", 1.0))}
            for item in payload
            if isinstance(item, dict) and str(item.get("name") or "").strip()
        ]
    single = (os.environ.get("GEIRU_EXTRA_LORA") or "").strip()
    if not single:
        return []
    strength = float((os.environ.get("GEIRU_EXTRA_LORA_STRENGTH") or "0.5").strip() or 0.5)
    return [{"name": single, "strength": strength}]


def _wire_extra_loras(graph) -> None:
    """Chain LoraLoaderModelOnly nodes between UNET and ModelAttentionBackend."""
    specs = _extra_lora_specs()
    if not specs:
        return
    attention = graph["92:79"]["inputs"]
    if attention.get("model") != ["92:84", 0]:
        raise ValueError("The saved Geiru model path changed; check the extra LoRA connection.")
    for key in list(graph):
        if key == "extra_lora" or key.startswith("extra_lora_"):
            raise ValueError("The saved Geiru model path changed; check the extra LoRA connection.")
    previous = ["92:84", 0]
    for index, spec in enumerate(specs):
        node_id = "extra_lora" if index == 0 and len(specs) == 1 else f"extra_lora_{index}"
        graph[node_id] = {"class_type": "LoraLoaderModelOnly", "inputs": {
            "model": previous, "lora_name": spec["name"], "strength_model": spec["strength"]}}
        previous = [node_id, 0]
        status(f"LoRA loaded: {spec['name']} @ {spec['strength']}")
    attention["model"] = previous


def _wire_attention_backend(graph) -> None:
    """Prefer SageAttention when requested; fall back to Comfy Kitchen / workflow default."""
    global ATTENTION_LOADED
    raw = (os.environ.get("GEIRU_ATTENTION_BACKEND") or "").strip()
    try:
        prefs = json.loads(raw) if raw.startswith("[") else ([raw] if raw else [])
    except json.JSONDecodeError:
        prefs = [raw] if raw else []
    if not prefs:
        prefs = ["comfy kitchen attention"]
    current = graph["92:79"]["inputs"].get("attention") or "comfy kitchen attention"
    # Probe installed attention names from the live W6A8 (or studio) Comfy object_info when possible.
    available = {current}
    for base in (W6A8_URL, BASE_URL):
        try:
            info = api_if_ready("/object_info/ModelAttentionBackend", base=base, timeout=3) or {}
            node = info.get("ModelAttentionBackend") or next(iter(info.values()), {})
            choices = (((node.get("input") or {}).get("required") or {}).get("attention") or [None])[0]
            if isinstance(choices, list):
                available.update(str(item) for item in choices)
            break
        except Exception:  # noqa: BLE001
            continue
    chosen = current
    for name in prefs:
        # Case-insensitive match against available backends.
        match = next((item for item in available if item.lower() == name.lower()), None)
        if match is None and "sage" in name.lower():
            match = next((item for item in available if "sage" in item.lower()), None)
        if match is not None:
            chosen = match
            break
        if "sage" in name.lower():
            status(f"SageAttention requested but not in ModelAttentionBackend choices; trying next ({sorted(available)})")
    graph["92:79"]["inputs"]["attention"] = chosen
    ATTENTION_LOADED = chosen
    status(f"Attention backend: {chosen}")


def _wire_model(graph, model):
    if model == DEFAULT_MODEL:
        return
    expected = {"92:84": "UNETLoader", "92:79": "ModelAttentionBackend",
                "92:80": "MiniMaxH3SigmaShift", "92:83": "MiniMaxChunkFeedForward",
                "16": "KSamplerSelect", "17": "BasicScheduler", "14": "BasicGuider",
                "99": "H3ClownContextNoise", "101": "GeiruKeystoneAttention"}
    for node_id, kind in expected.items():
        if graph.get(node_id, {}).get("class_type") != kind:
            raise ValueError(f"Saved Geiru workflow changed at node {node_id}; expected {kind}.")
    if model == W6A8_MODEL:
        graph["92:84"]["inputs"]["unet_name"] = W6A8_CHECKPOINT
        _wire_attention_backend(graph)
        # Optional polish LoRAs on the model path before attention.
        # GEIRU_EXTRA_LORAS='[{"name":"...","strength":0.8},{"name":"...","strength":0.5}]'
        # Legacy: GEIRU_EXTRA_LORA + GEIRU_EXTRA_LORA_STRENGTH (single LoRA).
        _wire_extra_loras(graph)
        steps = (os.environ.get("GEIRU_TURBO_STEPS") or "").strip()
        if steps.isdigit():
            graph["17"]["inputs"]["steps"] = int(steps)
        if W6A8_SPARSE:
            # Keystone Attention (101) stays on: it keeps its own lighting blocks
            # on normal attention, so the chain's brightness protection is kept.
            _wire_sparse(graph)
        return
    if model == HER_MODEL:
        attention = graph["92:79"]["inputs"]
        if attention.get("model") != ["92:84", 0] or "her_identity_lora" in graph:
            raise ValueError("The saved Geiru model path changed; check the identity LoRA connection.")
        graph["her_identity_lora"] = {"class_type": "LoraLoaderModelOnly", "inputs": {
            "model": ["92:84", 0], "lora_name": HER_LORA, "strength_model": HER_LORA_STRENGTH}}
        attention["model"] = ["her_identity_lora", 0]
        return
    # FastVideo's Comfy-native QAD export, not its FastVideo-runtime weights.
    graph["92:84"]["inputs"].update(unet_name=FAST_H3_OMNI_CHECKPOINT, weight_dtype="default")
    graph["16"]["inputs"]["sampler_name"] = "euler"
    graph["17"]["inputs"].update(scheduler="simple", steps=8, denoise=1)
    graph["92:80"]["inputs"].update(shift_video=12, shift_audio=3)
    _wire_sparse(graph)
    # BasicGuider supplies guidance 1. Geiru's optional balancing explicitly
    # forces selected blocks dense, overriding VSA's learned coarse branch;
    # disable only that balancing, retaining context noise and keystone masks.
    graph["101"]["inputs"]["enabled"] = False


def build_graph(take, frames: int, prompt: str, seed: int):
    """Patch only user inputs and native chain paths; preserve tested adaptive settings."""
    graph = json.loads((SESSION / "geiru-desktop-api.json").read_text(encoding="utf-8-sig"))
    expected = {"13": "RandomNoise", "27": "MiniMaxH3ReferenceToVideo", "65": "LoadImage",
                "77": "H3PromptIDE", "78": "H3PromptReferenceInputs",
                "93": "H3ClownContextExperimental", "94": "GeiruLoadLatent",
                "95": "GeiruSaveLatent", "97": "GeiruH3ContextTrimExperimental",
                "98": "H3ClownShotCounter", "100": "H3ClownKeyframe", "102": "VHS_VideoCombine",
                "107": "INTConstant"}
    for node_id, kind in expected.items():
        if graph.get(node_id, {}).get("class_type") != kind:
            raise ValueError(f"Saved Geiru workflow changed at node {node_id}; expected {kind}.")
    model = resolve_model(getattr(take, "model", DEFAULT_MODEL))
    _wire_model(graph, model)
    shot = int(take.shot_number)
    if shot < 1 or shot > 9999:
        raise ValueError("Geiru supports shot numbers 1 through 9999.")
    latent_folder = _relative(Path(take.latent_dir), OUTPUT)
    folder = _relative(Path(take.folder), OUTPUT)
    graph["65"]["inputs"]["image"] = _relative(Path(take.reference), INPUT)
    if model == HER_MODEL and HER_TRIGGER not in prompt.casefold():
        # Put the learned phrase next to the action, just as in the training captions.
        # Native templates without a shot marker can carry the identity in their own section.
        shot_marker = re.search(r"(?im)^[ \t]*\[shot 1\][ \t]*", prompt)
        subject_heading = re.search(r"(?im)^[ \t]*subject_definitions:[ \t]*", prompt)
        if shot_marker:
            prompt = prompt[:shot_marker.end()] + HER_TRIGGER + ". " + prompt[shot_marker.end():]
        elif subject_heading:
            prompt = prompt[:subject_heading.end()] + "\n" + HER_TRIGGER + "." + prompt[subject_heading.end():]
        else:
            prompt = HER_TRIGGER + ". " + prompt
    graph["77"]["inputs"]["prompt"] = prompt
    _wire_references(graph, take, frames)
    _wire_opening_guide(graph, take)
    graph["13"]["inputs"]["noise_seed"] = seed
    graph["107"]["inputs"]["value"] = frames
    graph["94"]["inputs"].update(latent_path=latent_folder, clip_index=shot - 1, folder="output")
    graph["95"]["inputs"].update(filename_prefix=f"{latent_folder}/clip", clip_index=shot)
    graph["98"]["inputs"].update(latent_prefix=f"{latent_folder}/clip",
                                   shot_counter="follow motion context", use_classic_counter=True)
    graph["100"]["inputs"]["latent_folder"] = latent_folder
    # Every app take reserves the native 17-frame tail for a future continuation.
    graph["97"]["inputs"].update(overlap_frames=39, drop_last=17, last_shot=99999)
    if take.prior_full_tail:
        # Native clips are 17*k+5 frames; both 39 and 22 align to this grid.
        # Hold the displayed final22 instead of final39 minus its last17.
        graph["93"]["inputs"].update(head_frames=22, drop_last=0, drop_first=0)
    else:
        graph["93"]["inputs"].update(head_frames=39, drop_last=17, drop_first=0)
    mode = getattr(take, "audio_mode", None) or ("reduce_voices" if getattr(take, "reduce_voices", False) else "generated")
    if shot > 1 and (mode != "generated" or getattr(take, "prior_audio_mode", None) in ("silent", "reduce_voices")):
        # Regenerate sound for quiet modes instead of carrying possible speech
        # from the saved joint latent into the next shot.
        graph["93"]["inputs"]["hold_audio"] = False
    if mode == "silent":
        # H3 still samples and saves its native joint AV latent for subsequent
        # shots. Decoding, trimming and muxing the unused sound are unnecessary.
        graph["27"]["inputs"].pop("audio_vae", None)  # Optional encoder for audio references.
        graph.pop("50", None)
        graph["97"]["inputs"].pop("audio", None)
        graph["102"]["inputs"].pop("audio", None)
    graph["102"]["inputs"]["filename_prefix"] = f"{folder}/handoff/clip"
    # The browser-only chain control is not an instruction to enqueue extra shots.
    graph.pop("96", None)
    return graph


def _output_path(item):
    if item.get("type", "output") != "output":
        raise RuntimeError("Server returned an unexpected non-output render file.")
    candidate = OUTPUT / item.get("subfolder", "") / item["filename"]
    _relative(candidate, OUTPUT)
    return candidate.resolve()


def _find_output(history, node, extension):
    output = history.get("outputs", {}).get(node, {})
    for items in output.values():
        if isinstance(items, list):
            for item in reversed(items):
                if isinstance(item, dict) and str(item.get("filename", "")).lower().endswith(extension):
                    path = _output_path(item)
                    if path.is_file():
                        return path
    raise RuntimeError(f"Render completed but node {node} did not save its {extension} output.")


async def submit_and_wait(graph, base=BASE_URL):
    import aiohttp  # Shipped with the ComfyUI runtime; no websocket add-on is needed.
    client_id = str(uuid.uuid4())
    silent = "audio" not in graph.get("102", {}).get("inputs", {})
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(base.replace("http:", "ws:") + "/ws?clientId=" + client_id) as ws:
            # Queue only after the event stream is connected, so no progress is lost.
            answer = api("/prompt", {"prompt": graph, "client_id": client_id,
                "extra_data": {"extra_pnginfo": {"workflow": {"extra": {
                    "VHS_MetadataImage": False, "VHS_KeepIntermediate": False}}}}}, base=base)
            if answer.get("node_errors") or not answer.get("prompt_id"):
                raise RuntimeError("Workflow rejected: " + json.dumps(answer, ensure_ascii=False))
            prompt_id = answer["prompt_id"]
            status("Preparing reference, text encoding and native motion context")
            last_poll = 0.0
            last_node = None
            missing_since = None
            last_queue_check = 0.0
            last_wait_note = 0.0
            while True:
                try:
                    message = await ws.receive(timeout=2)
                    if message.type == aiohttp.WSMsgType.TEXT:
                        event = json.loads(message.data)
                        data = event.get("data", {})
                        if data.get("prompt_id") not in (None, prompt_id):
                            continue
                        if (event.get("type") == "progress" and str(data.get("node")) == "8"
                                and data.get("max") == 8):
                            print(f"PROGRESS {data['value']}/{data['max']}", flush=True)
                        elif event.get("type") == "executing":
                            node = data.get("node")
                            if node != last_node:
                                if node == "8":
                                    status("Generating picture (8 sampling steps)" if silent else
                                           "Generating picture and sound (8 sampling steps)")
                                elif node in ("49", "50"):
                                    status("Decoding picture" if silent else "Decoding picture and sound")
                                elif node == "102":
                                    status("Saving the video and continuation state")
                                last_node = node
                        elif event.get("type") in ("execution_error", "execution_interrupted"):
                            raise RuntimeError(data.get("exception_message", "Render was interrupted."))
                    elif message.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        # History remains authoritative after an event-stream disconnect.
                        await asyncio.sleep(2)
                except asyncio.TimeoutError:
                    pass
                if time.monotonic() - last_poll >= 2:
                    last_poll = time.monotonic()
                    # Text encoding and sampling block the server. A slow reply is not a failed shot.
                    payload = api_if_ready(f"/history/{prompt_id}", base=base)
                    if payload is None:
                        if time.monotonic() - last_wait_note >= 30:
                            status("The renderer is still working")
                            last_wait_note = time.monotonic()
                        continue
                    history = payload.get(prompt_id)
                    if history:
                        state = history.get("status", {})
                        if state.get("status_str") == "error":
                            errors = [data.get("exception_message", kind) for kind, data in state.get("messages", [])
                                      if kind in ("execution_error", "execution_interrupted")]
                            raise RuntimeError("Geiru render stopped. " + " ".join(errors))
                        if state.get("completed"):
                            return history
                    if not history and last_poll - last_queue_check >= 10:
                        last_queue_check = last_poll
                        queued = api_if_ready("/queue", base=base)
                        if queued is None:
                            continue
                        active = queued.get("queue_running", []) + queued.get("queue_pending", [])
                        if any(row[1] == prompt_id for row in active):
                            missing_since = None
                        elif missing_since is None:
                            missing_since = last_poll
                        elif last_poll - missing_since >= 12:
                            raise RuntimeError("The Geiru job left the queue without a completed render. The previous timeline is available.")


def native_prompt(text, references=None, *, shot_number=1, anchor_opening=True, reduce_voices=False, audio_mode=None):
    from geiru_project import resolve_audio_mode
    mode = resolve_audio_mode(audio_mode, reduce_voices)
    quiet = mode != "generated"
    subject = getattr(references, "subject", "auto")
    # Planner-only, per-shot opt-in. Ordinary prompt wording never changes the
    # selected cast, and the marker does not carry into a continuation shot.
    first_line, _, description = text.partition("\n")
    supporting_exit = (subject in ("me", "her")
                       and first_line.removesuffix("\r") == "shot_cast: supporting_person_exits")
    if supporting_exit:
        text = description
    if not text.strip():
        raise ValueError("Enter a prompt before rendering.")
    solo_selection = ("Keep the selected person present throughout: " if supporting_exit
                      else "Show exactly one person: ")
    instructions = {
        "auto": "Follow the requested subjects and identities using <Picture 1> and the description.",
        "me": solo_selection + 'the person the user identifies as "me". Use the solo portrait identified in the prompt, or <Picture 1> as the identity reference by default. Keep that person recognizable throughout.',
        "her": solo_selection + 'the person the user identifies as "her". Use the solo portrait identified in the prompt, or <Picture 1> as the identity reference by default. Keep that person recognizable throughout.',
        "both": "Show exactly two people: the two people from <Picture 1>. Keep their identities distinct and recognizable throughout.",
    }
    if subject not in instructions:
        raise ValueError("Subject must be auto, me, her or both.")
    identity = instructions[subject]
    roles = getattr(references, "picture_roles", ())
    if any(roles):
        # Picture ordinals must match _wire_references, including unlabelled extras.
        bindings = [f'"{person}" = ' + ", ".join(f"<Picture {index}>"
                    for index, role in enumerate(roles, 2) if role == person)
                    for person in ("me", "her") if person in roles]
        if subject == "auto":
            identity = "Follow the requested subjects and identities in the description."
        elif subject in ("me", "her"):
            identity = (solo_selection + f'the person the user identifies as "{subject}". '
                        "Keep that person recognizable throughout.")
        else:
            identity = ('Show exactly two people, "me" and "her". Keep their identities distinct '
                        "and recognizable throughout; do not blend or swap their faces.")
        identity += (" Use these identity references for the named people: " + "; ".join(bindings) + ". "
                     "Each named person's portraits show different views of that same face. "
                     "Keep that person's facial proportions, nose, eyes and jawline consistent as they move.")
    if shot_number > 1:
        scene = ("Begin from the previous clip's final scene, with the people who are still visible "
                 "in their current positions. Use the portraits for facial likeness as the action continues.")
    elif anchor_opening:
        scene = "Use <Picture 1> for the starting scene and composition. Begin in the photographed pose."
    else:
        scene = ("Use <Picture 1> as an appearance reference. Establish the setting, pose and framing "
                 "from the shot description.")
    if supporting_exit:
        identity += (" For this shot only, allow one additional supporting person solely for the departure "
                     "explicitly requested in the description. Keep the two identities distinct. "
                     "After the supporting person exits, show only the selected person; "
                     "do not bring the supporting person back.")
    shot_scope = ("Follow the actions in the order described. Keep the established cast, props and framing "
                  "unless the shot calls for a change. Once the action finishes, hold its end state.")
    quiet_cue = ("Throughout the shot, each visible person keeps their lips gently together and their jaw still. "
                 "They express themselves through their eyes, cheeks and gestures as they carry out the action.")
    if re.search(r"(?m)^\s*(?:style_definitions|subject_definitions|summary|retention_analysis|detailed_description|overall_soundscape|non_diegetic_music):", text):
        if quiet:
            # Keep the direction inside the visual action, after any native shot marker.
            heading = re.search(r"(?m)^[ \t]*detailed_description:", text)
            if heading:
                boundary = re.search(r"(?m)^[ \t]*(?:style_definitions|subject_definitions|summary|retention_analysis|overall_soundscape|non_diegetic_music):", text[heading.end():])
                end = heading.end() + boundary.start() if boundary else len(text)
                text = text[:end].rstrip() + "\n" + quiet_cue + ("\n\n" + text[end:] if boundary else "")
            else:
                audio = re.search(r"(?m)^[ \t]*(?:overall_soundscape|non_diegetic_music):", text)
                end = audio.start() if audio else len(text)
                text = (text[:end].rstrip() + "\n\ndetailed_description:\n[Shot 1] " + quiet_cue
                        + ("\n\n" + text[end:] if audio else ""))
        if subject == "auto" and not any(roles):
            return text
        identity += " " + scene + " " + shot_scope
        # Insert the selection into the native section without rewriting or
        # deleting any user-authored paragraph, including full structured prompts.
        heading = re.search(r"(?m)^[ \t]*subject_definitions:[ \t]*", text)
        if heading:
            return text[:heading.end()] + "\nSubject selection: " + identity + "\n" + text[heading.end():]
        return "subject_definitions:\nSubject selection: " + identity + "\n\n" + text
    directive = ("[keyframe completion + reference generation]" if shot_number == 1 and anchor_opening
                 else "[reference generation]")
    # H3 expects every reference label used in the shot to be defined and to carry a
    # retention marker. A voice sample named only inside the shot text has neither.
    audio_labels = [] if quiet else sorted(set(re.findall(r"<Audio \d+>", text)), key=lambda label: int(label[7:-1]))
    if audio_labels and shot_number == 1 and anchor_opening:
        directive = "[keyframe completion + reference generation + audio reference]"
    description = text if "[Shot 1]" in text else "[Shot 1] " + text
    portrait_labels = [f"<Picture {index}>" for index, role in enumerate(roles, 2) if role]
    definitions = ["<Picture 1> is the original scene photograph." if anchor_opening and shot_number == 1
                   else "<Picture 1> is the project's original visual reference."]
    definitions.extend(f'<Picture {index}> is a face portrait of the person labelled "{role}".'
                       for index, role in enumerate(roles, 2) if role)
    definitions.extend(f"{label} is a voice sample that sets the speaker's vocal timbre." for label in audio_labels)
    retention = "Preserve each visible person's own facial features across changes of angle and expression. "
    if shot_number > 1:
        retention += "Carry forward the previous shot's wardrobe and setting unless the description changes them. Use <Picture 1> for appearance."
    elif anchor_opening:
        retention += "Keep the appearance and setting from <Picture 1> except for changes requested in the shot."
    else:
        retention += "Use <Picture 1> for appearance and follow the shot description for wardrobe and setting."
    if portrait_labels:
        retention += " Use the assigned faces in " + ", ".join(portrait_labels) + "."
    retention += " " + shot_scope
    retention += "".join(f"\n{label}: reference - its vocal timbre guides the delivery." for label in audio_labels)
    return (
        "subject_definitions:\n" + "\n".join(definitions) + "\n" + identity + "\n\n"
        "summary:\n" + directive + "\n" + scene + "\n\n"
        "retention_analysis:\n" + retention + "\n\n"
        "detailed_description:\nNatural, coherent live-action footage.\n" +
        description + ("\n" + quiet_cue if quiet else "") + "\n\n"
        "overall_soundscape:\n" +
        ("N/A\n\n" if mode == "silent" else
         "Keep the requested natural background sounds; spoken words stay out of this field.\n\n" if quiet else
         # H3: soundscape is ambient/SFX only. Ban-lists ("do not say…") pull in unwanted speech.
         "Only non-speech sounds from the scene: quiet room tone, breath, fabric, and movement.\n\n"
         if "<d>" not in text else
         "The spoken audio is only the exact tagged dialogue line in the shot, said once. "
         "After that line, the clip continues with quiet room tone, soft breath, fabric, and movement. "
         "Audio references supply timbre only.\n\n") +
        "non_diegetic_music:\n" + (
            "N/A" if mode == "silent" else
            "Soft slow instrumental score with no vocals, quieter than speech."
            if ("instrumental" in text.lower() and "<d>" in text) else
            "Use music only when requested in the shot description."
        )
    )


def _shot_was_stopped(error):
    return "interrupted" in str(error).lower()


def _client_lost_shot(error):
    text = str(error).lower()
    return "timed out" in text or "left the queue" in text


def _load_failure(error):
    text = str(error).lower()
    return "hostbuffer" in text or "1450" in text or "read_file_slice" in text


def _same_shot_files(take):
    """Files for this take only. A saved file means this clip finished; it is not the next clip."""
    folder = Path(take.folder)
    videos = [path for path in (folder / "handoff").glob("*.mp4")
              if path.is_file() and path.stat().st_size > 0]
    videos.sort(key=lambda path: path.stat().st_mtime)
    latent = Path(take.latent_dir) / f"clip_{int(take.shot_number):05d}.safetensors"
    if videos and latent.is_file() and latent.stat().st_size > 0:
        return videos[-1], latent
    return None


def _renderer_is_down(error):
    reason = getattr(error, "reason", error)
    return isinstance(reason, ConnectionRefusedError) or getattr(reason, "winerror", None) == 10061


def _wait_until_idle(base, seconds):
    """True when this renderer is free or already stopped. False while a shot is still rendering."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            if queue_idle(base):
                return True
        except urllib.error.URLError as error:
            # A slow status check means the shot is still going. Only a dead renderer is free to retry.
            if _renderer_is_down(error):
                return True
        except (OSError, ValueError, TimeoutError):
            pass
        if time.monotonic() >= deadline:
            return False
        time.sleep(10)


def _release_renderer(base):
    try:
        if queue_idle(base):
            api("/free", {"unload_models": True, "free_memory": True}, base=base)
    except (OSError, ValueError, TimeoutError, urllib.error.URLError):
        pass


def _listening_pid(port):
    completed = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"(Get-NetTCPConnection -LocalPort {int(port)} -State Listen -ErrorAction SilentlyContinue | "
         "Select-Object -First 1 -ExpandProperty OwningProcess)"],
        capture_output=True, text=True, timeout=20,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    text = (completed.stdout or "").strip()
    return int(text) if text.isdigit() else None


def _process_command(pid):
    completed = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"(Get-CimInstance Win32_Process -Filter 'ProcessId={int(pid)}').CommandLine"],
        capture_output=True, text=True, timeout=20,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return completed.stdout or ""


def _stop_w6a8_listener():
    pid = _listening_pid(W6A8_PORT)
    if not pid:
        return
    command = _process_command(pid)
    if "ComfyUI" not in command or str(W6A8_PORT) not in command:
        return
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], timeout=20,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            api("/system_stats", base=W6A8_URL, timeout=2)
        except (OSError, TimeoutError, urllib.error.URLError):
            return
        time.sleep(1)


def _restart_w6a8_if_idle():
    """Replace an idle W6A8 renderer after a failed weight read. A busy renderer is left alone."""
    try:
        if not queue_idle(W6A8_URL):
            return
    except urllib.error.URLError as error:
        if not _renderer_is_down(error):
            return
    except (OSError, ValueError, TimeoutError):
        return
    else:
        _stop_w6a8_listener()
    ensure_server(W6A8_URL)


def submit_same_shot(graph, base, take, attempts=SHOT_ATTEMPTS):
    """Render this take again after a real failure. Never starts a second copy while one is running."""
    last_error = None
    restarts = 0
    port = W6A8_PORT if base == W6A8_URL else 8206
    for attempt in range(1, attempts + 1):
        try:
            if attempt > 1:
                ensure_server(base)
                wait_for_gpu(port)
            history = asyncio.run(submit_and_wait(graph, base))
            return history, None, None
        except KeyboardInterrupt:
            raise
        except Exception as error:
            last_error = error
            if _shot_was_stopped(error) or attempt == attempts:
                raise
            reason = str(error).replace("\n", " ")
            if len(reason) > 160:
                reason = reason[:160] + "..."
            status(f"This shot did not finish ({reason}). Trying the same shot again, "
                   f"attempt {attempt + 1} of {attempts}.")
            if not _wait_until_idle(base, 20 * 60):
                raise RuntimeError(
                    "The same shot is still rendering, so another copy was not started.") from error
            saved = _same_shot_files(take) if _client_lost_shot(error) else None
            if saved is not None:
                return None, saved[0], saved[1]
            _release_renderer(base)
            if base == W6A8_URL and _load_failure(error) and restarts < 2 and attempt >= 2:
                restarts += 1
                status("Restarting the renderer, then trying the same shot again.")
                _restart_w6a8_if_idle()
            time.sleep(SHOT_RETRY_SECONDS)
    raise last_error


def render(args):
    text = args.prompts_file.read_text(encoding="utf-8-sig")
    if not text.strip():
        raise ValueError("Enter a prompt before rendering.")
    selection = None
    if getattr(args, "references_file", None) is not None:
        from geiru_references import ReferenceSet
        selection = ReferenceSet.from_dict(json.loads(args.references_file.read_text(encoding="utf-8-sig")))
    seed = args.seed if args.seed is not None else secrets.randbits(63)
    sys.path.insert(0, str(STUDIO.parent / "Photo Video Tools"))
    from photo_video_chain import single_run
    with single_run():
        from geiru_project import begin_take, finish_take
        status("Preparing a separate take and keeping its reference on disk")
        options = {}
        if selection is not None:
            options["references"] = selection
        if getattr(args, "reduce_voices", None) is not None:
            options["reduce_voices"] = args.reduce_voices
        if getattr(args, "audio_mode", None) is not None:
            options["audio_mode"] = args.audio_mode
        if getattr(args, "model", None) is not None:
            options["model"] = args.model
        take = begin_take(args.source.resolve(), **options)
        reduce_voices = getattr(take, "reduce_voices", False)
        mode = getattr(take, "audio_mode", None) or ("reduce_voices" if reduce_voices else "generated")
        prompt = native_prompt(text, take.references, shot_number=take.shot_number,
                               anchor_opening=take.anchor_opening, audio_mode=mode)
        folder = Path(take.folder)
        graph = build_graph(take, args.frames, prompt, seed)
        (folder / "engine-settings.json").write_text(json.dumps({
            "seed": seed, "raw_frames": args.frames,
            "shot_number": take.shot_number, "prior_full_tail": take.prior_full_tail,
            "expected_added_frames": args.frames - (17 if take.shot_number == 1 else 39),
            "reduce_voices": reduce_voices,
            "audio_mode": mode,
            "model": resolve_model(getattr(take, "model", DEFAULT_MODEL)),
            "diffusion_checkpoint": graph.get("92:84", {}).get("inputs", {}).get("unet_name"),
            "sparse_attention": "omni_vsa" in graph,
            "sparse_start_percent": W6A8_SPARSE_START_PERCENT,
            "attention_backend": ATTENTION_LOADED,
            "turbo_steps": graph.get("17", {}).get("inputs", {}).get("steps"),
            "extra_loras": _extra_lora_specs(),
            "production_env": _PRODUCTION_APPLIED,
            **({"identity_lora": HER_LORA, "identity_lora_strength": HER_LORA_STRENGTH}
               if "her_identity_lora" in graph else {}),
        }, indent=2), encoding="utf-8")
        status(f"Take prepared; seed {seed}; {args.frames} native frames; "
               f"sparse_start={W6A8_SPARSE_START_PERCENT}; attention={ATTENTION_LOADED}")
        w6a8 = getattr(take, "model", DEFAULT_MODEL) == W6A8_MODEL
        base = W6A8_URL if w6a8 else BASE_URL
        ensure_server(base)
        wait_for_gpu(W6A8_PORT if w6a8 else 8206)
        try:
            history, cut, latent = submit_same_shot(graph, base, take)
        finally:
            # Do not unload while someone else's queued job is running or waiting.
            try:
                if queue_idle(base):
                    api("/free", {"unload_models": True, "free_memory": True}, base=base)
            except (OSError, ValueError, TimeoutError, urllib.error.URLError):
                pass
        if history is not None:
            cut = _find_output(history, "102", ".mp4")
            latent = _find_output(history, "95", ".safetensors")
        # The legacy reduce_voices mode is prompt direction only. Assemble the
        # native cut directly; rendering never runs speech separation.
        status("Assembling and verifying the cumulative video")
        cumulative = Path(finish_take(take, cut, latent, args.frames)).resolve()
        if not cumulative.is_file():
            raise RuntimeError("Project assembly returned no cumulative video.")
        print("OUTPUT " + str(cumulative), flush=True)


def _seed(value):
    number = int(value)
    if not 0 <= number <= 2**64 - 1:
        raise argparse.ArgumentTypeError("seed must be between 0 and 18446744073709551615")
    return number


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] != "render" and not argv[0].startswith("-h"):
        argv.insert(0, "render")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("render", help="Render one new native Geiru shot")
    command.add_argument("--source", required=True, type=Path)
    command.add_argument("--frames", required=True, type=int, choices=FRAME_CHOICES)
    command.add_argument("--prompts-file", required=True, type=Path)
    command.add_argument("--references-file", type=Path, help="UTF-8 JSON reference selection; omitted means inherit the saved take's references")
    command.add_argument("--seed", type=_seed)
    command.add_argument("--model", choices=tuple(MODEL_LABELS), default=None,
                         help="Diffusion model; omitted inherits the source timeline (triprism for a photo)")
    command.add_argument("--audio-mode", choices=("generated", "reduce_voices", "silent"), default=None,
                         help="Sound setting: generated audio, reduce_voices (ambience prompt only; no filtering), or silent. Omitted inherits the source timeline; overrides legacy voice flags.")
    command.add_argument("--reduce-voices", action=argparse.BooleanOptionalAction, default=None,
                         help="Legacy flag for ambience-only prompt direction; no audio filtering. Omitted inherits the source timeline (off for a photo)")
    args = parser.parse_args(argv)
    try:
        if not args.source.is_file():
            raise ValueError(f"Source file does not exist: {args.source}")
        render(args)
        return 0
    except (Exception, KeyboardInterrupt) as error:
        print("ERROR " + str(error).replace("\n", " "), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
