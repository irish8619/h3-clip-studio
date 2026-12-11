"""Generate individual shots or chain a queue of prompts into a Geiru timeline."""

from dataclasses import dataclass, replace
import argparse
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

from geiru_references import ReferenceSet, SUBJECT_LABELS
from geiru_models import HER_MODEL, MODEL_LABELS
from geiru_production import apply_engine_env_defaults, default_frame_count

ROOT = Path(__file__).resolve().parent
# Match engine: fill GEIRU_* from config/production_defaults.json when unset.
apply_engine_env_defaults()
FRAME_CHOICES = (141, 192, 243, 277, 294, 345)
FRAME_LABELS = {frames: f"{(frames - 17) / 24:.1f}s first shot · {(frames - 39) / 24:.1f}s each after"
                for frames in FRAME_CHOICES}
DEFAULT_FRAMES = default_frame_count() if default_frame_count() in FRAME_CHOICES else 192
PHOTO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
SOUND_MODES = {"Picture and sound": "generated", "Background only": "reduce_voices", "Silent": "silent"}
# A failed queue shot is tried again. The list stays on that shot until its video is saved.
QUEUE_SHOT_TRIES = 10


@dataclass(frozen=True)
class ShotRequest:
    source: Path
    frames: int
    prompt: str
    reroll: bool = False
    references: ReferenceSet | None = None
    audio_mode: str | None = None
    model: str = "triprism"


def usable_frames(frames, continuing):
    return frames - (39 if continuing else 17)


def queue_prompts(text):
    if not text.strip():
        raise ValueError("Enter at least one shot prompt.")
    prompts = [part.strip() for part in re.split(r"(?m)^[ \t]*---[ \t]*\r?$", text)]
    if any(not prompt for prompt in prompts):
        raise ValueError("A shot is empty. Put a prompt on each side of every --- separator.")
    return prompts


class MorePrompts(simpledialog.Dialog):
    def body(self, parent):
        ttk.Label(parent, text="Add the next shots. Put --- on its own line between them.").pack(anchor="w")
        self.editor = scrolledtext.ScrolledText(parent, width=60, height=8, wrap="word", font=("Segoe UI", 10))
        self.editor.pack(fill="both", expand=True, pady=6)
        return self.editor

    def validate(self):
        try:
            self.result = queue_prompts(self.editor.get("1.0", "end-1c"))
        except ValueError as error:
            messagebox.showerror("Check the new prompts", str(error), parent=self)
            return False
        return True


