"""CPU-only, immutable local snapshots of explicitly selected H3 references.

Native limits come from comfy_extras/nodes_minimax_h3.py: 24 fps, at
least five frames, down-only 2048-short-edge pictures, and the 768/1344
video canvas. The desktop uses the first 15 seconds for both kinds of
sound reference; the native standalone-audio encoder imposes no time cap.
"""
from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from PIL import Image, ImageOps

from geiru_references import ReferenceSet, VideoReference


FPS = 24
REFERENCE_SECONDS = 15
VIDEO_PIXELS = 768 * 1344


def _run(command: list[str]) -> str:
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=300,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Reference preparation timed out. Export a shorter local excerpt and try again.") from exc
    except OSError as exc:
        raise ValueError("Cannot run FFmpeg to prepare references. Check that ffmpeg and ffprobe are installed.") from exc
    if result.returncode:
        detail = result.stderr.strip()[-1600:]
        raise ValueError("Cannot read or prepare this reference. Try exporting it to a standard local media file.\n" + detail)
    return result.stdout


def _tool(name: str) -> str:
    executable = shutil.which(name)
    if executable is None:
        raise ValueError(f"Reference preparation requires {name}. Install FFmpeg and reopen H3 Clip Studio.")
    return executable


def _probe(path: Path) -> dict:
    try:
        return json.loads(_run([_tool("ffprobe"), "-v", "error", "-show_streams",
                                "-show_format", "-of", "json", str(path)]))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Cannot inspect reference: {path.name}") from exc


def _stream(info: dict, kind: str) -> dict | None:
    return next((s for s in info.get("streams", [])
                 if s.get("codec_type") == kind
                 and not (kind == "video" and s.get("disposition", {}).get("attached_pic"))), None)


def _ffmpeg(*arguments: str) -> str:
    # No hardware codecs, server, torch, or GPU dependencies are involved.
    return _run([_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin",
                 "-n", "-threads", "2", "-filter_threads", "1", *arguments])


def _picture(source: Path, target: Path) -> None:
    try:
        with Image.open(source) as image:
            image.seek(0)  # Animated images are one picture, never a frame batch.
            w, h = image.size
            if w < 1 or h < 1 or w * h > 40_000_000:
                raise ValueError("Export this picture below 40 megapixels before adding it as a reference.")
            scale = min(1.0, 2048 / min(w, h), 8192 / max(w, h),
                        math.sqrt(8_000_000 / (w * h)))
            size = (max(1, int(w * scale)), max(1, int(h * scale)))
            # JPEG draft avoids decoding a huge full-resolution photograph.
            image.draft("RGB", size)
            image.thumbnail(size, Image.Resampling.LANCZOS)
            normalized = ImageOps.exif_transpose(image).convert("RGB")
            normalized.save(target, "PNG")
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Cannot read reference picture {source.name}. Export it as a local PNG or JPEG.") from exc


def _video_size(stream: dict) -> tuple[int, int]:
    width, height = int(stream.get("width", 0)), int(stream.get("height", 0))
    if width < 2 or height < 2:
        raise ValueError("Reference video has no usable picture dimensions.")
    try:
        left, right = stream.get("sample_aspect_ratio", "1:1").split(":")
        sar = float(left) / float(right)
        if not math.isfinite(sar) or sar <= 0:
            sar = 1.0
    except (ValueError, ZeroDivisionError):
        sar = 1.0
    rotation = float(stream.get("tags", {}).get("rotate", 0))
    for side_data in stream.get("side_data_list", []):
        rotation = float(side_data.get("rotation", rotation))
    if round(rotation) % 180 == 90:
        width, height, sar = height, width, 1 / sar
    display_w, display_h = width * sar, float(height)
    scale = min(1.0, 768 / min(display_w, display_h),
                1344 / max(display_w, display_h),
                math.sqrt(VIDEO_PIXELS / (display_w * display_h)),
                width / display_w, height / display_h)
    out_w = int(display_w * scale) // 2 * 2
    out_h = int(display_h * scale) // 2 * 2
    if min(out_w, out_h) < 2:
        raise ValueError("Reference video is too narrow. Export it with a standard picture aspect ratio.")
    return out_w, out_h


def _audio_options(stream: dict) -> list[str]:
    # The native audio VAE resamples to 32 kHz. Keep useful source quality in
    # the snapshot, and retain mono/stereo rather than inventing channels.
    sample_rate = int(stream.get("sample_rate", 48000))
    channels = int(stream.get("channels", 0))
    if sample_rate <= 0 or channels < 1:
        raise ValueError("Reference sound has no usable sample rate or audio channels.")
    return ["-ar", str(min(sample_rate, 48000)), "-ac", str(min(channels, 2))]


