"""After custom-dialogue finishes: same seed A/B (baseline vs Enhancer Epoch5 @0.5), then side-by-side MP4."""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
CLIPS = ROOT / "clips" / "Long videos"
COMPARE = ROOT / "clips" / "Comparisons"
LOG = ROOT / "session" / "queue-projects" / "up-next.log"
QUEUE = ROOT / "session" / "queue-projects" / "custom-dialogue-1-10.json"
PYTHON = Path(r"C:\AI\Comfy-runtime-cu130\Scripts\python.exe")
ENGINE = ROOT / "geiru_app_engine.py"
FFMPEG = Path(
    r"C:\Users\irish\AppData\Local\Microsoft\WinGet\Packages"
    r"\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
)
ENHANCER = "MiniMaxH3_Enhancer_minimaxh3_3432130_epoch_5.safetensors"
STRENGTH = "0.5"
SEED = 410310042026
FRAMES = 192  # faster A/B; far-face still shows after zoom-out
ZOOM_MARKER = "custom-dialogue"  # not used; wait for desktop idle + shot 10 of couch project
START_STILL = ROOT / "clips" / "Stills" / "2026-12-09 20-00-32-ef25.png"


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
        if "geiru_app_engine.py" in lowered:
            return True
    try:
        with urllib.request.urlopen("http://127.0.0.1:8227/queue", timeout=5) as response:
            payload = json.loads(response.read().decode())
    except (OSError, json.JSONDecodeError, TimeoutError):
        return True
    return bool(payload.get("queue_running") or payload.get("queue_pending"))


def custom_dialogue_done() -> bool:
    """True when the custom-dialogue chain (started ~14:38 from couch still) reached shot 10."""
    if not CLIPS.is_dir():
        return False
    for folder in sorted(CLIPS.iterdir(), key=lambda p: p.name, reverse=True):
        if not folder.name.startswith("2026-12-10"):
            continue
        # custom-dialogue began at 14-38-03
        if folder.name < "2026-12-10 14-38-00":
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
        frames = int(data.get("frames") or 0)
        # 10 clips at 277: usable ~260 + 9*238 ≈ 2400
        if shot >= 10 and frames >= 2000:
            return True
    return False


def desktop_on_custom(rows) -> bool:
    for _, command in rows:
        if "custom-dialogue-1-10.json" in command.lower():
            return True
    return False


def write_prompt_and_refs(work: Path) -> tuple[Path, Path]:
    data = json.loads(QUEUE.read_text(encoding="utf-8"))
    prompt = data["prompts"][0]  # shot 1 zoom-out — face goes from close to far
    prompt_path = work / "prompt.txt"
    prompt_path.write_text(prompt, encoding="utf-8")
    refs = {
        "subject": data["references"]["subject"],
        "pictures": data["references"]["pictures"],
        "picture_roles": data["references"]["picture_roles"],
        "videos": [],
        "audios": data["references"]["audios"],
    }
    refs_path = work / "references.json"
    refs_path.write_text(json.dumps(refs), encoding="utf-8")
    return prompt_path, refs_path


