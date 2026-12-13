"""Text in a game font for Create layers (pure: layout, colours, typewriter reveal).

A text layer's settings are a plain dict saved with the project:

``{"text": "...", "colour": {...}, "anchor": "bottom", "width": 200 or None,
   "ms_per_char": 0, "reveal_delay_ms": 0, "kerning": False, "outline": None, "shadow": None}``

Colour modes (``colour["mode"]``):

* ``rgb`` with ``rgb``: the glyph shapes in one RGB colour.
* ``palette`` with ``index``: one colour from the font package's room palette.
* ``font``: every colour slot through the font's own colour map (header bytes) and the package
  palette. That the engine draws slot *n* with map entry *n* is **suggested**, not verified.

``other_slots`` (``same`` or ``font``) says what happens to slots 2 and up when one colour is
chosen; 1-bit fonts only have slot 1. ``outline`` and ``shadow`` take an RGB colour and are
AUTHORED effects drawn around the glyph shapes, not something the game data defines.

The layout follows Font Studio's glyph run: a glyph is drawn at pen + x offset, line top + y offset,
and the pen moves by the glyph's advance (plus user kerning if switched on). Lines are the declared
font height apart. Nothing here reproduces the engine's own text placement rules.
"""

from .font_package import font_of, mapping_of

ANCHORS = ("top-left", "top", "top-right", "left", "center", "right", "bottom-left", "bottom", "bottom-right")
MAX_CHARACTERS = 2000


def default_settings(text="Text"):
    return {"text": text, "colour": {"mode": "rgb", "rgb": [255, 255, 255], "other_slots": "same"},
            "anchor": "top-left", "width": None, "ms_per_char": 0, "reveal_delay_ms": 0, "kerning": False,
            "outline": None, "shadow": None}


def _rgb(value, label):
    if (not isinstance(value, (list, tuple)) or len(value) != 3
            or any(type(n) is not int or not 0 <= n <= 255 for n in value)):
        raise ValueError(f"{label} must be three numbers from 0 to 255")
    return tuple(value)


def validate_settings(settings):
    """Raise ``ValueError`` for a malformed text layer dict (used when projects load)."""
    if not isinstance(settings, dict) or not isinstance(settings.get("text"), str):
        raise ValueError("Invalid text layer")
    if len(settings["text"]) > MAX_CHARACTERS:
        raise ValueError(f"Text layers hold at most {MAX_CHARACTERS} characters")
    colour = settings.get("colour", {})
    mode = colour.get("mode")
    if mode == "rgb":
        _rgb(colour.get("rgb"), "Text colour")
    elif mode == "palette":
        if type(colour.get("index")) is not int or not 0 <= colour["index"] <= 255:
            raise ValueError("Palette colour must be an index from 0 to 255")
    elif mode != "font":
        raise ValueError("Text colour mode must be rgb, palette or font")
    if colour.get("other_slots", "same") not in ("same", "font"):
        raise ValueError("Other colour slots must be 'same' or 'font'")
    if settings.get("anchor", "top-left") not in ANCHORS:
        raise ValueError("Unknown text anchor")
    width = settings.get("width")
    if width is not None and (type(width) is not int or not 1 <= width <= 4096):
        raise ValueError("Text width must be 1 to 4096 pixels or empty")
    for key in ("ms_per_char", "reveal_delay_ms"):
        if type(settings.get(key, 0)) is not int or not 0 <= settings.get(key, 0) <= 600_000:
            raise ValueError("Reveal timing must be whole milliseconds")
    if type(settings.get("kerning", False)) is not bool:
        raise ValueError("Kerning must be on or off")
    for key in ("outline", "shadow"):
        if settings.get(key) is not None:
            _rgb(settings[key], key.capitalize())
    return settings


