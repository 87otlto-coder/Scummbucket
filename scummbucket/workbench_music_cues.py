"""Tools › Music cues: render with cues, and the stitched MI2 room sequence (thin Tk layer).

The work is in ``music_cues`` and ``music_stitch`` (pure, tested). This module only gathers what
the Workbench already knows (the selected native render, its evidence, the game files, the rooms
that start a sound) and shows the result.
"""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from . import audio_encode, music_cues, music_stitch, scene_export
from . import workbench_native_audio as native_audio_ui
from .asset_library import AssetId

PRESET_KEY = "woodtick_preset_folder"
STITCH_KEY = "stitched_sequence"
DEFAULT_PATH = "7, 9, 7, 15, 7"


def selected_native(workbench):
    """``(asset_id, record, role)`` of the selected sound's native WAV, or a reason string."""
    asset_id = workbench.asset_id
    record = workbench.records.get(asset_id) if asset_id is not None else None
    if record is None or record.get("kind") != "sound":
        return "Select a music or sound asset first."
    role = workbench.options[workbench.role.current()][1] if workbench.options else ""
    if role.startswith("audio_") and role.removeprefix("audio_").partition("_")[0] in music_cues.RENDITION_TAGS:
        return asset_id, record, role
    natives = [ref["role"] for ref in record.get("media", ()) if ref["role"].startswith("audio_")
               and ref["role"].removeprefix("audio_").partition("_")[0] in music_cues.RENDITION_TAGS]
    if natives:
        return "Choose one of the native renders (AdLib, Roland or PC speaker) in the preview list first."
    return ("This sound has no native render yet. Choose Tools › Native audio › Render this sound, then "
            "Render with cues again.")


def render_with_cues(workbench):
    found = selected_native(workbench)
    if isinstance(found, str):
        workbench.status.set(found)
        return
    asset_id, record, role = found
    hardware, _, token = role.removeprefix("audio_").partition("_")
    library = workbench.library
    try:
        wav = library.media_path(asset_id, role)
    except (KeyError, OSError, ValueError) as exc:
        workbench.status.set(f"Render with cues: {exc}")
        return
    evidence = None
    try:
        evidence = json.loads(library.media_path(asset_id, f"audio_evidence_{hardware}_{token}").read_bytes())
    except (KeyError, OSError, ValueError):
        pass
    label = workbench.game.get()
    source = workbench.import_info.get(label, {}).get("source")
    sound = record["metadata"].get("id")
    rooms = workbench.object_evidence.sound_rooms(asset_id.game, asset_id.edition).get(sound, [])
    points = native_audio_ui.loop_points(workbench, asset_id, role)
    provenance = {"wav_role": role, "library": label, "game_source": str(source) if source else None,
                  "edition": asset_id.edition}

    def work():
        return music_cues.native_sheet(wav, game=asset_id.game, sound=sound, hardware=hardware, evidence=evidence,
                                       game_source=source, mi1_points=points, rooms=rooms, provenance=provenance)

    def complete(sheet):
        try:
            sidecar = music_cues.write_sidecar(wav, sheet)
            where = f"Cue sheet saved beside the render: {sidecar}"
        except (OSError, ValueError) as exc:
            where = f"Cue sheet not saved beside the render ({exc}); export it from the cue window."
        workbench.status.set(f"Sound {sound}: {len(sheet['cues'])} cues, {len(sheet['loops'])} loops. {where}")
        show_cues(workbench, wav, sheet, f"Cues · sound {sound} · {hardware}")

    workbench.status.set(f"Reading cues for sound {sound}…")
    workbench.submit(f"Render with cues ({sound})", work, complete)


