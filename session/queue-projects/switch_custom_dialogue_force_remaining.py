"""Force-switch to pelvis-planted remaining clips once the current engine job goes idle.

The first switcher failed because Geiru queues the next shot immediately (never idle
between shot 6 and 7). This one waits for shot >= 8 meta, then on the next idle
kills the old 1-10 desktop and starts only the leftover planted prompts.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
CLIPS = ROOT / "clips" / "Long videos"
STILLS = ROOT / "clips" / "Stills"
LOG = ROOT / "session" / "queue-projects" / "up-next.log"
PYTHONW = Path(r"C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe")
DESKTOP = ROOT / "geiru_desktop.py"
FULL = ROOT / "session" / "queue-projects" / "custom-dialogue-1-10.json"
OUT = ROOT / "session" / "queue-projects" / "custom-dialogue-9-10.json"
CHAIN_START = "2026-12-10 14-38-00"
FFMPEG = Path(
    r"C:\Users\irish\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
)


def log(message: str) -> None:
    line = time.strftime("%Y-%m-%d %H:%M:%S") + " " + message
    with LOG.open("a", encoding="utf-8") as stream:
        stream.write(line + "\n")
    print(line, flush=True)


def command_lines():
    script = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match '^(python|pythonw|ffmpeg)(\\.exe)?$' -and $_.CommandLine } | "
        "ForEach-Object { '{0}`t{1}' -f $_.ProcessId, $_.CommandLine }"
    )
    try:
        done = subprocess.run(
            ["powershell", "-NoProfile", "-Command", script],
            capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as error:
        log(f"could not list processes: {error}")
        return []
    rows = []
    for line in done.stdout.splitlines():
        if "`t" not in line:
            continue
        pid, command = line.split("`t", 1)
        if pid.strip().isdigit():
            rows.append((int(pid.strip()), command))
    return rows


def renderer_busy(rows) -> bool:
    for _, command in rows:
        if "geiru_app_engine.py" in command.lower():
            return True
    try:
        with urllib.request.urlopen("http://127.0.0.1:8227/queue", timeout=5) as response:
            payload = json.loads(response.read().decode())
    except (OSError, json.JSONDecodeError, TimeoutError):
        return True
    return bool(payload.get("queue_running") or payload.get("queue_pending"))


def latest_chain_export(min_shot: int = 8):
    best = None
    if not CLIPS.is_dir():
        return None
    for folder in CLIPS.iterdir():
        if not folder.name.startswith("2026-12-10") or folder.name < CHAIN_START:
            continue
        meta = folder / "Long video.geiru.json"
        export = folder / "Long video.mp4"
        if not meta.is_file() or not export.is_file():
            continue
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if data.get("model") != "triprism_w6a8":
            continue
        shot = int(data.get("shot_number") or 0)
        if shot >= min_shot:
            mtime = export.stat().st_mtime
            if best is None or mtime > best[0]:
                best = (mtime, export, shot)
    return None if best is None else (best[1], best[2])


def desktop_pids(rows):
    return [
        pid for pid, command in rows
        if "geiru_desktop.py" in command.lower() and "geiru_app_engine.py" not in command.lower()
    ]


def build_remaining(still: Path, from_index: int) -> None:
    """from_index is 0-based into the full 10 prompts (8->index 8 for shots 9-10)."""
    full = json.loads(FULL.read_text(encoding="utf-8"))
    prompts = full["prompts"][from_index:]
    if not prompts:
        raise SystemExit("no remaining prompts")
    first_n = from_index + 1
    text0 = prompts[0]
    text0 = text0.replace(
        "<Picture 1> is the project's original visual reference for <Subject 1> and <Subject 2>.",
        f"<Picture 1> is the first frame of [Shot {first_n}], showing <Subject 1> at the exact end pose "
        "of the previous clip.",
        1,
    )
    text0 = text0.replace(
        "<Picture 1>: weak_reference - face and body likeness only; continue from the prior end state.",
        f"<Picture 1> ([Shot {first_n}] first frame): fully_preserved - opening pose matches the previous end frame.",
        1,
    )
    text0 = text0.replace(
        "[reference generation + audio reference] One continuous static wide shot.",
        "[keyframe completion + reference generation + audio reference] One continuous static wide shot from the previous end frame.",
        1,
    )
    text0 = text0.replace(
        "[reference generation + audio reference] One continuous shot with a slow zoom in.",
        "[keyframe completion + reference generation + audio reference] One continuous shot with a slow zoom in from the previous end frame.",
        1,
    )
    text0 = text0.replace(
        "[reference generation + audio reference] One continuous shot with a slow zoom out.",
        "[keyframe completion + reference generation + audio reference] One continuous shot with a slow zoom out from the previous end frame.",
        1,
    )
    text0 = text0.replace(
        "[reference generation + audio reference] One continuous shot that eases back just enough to show her feet.",
        "[keyframe completion + reference generation + audio reference] One continuous shot that eases back just enough to show her feet from the previous end frame.",
        1,
    )
    text0 = text0.replace(
        "The shot begins from the previous clip's exact end pose and framing:",
        "The shot begins from <Picture 1>:",
        1,
    )
    prompts[0] = text0
    if "pelvis stays planted" not in prompts[0]:
        raise SystemExit("planted language missing from rebuilt prompts; rebuild full JSON first")
    data = {
        "name": f"Custom dialogue {first_n}-10 (pelvis planted, forced)",
        "source": str(still.resolve()),
        "references": full["references"],
        "prompts": prompts,
        "frames": 277,
        "audio_mode": "generated",
        "model": "triprism_w6a8",
        "sparse_start_percent": 0.25,
    }
    OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
    log(f"wrote {OUT} with {len(prompts)} prompts from shot {first_n}")


def main():
    if not FULL.is_file():
        raise SystemExit(f"missing {FULL}")
    log("force switch: wait for shot >=8 export, then on next idle start planted 9-10")
    saw_eight = False
    while True:
        found = latest_chain_export(8)
        rows = command_lines()
        busy = renderer_busy(rows)
        if found:
            saw_eight = True
        # Once shot 8 exists, take over at the first idle (end of 8 or if queue somehow pauses)
        if saw_eight and not busy:
            export, shot = found
            time.sleep(10)
            rows = command_lines()
            if renderer_busy(rows):
                log("busy again; waiting for true idle")
                time.sleep(15)
                continue
            STILLS.mkdir(parents=True, exist_ok=True)
            still = STILLS / f"custom-dialogue-after-shot{shot}-end.png"
            ffmpeg = str(FFMPEG) if FFMPEG.is_file() else "ffmpeg"
            subprocess.run(
                [ffmpeg, "-y", "-sseof", "-0.1", "-i", str(export), "-frames:v", "1", str(still)],
                check=True, capture_output=True, text=True,
            )
            # shot 8 done -> remaining indices 8,9 = clips 9-10
            build_remaining(still, from_index=8)
            for pid in desktop_pids(rows):
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, text=True)
                log(f"closed desktop {pid}")
            time.sleep(3)
            env = os.environ.copy()
            env["GEIRU_SPARSE_START"] = "0.25"
            subprocess.Popen(
                [str(PYTHONW), str(DESKTOP), "--queue-project", str(OUT), "--start-queue"],
                cwd=str(ROOT),
                env=env,
            )
            log(f"started planted shots 9-10 from {still}")
            return
        log(f"waiting (shot8={'yes' if found else 'no'} saw8={saw_eight} busy={busy})")
        time.sleep(20)


if __name__ == "__main__":
    main()