def slot_colours(package, colour):
    """Slot -> (r, g, b) for every slot of the font."""
    font = package["font"]
    slots = range(1, 1 << font["bits_per_pixel"])
    palette = bytes.fromhex(package["palette"]) if package.get("palette") else None
    colour_map = font.get("raw_color_map", [])

    def from_palette(index):
        if palette is None:
            raise ValueError("This font package has no palette; save it from Font Studio with a palette "
                             "room, or choose an RGB colour")
        return tuple(palette[index * 3:index * 3 + 3])

    def own(slot):
        if slot >= len(colour_map):
            raise ValueError(f"The font's colour map has no entry for slot {slot}")
        return from_palette(colour_map[slot])

    mode = colour["mode"]
    if mode == "font":
        return {slot: own(slot) for slot in slots}
    main = tuple(colour["rgb"]) if mode == "rgb" else from_palette(colour["index"])
    if colour.get("other_slots", "same") == "font":
        return {slot: main if slot == 1 else own(slot) for slot in slots}
    return {slot: main for slot in slots}


def text_codes(package, text):
    """Source codes for ``text`` through the font's Unicode map (``\\n`` stays a line break)."""
    reverse = {chr(value): code for code, value in mapping_of(package).items()}
    missing = sorted({char for char in text if char != "\n" and char not in reverse})
    if missing:
        raise ValueError("The font's Unicode map has no entry for " + ", ".join(
            f"{char!r} (U+{ord(char):04X})" for char in missing) + ". Map it in Font Studio.")
    return [None if char == "\n" else reverse[char] for char in text]


def layout(package, text, width=None, *, kerning=False):
    """``(placed, size)``: placed = [(index, code, x, y)] for every character, in reading order.

    Lines wrap at spaces when ``width`` is set (a word wider than the width stays on its own line)."""
    font = font_of(package)
    glyphs = {glyph["code"]: glyph for glyph in font["glyphs"]}
    pairs = {(p["first"], p["second"]): p["amount"] for p in package.get("kerning", [])} if kerning else {}
    codes = text_codes(package, text)
    space = {code for code, value in mapping_of(package).items() if value == 0x20}
    height = font["font_height"]

    def run_width(run):
        pen = 0
        for n, (_, code) in enumerate(run):
            pen += glyphs[code]["advance"] + (pairs.get((run[n - 1][1], code), 0) if n else 0)
        return pen

    def strip(run):
        while run and run[-1][1] in space:
            run = run[:-1]
        return run

    lines = []
    paragraph = []
    for index, code in [*enumerate(codes), (len(codes), None)]:
        if code is not None:
            paragraph.append((index, code))
            continue
        words, word = [], []
        for item in paragraph:
            if word and item[1] not in space and word[-1][1] in space:
                words.append(word)
                word = []
            word.append(item)
        words.append(word)
        current = []
        for word in words:
            if width is not None and current and run_width(strip(current + word)) > width:
                lines.append(strip(current))
                current = []
            current = current + word
        lines.append(strip(current) if width is not None else current)
        paragraph = []

    placed = []
    widths = []
    for row, line in enumerate(lines):
        pen = 0
        for n, (index, code) in enumerate(line):
            if n:
                pen += pairs.get((line[n - 1][1], code), 0)
            placed.append((index, code, pen, row * height))
            pen += glyphs[code]["advance"]
        widths.append(pen)
    return placed, widths, (max(widths, default=0), len(lines) * height)


