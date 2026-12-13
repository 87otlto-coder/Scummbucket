"""Create › Audio tracks panel: add, place, preview and export audio (thin Tk layer over ``audio_mix``)."""

from dataclasses import replace
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import filedialog, ttk

from . import audio_mix

CUE_COLOURS = {"observed": "#7fd18b", "decoded": "#78b4e8", "suggested": "#e8d278", "authored": "#b9b5af"}


def build_audio_panel(editor, parent):
    """The Audio tracks section body (its fold-open header is built by the editor)."""
    columns = ("start", "gain", "muted")
    tree = ttk.Treeview(parent, columns=columns, show="tree headings", height=3, selectmode="browse")
    tree.heading("#0", text="Track")
    tree.column("#0", width=95, stretch=True)
    for column, text, width in (("start", "Start", 52), ("gain", "Gain", 42), ("muted", "Mute", 42)):
        tree.heading(column, text=text)
        tree.column(column, width=width, anchor="e", stretch=False)
    tree.pack(fill="x")
    tree.bind("<<TreeviewSelect>>", lambda _: populate(editor))
    editor.audio_tree = tree
    fields = ttk.Frame(parent)
    fields.pack(fill="x", pady=2)
    editor.audio_values = {"start_ms": tk.StringVar(), "gain": tk.StringVar(), "muted": tk.BooleanVar()}
    ttk.Label(fields, text="Start (ms)").grid(row=0, column=0, sticky="w")
    ttk.Entry(fields, textvariable=editor.audio_values["start_ms"], width=8).grid(row=0, column=1, padx=2)
    ttk.Label(fields, text="Gain (%)").grid(row=0, column=2, sticky="w")
    ttk.Entry(fields, textvariable=editor.audio_values["gain"], width=5).grid(row=0, column=3, padx=2)
    ttk.Checkbutton(fields, text="Muted", variable=editor.audio_values["muted"]).grid(row=1, column=0, sticky="w")
    ttk.Button(fields, text="Apply", command=lambda: guarded(editor, "Apply audio track", apply_track),
               style="Quiet.TButton").grid(row=1, column=1, columnspan=2, sticky="w")
    rows = ((("Add WAV…", add_wav), ("Add selected sound", add_selected_sound), ("Remove", remove_track)),
            (("Use playhead", use_playhead), ("Fit duration", fit_duration)),
            (("Play with audio", play_with_audio), ("Export mixed WAV…", export_mix)))
    for row in rows:
        line = ttk.Frame(parent)
        line.pack(fill="x", pady=1)
        for text, action in row:
            ttk.Button(line, text=text, style="Quiet.TButton",
                       command=lambda action=action, text=text: guarded(editor, text, action)).pack(side="left", padx=(0, 3))
    editor.audio_note = tk.StringVar(value="Placement and gain are AUTHORED. Cue marks: green observed, blue "
                                            "decoded, yellow suggested.")
    ttk.Label(parent, textvariable=editor.audio_note, wraplength=225, justify="left",
              foreground="#b9b5af", font=("Segoe UI", 8)).pack(anchor="w")


def guarded(editor, operation, action):
    if editor.model is None:
        editor.audio_note.set("Open a scene first (New from room or New audio-only scene).")
        return
    try:
        action(editor)
    except (OSError, ValueError) as exc:
        editor.audio_note.set(f"{operation}: {exc}")


def refresh(editor):
    """Called after every model change."""
    tree = getattr(editor, "audio_tree", None)
    if tree is None or editor.model is None:
        return
    selected = tree.selection()
    tree.delete(*tree.get_children())
    for index, track in enumerate(editor.model.audio):
        tree.insert("", "end", iid=str(index), text=track.name,
                    values=(track.start_ms, track.gain, "yes" if track.muted else ""))
    if selected and tree.exists(selected[0]):
        tree.selection_set(selected[0])


def selected_index(editor):
    selection = editor.audio_tree.selection()
    return int(selection[0]) if selection else None


