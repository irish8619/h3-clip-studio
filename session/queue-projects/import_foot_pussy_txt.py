"""Import Downloads/h3_foot_pussy_clips_1-10.txt into a desktop queue project."""
from __future__ import annotations

import json
import re
from pathlib import Path

SRC = Path(r"C:\Users\irish\Downloads\h3_foot_pussy_clips_1-10.txt")
ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
OUT = ROOT / "session" / "queue-projects" / "foot-pussy-clips-1-10.json"


def main():
    text = SRC.read_text(encoding="utf-8-sig")
    chunks = re.split(r"(?m)^={10,}\s*\nCLIP (\d+)\n(?:.*\n)?={10,}\s*\n", text)
    prompts = []
    i = 1
    while i < len(chunks):
        num = int(chunks[i])
        body = chunks[i + 1]
        match = re.search(
            r"(?s)^(subject_definitions:.*non_diegetic_music:\n.*?)(?:\n={10,}|\Z)",
            body,
        )
        if not match:
            raise SystemExit(f"clip {num}: could not extract prompt")
        prompt = match.group(1).strip()
        if any(line.strip() == "---" for line in prompt.splitlines()):
            raise SystemExit(f"clip {num}: contains --- separator")
        dialogue = re.search(r"<d>\[English\] (.*?)</d>", prompt)
        if not dialogue:
            raise SystemExit(f"clip {num}: missing dialogue tag")
        prompts.append(prompt)
        print(f"clip {num}: {len(prompt)} chars | {dialogue.group(1)}")
        i += 2

    if len(prompts) != 10:
        raise SystemExit(f"expected 10 clips, got {len(prompts)}")

    start = PRESETS / "Her bedroom start - white shirt jeans.jpeg"
    pictures = [
        PRESETS / "Her in daylight - IMG_0976.png",
        PRESETS / "Her alternate angle - IMG_5299.png",
    ]
    audio = PRESETS / "Her voice.wav"
    for path in (start, *pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path}")

    OUT.write_text(
        json.dumps(
            {
                "name": "Foot pussy clips 1-10",
                "source": str(start),
                "references": {
                    "subject": "her",
                    "pictures": [str(path) for path in pictures],
                    "picture_roles": ["her", "her"],
                    "videos": [],
                    "audios": [str(audio)],
                },
                "prompts": prompts,
                "frames": 141,
                "audio_mode": "generated",
                "model": "triprism_w6a8",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
