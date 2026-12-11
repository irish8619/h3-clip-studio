"""Build Branch A Geiru queue for the soft 1-10 side-by-side test."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "session" / "queue-projects" / "custom-dialogue-1-10.json"
OUT = ROOT / "session" / "queue-projects" / "side-by-side-branch-a-geiru-1-10.json"
STATUS = ROOT / "session" / "queue-projects" / "STATUS-paused-for-side-by-side.md"
STILL = ROOT / "clips" / "Stills" / "2026-12-09 20-00-32-ef25.png"


def main() -> None:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    data["name"] = "Side-by-side Branch A — soft 1-10 Geiru production defaults (192f polish)"
    data["frames"] = 192
    data["sparse_start_percent"] = 0.25
    data["model"] = "triprism_w6a8"
    data["audio_mode"] = "generated"
    data["source"] = str(STILL)
    if not STILL.is_file():
        raise SystemExit(f"missing start still: {STILL}")
    if len(data.get("prompts") or []) != 10:
        raise SystemExit(f"expected 10 prompts, got {len(data.get('prompts') or [])}")
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    note = (
        f"\n\n## Side-by-side STARTED {stamp}\n\n"
        "Architect order GO. 11-end chain remains paused at shot 18.\n\n"
        f"- **Branch A queue:** `{OUT.name}` — soft clips 1–10, 192f, W6A8, "
        "start still `2026-12-09 20-00-32-ef25.png`, production polish via engine defaults.\n"
        "- **Branch B:** ooizj cloned; run after Branch A finishes (same GPU / `:8227`). "
        "No original H3 Motion Context pack was present to disable.\n"
    )
    if STATUS.is_file():
        text = STATUS.read_text(encoding="utf-8")
        if "Side-by-side STARTED" not in text:
            STATUS.write_text(text + note, encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"prompts={len(data['prompts'])} frames={data['frames']} source={STILL}")


if __name__ == "__main__":
    main()
