"""Join approved, overlap-trimmed Geiru shots in the order they were rendered."""
from datetime import datetime
from pathlib import Path
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "Photo Video Tools"))
from photo_video_chain import assemble, prepare_part, streams, video_stream


def join(selected):
    paths = sorted(set(Path(p).resolve() for p in selected))
    # VHS can leave a silent intermediate next to the finished clip with audio.
    paths = [p for p in paths if p.with_stem(p.stem + "-audio") not in paths]
    if len(paths) < 2 or len({p.parent for p in paths}) != 1:
        raise ValueError("Choose at least two approved shots from the same chain folder.")
    videos = [video_stream(streams(p)) for p in paths]
    size = videos[0]["width"], videos[0]["height"]
    for v in videos:
        if (v["width"], v["height"]) != size or v.get("avg_frame_rate") != "24/1":
            raise ValueError("The shots must share the same frame size and 24 fps timing.")
    directory = ROOT / "clips" / "Joined videos"
    directory.mkdir(exist_ok=True, parents=True)
    final = directory / (datetime.now().strftime("Geiru %Y-%m-%d %H-%M-%S") + "-" + uuid4().hex[:6] + ".mp4")
    with tempfile.TemporaryDirectory(dir=directory) as stage:
        work = Path(stage)
        parts = []
        frames = 0
        for index, path in enumerate(paths):
            part = work / f"shot-{index:04}.mov"
            frames += prepare_part(path, part, *size, 0, None)
            parts.append(part)
        assemble(parts, work, final, frames)
    return final


if __name__ == "__main__":
    window = tk.Tk()
    window.withdraw()
    files = filedialog.askopenfilenames(parent=window, initialdir=ROOT / "clips",
        title="Choose the approved takes in one chain folder",
        filetypes=[("Shots with audio", "*-audio.mp4"), ("MP4 clips", "*.mp4")])
    if files:
        try:
            result = join(files)
            import os
            os.startfile(str(result))
        except (ValueError, OSError, RuntimeError) as error:
            messagebox.showerror("Could not join the shots", str(error), parent=window)
    window.destroy()
