"""Workbench side of native audio: tools set once, one render action per library, plain-word status.

The engine work is in ``native_audio``; this module only asks for the external renderer's paths
(stored in the Workbench preferences), runs ``native_audio.render_library`` in the background with
a progress bar, and attaches the result through ``AssetLibrary.attach_audio``.
"""

import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from . import native_audio
from .doom_import import SOUND_ROLE, is_doom

TOOLS_KEY = "native_audio_tools"
MIDI_KEY = "show_approximate_midi"
LOOP_KEY = "loop_music"
GM_LABEL = "General MIDI approximation (not the game's instruments)"
SDL_GUESSES = (Path(r"C:\msys64\ucrt64\bin"), Path(r"C:\msys64\mingw64\bin"))


def tools(preferences):
    """Renderer settings; falls back to what the Audio Studio already saved for a game."""
    found = dict(preferences.data.get(TOOLS_KEY) or {})
    if not found.get("renderer"):
        for row in (*preferences.data.get("audio_renderers", {}).values(), preferences.data.get("audio_renderer", {})):
            if row.get("renderer"):
                found = {"renderer": row["renderer"], "runtime_bin": row.get("runtime", ""),
                         "rom_dir": row.get("roms", "")}
                break
    return found


def tools_ready(preferences):
    row = tools(preferences)
    return bool(row.get("renderer")) and Path(row["renderer"]).is_file()


def show_midi(preferences):
    return bool(preferences.data.get(MIDI_KEY, False))


def loop_music(preferences):
    """Whether music that loops in the game is played in a loop (default on)."""
    return bool(preferences.data.get(LOOP_KEY, True))


def loop_points(workbench, asset_id, role):
    """(start s, end s) when the selected native WAV is a piece the game loops, else ``None``."""
    return native_audio.loop_points(asset_id.game, workbench.records.get(asset_id, {}).get("metadata", {}), role)


def loop_file(workbench, asset_id, role, wav):
    """A seamless loop made from the capture (cached in the temp folder), or ``None`` to play it once."""
    points = loop_points(workbench, asset_id, role)
    if points is None or not loop_music(workbench.preferences):
        return None
    return native_audio.cached_loop(wav, points)


def midi_hidden(workbench, asset_id):
    """True when a General MIDI preview stays hidden for this sound, unless the setting shows it.

    Hidden where a native render exists (owner decision, 11 December 2026) and where the native
    render is silent by design, so a preview never suggests notes the game does not play.
    """
    if show_midi(workbench.preferences):
        return False
    folder = folder_for(workbench, workbench.game.get())
    if folder is None:
        return False
    number = int(asset_id.key.split(":", 1)[1])
    return any(row.get("outcome") == "silent_by_design"
               for row in native_audio.sound_status(native_audio.read_status(folder), number))


def folder_for(workbench, label):
    """Native-audio folder of a game-files library, or ``None`` for other libraries."""
    if label not in workbench.import_info or label not in workbench.editions:
        return None
    game, edition = workbench.editions[label]
    if is_doom(game):
        return None         # its sounds are stored as samples; there is nothing to render
    library = workbench.libraries[label]
    return native_audio.library_folder(workbench.preferences.path.parent, game, edition,
                                       library.catalogue_digest(game, edition), library.archive_sources(game, edition))


def attach_rendered(library, folder):
    """Attach ``folder/renders`` when it exists. Returns a problem string or ``None``."""
    renders = Path(folder) / "renders"
    if not (renders / "media.json").is_file():
        return None
    try:
        library.attach_audio(renders)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return f"{renders}: {exc}"
    return None


