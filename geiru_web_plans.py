"""Frame-accurate queue planning and local draft storage for the phone app."""
from contextlib import closing
import json
import queue
import sqlite3
import threading
from uuid import UUID, uuid4

from geiru_app_engine import FRAME_CHOICES


def plan_key(value):
    try:
        return str(UUID(str(value)))
    except ValueError:
        raise ValueError("Open a valid video plan or start a new one.") from None


def shot_schedule(frames, seconds, base_frames=0, existing_shots=0):
    if type(frames) is not int or frames not in FRAME_CHOICES:
        raise ValueError("Choose an available shot length.")
    if type(seconds) is not int or seconds < 1:
        raise ValueError("Choose a positive target length in whole seconds.")
    target = seconds * 24
    if target <= base_frames:
        raise ValueError("Choose a finished runtime longer than the selected video.")
    # The Geiru engine trims 17 frames from its first shot and 39 from each
    # continuation. The export uses only the requested part of the last shot.
    later = frames - 39
    first = later if existing_shots else frames - 17
    count = 1 + (max(0, target - base_frames - first) + later - 1) // later
    if count > 160:
        raise ValueError(f"This would take {count} new shots. Choose longer shots or a shorter runtime to fit 160.")
    if existing_shots + count > 9999:
        raise ValueError("This plan would exceed the timeline's 9,999 saved shot slots.")
    pos = base_frames
    schedule = []
    for index in range(1, count + 1):
        end = pos + (first if index == 1 else later)
        schedule.append({"index": index, "start_frame": pos, "end_frame": min(end, target)})
        pos = end
    return schedule, pos


def review_prompts(prompts, total):
    if (not isinstance(prompts, list) or len(prompts) != total
            or any(not isinstance(s, str) or not s.strip() or len(s) > 32000 for s in prompts)):
        raise ValueError(f"Review all {total} shot prompts. Each needs 1 to 32,000 characters.")


def sequence_entries(entries, total):
    """Copy an assigned action order without retaining generator-owned objects."""
    if not isinstance(entries, list) or not entries or len(entries) > total:
        raise ValueError("The local AI returned an invalid shot sequence.")
    copied, next_index = [], 1
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("The local AI returned an invalid shot sequence.")
        first, last, actions = entry.get("first_index"), entry.get("last_index"), entry.get("actions")
        if (type(first) is not int or type(last) is not int or first != next_index
                or not first <= last <= total or not isinstance(actions, list) or not actions
                or any(not isinstance(action, str) or not action.strip() for action in actions)):
            raise ValueError("The local AI returned an invalid shot sequence.")
        copied.append({"first_index": first, "last_index": last, "actions": list(actions)})
        next_index = last + 1
    if next_index != total + 1:
        raise ValueError("The local AI returned an incomplete shot sequence.")
    return copied


