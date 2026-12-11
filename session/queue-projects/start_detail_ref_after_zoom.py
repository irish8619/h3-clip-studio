"""After the zoom-expose 10-clip queue finishes and nothing is rendering, start the detail-ref test.

Does not touch the renderer while a shot or export is still running.
Launches the 2-clip detail-ref queue with GEIRU_SPARSE_START=0.25 (dense-first).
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
LOG = ROOT / "session" / "queue-projects" / "up-next.log"
PYTHONW = Path(r"C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe")
DESKTOP = ROOT / "geiru_desktop.py"
QUEUE = ROOT / "session" / "queue-projects" / "detail-ref-test-2clip.json"
ZOOM_MARKER = "2026-12-10 12-38-52-6468cfe9"
ZOOM_SHOTS = 10
STARTED = time.time()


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
        lowered = command.lower()
        if "geiru_app_engine.py" in lowered or "ffmpeg" in lowered:
            return True
    try:
        with urllib.request.urlopen("http://127.0.0.1:8227/queue", timeout=5) as response:
            payload = json.loads(response.read().decode())
    except (OSError, json.JSONDecodeError, TimeoutError) as error:
        log(f"renderer queue was not readable: {error}")
        return True
    return bool(payload.get("queue_running") or payload.get("queue_pending"))


def zoom_export_ready():
    """Return the finished zoom-expose timeline path once shot 10 is saved."""
    if not CLIPS.is_dir():
        return None
    best = None
    for folder in CLIPS.iterdir():
        if not folder.is_dir():
            continue
        meta = folder / "Long video.geiru.json"
        export = folder / "Long video.mp4"
        if not meta.is_file() or not export.is_file():
            continue
        if export.stat().st_mtime < STARTED - 3600:
            # allow takes that began before this watcher, as long as they finish after
            pass
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        ref = str(data.get("reference") or "")
        if ZOOM_MARKER not in ref.replace("\\", "/"):
            continue
        shot = int(data.get("shot_number") or 0)
        if shot >= ZOOM_SHOTS:
            if best is None or export.stat().st_mtime > best[0]:
                best = (export.stat().st_mtime, export, shot)
    return None if best is None else best[1]


def zoom_desktop_running(rows) -> bool:
    for _, command in rows:
        if "geiru_desktop.py" in command.lower() and "zoom-expose-chain-1-10.json" in command.lower():
            return True
    return False


def desktop_pids(rows):
    found = []
    for pid, command in rows:
        lowered = command.lower()
        if "geiru_desktop.py" in lowered and "geiru_app_engine.py" not in lowered:
            found.append(pid)
    return found


def main():
    if not QUEUE.is_file():
        raise SystemExit(f"missing queue project: {QUEUE}")
    log("waiting for zoom-expose (10 shots) to finish before starting detail-ref test")
    while True:
        export = zoom_export_ready()
        rows = command_lines()
        busy = renderer_busy(rows)
        still_on_zoom = zoom_desktop_running(rows)
        if export and not busy and not still_on_zoom:
            time.sleep(20)
            rows = command_lines()
            if renderer_busy(rows) or zoom_desktop_running(rows) or not zoom_export_ready():
                log("busy again after zoom looked finished; still waiting")
                time.sleep(60)
                continue
            for pid in desktop_pids(rows):
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, text=True)
                log(f"closed idle desktop {pid}")
            time.sleep(3)
            env = os.environ.copy()
            env["GEIRU_SPARSE_START"] = "0.25"
            subprocess.Popen(
                [str(PYTHONW), str(DESKTOP), "--queue-project", str(QUEUE), "--start-queue"],
                cwd=str(ROOT),
                env=env,
            )
            log(f"started detail-ref test with GEIRU_SPARSE_START=0.25 after {export}")
            return
        if export and not busy and still_on_zoom:
            # Queue finished rendering; desktop may still be open for review. Close and continue.
            log(f"zoom export ready at {export}; closing zoom desktop to start detail-ref test")
            for pid in desktop_pids(rows):
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, text=True)
                log(f"closed zoom desktop {pid}")
            time.sleep(5)
            continue
        status = f"export={'yes' if export else 'no'} busy={busy} zoom_desktop={still_on_zoom}"
        log(f"still waiting ({status})")
        time.sleep(60)


if __name__ == "__main__":
    main()