def choose_tools(workbench, then=None):
    """Ask once for the renderer, its runtime folder and the MT-32 ROM folder."""
    preferences = workbench.preferences
    current = tools(preferences)
    dialog = tk.Toplevel(workbench.root)
    dialog.title("Native audio tools")
    dialog.transient(workbench.root)
    frame = ttk.Frame(dialog, padding=14)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, wraplength=560, justify="left", text=(
        "Native audio is rendered by the external ScummVM audio renderer built for ScummBucket "
        "(for example scummvm-monkey-dos-audio-m5-v4.exe). Set these once; they are kept in the "
        "Workbench settings. The runtime folder holds the renderer's DLLs (SDL2.dll). The ROM folder "
        "holds MT32_CONTROL.ROM and MT32_PCM.ROM for Roland MT-32 renders.")).grid(
        row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
    guess_runtime = next((str(path) for path in SDL_GUESSES if (path / "SDL2.dll").is_file()), "")
    fields = {"renderer": tk.StringVar(value=current.get("renderer", "")),
              "runtime_bin": tk.StringVar(value=current.get("runtime_bin", guess_runtime)),
              "rom_dir": tk.StringVar(value=current.get("rom_dir", ""))}
    labels = {"renderer": "Renderer (.exe)", "runtime_bin": "Runtime folder", "rom_dir": "MT-32 ROM folder"}
    for row, (key, variable) in enumerate(fields.items(), 1):
        ttk.Label(frame, text=labels[key]).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=variable, width=62).grid(row=row, column=1, sticky="ew", padx=6)

        def browse(key=key, variable=variable):
            if key == "renderer":
                path = filedialog.askopenfilename(parent=dialog, title="Audio renderer",
                                                  filetypes=[("Programs", "*.exe"), ("All files", "*.*")])
            else:
                path = filedialog.askdirectory(parent=dialog, title=labels[key])
            if path:
                variable.set(str(Path(path)))

        ttk.Button(frame, text="Browse…", command=browse).grid(row=row, column=2)
    message = tk.StringVar()
    ttk.Label(frame, textvariable=message, foreground="#e8a0a0", wraplength=560).grid(
        row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def save():
        values = {key: variable.get().strip() for key, variable in fields.items()}
        if not values["renderer"] or not Path(values["renderer"]).is_file():
            message.set("Choose the renderer program.")
            return
        for key in ("runtime_bin", "rom_dir"):
            if values[key] and not Path(values[key]).is_dir():
                message.set(f"{labels[key]} is not a folder: {values[key]}")
                return
        preferences.save(dict(preferences.data, **{TOOLS_KEY: values}))
        dialog.destroy()
        if then:
            then()

    buttons = ttk.Frame(frame)
    buttons.grid(row=5, column=0, columnspan=3, sticky="e", pady=(12, 0))
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
    ttk.Button(buttons, text="Save", command=save, style="Accent.TButton").pack(side="right", padx=6)
    frame.columnconfigure(1, weight=1)


def labels_for(workbench, game, edition, source):
    """The local music-labels index; built from the game files alone when it is missing."""
    found = workbench.music.indexes.get((game, edition))
    if found:
        return found[1], False
    root = workbench.preferences.path.parent / "music-labels"
    if game == "monkey":
        from . import mi1_music

        document = mi1_music.build_labels(source, root / f"{mi1_music.GAME}-{mi1_music.EDITION}")
    else:
        from .music_labels import build_labels

        document = build_labels(source, root / f"{game}-{edition}", edition=edition)
    return document, True


def render(workbench, sounds=None):
    """Render native audio for the selected game-files library (all synthesized sounds, or ``sounds``)."""
    label = workbench.game.get()
    folder = folder_for(workbench, label)
    if folder is None:
        workbench.status.set("Native audio renders from game files: select a library imported with "
                             "Import game files… first.")
        return
    if not tools_ready(workbench.preferences):
        choose_tools(workbench, then=lambda: render(workbench, sounds))
        return
    if getattr(workbench, "native_audio_future", None) is not None:
        workbench.status.set("Native audio is already rendering. It continues in the background.")
        return
    library = workbench.libraries[label]
    game, edition = workbench.editions[label]
    catalogue = json.loads(Path(workbench.paths[label]).read_bytes())
    source = workbench.import_info[label]["source"]
    settings = tools(workbench.preferences)
    progress = workbench.import_progress
    stop = workbench.__dict__.setdefault("native_audio_stop", [False])
    stop[0] = False
    from .workbench_import import Step

    def work():
        progress.put(Step("Native audio: reading the game files and music lengths…", 0.0))
        labels, built = labels_for(workbench, game, edition, source)

        def report(done, total, result):
            text = (f"Native audio: {done}/{total} · sound {result['sound']} "
                    f"{native_audio.HARDWARE_TITLES.get(result['hardware'], result['hardware'])} "
                    f"{result['status'].replace('_', ' ')}")
            progress.put(Step(text, done / max(total, 1)))

        status = native_audio.render_library(
            catalogue, source, settings["renderer"], folder, runtime_bin=settings.get("runtime_bin") or None,
            rom_dir=settings.get("rom_dir") or None, labels=labels, sounds=sounds, workers=3,
            progress=report, cancelled=lambda: stop[0])
        return status, built

    def complete(result):
        workbench.native_audio_future = None
        status, built = result
        if built:
            from .workbench_music import MusicLibrary

            from .special_edition_settings import enabled

            workbench.music = MusicLibrary(workbench.preferences.path.parent / "music-labels",
                                           special_edition=enabled(workbench.preferences))
        problem = attach_rendered(library, folder)
        workbench.records = dict(library.query(game, edition))
        workbench.refresh()
        if workbench.asset_id is not None:
            workbench.select()
        summary = status["summary"]
        workbench.status.set(
            f"Native audio: {summary.get('native', 0)} renders attached, "
            f"{summary.get('silent_by_design', 0)} silent by design, {summary.get('unsupported', 0)} unsupported"
            + (f", {summary['not_rendered']} not rendered (stopped)" if summary.get("not_rendered") else "")
            + ". Select a sound to see each reason." + (f" Not attached: {problem}" if problem else ""))

    def failed(exc):
        workbench.native_audio_future = None
        workbench.status.set(f"Native audio stopped: {exc}")

    what = "every synthesized sound" if sounds is None else f"sound {', '.join(map(str, sorted(sounds)))}"
    workbench.status.set(f"Rendering native audio for {what} in the background…")
    # A long job: run it on its own thread so previews and imports keep both shared workers.
    from concurrent.futures import ThreadPoolExecutor

    executor = workbench.__dict__.setdefault("native_audio_executor", ThreadPoolExecutor(max_workers=1))
    future = executor.submit(work)
    workbench.jobs.append((future, f"Render native audio for {label}", complete, lambda: True, failed))
    workbench.native_audio_future = future


def stop(workbench):
    flag = workbench.__dict__.get("native_audio_stop")
    if flag is not None and getattr(workbench, "native_audio_future", None) is not None:
        flag[0] = True
        workbench.status.set("Native audio will stop after the renders in progress. Render again to resume.")


_AUDIBLE = {}  # role (content-hashed) -> audible end seconds


def loop_text(start, end):
    return (f"the game loops this piece: back to {start:.1f} s at {end:.1f} s. The WAV holds one pass plus the "
            "start of the next; the Workbench plays the loop seamlessly (Native audio › Loop music)")


def wav_note(library, asset_id, role):
    """Provenance line for a native WAV: hardware, how it ends, and (MI2 music) that it is standalone."""
    if not role.startswith("audio_"):
        return None
    if role == SOUND_ROLE:
        return "Digital sound effect stored in the WAD, ARCHIVE DECODED"
    hardware, _, token = role.removeprefix("audio_").partition("_")
    from .mi2_audio_render import HARDWARE_NAMES

    title = HARDWARE_NAMES.get(hardware, (hardware,))[0]
    evidence = None
    try:
        path = library.media_path(asset_id, f"audio_evidence_{hardware}_{token}")
        evidence = json.loads(path.read_bytes())
    except (KeyError, OSError, ValueError):
        pass
    if hardware == "soundblaster":
        return f"{title} · " + native_audio.ending_text({"hardware": "soundblaster"})
    parts = [f"Native {title} render (the game's own instruments, external ScummVM renderer)"]
    points = native_audio.library_loop_points(library, asset_id, role)
    if points:
        parts.append(loop_text(*points))
    elif evidence:
        try:
            audible = _AUDIBLE.get(role) or _AUDIBLE.setdefault(
                role, native_audio.audible_end(library.media_path(asset_id, role)))
        except (KeyError, OSError):
            audible = None
        parts.append(native_audio.ending_text(evidence, audible))
    if asset_id.game == "monkey2" and hardware in ("adlib", "mt32") and evidence and (
            evidence.get("capture_frames", 0) / (evidence.get("sample_rate") or 48000)) >= 15:
        parts.append(native_audio.STANDALONE_NOTE)
    return " · ".join(parts)


def sound_notes(workbench, asset_id):
    """Plain-word lines for a sound: what was rendered, what is silent by design, what is unsupported."""
    label = workbench.game.get()
    folder = folder_for(workbench, label)
    record = workbench.records.get(asset_id, {})
    tags = {row["tag"] for row in record.get("metadata", {}).get("renditions", ())}
    synthesized = sorted(native_audio.HARDWARE[tag] for tag in tags if tag in native_audio.HARDWARE)
    if folder is None:
        return []
    status = native_audio.read_status(folder)
    rows = native_audio.sound_status(status, record.get("metadata", {}).get("id"))
    done = {row["hardware"] for row in rows}
    lines = []
    for row in rows:
        title = native_audio.HARDWARE_TITLES[row["hardware"]]
        points = native_audio.loop_points(asset_id.game, record.get("metadata", {}), "audio_" + row["hardware"])
        if row["outcome"] == "native" and points:
            lines.append(f"{title}: native render; the game loops it (back to {points[0]:.1f} s at {points[1]:.1f} s).")
        elif row["outcome"] == "native":
            lines.append(f"{title}: native render, {row.get('ending')}.")
        else:
            lines.append(f"{title}: {row['reason']}")
    missing = [native_audio.HARDWARE_TITLES[name] for name in synthesized if name not in done]
    if missing:
        lines.append(f"{', '.join(missing)}: not rendered yet. Choose Native audio › Render this sound.")
    return lines


def menu(workbench):
    """The header's Native audio menu."""
    menu = tk.Menu(workbench.root, tearoff=False)
    menu.add_command(label="Render native audio for this library", command=lambda: render(workbench))
    current = workbench.asset_id
    if current is not None and workbench.records.get(current, {}).get("kind") == "sound":
        number = workbench.records[current]["metadata"].get("id")
        menu.add_command(label=f"Render this sound ({number})", command=lambda: render(workbench, {number}))
    menu.add_command(label="Stop rendering", command=lambda: stop(workbench),
                     state="normal" if getattr(workbench, "native_audio_future", None) else "disabled")
    menu.add_separator()
    midi = tk.BooleanVar(value=show_midi(workbench.preferences))

    def toggle_midi():
        workbench.preferences.save(dict(workbench.preferences.data, **{MIDI_KEY: midi.get()}))
        if workbench.asset_id is not None:
            workbench.select()

    menu.add_checkbutton(label="Show approximate MIDI previews", variable=midi, command=toggle_midi)
    looping = tk.BooleanVar(value=loop_music(workbench.preferences))

    def toggle_loop():
        workbench.preferences.save(dict(workbench.preferences.data, **{LOOP_KEY: looping.get()}))
        workbench.stop()

    menu.add_checkbutton(label="Loop music that loops in the game", variable=looping, command=toggle_loop)
    menu._keep = (midi, looping)  # keep the variables alive while the menu is open
    from .special_edition_settings import menu_entry

    menu_entry(workbench, menu)
    menu.add_separator()
    menu.add_command(label="Native audio tools…", command=lambda: choose_tools(workbench))
    return menu


def export_midi(workbench, asset_id, role):
    """Explain what a .mid cannot hold and offer the native WAV (the version with the real instruments)."""
    from tkinter import messagebox

    record = workbench.records[asset_id]
    wavs = [(label, option) for label, option, suffix in workbench.options if suffix == ".wav"
            and not workbench.music.handles(option)]
    hardware = {"music_midi_ADL": "adlib", "music_midi_ROL": "mt32", "music_midi_SPK": "pcspk"}.get(role)
    preferred = next(((label, option) for label, option in wavs if option.startswith(f"audio_{hardware}_")
                      or option == f"audio_{hardware}"), wavs[0] if wavs else None)
    text = ("A MIDI file holds only the notes. It cannot carry the AdLib FM instrument settings or the "
            "Roland MT-32 sounds the game uses, so any MIDI player will play it with its own General MIDI "
            "instruments.\n\n")
    if preferred:
        text += (f"The version with the game's instruments is the native WAV ({preferred[0]}), one standalone "
                 "pass as rendered (it says on the preview whether the piece ended by itself, loops, or was cut "
                 "by the capture length).\n\nYes: export the native WAV\nNo: export the .mid anyway")
        answer = messagebox.askyesnocancel("Export music", text, parent=workbench.root)
        if answer is None:
            return None
        return preferred[1] if answer else role
    text += ("No native render exists for this sound yet. Choose Native audio › Render this sound to make "
             f"one.\n\nExport the .mid (notes only) for sound {record['metadata'].get('id')} anyway?")
    return role if messagebox.askokcancel("Export music", text, parent=workbench.root) else None


def export_midi_file(workbench, asset_id, role, output):
    path, _, _ = workbench.music.prepare(asset_id, role, workbench.preferences.path.parent / "music-cache")[1]
    from shutil import copyfile

    copyfile(path, output)
    return output