class PlanStore:
    """One CPU drafting worker. Opening, polling or reviewing a draft never starts a render."""

    def __init__(self, directory, generator=None):
        directory.mkdir(parents=True, exist_ok=True)
        self.database = directory / "plans.sqlite3"
        self.generator = generator
        self.lock = threading.RLock()
        self.work = queue.Queue()
        self.stopping = threading.Event()
        self.thread = None

    def _read(self, key):
        with closing(sqlite3.connect(self.database)) as db:
            row = db.execute("SELECT data FROM plans WHERE id=?", (key,)).fetchone()
        if not row:
            raise KeyError(key)
        return json.loads(row[0])

    def _write(self, record):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT OR REPLACE INTO plans VALUES (?,?)",
                       (record["id"], json.dumps(record, ensure_ascii=False)))

    def start(self):
        with self.lock:
            if self.thread:
                return
            with closing(sqlite3.connect(self.database)) as db, db:
                db.execute("CREATE TABLE IF NOT EXISTS plans (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
                db.execute("""UPDATE plans SET data=json_set(data,'$.status','failed','$.message',
                    'The phone service restarted during drafting. Retry drafting to continue.')
                    WHERE json_extract(data,'$.status')='working'""")
            self.thread = threading.Thread(target=self._run, daemon=True, name="geiru-plan-writer")
            self.thread.start()

    def close(self):
        self.stopping.set()
        self.work.put(None)

    def get(self, key):
        with self.lock:
            return self._read(plan_key(key))

    def create(self, key, settings):
        key = plan_key(key)
        schedule, full_frames = shot_schedule(settings["frames"], settings["target_seconds"],
                                              settings["base_frames"], settings["existing_shots"])
        with self.lock:
            try:
                record = self._read(key)
            except KeyError:
                pass
            else:
                if any(record.get(k) != v for k, v in settings.items()):
                    raise ValueError("This request ID already belongs to a different video plan.")
                return record
            with closing(sqlite3.connect(self.database)) as db:
                busy = db.execute("SELECT 1 FROM plans WHERE json_extract(data,'$.status')='working' LIMIT 1").fetchone()
            if busy:
                raise RuntimeError("A video plan is already being written. Finish or cancel it before starting another.")
            record = dict(settings, id=key, status="working", completed=0, total=len(schedule),
                          message="Planning the sequence.", schedule=schedule, full_frames=full_frames,
                          outline_shots=[], sequence=[])
            self._write(record)
            self.work.put((key, record.get("draft_attempt")))
            return record

    def retry(self, key, *, has_job, attempt=None):
        with self.lock:
            record = self.get(key)
            if has_job:
                raise RuntimeError("This approved plan already has a queue. Its submitted prompts are saved.")
            if record["status"] in {"working", "ready"}:
                return record
            if record["status"] != "failed":
                raise RuntimeError("Only a failed draft can be retried. Start a new plan after cancelling.")
            # A delayed duplicate must not restart a newer attempt that also failed.
            if record.get("draft_attempt") != attempt:
                return record
            if self.stopping.is_set():
                raise RuntimeError("The phone service is stopping. Reconnect before retrying this draft.")
            with closing(sqlite3.connect(self.database)) as db:
                busy = db.execute("SELECT 1 FROM plans WHERE json_extract(data,'$.status')='working' LIMIT 1").fetchone()
            if busy:
                raise RuntimeError("A video plan is already being written. Finish or cancel it before retrying.")
            record.update(status="working", completed=0, message="Planning the sequence again.",
                          outline_shots=[], sequence=[], draft_attempt=uuid4().hex)
            self._write(record)
            self.work.put((record["id"], record["draft_attempt"]))
            return record

    def cancel(self, key, attempt=None):
        with self.lock:
            record = self.get(key)
            if record["status"] == "working" and record.get("draft_attempt") == attempt:
                record.update(status="cancelled", message="Draft cancelled.")
                self._write(record)
            return record

    def review(self, key, prompts, *, expected=None):
        with self.lock:
            record = self.get(key)
            if record["status"] != "ready":
                raise ValueError("Wait for a complete draft before reviewing its prompts.")
            if expected is not None and record["prompts"] != expected:
                raise RuntimeError("The saved prompts were edited. Reload this plan before revising it.")
            review_prompts(prompts, record["total"])
            if record["prompts"] != prompts:
                record["prompts"] = list(prompts)
                self._write(record)
            return record

    def _progress(self, key, attempt, **changes):
        with self.lock:
            record = self._read(key)
            if (record["status"] == "working" and record.get("draft_attempt") == attempt
                    and not self.stopping.is_set()):
                record.update(changes)
                self._write(record)

    def _run(self):
        while not self.stopping.is_set():
            item = self.work.get()
            if item is None:
                return
            key, attempt = item
            record = self.get(key)
            if record["status"] != "working" or record.get("draft_attempt") != attempt:
                continue
            try:
                generate = self.generator
                options = {}
                if generate is None:
                    from geiru_web_ai import plan_shots as generate
                    def outline_shot(index, _key=key, _attempt=attempt, _record=record):
                        _record["outline_shots"].append(index)
                        self._progress(_key, _attempt, outline_shots=_record["outline_shots"])
                    options["on_outline_shot"] = outline_shot
                    def save_sequence(entries, _key=key, _attempt=attempt, _record=record):
                        with self.lock:
                            current = self._read(_key)
                            if (current["status"] != "working" or current.get("draft_attempt") != _attempt
                                    or self.stopping.is_set() or current.get("sequence")):
                                return
                            current["sequence"] = sequence_entries(entries, _record["total"])
                            self._write(current)
                    options["on_sequence"] = save_sequence
                    # New choices guide drafting; old saved drafts keep their
                    # original input and prompts when opened or retried.
                    if record.get("audio_mode") in ("generated", "reduce_voices", "silent"):
                        options["audio_mode"] = record["audio_mode"]
                def report(count, total, message, _key=key, _attempt=attempt, _record=record):
                    if total != _record["total"] or not 0 <= count <= total:
                        raise ValueError("The local AI returned an invalid shot count.")
                    self._progress(_key, _attempt, completed=count, message=message)
                def cancelled(_key=key, _attempt=attempt):
                    current = self.get(_key)
                    return (self.stopping.is_set() or current["status"] != "working"
                            or current.get("draft_attempt") != _attempt)
                prompts = generate(record["brief"], record["subject"], record["schedule"],
                                   record["existing_shots"], report, cancelled, **options)
                review_prompts(prompts, record["total"])
                if record["full_frames"] > record["target_seconds"] * 24:
                    last = record["schedule"][-1]
                    visible = (last["end_frame"] - last["start_frame"]) / 24
                    prompts[-1] += (f" The final image needs to be visible by {visible:.2f} seconds into this shot."
                                    " Let any remaining footage carry that ending forward naturally.")
                self._progress(key, attempt, status="ready", completed=record["total"], prompts=prompts,
                               message="Ready for your review.")
            except (RuntimeError, ValueError) as exc:
                self._progress(key, attempt, status="failed", message=str(exc))
            except Exception:
                self._progress(key, attempt, status="failed", message="The local AI could not finish this plan. Try drafting it again.")
