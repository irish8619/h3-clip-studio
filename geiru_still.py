"""One still picture per invocation, made with MiniMax H3 Image on the W6A8 renderer.

The picture is a separate step from video: it uses the same renderer and the
same one-job-at-a-time lock, then saves a PNG that any shot can start from.
"""
from __future__ import annotations

import argparse
import asyncio
from datetime import datetime
import json
from pathlib import Path
import re
import secrets
import shutil
import sys
import time
import urllib.error
import uuid

from geiru_app_engine import (INPUT, OUTPUT, STUDIO, W6A8_PORT, W6A8_URL, _relative, api, api_if_ready,
                              ensure_server, queue_idle, status, wait_for_gpu)

try:  # iPhone photos; the picker and the renderer snapshot both read through Pillow.
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIC = True
except ImportError:
    HEIC = False

LIBRARY = STUDIO / "Photo library"
STILLS = OUTPUT / "Stills"
IMAGE_MODEL = "minimax_h3_image_pruned_w4a8.safetensors"
IMAGE_VAE = "minimax_h3_image_vae_fp16.safetensors"
TEXT_ENCODER = "qwen3vl_32b_minimax_h3_int8_convrot.safetensors"
# IMAGE_MODEL declares six distilled output heads (pdd_steps); other step counts miss its sigma grid.
STEPS = 6
DEFAULT_PICTURES = 4
MAX_PICTURES = 8
SHAPES = {"tall": ("Tall 3:4", 1536, 2048), "wide": ("Wide 4:3", 2048, 1536),
          "widescreen": ("Widescreen 16:9", 2048, 1152)}
PHOTO_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"} | ({".heic", ".heif"} if HEIC else set())
# Measured on the RTX 5060 Ti 16 GB at Tall 3:4: 0, 2, 4 and 8 photos. The 5-6 row is in between.
TIME_HINTS = ((0, "under a minute"), (2, "about 1 minute"), (4, "about 2 minutes"),
              (6, "about 3 to 4 minutes"), (8, "about 5 minutes"))


def time_hint(count: int) -> str:
    return next(text for limit, text in TIME_HINTS if count <= limit)


def _natural(path: Path):
    return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)", path.name)]