def _video(source: Path, target: Path, soundtrack: bool) -> None:
    info = _probe(source)
    visual, sound = _stream(info, "video"), _stream(info, "audio")
    if visual is None:
        raise ValueError(f"{source.name} contains no video. Choose a video file.")
    if soundtrack and sound is None:
        raise ValueError(f"{source.name} has no soundtrack. Turn off its sound checkbox or reselect the original video with audio.")
    width, height = _video_size(visual)
    # Count the bounded normalized frames without encoding or buffering the
    # clip. Duration metadata alone is unreliable for VFR and damaged inputs.
    progress = _ffmpeg("-i", str(source), "-map", f"0:{visual['index']}", "-an",
                       "-t", str(REFERENCE_SECONDS), "-vf", f"fps={FPS}",
                       "-frames:v", str(FPS * REFERENCE_SECONDS), "-progress", "pipe:1",
                       "-nostats", "-f", "null", "-")
    counts = re.findall(r"^frame=(\d+)\s*$", progress, re.MULTILINE)
    available = int(counts[-1]) if counts else 0
    if available < 5:
        raise ValueError(f"{source.name} is too short. H3 needs at least 5 reference frames (about 0.21 seconds).")
    frames = available - (available - 5) % 17
    duration = frames / FPS
    silent = target.with_name(target.stem + "-picture.mp4") if soundtrack else target
    _ffmpeg("-i", str(source), "-map", f"0:{visual['index']}", "-an", "-t", str(REFERENCE_SECONDS),
            "-vf", f"fps={FPS},scale={width}:{height}:flags=lanczos,setsar=1",
            "-frames:v", str(frames), "-c:v", "libx264",
            "-threads", "2", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-map_metadata", "-1", "-movflags", "+faststart", str(silent))
    prepared = _stream(_probe(silent), "video")
    if prepared is None or int(prepared.get("nb_frames", 0)) != frames:
        raise ValueError(f"{source.name} changed or could not be decoded consistently. Export a local MP4 and try again.")
    if soundtrack:
        # Trim against the actual normalized frame count, never a potentially
        # longer container/audio duration. A shorter soundtrack stays shorter.
        options = _audio_options(sound)
        sample_rate = int(options[1])
        samples = frames * sample_rate // FPS
        _ffmpeg("-i", str(silent), "-i", str(source), "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", *options,
                "-af", f"aresample={sample_rate},atrim=end_sample={samples},asetpts=PTS-STARTPTS",
                "-t", str(duration),
                "-map_metadata", "-1", "-movflags", "+faststart", str(target))
        final_info = _probe(target)
        final_video, final_audio = _stream(final_info, "video"), _stream(final_info, "audio")
        audio_duration = (Fraction(int(final_audio["duration_ts"])) * Fraction(final_audio["time_base"])
                          if final_audio and "duration_ts" in final_audio else None)
        if (final_video is None or int(final_video.get("nb_frames", 0)) != frames
                or audio_duration is None or audio_duration > Fraction(frames, FPS)):
            raise ValueError(f"Cannot keep {source.name}'s sound within its reference picture. Export a standard MP4 and try again.")
        silent.unlink()


def _audio(source: Path, target: Path) -> None:
    sound = _stream(_probe(source), "audio")
    if sound is None:
        raise ValueError(f"{source.name} contains no sound. Choose an audio file or a video with audio.")
    _ffmpeg("-i", str(source), "-map", "0:a:0", "-vn", "-t", str(REFERENCE_SECONDS),
            "-c:a", "pcm_s24le", *_audio_options(sound), "-map_metadata", "-1", str(target))
    prepared = _stream(_probe(target), "audio")
    if prepared is None or float(prepared.get("duration", 0)) <= 0:
        raise ValueError(f"{source.name} contains no usable audio samples.")


def prepare_references(selection: ReferenceSet, destination: Path,
                       existing: ReferenceSet | None = None) -> ReferenceSet:
    """Return managed snapshots, reusing only explicitly trusted existing refs.

    ``existing`` must contain immutable compatible managed paths from the
    timeline. Arbitrary user picks are always normalized even if already PNG,
    MP4 or WAV. A new unique child directory belongs solely to this call and
    is removed on failure; existing destination contents are never removed.
    """
    existing = existing or ReferenceSet()

    def source(path: Path) -> Path:
        resolved = Path(path).expanduser().resolve()
        if not resolved.is_file():
            raise ValueError(f"Reference is missing: {resolved}. Choose a local file that is available on this PC.")
        return resolved

    pictures = tuple(source(p) for p in selection.pictures)
    videos = tuple(VideoReference(source(v.path), v.soundtrack) for v in selection.videos)
    audios = tuple(source(p) for p in selection.audios)
    old_pictures = {Path(p).resolve() for p in existing.pictures}
    old_videos = {(Path(v.path).resolve(), v.soundtrack) for v in existing.videos}
    old_audios = {Path(p).resolve() for p in existing.audios}
    work: Path | None = None
    destination = Path(destination).resolve()
    made_destination = False

    def output(name: str) -> Path:
        nonlocal work, made_destination
        if work is None:
            if not destination.exists():
                destination.mkdir(parents=True, exist_ok=True)
                made_destination = True
            work = Path(tempfile.mkdtemp(prefix="references-", dir=destination))
        return work / name

    def filename(kind: str, index: int, path: Path, suffix: str) -> str:
        basename = re.sub(r"[^\w.-]+", "-", path.stem).strip(".-_")[:48] or "reference"
        return f"{kind}-{index}-{basename}{suffix}"

    try:
        result_pictures, result_videos, result_audios = [], [], []
        for index, path in enumerate(pictures, 1):
            target = path if path in old_pictures else output(filename("picture", index, path, ".png"))
            if target != path:
                _picture(path, target)
            result_pictures.append(target)
        for index, video in enumerate(videos, 1):
            target = video.path if (video.path, video.soundtrack) in old_videos else output(filename("video", index, video.path, ".mp4"))
            if target != video.path:
                _video(video.path, target, video.soundtrack)
            result_videos.append(VideoReference(target, video.soundtrack))
        for index, path in enumerate(audios, 1):
            target = path if path in old_audios else output(filename("audio", index, path, ".wav"))
            if target != path:
                _audio(path, target)
            result_audios.append(target)
        return ReferenceSet(selection.subject, tuple(result_pictures), tuple(result_videos),
                            tuple(result_audios), selection.picture_roles)
    except BaseException:
        if work is not None:
            shutil.rmtree(work)
        if made_destination:
            try:
                destination.rmdir()  # Only remove our newly created, empty destination.
            except OSError:
                pass
        raise