def show_cues(workbench, wav, sheet, title):
    dialog = tk.Toplevel(workbench.root)
    dialog.title(title)
    dialog.geometry("860x480")
    dialog.transient(workbench.root)
    columns = ("time", "kind", "status", "evidence")
    tree = ttk.Treeview(dialog, columns=("name",) + columns, show="headings", height=14)
    for column, width in (("name", 330), ("time", 80), ("kind", 100), ("status", 80), ("evidence", 250)):
        tree.heading(column, text=column.title())
        tree.column(column, width=width, anchor="w")
    for cue in sheet["cues"]:
        tree.insert("", "end", values=(cue["name"], f"{cue['seconds']:.3f} s", cue["kind"], cue["status"],
                                       cue["evidence"]))
    for loop in sheet["loops"]:
        tree.insert("", "end", values=(loop["name"], f"{loop['start_frame'] / sheet['sample_rate']:.3f} s", "loop",
                                       loop["status"], loop["evidence"]))
    tree.pack(fill="both", expand=True, padx=10, pady=(10, 4))
    notes = " ".join(sheet["notes"]) or "Cues beyond what the evidence shows are not invented."
    ttk.Label(dialog, text=notes, wraplength=820, justify="left").pack(fill="x", padx=10)
    status = tk.StringVar(value=str(wav))
    buttons = ttk.Frame(dialog, padding=10)
    buttons.pack(fill="x")

    def export_wav():
        output = filedialog.asksaveasfilename(parent=dialog, title="Export WAV with cues", defaultextension=".wav",
                                              initialfile=Path(wav).stem + ".with-cues.wav",
                                              filetypes=[("WAV", "*.wav")])
        if not output:
            return
        try:
            result = music_cues.write_wav_with_cues(wav, output, sheet)
        except (OSError, ValueError) as exc:
            status.set(f"Not exported: {exc}")
            return
        status.set(f"Wrote {output}: {result['cue_points']} cue points, {result['loops']} smpl loops "
                   "(suggested loops are kept out of smpl)")

    def export_sheet():
        output = filedialog.asksaveasfilename(parent=dialog, title="Export cue sheet", defaultextension=".json",
                                              initialfile=Path(wav).name + ".cues.json",
                                              filetypes=[("Cue sheet", "*.json")])
        if not output:
            return
        from .extraction import _write_new_verified

        try:
            _write_new_verified(Path(output), (json.dumps(sheet, indent=2) + "\n").encode("utf-8"))
        except (OSError, ValueError) as exc:
            status.set(f"Not exported: {exc}")
            return
        status.set(f"Wrote {output}")

    ttk.Button(buttons, text="Close", command=dialog.destroy).pack(side="right")
    ttk.Button(buttons, text="Export cue sheet…", command=export_sheet).pack(side="right", padx=6)
    ttk.Button(buttons, text="Export WAV with cues…", command=export_wav,
               style="Accent.TButton").pack(side="right")
    ttk.Label(dialog, textvariable=status, wraplength=820).pack(fill="x", padx=10, pady=(0, 8))
    return dialog


def standalone_finder(workbench, game, edition):
    """Sound number -> path of its AdLib native render in the library (for SUGGESTED joins)."""
    def find(sound):
        asset_id = AssetId(game, edition, f"sound:{sound}")
        record = workbench.records.get(asset_id, {})
        role = next((ref["role"] for ref in record.get("media", ()) if ref["role"].startswith("audio_adlib")), None)
        if role is None:
            raise ValueError(f"Sound {sound} has no AdLib native render; render it first (Native audio › Render)")
        return workbench.library.media_path(asset_id, role)
    return find


