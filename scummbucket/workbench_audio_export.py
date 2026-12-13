"""The "Export mixed audio…" dialog (thin Tk layer over ``audio_encode``)."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import audio_encode, audio_mix, scene_export


def format_label(fmt):
    return audio_encode.FORMATS[fmt]["title"]


def export_dialog(editor, tracks, *, start_ms=0, end_ms=None):
    app = editor.app
    end_ms = editor.scene.duration_ms if end_ms is None else end_ms
    state = audio_encode.load(app.preferences.data)
    dialog = tk.Toplevel(editor)
    dialog.title("Export mixed audio")
    dialog.transient(editor.winfo_toplevel())
    frame = ttk.Frame(dialog, padding=14)
    frame.pack(fill="both", expand=True)
    labels = {format_label(fmt): fmt for fmt in audio_encode.FORMATS}
    chosen = tk.StringVar(value=format_label(state["format"]))
    quality = tk.StringVar()
    rate = tk.StringVar(value=state["rate"])
    channels = tk.StringVar(value=state["channels"])
    ttk.Label(frame, text="Format").grid(row=0, column=0, sticky="w", pady=3)
    ttk.Combobox(frame, textvariable=chosen, values=list(labels), state="readonly", width=26).grid(
        row=0, column=1, sticky="w")
    quality_label = ttk.Label(frame, text="Quality")
    quality_label.grid(row=1, column=0, sticky="w", pady=3)
    quality_box = ttk.Combobox(frame, textvariable=quality, state="readonly", width=12)
    quality_box.grid(row=1, column=1, sticky="w")
    ttk.Label(frame, text="Sample rate").grid(row=2, column=0, sticky="w", pady=3)
    rate_box = ttk.Combobox(frame, textvariable=rate, values=audio_encode.RATES, state="readonly", width=8)
    rate_box.grid(row=2, column=1, sticky="w")
    ttk.Label(frame, text="Channels").grid(row=3, column=0, sticky="w", pady=3)
    channel_box = ttk.Combobox(frame, textvariable=channels, values=audio_encode.CHANNEL_CHOICES, state="readonly",
                               width=4)
    channel_box.grid(row=3, column=1, sticky="w")
    _, loops = audio_mix.track_cues(tracks, start_ms, end_ms)
    looped = audio_encode.has_seamless_loop({"loops": loops})
    note = tk.StringVar()
    ttk.Label(frame, textvariable=note, wraplength=420, justify="left", foreground="#e8d278").grid(
        row=4, column=0, columnspan=3, sticky="w", pady=(6, 0))
    ffmpeg_note = tk.StringVar()
    line = ttk.Frame(frame)
    line.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))

    def refresh_ffmpeg():
        found = scene_export.find_ffmpeg(app.preferences)
        ffmpeg_note.set(f"ffmpeg: {found}" if found else "ffmpeg not found: FLAC, OGG and MP3 need it (external program).")

    def choose():
        path = filedialog.askopenfilename(parent=dialog, title="Choose ffmpeg",
                                          filetypes=[("ffmpeg", "ffmpeg.exe ffmpeg"), ("All files", "*")])
        if path:
            app.preferences.save(dict(app.preferences.data, **{scene_export.FFMPEG_KEY: path}))
            refresh_ffmpeg()

    ttk.Button(line, text="Choose ffmpeg…", style="Quiet.TButton", command=choose).pack(side="left")
    ttk.Label(frame, textvariable=ffmpeg_note, foreground="#9a978f", wraplength=420).grid(
        row=6, column=0, columnspan=3, sticky="w")
    ttk.Label(frame, wraplength=420, justify="left", foreground="#9a978f", text=(
        "A .cues.json is always written beside the file. WAV keeps cue and loop chunks; MP3 gets ID3 "
        "chapters, FLAC and OGG chapter comments. The mix is 48 kHz stereo; placement and gain are AUTHORED.")).grid(
        row=7, column=0, columnspan=3, sticky="w", pady=(6, 0))

    def fmt():
        return labels[chosen.get()]

    def changed(*_):
        row = audio_encode.FORMATS[fmt()]
        if "quality" in row:
            quality_label.configure(text=row["quality"]["name"])
            quality_box.configure(values=row["quality"]["choices"], state="readonly")
            quality.set(state["quality"][fmt()])
        else:
            quality_label.configure(text="Quality")
            quality.set("")
            quality_box.configure(values=[], state="disabled")
        if fmt() == "wav":
            rate.set("48000"), channels.set("2")
        rate_box.configure(state="disabled" if fmt() == "wav" else "readonly")
        channel_box.configure(state="disabled" if fmt() == "wav" else "readonly")
        note.set(audio_encode.loop_note({"loops": loops}, fmt()) or "" if looped else "")

    chosen.trace_add("write", changed)
    changed()
    refresh_ffmpeg()

    def remember():
        new = dict(state, format=fmt(), rate=rate.get(), channels=channels.get(),
                   quality=dict(state["quality"], **({fmt(): quality.get()} if quality.get() else {})))
        app.preferences.save(audio_encode.save(app.preferences.data, new))

    def go():
        kind = fmt()
        ffmpeg = scene_export.find_ffmpeg(app.preferences)
        if kind != "wav" and ffmpeg is None:
            if not messagebox.askyesno("Export mixed audio", scene_export.missing_ffmpeg_message(
                    "MP3, OGG and FLAC export") + "\n\nExport as WAV instead?", parent=dialog):
                return
            chosen.set(format_label("wav"))
            kind = "wav"
        remember()
        suffix = audio_encode.FORMATS[kind]["suffix"]
        output = filedialog.asksaveasfilename(parent=dialog, title="Export mixed audio", defaultextension=suffix,
                                              filetypes=[(format_label(kind), "*" + suffix)])
        if not output:
            return
        settings = {"quality": quality.get() or None, "ffmpeg": ffmpeg, "rate": rate.get(), "channels": channels.get()}
        dialog.destroy()
        editor.audio_note.set(f"Exporting {Path(output).name}…")

        def work():
            return audio_encode.export_mixed_audio(
                output, tracks, start_ms, end_ms, kind,
                provenance={"project": str(editor.project_path) if editor.project_path else None}, **settings)

        def done(result):
            editor.audio_note.set(f"Wrote {result['output']}: {result['message']}; cues in {Path(result['sidecar']).name}"
                                  + (f" · {result['clipped']} samples clipped" if result.get("clipped") else ""))

        app.submit(f"Export mixed audio to {output}", work, done,
                   failed=lambda exc: editor.audio_note.set(f"Not exported: {exc}"))

    buttons = ttk.Frame(frame)
    buttons.grid(row=8, column=0, columnspan=3, sticky="e", pady=(10, 0))
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
    ttk.Button(buttons, text="Export…", command=go, style="Accent.TButton").pack(side="right", padx=6)
    return dialog
