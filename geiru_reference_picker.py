"""Cancel-safe local reference editor for the Geiru desktop app."""

from dataclasses import replace
import gc
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from geiru_references import ReferenceSet, SUBJECT_LABELS, VideoReference


PHOTO_TYPES = (("Pictures", "*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff"),)
VIDEO_TYPES = (("Videos", "*.mp4 *.mov *.mkv *.webm *.avi *.m4v"),)
AUDIO_TYPES = (("Audio", "*.wav *.mp3 *.flac *.m4a *.aac *.ogg *.opus *.wma"),)
PICTURE_ROLE_LABELS = {"": "General reference", "me": "Me — identity", "her": "Her — identity"}


def preset_references(selection, subject, presets):
    """Replace saved portraits on an explicit subject change, retaining other media."""
    preset = presets.get(subject)
    replace_identities = preset is not None or subject == "auto"
    roles = selection.picture_roles or ("",) * len(selection.pictures)
    known = {Path(path).resolve() for item in presets.values() for path in item.references.pictures}
    unwanted = {Path(path).resolve() for key, item in presets.items()
                if key not in (subject, "both") for path in item.references.pictures}
    retained = []
    for path, role in zip(selection.pictures, roles):
        # Timeline snapshots use managed copies with different paths. A role
        # identifies those portraits even when their original path is unknown.
        if role and replace_identities:
            continue
        if subject in ("me", "her") and (role not in ("", subject) or Path(path).resolve() in unwanted):
            continue
        if replace_identities and Path(path).resolve() in known:
            continue
        retained.append((path, role))
    saved = []
    if preset:
        saved_roles = preset.references.picture_roles or ("",) * len(preset.references.pictures)
        saved = list(zip(preset.references.pictures, saved_roles))
    saved_paths = {Path(path).resolve() for path, _ in saved}
    pictures = saved + [(path, role) for path, role in retained
                        if Path(path).resolve() not in saved_paths]
    if len(pictures) > 8:
        raise ValueError("The saved portraits plus your other pictures exceed 8 extra pictures. "
                         "Remove some pictures, then choose the person again.")
    known_audios = {Path(path).resolve() for item in presets.values() for path in item.references.audios}
    preset_audios = list(preset.references.audios) if preset else []
    preset_audio_paths = {Path(path).resolve() for path in preset_audios}
    audios = preset_audios + [path for path in selection.audios
                              if Path(path).resolve() not in known_audios
                              and Path(path).resolve() not in preset_audio_paths]
    if len(audios) > 3:
        raise ValueError("The saved voice plus your other sounds exceed 3 audio references. "
                         "Remove a sound, then choose the person again.")
    return replace(selection, subject=subject, pictures=tuple(path for path, _ in pictures),
                   picture_roles=tuple(role for _, role in pictures), audios=tuple(audios))


def preset_start(primary_photo, subject, presets, allow_change=True):
    """Use a preset start only for an empty source or another preset start."""
    preset = presets.get(subject)
    starts = {Path(item.start).resolve() for item in presets.values()}
    if allow_change and preset and (primary_photo is None or Path(primary_photo).resolve() in starts):
        return Path(preset.start)
    return primary_photo