def stitch_dialog(workbench):
    label = workbench.game.get()
    identity = workbench.editions.get(label)
    source = workbench.import_info.get(label, {}).get("source")
    if not identity or identity[0] != "monkey2" or not source:
        workbench.status.set("Stitched room sequences are for MI2 imported from the game files (MI1 has no iMUSE "
                             "transitions). Select the MI2 library imported with Import game files….")
        return
    if getattr(workbench, "stitch_future", None) is not None:
        workbench.status.set("A stitched sequence is already being made; it continues in the background.")
        return
    saved = dict(workbench.preferences.data.get(STITCH_KEY) or {})
    dialog = tk.Toplevel(workbench.root)
    dialog.title("Stitched room sequence (MI2 village)")
    dialog.transient(workbench.root)
    frame = ttk.Frame(dialog, padding=12)
    frame.pack(fill="both", expand=True)
    preset = tk.StringVar(value=workbench.preferences.data.get(PRESET_KEY, ""))
    path = tk.StringVar(value=saved.get("path", DEFAULT_PATH))
    dwell = tk.StringVar(value=str(saved.get("dwell_seconds", 20)))
    last = tk.StringVar(value=str(saved.get("last_seconds", 30)))
    job = tk.StringVar(value=saved.get("job_folder", ""))
    suggested = tk.BooleanVar(value=bool(saved.get("allow_suggested", False)))
    rows = (("Woodtick preset output", preset, True), ("Rooms in order", path, False),
            ("Seconds in each room (at least)", dwell, False), ("Seconds of the last room", last, False),
            ("Job folder (resumable)", job, True))
    for row, (text, variable, browse) in enumerate(rows):
        ttk.Label(frame, text=text).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=variable, width=56).grid(row=row, column=1, sticky="we", padx=6)
        if browse:
            ttk.Button(frame, text="Browse…", command=lambda v=variable: v.set(
                filedialog.askdirectory(parent=dialog, initialdir=v.get() or None) or v.get())).grid(row=row, column=2)
    ttk.Checkbutton(frame, text="Allow suggested joins where no transition was rendered (SUGGESTED)",
                    variable=suggested).grid(row=len(rows), column=0, columnspan=3, sticky="w", pady=4)
    also_choices = {"No (WAV only)": None, **{audio_encode.FORMATS[f]["title"]: f for f in ("flac", "ogg", "mp3")}}
    also = tk.StringVar(value=next((label for label, f in also_choices.items() if f == saved.get("also")),
                                   "No (WAV only)"))
    also_line = ttk.Frame(frame)
    also_line.grid(row=len(rows) + 4, column=0, columnspan=3, sticky="w", pady=(4, 0))
    ttk.Label(also_line, text="Also write as").pack(side="left")
    ttk.Combobox(also_line, textvariable=also, values=list(also_choices), state="readonly", width=24).pack(
        side="left", padx=6)
    ttk.Label(also_line, text="(through ffmpeg, with chapters; quality as in Export mixed audio)",
              foreground="#9a978f").pack(side="left")
    ttk.Label(frame, wraplength=620, justify="left", text=(
        "Uses the themes and bridges rendered by render-music --preset woodtick. Rendered transitions: 7→15, "
        "15→7, 7→9, 9→7, 7→8, 8→7, 7→14, 14→7, 7→12. Rooms: 7 Woodtick, 15 Carpenter, 9 Bloody Lip, 8 Wally, "
        "14 Laundry, 12 Inn. Time in each room is AUTHORED; the cut points and handoffs are the rendered ones. "
        "Stop at any time and run again with the same job folder to resume.")).grid(
        row=len(rows) + 1, column=0, columnspan=3, sticky="w", pady=6)
    message = tk.StringVar()
    ttk.Label(frame, textvariable=message, foreground="#b04040", wraplength=620).grid(
        row=len(rows) + 2, column=0, columnspan=3, sticky="w")

    def start():
        try:
            settings = {"path": path.get(), "dwell_seconds": float(dwell.get()), "last_seconds": float(last.get()),
                        "job_folder": job.get().strip(), "allow_suggested": suggested.get(),
                        "also": also_choices[also.get()]}
        except ValueError:
            message.set("Seconds must be numbers.")
            return
        if settings["also"] and scene_export.find_ffmpeg(workbench.preferences) is None:
            message.set(scene_export.missing_ffmpeg_message("Also write as FLAC, OGG or MP3") + " Or choose WAV only.")
            return
        if not preset.get().strip() or not settings["job_folder"]:
            message.set("Choose the Woodtick preset output folder and a job folder.")
            return
        try:
            music_stitch.plan(music_stitch.parse_path(settings["path"]), music_stitch.Preset(preset.get()),
                              allow_suggested=settings["allow_suggested"], standalone=lambda sound: None)
        except (OSError, ValueError, KeyError) as exc:
            message.set(str(exc))
            return
        workbench.preferences.save(dict(workbench.preferences.data, **{PRESET_KEY: preset.get(), STITCH_KEY: settings}))
        dialog.destroy()
        run(workbench, settings, preset.get(), source, identity)

    buttons = ttk.Frame(frame)
    buttons.grid(row=len(rows) + 5, column=0, columnspan=3, sticky="e", pady=(8, 0))
    ttk.Button(buttons, text="Cancel", command=dialog.destroy).pack(side="right")
    ttk.Button(buttons, text="Make sequence", command=start, style="Accent.TButton").pack(side="right", padx=6)
    frame.columnconfigure(1, weight=1)