def render(package, settings, visible=None):
    """``(image, anchor point)``: the text drawn with its colours, showing the first ``visible`` characters.

    The image has a 1-pixel margin when an outline or shadow is on so the effect is not cut."""
    from PIL import Image, ImageChops

    validate_settings(settings)
    font = font_of(package)
    glyphs = {glyph["code"]: glyph for glyph in font["glyphs"]}
    placed, widths, (width, height) = layout(package, settings["text"], settings.get("width"),
                                             kerning=settings.get("kerning", False))
    anchor = settings.get("anchor", "top-left")
    box = settings.get("width") or width
    align = "center" if anchor in ("top", "center", "bottom") else "right" if anchor.endswith("right") else "left"
    effects = settings.get("outline") or settings.get("shadow")
    margin = 1 if effects else 0
    # Glyph offsets can reach outside the line box; find the extent first.
    left = top = 0
    right, bottom = max(box, 1), max(height, 1)
    rows = {}
    for index, code, x, y in placed:
        line = y // font["font_height"]
        shift = {"left": 0, "center": (box - widths[line]) // 2, "right": box - widths[line]}[align]
        glyph = glyphs[code]
        gx, gy = x + shift + glyph["offset_x"], y + glyph["offset_y"]
        rows[index] = (glyph, gx, gy)
        if glyph["width"] and glyph["height"]:
            left, top = min(left, gx), min(top, gy)
            right, bottom = max(right, gx + glyph["width"]), max(bottom, gy + glyph["height"])
    size = (right - left + 2 * margin, bottom - top + 2 * margin)
    colours = {slot: bytes(rgb) + b"\xff" for slot, rgb in slot_colours(package, settings["colour"]).items()}
    colours[0] = bytes(4)
    image = Image.new("RGBA", size)
    order = sorted(rows)
    shown = order if visible is None else order[:visible]
    for index in shown:
        glyph, gx, gy = rows[index]
        if glyph["width"] and glyph["height"]:
            sprite = Image.frombytes("RGBA", (glyph["width"], glyph["height"]),
                                     b"".join(colours[s] for s in glyph["slots"]))
            image.alpha_composite(sprite, (gx - left + margin, gy - top + margin))
    if effects:
        shape = image.getchannel("A")
        base = Image.new("RGBA", size)
        if settings.get("shadow"):
            shadow = Image.new("RGBA", size, (*settings["shadow"], 255))
            moved = ImageChops.offset(shape, 1, 1)
            base.paste(shadow, (0, 0), moved)
        if settings.get("outline"):
            outline = Image.new("RGBA", size, (*settings["outline"], 255))
            grown = shape
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                grown = ImageChops.lighter(grown, ImageChops.offset(shape, dx, dy))
            base.paste(outline, (0, 0), grown)
        base.alpha_composite(image)
        image = base
    ax = {"left": 0, "center": box // 2, "right": box}[align]
    ay = 0 if anchor.startswith("top") else height if anchor.startswith("bottom") else height // 2
    return image, (ax - left + margin, ay - top + margin)


def sequence(package, settings):
    """A compiled-scene ``Sequence`` for the text: one frame, or one frame per revealed character."""
    from .compiled_scene import Frame, Sequence

    image, (ax, ay) = render(package, settings)
    per_char = settings.get("ms_per_char", 0)
    delay = settings.get("reveal_delay_ms", 0)
    if not per_char:
        if delay:
            empty = render(package, settings, visible=0)[0]
            return Sequence((Frame(empty, (-ax, -ay), delay), Frame(image, (-ax, -ay), delay + 1)), (delay, delay + 1))
        return Sequence((Frame(image, (-ax, -ay), 1),), (1,))
    count = len(layout(package, settings["text"], settings.get("width"), kerning=settings.get("kerning", False))[0])
    frames, end = [], 0
    if delay:
        end = delay
        frames.append(Frame(render(package, settings, visible=0)[0], (-ax, -ay), end))
    for shown in range(1, count + 1):
        end += per_char
        frames.append(Frame(render(package, settings, visible=shown)[0] if shown < count else image, (-ax, -ay), end))
    if not frames:
        frames.append(Frame(image, (-ax, -ay), 1))
    return Sequence(tuple(frames), tuple(frame.end_ms for frame in frames))


def talk_colour_presets(evidence):
    """Talk colours from the script evidence (``object-states.json`` ``actors.actors``).

    Each row: ``{"label", "index", "status", "actor"}``. The colour numbers come from verified
    actorOps instructions (SCRIPT-STATIC ALIGNED). Which character they belong to is ``suggested``
    unless the actor number has exactly one name and one talk colour in every script."""
    actors = ((evidence or {}).get("actors") or {}).get("actors") or {}
    rows = []
    for actor, entry in sorted(actors.items(), key=lambda item: int(item[0])):
        colours = entry.get("talk_colors") or {}
        names = entry.get("names") or {}
        name = max(names, key=names.get) if names else None
        single = len(colours) == 1 and len(names) == 1
        for colour, uses in sorted(colours.items(), key=lambda item: -item[1]):
            rows.append({"actor": int(actor), "index": int(colour),
                         "status": "script" if single else "suggested",
                         "label": f"Actor {actor}{f' ({name})' if name else ''} · colour {colour}"
                                  f"{'' if single else ' · suggested'}"})
    return rows
