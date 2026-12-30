"""Workbench dialogs for source-verified glyph previews and hardware auditions."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import filedialog, ttk
import wave
import winsound

from PIL import Image, ImageTk

from .archive_v4 import read_members
from .asset_library import source_fingerprints
from .asset_media import confined_path
from .font_decode import preview_colors, render_glyph_run
from .font_package import mapping_of
from .font_studio import character_mapping, export_native_font, find_font
from .inspector import _read_pair
from .mi2_audio_render import HARDWARE_NAMES, audition_wav, render_hardware
from .object_relationship_audit import audit_v5
from .workbench_import import checked_archive
from .workbench_font_tools import add_font_tools, own_colours


def matching_archive(source, asset, library):
    archive = checked_archive(source)
    identity = asset.game, asset.edition
    if ((archive.game, archive.edition) != identity or
            source_fingerprints(archive.sources) != source_fingerprints(library.archive_sources(*identity))):
        raise ValueError("Original game files do not match the selected catalogue")
    return archive


def checked_font(source, asset, library, metadata):
    archive = matching_archive(source, asset, library)
    row, native = find_font(archive, metadata["id"])
    expected = metadata.get("sha256") or metadata.get("source_sha256")
    if expected and row["sha256"] != expected:
        raise ValueError("Native font fingerprint differs from the selected catalogue")
    return archive, native


def room_evidence(source, asset, library, record):
    archive = matching_archive(source, asset, library)
    metadata = record["metadata"]
    room_id = metadata["room"] if record["kind"] == "object" else metadata["id"]
    report = audit_v5(archive.report, archive.data, room_ids={room_id})
    if len(report["rooms"]) != 1:
        raise ValueError(f"No unique archive room {room_id}")
    room = report["rooms"][0]
    output = {"game": report["game"], "edition": report["edition"], "limitations": report["limitations"],
              "room": room_id, "room_sha256": room["sha256"]}
    if record["kind"] == "object":
        output["object"] = next(row for row in report["objects"] if row["object_id"] == metadata["id"])
        output["cycles"] = room["cycles"]
    else:
        output["background"] = room
        output["summary"] = report["summary"]
        output["object_index"] = [
            {"object_id": row["object_id"], "status": row["bitmap_status"],
             "stored_states": row["observed_image_count"], "original_animation": row["original_animation"]}
            for row in report["objects"]]
    return output


def load_auditions(path, record):
    manifest = json.loads(path.read_bytes())
    if (manifest.get("schema") != "scummbucket-hardware-audition/1"
            or manifest.get("sound") != record["metadata"]["id"]):
        raise ValueError("Audition manifest does not describe the selected sound")
    renditions = {item["tag"]: item["sha256"] for item in record["metadata"].get("renditions", ())}
    variants = manifest.get("variants")
    if not isinstance(variants, dict):
        raise ValueError("Invalid hardware audition variants")
    rows = []
    for hardware, (name, tag) in HARDWARE_NAMES.items():
        variant = variants.get(hardware, {})
        if not isinstance(variant, dict) or variant.get("tag") != tag:
            raise ValueError(f"Invalid rendition record for {name}")
        status = variant["status"]
        if tag in renditions:
            if variant.get("native_rendition_sha256") != renditions[tag]:
                raise ValueError(f"{name} source fingerprint differs from the catalogue")
        elif status != "absent_from_resource":
            raise ValueError(f"No {name} rendition in the selected catalogue")
        wav = None
        if status in {"rendered", "decoded_native_audio"}:
            wav = confined_path(path.resolve().parent, variant["wav"])
            if wav.suffix.casefold() != ".wav" or audition_wav(wav) != variant.get("audition"):
                raise ValueError(f"{name} WAV differs from its audition manifest")
        rows.append((name, status, wav, variant.get("audition") if wav else variant.get("error")))
    return rows


def font_text_codes(native, text, supplied):
    reverse = {chr(value): code for code, value in character_mapping(native, supplied).items()}
    missing = list(dict.fromkeys(char for char in text if char not in reverse))
    if missing:
        raise ValueError("The Unicode map needs entries for " + ", ".join(f"U+{ord(char):04X}" for char in missing))
    return [reverse[char] for char in text]


def font_dialog(app, asset, metadata, archive, native, *, package=None, export_all=None):
    """Font Studio. ``package``: a font without an original archive to read (Doom), shown and exported from its font package."""
    dialog = tk.Toplevel(app.root)
    dialog.title(f"Font Studio · {asset.key}")
    dialog.transient(app.root)
    panel = ttk.Frame(dialog, padding=12)
    panel.pack(fill="both", expand=True)
    available = {row["code"] for row in native["glyphs"]}
    sample = [code for code in (83, 99, 117, 109, 109) if code in available]
    if len(sample) != 5:
        sample = sorted(available & set(range(33, 127)))[:8] or sorted(available)[:8]
    codes = tk.StringVar(value=" ".join(map(str, sample)))
    mapping = tk.StringVar()
    text = tk.StringVar(master=dialog)
    preview = ttk.Label(panel)
    message = tk.StringVar()
    formats = {kind: tk.BooleanVar(value=False) for kind in ("ttf", "otf")}
    shades, _ = preview_colors(native["bits_per_pixel"])
    colors = own_colours(package) or {index: [shade] * 3 for index, shade in enumerate(shades)}
    characters = {str(code): chr(value) for code, value in mapping_of(package).items()} if package else None

    def selection():
        supplied = json.loads(Path(mapping.get()).read_bytes()) if mapping.get() else characters
        value = font_text_codes(native, text.get(), supplied) if text.get() else codes.get().split()
        if len(value) > 128:
            raise ValueError("Enter at most 128 source codes")
        return [int(item) for item in value], supplied

    def render():
        try:
            selected, _ = selection()
            image, _ = render_glyph_run(native, selected, colors)
            zoom = min(4, max(1, 720 // image.width))
            displayed = image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST)
            preview.image = ImageTk.PhotoImage(displayed, master=dialog)
            preview.configure(image=preview.image)
            message.set(f"{image.width} × {image.height} native pixels · Preview {zoom}×")
        except (OSError, ValueError) as exc:
            message.set(str(exc))

    def choose_mapping():
        path = filedialog.askopenfilename(parent=dialog, title="Choose source-code to Unicode mapping",
                                          filetypes=[("JSON mapping", "*.json")])
        if path:
            mapping.set(path)

    def export():
        try:
            selected, supplied = selection()
        except (OSError, ValueError) as exc:
            message.set(str(exc))
            return
        output = filedialog.asksaveasfilename(parent=dialog, title="Name the new font export folder",
                                              initialfile=asset.key.replace(":", "-"))
        if not output:
            return
        selected_formats = [kind for kind, flag in formats.items() if flag.get()]
        button.configure(state="disabled")

        def build():
            return export_native_font(archive, metadata["id"], output, formats=selected_formats,
                                      supplied_mapping=supplied, preview_codes=selected)

        def done(_):
            button.configure(state="normal")
            message.set(f"Exported {output}")

        def failed(exc):
            button.configure(state="normal")
            message.set(str(exc))

        app.submit(f"Export native font {asset.key}", build, done, dialog.winfo_exists, failed)

    ttk.Label(panel, text="Custom text (uses the Unicode map)").pack(anchor="w")
    text_entry = ttk.Entry(panel, textvariable=text, width=52)
    text_entry.pack(fill="x")
    text_entry.bind("<Return>", lambda _: render())
    ttk.Label(panel, text="Decimal source codes (used when custom text is blank)").pack(anchor="w")
    entry = ttk.Entry(panel, textvariable=codes, width=52)
    entry.pack(fill="x")
    entry.bind("<Return>", lambda _: render())
    ttk.Button(panel, text="Preview glyphs", command=render).pack(anchor="w", pady=4)
    preview.pack(anchor="w", pady=6)
    extras = ttk.Frame(panel)
    if package is None:
        extras.pack(fill="x")
    for kind, flag in formats.items():
        ttk.Checkbutton(extras, text=kind.upper(), variable=flag).pack(side="left")
    ttk.Button(extras, text="Unicode map…", command=choose_mapping).pack(side="left", padx=4)
    ttk.Label(panel, textvariable=mapping).pack(anchor="w")
    button = ttk.Button(panel, text="Export glyph package…", command=export)
    if package is None:
        button.pack(anchor="w", pady=4)
    ttk.Label(panel, textvariable=message, wraplength=500).pack(anchor="w")
    add_font_tools(app, dialog, panel, asset, metadata, archive, native, mapping, message, package=package, export_all=export_all)
    render()


def render_auditions(source, asset, library, record, renderer, output, seconds, runtime=None, roms=None):
    source = Path(source)
    archive = matching_archive(source, asset, library)
    manifest = Path(output) / "hardware.json"

    def capture(game):
        try:
            render_hardware(game, renderer, output, sound=record["metadata"]["id"],
                            seconds=seconds, runtime_bin=runtime, rom_dir=roms)
        except ValueError:
            if not manifest.is_file():
                raise
            # A partial render records each outcome and may have usable audio.

    index_file = "000.LFL" if asset.game == "monkey" else "MONKEY2.000"
    if source.is_dir() and (source / index_file).is_file():
        capture(source)
    else:
        if asset.game == "monkey":
            members = {name: data for name, (_, data) in read_members(source).items()}
        else:
            index, data, _, _ = _read_pair(source)
            members = {"MONKEY2.000": index, "MONKEY2.001": data}
        with TemporaryDirectory(prefix="scummbucket-audio-") as folder:
            game = Path(folder)
            for name, payload in members.items():
                (game / name).write_bytes(payload)
            matching_archive(game, asset, library)
            capture(game)
        evidence = json.loads(manifest.read_bytes())
        evidence["original_archive_sources"] = archive.sources
        manifest.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    return load_auditions(manifest, record)


def audio_studio(app, asset, library, record):
    dialog = tk.Toplevel(app.root)
    dialog.title(f"Audio Studio · {asset.key}")
    dialog.transient(app.root)
    panel = ttk.Frame(dialog, padding=12)
    panel.pack(fill="both", expand=True)
    options = app.preferences.data.get("audio_renderers", {}).get(asset.game,
                  app.preferences.data.get("audio_renderer", {}) if asset.game == "monkey2" else {})
    fields = (
        ("Original game source", app.palette_archive(asset, library, prompt=False) or "", filedialog.askdirectory),
        ("Renderer executable", options.get("renderer", ""), filedialog.askopenfilename),
        ("Runtime DLL folder (optional)", options.get("runtime", ""), filedialog.askdirectory),
        ("MT-32 ROM folder (optional)", options.get("roms", ""), filedialog.askdirectory),
    )
    entries = []
    for index, (label, initial, picker) in enumerate(fields):
        value = tk.StringVar(master=dialog, value=initial)
        entries.append(value)
        ttk.Label(panel, text=label).grid(row=index, column=0, sticky="w", padx=(0, 8))
        ttk.Entry(panel, textvariable=value, width=55).grid(row=index, column=1, sticky="ew", pady=3)

        def choose(var=value, select=picker, title=label):
            path = select(parent=dialog, title=title)
            if path:
                var.set(path)

        ttk.Button(panel, text="Browse…", command=choose).grid(row=index, column=2, padx=(8, 0))
    def choose_zip():
        path = filedialog.askopenfilename(parent=dialog, title="Choose the original game ZIP",
                                          filetypes=[("ZIP archive", "*.zip")])
        if path:
            entries[0].set(path)

    ttk.Button(panel, text="Game ZIP\u2026", command=choose_zip).grid(row=4, column=2, padx=(8, 0))
    seconds = tk.StringVar(master=dialog, value="15")
    ttk.Label(panel, text="Audition seconds").grid(row=4, column=0, sticky="w")
    ttk.Entry(panel, textvariable=seconds, width=8).grid(row=4, column=1, sticky="w")
    tags = [row["tag"].strip() for row in record["metadata"].get("renditions", ())]
    ttk.Label(panel, text="Native renditions: " + (", ".join(tags) or "none reported")).grid(
        row=5, column=0, columnspan=3, sticky="w", pady=4)
    guidance = "Choose a ScummVM audio renderer built for this DOS game and the matching game folder or ZIP."
    message = tk.StringVar(master=dialog, value=guidance)

    def show(rows):
        audition_dialog(app, asset, rows)

    def open_existing():
        path = filedialog.askopenfilename(parent=dialog, title="Open existing hardware audition",
                                          filetypes=[("Hardware audition JSON", "*.json")])
        if path:
            app.submit(f"Verify hardware auditions for {asset.key}",
                       lambda: load_auditions(Path(path), record), show, dialog.winfo_exists)

    def start_render():
        source, renderer, runtime, roms = (value.get().strip() for value in entries)
        try:
            duration = int(seconds.get())
            if not 1 <= duration <= 600:
                raise ValueError("Enter a duration from 1 to 600 seconds.")
            if not Path(renderer).is_file() or not source or not Path(source).exists():
                raise ValueError("Choose the renderer executable and matching game folder or ZIP.")
        except ValueError as exc:
            message.set(str(exc) or "Enter a whole number of seconds.")
            return
        output = filedialog.asksaveasfilename(parent=dialog, title="Name a new audition export folder",
                                              initialfile=asset.key.replace(":", "-"))
        if not output:
            return
        renderers = dict(app.preferences.data.get("audio_renderers", {}))
        renderers[asset.game] = {"renderer": renderer, "runtime": runtime, "roms": roms}
        app.preferences.save(dict(app.preferences.data, audio_renderers=renderers))
        button.configure(state="disabled")
        message.set("Rendering native hardware auditions…")

        def done(rows):
            button.configure(state="normal")
            message.set(f"Audition results: {output}")
            show(rows)

        def failed(exc):
            button.configure(state="normal")
            message.set(str(exc))

        app.submit(f"Render hardware auditions for {asset.key}",
                   lambda: render_auditions(source, asset, library, record, renderer, output,
                                            duration, runtime or None, roms or None),
                   done, dialog.winfo_exists, failed)

    button = ttk.Button(panel, text="Render and export…", command=start_render,
                        state="normal" if tags else "disabled")
    button.grid(row=6, column=0, columnspan=2, sticky="w", pady=6)
    ttk.Button(panel, text="Open existing audition…", command=open_existing).grid(
        row=6, column=1, columnspan=2, sticky="e")
    ttk.Label(panel, textvariable=message, wraplength=520).grid(
        row=7, column=0, columnspan=3, sticky="w")
    panel.columnconfigure(1, weight=1)
    dialog.update_idletasks()
    width, height = dialog.winfo_reqwidth(), dialog.winfo_reqheight()
    x = app.root.winfo_rootx() + max(0, (app.root.winfo_width() - width) // 2)
    y = app.root.winfo_rooty() + max(0, (app.root.winfo_height() - height) // 2)
    dialog.geometry(f"+{x}+{y}")


def audition_dialog(app, asset, rows):
    dialog = tk.Toplevel(app.root)
    dialog.title(f"Hardware auditions · {asset.key}")
    dialog.transient(app.root)
    panel = ttk.Frame(dialog, padding=12)
    panel.pack(fill="both", expand=True)

    def play(path, evidence):
        try:
            if audition_wav(path) != evidence:
                raise ValueError("The audition WAV changed after validation")
            app.stop()
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except (OSError, ValueError, RuntimeError, wave.Error) as exc:
            app.report_error(f"Play audition {asset.key}", exc)

    for index, (name, status, path, evidence) in enumerate(rows):
        ttk.Label(panel, text=name).grid(row=index, column=0, sticky="w", padx=(0, 12), pady=3)
        detail = (f"{status.replace('_', ' ')} · {evidence['frames'] / evidence['sample_rate']:.2f} s"
                  if path else " · ".join(filter(None, (status.replace("_", " "), evidence))))
        ttk.Label(panel, text=detail, wraplength=440).grid(row=index, column=1, sticky="w")
        if path:
            ttk.Button(panel, text="Play", command=lambda p=path, e=evidence: play(p, e)).grid(
                row=index, column=2, padx=(12, 0))

    def stop():
        winsound.PlaySound(None, 0)

    def close():
        stop()
        dialog.destroy()

    ttk.Button(panel, text="Stop", command=stop).grid(row=len(rows), column=2, pady=(8, 0))
    dialog.protocol("WM_DELETE_WINDOW", close)