def run(workbench, settings, preset_folder, source, identity):
    from .workbench_import import Step

    progress = workbench.import_progress
    stop = workbench.__dict__.setdefault("stitch_stop", [False])
    stop[0] = False
    standalone = standalone_finder(workbench, *identity) if settings["allow_suggested"] else None

    also = settings.get("also")
    encode = audio_encode.load(workbench.preferences.data)
    ffmpeg = scene_export.find_ffmpeg(workbench.preferences)

    def work():
        result = music_stitch.run_job(
            settings["job_folder"], settings["path"], preset_folder=preset_folder, game_source=source,
            dwell_seconds=settings["dwell_seconds"], last_seconds=settings["last_seconds"],
            allow_suggested=settings["allow_suggested"], standalone=standalone,
            progress=lambda text, fraction: progress.put(Step(f"Stitched sequence: {text}", fraction)),
            cancelled=lambda: stop[0])
        if also:
            wav = Path(result["wav"])
            target = wav.with_suffix(audio_encode.FORMATS[also]["suffix"])
            if target.exists():
                result["also"] = f"{target.name} already exists; not written again"
            else:
                progress.put(Step(f"Stitched sequence: writing {target.name}", 0.97))
                encoded = audio_encode.encode_file(wav, target, also, quality=encode["quality"][also], ffmpeg=ffmpeg)
                result["also"] = f"{target.name}: {encoded['message']}"
        return result

    def complete(result):
        workbench.stitch_future = None
        sheet = music_cues.read_sidecar(result["wav"])
        workbench.status.set(f"Stitched sequence {' → '.join(map(str, result['rooms']))}: {result['seconds']:.1f} s, "
                             f"{result['cues']} cues. {result['wav']}"
                             + (f" · {result['clipped']} samples clipped" if result["clipped"] else "")
                             + (f" · {result['also']}" if result.get("also") else ""))
        if sheet:
            show_cues(workbench, result["wav"], sheet, "Stitched room sequence · cues")

    def failed(exc):
        workbench.stitch_future = None
        workbench.status.set(f"Stitched sequence stopped: {exc}")

    executor = workbench.__dict__.setdefault("stitch_executor", ThreadPoolExecutor(max_workers=1))
    future = executor.submit(work)
    workbench.jobs.append((future, "Stitched room sequence", complete, lambda: True, failed))
    workbench.stitch_future = future
    workbench.status.set("Making the stitched sequence in the background…")


def stop_stitch(workbench):
    flag = workbench.__dict__.get("stitch_stop")
    if flag is not None and getattr(workbench, "stitch_future", None) is not None:
        flag[0] = True
        workbench.status.set("The stitched sequence will stop after this step. Run it again with the same job "
                             "folder to resume.")


def menu(workbench):
    menu = tk.Menu(workbench.root, tearoff=False)
    menu.add_command(label="Render with cues (selected sound)", command=lambda: render_with_cues(workbench))
    menu.add_command(label="Open cue sheet…", command=lambda: open_sheet(workbench))
    menu.add_separator()
    menu.add_command(label="Stitched room sequence (MI2)…", command=lambda: stitch_dialog(workbench))
    menu.add_command(label="Stop stitched sequence", command=lambda: stop_stitch(workbench),
                     state="normal" if getattr(workbench, "stitch_future", None) else "disabled")
    return menu


def open_sheet(workbench):
    wav = filedialog.askopenfilename(parent=workbench.root, title="WAV with a cue sheet beside it",
                                     filetypes=[("WAV", "*.wav")])
    if not wav:
        return
    try:
        sheet = music_cues.read_sidecar(wav)
    except (OSError, ValueError) as exc:
        workbench.status.set(f"Cue sheet unreadable: {exc}")
        return
    if sheet is None:
        workbench.status.set(f"No cue sheet beside {wav} (expected {music_cues.sidecar_path(wav).name}).")
        return
    show_cues(workbench, wav, sheet, f"Cues · {Path(wav).name}")
