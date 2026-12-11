"""Persistent, single-worker web queue for the existing Geiru command-line engine.

Pausing finishes the current shot. Restarting never retries unfinished work until
resume is requested. Only confirmed OUTPUT receipts advance a queue checkpoint.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import quote
import uuid

import psutil

from geiru_references import ReferenceSet
from geiru_models import MODEL_LABELS
from geiru_web_export import export_video, normalize_plan_id, target_frames

FRAME_CHOICES = (141, 192, 243, 277, 294, 345)
PHOTO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
QUIET_SECONDS = 30.0
POLL_SECONDS = 3.0
H3_PORT = 8206
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _h3_listening():
    """Whether any program accepts connections on the H3 port. None when Windows will not say.

    Windows takes about two seconds to refuse a connection to a closed local port,
    longer than the queue probe waits, so a stopped server looked like one that
    could not be confirmed idle. The listener table answers at once.
    """
    try:
        return any(connection.status == psutil.CONN_LISTEN and connection.laddr
                   and connection.laddr.port == H3_PORT for connection in psutil.net_connections(kind="tcp"))
    except (psutil.Error, OSError):
        return None


def normalize_audio_mode(value):
    """An omitted choice inherits a continuation's saved sound settings."""
    if value is None or value in ("auto", "inherit"):
        return None
    if value not in ("generated", "reduce_voices", "silent"):
        raise ValueError("Choose generated sound, reduced voices, or silent.")
    return value


def normalize_model(value):
    if value is None or value in ("auto", "inherit"):
        return None
    if not isinstance(value, str) or value not in MODEL_LABELS:
        raise ValueError("Choose an available video model.")
    return value


def source_model(source, model=None):
    model = normalize_model(model)
    if model is None and Path(source).suffix.lower() == ".mp4":
        from geiru_project import load_timeline
        model = getattr(load_timeline(source), "model", "triprism")
    return normalize_model(model) or "triprism"


