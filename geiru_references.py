"""Ordered reference inputs shared by the desktop, project store and native H3 graph."""
from dataclasses import dataclass
from pathlib import Path


SUBJECT_LABELS = {"auto": "Follow photo and prompt", "me": "Just me", "her": "Just her", "both": "Both of us"}


@dataclass(frozen=True)
class VideoReference:
    path: Path
    soundtrack: bool = False


@dataclass(frozen=True)
class ReferenceSet:
    subject: str = "auto"
    pictures: tuple[Path, ...] = ()
    videos: tuple[VideoReference, ...] = ()
    audios: tuple[Path, ...] = ()
    # Optional identity labels for extra pictures (<Picture 2> onward).
    # An empty tuple keeps older saved selections valid.
    picture_roles: tuple[str, ...] = ()

    def __post_init__(self):
        if self.subject not in SUBJECT_LABELS:
            raise ValueError("Choose a subject from the People menu.")
        if len(self.pictures) > 8 or len(self.videos) > 3 or len(self.audios) > 3:
            raise ValueError("Choose up to 8 extra pictures, 3 reference videos and 3 standalone sounds.")
        if (not isinstance(self.picture_roles, tuple)
                or (self.picture_roles and len(self.picture_roles) != len(self.pictures))
                or any(role not in ("me", "her", "") for role in self.picture_roles)):
            raise ValueError('Picture identity labels must match the extra pictures and be "me", "her", or empty.')

    def to_dict(self, encode_path=str):
        data = {"subject": self.subject, "pictures": [encode_path(p) for p in self.pictures],
                "videos": [{"path": encode_path(v.path), "soundtrack": v.soundtrack} for v in self.videos],
                "audios": [encode_path(p) for p in self.audios]}
        if self.picture_roles:
            data["picture_roles"] = list(self.picture_roles)
        return data

    @classmethod
    def from_dict(cls, data, resolve_path=Path):
        if not isinstance(data, dict):
            raise ValueError("Invalid people and reference settings.")
        subject = data.get("subject", "auto")
        if not isinstance(subject, str):
            raise ValueError("The saved subject choice is invalid.")

        def items(key, maximum):
            values = data.get(key, [])
            if not isinstance(values, list) or len(values) > maximum:
                raise ValueError(f"Invalid number of reference {key}.")
            return values

        def path(value):
            if not isinstance(value, str) or not value.strip():
                raise ValueError("A reference is missing its file path.")
            return resolve_path(value)

        videos = []
        for item in items("videos", 3):
            if not isinstance(item, dict) or type(item.get("soundtrack")) is not bool:
                raise ValueError("A reference video is missing its soundtrack choice.")
            videos.append(VideoReference(path(item.get("path")), item["soundtrack"]))
        return cls(subject, tuple(path(p) for p in items("pictures", 8)), tuple(videos),
                   tuple(path(p) for p in items("audios", 3)), tuple(items("picture_roles", 8)))