def populate(editor):
    index = selected_index(editor)
    if index is None or index >= len(editor.model.audio):
        return
    track = editor.model.audio[index]
    editor.audio_values["start_ms"].set(str(track.start_ms))
    editor.audio_values["gain"].set(str(track.gain))
    editor.audio_values["muted"].set(track.muted)


def set_tracks(editor, tracks, select=None):
    editor.update_model(replace(editor.model, audio=tuple(tracks)))
    if select is not None:
        editor.audio_tree.selection_set(str(select))


def add_track(editor, track):
    tracks = [*editor.model.audio, track]
    set_tracks(editor, tracks, len(tracks) - 1)
    end = track.start_ms + audio_mix.track_length_ms(track.path)
    editor.audio_note.set(f"Added {track.name} at {track.start_ms} ms ({(end - track.start_ms) / 1000:.1f} s)"
                          + ("; it runs past the scene end, choose Fit duration to hear all of it"
                             if end > editor.model.duration else ""))


def add_wav(editor):
    path = filedialog.askopenfilename(parent=editor, title="Add a WAV track", filetypes=[("WAV", "*.wav")])
    if path:
        add_track(editor, audio_mix.track_from_file(path, editor.position))
        editor.open_section("audio")


def add_selected_sound(editor):
    """The sound selected in Explore, as previewed there (native render or packaged WAV)."""
    app = editor.app
    asset = app.asset_id
    record = app.records.get(asset) if asset is not None else None
    if record is None or record.get("kind") != "sound" or not app.options:
        raise ValueError("Select a sound in Explore, and the WAV version to use, first")
    label, role, suffix = app.options[app.role.current()]
    if suffix != ".wav":
        raise ValueError("Choose a WAV version of the sound in Explore (a native render or packaged WAV)")
    path = app.library.media_path(asset, role)
    add_track(editor, audio_mix.track_from_file(path, editor.position, f"{asset.key} · {label}"))
    editor.open_section("audio")


def apply_track(editor):
    index = selected_index(editor)
    if index is None:
        raise ValueError("Select a track first")
    start, gain = int(editor.audio_values["start_ms"].get()), int(editor.audio_values["gain"].get())
    track = audio_mix.validate_track({**audio_mix.track_rows([editor.model.audio[index]])[0], "start_ms": start,
                                      "gain": gain, "muted": editor.audio_values["muted"].get()})
    tracks = list(editor.model.audio)
    tracks[index] = track
    set_tracks(editor, tracks, index)


def use_playhead(editor):
    editor.audio_values["start_ms"].set(str(editor.position))
    apply_track(editor)


def remove_track(editor):
    index = selected_index(editor)
    if index is None:
        raise ValueError("Select a track first")
    set_tracks(editor, [t for i, t in enumerate(editor.model.audio) if i != index])


def entries(editor):
    """``[(track, verified path)]``, cached per track list (hashing large WAVs on every frame would stall)."""
    cache = editor.__dict__.setdefault("_audio_entries", {})
    key = (editor.model.audio, editor.project_path)
    if key not in cache:
        cache.clear()
        cache[key] = [(track, audio_mix.resolve_track(track, editor.project_path)) for track in editor.model.audio]
    return cache[key]


def fit_duration(editor):
    if not editor.model.audio:
        raise ValueError("Add an audio track first")
    end = max(track.start_ms + audio_mix.track_length_ms(path) for track, path in entries(editor))
    if end > 600_000:
        raise ValueError("The audio runs past 10 minutes, the longest scene")
    editor.update_model(replace(editor.model, duration=max(1, end)))
    editor.audio_note.set(f"Scene duration set to {end} ms to fit the audio.")


def audible(editor):
    return [(track, path) for track, path in entries(editor) if not track.muted and track.gain]


