"""The audio export dialogs: a scene's mix, and one sound from Explore (thin Tk layer)."""

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import audio_encode, audio_mix, doom_adlib, scene_export, sound_export, soundfonts
from . import workbench_native_audio as native_ui


def format_label(fmt):
    return audio_encode.FORMATS[fmt]["title"]


def format_dialog(app, parent, title, *, footer, note, run, header=None, wav_values=("48000", "2"),
                  wav_label=None):
    """Format, quality, rate and channels, then a file name (shared by scene mixes and single sounds).

    ``header(frame, refresh)`` may add rows above the format. ``note(fmt)`` is a warning or ``None``.
    ``run(kind, settings)`` asks for the file and starts the export; it returns ``False`` to keep the
    dialog open. ``wav_values`` are the rate and channels a WAV keeps;
    ``wav_label`` renames the WAV entry."""
    def format_title(fmt):
        return wav_label if fmt == "wav" and wav_label else format_label(fmt)

    state = audio_encode.load(app.preferences.data)
    dialog = tk.Toplevel(parent)
    dialog.title(title)
    dialog.transient(parent.winfo_toplevel())
    outer = ttk.Frame(dialog, padding=14)
    outer.pack(fill="both", expand=True)
    head = ttk.Frame(outer)
    head.pack(fill="x")
    frame = ttk.Frame(outer)
    frame.pack(fill="both", expand=True)
    for part in (head, frame):
        part.columnconfigure(0, minsize=130)  # the header rows line up with the format rows
    labels = {format_title(fmt): fmt for fmt in audio_encode.FORMATS}
    chosen = tk.StringVar(value=format_title(state["format"]))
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
    warning = tk.StringVar()
    ttk.Label(frame, textvariable=warning, wraplength=420, justify="left", foreground="#e8d278").grid(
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
    ttk.Label(frame, wraplength=420, justify="left", foreground="#9a978f", text=footer).grid(
        row=7, column=0, columnspan=3, sticky="w", pady=(6, 0))

    def fmt():
        return labels[chosen.get()]

    def refresh_note():
        warning.set(note(fmt()) or "")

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
            rate.set(wav_values[0]), channels.set(wav_values[1])
        else:
            if str(rate_box.cget("state")) == "disabled":  # leaving WAV: back to the remembered choice
                rate.set(state["rate"]), channels.set(state["channels"])
        rate_box.configure(state="disabled" if fmt() == "wav" else "readonly")
        channel_box.configure(state="disabled" if fmt() == "wav" else "readonly")
        refresh_note()

    if header is not None:
        header(head, refresh_note)
    chosen.trace_add("write", changed)
    changed()
    refresh_ffmpeg()

    def remember():
        new = dict(state, format=fmt(), quality=dict(state["quality"], **(
            {fmt(): quality.get()} if quality.get() else {})))
        if fmt() != "wav":
            new.update(rate=rate.get(), channels=channels.get())
        app.preferences.save(audio_encode.save(app.preferences.data, new))

    def go():
        ffmpeg = scene_export.find_ffmpeg(app.preferences)
        if fmt() != "wav" and ffmpeg is None:
            if not messagebox.askyesno(title, scene_export.missing_ffmpeg_message(
                    "MP3, OGG and FLAC export") + "\n\nExport as WAV instead?", parent=dialog):
                return
            chosen.set(format_title("wav"))
        remember()
        settings = {"quality": quality.get() or None, "ffmpeg": ffmpeg, "rate": rate.get(), "channels": channels.get()}
        if run(dialog, fmt(), settings) is not False:
            dialog.destroy()

    buttons = ttk.Frame(frame)
    buttons.grid(row=8, column=0, columnspan=3, sticky="e", pady=(10, 0))
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
    ttk.Button(buttons, text="Export…", command=go, style="Accent.TButton").pack(side="right", padx=6)
    return dialog


def ask_output(dialog, title, kind, initialfile=""):
    suffix = audio_encode.FORMATS[kind]["suffix"]
    return filedialog.asksaveasfilename(parent=dialog, title=title, defaultextension=suffix, initialfile=initialfile,
                                        filetypes=[(format_label(kind), "*" + suffix)])


def export_dialog(editor, tracks, *, start_ms=0, end_ms=None):
    """Create › Audio tracks › Export mixed audio…"""
    app = editor.app
    end_ms = editor.scene.duration_ms if end_ms is None else end_ms
    _, loops = audio_mix.track_cues(tracks, start_ms, end_ms)

    def run(dialog, kind, settings):
        output = ask_output(dialog, "Export mixed audio", kind)
        if not output:
            return False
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
        return True

    return format_dialog(
        app, editor, "Export mixed audio", run=run, note=lambda fmt: audio_encode.loop_note({"loops": loops}, fmt),
        footer="A .cues.json is always written beside the file. WAV keeps cue and loop chunks; MP3 gets ID3 "
               "chapters, FLAC and OGG chapter comments. The mix is 48 kHz stereo; placement and gain are AUTHORED.")


def sound_versions(app, asset_id):
    """``[(label, role)]``: every WAV rendition of a sound that Explore can export."""
    from .workbench_assets import media_options

    record = app.records.get(asset_id)
    if record is None or record["kind"] != "sound":
        return []
    rows = [(label, role) for label, role, suffix in media_options(record, app.preferences.annotation(asset_id))
            if suffix == ".wav"]
    _, _, entry = app.music.entry(asset_id)
    return rows + [(label, role) for label, role, _ in (
        *doom_adlib.options(record), *soundfonts.options(app.preferences, (entry or {}).get("midi", [])))]


def export_sound_dialog(app, asset_id, role=None):
    """Explore › Export audio…: one sound straight to a file, with no Create scene."""
    from .workbench_assets import asset_name

    versions = sound_versions(app, asset_id)
    if not versions:
        app.status.set(" ".join(native_ui.sound_notes(app, asset_id)) or "This sound has no audio to export yet.")
        return None
    library, record, music = app.library, app.records[asset_id], app.music
    name = asset_name(asset_id, record, app.preferences.annotation(asset_id))
    roles = dict(versions)
    version = tk.StringVar(value=next((label for label, value in versions if value == role), versions[0][0]))
    length = tk.StringVar()
    whole, once = "As rendered", "One seamless loop"

    def points():
        return native_ui.loop_points(app, asset_id, roles[version.get()])

    def looped():
        return points() is not None and length.get() == once

    def header(frame, refresh_note):
        ttk.Label(frame, text=name, font=("Segoe UI Semibold", 12), wraplength=420).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        ttk.Label(frame, text="Version").grid(row=1, column=0, sticky="w", pady=3)
        box = ttk.Combobox(frame, textvariable=version, values=list(roles), state="readonly", width=42)
        box.grid(row=1, column=1, sticky="w")
        label = ttk.Label(frame, text="Length")
        lengths = ttk.Combobox(frame, textvariable=length, values=(whole, once), state="readonly", width=20)
        evidence = tk.StringVar()
        ttk.Label(frame, textvariable=evidence, foreground="#9a978f", wraplength=420).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(0, 4))

        def update(*_):
            length.set(whole)
            if points() is None:
                label.grid_remove(), lengths.grid_remove()
            else:
                label.grid(row=2, column=0, sticky="w", pady=3), lengths.grid(row=2, column=1, sticky="w")
            evidence.set("Evidence: " + sound_export.evidence_label(roles[version.get()]))
            refresh_note()

        box.bind("<<ComboboxSelected>>", update)
        lengths.bind("<<ComboboxSelected>>", lambda _: refresh_note())
        update()

    def run(dialog, kind, settings):
        picked, loop = version.get(), points() if looped() else None
        chosen = roles[picked]
        output = ask_output(dialog, "Export audio", kind, sound_export.file_stem(name, picked, loop=loop is not None)
                            + audio_encode.FORMATS[kind]["suffix"])
        if not output:
            return False
        provenance = {"game": asset_id.game, "edition": asset_id.edition, "asset": asset_id.key, "name": name,
                      "role": chosen, "version": picked, "evidence": sound_export.evidence_label(chosen),
                      "catalogue_sha256": library.catalogue_digest(asset_id.game, asset_id.edition)}
        app.status.set(f"Exporting {Path(output).name}…")

        def work():
            if doom_adlib.handles(chosen):
                source = doom_adlib.prepare(record, music, asset_id, chosen, app.preferences.path.parent / "adlib-renders")[0]
            elif soundfonts.handles(chosen):
                source = soundfonts.prepare(app.preferences, music, asset_id, chosen, app.preferences.path.parent / "soundfont-renders")[0]
            else:
                source = library.media_path(asset_id, chosen)
            return sound_export.export_sound(source, output, kind, loop=loop, provenance=provenance, **settings)

        app.submit(f"Export audio to {output}", work,
                   lambda result: app.status.set(f"Audio saved to {result['output']} ({result['message']})"),
                   failed=lambda exc: app.status.set(f"Not exported: {exc}"))
        return True

    return format_dialog(
        app, app.root, "Export audio", header=header, run=run, wav_values=("As source", "–"), wav_label="WAV",
        note=lambda fmt: sound_export.MP3_LOOP_NOTE if looped() and fmt == "mp3" else None,
        footer="WAV keeps the source's own samples; as rendered it is an exact copy. A .provenance.json naming the game, "
               "version and evidence is written beside the audio.")
