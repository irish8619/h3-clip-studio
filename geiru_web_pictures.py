"""Phone picture maker: tick photos from the photo library, describe the picture, make one still.

It runs the same engine as the desktop "Make a picture" window, one picture at a
time. The engine takes the shared one-job-at-a-time lock itself, so a video shot
and a picture never use the graphics card together.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import quote
from uuid import uuid4

from PIL import Image, UnidentifiedImageError

import geiru_still as still

RUNTIME = Path(r"C:\AI\Comfy-runtime-cu130\Scripts\python.exe")
STILL_NAME = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}-[0-9a-f]{4}\.png")
PROMPT_LIMIT = 4000
PHOTO_LIMIT = 64 * 1024**2
LOCK_TAKEN = "Another long video is already rendering"
# Engine status lines the phone may show. Anything else could contain a local path.
STAGES = ("Preparing", "Loading", "Reading", "Drawing", "Finishing", "Saving", "The renderer is still working",
          "Starting", "Waiting")
RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{n}" for n in range(1, 10)), *(f"LPT{n}" for n in range(1, 10))}


class PictureMaker:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.library = self.root / "Photo library"
        self.stills = self.root / "clips" / "Stills"
        self.work = self.root / "session" / "web-pictures"
        self.engine = self.root / "geiru_still.py"
        self.python = str(RUNTIME) if RUNTIME.is_file() else sys.executable
        self.retry_seconds = 2.0
        self._mutex = threading.Lock()
        self._job = None
        self._thread = None

    # Library ----------------------------------------------------------------------------------

    def _folder(self, name) -> Path:
        """The library itself for "", otherwise one of its direct subfolders."""
        if name == "":
            return self.library
        if isinstance(name, str) and self.library.is_dir():
            for folder in self.library.iterdir():
                if folder.is_dir() and folder.name == name:
                    return folder
        raise ValueError("Choose a photo folder from the list.")

    def photo(self, folder, name) -> Path | None:
        """A library photo by its listed folder and filename, or None."""
        try:
            directory = self._folder(folder)
        except ValueError:
            return None
        return next((path for path in still.library_photos(directory) if path.name == name), None)

    def add_photo(self, folder, temp: Path, filename) -> str:
        """Move one uploaded photo into a library folder under a safe, unused filename."""
        directory = self._folder(folder)
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", Path(str(filename)).name).strip(" .")
        suffix = Path(name).suffix.lower()
        stem = Path(name).stem[:80].strip(" .")
        if not stem or stem.upper() in RESERVED:
            stem = "Photo"
        if suffix not in still.PHOTO_SUFFIXES:
            raise ValueError("Choose a photo: JPEG, PNG, HEIC or WebP.")
        try:
            with Image.open(temp) as image:
                if image.width * image.height > 100_000_000:
                    raise ValueError("Use a photo under 100 megapixels.")
                image.verify()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
            raise ValueError("This photo could not be opened. Try a JPEG, PNG or HEIC.") from None
        directory.mkdir(parents=True, exist_ok=True)
        target, number = directory / (stem + suffix), 1
        while target.exists():
            number += 1
            target = directory / f"{stem} ({number}){suffix}"
        shutil.move(str(temp), str(target))
        return target.name

    # State ------------------------------------------------------------------------------------

    def state(self) -> dict:
        folders = [{"name": "" if folder == self.library else folder.name,
                    "label": "Photo library" if folder == self.library else folder.name,
                    "photos": [path.name for path in still.library_photos(folder)]}
                   for folder in still.library_folders(self.library)]
        with self._mutex:
            job = self._public(self._job)
        return {"folders": folders, "max": still.MAX_PICTURES, "default": still.DEFAULT_PICTURES,
                "shapes": [{"id": key, "label": label} for key, (label, _, _) in still.SHAPES.items()],
                "time_hints": [list(item) for item in still.TIME_HINTS], "prompt_limit": PROMPT_LIMIT, "job": job}

    @staticmethod
    def _public(job):
        if job is None:
            return None
        result = {"id": job["id"], "status": job["status"], "message": job["message"], "step": job["step"],
                  "steps": job["steps"], "photos": job["photos"],
                  "seconds": int((job["ended"] or time.monotonic()) - job["started"]), "picture": None}
        if job["picture"]:
            address = "pictures/" + quote(job["picture"])
            result["picture"] = {"name": job["picture"], "url": "/gallery/file/" + address,
                                 "thumb": "/gallery/thumb/" + address}
        return result

    def _update(self, job, **changes):
        with self._mutex:
            job.update(changes)

    # Making -----------------------------------------------------------------------------------

    def start(self, folder, names, prompt, shape, same_person) -> dict:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Describe the picture first.")
        if len(prompt) > PROMPT_LIMIT:
            raise ValueError(f"Keep the description under {PROMPT_LIMIT} characters.")
        if shape not in still.SHAPES:
            raise ValueError("Choose a picture shape from the list.")
        if type(same_person) is not bool:
            raise ValueError("Say whether the photos all show one person.")
        available = {path.name: path for path in still.library_photos(self._folder(folder))}
        if not isinstance(names, list) or len(names) > still.MAX_PICTURES:
            raise ValueError(f"Choose up to {still.MAX_PICTURES} photos.")
        if len(set(map(str, names))) != len(names) or any(name not in available for name in names):
            raise ValueError("Some ticked photos are no longer in the library. Tick the photos again.")
        if not self.engine.is_file():
            raise RuntimeError("The picture engine is missing on this PC.")
        with self._mutex:
            if self._job is not None and self._job["status"] == "running":
                raise RuntimeError("A picture is already being made. Wait for it to finish.")
            job = {"id": uuid4().hex, "status": "running", "step": 0, "steps": still.STEPS, "photos": len(names),
                   "message": "Starting. The first picture also loads the model.", "picture": None,
                   "started": time.monotonic(), "ended": None}
            self._job = job
            self._thread = threading.Thread(target=self._run, name="geiru-web-picture", daemon=True, args=(
                job, prompt.strip(), [str(available[name]) for name in names], shape, same_person))
            self._thread.start()
            return self._public(job)

    def _run(self, job, prompt, photos, shape, same_person):
        code, output, problem = -1, None, ""
        try:
            for attempt in range(3):
                code, output, problem = self._engine(job, prompt, photos, shape, same_person)
                # The video queue briefly probes the same lock; a real video holds it far longer.
                if code == 0 or LOCK_TAKEN not in problem or attempt == 2:
                    break
                self._update(job, message="Waiting for the graphics card.")
                time.sleep(self.retry_seconds)
        except Exception as error:
            code, problem = -1, str(error)
        saved = (code == 0 and output is not None and STILL_NAME.fullmatch(output.name)
                 and output.is_file() and output.parent == self.stills)
        if saved:
            self._update(job, status="done", picture=output.name, step=job["steps"], ended=time.monotonic(),
                         message="Your picture is saved.")
            return
        try:  # The reason stays on this PC; it can contain local paths.
            self.work.mkdir(parents=True, exist_ok=True)
            (self.work / "last-error.txt").write_text(problem or f"exit code {code}", encoding="utf-8")
        except OSError:
            pass
        self._update(job, status="failed", step=0, ended=time.monotonic(), message=(
            "A video is rendering right now. Try again when the current shot finishes."
            if LOCK_TAKEN in problem else "The picture did not finish. Nothing was changed. Try again."))

    def _engine(self, job, prompt, photos, shape, same_person):
        code, output, problem = -1, None, ""
        self.work.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="picture-", dir=self.work) as temporary:
            prompt_file = Path(temporary) / "prompt.txt"
            prompt_file.write_text(prompt, encoding="utf-8")
            photos_file = Path(temporary) / "photos.json"
            photos_file.write_text(json.dumps(photos), encoding="utf-8")
            command = [self.python, "-u", str(self.engine), "--prompt-file", str(prompt_file),
                       "--pictures-file", str(photos_file), "--shape", shape,
                       "--same-person" if same_person else "--no-same-person"]
            environment = os.environ.copy()
            environment["PYTHONIOENCODING"] = "utf-8"
            with subprocess.Popen(command, cwd=self.root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                  env=environment,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
                for raw in process.stdout:
                    line = raw.strip()
                    if line.startswith("OUTPUT "):
                        output = Path(line[7:].strip().strip('"')).resolve()
                    elif line.startswith("ERROR "):
                        problem = line[6:]
                    elif match := re.fullmatch(r"PROGRESS (\d+)/(\d+)", line):
                        self._update(job, step=int(match[1]), steps=int(match[2]),
                                     message=f"Drawing the picture: step {match[1]} of {match[2]}.")
                    elif line.startswith("STATUS ") and line[7:].startswith(STAGES):
                        self._update(job, message=line[7:].split(":")[0][:120])
                code = process.wait()
        return code, output, problem

    # Results ----------------------------------------------------------------------------------

    def use_as_start(self, name, uploads: Path) -> str:
        """Copy a finished picture into the phone uploads so a video can start from it. Returns its upload ID."""
        if not isinstance(name, str) or not STILL_NAME.fullmatch(name) or not (self.stills / name).is_file():
            raise ValueError("This picture is no longer available.")
        uploads.mkdir(parents=True, exist_ok=True)
        target = uploads / ("p" + uuid4().hex + ".png")
        shutil.copyfile(self.stills / name, target)
        return target.name