def run_variant(label: str, work: Path, prompt_path: Path, refs_path: Path, enhancer: bool) -> Path:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["GEIRU_SPARSE_START"] = "0"  # flat sparse for fair speed/quality A/B
    if enhancer:
        env["GEIRU_EXTRA_LORA"] = ENHANCER
        env["GEIRU_EXTRA_LORA_STRENGTH"] = STRENGTH
    else:
        env.pop("GEIRU_EXTRA_LORA", None)
        env.pop("GEIRU_EXTRA_LORA_STRENGTH", None)

    out_log = work / f"{label}.log"
    cmd = [
        str(PYTHON), "-u", str(ENGINE),
        "--source", str(START_STILL),
        "--frames", str(FRAMES),
        "--prompts-file", str(prompt_path),
        "--references-file", str(refs_path),
        "--seed", str(SEED),
        "--model", "triprism_w6a8",
        "--audio-mode", "generated",
    ]
    log(f"starting {label} enhancer={enhancer} seed={SEED} frames={FRAMES}")
    with out_log.open("w", encoding="utf-8") as stream:
        proc = subprocess.run(cmd, cwd=str(ROOT), env=env, stdout=stream, stderr=subprocess.STDOUT, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"{label} failed; see {out_log}")
    # Engine prints OUTPUT path
    text = out_log.read_text(encoding="utf-8", errors="replace")
    video = None
    for line in text.splitlines():
        if line.startswith("OUTPUT "):
            video = Path(line[7:].strip().strip('"'))
    if video is None or not video.is_file():
        raise SystemExit(f"{label} produced no OUTPUT path; see {out_log}")
    dest = work / f"{label}.mp4"
    dest.write_bytes(video.read_bytes())
    log(f"saved {dest} from {video}")
    return dest


def side_by_side(left: Path, right: Path, out: Path) -> None:
    if not FFMPEG.is_file():
        # fallback to PATH
        ffmpeg = "ffmpeg"
    else:
        ffmpeg = str(FFMPEG)
    # Scale to same height and hstack; use left audio.
    # Avoid drawtext on Windows — ffmpeg 9 can crash (0xC0000005) without a reliable font path.
    # Layout: LEFT = A baseline (no enhancer), RIGHT = B Enhancer Epoch5 @ 0.5
    filter_complex = (
        "[0:v]scale=-2:720[v0];[1:v]scale=-2:720[v1];[v0][v1]hstack=inputs=2[v]"
    )
    cmd = [
        ffmpeg, "-y",
        "-i", str(left),
        "-i", str(right),
        "-filter_complex", filter_complex,
        "-map", "[v]",
        "-map", "0:a?",
        "-c:v", "libx264", "-crf", "18", "-preset", "fast",
        "-c:a", "aac", "-shortest",
        str(out),
    ]
    log(f"building side-by-side {out}")
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    log(f"wrote comparison {out}")


def main():
    if not QUEUE.is_file() or not START_STILL.is_file():
        raise SystemExit("missing queue or start still")
    log("face enhancer A/B: waiting for custom-dialogue 1-10 to finish and GPU idle")
    while True:
        rows = command_lines()
        busy = renderer_busy(rows)
        done = custom_dialogue_done()
        on_custom = desktop_on_custom(rows)
        if done and not busy:
            # Give desktop a moment to finish export; close custom desktop if still open
            time.sleep(15)
            rows = command_lines()
            if renderer_busy(rows):
                log("busy again after done check; waiting")
                time.sleep(30)
                continue
            for pid, command in rows:
                if "geiru_desktop.py" in command.lower() and "custom-dialogue" in command.lower():
                    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                                   capture_output=True, text=True)
                    log(f"closed custom desktop {pid}")
            break
        log(f"waiting (done={done} busy={busy} custom_desktop={on_custom})")
        time.sleep(60)

    stamp = time.strftime("%Y%m%d-%H%M%S")
    work = COMPARE / f"face-enhancer-ab-{stamp}"
    work.mkdir(parents=True, exist_ok=True)
    prompt_path, refs_path = write_prompt_and_refs(work)

    # Ensure GPU free
    time.sleep(5)
    baseline = run_variant("A-baseline", work, prompt_path, refs_path, enhancer=False)
    enhanced = run_variant("B-enhancer", work, prompt_path, refs_path, enhancer=True)
    out = work / "SIDE-BY-SIDE-baseline-vs-enhancer.mp4"
    side_by_side(baseline, enhanced, out)
    # Also copy to a stable easy path
    easy = COMPARE / "LATEST-face-enhancer-side-by-side.mp4"
    easy.write_bytes(out.read_bytes())
    log(f"DONE watch: {easy}")
    log(f"DONE folder: {work}")


if __name__ == "__main__":
    main()
