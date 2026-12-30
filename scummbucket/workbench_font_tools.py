"""Font Studio additions: metrics, BMFont export, glyph editor, glyph/atlas import, font packages.

Thin Tk over ``font_package``. The game files are never changed: every edit goes into a new font
package file. There is no "export patched copy" because ScummBucket has no writer for game
resources.
"""

import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, ttk

from PIL import Image, ImageTk

from . import font_package as fp
from .font_decode import preview_colors
from .font_studio import character_mapping
from .text_layer import talk_colour_presets


def add_font_tools(app, dialog, panel, asset, metadata, archive, native, mapping, message, *, package=None, export_all=None):
    """Add the tools row to Font Studio. ``mapping`` is the dialog's Unicode-map path variable.

    ``package``: a font that is a package already (Doom), with ``export_all(folder)`` for all fonts of its game; no ``archive`` then."""
    state = {"package": package}
    palette_room = tk.StringVar(value="")
    ascii_map = tk.BooleanVar(value=True)

    def supplied():
        return json.loads(Path(mapping.get()).read_bytes()) if mapping.get() else None

    def current():
        """The package being edited, or a fresh one from the game font and the current map."""
        if state["package"] is None:
            palette, source = None, None
            if palette_room.get().strip():
                room = int(palette_room.get())
                background = archive.background(room)
                palette = background["initial_palette"]
                source = {"room": room, "evidence": "ARCHIVE DECODED room palette"}
            evidence = getattr(app, "object_evidence", None)
            document = evidence.document(asset.game, asset.edition) if evidence else None
            state["package"] = fp.package_from_font(
                native, game=asset.game, edition=asset.edition, font_id=metadata["id"],
                resource_sha256=metadata.get("sha256") or metadata.get("source_sha256"),
                mapping=character_mapping(native, supplied()), palette=palette, palette_source=source,
                talk_colours=talk_colour_presets(document), name=f"{asset.game} {asset.key}",
                suggest_ascii=ascii_map.get())
        return state["package"]

    def guarded(action):
        def run():
            try:
                action()
            except (OSError, ValueError, KeyError) as exc:
                message.set(str(exc))
        return run

    def save_package():
        package = current()
        output = filedialog.asksaveasfilename(parent=dialog, title="Save font package",
                                              defaultextension=".sbfont.json",
                                              initialfile=f"{asset.game}-{asset.key.replace(':', '-')}.sbfont.json")
        if output:
            fp.write_package(output, package)
            message.set(f"Saved font package {output}. In Create, use Add text… and choose it.")

    def open_package():
        path = filedialog.askopenfilename(parent=dialog, title="Continue editing a font package",
                                          filetypes=[("Font package", "*.sbfont.json"), ("JSON", "*.json")])
        if path:
            state["package"], _ = fp.read_package(path)
            message.set(f"Editing {Path(path).name}; save it under a new name when done")

    def load_kerning():
        path = filedialog.askopenfilename(parent=dialog, title="Kerning JSON (AUTHORED)",
                                          filetypes=[("JSON", "*.json")])
        if path:
            package = current()
            pairs = fp.read_kerning(path, package)
            package = json.loads(json.dumps(package))
            package["kerning"] = pairs
            package["provenance"]["edits"].append({"kind": "kerning from user JSON", "pairs": len(pairs)})
            state["package"] = fp.validate(package)
            message.set(f"Loaded {len(pairs)} kerning pairs (AUTHORED; the game font has none)")

    def export_bmfont():
        output = filedialog.asksaveasfilename(parent=dialog, title="Export BMFont (.fnt + .png)",
                                              defaultextension=".fnt",
                                              initialfile=f"{asset.game}-{asset.key.replace(':', '-')}.fnt")
        if output:
            report = fp.export_bmfont(current(), output, colours=own_colours(package))
            message.set(f"Wrote {report['fnt']} and {Path(report['png']).name}: {report['glyphs']} glyphs; "
                        f"base {report['base']} is {report['base_note']}; kerning: {report['kerning_note']}")

    def export_windows_font():
        from tkinter import simpledialog

        package = current()
        family = simpledialog.askstring(
            "Windows font name", "Font name shown in Windows and Word (up to 31 letters, digits, spaces):",
            parent=dialog, initialvalue=fp.default_windows_family(package))
        if not family:
            return
        output = filedialog.asksaveasfilename(parent=dialog, title="Save Windows font (.ttf)",
                                              defaultextension=".ttf", initialfile=f"{family.strip()}.ttf",
                                              filetypes=[("TrueType font", "*.ttf")])
        if output:
            report = fp.export_windows_font(package, output, family=family)
            message.set(windows_font_message(report, output))

    def export_all_windows_fonts():
        parent = filedialog.askdirectory(parent=dialog, title="Folder to put a new fonts folder in")
        if not parent:
            return
        output = Path(parent) / f"{asset.game}-windows-fonts"
        manifest = export_all(output) if export_all else fp.export_windows_fonts(archive, output, suggest_ascii=ascii_map.get())
        failed = [str(row["font_id"]) for row in manifest["fonts"] if row["status"] != "success"]
        message.set(f"Wrote {manifest['summary']['success']} Windows fonts to {output}. Select the .ttf files "
                    "in Explorer, right-click and choose Install." +
                    (f" FAILED: fonts {', '.join(failed)} (see manifest.json)" if failed else ""))

    def show_metrics():
        report = fp.metrics(current())
        window = tk.Toplevel(dialog)
        window.title("Font metrics")
        text = tk.Text(window, width=78, height=28)
        text.pack(fill="both", expand=True)
        lines = [f"Line height: {report['line_height']} px (declared height)",
                 "Baseline: not stored in the font. " + report["baseline_note"],
                 f"Lowest pixel row below the line top: {report['lowest_pixel_row']}",
                 f"Kerning: {report['kerning']}", f"Advance: {report['advance_rule']}",
                 "TTF/OTF export: advance widths are written to hmtx (advance x 64 units per pixel).", "",
                 "code  width height  x-off y-off  advance"]
        lines += [f"{g['code']:>4}  {g['width']:>5} {g['height']:>6}  {g['offset_x']:>5} {g['offset_y']:>5}  {g['advance']:>7}"
                  for g in report["glyphs"]]
        text.insert("1.0", "\n".join(lines))
        text.configure(state="disabled")

        def save():
            output = filedialog.asksaveasfilename(parent=window, defaultextension=".json", title="Save metrics JSON")
            if output:
                from .extraction import _write_new_verified
                _write_new_verified(Path(output), (json.dumps(report, indent=2) + "\n").encode("utf-8"))
        ttk.Button(window, text="Save as JSON…", command=guarded(save)).pack(anchor="e", pady=4)

    def import_glyph():
        code = simple_code("Replace which source code?")
        if code is None:
            return
        path = filedialog.askopenfilename(parent=dialog, title="Glyph PNG drawn with the preview greys",
                                          filetypes=[("PNG", "*.png")])
        if path:
            with Image.open(path) as image:
                state["package"] = fp.replace_glyph(current(), code, image.convert("RGBA"))
            message.set(f"Glyph {code} replaced; save the font package to use it")

    def import_atlas():
        atlas = filedialog.askopenfilename(parent=dialog, title="Edited atlas PNG", filetypes=[("PNG", "*.png")])
        if not atlas:
            return
        layout = filedialog.askopenfilename(parent=dialog, title="The atlas's characters JSON",
                                            filetypes=[("JSON", "*.json")])
        if layout:
            with Image.open(atlas) as image:
                state["package"] = fp.replace_atlas(current(), image.convert("RGBA"),
                                                    json.loads(Path(layout).read_bytes()))
            message.set("Atlas imported; save the font package to use it")

    def simple_code(prompt):
        from tkinter import simpledialog
        return simpledialog.askinteger("Glyph", prompt, parent=dialog, minvalue=0, maxvalue=255)

    def edit_glyph():
        code = simple_code("Edit which source code?")
        if code is not None:
            glyph_editor(dialog, current(), code, lambda package: (state.__setitem__("package", package),
                                                                   message.set(f"Glyph {code} edited; save the package")))

    tools = ttk.LabelFrame(panel, text="Font packages, metrics and editing (game files are never changed)",
                           padding=6)
    tools.pack(fill="x", pady=(8, 0))
    row = ttk.Frame(tools)
    if package is None:         # a package has its palette and its characters already
        row.pack(fill="x")
    ttk.Label(row, text="Palette from room").pack(side="left")
    ttk.Entry(row, textvariable=palette_room, width=5).pack(side="left", padx=4)
    ttk.Label(row, text="(for palette colours; blank = none)", foreground="#9a978f").pack(side="left")
    ttk.Checkbutton(row, text="Map codes 32-126 to ASCII (suggested)", variable=ascii_map,
                    command=lambda: state.__setitem__("package", None) if state["package"] and
                    not state["package"]["provenance"].get("edits") else None).pack(side="left", padx=8)
    row = ttk.Frame(tools)
    row.pack(fill="x", pady=(4, 0))
    ttk.Label(row, text="Windows 11 font:").pack(side="left", padx=(0, 4))
    for label, action in (("This font as .ttf…", export_windows_font),
                          ("All game fonts as .ttf…", export_all_windows_fonts)):
        ttk.Button(row, text=label, command=guarded(action)).pack(side="left", padx=(0, 4))
    ttk.Label(row, text="(installable: right-click › Install)",
              foreground="#9a978f").pack(side="left")
    row = ttk.Frame(tools)
    row.pack(fill="x", pady=4)
    for label, action in (("Metrics…", show_metrics), ("BMFont…", export_bmfont), ("Kerning JSON…", load_kerning),
                          ("Save font package…", save_package)):
        ttk.Button(row, text=label, command=guarded(action)).pack(side="left", padx=(0, 4))
    row = ttk.Frame(tools)
    row.pack(fill="x")
    for label, action in (("Edit glyph…", edit_glyph), ("Import glyph PNG…", import_glyph),
                          ("Import atlas…", import_atlas), ("Open package…", open_package)):
        ttk.Button(row, text=label, command=guarded(action)).pack(side="left", padx=(0, 4))
    return state