class WordingDraft(simpledialog.Dialog):
    def __init__(self, parent, idea, subject, continuation, audio_mode):
        self.response = queue.SimpleQueue()
        self.timer = None
        self.idea, self.subject, self.continuation, self.audio_mode = idea, subject, continuation, audio_mode
        super().__init__(parent, title="Review shot wording")

    def body(self, panel):
        self.message = tk.StringVar(value="The local AI is drafting your shot…")
        ttk.Label(panel, textvariable=self.message, wraplength=540).pack(anchor="w")
        self.editor = scrolledtext.ScrolledText(panel, width=66, height=9, wrap="word", state="disabled")
        self.editor.pack(fill="both", expand=True, pady=6)
        threading.Thread(target=self.write_draft, daemon=True).start()
        self.timer = self.after(150, self.check_draft)

    def write_draft(self):
        try:
            from geiru_web_ai import draft
            result = draft(self.idea, self.subject, self.continuation, audio_mode=self.audio_mode)
            self.response.put((True, result["draft"]))
        except Exception as error:
            self.response.put((False, str(error)))

    def buttonbox(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(bar, text="Cancel", command=self.cancel).pack(side="right")
        self.use = ttk.Button(bar, text="Use draft", command=self.ok, state="disabled")
        self.use.pack(side="right", padx=5)
        self.bind("<Escape>", self.cancel)

    def check_draft(self):
        self.timer = None
        try:
            ok, text = self.response.get_nowait()
        except queue.Empty:
            self.timer = self.after(150, self.check_draft)
            return
        if not ok:
            self.message.set(text)
            return
        self.editor.configure(state="normal")
        self.editor.insert("1.0", text)
        self.message.set("Edit the wording, then choose Use draft to put it in the shot prompt.")
        self.use.configure(state="normal")

    def apply(self):
        self.result = self.editor.get("1.0", "end-1c").strip()

    def cancel(self, event=None):
        if self.timer is not None:
            self.after_cancel(self.timer)
        super().cancel(event)


class GeiruApp:
    def __init__(self, window, root=ROOT):
        self.window = window
        self.root = Path(root).resolve()
        self.engine_path = self.root / "geiru_app_engine.py"
        self.output_dir = self.root / "clips" / "Long videos"
        self.events = queue.Queue()
        self.running = False
        self.result_path = None
        self.viewing_path = None
        self.last_request = None
        self.active_request = None
        self.reference_selection = None
        self.reference_source = None
        self.identity_presets = {}
        self.reference_caption = tk.StringVar(value="People & references…")
        self.queue_window = None
        self.queue_items = []
        self.queue_index = 0
        self.queue_frames = None
        self.queue_audio_mode = None
        self.queue_model = None
        self.queue_name = None
        self.queue_target_seconds = None
        self.pending_export = None
        self.exporting = False
        self.queue_waiting = False
        self.pause_requested = False
        self.queue_attempts = 0
        self.queue_hint = tk.StringVar()
        self.source = tk.StringVar()
        self.sound_label = tk.StringVar(value="Picture and sound")
        self.sound_source = None
        self.model_label = tk.StringVar(value=MODEL_LABELS["triprism_w6a8"])
        self.model_source = None
        self.frames = tk.StringVar(value=str(DEFAULT_FRAMES))
        self.frame_label = tk.StringVar(value=FRAME_LABELS[DEFAULT_FRAMES])
        self.duration_hint = tk.StringVar()
        self.result_label = tk.StringVar()
        self.status = tk.StringVar(value="Choose a photo, or a video you already made.")
        self.reroll_hint = tk.StringVar(value="Try again is available after a shot finishes.")
        window.title("Geiru — Make a Long Video")
        window.geometry(f"900x{min(800, max(600, window.winfo_screenheight() - 110))}")
        window.minsize(800, 600)
        window.protocol("WM_DELETE_WINDOW", self.close)

        body = ttk.Frame(window, padding=20)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(13, weight=1)
        ttk.Label(body, text="Make a Long Video · Geiru", font=("Segoe UI", 18, "bold")).grid(
            row=0, column=0, sticky="w")
        ttk.Label(body, text="Describe what should happen, then press Make this shot. Several shots runs them one after another. A new video starts on W6A8.", wraplength=820).grid(
            row=1, column=0, sticky="w", pady=(4, 16))

        source_row = ttk.Frame(body)
        source_row.grid(row=2, column=0, sticky="ew")
        source_row.columnconfigure(0, weight=1)
        ttk.Label(source_row, text="Starting photo or a video you already made").grid(row=0, column=0, sticky="w")
        self.source_entry = ttk.Entry(source_row, textvariable=self.source)
        self.source_entry.grid(row=1, column=0, sticky="ew", pady=(5, 0))
        self.photo_button = ttk.Button(source_row, text="Choose photo…", command=self.choose_photo)
        self.photo_button.grid(row=1, column=1, padx=(8, 0), pady=(5, 0))
        self.timeline_button = ttk.Button(source_row, text="Continue a saved video…", command=self.choose_timeline)
        self.timeline_button.grid(row=1, column=2, padx=(8, 0), pady=(5, 0))
        self.still_window = None
        ttk.Button(source_row, text="Make a picture…", command=self.open_still_maker).grid(
            row=1, column=3, padx=(8, 0), pady=(5, 0))

        length_row = ttk.Frame(body)
        length_row.grid(row=3, column=0, sticky="ew", pady=(16, 0))
        ttk.Label(length_row, text="Shot length").pack(side="left")
        self.frame_choice = ttk.Combobox(length_row, textvariable=self.frame_label,
                                         values=tuple(FRAME_LABELS.values()), state="readonly", width=39)
        self.frame_choice.bind("<<ComboboxSelected>>", self.length_selected)
        self.frame_choice.pack(side="left", padx=(10, 0))
        self.references_button = ttk.Button(length_row, textvariable=self.reference_caption, command=self.edit_references)
        self.references_button.pack(side="right", padx=(6, 0))
        sound_row = ttk.Frame(body)
        sound_row.grid(row=4, column=0, sticky="ew", pady=(5, 0))
        ttk.Label(sound_row, textvariable=self.duration_hint, wraplength=430).pack(side="left")
        self.sound_choice = ttk.Combobox(sound_row, textvariable=self.sound_label, values=tuple(SOUND_MODES),
                                         state="readonly", width=30)
        self.sound_choice.pack(side="right", padx=(8, 0))
        ttk.Label(sound_row, text="Sound").pack(side="right")
        model_row = ttk.Frame(body)
        model_row.grid(row=5, column=0, sticky="ew", pady=(5, 0))
        ttk.Label(model_row, text="Look").pack(side="left")
        self.model_choice = ttk.Combobox(model_row, textvariable=self.model_label,
                                        values=tuple(MODEL_LABELS.values()), state="readonly", width=30)
        self.model_choice.pack(side="left", padx=(10, 0))
        self.model_choice.bind("<<ComboboxSelected>>", self.model_selected)

        ttk.Label(body, text="What should happen in this shot?", font=("Segoe UI", 10, "bold")).grid(
            row=6, column=0, sticky="w", pady=(16, 0))
        prompt_tools = ttk.Frame(body)
        prompt_tools.grid(row=7, column=0, sticky="ew", pady=(3, 5))
        ttk.Label(prompt_tools, text="Write the action and, if someone speaks, what you want them to say.").pack(side="left")
        self.draft_button = ttk.Button(prompt_tools, text="Help me write this…", command=self.draft_wording)
        self.draft_button.pack(side="right")
        self.prompts = scrolledtext.ScrolledText(body, height=5, wrap="word", font=("Segoe UI", 10))
        self.prompts.grid(row=8, column=0, sticky="ew")

        action_row = ttk.Frame(body)
        action_row.grid(row=9, column=0, sticky="ew", pady=(14, 5))
        self.start_button = ttk.Button(action_row, text="Make this shot", command=self.start)
        self.start_button.pack(side="left")
        ttk.Button(action_row, text="Several shots…", command=self.open_queue).pack(side="left", padx=(8, 0))
        self.reroll_button = ttk.Button(action_row, text="Try this shot again", command=self.reroll,
                                        state="disabled")
        self.reroll_button.pack(side="left", padx=8)
        ttk.Button(action_row, text="Open output folder", command=self.open_output).pack(side="left")
        ttk.Label(body, textvariable=self.reroll_hint, wraplength=820).grid(
            row=10, column=0, sticky="w", pady=(0, 12))

        result_frame = ttk.Frame(body)
        result_frame.grid(row=11, column=0, sticky="ew", pady=(0, 12))
        result_frame.columnconfigure(0, weight=1)
        ttk.Label(result_frame, text="Latest finished video").grid(
            row=0, column=0, sticky="w")
        ttk.Entry(result_frame, textvariable=self.result_label, state="readonly").grid(
            row=1, column=0, sticky="ew", pady=(5, 0))
        self.play_button = ttk.Button(result_frame, text="Play video", command=self.open_video, state="disabled")
        self.play_button.grid(row=1, column=1, padx=(8, 0), pady=(5, 0))
        self.continue_button = ttk.Button(result_frame, text="Continue this video", command=self.continue_clip,
                                          state="disabled")
        self.continue_button.grid(row=1, column=2, padx=(8, 0), pady=(5, 0))

        status_frame = ttk.Frame(body)
        status_frame.grid(row=12, column=0, sticky="ew", pady=(0, 5))
        status_frame.columnconfigure(0, weight=1)
        ttk.Label(status_frame, textvariable=self.status, wraplength=650).grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(status_frame, mode="determinate", maximum=8, length=150)
        self.progress.grid(row=0, column=1, sticky="e", padx=(12, 0))
        self.log = scrolledtext.ScrolledText(body, height=3, wrap="word", state="disabled", font=("Segoe UI", 9))
        self.log.grid(row=13, column=0, sticky="nsew")
        ttk.Label(body, text="Leave this window open while a shot is rendering. Only one video can render at a time.").grid(
            row=14, column=0, sticky="w", pady=(10, 0))
        self.input_widgets = (self.source_entry, self.photo_button, self.timeline_button, self.prompts,
                              self.references_button, self.draft_button)
        self.source.trace_add("write", self.source_changed)
        self.frames.trace_add("write", self.source_changed)
        self.source_changed()
        self.poll_id = self.window.after(100, self.poll)

    def selected_source(self):
        path = Path(self.source.get().strip().strip('"')).expanduser()
        return (path if path.is_absolute() else self.root / path).resolve()

    def length_selected(self, _event=None):
        self.frames.set(str(next(frames for frames, label in FRAME_LABELS.items()
                                 if label == self.frame_label.get())))

    def source_changed(self, *_):
        self.inherit_sound_setting()
        self.inherit_model_setting()
        continuing = Path(self.source.get().strip().strip('"')).suffix.lower() == ".mp4"
        self.update_reference_caption()
        try:
            frames = int(self.frames.get())
        except ValueError:
            return
        if frames in FRAME_LABELS:
            self.frame_label.set(FRAME_LABELS[frames])
        duration = usable_frames(frames, continuing) / 24
        if continuing:
            hint = f"Each new shot adds {duration:.1f} seconds. The video you already have stays."
        else:
            hint = f"The first shot is {duration:.1f} seconds."
        self.duration_hint.set(hint)
        source_path = Path(self.source.get().strip().strip('"'))
        source_name = str(Path(source_path.parent.name) / source_path.name) if continuing else source_path.name
        self.queue_hint.set(f"{source_name or 'Choose a photo or video in the main window'}   ·   "
                            f"{usable_frames(frames, continuing) / 24:.1f}s added per shot   ·   {self.model_label.get()}")
        self.start_button.configure(text="Continue this video" if continuing else "Make this shot")
        if self.last_request is not None:
            self.reroll_hint.set("Try again saves a separate version of the latest shot. "
                "Edit the text above to change it, or leave it blank to keep the same words.")

    def show_audio_mode(self, mode):
        self.sound_label.set(next(label for label, value in SOUND_MODES.items() if value == mode))

    def inherit_sound_setting(self):
        source = self.selected_source()
        if source == self.sound_source:
            return
        self.sound_source = source
        if source.suffix.lower() == ".mp4":
            mode = "generated"
            if source.with_suffix(".geiru.json").is_file():
                try:
                    from geiru_project import load_timeline
                    mode = load_timeline(source).audio_mode
                except (ValueError, OSError, ImportError):
                    pass  # Normal source validation reports an unreadable timeline.
            self.show_audio_mode(mode)

    def choose_photo(self):
        path = filedialog.askopenfilename(parent=self.window, title="Choose a starting photo",
            initialdir=str(self.root), filetypes=[
                ("Photos", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"), ("All files", "*.*")])
        if path:
            previous = self.selected_source() if self.source.get().strip() else None
            trained_selection = self.references_for(previous) if self.selected_model() == HER_MODEL else None
            preset_starts = {Path(preset.start).resolve() for preset in self.identity_presets.values()}
            preset_selection = self.references_for(previous) if previous in preset_starts else None
            self.source.set(path)
            if self.selected_model() == HER_MODEL:
                self.bind_references(self.selected_source(), trained_selection or ReferenceSet("her"))
                self.model_selected()
            elif self.reference_source is None and self.reference_selection is not None:
                self.bind_references(self.selected_source(), self.reference_selection)
            elif preset_selection is not None:
                self.bind_references(self.selected_source(), preset_selection)

    def selected_model(self):
        return next(key for key, label in MODEL_LABELS.items() if label == self.model_label.get())

    def show_model(self, model):
        self.model_label.set(MODEL_LABELS[model])

    def model_selected(self, _event=None):
        if self.selected_model() == HER_MODEL:
            source = self.selected_source() if self.source.get().strip() else None
            current = self.references_for(source) or ReferenceSet()
            if source and source.suffix.lower() == ".mp4":
                self.source_changed()
                return
            try:
                from geiru_identity_presets import load_identity_presets
                self.identity_presets = load_identity_presets(self.root)
            except (ValueError, OSError) as error:
                messagebox.showerror("Could not read saved portraits", str(error), parent=self.window)
                return
            saved_pictures = {Path(path).resolve() for preset in self.identity_presets.values()
                              for path in preset.references.pictures}
            roles = current.picture_roles or ("",) * len(current.pictures)
            manual = [(path, role) for path, role in zip(current.pictures, roles)
                      if Path(path).resolve() not in saved_pictures]
            preset = self.identity_presets.get("her")
            portraits = preset.references.pictures[:8 - len(manual)] if preset else ()
            self.bind_references(source, replace(current, subject="her",
                pictures=portraits + tuple(path for path, _ in manual),
                picture_roles=(("her",) * len(portraits) + tuple(role for _, role in manual)
                               if portraits or current.picture_roles else ())))
        self.source_changed()

    def inherit_model_setting(self):
        source = self.selected_source()
        if source == self.model_source:
            return
        self.model_source = source
        if source.suffix.lower() == ".mp4":
            model = "triprism"
            if source.with_suffix(".geiru.json").is_file():
                try:
                    from geiru_project import load_timeline
                    model = getattr(load_timeline(source), "model", "triprism")
                except (ValueError, OSError, ImportError):
                    pass
            self.show_model(model)

    def references_for(self, source):
        if source is None:
            return self.reference_selection if self.reference_source is None else None
        if self.reference_source == source or (self.reference_source is None and source.suffix.lower() != ".mp4"):
            return self.reference_selection
        return None

    def bind_references(self, source, selection):
        self.reference_source, self.reference_selection = source, selection
        self.update_reference_caption()

    def update_reference_caption(self):
        try:
            source = self.selected_source()
        except (ValueError, OSError, RuntimeError):
            self.reference_caption.set("People & references…")
            return
        settings = self.references_for(source)
        detail = ""
        if settings:
            if settings.subject != "auto":
                detail = SUBJECT_LABELS[settings.subject]
            count = len(settings.pictures) + len(settings.videos) + len(settings.audios)
            if count:
                detail = f"{detail} · {count} extra" if detail else f"{count} extra"
        self.reference_caption.set("People & references…" + (f"   {detail}" if detail else ""))

    def edit_references(self):
        if self.running:
            return
        try:
            from geiru_reference_picker import edit_references
            source = self.selected_source() if self.source.get().strip() else None
            timeline = self.validate_source(source) if source else None
            current = self.references_for(source)
            if current is None:
                current = timeline.references if timeline else ReferenceSet()
            from geiru_identity_presets import load_identity_presets
            presets = load_identity_presets(self.root)
            self.identity_presets = presets
            primary = timeline.reference if timeline else source
            changed_primary = primary

            def remember_primary(photo):
                nonlocal changed_primary
                changed_primary = photo

            options = {}
            if presets:
                options = dict(identity_presets=presets, allow_start_change=timeline is None,
                               on_primary_changed=remember_primary)
            changed = edit_references(self.window, current, primary, **options)
            if changed is not None:
                if timeline is None and changed_primary != primary:
                    source = changed_primary
                    self.source.set(str(source) if source else "")
                self.bind_references(source, changed)
        except (ImportError, ValueError, OSError) as error:
            messagebox.showerror("Could not open references", str(error), parent=self.window)

    def use_timeline(self, path):
        state = self.validate_source(path)
        self.source.set(str(path))
        self.bind_references(path, state.references if state else None)
        self.show_audio_mode(state.audio_mode if state else "generated")
        self.show_model(getattr(state, "model", "triprism"))

    def choose_timeline(self):
        path = filedialog.askopenfilename(parent=self.window, title="Choose a saved Geiru timeline",
            initialdir=str(self.root / "clips"), filetypes=[("Geiru timeline videos", "*.mp4")])
        if path:
            try:
                self.use_timeline(Path(path).resolve())
            except (ValueError, OSError, ImportError) as error:
                messagebox.showerror("Cannot continue this video", str(error), parent=self.window)
                return
            self.result_path = Path(path).resolve()
            self.viewing_path = None
            self.last_request = None
            self.reroll_hint.set("Generate a shot here to enable reroll of that shot.")
            self.reroll_button.configure(state="disabled")
            self.result_label.set(str(self.result_path))
            self.play_button.configure(state="normal")
            self.continue_button.configure(state="normal")
            self.prompts.delete("1.0", "end")
            self.prompts.focus_set()
            self.status.set("Saved timeline selected. Describe the next shot, then Generate continuation.")
            self.set_controls()

    def validate_source(self, source):
        if not source.is_file():
            raise ValueError("Choose an existing photo or a saved Geiru timeline on this PC.")
        if source.suffix.lower() == ".mp4":
            from geiru_project import load_timeline
            try:
                return load_timeline(source)
            except (ValueError, OSError) as error:
                raise ValueError(f"{error}\n\nTo use an ordinary MP4 as a reference, choose a starting photo, "
                                 "then add the MP4 under People & references → Videos.") from error
        if source.suffix.lower() not in PHOTO_EXTENSIONS:
            raise ValueError("Choose a photo, or a Geiru MP4 with its saved .geiru.json state.")
        return None

    def continue_clip(self):
        if self.running or self.result_path is None:
            return
        try:
            if self.selected_source() != self.result_path:
                self.use_timeline(self.result_path)
            else:
                self.validate_source(self.result_path)
        except (ValueError, OSError, ImportError) as error:
            messagebox.showerror("Cannot continue this video", str(error), parent=self.window)
            return
        self.prompts.delete("1.0", "end")
        self.prompts.focus_set()
        self.status.set("Ready for the next shot. Enter the complete next prompt, then Generate continuation.")

    def start(self):
        self.launch(False)

    def load_queue_project(self, path):
        """Stage a portable queue for review; never start the renderer."""
        if self.running or self.queue_items:
            raise ValueError("Finish or pause the current queue before loading a project.")
        path = Path(path).resolve()
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("A queue project must contain a JSON object.")
        source_value = data.get("source")
        if not isinstance(source_value, str) or not Path(source_value).is_absolute():
            raise ValueError("The queue project's source must be an absolute photo path.")
        source = Path(source_value).resolve()
        if source.suffix.lower() not in PHOTO_EXTENSIONS:
            raise ValueError("The queue project must start from an original photo.")
        self.validate_source(source)
        frames, prompts = data.get("frames", 141), data.get("prompts")
        if type(frames) is not int or frames not in FRAME_CHOICES:
            raise ValueError("Choose one of the available native frame lengths.")
        if (not isinstance(prompts, list) or not prompts
                or any(not isinstance(p, str) or not p.strip() for p in prompts)):
            raise ValueError("The queue project needs at least one shot and text for every prompt.")
        # A separator inside a prompt cannot round-trip through the queue editor.
        if any(len(queue_prompts(prompt)) != 1 for prompt in prompts):
            raise ValueError("A shot prompt cannot contain a --- separator line.")
        mode, model = data.get("audio_mode", "generated"), data.get("model", "triprism")
        if (not isinstance(mode, str) or mode not in SOUND_MODES.values()
                or not isinstance(model, str) or model not in MODEL_LABELS):
            raise ValueError("The queue project has an unknown sound or video model setting.")
        name = data.get("name", path.stem)
        if not isinstance(name, str) or not name.strip():
            raise ValueError("The queue project name must be nonempty text.")
        target = data.get("target_seconds")
        if "target_seconds" in data and (type(target) is not int or target <= 0):
            raise ValueError("The queue project's target_seconds must be a positive integer.")

        def reference_path(value):
            candidate = Path(value)
            if not candidate.is_absolute() or not candidate.is_file():
                raise ValueError("Every queue reference must be an existing absolute file path.")
            return candidate.resolve()

        references = ReferenceSet.from_dict(data.get("references", {}), reference_path)
        self.source.set(str(source))
        self.bind_references(source, references)
        self.frames.set(str(frames))
        self.show_audio_mode(mode)
        self.show_model(model)
        self.queue_name = name.strip()
        self.queue_target_seconds = target
        self.pending_export = None
        self.prompts.delete("1.0", "end")
        self.prompts.insert("1.0", prompts[0].strip())
        self.open_queue()
        self.queue_window.title(f"{self.queue_name} — Prompt queue — Geiru")
        self.queue_text.delete("1.0", "end")
        self.queue_text.insert("1.0", "\n---\n".join(p.strip() for p in prompts))
        self.source_changed()
        message = f"{self.queue_name}: {len(prompts)} shots ready to review. Click Make these shots when ready."
        if target is not None:
            message += f" The finished viewing export will be exactly {target} seconds."
        self.queue_status.set(message)
        self.status.set(message)
        self.set_controls()

    def open_queue(self):
        if self.queue_window is not None:
            self.queue_window.deiconify()
            self.queue_window.lift()
            return
        dialog = self.queue_window = tk.Toplevel(self.window)
        dialog.title("Several shots — Geiru")
        dialog.geometry("660x435")
        dialog.minsize(520, 360)
        dialog.protocol("WM_DELETE_WINDOW", dialog.withdraw)
        panel = ttk.Frame(dialog, padding=16)
        panel.pack(fill="both", expand=True)
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(3, weight=1)
        ttk.Label(panel, text="Several shots", font=("Segoe UI", 15, "bold")).grid(row=0, column=0, sticky="w")
        source_row = ttk.Frame(panel)
        source_row.grid(row=1, column=0, sticky="ew", pady=(2, 12))
        source_row.columnconfigure(0, weight=1)
        ttk.Label(source_row, textvariable=self.queue_hint, wraplength=365).grid(row=0, column=0, sticky="w")
        self.queue_latest_button = ttk.Button(source_row, text="Use latest video",
            command=self.use_latest_references)
        self.queue_latest_button.grid(row=0, column=1, padx=(8, 0))
        ttk.Label(panel, text="One block is one shot. Put --- on its own line between shots. "
                  "Blank lines stay in the same shot.", wraplength=485).grid(row=2, column=0, sticky="w", pady=(0, 5))
        self.queue_text = scrolledtext.ScrolledText(panel, height=7, wrap="word", font=("Segoe UI", 10))
        self.queue_text.grid(row=3, column=0, sticky="nsew")
        actions = ttk.Frame(panel)
        actions.grid(row=4, column=0, sticky="ew", pady=(10, 8))
        self.queue_run_button = ttk.Button(actions, text="Make these shots", command=self.run_queue)
        self.queue_run_button.pack(side="left")
        self.queue_break_button = ttk.Button(actions, text="Add the next shot", command=self.queue_edit_action)
        self.queue_break_button.pack(side="left", padx=8)
        self.queue_pause_button = ttk.Button(actions, text="Pause after this shot", command=self.pause_queue)
        self.queue_pause_button.pack(side="left")
        self.queue_status = tk.StringVar(value="Each finished shot is the start of the next one.")
        ttk.Label(panel, textvariable=self.queue_status, wraplength=485).grid(row=5, column=0, sticky="w")
        self.set_controls()
        self.queue_text.focus_set()

    def use_latest_references(self):
        if self.result_path and self.selected_source() != self.result_path:
            try:
                self.use_timeline(self.result_path)
            except (ValueError, OSError, ImportError) as error:
                messagebox.showerror("Cannot continue this video", str(error), parent=self.queue_window)

    def queue_edit_action(self):
        if self.queue_items:
            self.add_more_prompts()
        else:
            self.add_shot_break()

    def add_shot_break(self):
        self.queue_text.insert("end-1c", "\n---\n")
        self.queue_text.mark_set("insert", "end-1c")
        self.queue_text.see("end")
        self.queue_text.focus_set()

    def add_more_prompts(self):
        prompts = MorePrompts(self.queue_window, "Add prompts to the queue").result
        if not prompts:
            return
        active = bool(self.queue_items)
        if active:
            self.queue_items.extend(prompts)
        self.queue_text.configure(state="normal")
        if self.queue_text.get("1.0", "end-1c").strip():
            self.queue_text.insert("end-1c", "\n---\n")
        self.queue_text.insert("end-1c", "\n---\n".join(prompts))
        self.queue_text.see("end")
        self.set_controls()
        if self.queue_waiting:
            self.queue_status.set(f"{len(self.queue_items)} queued after the current shot.")
        elif active:
            ending = " Pausing after this shot." if self.pause_requested else ""
            self.queue_status.set(f"Making shot {self.queue_index + 1} of {len(self.queue_items)}.{ending}")
        else:
            self.queue_status.set("Shots added. Press Make these shots when you are ready.")

    def run_queue(self):
        if getattr(self, "exporting", False):
            return
        if getattr(self, "pending_export", None) is not None:
            if not self.running:
                self.begin_export()
            return
        if self.queue_items or self.queue_window is None:
            return
        try:
            items = queue_prompts(self.queue_text.get("1.0", "end-1c"))
            if self.running:
                frames = self.active_request.frames
            else:
                source = self.selected_source()
                frames = self.validate_render(source)
                target = getattr(self, "queue_target_seconds", None)
                if target is not None and source.suffix.lower() in PHOTO_EXTENSIONS:
                    projected = usable_frames(frames, False) + (len(items) - 1) * usable_frames(frames, True)
                    if projected < target * 24:
                        raise ValueError(f"These {len(items)} shots add only "
                            f"{projected / 24:.1f} seconds; the target is {target} seconds. "
                            "Add more shots or choose a longer shot.")
        except (ValueError, OSError, ImportError) as error:
            messagebox.showerror("Could not start queue", str(error), parent=self.queue_window)
            return
        self.queue_items = items
        self.queue_index = 0
        self.queue_frames = frames
        self.queue_audio_mode = (self.active_request.audio_mode if self.running else SOUND_MODES[self.sound_label.get()])
        self.queue_model = self.active_request.model if self.running else self.selected_model()
        self.queue_attempts = 0
        self.pause_requested = False
        if self.running:
            self.queue_waiting = True
            self.queue_status.set(f"{len(items)} queued. They will extend the shot currently rendering.")
            self.set_controls()
            return
        self.begin_render(ShotRequest(source, frames, items[0], references=self.references_for(source),
                                      audio_mode=self.queue_audio_mode, model=self.queue_model))

    def pause_queue(self):
        if self.queue_waiting:
            self.end_queue("Paused before the first shot. The shots you wrote are still here.")
            self.set_controls()
        elif self.running and self.queue_items:
            self.pause_requested = True
            self.queue_pause_button.configure(state="disabled")
            self.queue_status.set(f"Finishing shot {self.queue_index + 1} of {len(self.queue_items)}. "
                                  "The queue will pause before the next shot.")

    def end_queue(self, message):
        remaining = self.queue_items[self.queue_index:]
        self.queue_items = []
        self.queue_frames = None
        self.queue_audio_mode = None
        self.queue_model = None
        self.queue_waiting = False
        self.pause_requested = False
        self.queue_attempts = 0
        self.queue_text.configure(state="normal")
        self.queue_text.delete("1.0", "end")
        self.queue_text.insert("1.0", "\n---\n".join(remaining))
        self.queue_status.set(message)
        self.status.set(message)

    def render_status(self, message):
        if self.queue_waiting:
            self.queue_status.set(f"{len(self.queue_items)} queued after the current shot. {message}")
        elif self.queue_items:
            message = f"Shot {self.queue_index + 1} of {len(self.queue_items)} · {message}"
            self.queue_status.set(message + (" Pausing after this shot." if self.pause_requested else ""))
        self.status.set(message)

    def reroll(self):
        self.launch(True)

    def open_still_maker(self):
        existing = getattr(self, "still_window", None)
        if existing is not None and existing.window.winfo_exists():
            existing.window.lift()
            existing.window.focus_set()
            return
        try:
            from geiru_still_window import StillWindow
            self.still_window = StillWindow(self)
        except (ImportError, OSError, tk.TclError) as error:
            messagebox.showerror("Could not open the picture maker", str(error), parent=self.window)

    def making_picture(self):
        return bool(getattr(getattr(self, "still_window", None), "running", False))

    def validate_render(self, source):
        if self.making_picture():
            raise ValueError("A picture is being made. Start the shot after it is saved.")
        self.validate_source(source)
        frames = int(self.frames.get())
        if frames not in FRAME_CHOICES:
            raise ValueError("Choose one of the available native frame lengths.")
        if not self.engine_path.is_file():
            raise ValueError(f"The Geiru engine is missing: {self.engine_path}")
        return frames

    def launch(self, reroll):
        if self.running or (reroll and self.last_request is None):
            return
        prompt = self.prompts.get("1.0", "end-1c").strip()
        if reroll and not prompt:
            prompt = self.last_request.prompt
        try:
            source = self.last_request.source if reroll else self.selected_source()
            selected = self.selected_source()
            references = self.references_for(selected)
            if reroll:
                if references is None or selected not in (source, self.result_path):
                    references = self.last_request.references
                if not source.is_file() and source.suffix.lower() != ".mp4" and self.result_path:
                    source = self.validate_source(self.result_path).reference
            frames = self.validate_render(source)
            if not prompt:
                raise ValueError("Describe what should happen in this shot. You can include multiple paragraphs.")
        except (ValueError, OSError, ImportError) as error:
            messagebox.showerror("Could not start Geiru", str(error), parent=self.window)
            return
        self.begin_render(ShotRequest(source, frames, prompt, reroll, references, SOUND_MODES[self.sound_label.get()],
                                      self.last_request.model if reroll else self.selected_model()))

    def draft_wording(self):
        idea = self.prompts.get("1.0", "end-1c").strip()
        if not idea:
            messagebox.showinfo("Describe the shot", "Write the scene and the gist of any spoken line first.",
                                parent=self.window)
            return
        source = self.selected_source()
        selection = self.references_for(source)
        dialog = WordingDraft(self.window, idea, selection.subject if selection else "auto",
                              source.suffix.lower() == ".mp4", SOUND_MODES[self.sound_label.get()])
        if dialog.result:
            self.prompts.delete("1.0", "end")
            self.prompts.insert("1.0", dialog.result)

    def begin_render(self, request):
        if not self.queue_items:
            # A new individual shot leaves any completed/failed queue export behind.
            self.pending_export = None
            self.queue_target_seconds = None
        if self.reference_selection is not None and self.reference_source is None and request.references is not None:
            self.bind_references(request.source, self.reference_selection)
        self.active_request = request
        self.running = True
        self.set_controls()
        self.progress.configure(value=0)
        if not self.queue_items or self.queue_index == 0:
            self.log.configure(state="normal")
            self.log.delete("1.0", "end")
            self.log.configure(state="disabled")
        if self.queue_items:
            self.append(f"Queue shot {self.queue_index + 1} of {len(self.queue_items)}")
        self.append(("Rerolling latest shot from: " if request.reroll else "Source: ") + str(request.source))
        seconds = usable_frames(request.frames, request.source.suffix.lower() == ".mp4") / 24
        self.append(f"{request.frames} raw frames → {seconds:.2f} usable seconds.")
        self.render_status("Preparing Geiru and loading the model. Sampling has not started yet.")
        threading.Thread(target=self.run_engine, args=(self.active_request,), daemon=True).start()

    def set_controls(self):
        state = "disabled" if self.running else "normal"
        for widget in self.input_widgets:
            widget.configure(state=state)
        self.frame_choice.configure(state="disabled" if self.running else "readonly")
        self.sound_choice.configure(state="disabled" if self.running else "readonly")
        self.model_choice.configure(state="disabled" if self.running else "readonly")
        self.start_button.configure(state=state)
        self.reroll_button.configure(state="normal" if not self.running and self.last_request else "disabled")
        self.continue_button.configure(state="normal" if not self.running and self.result_path else "disabled")
        if self.queue_window is not None:
            pending = self.pending_export is not None
            self.queue_run_button.configure(state="disabled" if self.queue_items or self.exporting
                or (pending and self.running) else "normal",
                text="Exporting…" if self.exporting else "Retry export" if pending else
                "Make these shots after the current one" if self.running and not self.queue_items else "Make these shots")
            self.queue_latest_button.configure(state="normal" if not self.running and self.result_path else "disabled")
            editing = "disabled" if self.queue_items or pending else "normal"
            self.queue_text.configure(state=editing)
            self.queue_break_button.configure(state="disabled" if pending else "normal",
                text="Add more shots…" if self.queue_items else "Add the next shot")
            can_pause = self.queue_waiting or (bool(self.queue_items) and self.queue_index + 1 < len(self.queue_items)
                                                and not self.pause_requested)
            self.queue_pause_button.configure(state="normal" if can_pause else "disabled",
                text="Pause" if self.queue_waiting else "Pause after this shot")

    def run_engine(self, request):
        code, output = -1, None
        try:
            private_dir = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Geiru Clip Studio" / "private"
            private_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="prompt-", dir=private_dir) as temporary:
                prompt_file = Path(temporary) / "prompt.txt"
                prompt_file.write_text(request.prompt, encoding="utf-8")
                command = [sys.executable, "-u", str(self.engine_path), "--source", str(request.source),
                           "--frames", str(request.frames), "--prompts-file", str(prompt_file),
                           "--model", request.model]
                if request.audio_mode is not None:
                    command.extend(["--audio-mode", request.audio_mode])
                if request.references is not None:
                    reference_file = Path(temporary) / "references.json"
                    reference_file.write_text(json.dumps(request.references.to_dict()), encoding="utf-8")
                    command.extend(["--references-file", str(reference_file)])
                environment = os.environ.copy()
                environment["PYTHONIOENCODING"] = "utf-8"
                with subprocess.Popen(command, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", env=environment,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
                    for line in process.stdout:
                        line = line.rstrip()
                        if line.startswith("OUTPUT "):
                            output = Path(line[7:].strip().strip('"'))
                        elif line:
                            self.events.put(("line", line))
                    code = process.wait()
        except Exception as error:
            self.events.put(("line", "Could not finish: " + str(error)))
        self.events.put(("finished", (code, output)))

    def append(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        if int(self.log.index("end-1c").split(".")[0]) > 1500:
            self.log.delete("1.0", "200.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def handle_line(self, line):
        self.append(line)
        progress = re.fullmatch(r"PROGRESS (\d+)/8", line)
        if progress:
            step = min(int(progress.group(1)), 8)
            self.progress.configure(value=step)
            self.render_status(f"Sampling shot: step {step} of 8." if step < 8 else
                            "Sampling complete. Decoding audio/video and saving the timeline…")
        elif line.startswith(("PHASE ", "STATUS ")):
            self.render_status(line.split(" ", 1)[1])
        elif line.startswith("Waiting for the active render"):
            self.render_status(line)

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "line":
                    self.handle_line(value)
                elif kind == "finished":
                    self.finish(*value)
                elif kind == "export_finished":
                    self.finish_export(*value)
        except queue.Empty:
            pass
        self.poll_id = self.window.after(100, self.poll)

    def finish(self, code, output):
        self.running = False
        if code == 0 and output is not None and output.is_absolute() and output.is_file():
            self.last_request = self.active_request
            saved = None
            if output.with_suffix(".geiru.json").is_file():
                try:
                    from geiru_project import load_timeline
                    saved = load_timeline(output).references
                    self.last_request = replace(self.last_request, references=saved)
                    if self.selected_source() == self.last_request.source:
                        self.bind_references(self.last_request.source, saved)
                except (ValueError, OSError) as error:
                    self.append(f"Could not reopen the saved reference settings: {error}")
            self.result_path = output
            self.viewing_path = None
            self.result_label.set(str(output))
            self.play_button.configure(state="normal")
            self.progress.configure(value=8)
            self.source_changed()
            self.status.set("Finished. Play the video, then Continue this clip to add the next shot. Reroll saves a separate alternate.")
            self.append("Saved: " + str(output))
            if self.queue_items:
                self.queue_attempts = 0
                self.source.set(str(output))
                self.bind_references(output, saved)
                if self.queue_waiting:
                    self.queue_waiting = False
                    self.begin_render(ShotRequest(output, self.queue_frames, self.queue_items[0],
                                                  audio_mode=self.queue_audio_mode, model=self.queue_model))
                    return
                self.queue_index += 1
                total = len(self.queue_items)
                if self.queue_index == total:
                    self.end_queue(f"Queue finished. All {total} shots are saved in the latest video.")
                    if getattr(self, "queue_target_seconds", None) is not None:
                        self.pending_export = (output, self.queue_target_seconds)
                        self.begin_export()
                        return
                elif self.pause_requested:
                    self.end_queue(f"Paused after {self.queue_index} of {total} shots. "
                                   "Press Make these shots to continue with the ones that are left.")
                else:
                    self.begin_render(ShotRequest(output, self.queue_frames, self.queue_items[self.queue_index],
                                                  audio_mode=self.queue_audio_mode, model=self.queue_model))
                    return
        else:
            if self._schedule_same_shot():
                return
            self.status.set("Video did not finish. Check the details below, then try again.")
            self.append(f"Rendering stopped (exit code {code}); no completed output was returned.")
            if self.queue_waiting:
                self.end_queue("The starting shot failed. Try it again and choose Make these shots after the current one, "
                               "or pick another starting video. The shots you wrote are still here.")
            elif self.queue_items:
                self.end_queue(f"Stopped on shot {self.queue_index + 1} of {len(self.queue_items)}. "
                               "That shot is first in the list. Check the details, then press Make these shots to try it again.")
            else:
                messagebox.showerror("Video did not finish", "Check the progress details, then try again.\n"
                    "Your prompt and last finished video are still available.", parent=self.window)
        self.active_request = None
        self.set_controls()

    def _schedule_same_shot(self):
        """Try a failed queue shot again. The following shots stay behind it."""
        if self.active_request is None or not (self.queue_items or self.queue_waiting):
            return False
        attempt = getattr(self, "queue_attempts", 0) + 1
        if attempt >= QUEUE_SHOT_TRIES:
            return False
        self.queue_attempts = attempt
        if self.queue_items:
            which = f"Shot {self.queue_index + 1} of {len(self.queue_items)}"
        else:
            which = "This shot"
        message = (f"{which} did not finish. Trying that same shot again, "
                   f"attempt {attempt + 1} of {QUEUE_SHOT_TRIES}.")
        self.status.set(message)
        self.queue_status.set(message)
        self.append(message)
        request = self.active_request
        self.running = True
        self.set_controls()
        self.window.after(20000, lambda request=request: self._resume_same_shot(request))
        return True

    def _resume_same_shot(self, request):
        if self.active_request is not request or not (self.queue_items or self.queue_waiting):
            return
        self.running = False
        self.begin_render(request)

    def begin_export(self):
        """Finish a queue off the Tk thread; retries never run the video engine."""
        source, seconds = self.pending_export
        self.running = self.exporting = True
        self.active_request = None
        message = f"Exporting and verifying the exact {seconds}-second video. The full timeline is saved."
        self.status.set(message)
        self.queue_status.set(message)
        self.append(message)
        self.set_controls()
        threading.Thread(target=self.run_export, args=(source, seconds), daemon=True).start()

    def run_export(self, source, seconds):
        try:
            from geiru_web_export import export_video
            output = export_video(source, seconds)
            self.events.put(("export_finished", (output, None)))
        except Exception as error:
            self.events.put(("export_finished", (None, str(error))))

    def finish_export(self, output, error):
        self.running = self.exporting = False
        if error is None and output is not None and output.is_absolute() and output.is_file():
            _, seconds = self.pending_export
            self.viewing_path = output
            self.result_label.set(str(output))
            self.play_button.configure(state="normal")
            self.pending_export = None
            self.queue_target_seconds = None
            message = f"Queue finished. Verified exact {seconds}-second video saved. Play video opens this export."
            self.append("Saved viewing export: " + str(output))
            self.append("Full continuation timeline: " + str(self.result_path))
        else:
            message = "Export did not finish. The full timeline is saved. Click Retry export; no shots will rerender."
            self.append("Export failed: " + (error or "No completed export was returned."))
        self.status.set(message)
        self.queue_status.set(message)
        self.set_controls()
        if error is None and output is not None and output.is_absolute() and output.is_file():
            self._start_next_queued_project()

    def _start_next_queued_project(self):
        """After a finished export, start the next saved video. A missing list changes nothing."""
        path = self.root / "session" / "queue-projects" / "up-next.json"
        if not path.is_file():
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            projects = data.get("projects") if isinstance(data, dict) else None
            if not isinstance(projects, list) or not projects or not isinstance(projects[0], str):
                return
            nxt = Path(projects[0])
            if not nxt.is_file():
                self.append(f"Next video was missing, so it was not started: {nxt}")
                return
            self.load_queue_project(nxt)
            self.run_queue()
            if not (self.queue_items or self.running):
                self.append(f"Next video did not start: {nxt.name}")
                return
            path.write_text(json.dumps({"projects": projects[1:]}, indent=2), encoding="utf-8")
            self.append(f"Started the next video: {nxt.name}")
        except (OSError, json.JSONDecodeError, TypeError, ValueError, ImportError) as error:
            self.append(f"Could not start the next video: {error}")

    def open_video(self):
        if self.result_path is not None:
            self.open_path(self.viewing_path or self.result_path)

    def open_output(self):
        try:
            directory = self.result_path.parent if self.result_path else self.output_dir
            directory.mkdir(parents=True, exist_ok=True)
            self.open_path(directory)
        except OSError as error:
            messagebox.showerror("Could not open folder", str(error), parent=self.window)

    def open_path(self, path):
        try:
            os.startfile(str(path))
        except OSError as error:
            messagebox.showerror("Could not open", str(error), parent=self.window)

    def close(self):
        if self.running:
            messagebox.showinfo("Video is still finishing", "Leave this window open while the render or export finishes.\n"
                "You can minimize it and use other apps.", parent=self.window)
            return
        if self.making_picture():
            messagebox.showinfo("Picture is still finishing", "Leave this window open until the picture is saved.",
                                parent=self.window)
            return
        still_window = getattr(self, "still_window", None)
        if still_window is not None and still_window.window.winfo_exists():
            still_window.close()  # Remembers the ticked photos.
        self.window.after_cancel(self.poll_id)
        self.window.destroy()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue-project", type=Path, help="Load a named JSON prompt queue for review without rendering")
    parser.add_argument("--start-queue", action="store_true", help="Start the loaded queue instead of waiting for the button")
    parser.add_argument("--model", choices=MODEL_LABELS, help="Select the model for a fresh project")
    args = parser.parse_args(argv)
    window = tk.Tk()
    if "vista" in ttk.Style(window).theme_names():
        ttk.Style(window).theme_use("vista")
    app = GeiruApp(window)
    if args.queue_project:
        try:
            app.load_queue_project(args.queue_project)
        except (ValueError, OSError, ImportError, TypeError) as error:
            messagebox.showerror("Cannot load queue project", str(error), parent=window)
        else:
            if args.start_queue:
                app.run_queue()
    elif args.model:
        app.show_model(args.model)
        app.model_selected()
        if args.model == HER_MODEL:
            app.show_audio_mode("silent")
    window.mainloop()


if __name__ == "__main__":
    main()
