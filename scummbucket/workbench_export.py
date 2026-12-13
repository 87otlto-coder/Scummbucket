"""The Create Export tab (thin Tk layer over ``export_transform`` and ``scene_export``)."""

from fractions import Fraction
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import export_transform as et
from . import scene_export

WHOLE_SCENE = "Whole scene"
UPSCALE_LABELS = [f"{n}x" for n in et.UPSCALES]


HINT = "#9a978f"


def scrollable(output):
    """A vertically scrolling body for the tab, so no row can fall below the window."""
    canvas = tk.Canvas(output, highlightthickness=0, bd=0, bg=ttk.Style(output).lookup("TFrame", "background") or None)
    scroll = ttk.Scrollbar(output, orient="vertical", command=canvas.yview)
    body = ttk.Frame(canvas, padding=(25, 20))
    window = canvas.create_window(0, 0, window=body, anchor="nw")
    canvas.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    body.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.bind("<Configure>", lambda event: canvas.itemconfigure(window, width=event.width))
    canvas.bind_all("<MouseWheel>", lambda event: canvas.yview_scroll(-event.delta // 120, "units")
                    if str(event.widget).startswith(str(canvas)) else None, add="+")
    return canvas, body


def build_export_tab(workbench, output):
    """Fill the Export tab. Variables live on ``workbench`` so ``export_scene`` can read them.

    Every row is short enough for a narrow window at 150 % scaling: options sit on their own lines
    under their button, hints wrap to the window width, and the whole tab scrolls."""
    w = workbench
    w.export_canvas, output = scrollable(output)
    hints = []
    ttk.Label(output, text="Export the active scene document", font=("Segoe UI Semibold", 15)).pack(anchor="w")

    def row(label=None, parent=None, indent=False):
        frame = ttk.Frame(parent or output)
        frame.pack(anchor="w", pady=(4 if not indent else 1, 1), fill="x", padx=(28 if indent else 0, 0))
        if label:
            ttk.Label(frame, text=label, width=18).pack(side="left")
        return frame

    def hint(text=None, variable=None, indent=True):
        label = ttk.Label(output, text=text or "", textvariable=variable, foreground=HINT, justify="left")
        label.pack(anchor="w", padx=(28 if indent else 0, 0), pady=(0, 2))
        hints.append(label)
        return label

    line = row("Frames per second")
    w.scene_fps = tk.StringVar(value="12")
    ttk.Entry(line, textvariable=w.scene_fps, width=8).pack(side="left")

    line = row("Start / end")
    w.export_start = tk.StringVar(value="")
    w.export_end = tk.StringVar(value="")
    ttk.Entry(line, textvariable=w.export_start, width=10).pack(side="left")
    ttk.Label(line, text="to").pack(side="left", padx=4)
    ttk.Entry(line, textvariable=w.export_end, width=10).pack(side="left")
    line = row(indent=True)
    for text, command in (("In = playhead", lambda: set_from_playhead(w, w.export_start)),
                          ("Out = playhead", lambda: set_from_playhead(w, w.export_end)),
                          ("Use loop region", lambda: use_loop_region(w)),
                          ("Whole scene", lambda: (w.export_start.set(""), w.export_end.set("")))):
        ttk.Button(line, text=text, style="Quiet.TButton", command=command).pack(side="left", padx=(0, 4))
    hint("ms, 1.5s or m:ss; blank = scene start or end")

    line = row("Upscale (nearest)")
    w.export_upscale = tk.StringVar(value="1x")
    ttk.Combobox(line, textvariable=w.export_upscale, values=UPSCALE_LABELS, width=5,
                 state="readonly").pack(side="left")

    line = row("Crop x, y, w, h")
    w.export_crop = tk.StringVar(value="")
    ttk.Entry(line, textvariable=w.export_crop, width=18).pack(side="left")
    ttk.Button(line, text="Crop to visible content", style="Quiet.TButton",
               command=lambda: crop_to_content(w)).pack(side="left", padx=8)
    hint("scene pixels; blank = whole frame")

    line = row("Layers")
    w.export_solo = tk.StringVar(value=WHOLE_SCENE)
    w.export_solo_box = ttk.Combobox(line, textvariable=w.export_solo, width=30, state="readonly",
                                     postcommand=lambda: refresh_solo_choices(w))
    w.export_solo_box.pack(side="left")
    w.export_children = tk.BooleanVar(value=True)
    ttk.Checkbutton(row(indent=True), text="Include its children", variable=w.export_children).pack(side="left")

    line = row("Background")
    w.export_transparent = tk.BooleanVar(value=False)
    ttk.Checkbutton(line, text="Transparent background", variable=w.export_transparent).pack(side="left")
    hint("PNG, GIF, sprite sheet and ZIP; GIF transparency is one-bit; MP4 keeps the background")

    ttk.Separator(output).pack(fill="x", pady=8)
    ttk.Button(output, text="PNG sequence…", command=lambda: w.export_scene("png")).pack(anchor="w", pady=3)
    line = row()
    ttk.Button(line, text="Animated GIF…", command=lambda: w.export_scene("gif")).pack(side="left")
    w.gif_loop = tk.BooleanVar(value=False)
    ttk.Checkbutton(line, text="Loop forever", variable=w.gif_loop).pack(side="left", padx=(10, 0))

    ttk.Button(row(), text="Sprite sheet…", command=lambda: w.export_scene("sheet")).pack(side="left")
    w.sheet_layout = tk.StringVar(value="grid")
    w.sheet_columns, w.sheet_padding, w.sheet_step = tk.StringVar(value="8"), tk.StringVar(value="0"), tk.StringVar(value="1")
    line = row(indent=True)
    ttk.Label(line, text="Layout").pack(side="left", padx=(0, 4))
    ttk.Combobox(line, textvariable=w.sheet_layout, values=scene_export.SHEET_LAYOUTS, width=7,
                 state="readonly").pack(side="left")
    ttk.Label(line, text="Columns").pack(side="left", padx=(10, 4))
    ttk.Entry(line, textvariable=w.sheet_columns, width=5).pack(side="left")
    line = row(indent=True)
    ttk.Label(line, text="Padding").pack(side="left", padx=(0, 4))
    ttk.Entry(line, textvariable=w.sheet_padding, width=5).pack(side="left")
    ttk.Label(line, text="Every Nth frame").pack(side="left", padx=(10, 4))
    ttk.Entry(line, textvariable=w.sheet_step, width=5).pack(side="left")

    ttk.Button(row(), text="MP4 video…", command=lambda: w.export_scene("mp4")).pack(side="left")
    w.mp4_with_audio = tk.BooleanVar(value=True)
    w.mp4_silent = tk.BooleanVar(value=False)
    w.mp4_audio_line = row(indent=True)
    w.mp4_with_audio_box = ttk.Checkbutton(w.mp4_audio_line, text="Include the scene's audio tracks",
                                           variable=w.mp4_with_audio)
    w.mp4_silent_box = ttk.Checkbutton(w.mp4_audio_line, text="Add a silent audio track if the scene has none",
                                       variable=w.mp4_silent)
    w.mp4_audio_note = tk.StringVar()
    hint(variable=w.mp4_audio_note)
    refresh_mp4_audio(w)
    line = row(indent=True)
    w.ffmpeg_status = tk.StringVar()
    ttk.Button(line, text="Choose ffmpeg…", style="Quiet.TButton", command=lambda: choose_ffmpeg(w)).pack(side="left")
    hint(variable=w.ffmpeg_status)
    refresh_ffmpeg_status(w)

    ttk.Button(output, text="Compiled scene ZIP…", command=lambda: w.export_scene("zip")).pack(anchor="w", pady=3)
    hint("Every export writes scene-provenance.json (inside the folder or ZIP, or next to the file). Crop, "
         "upscale and frame rate do not apply to the ZIP.", indent=False)

    def rewrap(event):
        for label in hints:
            label.configure(wraplength=max(200, event.width - 110))
    w.export_canvas.bind("<Configure>", rewrap, add="+")
    w.export_canvas.bind("<Map>", lambda _: refresh_mp4_audio(w), add="+")


def scene_audio_tracks(w):
    model = getattr(getattr(w, "editor", None), "model", None)
    return len(getattr(model, "audio", ()) or ())


def refresh_mp4_audio(w):
    """Show the checkbox that applies: include the tracks when the scene has some, else a silent track."""
    count = scene_audio_tracks(w)
    w.mp4_with_audio_box.pack_forget()
    w.mp4_silent_box.pack_forget()
    (w.mp4_with_audio_box if count else w.mp4_silent_box).pack(side="left")
    w.mp4_audio_note.set(f"This scene has {count} audio track{'s' if count != 1 else ''}." if count else
                         "This scene has no audio tracks (add them in Create › Audio tracks).")


def refresh_ffmpeg_status(w):
    found = scene_export.find_ffmpeg(w.preferences)
    w.ffmpeg_status.set(f"ffmpeg: {found}" if found else "ffmpeg not found. MP4, MP3, OGG and FLAC export need it (external program).")


def choose_ffmpeg(w):
    path = filedialog.askopenfilename(parent=w.root, title="Choose ffmpeg",
                                      filetypes=[("ffmpeg", "ffmpeg.exe ffmpeg"), ("All files", "*")])
    if path:
        w.preferences.save(dict(w.preferences.data, **{scene_export.FFMPEG_KEY: path}))
        refresh_ffmpeg_status(w)


def set_from_playhead(w, variable):
    editor = w.editor
    if editor.scene is None:
        raise ValueError("Open a scene in Create first")
    variable.set(str(int(editor.position or 0)))


def use_loop_region(w):
    region = getattr(w.editor, "loop_region", None)
    if region is None:
        raise ValueError("This scene has no loop region yet")
    w.export_start.set(str(region.start))
    w.export_end.set(str(region.end))


def solo_choices(model):
    """``[(label, key)]``: the whole scene, every group and every layer of the Create document."""
    from .layer_groups import chain

    rows = [(WHOLE_SCENE, None)]
    if model is None:
        return rows
    for gid, group in model.groups.items():
        depth = len(chain(model.groups, gid)) - 1
        rows.append((f"Group: {'  ' * depth}{group.name}", gid))
    for key, layer in model.layers.items():
        rows.append((f"Layer: {layer.name}", key))
    return rows


def refresh_solo_choices(w):
    w.export_solo_box.configure(values=[label for label, _ in solo_choices(w.editor.model)])


def options_from_fields(w, kind):
    editor = w.editor
    if editor.scene is None:
        raise ValueError("Open a scene in Create before exporting")
    try:
        fps = Fraction(w.scene_fps.get().strip() or "12")
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError("Frames per second must be a number such as 12 or 12.5") from exc
    solo = None
    label = w.export_solo.get()
    key = dict(solo_choices(editor.model)).get(label)
    if key is not None:
        solo = et.solo_keys(editor.model.layers, editor.model.groups, key, w.export_children.get())
    return et.ExportOptions(fps=fps, start_ms=et.parse_time(w.export_start.get(), "Start") or 0,
                            end_ms=et.parse_time(w.export_end.get(), "End"),
                            upscale=int(w.export_upscale.get().rstrip("x")),
                            crop=et.parse_crop(w.export_crop.get()),
                            transparent=w.export_transparent.get() and kind != "mp4", solo=solo)


def crop_to_content(w):
    options = options_from_fields(w, "png")
    scene = w.editor.scene
    if options.solo is not None:
        scene = et.solo(scene, options.solo)
    scene = et.window(et.transparent(scene, options.transparent),
                      options.start_ms, options.end_ms or scene.duration_ms)
    times = et.frame_times(scene.duration_ms, options.fps)
    w.submit("Find visible content", lambda: et.visible_bounds(scene, times),
             lambda box: w.export_crop.set(", ".join(str(n) for n in box)))


def export_scene(w, mode):
    if mode == "mp4" and w.export_transparent.get():
        messagebox.showinfo("MP4", "MP4 cannot hold transparency. The background is kept for MP4.", parent=w.root)
    options = options_from_fields(w, mode)
    scene = w.editor.scene
    ffmpeg = None
    audio_job = None
    plan = None
    if mode == "mp4":
        ffmpeg = scene_export.find_ffmpeg(w.preferences)
        if ffmpeg is None:
            raise ValueError(scene_export.missing_ffmpeg_message())
        plan = scene_export.mp4_audio_plan(scene_audio_tracks(w), w.mp4_with_audio.get(), w.mp4_silent.get())
        if plan == "mix":
            audio_job = getattr(w.editor, "audio_mix_job", lambda options: None)(options)
    titles = {"png": "Name the new PNG sequence folder", "gif": "Export animated GIF", "sheet": "Export sprite sheet",
              "mp4": "Export MP4 video", "zip": "Export compiled scene ZIP"}
    suffix = {"png": "", "gif": ".gif", "sheet": ".png", "mp4": ".mp4", "zip": ".zip"}[mode]
    target = filedialog.asksaveasfilename(parent=w.root, title=titles[mode], defaultextension=suffix,
                                          confirmoverwrite=True)
    if not target:
        return
    output = Path(target)
    loop = w.gif_loop.get()
    layout = w.sheet_layout.get()
    try:
        columns, padding, step = int(w.sheet_columns.get()), int(w.sheet_padding.get()), int(w.sheet_step.get())
    except ValueError as exc:
        raise ValueError("Columns, padding and frame step must be whole numbers") from exc
    silent = mode == "mp4" and plan == "silent"

    def publish():
        if mode == "png":
            return scene_export.export_png(scene, output, options)
        if mode == "gif":
            return scene_export.export_gif(scene, output, options, loop=loop)
        if mode == "sheet":
            return scene_export.export_sprite_sheet(scene, output, options, layout=layout, columns=columns,
                                                    padding=padding, frame_step=step)
        if mode == "mp4":
            audio = audio_job(output.with_name(output.stem + ".audio-mix.wav")) if audio_job else None
            return scene_export.export_mp4(scene, output, options, ffmpeg, audio=audio,
                                           silent_audio=silent and audio is None)
        return scene_export.export_zip(scene, output, options)

    w.status.set(f"Exporting {output}…")
    w.submit(f"Export scene to {output}", publish, lambda result: w.status.set(f"Exported scene to {output}"))