def own_colours(package):
    """``{slot: (r, g, b)}`` for a package that is drawn in its own colours, else None."""
    from .text_layer import slot_colours

    return slot_colours(package, {"mode": "font"}) if package and package.get("default_colour") == "font" else None


def windows_font_message(report, output):
    sizes = ", ".join(f"{px} px" for px in report["pixel_exact_sizes_px"][:3])
    points = ", ".join(f"{pt:g} pt" for pt in report["pixel_exact_sizes_pt_at_100_percent"][:3])
    text = (f"Saved {Path(output).name} as \"{report['family']}\" ({report['characters']} characters, "
            f"{report['ascii_characters']} typeable ASCII). Double-click it and choose Install. "
            f"Pixel-exact at {sizes} ({points} at 100% Windows scaling); one colour only.")
    return text + (" " + report["warning"] if report.get("warning") else "")


def glyph_editor(parent, package, code, done, cell=18):
    """A pixel grid: left click paints the chosen slot, right click clears to slot 0."""
    glyph = next((g for g in package["font"]["glyphs"] if g["code"] == code), None)
    if glyph is None:
        raise ValueError(f"The font has no glyph {code}; import a PNG to add it")
    if not glyph["width"] or not glyph["height"]:
        raise ValueError(f"Glyph {code} has no pixels; import a PNG to give it a size")
    width, height = glyph["width"], glyph["height"]
    slots = bytearray.fromhex(glyph["slots"])
    bpp = package["font"]["bits_per_pixel"]
    _, colours = preview_colors(bpp)
    colours = {**dict(enumerate(colours)), **(own_colours(package) or {})}
    window = tk.Toplevel(parent)
    window.title(f"Glyph {code}")
    canvas = tk.Canvas(window, width=width * cell, height=height * cell, background="#3a3a3a", highlightthickness=0)
    canvas.pack(padx=8, pady=8)
    paint = tk.IntVar(value=(package.get("ink_slots") or [1])[0])
    row = ttk.Frame(window)
    row.pack(fill="x", padx=8)
    ttk.Label(row, text="Slot").pack(side="left")
    ttk.Spinbox(row, from_=0, to=(1 << bpp) - 1, textvariable=paint, width=4).pack(side="left", padx=4)

    def colour(slot):
        if slot == 0:
            return "#3a3a3a"
        return "#%02x%02x%02x" % tuple(colours[slot][:3])

    def redraw():
        canvas.delete("all")
        for y in range(height):
            for x in range(width):
                canvas.create_rectangle(x * cell, y * cell, (x + 1) * cell, (y + 1) * cell,
                                        fill=colour(slots[y * width + x]), outline="#555")

    def put(event, slot):
        x, y = event.x // cell, event.y // cell
        if 0 <= x < width and 0 <= y < height:
            slots[y * width + x] = slot
            redraw()

    canvas.bind("<Button-1>", lambda e: put(e, max(0, min(paint.get(), (1 << bpp) - 1))))
    canvas.bind("<B1-Motion>", lambda e: put(e, max(0, min(paint.get(), (1 << bpp) - 1))))
    canvas.bind("<Button-3>", lambda e: put(e, 0))

    def apply():
        original = bytes.fromhex(glyph["slots"])
        changes = {(n % width, n // width): slot for n, slot in enumerate(slots) if slot != original[n]}
        done(fp.set_pixels(package, code, changes) if changes else package)
        window.destroy()

    ttk.Button(row, text="Apply", command=apply).pack(side="right")
    redraw()
    return window
