"""Verified, atomic viewing exports; continuation timelines are never modified."""
from __future__ import annotations

from fractions import Fraction
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

EXPORT_NAME = "Planned video.mp4"
EXPORT_METADATA = "Planned video.export.json"


def target_frames(seconds):
    if (type(seconds) not in (int, float) or seconds <= 0
            or (type(seconds) is float and not math.isfinite(seconds))):
        raise ValueError("Choose a positive target duration.")
    frames = Fraction(str(seconds)) * 24
    if frames.denominator != 1:
        raise ValueError("The target duration must contain whole frames at 24 fps.")
    return int(frames)


def normalize_plan_id(value):
    if value is None:
        return None
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("The video plan ID is invalid.") from None


def load_export_metadata(source: Path):
    """Lightweight library lookup of a verified export bound to its source file."""
    source = Path(source)
    try:
        data = json.loads(source.with_name(EXPORT_METADATA).read_text(encoding="utf-8"))
        source_stat = source.stat()
        if (data["version"] != 1 or data["file"] != EXPORT_NAME or data["source"] != source.name
                or data["fps"] != 24 or type(data["frames"]) is not int
                or target_frames(data["target_seconds"]) != data["frames"]
                or data["source_bytes"] != source_stat.st_size
                or data["source_mtime_ns"] != source_stat.st_mtime_ns
                or data["video_bytes"] != source.with_name(EXPORT_NAME).stat().st_size
                or data["video_bytes"] <= 0):
            return None
        normalize_plan_id(data.get("plan_id"))
        return data
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _run(command):
    return subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                          check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def _probe(path, *, packets=False):
    command = ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_streams", "-show_format"]
    if packets:
        command += ["-count_frames", "-show_packets", "-show_entries",
                    "stream:format:packet=stream_index,pts,duration"]
    return json.loads(_run(command + ["-of", "json", str(path)]).stdout)


def verify_export(path, seconds, *, has_audio=None):
    """Check frame count, timestamps and stream ends, including silent exports."""
    count = target_frames(seconds)
    duration = Fraction(count, 24)
    data = _probe(path, packets=True)
    video = next(s for s in data["streams"] if s["codec_type"] == "video")
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    if has_audio is not None and bool(audio) != has_audio:
        raise ValueError("The viewing export's sound does not match the timeline.")
    if (video["codec_name"] != "h264" or (audio and audio["codec_name"] != "aac")
            or Fraction(video["avg_frame_rate"]) != 24
            or int(video["nb_read_frames"]) != count):
        raise ValueError("The viewing export has an incorrect format or frame count.")
    for stream in (video, audio) if audio else (video,):
        time_base = Fraction(stream["time_base"])
        tolerance = max(time_base, Fraction(1, int(audio["sample_rate"]))) if audio else time_base
        if (abs(Fraction(stream.get("start_time", "0"))) > tolerance
                or abs(int(stream["duration_ts"]) * time_base - duration) > tolerance):
            raise ValueError("The viewing export's picture and sound durations do not match.")
    if abs(Fraction(data["format"]["duration"]) - duration) > Fraction(1, 1000000):
        raise ValueError("The viewing export's container duration does not match.")
    time_base = Fraction(video["time_base"])
    packets = [p for p in data["packets"] if p["stream_index"] == video["index"]]
    positions = sorted(int(p["pts"]) * time_base for p in packets)
    if (len(positions) != count or any(pts != Fraction(index, 24) for index, pts in enumerate(positions))
            or any(int(p["duration"]) * time_base != Fraction(1, 24) for p in packets)):
        raise ValueError("The viewing export has irregular frame timestamps.")
    return data


def export_video(source: Path, seconds, *, plan_id=None):
    """Trim the entire assembled timeline, retaining video packets whenever exact.

    A high-quality H.264 fallback repairs non-24-fps or reordered cut boundaries.
    Audio is only recompressed when a packet-copy cut cannot be sample-accurate.
    A crash between installing video and metadata is repaired by the next retry.
    """
    count = target_frames(seconds)
    plan_id = normalize_plan_id(plan_id)
    source = Path(source).resolve()
    destination = source.with_name(EXPORT_NAME)
    metadata = source.with_name(EXPORT_METADATA)
    if source == destination:
        raise ValueError("Export from the complete continuation timeline.")
    info = _probe(source)
    video = next(s for s in info["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    duration = Fraction(count, 24)
    if Fraction(video["duration"]) + Fraction(1, 1000000) < duration:
        raise ValueError("The assembled timeline is shorter than the target duration.")
    # Reuse only a verified file bound to this unchanged source and request.
    identity = {"version": 1, "target_seconds": count / 24, "frames": count, "fps": 24,
                "source": source.name, "source_bytes": source.stat().st_size,
                "source_mtime_ns": source.stat().st_mtime_ns, "file": EXPORT_NAME, "plan_id": plan_id}
    try:
        saved = load_export_metadata(source)
        if saved and all(saved.get(key) == value for key, value in identity.items()):
            verify_export(destination, seconds, has_audio=has_audio)
            return destination
    except (OSError, ValueError, KeyError, StopIteration, subprocess.SubprocessError):
        pass
    with tempfile.TemporaryDirectory(prefix=".planned-export-", dir=source.parent) as work:
        candidate = Path(work) / EXPORT_NAME
        base = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-protocol_whitelist", "file",
                "-i", str(source), "-map", "0:v:0"]
        base += ["-map", "0:a:0"] if has_audio else ["-an"]
        base += ["-map_metadata", "-1"]
        trim = ["-t", str(float(duration)), "-movflags", "+faststart", str(candidate)]
        # Some H.264 B-frame cut points retain an extra packet during stream copy.
        # Verification decides whether that fast path is safe for this exact cut.
        attempts = [["-c", "copy"],
                    ["-c:v", "copy", "-af", f"apad,atrim=duration={float(duration)},asetpts=PTS-STARTPTS",
                     "-c:a", "aac", "-b:a", "320k"],
                    ["-vf", f"fps=24,trim=end_frame={count},setpts=PTS-STARTPTS",
                     "-c:v", "libx264", "-preset", "slow", "-crf", "12", "-profile:v", "high", "-pix_fmt", "yuv420p",
                     "-af", f"apad,atrim=duration={float(duration)},asetpts=PTS-STARTPTS",
                     "-c:a", "aac", "-b:a", "320k"]]
        if not has_audio:
            attempts = [["-c:v", "copy"],
                        ["-vf", f"fps=24,trim=end_frame={count},setpts=PTS-STARTPTS",
                         "-c:v", "libx264", "-preset", "slow", "-crf", "12",
                         "-profile:v", "high", "-pix_fmt", "yuv420p"]]
        for index, codec in enumerate(attempts):
            try:
                _run(base + codec + trim)
                verify_export(candidate, seconds, has_audio=has_audio)
                break
            except (ValueError, KeyError, StopIteration, subprocess.SubprocessError):
                if index == len(attempts) - 1:
                    raise ValueError("Could not verify the exact-duration viewing export.") from None
        # Publish only after all checks; the old export remains valid on failure.
        os.replace(candidate, destination)
        identity["video_bytes"] = destination.stat().st_size
        pending = Path(work) / EXPORT_METADATA
        with pending.open("w", encoding="utf-8") as stream:
            json.dump(identity, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(pending, metadata)
    return destination
