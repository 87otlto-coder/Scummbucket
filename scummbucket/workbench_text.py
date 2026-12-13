"""Create text layer dialog (thin Tk over ``text_layer``)."""

from dataclasses import replace
import tkinter as tk
from tkinter import colorchooser, ttk

from .text_layer import ANCHORS, talk_colour_presets, validate_settings

MODES = {"RGB colour": "rgb", "Palette index (font package palette)": "palette",
         "The font's own colour slots": "font"}


def _rgb_text(value):
    return "" if value is None else ", ".join(str(n) for n in value)


def _parse_rgb(text, label):
    text = text.strip()
    if not text:
        return None
    try:
        values = [int(part) for part in text.replace(" ", ",").split(",") if part]
    except ValueError as exc:
        raise ValueError(f"{label} must be three numbers like 255, 255, 255") from exc
    if len(values) != 3:
        raise ValueError(f"{label} must be three numbers like 255, 255, 255")
    return values


def presets_for(editor, source):
    game, edition = source.identity
    evidence = editor.app.object_evidence.document(game, edition) if hasattr(editor.app, "object_evidence") else None
    rows = talk_colour_presets(evidence) or list(source.package.get("talk_colours", []))
    return rows


def text_dialog(editor, key):
    layer = editor.model.layers[key]
    source = editor.binding_for(layer)
    settings = dict(layer.text)
    dialog = tk.Toplevel(editor)
    dialog.title(f"Text layer · {layer.name}")
    dialog.transient(editor.winfo_toplevel())
    panel = ttk.Frame(dialog, padding=12)
    panel.pack(fill="both", expand=True)
    message = tk.StringVar(value=f"Font: {source.package.get('name')} · line height {source.package['font']['font_height']} px")

    ttk.Label(panel, text="Text (Enter makes a new line)").grid(row=0, column=0, columnspan=3, sticky="w")
    box = tk.Text(panel, width=48, height=4, wrap="word")
    box.grid(row=1, column=0, columnspan=3, sticky="ew")
    box.insert("1.0", settings["text"])

    colour = settings["colour"]
    mode = tk.StringVar(value=next(label for label, value in MODES.items() if value == colour["mode"]))
    rgb = tk.StringVar(value=_rgb_text(colour.get("rgb", [255, 255, 255])))
    index = tk.StringVar(value=str(colour.get("index", 15)))
    others = tk.BooleanVar(value=colour.get("other_slots", "same") == "font")
    anchor = tk.StringVar(value=settings.get("anchor", "top-left"))
    width = tk.StringVar(value="" if settings.get("width") is None else str(settings["width"]))
    per_char = tk.StringVar(value=str(settings.get("ms_per_char", 0)))
    delay = tk.StringVar(value=str(settings.get("reveal_delay_ms", 0)))
    kerning = tk.BooleanVar(value=settings.get("kerning", False))
    outline = tk.StringVar(value=_rgb_text(settings.get("outline")))
    shadow = tk.StringVar(value=_rgb_text(settings.get("shadow")))
    presets = presets_for(editor, source)
    preset = tk.StringVar()

    def pick_rgb():
        current = _parse_rgb(rgb.get(), "Colour") or [255, 255, 255]
        chosen = colorchooser.askcolor(color="#%02x%02x%02x" % tuple(current), parent=dialog)
        if chosen and chosen[0]:
            rgb.set(_rgb_text([int(n) for n in chosen[0]]))
            mode.set("RGB colour")

    def use_preset(_=None):
        row = next((row for row in presets if row["label"] == preset.get()), None)
        if row:
            mode.set("Palette index (font package palette)")
            index.set(str(row["index"]))

    rows = [("Colour", ttk.Combobox(panel, textvariable=mode, values=list(MODES), state="readonly", width=34)),
            ("RGB", ttk.Entry(panel, textvariable=rgb, width=16)),
            ("Palette index", ttk.Entry(panel, textvariable=index, width=6)),
            ("Talk colour presets", ttk.Combobox(panel, textvariable=preset, values=[r["label"] for r in presets],
                                                 state="readonly" if presets else "disabled", width=34)),
            ("Anchor", ttk.Combobox(panel, textvariable=anchor, values=ANCHORS, state="readonly", width=14)),
            ("Wrap width (px)", ttk.Entry(panel, textvariable=width, width=8)),
            ("Reveal ms per character", ttk.Entry(panel, textvariable=per_char, width=8)),
            ("Reveal delay (ms)", ttk.Entry(panel, textvariable=delay, width=8)),
            ("Outline RGB (AUTHORED)", ttk.Entry(panel, textvariable=outline, width=16)),
            ("Shadow RGB (AUTHORED)", ttk.Entry(panel, textvariable=shadow, width=16))]
    for row, (label, widget) in enumerate(rows, start=2):
        ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w", pady=2)
        widget.grid(row=row, column=1, sticky="w", pady=2)
    ttk.Button(panel, text="Pick…", command=pick_rgb).grid(row=3, column=2, sticky="w")
    rows[3][1].bind("<<ComboboxSelected>>", use_preset)
    if not presets:
        ttk.Label(panel, text="No talk colours: build the script evidence (object-states) first",
                  foreground="#9a978f").grid(row=5, column=2, sticky="w")
    base = 2 + len(rows)
    ttk.Checkbutton(panel, text="Slots 2 and up keep the font's own colours (suggested mapping)",
                    variable=others).grid(row=base, column=0, columnspan=3, sticky="w")
    ttk.Checkbutton(panel, text="Use the package's kerning pairs (AUTHORED; the game fonts have none)",
                    variable=kerning, state="normal" if source.package.get("kerning") else "disabled").grid(
        row=base + 1, column=0, columnspan=3, sticky="w")
    ttk.Label(panel, textvariable=message, wraplength=420, foreground="#b9b5af").grid(
        row=base + 2, column=0, columnspan=3, sticky="w", pady=6)

    def collect():
        def number(var, label):
            try:
                return int(var.get().strip() or 0)
            except ValueError as exc:
                raise ValueError(f"{label} must be a whole number") from exc

        chosen = MODES[mode.get()]
        colour = {"mode": chosen, "other_slots": "font" if others.get() else "same"}
        if chosen == "rgb":
            colour["rgb"] = _parse_rgb(rgb.get(), "RGB colour") or [255, 255, 255]
        elif chosen == "palette":
            colour["index"] = number(index, "Palette index")
        return validate_settings({
            "text": box.get("1.0", "end-1c"), "colour": colour, "anchor": anchor.get(),
            "width": number(width, "Wrap width") or None, "ms_per_char": number(per_char, "Reveal ms"),
            "reveal_delay_ms": number(delay, "Reveal delay"), "kerning": kerning.get(),
            "outline": _parse_rgb(outline.get(), "Outline"), "shadow": _parse_rgb(shadow.get(), "Shadow")})

    def apply():
        try:
            text = collect()
            current = editor.model.layers[key]
            editor.update_model(replace(editor.model, layers=dict(editor.model.layers,
                                                                  **{key: replace(current, text=text)})), key)
            message.set("Applied. Timing starts at the layer's first keyframe; the reveal is AUTHORED.")
        except (ValueError, KeyError) as exc:
            message.set(str(exc))

    buttons = ttk.Frame(panel)
    buttons.grid(row=base + 3, column=0, columnspan=3, sticky="e")
    ttk.Button(buttons, text="Apply", command=apply).pack(side="left", padx=4)
    ttk.Button(buttons, text="Close", command=dialog.destroy).pack(side="left")
    return dialog
