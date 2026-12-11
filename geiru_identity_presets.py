"""Optional local identity profiles; loading never opens or uploads the pictures."""
from dataclasses import dataclass
import json
from pathlib import Path

from geiru_references import ReferenceSet


PHOTO_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
SOUND_SUFFIXES = {".mp3", ".m4a", ".wav", ".ogg", ".aac", ".wma", ".flac", ".opus"}


@dataclass(frozen=True)
class IdentityPreset:
    start: Path
    references: ReferenceSet


def load_identity_presets(root: Path) -> dict[str, IdentityPreset]:
    """Read root/identity-presets/presets.json, resolving local relative paths.

    Missing configuration means no presets. Malformed or unavailable configured
    files raise a readable ValueError so the desktop can explain what to fix.
    """
    manifest = Path(root) / "identity-presets" / "presets.json"
    try:
        raw = manifest.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {}
    except UnicodeError as exc:
        raise ValueError(f"Identity presets at {manifest} must contain valid UTF-8 JSON.") from exc
    except OSError as exc:
        raise ValueError(f"Cannot read identity presets at {manifest}: {exc}") from exc
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"Identity presets at {manifest} must contain valid UTF-8 JSON.") from exc
    if (not isinstance(data, dict) or type(data.get("version")) is not int
            or data["version"] != 1 or not isinstance(data.get("profiles"), dict)):
        raise ValueError(f'Identity presets at {manifest} need "version": 1 and a "profiles" object.')
    folder = manifest.parent.resolve()

    def picture(value, label):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Identity preset {label} needs a picture file path.")
        relative = Path(value)
        if relative.is_absolute() or relative.drive or relative.root:
            raise ValueError(f"Identity preset {label} must use a path relative to {folder}.")
        path = (folder / relative).resolve()
        if not path.is_relative_to(folder):
            raise ValueError(f"Identity preset {label} must stay inside {folder}.")
        if path.suffix.lower() not in PHOTO_SUFFIXES:
            raise ValueError(f"Identity preset {label} must be a supported picture file (PNG, JPEG, WebP, BMP or TIFF).")
        if not path.is_file():
            raise ValueError(f"Identity preset {label} picture is missing: {path}")
        return path

    def sound(value, label):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Identity preset {label} needs an audio file path.")
        relative = Path(value)
        if relative.is_absolute() or relative.drive or relative.root:
            raise ValueError(f"Identity preset {label} must use a path relative to {folder}.")
        path = (folder / relative).resolve()
        if not path.is_relative_to(folder):
            raise ValueError(f"Identity preset {label} must stay inside {folder}.")
        if path.suffix.lower() not in SOUND_SUFFIXES:
            raise ValueError(f"Identity preset {label} must be a supported sound file (WAV, MP3, M4A, FLAC, OGG, AAC, WMA or Opus).")
        if not path.is_file():
            raise ValueError(f"Identity preset {label} sound is missing: {path}")
        return path

    presets = {}
    for mode, profile in data["profiles"].items():
        if mode not in ("me", "her", "both"):
            raise ValueError(f'Unknown identity preset {mode!r}; use "me", "her", or "both".')
        if not isinstance(profile, dict):
            raise ValueError(f"Identity preset {mode!r} must be an object.")
        start = picture(profile.get("start"), f"{mode!r} starting photo")
        pictures = profile.get("pictures", [])
        if not isinstance(pictures, list) or len(pictures) > 8:
            raise ValueError(f"Identity preset {mode!r} must have at most 8 extra pictures.")
        paths, roles = [], []
        for index, item in enumerate(pictures, 1):
            label = f"{mode!r} extra picture {index}"
            if not isinstance(item, dict) or item.get("person") not in ("me", "her", ""):
                raise ValueError(f'Identity preset {label} needs a "person" label: "me", "her", or empty.')
            paths.append(picture(item.get("file"), label))
            roles.append(item["person"])
        sounds = profile.get("audios", [])
        if not isinstance(sounds, list) or len(sounds) > 3:
            raise ValueError(f"Identity preset {mode!r} must have at most 3 audio references.")
        audio_paths = [sound(item, f"{mode!r} audio {index}") for index, item in enumerate(sounds, 1)]
        presets[mode] = IdentityPreset(start, ReferenceSet(subject=mode, pictures=tuple(paths),
                                                        picture_roles=tuple(roles), audios=tuple(audio_paths)))
    return presets