class JobRunner:
    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.directory = self.root / "session" / "web-jobs"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.state_file = self.directory / "queue.json"
        self._mutex = threading.RLock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread = None
        self._process = None
        self._owner = None
        self._desktop_cache = {"busy": True, "message": "Checking desktop activity."}
        self._desktop_checked = float("-inf")
        self._last_busy = time.monotonic()
        self._desktop_seen = False
        self._records = self._load()

    def _load(self):
        records = []
        if self.state_file.exists():
            try:
                data = json.loads(self.state_file.read_text(encoding="utf-8"))
                if data.get("version") != 1 or not isinstance(data.get("jobs"), list):
                    raise ValueError("Unknown queue format")
                for job in data["jobs"]:
                    if (not isinstance(job, dict) or not re.fullmatch(r"[a-f0-9]{32}", job["id"])
                            or not isinstance(job["prompts"], list) or not job["prompts"]
                            or any(not isinstance(p, str) or not p.strip() for p in job["prompts"])
                            or type(job["completed"]) is not int
                            or not 0 <= job["completed"] <= len(job["prompts"])
                            or job["frames"] not in FRAME_CHOICES
                            or not isinstance(job["source"], str)
                            or job["status"] not in {"queued", "waiting", "running", "pausing",
                                                      "paused", "failed", "interrupted", "completed"}):
                        raise ValueError("Invalid saved job")
                    if job.get("references") is not None:
                        ReferenceSet.from_dict(job["references"])
                    if "audio_mode" in job:
                        job["audio_mode"] = normalize_audio_mode(job["audio_mode"])
                    if "model" in job:
                        job["model"] = normalize_model(job["model"])
                    if job.get("target_seconds") is not None:
                        target_frames(job["target_seconds"])
                    if job.get("plan_id") is not None:
                        job["plan_id"] = normalize_plan_id(job["plan_id"])
                    exporting = job.get("target_seconds") is not None and job["completed"] == len(job["prompts"])
                    if exporting and job["status"] == "completed" and not job.get("export_run_id"):
                        job.update(status="interrupted", message="Resume explicitly to finish the viewing export.")
                    if job["status"] not in {"completed", "failed", "paused", "interrupted"}:
                        job.update(status="interrupted", message="Service restarted. Resume explicitly to finish the viewing export." if exporting else "Service restarted. Resume explicitly to retry the unfinished shot.",
                                   step=0, pause=False)
                    records.append(job)
            except (OSError, ValueError, KeyError, TypeError) as error:
                raise RuntimeError("The saved web queue is unreadable; preserve queue.json and restore it before starting.") from error
        return records

    @staticmethod
    def _lock_file(path):
        """Use the same Windows byte-lock primitive as photo_video_chain.single_run."""
        import msvcrt
        handle = path.open("a+b")
        try:
            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            return handle
        except BaseException:
            handle.close()
            raise

    @staticmethod
    def _unlock_file(handle):
        import msvcrt
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        finally:
            handle.close()

    def start(self):
        """Acquire queue ownership and synchronously launch exactly one daemon worker."""
        with self._mutex:
            if self._thread is not None:
                if self._stop.is_set():
                    raise RuntimeError("This job runner has been closed.")
                return
            if self._stop.is_set():
                raise RuntimeError("This job runner has been closed.")
            try:
                self._owner = self._lock_file(self.directory / "runner.lock")
            except OSError as error:
                raise RuntimeError("Another web job runner already owns this queue.") from error
            try:
                # Re-read only after ownership: another runner may have advanced
                # the queue since this object was constructed.
                self._records = self._load()
                self._save()
                self._thread = threading.Thread(target=self._run, name="geiru-web-jobs", daemon=True)
                self._thread.start()
            except BaseException:
                self._unlock_file(self._owner)
                self._owner = None
                self._thread = None
                raise

    def close(self):
        """Stop accepting work; let an active CLI finish without interrupting the GPU."""
        self._stop.set()
        self._wake.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2)
        # A running worker retains ownership until its engine has safely finished.

    def _save(self):
        pending = self.state_file.with_suffix(".json.tmp")
        with pending.open("w", encoding="utf-8") as stream:
            json.dump({"version": 1, "jobs": self._records}, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        # Windows briefly denies replacement while a restarting server reads
        # the old snapshot. Keep atomic replacement and retry that short overlap.
        for attempt in range(10):
            try:
                os.replace(pending, self.state_file)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.025)

    def submit(self, source: Path, references: ReferenceSet | None, frames: int, prompts: list[str], *, request_id=None,
               target_seconds=None, plan_id=None, audio_mode=None, model=None):
        source = Path(source).resolve()
        if not source.is_file() or source.suffix.lower() not in PHOTO_EXTENSIONS | {".mp4"}:
            raise ValueError("Choose a photo or a saved Geiru MP4.")
        if type(frames) is not int or frames not in FRAME_CHOICES:
            raise ValueError("Choose an available native frame length.")
        if not isinstance(prompts, list) or not prompts or any(not isinstance(p, str) or not p.strip() for p in prompts):
            raise ValueError("Enter at least one nonempty shot prompt.")
        if references is not None and not isinstance(references, ReferenceSet):
            raise ValueError("Invalid people and reference settings.")
        if target_seconds is not None:
            target_seconds = target_frames(target_seconds) / 24
        plan_id = normalize_plan_id(plan_id)
        audio_mode = normalize_audio_mode(audio_mode)
        model = source_model(source, model)
        if request_id is not None:
            try:
                request_id = uuid.UUID(str(request_id)).hex
            except ValueError:
                raise ValueError("The request ID is invalid. Reload the phone app and try again.") from None
        selection = references.to_dict(lambda p: str(Path(p).resolve())) if references is not None else None
        with self._mutex:
            if self._stop.is_set():
                raise RuntimeError("This job runner has been closed.")
            if self._owner is None:
                raise RuntimeError("Start the job runner before submitting work.")
            if request_id is not None:
                existing = next((j for j in self._records if j["id"] == request_id), None)
                if existing:
                    if (existing["source"], existing["references"], existing["frames"], existing["prompts"],
                            existing.get("target_seconds"), existing.get("plan_id"),
                            normalize_audio_mode(existing.get("audio_mode")),
                            source_model(Path(existing["source"]), existing.get("model"))) != (
                            str(source), selection, frames, prompts, target_seconds, plan_id, audio_mode, model):
                        raise ValueError("A different queue already used this request ID.")
                    return request_id
            job = {"id": request_id or uuid.uuid4().hex, "source": str(source), "output": None,
                   "references": selection, "model": model,
                   "frames": frames, "prompts": list(prompts), "completed": 0, "step": 0,
                   "status": "queued", "message": "Queued.", "pause": False}
            if target_seconds is not None:
                job["target_seconds"] = target_seconds
            if plan_id is not None:
                job["plan_id"] = plan_id
            if audio_mode is not None:
                job["audio_mode"] = audio_mode
            self._records.append(job)
            try:
                self._save()
            except BaseException:
                self._records.remove(job)
                raise
            self._wake.set()
            return job["id"]

    @staticmethod
    def _public(job):
        total = len(job["prompts"])
        fraction = 1.0 if job["status"] == "completed" else min(0.95, job.get("step", 0) / 8 * 0.9)
        progress = 100.0 if job["status"] == "completed" else min(99.9, (job["completed"] + fraction) / total * 100)
        result = {"id": job["id"], "status": job["status"], "completed": job["completed"],
                  "total": total, "progress": round(progress, 1), "message": job["message"],
                  "model": job.get("model", "triprism")}
        if job.get("target_seconds") is not None:
            result["target_seconds"] = job["target_seconds"]
            run = job.get("export_run_id", "")
            if (job["status"] == "completed" and isinstance(run, str)
                    and re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}-[0-9a-f]{8}", run)):
                result["export_url"] = "/export/" + quote(run, safe="")
        return result

    def jobs(self):
        with self._mutex:
            return [self._public(job) for job in self._records]

    def action(self, job_id, action, *, model=None):
        if action not in {"pause", "resume"}:
            raise ValueError("Action must be pause or resume.")
        model = normalize_model(model)
        if model is not None and action != "resume":
            raise ValueError("Choose a model when resuming a paused queue.")
        with self._mutex:
            if self._stop.is_set() or self._owner is None:
                raise RuntimeError("The job runner is not running.")
            job = next((j for j in self._records if j["id"] == job_id), None)
            if job is None:
                raise KeyError(job_id)
            if job["status"] == "completed":
                raise ValueError("This queue is already complete.")
            if model is not None:
                if (model != job.get("model")
                        and job["status"] not in {"paused", "failed", "interrupted"}):
                    raise ValueError("Pause this queue before changing its video model.")
                job["model"] = model
            if action == "pause":
                job["pause"] = True
                if job["status"] in {"running", "pausing"}:
                    job.update(status="pausing", message="Finishing this shot, then pausing.")
                else:
                    job.update(status="paused", message="Paused. Resume when ready.")
            else:
                job["pause"] = False
                if job["status"] == "pausing":
                    job.update(status="running", message="Continuing the current shot.")
                elif job["status"] not in {"running", "queued", "waiting"}:
                    job.update(status="queued", message="Queued to resume from the last confirmed video.", step=0)
            self._save()
            self._wake.set()
            return self._public(job)

    def _activity(self):
        desktop_open, external_engine = False, False
        own_pid = self._process.pid if self._process is not None else None
        try:
            for process in psutil.process_iter(["pid", "name"]):
                if process.pid in {os.getpid(), own_pid} or "python" not in (process.info["name"] or "").lower():
                    continue
                try:
                    scripts = {Path(arg).name.lower() for arg in process.cmdline() if arg.lower().endswith(".py")}
                except psutil.NoSuchProcess:
                    continue
                except psutil.AccessDenied:
                    return True, "Cannot verify background Python activity; waiting safely.", desktop_open
                desktop_open |= "geiru_desktop.py" in scripts
                external_engine |= bool(scripts & {"geiru_app_engine.py", "photo_video_chain.py"})
        except psutil.Error:
            return True, "Cannot verify desktop activity; waiting safely.", desktop_open
        if self._process is not None:
            return False, "The web queue is rendering.", desktop_open
        # Probe, then release: the CLI itself holds the shared lock for its whole shot.
        shared = self.root.parent / "Photo Video Tools" / "long-video.lock"
        shared_busy = False
        try:
            handle = self._lock_file(shared)
        except OSError:
            shared_busy = True
        else:
            self._unlock_file(handle)
        count, fetched = None, False
        # A server that is not running has no queue. Ask only when one is listening, or when that is unknown.
        if _h3_listening() is not False:
            try:
                with _LOCAL.open(f"http://127.0.0.1:{H3_PORT}/prompt", timeout=0.6) as response:
                    count = json.load(response).get("exec_info", {}).get("queue_remaining")
                    fetched = True
            except urllib.error.URLError as error:
                reason = error.reason
                if not (isinstance(reason, ConnectionRefusedError) or getattr(reason, "winerror", None) == 10061):
                    return True, "Cannot confirm the H3 queue is idle; waiting safely.", desktop_open
            except (OSError, ValueError):
                return True, "Cannot confirm the H3 queue is idle; waiting safely.", desktop_open
        if fetched and (type(count) is not int or count < 0):
            return True, "Cannot confirm the H3 queue is idle; waiting safely.", desktop_open
        if isinstance(count, int) and count > 0:
            return True, f"H3 reports {int(count)} active or queued render(s). Waiting for desktop work.", desktop_open
        if shared_busy:
            return True, "Another video renderer holds the shared GPU lock.", desktop_open
        if external_engine:
            return True, "Desktop video generation is active; waiting for it to finish.", desktop_open
        return False, "Desktop rendering is idle.", desktop_open

    def desktop(self):
        with self._mutex:
            now = time.monotonic()
            if now - self._desktop_checked < POLL_SECONDS:
                return dict(self._desktop_cache)
            busy, message, desktop_open = self._activity()
            if busy or (desktop_open and not self._desktop_seen):
                self._last_busy = now
            self._desktop_seen = desktop_open
            quiet = now - self._last_busy
            if not busy and self._process is None and quiet < QUIET_SECONDS:
                busy = True
                message = f"Waiting for a desktop quiet interval ({max(1, int(QUIET_SECONDS - quiet))}s)."
            self._desktop_cache = {"busy": bool(busy), "message": message}
            self._desktop_checked = now
            return dict(self._desktop_cache)

    def _update(self, job, **changes):
        with self._mutex:
            job.update(changes)
            self._save()

    def _render(self, job):
        if job.get("target_seconds") is not None and job["completed"] == len(job["prompts"]):
            self._export(job)
            return
        index = job["completed"]
        # Resolve old queues once, then persist the choice across every shot and restart.
        model = source_model(job["output"] or job["source"], job.get("model"))
        if job.get("model") != model:
            self._update(job, model=model)
        directory = self.directory / job["id"]
        directory.mkdir(exist_ok=True)
        prompt_file = directory / "prompt.txt"
        prompt_file.write_text(job["prompts"][index], encoding="utf-8")
        runtime = Path(r"C:\AI\Comfy-runtime-cu130\Scripts\python.exe")
        command = [str(runtime) if runtime.is_file() else sys.executable, "-u",
                   str(self.root / "geiru_app_engine.py"), "--source", job["output"] or job["source"],
                   "--frames", str(job["frames"]), "--prompts-file", str(prompt_file), "--model", model]
        audio_mode = normalize_audio_mode(job.get("audio_mode"))
        if audio_mode is not None:
            command += ["--audio-mode", audio_mode]
        # After the first successful shot, inherit its normalized snapshots. None
        # on the first shot also deliberately inherits a source timeline's selection.
        if index == 0 and job["references"] is not None:
            references_file = directory / "references.json"
            references_file.write_text(json.dumps(job["references"]), encoding="utf-8")
            command += ["--references-file", str(references_file)]
        environment = os.environ.copy()
        environment["PYTHONIOENCODING"] = "utf-8"
        output, lock_conflict = None, False
        self._update(job, status="pausing" if job["pause"] else "running", step=0,
                     message=f"Preparing shot {index + 1} of {len(job['prompts'])}.")
        with subprocess.Popen(command, cwd=self.root, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              encoding="utf-8", errors="replace", env=environment,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
            with self._mutex:
                self._process = process
                self._desktop_checked = float("-inf")
            try:
                for raw in process.stdout:
                    line = raw.strip()
                    if line.startswith("OUTPUT "):
                        output = Path(line[7:].strip().strip('"')).resolve()
                    elif "Another long video is already rendering" in line:
                        lock_conflict = True
                    elif match := re.fullmatch(r"PROGRESS (\d+)/8", line):
                        self._update(job, step=min(8, int(match[1])))
                    elif line.startswith("STATUS "):
                        # Engine messages can contain local paths; expose only known
                        # stage descriptions, never raw errors, prompt text or paths.
                        text = line[7:]
                        for prefix, message in (("Preparing", "Preparing references and motion context."),
                                ("Generating", "Generating picture and sound."),
                                ("Decoding", "Decoding picture and sound."),
                                ("Saving", "Saving the shot and continuation state."),
                                ("Assembling", "Assembling and verifying the cumulative video."),
                                ("Waiting", "Waiting for the active video renderer."),
                                ("Starting", "Starting the H3 server.")):
                            if text.startswith(prefix):
                                self._update(job, message=message)
                                break
                code = process.wait()
            finally:
                with self._mutex:
                    self._process = None
                    self._desktop_checked = float("-inf")
        if lock_conflict and code != 0:
            self._last_busy = time.monotonic()
            self._update(job, status="paused" if job["pause"] else "waiting", step=0,
                         message="Another renderer started first; waiting safely.")
            return
        if code != 0 or output is None or not output.is_file() or output.suffix.lower() != ".mp4" or not output.is_relative_to(self.root / "clips"):
            self._update(job, status="failed", step=0,
                         message="Shot did not finish. The previous video is safe. Resume explicitly to retry.")
            return
        completed = index + 1
        final = completed == len(job["prompts"])
        needs_export = final and job.get("target_seconds") is not None
        status = "completed" if final and not needs_export else "paused" if job["pause"] else "queued"
        self._update(job, completed=completed, output=str(output), step=0, status=status,
                     message="All shots are saved." if status == "completed" else "Paused after the finished shot." if status == "paused" else "All shots are saved; preparing the viewing export." if needs_export else "Shot saved; preparing the next shot.")

    def _export(self, job):
        """The final shot is already checkpointed; failures retry only this stage."""
        self._update(job, status="running", step=0, message="Preparing and verifying the exact-duration viewing export.")
        try:
            source = Path(job["output"]).resolve()
            owner = self.root / "clips" / "Long videos"
            if (source.parent.parent != owner or source.name != "Long video.mp4"
                    or not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2}-[0-9a-f]{8}", source.parent.name)):
                raise ValueError("Invalid export owner.")
            export_video(source, job["target_seconds"], plan_id=job.get("plan_id"))
        except Exception:
            self._update(job, status="failed", step=0,
                         message="All shots are safe. The viewing export failed; resume explicitly to retry only the export.")
            return
        self._update(job, status="completed", step=0, export_run_id=source.parent.name,
                     message="All shots and the exact-duration viewing export are saved.")

    def _run(self):
        try:
            while not self._stop.is_set():
                with self._mutex:
                    job = next((j for j in self._records if j["status"] in {"queued", "waiting"}), None)
                if job is not None:
                    if job.get("target_seconds") is not None and job["completed"] == len(job["prompts"]):
                        with self._mutex:
                            if job["status"] not in {"queued", "waiting"} or self._stop.is_set():
                                continue
                            self._update(job, status="running", step=0,
                                         message="Preparing the exact-duration viewing export.")
                        self._export(job)
                        continue
                    activity = self.desktop()
                    if activity["busy"]:
                        with self._mutex:
                            if job["status"] in {"queued", "waiting"} and job["message"] != activity["message"]:
                                self._update(job, status="waiting", message=activity["message"])
                    else:
                        with self._mutex:
                            if job["status"] not in {"queued", "waiting"} or self._stop.is_set():
                                continue
                            # Reserve before releasing the mutex so pause cannot race
                            # with launch and accidentally start an already-paused job.
                            self._update(job, status="running", step=0, message="Preparing the next shot.")
                        try:
                            self._render(job)
                        except Exception:
                            self._update(job, status="failed", step=0,
                                         message="Could not finish this shot. Resume explicitly to retry from the last confirmed video.")
                        continue
                self._wake.wait(1)
                self._wake.clear()
        finally:
            with self._mutex:
                for job in self._records:
                    if job["status"] in {"queued", "waiting", "running", "pausing"}:
                        job.update(status="interrupted", step=0, message="Service stopped. Resume explicitly to continue.")
                try:
                    self._save()
                finally:
                    if self._owner is not None:
                        self._unlock_file(self._owner)
                        self._owner = None
