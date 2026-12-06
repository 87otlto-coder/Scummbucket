"""Workbench dialogs for source-verified glyph previews and hardware auditions."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk
import winsound

from PIL import Image, ImageTk

from .asset_library import source_fingerprints
from .asset_media import confined_path
from .font_decode import preview_colors, render_glyph_run
from .font_studio import export_native_font, find_font
from .mi2_audio_render import audition_wav
from .object_relationship_audit import audit_v5
from .workbench_import import checked_archive

HARDWARE_NAMES = {
    "adlib": ("AdLib", "ADL "),
    "mt32": ("Roland MT-32", "ROL "),
    "pcspk": ("PC Speaker", "SPK "),
    "soundblaster": ("Sound Blaster", "SBL "),
}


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
        rows.append((name, status, wav, variant.get("audition")))
    return rows


def font_dialog(app, asset, metadata, archive, native):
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
    preview = ttk.Label(panel)
    message = tk.StringVar()
    formats = {kind: tk.BooleanVar(value=False) for kind in ("ttf", "otf")}
    shades, _ = preview_colors(native["bits_per_pixel"])
    colors = {index: [shade] * 3 for index, shade in enumerate(shades)}

    def parsed_codes():
        value = codes.get().split()
        if len(value) > 128:
            raise ValueError("Enter at most 128 source codes")
        return [int(item) for item in value]

    def render():
        try:
            image, _ = render_glyph_run(native, parsed_codes(), colors)
            zoom = min(4, max(1, 720 // image.width))
            displayed = image.resize((image.width * zoom, image.height * zoom), Image.Resampling.NEAREST)
            preview.image = ImageTk.PhotoImage(displayed, master=dialog)
            preview.configure(image=preview.image)
            message.set(f"{image.width} × {image.height} native pixels · Preview {zoom}×")
        except ValueError as exc:
            message.set(str(exc))

    def choose_mapping():
        path = filedialog.askopenfilename(parent=dialog, title="Choose source-code to Unicode mapping",
                                          filetypes=[("JSON mapping", "*.json")])
        if path:
            mapping.set(path)

    def export():
        try:
            selection = parsed_codes()
        except ValueError as exc:
            message.set(str(exc))
            return
        output = filedialog.asksaveasfilename(parent=dialog, title="Name the new font export folder",
                                              initialfile=asset.key.replace(":", "-"))
        if not output:
            return
        selected_formats = [kind for kind, flag in formats.items() if flag.get()]
        mapping_path = mapping.get()
        button.configure(state="disabled")

        def build():
            supplied = json.loads(Path(mapping_path).read_bytes()) if mapping_path else None
            return export_native_font(archive, metadata["id"], output, formats=selected_formats,
                                      supplied_mapping=supplied, preview_codes=selection)

        def done(_):
            button.configure(state="normal")
            message.set(f"Exported {output}")

        def failed(exc):
            button.configure(state="normal")
            message.set(str(exc))

        app.submit(f"Export native font {asset.key}", build, done, dialog.winfo_exists, failed)

    ttk.Label(panel, text="Decimal source codes").pack(anchor="w")
    entry = ttk.Entry(panel, textvariable=codes, width=52)
    entry.pack(fill="x")
    entry.bind("<Return>", lambda _: render())
    ttk.Button(panel, text="Preview glyphs", command=render).pack(anchor="w", pady=4)
    preview.pack(anchor="w", pady=6)
    extras = ttk.Frame(panel)
    extras.pack(fill="x")
    for kind, flag in formats.items():
        ttk.Checkbutton(extras, text=kind.upper(), variable=flag).pack(side="left")
    ttk.Button(extras, text="Unicode map…", command=choose_mapping).pack(side="left", padx=4)
    ttk.Label(panel, textvariable=mapping).pack(anchor="w")
    button = ttk.Button(panel, text="Export glyph package…", command=export)
    button.pack(anchor="w", pady=4)
    ttk.Label(panel, textvariable=message, wraplength=500).pack(anchor="w")
    render()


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
        except (OSError, ValueError, RuntimeError) as exc:
            app.report_error(f"Play audition {asset.key}", exc)

    for index, (name, status, path, evidence) in enumerate(rows):
        ttk.Label(panel, text=name).grid(row=index, column=0, sticky="w", padx=(0, 12), pady=3)
        detail = (f"{status.replace('_', ' ')} · {evidence['frames'] / evidence['sample_rate']:.2f} s"
                  if path else status.replace("_", " "))
        ttk.Label(panel, text=detail).grid(row=index, column=1, sticky="w")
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