def library_photos(folder: Path) -> list[Path]:
    """Photos directly inside one library folder, in filename order."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in PHOTO_SUFFIXES), key=_natural)


def library_folders(root: Path = LIBRARY) -> list[Path]:
    """The library itself and its direct subfolders, keeping only those that hold photos."""
    root = Path(root)
    if not root.is_dir():
        return []
    folders = [root] + sorted((p for p in root.iterdir() if p.is_dir()), key=_natural)
    return [folder for folder in folders if library_photos(folder)]


def default_selection(folder: Path) -> list[Path]:
    """Stock choice for a folder: its first four photos by filename."""
    return library_photos(folder)[:DEFAULT_PICTURES]


def same_person_prompt(text: str, count: int) -> str:
    """Wording that kept the likeness in testing: name the pictures, then ask to keep the person."""
    text = text.strip()
    if count < 1:
        return text
    pictures = "<Picture 1> shows" if count == 1 else f"The reference pictures, <Picture 1> to <Picture {count}>, all show"
    return (f"{pictures} the same person. {text} "
            "Keep that person's face, hair, skin tone and build exactly as in the pictures.")


def build_graph(prompt: str, pictures: list[str], width: int, height: int, seed: int, prefix: str) -> dict:
    """pictures are PNG paths relative to the renderer's input folder, in <Picture n> order."""
    if len(pictures) > MAX_PICTURES:
        raise ValueError(f"Choose up to {MAX_PICTURES} photos.")
    graph = {
        "model": {"class_type": "UNETLoader", "inputs": {"unet_name": IMAGE_MODEL, "weight_dtype": "default"}},
        "clip": {"class_type": "CLIPLoader", "inputs": {"clip_name": TEXT_ENCODER, "type": "minimax", "device": "default"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": IMAGE_VAE}},
        "describe": {"class_type": "MiniMaxH3ImageConditioning", "inputs": {
            "clip": ["clip", 0], "vae": ["vae", 0], "prompt": prompt, "width": width, "height": height}},
        "noise": {"class_type": "RandomNoise", "inputs": {"noise_seed": seed}},
        "guider": {"class_type": "BasicGuider", "inputs": {"model": ["model", 0], "conditioning": ["describe", 0]}},
        "sampler": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
        "sigmas": {"class_type": "BasicScheduler", "inputs": {
            "model": ["model", 0], "scheduler": "simple", "steps": STEPS, "denoise": 1}},
        "sample": {"class_type": "SamplerCustomAdvanced", "inputs": {
            "noise": ["noise", 0], "guider": ["guider", 0], "sampler": ["sampler", 0],
            "sigmas": ["sigmas", 0], "latent_image": ["describe", 1]}},
        "decode": {"class_type": "VAEDecode", "inputs": {"samples": ["sample", 0], "vae": ["vae", 0]}},
        "save": {"class_type": "SaveImage", "inputs": {"images": ["decode", 0], "filename_prefix": prefix}},
    }
    for index, name in enumerate(pictures):
        graph[f"picture_{index + 1}"] = {"class_type": "LoadImage", "inputs": {"image": name}}
        graph["describe"]["inputs"][f"images.image_{index}"] = [f"picture_{index + 1}", 0]
    return graph


async def submit_and_wait(graph: dict) -> dict:
    import aiohttp  # Shipped with the ComfyUI runtime.
    client_id = str(uuid.uuid4())
    stages = {"describe": "Reading your photos and description", "sample": f"Drawing the picture ({STEPS} steps)",
              "decode": "Finishing the picture", "save": "Saving the picture"}
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(W6A8_URL.replace("http:", "ws:") + "/ws?clientId=" + client_id) as ws:
            # Queue only after the event stream is connected, so no progress is lost.
            answer = api("/prompt", {"prompt": graph, "client_id": client_id}, base=W6A8_URL)
            if answer.get("node_errors") or not answer.get("prompt_id"):
                raise RuntimeError("Picture request rejected: " + json.dumps(answer, ensure_ascii=False)[:1200])
            prompt_id = answer["prompt_id"]
            status("Loading the picture model")
            last_poll = last_note = 0.0
            last_node = None
            while True:
                try:
                    message = await ws.receive(timeout=2)
                    if message.type == aiohttp.WSMsgType.TEXT:
                        event = json.loads(message.data)
                        data = event.get("data", {})
                        if data.get("prompt_id") not in (None, prompt_id):
                            continue
                        if event.get("type") == "progress" and str(data.get("node")) == "sample":
                            print(f"PROGRESS {data['value']}/{data['max']}", flush=True)
                        elif event.get("type") == "executing":
                            node = data.get("node")
                            if node != last_node and node in stages:
                                status(stages[node])
                            last_node = node
                        elif event.get("type") in ("execution_error", "execution_interrupted"):
                            raise RuntimeError(data.get("exception_message", "The picture was interrupted."))
                    elif message.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        await asyncio.sleep(2)  # History below stays authoritative.
                except asyncio.TimeoutError:
                    pass
                if time.monotonic() - last_poll < 2:
                    continue
                last_poll = time.monotonic()
                # Reading photos blocks the server. A slow reply is not a failed picture.
                payload = api_if_ready(f"/history/{prompt_id}", base=W6A8_URL)
                if payload is None:
                    if time.monotonic() - last_note >= 30:
                        status("The renderer is still working")
                        last_note = time.monotonic()
                    continue
                history = payload.get(prompt_id)
                if history:
                    state = history.get("status", {})
                    if state.get("status_str") == "error":
                        errors = [data.get("exception_message", kind) for kind, data in state.get("messages", [])
                                  if kind in ("execution_error", "execution_interrupted")]
                        raise RuntimeError("The picture stopped. " + " ".join(errors))
                    if state.get("completed"):
                        return history


def _saved_picture(history: dict) -> Path:
    for item in history.get("outputs", {}).get("save", {}).get("images", []):
        if item.get("type", "output") == "output":
            candidate = OUTPUT / item.get("subfolder", "") / item["filename"]
            _relative(candidate, OUTPUT)
            if candidate.is_file():
                return candidate.resolve()
    raise RuntimeError("The renderer finished but did not save a picture.")


def make(args) -> Path:
    text = args.prompt_file.read_text(encoding="utf-8-sig").strip()
    if not text:
        raise ValueError("Describe the picture first.")
    if args.shape not in SHAPES:
        raise ValueError("Shape must be one of: " + ", ".join(SHAPES))
    sources = []
    if args.pictures_file is not None:
        sources = json.loads(args.pictures_file.read_text(encoding="utf-8-sig"))
        if not isinstance(sources, list) or not all(isinstance(item, str) and item.strip() for item in sources):
            raise ValueError("The photo list must be a list of file paths.")
    if len(sources) > MAX_PICTURES:
        raise ValueError(f"Choose up to {MAX_PICTURES} photos.")
    _, width, height = SHAPES[args.shape]
    seed = args.seed if args.seed is not None else secrets.randbits(63)
    prompt = same_person_prompt(text, len(sources)) if args.same_person else text
    stamp = datetime.now().strftime("%Y-%m-%d %H-%M-%S") + "-" + uuid.uuid4().hex[:4]

    sys.path.insert(0, str(STUDIO.parent / "Photo Video Tools"))
    from photo_video_chain import single_run
    from geiru_reference_media import prepare_references
    from geiru_references import ReferenceSet
    work = OUTPUT / "Stills" / "_work" / stamp
    snapshots = None
    try:
        with single_run():
            status("Preparing your photos")
            prepared = prepare_references(ReferenceSet("auto", tuple(Path(item) for item in sources)),
                                          INPUT / "Still references")
            if prepared.pictures:
                snapshots = prepared.pictures[0].parent
            graph = build_graph(prompt, [_relative(path, INPUT) for path in prepared.pictures], width, height, seed,
                                _relative(work, OUTPUT) + "/picture")
            ensure_server(W6A8_URL)
            wait_for_gpu(W6A8_PORT)
            try:
                history = asyncio.run(submit_and_wait(graph))
            finally:
                # Do not unload while someone else's queued job is running or waiting.
                try:
                    if queue_idle(W6A8_URL):
                        api("/free", {"unload_models": True, "free_memory": True}, base=W6A8_URL)
                except (OSError, ValueError, TimeoutError, urllib.error.URLError):
                    pass
            saved = _saved_picture(history)
            STILLS.mkdir(parents=True, exist_ok=True)
            final = STILLS / f"{stamp}.png"
            shutil.move(str(saved), str(final))
            settings = STILLS / "settings"
            settings.mkdir(exist_ok=True)
            (settings / f"{stamp}.json").write_text(json.dumps({
                "seed": seed, "shape": args.shape, "width": width, "height": height, "steps": STEPS,
                "same_person": bool(args.same_person), "photos": sources, "image_model": IMAGE_MODEL,
            }, indent=2), encoding="utf-8")
            return final
    finally:
        # Both folders were created for this picture only.
        for folder in (snapshots, work):
            if folder is not None and folder.is_dir():
                shutil.rmtree(folder, ignore_errors=True)


def _seed(value):
    number = int(value)
    if not 0 <= number <= 2**64 - 1:
        raise argparse.ArgumentTypeError("seed must be between 0 and 18446744073709551615")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt-file", required=True, type=Path)
    parser.add_argument("--pictures-file", type=Path, help="UTF-8 JSON list of photo paths, in <Picture n> order")
    parser.add_argument("--shape", choices=tuple(SHAPES), default="tall")
    parser.add_argument("--same-person", action=argparse.BooleanOptionalAction, default=True,
                        help="Add wording that all photos show one person whose likeness should be kept")
    parser.add_argument("--seed", type=_seed)
    args = parser.parse_args(argv)
    try:
        print("OUTPUT " + str(make(args)), flush=True)
        return 0
    except (Exception, KeyboardInterrupt) as error:
        print("ERROR " + str(error).replace("\n", " "), file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
