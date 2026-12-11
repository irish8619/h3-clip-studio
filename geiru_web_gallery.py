"""Read-only phone gallery: finished pictures and test videos from fixed folders on this PC.

Nothing here writes to a source folder. Small preview images are cached under
session/phone-gallery-thumbs and can be deleted at any time.
"""
from datetime import datetime
import hashlib
from pathlib import Path
import re
import subprocess
from urllib.parse import quote

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
LAB = Path(r"D:\AI\Geiru W6A8 Lab\benchmark")
THUMBS = ROOT / "session" / "phone-gallery-thumbs"
PICTURES = {".png", ".jpg", ".jpeg", ".webp"}
VIDEOS = {".mp4"}
TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".mp4": "video/mp4"}
LIMIT = 60  # newest items shown per group
# id -> (label, folder, look inside subfolders)
GROUPS = {
    "pictures": ("Pictures you made", ROOT / "clips" / "Stills", False),
    "sheets": ("Comparison sheets", LAB / "h3-image" / "compare", False),
    "test-pictures": ("Test pictures", LAB / "ab" / "server" / "output" / "h3_image", True),
    "side-by-side": ("Side-by-side videos", LAB / "ab" / "side-by-side", False),
    "test-clips": ("Test clips", LAB / "ab" / "server" / "output" / "ab_runs", True),
}


def _title(relative):
    name = re.sub(r"_\d{5}_$", "", relative.stem)
    return name if len(relative.parts) == 1 else f"{relative.parts[0]} · {name}"


def listing(groups=None):
    result = []
    for key, (label, folder, deep) in (groups or GROUPS).items():
        found = []
        if folder.is_dir():
            for path in (folder.rglob("*") if deep else folder.glob("*")):
                try:
                    if path.suffix.lower() in TYPES and path.is_file() and path.stat().st_size > 0:
                        found.append((path.stat().st_mtime, path))
                except OSError:
                    continue  # a file that is still being written or was just removed
        found.sort(key=lambda item: item[0], reverse=True)
        items = []
        for stamp, path in found[:LIMIT]:
            relative = path.relative_to(folder)
            address = f"{key}/{quote(relative.as_posix())}"
            items.append({"title": _title(relative), "kind": "video" if path.suffix.lower() in VIDEOS else "picture",
                          "url": "/gallery/file/" + address, "thumb": "/gallery/thumb/" + address,
                          "modified": datetime.fromtimestamp(stamp).astimezone().isoformat()})
        result.append({"id": key, "label": label, "total": len(found), "items": items})
    return result


def find(group, relative, groups=None):
    """The requested file, or None. Only files inside a listed folder with a listed type are served."""
    entry = (groups or GROUPS).get(group)
    if not entry or not isinstance(relative, str) or not relative:
        return None
    folder = entry[1].resolve()
    try:
        path = (folder / relative).resolve()
    except (OSError, ValueError):
        return None
    if not path.is_relative_to(folder) or path.suffix.lower() not in TYPES or not path.is_file():
        return None
    if not entry[2] and path.parent != folder:
        return None
    return path


def thumbnail(path, cache=None):
    """A small JPEG preview of a picture, or of a video's first second. Returns None if one cannot be made."""
    cache = cache or THUMBS
    info = path.stat()
    name = hashlib.sha1(f"{path}|{info.st_mtime_ns}|{info.st_size}".encode("utf-8")).hexdigest() + ".jpg"
    target = cache / name
    if target.is_file() and target.stat().st_size > 0:
        return target
    cache.mkdir(parents=True, exist_ok=True)
    pending = cache / (name + ".part")
    try:
        if path.suffix.lower() in VIDEOS:
            for start in ("1", "0"):  # clips shorter than a second have no frame at 1 s
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", start, "-i", str(path), "-frames:v", "1",
                                "-vf", "scale=640:-2", "-f", "mjpeg", str(pending)],
                               capture_output=True, timeout=30,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if pending.is_file() and pending.stat().st_size > 0:
                    break
            else:
                return None
        else:
            with Image.open(path) as image:
                image.thumbnail((640, 640), Image.Resampling.LANCZOS)
                ImageOps.exif_transpose(image).convert("RGB").save(pending, "JPEG", quality=82)
        pending.replace(target)
        return target
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    finally:
        pending.unlink(missing_ok=True)
