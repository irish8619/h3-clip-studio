from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
FULL = ROOT / "session" / "queue-projects" / "custom-dialogue-11-end.json"
OUT = ROOT / "session" / "queue-projects" / "custom-dialogue-13-end-dense.json"
STILL = ROOT / "clips" / "Stills" / "custom-dialogue-after-shot12-end.png"


def main() -> None:
    if not STILL.is_file():
        raise SystemExit(f"missing still {STILL}")
    full = json.loads(FULL.read_text(encoding="utf-8"))
    from_index = 2  # narrative 13
    prompts = full["prompts"][from_index:]
    first_n = 11 + from_index
    text0 = prompts[0]
    repls = [
        (
            "<Picture 1> is the project's original visual reference for <Subject 1> and <Subject 2>.",
            f"<Picture 1> is the first frame of [Shot {first_n}], showing <Subject 1> at the exact end pose "
            "of the previous clip.",
        ),
        (
            "<Picture 1>: weak_reference - face and body likeness only; continue from the prior end state.",
            f"<Picture 1> ([Shot {first_n}] first frame): fully_preserved - opening pose matches the previous end frame.",
        ),
        (
            "[reference generation + audio reference] One continuous static close mid shot.",
            "[keyframe completion + reference generation + audio reference] One continuous static close mid shot from the previous end frame.",
        ),
        (
            "[reference generation + audio reference] One continuous shot with a slight slow zoom in.",
            "[keyframe completion + reference generation + audio reference] One continuous shot with a slight slow zoom in from the previous end frame.",
        ),
        (
            "[reference generation + audio reference] One continuous shot that eases back just enough to show more of her feet.",
            "[keyframe completion + reference generation + audio reference] One continuous shot that eases back just enough to show more of her feet from the previous end frame.",
        ),
        (
            "[reference generation + audio reference] One continuous shot that presents the tops of her feet.",
            "[keyframe completion + reference generation + audio reference] One continuous shot that presents the tops of her feet from the previous end frame.",
        ),
        (
            "The shot begins from the previous clip's exact end pose and framing:",
            "The shot begins from <Picture 1>:",
        ),
    ]
    for old, new in repls:
        text0 = text0.replace(old, new, 1)
    prompts[0] = text0

    data = {
        "name": f"Custom dialogue {first_n}-end dense-first soft ({len(prompts)} clips)",
        "source": str(STILL.resolve()),
        "references": full["references"],
        "prompts": prompts,
        "frames": 192,
        "audio_mode": "generated",
        "model": "triprism_w6a8",
        "sparse_start_percent": 0.25,
        "notes": {
            "continues_after": "narrative shot 12 / flat-sparse test stopped",
            "sparse": "dense-first GEIRU_SPARSE_START=0.25 then VSA 10%",
            "register": "soft wife tease",
        },
    }
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"prompts={len(prompts)} first_shot={first_n}")
    m = re.search(r"<d>\[English\] (.*?)</d>", prompts[0])
    print("first_line=", m.group(1) if m else "?")
    m2 = re.search(r"<d>\[English\] (.*?)</d>", prompts[-1])
    print("last_line=", m2.group(1) if m2 else "?")


if __name__ == "__main__":
    main()
