"""Loop controls, boundary preview and verified image-sequence export."""

from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from PIL import Image, ImageChops, ImageTk

from .workbench_errors import describe_error
from .workbench_loops import MODES, LoopRegion, export_loop_gif, export_loop_png, inspect_loop, suggest_lengths


class LoopInspector(tk.Toplevel):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.title("Loop Inspector")
        self.geometry("995x720")
        self.minsize(825, 640)
        self.transient(editor.winfo_toplevel())
        self.configure(bg="#191a1e")
        start, end = editor.loop_region.start, editor.loop_region.end
        self.start = tk.StringVar(value=str(start))
        self.end = tk.StringVar(value=str(end))
        self.fps = tk.StringVar(value="30")
        self.repetitions = tk.StringVar(value="2")
        self.include_intro = tk.BooleanVar(value=True)
        self.mode = tk.StringVar(value=MODES[0])
        excerpt = editor.model.palette_excerpt
        self.palette_start = tk.StringVar(value=str(excerpt[0]) if excerpt else "")
        self.palette_end = tk.StringVar(value=str(excerpt[1]) if excerpt else "")
        self.room_clip = tk.StringVar(value=editor.model.room_clip or "Packaged timeline")
        self.status = tk.StringVar()
        self.suggestions = tk.StringVar()
        self.photos = []
        self.seam_timer = None
        self.seam_photo = None
        self.build()
        self.refresh()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda event: self.close())

    def build(self):
        form = ttk.Frame(self, padding=12)
        form.pack(fill="x")
        for label, var in (("Start (ms)", self.start), ("End (ms)", self.end), ("FPS", self.fps)):
            ttk.Label(form, text=label).pack(side="left", padx=(0, 4))
            ttk.Entry(form, textvariable=var, width=8).pack(side="left", padx=(0, 10))
        ttk.Button(form, text="Apply & inspect", command=lambda: self.run("Inspect loop", self.apply)).pack(side="left")
        ttk.Button(form, text="Preview seam", command=lambda: self.run("Preview loop seam", self.play_seam)).pack(side="left", padx=5)

        room = ttk.Frame(self, padding=(12, 0, 12, 8))
        room.pack(fill="x")
        names = tuple(name for name, _, _ in self.editor.model.base.entities)
        ttk.Label(room, text="Room tracks").pack(side="left", padx=(0, 4))
        self.room_options = ttk.Combobox(room, textvariable=self.room_clip, width=22, state="readonly",
                                        values=("Packaged timeline", *names))
        self.room_options.pack(side="left", padx=(0, 10))
        ttk.Label(room, text="Repeat palette excerpt (ms)").pack(side="left", padx=(0, 4))
        for var in self.palette_start, self.palette_end:
            ttk.Entry(room, textvariable=var, width=8).pack(side="left", padx=(0, 5))
        ttk.Label(room, text="Leave both blank for packaged timing", foreground="#b9b5af").pack(side="left")

        self.visuals = ttk.Frame(self, padding=(12, 0, 12, 8))
        self.visuals.pack(fill="x")
        for column in range(3):
            self.visuals.columnconfigure(column, weight=1, uniform="boundary")
        self.thumbnails = []
        for column, caption in enumerate(("Loop start", "Last sampled frame", "Exact endpoint difference")):
            cell = ttk.Frame(self.visuals, padding=4)
            cell.grid(row=0, column=column, sticky="nsew")
            ttk.Label(cell, text=caption, foreground="#b9b5af").pack(anchor="w")
            label = ttk.Label(cell, anchor="center")
            label.pack(fill="both", expand=True)
            self.thumbnails.append(label)

        results = ttk.Frame(self, padding=(12, 0, 12, 0))
        results.pack(fill="both", expand=True)
        self.rows = ttk.Treeview(results, columns=("track", "status", "detail"), show="headings", height=6)
        for key, label, width in zip(("track", "status", "detail"), ("Track", "Result", "Boundary check"), (178, 100, 627)):
            self.rows.heading(key, text=label)
            self.rows.column(key, width=width, stretch=key == "detail")
        for key, colour in (("Compatible", "#a7d8b3"), ("Authored", "#e8b178"),
                            ("Unverified", "#e8b178"), ("Incompatible", "#ffb0ad")):
            self.rows.tag_configure(key, foreground=colour)
        scroll = ttk.Scrollbar(results, command=self.rows.yview)
        scroll.pack(side="right", fill="y")
        self.rows.configure(yscrollcommand=scroll.set)
        self.rows.pack(fill="both", expand=True)
        ttk.Label(self, textvariable=self.suggestions, padding=(12, 7), wraplength=900,
                  foreground="#b9b5af").pack(fill="x")
        footer = ttk.Frame(self, padding=(12, 0, 12, 8))
        footer.pack(fill="x")
        ttk.Combobox(footer, textvariable=self.mode, values=MODES, state="readonly", width=19).pack(side="left")
        ttk.Label(footer, text="Repetitions").pack(side="left", padx=(12, 4))
        ttk.Entry(footer, textvariable=self.repetitions, width=6).pack(side="left")
        ttk.Checkbutton(footer, text="Include introduction", variable=self.include_intro).pack(side="left", padx=10)
        ttk.Button(footer, text="Export PNG loop…", command=lambda: self.run("Export PNG loop", self.export)).pack(side="left")
        ttk.Button(footer, text="Export loop GIF", command=lambda: self.run("Export loop GIF", self.export_gif)).pack(
            side="left", padx=6)
        ttk.Label(self, textvariable=self.status, padding=(12, 0, 12, 8), wraplength=900).pack(fill="x")

    def run(self, operation, action):
        try:
            action()
        except (ArithmeticError, ValueError, OSError) as exc:
            self.status.set(describe_error(operation, exc))
            self.editor.app.report_error(operation, exc)

    def apply(self):
        editor = self.editor
        region = LoopRegion(int(self.start.get()), int(self.end.get()))
        region.validate(editor.scene.duration_ms)
        rate = Fraction(self.fps.get())
        if not 0 < rate <= 240:
            raise ValueError("Frame rate must be greater than zero and at most 240")
        clip = self.room_clip.get()
        palette = (self.palette_start.get().strip(), self.palette_end.get().strip())
        excerpt = tuple(map(int, palette)) if any(palette) else None
        model = replace(editor.model, room_clip=None if clip == "Packaged timeline" else clip,
                        palette_excerpt=excerpt)
        editor.update_model(model, loop=region, repeat=True)
        self.refresh()
        editor.draw_tracks()

    def refresh(self):
        self.stop_preview()
        scene, region = self.editor.scene, self.editor.loop_region
        fps = Fraction(self.fps.get())
        self.report = inspect_loop(scene, region, fps)
        self.rows.delete(*self.rows.get_children())
        names = {key: layer.name for key, layer in self.editor.model.layers.items()}
        for finding in self.report.findings:
            self.rows.insert("", "end", tags=(finding.status,),
                             values=(names.get(finding.track, finding.track), finding.status, finding.detail))
        diff = self.report.difference
        # Show changed alpha as brightness too, so transparency-only differences remain visible.
        bands = diff.split()
        strength = bands[0]
        for band in bands[1:]:
            strength = ImageChops.lighter(strength, band)
        self.photos = [self.photo(image) for image in (self.report.first, self.report.last, strength)]
        for label, image in zip(self.thumbnails, self.photos):
            label.configure(image=image)
        candidates, note = suggest_lengths(scene, region, fps)
        prefix = "Suggested lengths  " + " / ".join(f"{n:,} ms" for n in candidates) + ". " if candidates else ""
        self.suggestions.set(prefix + note)
        status = ("Strict seamless boundary" if self.report.allowed(MODES[0])
                  else "Creative seamless boundary" if self.report.allowed(MODES[1])
                  else "Incompatible or unverified boundary • Standard repeat is available")
        self.status.set(status + (f" • Repeating first clip of {self.editor.model.room_clip}"
                                  if self.editor.model.room_clip else ""))

    def photo(self, image):
        scale = min(290 / image.width, 126 / image.height)
        size = max(1, int(scale * image.width)), max(1, int(scale * image.height))
        return ImageTk.PhotoImage(image.resize(size, Image.Resampling.NEAREST), master=self)

    def play_seam(self):
        if self.seam_timer is not None:
            self.refresh()
            return
        self.apply()
        scene, region = self.editor.scene, self.editor.loop_region
        fps = Fraction(self.fps.get())
        span = min(600, region.length)
        cursor = region.end - span
        step = 1000 / fps

        def tick():
            nonlocal cursor
            self.seam_timer = None
            self.seam_photo = self.photo(scene.frame_at(region.wrap(cursor)))
            self.thumbnails[1].configure(image=self.seam_photo)
            cursor += step
            if cursor >= region.end + span:
                cursor = region.end - span
            self.seam_timer = self.after(max(1, round(step)), tick)

        tick()

    def stop_preview(self):
        if self.seam_timer is not None:
            self.after_cancel(self.seam_timer)
            self.seam_timer = None

    def export(self):
        self.apply()
        mode = self.mode.get()
        if not self.report.allowed(mode):
            raise ValueError(f"{mode} is blocked by the reported boundary checks")
        filename = filedialog.asksaveasfilename(parent=self, title="Name the new PNG sequence folder")
        if not filename:
            return
        output = Path(filename)
        scene, region, model = self.editor.scene, self.editor.loop_region, self.editor.model
        fps, count = Fraction(self.fps.get()), int(self.repetitions.get())
        intro = self.include_intro.get()
        changes = []
        if model.palette_excerpt:
            changes.append(f"Repeat room palette excerpt {model.palette_excerpt[0]}–{model.palette_excerpt[1]} ms")
        if model.room_clip:
            changes.append(f"Repeat first clip of room track {model.room_clip}")
        for key, track in scene.motion.items():
            if track.jumps:
                changes.append(f"{model.layers[key].name}: authored position resets at {sorted(track.jumps)} ms")
        self.status.set("Exporting PNG loop…")
        def completed(n):
            message = f"Exported {n} PNG frames to {output}"
            self.editor.app.status.set(message)
            if self.winfo_exists():
                self.status.set(message)

        def failed(exc):
            if self.winfo_exists():
                self.status.set(describe_error("Export PNG loop", exc))

        self.editor.app.submit(
            f"Export PNG loop to {output}",
            lambda: export_loop_png(scene, region, output, fps, count, mode, intro, changes),
            completed, failed=failed)

    def export_gif(self):
        self.apply()
        mode = self.mode.get()
        if not self.report.allowed(mode):
            raise ValueError(f"{mode} is blocked by the reported boundary checks")
        fps = Fraction(self.fps.get())
        if not 0 < fps <= 60:
            raise ValueError("GIF FPS must be greater than zero and at most 60")
        filename = filedialog.asksaveasfilename(parent=self, title="Export the repeating region",
                                                defaultextension=".gif", filetypes=[("Animated GIF", "*.gif")])
        if not filename:
            return
        scene, region = self.editor.scene, self.editor.loop_region
        app = self.editor.app
        self.status.set("Exporting repeating GIF region")

        def done(_):
            message = f"Exported repeating GIF region to {filename}"
            app.status.set(message)
            if self.winfo_exists():
                self.status.set(message)

        def failed(exc):
            if self.winfo_exists():
                self.status.set(describe_error("Export loop GIF", exc))

        app.submit(f"Export loop GIF to {filename}",
                   lambda: export_loop_gif(scene, region, filename, fps, mode), done, failed=failed)

    def close(self):
        self.stop_preview()
        self.destroy()