def play_with_audio(editor):
    """Mix from the playhead to the loop end (or scene end) and play it with the picture (Windows only)."""
    try:
        import winsound
    except ImportError as exc:
        raise ValueError("Audio preview plays through Windows audio; export a mixed WAV here instead") from exc
    tracks = audible(editor)
    if not tracks:
        raise ValueError("No audible tracks")
    editor.stop()
    start = editor.position
    end = editor.loop_region.end if editor.loop_enabled.get() and start < editor.loop_region.end else \
        editor.scene.duration_ms
    folder = Path(tempfile.gettempdir()) / "scummbucket-audio-preview"
    folder.mkdir(exist_ok=True)
    pcm, clipped, notes = audio_mix.mix(tracks, start, end)
    preview = folder / f"preview-{editor.document_id}.wav"
    staged = folder / f"preview-{editor.document_id}.partial"
    staged.write_bytes(audio_mix.pcm_wav(pcm))
    staged.replace(preview)  # our own temporary preview file
    winsound.PlaySound(str(preview), winsound.SND_FILENAME | winsound.SND_ASYNC)
    editor.audio_playing = True
    editor.toggle_play()
    editor.audio_note.set("Playing with audio once to " + f"{end / 1000:.2f} s" + (
        " (the picture repeats, the audio does not)" if editor.loop_enabled.get() else "")
        + ("; " + "; ".join(notes) if notes else ""))


def stop_audio(editor):
    if getattr(editor, "audio_playing", False):
        editor.audio_playing = False
        try:
            import winsound
            winsound.PlaySound(None, 0)
        except ImportError:
            pass


def export_mix(editor):
    tracks = audible(editor)
    if not tracks:
        raise ValueError("No audible tracks to mix")
    output = filedialog.asksaveasfilename(parent=editor, title="Export mixed WAV", defaultextension=".wav",
                                          filetypes=[("WAV", "*.wav")])
    if not output:
        return
    result = audio_mix.write_mix(output, tracks, 0, editor.scene.duration_ms,
                                 provenance={"project": str(editor.project_path) if editor.project_path else None})
    editor.audio_note.set(f"Wrote {output} with {result['cues']} cues and a .cues.json sidecar"
                          + (f" · {result['clipped']} samples clipped" if result["clipped"] else ""))


def mix_job(editor, options):
    """For MP4 export: a callable that writes the window's mix to a WAV path, or ``None`` without audio."""
    if editor.model is None or not editor.model.audio:
        return None
    tracks = audible(editor)
    if not tracks:
        return None
    end = options.end_ms if options.end_ms is not None else editor.scene.duration_ms
    start = options.start_ms

    def write(output):
        audio_mix.write_mix(output, tracks, start, end, provenance={"for": "mp4"})
        return output
    return write


def draw_row(editor, canvas, y, start, end, duration):
    """The Audio row of the timeline: each track's span and its cue marks."""
    canvas.create_text(7, y, text="Audio", fill="#f3efe8", anchor="w", font=("Segoe UI", 9))
    canvas.create_line(start, y, end, y, fill="#57545b")
    if not editor.model.audio:
        return
    cache = editor.__dict__.setdefault("_audio_marks", {})
    key = editor.model.audio
    if key not in cache:
        cache.clear()
        try:
            rows = audio_mix.marker_times(entries(editor))
            for index, (track, path) in enumerate(entries(editor)):
                if rows[index][2] is None:
                    rows[index] = (*rows[index][:2], track.start_ms + audio_mix.track_length_ms(path), rows[index][3])
        except (OSError, ValueError):
            rows = [(track.name, track.start_ms, None, []) for track in editor.model.audio]
        cache[key] = rows
    for index, (name, begin, finish, cues) in enumerate(cache[key]):
        offset = (index % 3 - 1) * 4
        x0 = start + (end - start) * min(begin, duration) / duration
        x1 = start + (end - start) * min(finish if finish is not None else duration, duration) / duration
        canvas.create_rectangle(x0, y + offset - 2, max(x0 + 2, x1), y + offset + 2, fill="#6d5aa8", outline="")
        for time_ms, status in cues:
            if time_ms <= duration:
                x = start + (end - start) * time_ms / duration
                canvas.create_line(x, y - 7, x, y + 7, fill=CUE_COLOURS.get(status, "#b9b5af"))
