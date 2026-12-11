"""Wait until the current Geiru shot finishes (renderer idle), then start custom-dialogue 1-10."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
LOG = ROOT / "session" / "queue-projects" / "up-next.log"
PYTHONW = Path(r"C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe")
DESKTOP = ROOT / "geiru_desktop.py"
QUEUE = ROOT / "session" / "queue-projects" / "custom-dialogue-1-10.json"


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
        if "geiru_app_engine.py" in lowered or (
            "ffmpeg" in lowered and "h3 clip studio" in lowered
        ):
            return True
    try:
        with urllib.request.urlopen("http://127.0.0.1:8227/queue", timeout=5) as response:
            payload = json.loads(response.read().decode())
    except (OSError, json.JSONDecodeError, TimeoutError) as error:
        log(f"renderer queue was not readable: {error}")
        return True
    return bool(payload.get("queue_running") or payload.get("queue_pending"))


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
    log("waiting for current clip to finish (renderer idle), then starting custom-dialogue 1-10")
    idle_streak = 0
    while True:
        rows = command_lines()
        busy = renderer_busy(rows)
        if not busy:
            idle_streak += 1
            log(f"renderer idle ({idle_streak}/2)")
            if idle_streak >= 2:
                time.sleep(8)
                rows = command_lines()
                if renderer_busy(rows):
                    idle_streak = 0
                    log("busy again; still waiting")
                    time.sleep(15)
                    continue
                for pid in desktop_pids(rows):
                    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                                   capture_output=True, text=True)
                    log(f"closed desktop {pid}")
                time.sleep(3)
                env = os.environ.copy()
                env["GEIRU_SPARSE_START"] = "0.25"
                subprocess.Popen(
                    [str(PYTHONW), str(DESKTOP), "--queue-project", str(QUEUE), "--start-queue"],
                    cwd=str(ROOT),
                    env=env,
                )
                log(f"started custom-dialogue 1-10 with GEIRU_SPARSE_START=0.25 from {QUEUE}")
                return
        else:
            idle_streak = 0
            log("still waiting (renderer busy / current clip running)")
        time.sleep(20)


if __name__ == "__main__":
    main()
