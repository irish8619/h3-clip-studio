"""Recognize recorded native Geiru browser segments without guessing MP4 provenance."""
from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import struct
import urllib.error
from uuid import uuid4

import geiru_project as project
from geiru_app_engine import api, check_server, FRAME_CHOICES


def _inside(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("This browser render points outside H3 Clip Studio's managed folders.")
    return path


def _item_path(item):
    if item.get("type") != "output":
        raise ValueError("This render did not save its continuation state in the studio output folder.")
    path = _inside(project.CLIPS, Path(item.get("subfolder", "")) / item["filename"])
    if item.get("fullpath") and Path(item["fullpath"]).resolve() != path:
        raise ValueError("The recorded browser output paths disagree.")
    return path


def _final_video(history):
    items = history.get("outputs", {}).get("102", {}).get("gifs", [])
    videos = [item for item in items if str(item.get("filename", "")).lower().endswith(".mp4")]
    return _item_path(videos[-1]) if videos else None


def _times(history):
    state = history.get("status", {})
    if not state.get("completed") or state.get("status_str") != "success":
        raise ValueError("The browser render did not finish successfully.")
    messages = state.get("messages", [])
    starts = [data["timestamp"] for kind, data in messages if kind == "execution_start"]
    ends = [data["timestamp"] for kind, data in messages if kind == "execution_success"]
    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        raise ValueError("The browser render has no reliable completion timestamps.")
    return starts[0] * 1_000_000, (ends[0] + 1) * 1_000_000


def _graph(history, template):
    graph = history["prompt"][2]
    # Permit only the normal editable controls; everything affecting sampling,
    # reference geometry, latent wiring, decoding and trimming stays exact.
    editable = {"13": {"noise_seed"}, "65": {"image"}, "77": {"prompt"},
                "94": {"latent_path", "clip_index"}, "95": {"filename_prefix", "clip_index"},
                "96": {"segments"}, "97": {"last_shot"}, "98": {"latent_prefix"},
                "100": {"latent_folder"}, "102": {"filename_prefix"}, "107": {"value"}}
    if set(graph) != set(template):
        raise ValueError("Only the installed Geiru browser workflow can be imported. Use the desktop app for a new take.")
    for key, expected in template.items():
        actual = graph[key]
        skip = editable.get(key, set())
        clean = lambda node: {k: v for k, v in node["inputs"].items() if k not in skip}
        if (actual.get("class_type") != expected["class_type"]
                or set(actual.get("inputs", {})) != set(expected["inputs"])
                or clean(actual) != clean(expected)):
            raise ValueError(f"Geiru node {key} used unsupported settings. Re-render with the installed browser preset.")
    slot = graph["95"]["inputs"]["clip_index"]
    if type(slot) is not int or not 1 <= slot <= 9999:
        raise ValueError("The browser render did not use a numbered Geiru latent slot.")
    prefix = _inside(project.CLIPS, graph["95"]["inputs"]["filename_prefix"])
    latent_dir = prefix.parent
    expected_latent = prefix.with_name(prefix.name + f"_{slot:05}.safetensors")
    load = graph["94"]["inputs"]
    if (load["clip_index"] != slot - 1
            or _inside(project.CLIPS, load["latent_path"]) != latent_dir
            or _inside(project.CLIPS, graph["100"]["inputs"]["latent_folder"]) != latent_dir
            or _inside(project.CLIPS, graph["98"]["inputs"]["latent_prefix"]) != prefix
            or history.get("outputs", {}).get("98", {}).get("clown_shot") != [slot]):
        raise ValueError("The browser render's Load, Save, Keystone and shot counter do not describe the same chain.")
    latents = history.get("outputs", {}).get("95", {}).get("latents", [])
    if len(latents) != 1 or _item_path(latents[0]) != expected_latent:
        raise ValueError("The browser render did not return the expected saved latent slot.")
    frames = graph["107"]["inputs"]["value"]
    if type(frames) is not int or frames not in FRAME_CHOICES:
        raise ValueError("This browser render used an unsupported native shot length.")
    last = graph["97"]["inputs"]["last_shot"]
    if type(last) is not int:
        raise ValueError("The browser render's final-shot setting is unsupported.")
    reference = _inside(project.INPUT, graph["65"]["inputs"]["image"])
    first_latent = prefix.with_name(prefix.name + "_00001.safetensors")
    return graph, slot, frames, slot >= last, reference, first_latent, expected_latent


def _stat(path):
    if not path.is_file():
        raise ValueError(f"The browser render's original {path.name} is missing. Restore it before importing.")
    info = path.stat()
    if not info.st_size:
        raise ValueError(f"The browser render's {path.name} is empty.")
    return info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _unchanged_before(path, cutoff):
    info = _stat(path)
    if max(info[1:]) > cutoff:
        raise ValueError(f"{path.name} changed after this render. Its saved motion state cannot be safely imported; choose a desktop timeline or re-render.")
    return info


def _sampling_signature(graph):
    return {key: {"class_type": node["class_type"], "inputs": node["inputs"]}
            for key, node in graph.items() if key not in ("96", "97", "102")}


def _origin(asset, slot, selected, histories, template, reference):
    selected_graph, _, _, _, _, _, _ = selected
    candidates = []
    for history in histories.values():
        try:
            start, finish = _times(history)
            details = _graph(history, template)
            graph, origin_slot, _, _, photo, _, saved = details
            if saved != asset or origin_slot != slot or photo != reference:
                continue
            if slot != 1 and _sampling_signature(graph) != _sampling_signature(selected_graph):
                continue
            stat = _stat(asset)
            if start <= stat[1] <= finish and stat[2] <= finish:
                candidates.append((start, finish, details))
        except (KeyError, TypeError, ValueError, OSError):
            continue
    if not candidates:
        raise ValueError(f"The recorded history cannot verify {asset.name}. It may have been overwritten; use a desktop timeline or re-render.")
    return max(candidates, key=lambda item: item[1])


def _latent_shape(path, frames, canvas):
    # Inspect safetensors headers only: no Torch, model loading or GPU allocation.
    with path.open("rb") as handle:
        prefix = handle.read(8)
        if len(prefix) != 8:
            raise ValueError("A saved Geiru latent is truncated.")
        size = struct.unpack("<Q", prefix)[0]
        if not 0 < size < min(path.stat().st_size, 1_000_000):
            raise ValueError("A saved Geiru latent has an invalid header.")
        header = json.loads(handle.read(size))
    video = header.get("video", {}).get("shape", [])
    audio = header.get("audio", {}).get("shape", [])
    if (len(video) != 5 or video[:2] != [1, 24] or video[3:] != [canvas[1] // 16, canvas[0] // 16]
            or len(audio) != 4 or audio[:3] != [1, 32, 2] or audio[3] < 1):
        raise ValueError("The saved Geiru latent does not match this video canvas.")
    blocks, remainder = divmod(video[2], 5)
    if blocks * 17 + (0, 1, 5, 9, 13)[remainder] != frames:
        raise ValueError("The saved Geiru latent does not match the recorded shot length.")
    offsets = [header[key].get("data_offsets", []) for key in ("video", "audio")]
    if any(len(value) != 2 or not 0 <= value[0] < value[1] <= path.stat().st_size - 8 - size for value in offsets):
        raise ValueError("A saved Geiru latent is incomplete.")


def _copy_stable(source, destination, expected):
    if _stat(source) != expected:
        raise ValueError("A browser asset changed while its import was being prepared. Try again after rendering stops.")
    shutil.copyfile(source, destination)  # independent files; browser rerolls must not alter snapshots
    if _stat(source) != expected or destination.stat().st_size != expected[0]:
        raise ValueError("A browser asset changed during copying. Try again after rendering stops.")


def import_browser_timeline(path) -> bool:
    """Return False for an unknown/offline MP4; raise actionable errors for unsafe known renders."""
    path = Path(path).resolve()
    if (path.suffix.lower() != ".mp4" or not path.is_file()
            or not path.is_relative_to(project.CLIPS.resolve()) or path.with_suffix(".geiru.json").exists()):
        return False
    try:
        check_server(api("/system_stats", timeout=3))
        histories = api("/history", timeout=5)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError):
        return False
    matches = []
    for history in histories.values():
        try:
            _, finish = _times(history)
            if _final_video(history) == path:
                matches.append((finish, history))
        except (KeyError, TypeError, ValueError):
            continue
    if not matches:
        return False
    finish, history = max(matches, key=lambda item: item[0])
    template = json.loads((project.ROOT / "session" / "geiru-desktop-api.json").read_text(encoding="utf-8-sig"))
    details = _graph(history, template)
    graph, slot, raw_frames, full_tail, reference, first, latest = details
    video_stat = _unchanged_before(path, finish)
    start, _ = _times(history)
    if video_stat[1] < start:
        raise ValueError("This MP4 predates its recorded render and cannot be safely matched to its motion state.")
    first_origin = _origin(first, 1, details, histories, template, reference)
    latest_origin = first_origin if slot == 1 else _origin(latest, slot, details, histories, template, reference)
    if first_origin[1] > finish or latest_origin[1] > finish:
        raise ValueError("The browser chain was overwritten after this video. Choose a newer render or a desktop timeline.")
    photo_stat = _unchanged_before(reference, first_origin[0])
    first_stat = _unchanged_before(first, min(first_origin[1], finish))
    latest_stat = _unchanged_before(latest, min(latest_origin[1], finish))
    from PIL import Image, ImageOps
    with Image.open(reference) as photo:
        if getattr(photo, "n_frames", 1) != 1:
            raise ValueError("Animated browser references cannot be imported. Use a still photo in the desktop app.")
        width, height = ImageOps.exif_transpose(photo).size
    factor = min(768 / min(width, height), 1344 / max(width, height))
    canvas = (max(32, 32 * round(width * factor / 32)), max(32, 32 * round(height * factor / 32)))
    info = project.streams(path)
    videos = [stream for stream in info if stream.get("codec_type") == "video"]
    expected_frames = raw_frames - (0 if slot == 1 else 22) - (0 if full_tail else 17)
    if (len(videos) != 1 or not any(stream.get("codec_type") == "audio" for stream in info)
            or (videos[0].get("width"), videos[0].get("height")) != canvas
            or videos[0].get("codec_name") != "h264" or videos[0].get("pix_fmt") != "yuv420p"
            or videos[0].get("avg_frame_rate") != "24/1" or videos[0].get("r_frame_rate") != "24/1"
            or int(videos[0].get("nb_frames", 0)) != expected_frames):
        raise ValueError("The selected browser MP4 does not match the recorded Geiru canvas, audio or trimmed frame count.")
    _latent_shape(first, first_origin[2][2], canvas)
    _latent_shape(latest, raw_frames, canvas)
    run = datetime.now().strftime("%Y-%m-%d %H-%M-%S") + "-" + uuid4().hex[:8]
    photo_dir = _inside(project.INPUT, Path("Geiru projects") / ("Browser " + run))
    snapshot = _inside(project.CLIPS, Path("Browser imports") / run)
    created = []
    imported = False
    try:
        photo_dir.mkdir(parents=True)
        created.append((photo_dir, project.INPUT.resolve()))
        snapshot.mkdir(parents=True)
        created.append((snapshot, project.CLIPS.resolve()))
        copied_photo = photo_dir / ("reference" + reference.suffix.lower())
        copied_first = snapshot / "clip_00001.safetensors"
        copied_last = snapshot / f"clip_{slot:05}.safetensors"
        _copy_stable(reference, copied_photo, photo_stat)
        _copy_stable(first, copied_first, first_stat)
        if slot != 1:
            _copy_stable(latest, copied_last, latest_stat)
        if _stat(path) != video_stat:
            raise ValueError("The selected MP4 changed during import. Try again after rendering stops.")
        state = project.Timeline(copied_photo, copied_first, copied_last, slot, expected_frames, full_tail)
        # Generate through the owning manifest writer, then publish without replacing
        # any sidecar that another invocation may have created in the meantime.
        staged_video = snapshot / "Imported segment.mp4"
        project.write_manifest(staged_video, state, video_stat[0])
        staged_manifest = staged_video.with_suffix(".geiru.json")
        try:
            os.link(staged_manifest, path.with_suffix(".geiru.json"))
        except FileExistsError:
            return False
        imported = True
        staged_manifest.unlink()
        return True
    finally:
        if not imported:
            for owned, allowed_root in reversed(created):
                resolved = owned.resolve()
                if (resolved != owned or resolved == allowed_root
                        or not resolved.is_relative_to(allowed_root) or owned.is_symlink()):
                    raise RuntimeError("Import cleanup refused a changed snapshot location.")
                shutil.rmtree(owned)