class ReferenceEditor(tk.Toplevel):
    """Edit private copies; publish a ReferenceSet only when Apply is pressed."""

    def __init__(self, parent, selection, primary_photo, *, identity_presets=None, allow_start_change=True):
        super().__init__(parent)
        self.withdraw()
        self.result = None
        self.primary_photo = Path(primary_photo) if primary_photo else None
        self.identity_presets = identity_presets or {}
        self.allow_start_change = allow_start_change
        self.pictures = list(selection.pictures)
        self.picture_roles = list(selection.picture_roles or ("",) * len(selection.pictures))
        self.videos = list(selection.videos)
        self.audios = list(selection.audios)
        self.subject = tk.StringVar(self, value=SUBJECT_LABELS.get(selection.subject, SUBJECT_LABELS["auto"]))
        self.applied_subject = selection.subject
        self.picture_role = tk.StringVar(self, value=PICTURE_ROLE_LABELS[""])
        self.primary_caption = tk.StringVar(self)
        self.profile_hint = tk.StringVar(self)
        self.soundtrack = tk.BooleanVar(self, value=False)
        self.counts = tk.StringVar(self)
        self.audio_order = tk.StringVar(self)
        self.title("Geiru — People and references")
        self.resizable(True, True)
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.transient(parent.winfo_toplevel())

        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(4, weight=1)
        ttk.Label(body, text="People and optional references", font=("Segoe UI", 14, "bold")).grid(
            row=0, column=0, sticky="w")
        subject_row = ttk.Frame(body)
        subject_row.grid(row=1, column=0, sticky="ew", pady=(10, 5))
        ttk.Label(subject_row, text="Who should appear?").pack(side="left")
        self.subject_choice = ttk.Combobox(subject_row, textvariable=self.subject,
                                         values=tuple(SUBJECT_LABELS.values()), state="readonly", width=29)
        self.subject_choice.pack(side="left", padx=(10, 0))
        self.subject_choice.bind("<<ComboboxSelected>>", self._subject_selected)
        if self.identity_presets:
            ttk.Button(subject_row, text="Reload saved portraits", command=self._subject_selected).pack(
                side="left", padx=(10, 0))
        ttk.Label(body, text="For a solo clip, choose a starting photo of that person alone. "
                  "Use the numbered labels in your prompt to describe what each extra reference contributes.", wraplength=700).grid(
                      row=2, column=0, sticky="ew", pady=(0, 8))
        starting = ttk.Frame(body)
        starting.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(starting, textvariable=self.primary_caption, anchor="w", wraplength=700).pack(anchor="w")
        ttk.Label(starting, textvariable=self.profile_hint, anchor="w", wraplength=700).pack(anchor="w")
        self._update_primary_caption()

        notebook = ttk.Notebook(body)
        notebook.grid(row=4, column=0, sticky="nsew")
        self.picture_tree = self._media_tab(notebook, "Pictures", "Extra pictures become <Picture 2> through "
                                             "<Picture 9>.", "picture")
        self.video_tree = self._media_tab(notebook, "Videos", "Add up to 3 videos. Geiru uses up to the first "
                                           "15 seconds. Enable a video's soundtrack below to include its sound.", "video")
        self.audio_tree = self._media_tab(notebook, "Audio", "Add up to 3 audio files, using the first 15 seconds. Enabled video "
                                           "soundtracks receive the first audio numbers.", "audio")
        ttk.Label(body, textvariable=self.counts).grid(row=5, column=0, sticky="w", pady=(8, 3))
        ttk.Label(body, textvariable=self.audio_order, wraplength=700, anchor="w").grid(
            row=6, column=0, sticky="ew", pady=(0, 8))
        actions = ttk.Frame(body)
        actions.grid(row=7, column=0, sticky="ew")
        ttk.Button(actions, text="Cancel", command=self.cancel).pack(side="right")
        ttk.Button(actions, text="Apply references", command=self.apply).pack(side="right", padx=(0, 8))
        self.bind("<Escape>", self.cancel)
        self.refresh()
        self.update_idletasks()
        # Fit inside an 800 x 600 desktop, including the native window frame.
        width = min(760, max(620, self.winfo_screenwidth() - 40))
        height = min(530, max(450, self.winfo_screenheight() - 85))
        self.minsize(620, 450)
        self.geometry(f"{width}x{height}")
        self.update_idletasks()
        x = max(0, parent.winfo_rootx() + (parent.winfo_width() - width) // 2)
        y = max(0, parent.winfo_rooty() + (parent.winfo_height() - height) // 2)
        x = min(x, max(0, self.winfo_screenwidth() - width - 20))
        y = min(y, max(0, self.winfo_screenheight() - height - 65))
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.subject_choice.focus_set()

    def _media_tab(self, notebook, title, hint, kind):
        frame = ttk.Frame(notebook, padding=10)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        notebook.add(frame, text=title)
        ttk.Label(frame, text=hint, wraplength=660).grid(row=0, column=0, sticky="ew", pady=(0, 6))
        table = ttk.Frame(frame)
        table.grid(row=1, column=0, sticky="nsew")
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        columns = (("reference", "file", "sound") if kind == "video" else
                   ("reference", "file", "role") if kind == "picture" else ("reference", "file"))
        tree = ttk.Treeview(table, columns=columns, show="headings", selectmode="browse", height=5)
        tree.heading("reference", text="Prompt reference")
        tree.column("reference", width=115, minwidth=100, stretch=False)
        tree.heading("file", text="File name")
        tree.column("file", width=340, minwidth=120)
        if kind == "video":
            tree.heading("sound", text="Embedded soundtrack")
            tree.column("sound", width=145, minwidth=125, stretch=False)
            tree.bind("<<TreeviewSelect>>", self._video_selected)
        elif kind == "picture":
            tree.heading("role", text="Identity binding")
            tree.column("role", width=130, minwidth=115, stretch=False)
            tree.bind("<<TreeviewSelect>>", self._picture_selected)
        tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(table, orient="vertical", command=tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=scroll.set)
        buttons = ttk.Frame(frame)
        buttons.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(buttons, text="Add files…", command=lambda: self.add(kind)).pack(side="left")
        ttk.Button(buttons, text="Remove", command=lambda: self.remove(kind)).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="Move up", command=lambda: self.move(kind, -1)).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="Move down", command=lambda: self.move(kind, 1)).pack(side="left", padx=(6, 0))
        ttk.Button(buttons, text="Clear", command=lambda: self.clear(kind)).pack(side="right")
        if kind == "video":
            self.soundtrack_check = ttk.Checkbutton(frame, text="Use selected video's embedded soundtrack",
                                                   variable=self.soundtrack, command=self._set_soundtrack,
                                                   state="disabled")
            self.soundtrack_check.grid(row=3, column=0, sticky="w", pady=(8, 0))
        elif kind == "picture":
            role_row = ttk.Frame(frame)
            role_row.grid(row=3, column=0, sticky="ew", pady=(8, 0))
            ttk.Label(role_row, text="Selected picture belongs to:").pack(side="left")
            self.role_choice = ttk.Combobox(role_row, textvariable=self.picture_role,
                values=tuple(PICTURE_ROLE_LABELS.values()), state="disabled", width=23)
            self.role_choice.pack(side="left", padx=(8, 0))
            self.role_choice.bind("<<ComboboxSelected>>", self._set_picture_role)
        return tree

    def _selection(self):
        return ReferenceSet(subject=self.applied_subject, pictures=tuple(self.pictures),
                            videos=tuple(self.videos), audios=tuple(self.audios),
                            picture_roles=tuple(self.picture_roles) if any(self.picture_roles) else ())

    def _update_primary_caption(self):
        name = self.primary_photo.name if self.primary_photo else "No starting photo selected"
        self.primary_caption.set(f"<Picture 1> · Starting photo: {name}")
        if self.identity_presets:
            self.profile_hint.set("Saved local portraits available: choose a person to load them; review identity bindings below.")
        else:
            self.profile_hint.set("No saved portraits configured. Add your own references below.")

    def _subject_selected(self, _event=None):
        subject = next((key for key, label in SUBJECT_LABELS.items() if label == self.subject.get()), "auto")
        try:
            selection = preset_references(self._selection(), subject, self.identity_presets)
        except ValueError as error:
            self.subject.set(SUBJECT_LABELS[self.applied_subject])
            messagebox.showerror("Check the pictures", str(error), parent=self)
            return
        self.applied_subject = subject
        self.pictures = list(selection.pictures)
        self.picture_roles = list(selection.picture_roles)
        self.primary_photo = preset_start(self.primary_photo, subject, self.identity_presets, self.allow_start_change)
        self._update_primary_caption()
        if subject == "auto":
            self.profile_hint.set("Following photo and prompt. Identity portraits cleared; general references retained.")
        elif self.identity_presets:
            self.profile_hint.set("Saved portraits loaded. You can remove, reorder or add references below."
                                  if subject in self.identity_presets else "No saved portraits for this choice; manual references retained.")
        self.refresh()

    def _picture_selected(self, _event=None):
        index = self._index(self.picture_tree)
        enabled = index is not None and index < len(self.pictures)
        self.role_choice.configure(state="readonly" if enabled else "disabled")
        self.picture_role.set(PICTURE_ROLE_LABELS[self.picture_roles[index] if enabled else ""])

    def _set_picture_role(self, _event=None):
        index = self._index(self.picture_tree)
        if index is not None:
            self.picture_roles[index] = next(key for key, label in PICTURE_ROLE_LABELS.items()
                                            if label == self.picture_role.get())
            self.refresh("picture", index)

    def _group(self, kind):
        return {"picture": (self.pictures, self.picture_tree, 8, PHOTO_TYPES),
                "video": (self.videos, self.video_tree, 3, VIDEO_TYPES),
                "audio": (self.audios, self.audio_tree, 3, AUDIO_TYPES)}[kind]

    @staticmethod
    def _index(tree):
        selected = tree.selection()
        return int(selected[0]) if selected else None

    def add(self, kind):
        items, _tree, limit, filetypes = self._group(kind)
        if len(items) >= limit:
            messagebox.showinfo("Reference limit", f"You can add up to {limit} extra {kind} files. "
                                "Remove a file to add another.", parent=self)
            return
        chosen = filedialog.askopenfilenames(parent=self, title=f"Choose {kind} references",
                                             filetypes=filetypes + (("All files", "*.*"),))
        if not chosen:
            return
        if len(items) + len(chosen) > limit:
            messagebox.showinfo("Reference limit", f"Choose at most {limit - len(items)} more {kind} files. "
                                "No files were added.", parent=self)
            return
        paths = [Path(path) for path in chosen]
        if any(not path.is_file() for path in paths):
            messagebox.showerror("File unavailable", "One of the chosen files is unavailable. Choose local files "
                                 "that are downloaded to this PC.", parent=self)
            return
        first = len(items)
        items.extend(VideoReference(path=path, soundtrack=False) if kind == "video" else path for path in paths)
        if kind == "picture":
            self.picture_roles.extend([""] * len(paths))
        self.refresh(kind, first)

    def remove(self, kind):
        items, tree, _limit, _types = self._group(kind)
        index = self._index(tree)
        if index is not None:
            del items[index]
            if kind == "picture":
                del self.picture_roles[index]
            self.refresh(kind, min(index, len(items) - 1))

    def move(self, kind, direction):
        items, tree, _limit, _types = self._group(kind)
        index = self._index(tree)
        if index is not None and 0 <= index + direction < len(items):
            destination = index + direction
            items[index], items[destination] = items[destination], items[index]
            if kind == "picture":
                self.picture_roles[index], self.picture_roles[destination] = self.picture_roles[destination], self.picture_roles[index]
            self.refresh(kind, destination)

    def clear(self, kind):
        self._group(kind)[0].clear()
        if kind == "picture":
            self.picture_roles.clear()
        self.refresh()

    def _video_selected(self, _event=None):
        index = self._index(self.video_tree)
        enabled = index is not None and index < len(self.videos)
        self.soundtrack_check.configure(state="normal" if enabled else "disabled")
        self.soundtrack.set(self.videos[index].soundtrack if enabled else False)

    def _set_soundtrack(self):
        index = self._index(self.video_tree)
        if index is not None:
            self.videos[index] = VideoReference(path=self.videos[index].path, soundtrack=self.soundtrack.get())
            self.refresh("video", index)

    def refresh(self, selected_kind=None, selected_index=None):
        audio_number = 0
        summaries = []
        for kind in ("picture", "video", "audio"):
            items, tree, _limit, _types = self._group(kind)
            previous = self._index(tree)
            tree.delete(*tree.get_children())
            for index, item in enumerate(items):
                if kind == "picture":
                    values = (f"<Picture {index + 2}>", Path(item).name, PICTURE_ROLE_LABELS[self.picture_roles[index]])
                elif kind == "video":
                    sound = "Off"
                    if item.soundtrack:
                        audio_number += 1
                        sound = f"<Audio {audio_number}>"
                        summaries.append(f"{sound} = Video {index + 1} sound")
                    values = (f"<Video {index + 1}>", Path(item.path).name, sound)
                else:
                    audio_number += 1
                    token = f"<Audio {audio_number}>"
                    values = (token, Path(item).name)
                    summaries.append(f"{token} = audio file {index + 1}")
                tree.insert("", "end", iid=str(index), values=values)
            select = selected_index if kind == selected_kind else previous
            if select is not None and 0 <= select < len(items):
                tree.selection_set(str(select))
                tree.see(str(select))
        paired = sum(bool(video.soundtrack) for video in self.videos)
        self.counts.set(f"Extra pictures: {len(self.pictures)}/8    Videos: {len(self.videos)}/3    "
                        f"Audio files: {len(self.audios)}/3    Video soundtracks: {paired}")
        self.audio_order.set("Audio prompt references: " + ("; ".join(summaries) if summaries else "none selected"))
        self._video_selected()
        self._picture_selected()

    def apply(self):
        if len(self.pictures) > 8 or len(self.videos) > 3 or len(self.audios) > 3:
            messagebox.showerror("Reference limit", "Keep at most 8 extra pictures, 3 videos and 3 separate "
                                 "audio files.", parent=self)
            return
        subject = next((key for key, label in SUBJECT_LABELS.items() if label == self.subject.get()), "auto")
        self.result = ReferenceSet(subject=subject, pictures=tuple(self.pictures),
                                   videos=tuple(self.videos), audios=tuple(self.audios),
                                   picture_roles=tuple(self.picture_roles) if any(self.picture_roles) else ())
        self.destroy()

    def cancel(self, _event=None):
        self.result = None
        self.destroy()


def edit_references(parent, selection: ReferenceSet | None, primary_photo: Path | None, *,
                    identity_presets=None, allow_start_change=True, on_primary_changed=None) -> ReferenceSet | None:
    """Return the explicitly applied selection, or None when the dialog is cancelled."""
    options = {}
    if identity_presets or not allow_start_change:
        options = dict(identity_presets=identity_presets, allow_start_change=allow_start_change)
    editor = ReferenceEditor(parent, selection or ReferenceSet(), primary_photo, **options)
    editor.wait_visibility()
    editor.grab_set()
    parent.wait_window(editor)
    if editor.result is not None and on_primary_changed is not None:
        on_primary_changed(editor.primary_photo)
    result = editor.result
    # Finalize the destroyed dialog's Tk variables on the UI thread before a render worker starts.
    del editor
    gc.collect()
    return result
