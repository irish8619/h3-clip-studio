"""Make a picture: tick photos from the photo library, describe the picture, save a still a shot can start from."""
from __future__ import annotations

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
from tkinter import messagebox, scrolledtext, ttk

from PIL import Image, ImageOps, ImageTk

import geiru_still as still
from geiru_still import time_hint

THUMB = 116
COLUMNS = 6
CHOSEN = "#1a73e8"


class StillWindow:
    def __init__(self, app):
        self.app = app
        self.root = Path(app.root)
        self.library = self.root / "Photo library"
        self.output_dir = self.root / "clips" / "Stills"
        self.settings_path = self.root / "session" / "still-settings.json"
        self.engine_path = self.root / "geiru_still.py"
        self.events = queue.Queue()
        self.running = False
        self.result_path = None
        self.folder = None
        self.selected = []
        self.cells = {}
        self.thumbs = {}
        self.load_token = 0
        self.settings = self.read_settings()
        self.library.mkdir(parents=True, exist_ok=True)

        window = self.window = tk.Toplevel(app.window)
        window.title("Geiru — Make a picture")
        window.geometry(f"900x{min(820, max(620, window.winfo_screenheight() - 110))}")
        window.minsize(800, 600)
        window.protocol("WM_DELETE_WINDOW", self.close)
        self.blank = ImageTk.PhotoImage(Image.new("RGB", (THUMB, THUMB), "#dcdcdc"), master=window)
        self.folder_label = tk.StringVar()
        self.count_label = tk.StringVar()
        self.shape_label = tk.StringVar(value=still.SHAPES[self.settings.get("shape", "tall")][0])
        self.same_person = tk.BooleanVar(value=bool(self.settings.get("same_person", True)))
        self.status = tk.StringVar(value="Tick the photos to use, describe the picture, then press Make picture.")

        body = ttk.Frame(window, padding=20)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)
        ttk.Label(body, text="Make a picture", font=("Segoe UI", 18, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(body, wraplength=840, text=(
            "Tick the photos that show the person, in the order you want them numbered, then describe the picture. "
            f"Four photos is a good balance. Up to {still.MAX_PICTURES} gives the closest likeness but takes longer. "
            "The finished picture can start a video.")).grid(row=1, column=0, sticky="w", pady=(4, 12))

        library_row = ttk.Frame(body)
        library_row.grid(row=2, column=0, sticky="ew")
        ttk.Label(library_row, text="Photo folder").pack(side="left")
        self.folder_choice = ttk.Combobox(library_row, textvariable=self.folder_label, state="readonly", width=28)
        self.folder_choice.bind("<<ComboboxSelected>>", self.folder_selected)
        self.folder_choice.pack(side="left", padx=(10, 0))
        self.library_button = ttk.Button(library_row, text="Open photo library…", command=self.open_library)
        self.library_button.pack(side="left", padx=(8, 0))
        self.refresh_button = ttk.Button(library_row, text="Refresh", command=self.refresh)
        self.refresh_button.pack(side="left", padx=(8, 0))
        ttk.Label(library_row, textvariable=self.count_label).pack(side="right")

        grid_frame = ttk.Frame(body)
        grid_frame.grid(row=3, column=0, sticky="nsew", pady=(8, 0))
        grid_frame.columnconfigure(0, weight=1)
        grid_frame.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(grid_frame, highlightthickness=1, highlightbackground="#b0b0b0", background="#f4f4f4")
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(grid_frame, orient="vertical", command=self.canvas.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.inner = tk.Frame(self.canvas, background="#f4f4f4")
        self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<MouseWheel>", self.wheel)

        pick_row = ttk.Frame(body)
        pick_row.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        self.stock_button = ttk.Button(pick_row, text=f"Use the first {still.DEFAULT_PICTURES}", command=self.use_stock)
        self.stock_button.pack(side="left")
        self.clear_button = ttk.Button(pick_row, text="Untick all", command=self.clear_selection)
        self.clear_button.pack(side="left", padx=(8, 0))
        ttk.Label(pick_row, text="Shape").pack(side="left", padx=(24, 0))
        self.shape_choice = ttk.Combobox(pick_row, textvariable=self.shape_label, state="readonly", width=18,
                                         values=tuple(label for label, _, _ in still.SHAPES.values()))
        self.shape_choice.pack(side="left", padx=(10, 0))
        self.same_check = ttk.Checkbutton(pick_row, variable=self.same_person,
                                          text="The photos all show one person. Keep their likeness.")
        self.same_check.pack(side="right")

        ttk.Label(body, text="Describe the picture", font=("Segoe UI", 10, "bold")).grid(
            row=5, column=0, sticky="w", pady=(14, 0))
        ttk.Label(body, text="Say where the person is, what they wear and do, and the light. "
                             "You can point at one photo as <Picture 2>.").grid(row=6, column=0, sticky="w", pady=(3, 5))
        self.prompt = scrolledtext.ScrolledText(body, height=4, wrap="word", font=("Segoe UI", 10))
        self.prompt.grid(row=7, column=0, sticky="ew")

        action_row = ttk.Frame(body)
        action_row.grid(row=8, column=0, sticky="ew", pady=(12, 5))
        self.make_button = ttk.Button(action_row, text="Make picture", command=self.make)
        self.make_button.pack(side="left")
        self.open_button = ttk.Button(action_row, text="Open picture", command=self.open_picture, state="disabled")
        self.open_button.pack(side="left", padx=(8, 0))
        self.use_button = ttk.Button(action_row, text="Use as starting photo", command=self.use_as_start,
                                     state="disabled")
        self.use_button.pack(side="left", padx=(8, 0))
        ttk.Button(action_row, text="Open pictures folder", command=self.open_output).pack(side="left", padx=(8, 0))

        status_row = ttk.Frame(body)
        status_row.grid(row=9, column=0, sticky="ew")
        status_row.columnconfigure(0, weight=1)
        ttk.Label(status_row, textvariable=self.status, wraplength=650).grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(status_row, mode="determinate", maximum=still.STEPS, length=150)
        self.progress.grid(row=0, column=1, sticky="e", padx=(12, 0))

        self.refresh()
        self.poll_id = window.after(100, self.poll)

    # Settings ---------------------------------------------------------------------------------

    def read_settings(self):
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError):
            return {}
        if (not isinstance(data, dict) or data.get("shape", "tall") not in still.SHAPES
                or not isinstance(data.get("selections", {}), dict)):
            return {}
        return data

    def save_settings(self):
        selections = dict(self.settings.get("selections", {}))
        if self.folder is not None:
            selections[self.folder_name(self.folder)] = [path.name for path in self.selected]
        self.settings = {"folder": self.folder_name(self.folder) if self.folder else "",
                         "shape": self.shape_key(), "same_person": bool(self.same_person.get()),
                         "selections": selections}
        try:
            self.settings_path.parent.mkdir(parents=True, exist_ok=True)
            self.settings_path.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")
        except OSError:
            pass  # Remembering the choice is a convenience only.

    def shape_key(self):
        return next(key for key, (label, _, _) in still.SHAPES.items() if label == self.shape_label.get())

    # Library ----------------------------------------------------------------------------------

    def folder_name(self, folder):
        return "(photo library)" if folder == self.library else folder.name

    def refresh(self):
        if self.folder is not None:
            self.save_settings()
        folders = still.library_folders(self.library)
        names = [self.folder_name(folder) for folder in folders]
        self.folder_choice.configure(values=names)
        wanted = self.folder_name(self.folder) if self.folder is not None else self.settings.get("folder", "")
        if wanted in names:
            self.show_folder(folders[names.index(wanted)])
        elif folders:
            self.show_folder(folders[0])
        else:
            self.folder = None
            self.folder_label.set("")
            self.show_photos([])
            self.status.set("The photo library is empty. Press Open photo library, copy photos in, then press Refresh.")

    def folder_selected(self, _event=None):
        self.save_settings()
        folders = {self.folder_name(folder): folder for folder in still.library_folders(self.library)}
        if self.folder_label.get() in folders:
            self.show_folder(folders[self.folder_label.get()])

    def show_folder(self, folder):
        self.folder = folder
        self.folder_label.set(self.folder_name(folder))
        photos = still.library_photos(folder)
        saved = self.settings.get("selections", {}).get(self.folder_name(folder))
        if isinstance(saved, list):
            by_name = {path.name: path for path in photos}
            self.selected = [by_name[name] for name in saved if name in by_name][:still.MAX_PICTURES]
        else:
            self.selected = still.default_selection(folder)
        self.show_photos(photos)

    def show_photos(self, photos):
        self.load_token += 1
        for child in self.inner.winfo_children():
            child.destroy()
        self.cells, self.thumbs = {}, {}
        for index, path in enumerate(photos):
            cell = tk.Label(self.inner, image=self.blank, compound="top", font=("Segoe UI", 8), width=THUMB,
                            wraplength=THUMB, borderwidth=0, highlightthickness=3, cursor="hand2", padx=2, pady=2)
            cell.grid(row=index // COLUMNS, column=index % COLUMNS, padx=4, pady=4)
            cell.bind("<Button-1>", lambda _event, chosen=path: self.toggle(chosen))
            cell.bind("<MouseWheel>", self.wheel)
            self.cells[path] = cell
        self.canvas.yview_moveto(0)
        self.show_selection()
        if photos:
            threading.Thread(target=self.load_thumbnails, args=(self.load_token, list(photos)), daemon=True).start()

    def load_thumbnails(self, token, photos):
        for path in photos:
            if token != self.load_token:
                return
            try:
                with Image.open(path) as image:
                    image.draft("RGB", (THUMB * 2, THUMB * 2))  # Fast partial decode for large JPEGs.
                    picture = ImageOps.exif_transpose(image)
                    picture.thumbnail((THUMB, THUMB), Image.Resampling.LANCZOS)
                    picture = ImageOps.pad(picture.convert("RGB"), (THUMB, THUMB), color="#dcdcdc")
            except Exception:  # An unreadable file keeps its grey tile and filename.
                continue
            self.events.put(("thumb", (token, path, picture)))

    def wheel(self, event):
        self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    # Selection --------------------------------------------------------------------------------

    def toggle(self, path):
        if self.running:
            return
        if path in self.selected:
            self.selected.remove(path)
        elif len(self.selected) >= still.MAX_PICTURES:
            self.status.set(f"You can use up to {still.MAX_PICTURES} photos. Untick one to choose another.")
            return
        else:
            self.selected.append(path)
        self.show_selection()

    def use_stock(self):
        if self.folder is not None and not self.running:
            self.selected = still.default_selection(self.folder)
            self.show_selection()

    def clear_selection(self):
        if not self.running:
            self.selected = []
            self.show_selection()

    def show_selection(self):
        for path, cell in self.cells.items():
            if path in self.selected:
                cell.configure(text=f"Picture {self.selected.index(path) + 1}", highlightbackground=CHOSEN,
                               highlightcolor=CHOSEN, background="#dbe8fb", font=("Segoe UI", 8, "bold"))
            else:
                name = path.stem if len(path.stem) <= 34 else path.stem[:33] + "…"
                cell.configure(text=name, highlightbackground="#f4f4f4", highlightcolor="#f4f4f4",
                               background="#f4f4f4", font=("Segoe UI", 8))
        count = len(self.selected)
        self.count_label.set(f"{count} of {still.MAX_PICTURES} photos ticked · {time_hint(count)}")

    # Making -----------------------------------------------------------------------------------

    def make(self):
        if self.running:
            return
        if self.app.running:
            messagebox.showinfo("A video is rendering", "Only one job can use the graphics card at a time.\n"
                                "Make the picture after the current shot finishes.", parent=self.window)
            return
        prompt = self.prompt.get("1.0", "end-1c").strip()
        missing = [path.name for path in self.selected if not path.is_file()]
        try:
            if not prompt:
                raise ValueError("Describe the picture first.")
            if missing:
                raise ValueError("These photos are no longer in the library: " + ", ".join(missing) +
                                 ".\nPress Refresh and tick the photos again.")
            if not self.engine_path.is_file():
                raise ValueError(f"The picture engine is missing: {self.engine_path}")
        except ValueError as error:
            messagebox.showerror("Could not start the picture", str(error), parent=self.window)
            return
        self.save_settings()
        self.running = True
        self.set_controls()
        self.progress.configure(value=0)
        self.status.set("Starting. The first picture also loads the model.")
        threading.Thread(target=self.run_engine, daemon=True, args=(
            prompt, [str(path) for path in self.selected], self.shape_key(), bool(self.same_person.get()))).start()

    def run_engine(self, prompt, photos, shape, same_person):
        code, output, problem = -1, None, ""
        try:
            private_dir = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "Geiru Clip Studio" / "private"
            private_dir.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="picture-", dir=private_dir) as temporary:
                prompt_file = Path(temporary) / "prompt.txt"
                prompt_file.write_text(prompt, encoding="utf-8")
                photos_file = Path(temporary) / "photos.json"
                photos_file.write_text(json.dumps(photos), encoding="utf-8")
                command = [sys.executable, "-u", str(self.engine_path), "--prompt-file", str(prompt_file),
                           "--pictures-file", str(photos_file), "--shape", shape,
                           "--same-person" if same_person else "--no-same-person"]
                environment = os.environ.copy()
                environment["PYTHONIOENCODING"] = "utf-8"
                with subprocess.Popen(command, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                      env=environment,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
                    for line in process.stdout:
                        line = line.rstrip()
                        if line.startswith("OUTPUT "):
                            output = Path(line[7:].strip().strip('"'))
                        elif line.startswith("ERROR "):
                            problem = line[6:]
                        elif line:
                            self.events.put(("line", line))
                    code = process.wait()
        except Exception as error:
            problem = str(error)
        self.events.put(("finished", (code, output, problem)))

    def handle_line(self, line):
        progress = re.fullmatch(r"PROGRESS (\d+)/(\d+)", line)
        if progress:
            step, total = int(progress.group(1)), int(progress.group(2))
            self.progress.configure(value=step, maximum=total)
            self.status.set(f"Drawing the picture: step {step} of {total}.")
        elif line.startswith("STATUS "):
            self.status.set(line[7:])
        elif line.startswith("Waiting for the active render"):
            self.status.set(line)

    def finish(self, code, output, problem):
        self.running = False
        if code == 0 and output is not None and output.is_file():
            self.result_path = output
            self.progress.configure(value=self.progress.cget("maximum"))
            self.status.set(f"Saved {output.name}. Open it, or use it as the starting photo for a video.")
        else:
            self.progress.configure(value=0)
            self.status.set("The picture did not finish. " + (problem or "No reason was reported."))
        self.set_controls()

    def set_controls(self):
        busy = "disabled" if self.running else "normal"
        for widget in (self.make_button, self.library_button, self.refresh_button, self.stock_button,
                       self.clear_button, self.same_check, self.prompt):
            widget.configure(state=busy)
        for widget in (self.folder_choice, self.shape_choice):
            widget.configure(state="disabled" if self.running else "readonly")
        ready = "normal" if not self.running and self.result_path else "disabled"
        self.open_button.configure(state=ready)
        self.use_button.configure(state=ready)

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "thumb":
                    token, path, picture = value
                    if token == self.load_token and path in self.cells:
                        self.thumbs[path] = ImageTk.PhotoImage(picture, master=self.window)
                        self.cells[path].configure(image=self.thumbs[path])
                elif kind == "line":
                    self.handle_line(value)
                elif kind == "finished":
                    self.finish(*value)
        except queue.Empty:
            pass
        self.poll_id = self.window.after(100, self.poll)

    # Results ----------------------------------------------------------------------------------

    def use_as_start(self):
        if self.result_path is None:
            return
        if self.app.running:
            messagebox.showinfo("A video is rendering", "Choose the starting photo after the current shot finishes.",
                                parent=self.window)
            return
        self.app.source.set(str(self.result_path))
        self.status.set("Set as the starting photo in the main window.")

    def open_picture(self):
        if self.result_path is not None:
            self.open_path(self.result_path)

    def open_output(self):
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.open_path(self.output_dir)

    def open_library(self):
        self.library.mkdir(parents=True, exist_ok=True)
        self.open_path(self.folder if self.folder is not None else self.library)

    def open_path(self, path):
        try:
            os.startfile(str(path))
        except OSError as error:
            messagebox.showerror("Could not open", str(error), parent=self.window)

    def close(self):
        if self.running:
            messagebox.showinfo("Picture is still finishing", "Leave this window open until the picture is saved.\n"
                                "You can minimize it and use other apps.", parent=self.window)
            return
        self.save_settings()
        self.load_token += 1
        self.window.after_cancel(self.poll_id)
        self.window.destroy()
