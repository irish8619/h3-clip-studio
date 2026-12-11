"""After the bench video's exact export exists and nothing is rendering, start the mattress video.

This process never touches the renderer while a shot or an export is still running.
"""
import json
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
CLIPS = ROOT / "clips" / "Long videos"
LOG = ROOT / "session" / "queue-projects" / "up-next.log"
PYTHONW = Path(r"C:\AI\Comfy-runtime-cu130\Scripts\pythonw.exe")
DESKTOP = ROOT / "geiru_desktop.py"
MATTRESS = ROOT / "session" / "queue-projects" / "mattress-video.json"
STARTED = time.time()


def log(message):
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
        done = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                              capture_output=True, text=True, timeout=30)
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


def renderer_busy(rows):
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
    return bool(payload.get("queue_running"))


def bench_export_ready():
    if not CLIPS.is_dir():
        return False
    for folder in CLIPS.iterdir():
        if not folder.is_dir():
            continue
        meta = folder / "Long video.geiru.json"
        export = folder / "Planned video.mp4"
        if not meta.is_file() or not export.is_file():
            continue
        if export.stat().st_mtime < STARTED:
            continue
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if data.get("shot_number") == 91 and int(data.get("frames") or 0) >= 20000:
            return export
    return None


def desktop_pids(rows):
    found = []
    for pid, command in rows:
        lowered = command.lower()
        if "geiru_desktop.py" in lowered and "geiru_app_engine.py" not in lowered:
            found.append(pid)
    return found


def main():
    log("waiting for the bench video to finish before starting the mattress video")
    while True:
        export = bench_export_ready()
        rows = command_lines()
        if export and not renderer_busy(rows):
            time.sleep(20)
            rows = command_lines()
            if renderer_busy(rows) or not bench_export_ready():
                log("busy again after the export appeared; still waiting")
                time.sleep(60)
                continue
            for pid in desktop_pids(rows):
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                               capture_output=True, text=True)
                log(f"closed idle desktop {pid}")
            time.sleep(3)
            subprocess.Popen([str(PYTHONW), str(DESKTOP), "--queue-project", str(MATTRESS), "--start-queue"],
                             cwd=str(ROOT))
            log(f"started mattress video after {export}")
            return
        time.sleep(60)


if __name__ == "__main__":
    main()
