"""Doom's letter and digit pictures as fonts (no Tk, no WAD reading in here).

A WAD has no font format: every character is a picture of its own (``STCFN065`` is the letter A). This module gathers such a set into one
glyph table and a font package, so that Create can write text with it.

* Glyph pixels and offsets are ARCHIVE DECODED. Which character a picture shows is suggested from its code.
* Spacing is ENGINE-SOURCE BACKED where the game writes with the set: letters move on by their own width, a space is 4 pixels, lower-case
  text is written with the capitals, and digits all take the width of the digit 0. The space of the digit sets and the spacing of the
  map mark digits are AUTHORED.
"""

from collections import namedtuple
from io import BytesIO
import re

from PIL import Image

from .doom_wad import TITLES
from .font_package import package_from_font

MINIMUM = 10                # fewer pictures than this are not a set: they stay single pictures
FontSet = namedtuple("FontSet", "code name pattern others")
Glyph = namedtuple("Glyph", "code character lump picture")
SETS = (
    FontSet("STCFN", "Small red letters", re.compile(r"STCFN(\d{3})"), {}),
    FontSet("STTNUM", "Large red digits", re.compile(r"STTNUM(\d)"), {"STTMINUS": "-", "STTPRCNT": "%"}),
    FontSet("STYSNUM", "Small yellow digits", re.compile(r"STYSNUM(\d)"), {}),
    FontSet("STGNUM", "Small grey digits", re.compile(r"STGNUM(\d)"), {}),
    FontSet("AMMNUM", "Map mark digits", re.compile(r"AMMNUM(\d)"), {}),
    FontSet("WINUM", "Between levels digits", re.compile(r"WINUM(\d)"), {"WIMINUS": "-", "WIPCNT": "%", "WICOLON": ":"}),
)
NAMES = {row.code: row.name for row in SETS}
LETTERS, MARKS = "STCFN", "AMMNUM"
SPACE = 4                   # pixels, in the letter set
SHADOW = 84                 # of 255: a colour with no brighter part than this is a letter's dark edge, not the letter
BAR = 121                   # STCFN121 shows a vertical bar, not a y


def character(row, name):
    """The character that the picture ``name`` shows in the set ``row``, or None when it is not part of the set."""
    if name in row.others:
        return row.others[name]
    match = row.pattern.fullmatch(name)
    if match is None:
        return None
    if row.code != LETTERS:
        return match[1]
    return chr(int(match[1])) if 33 <= int(match[1]) <= 126 else None


def collect(pictures):
    """``[(FontSet, [Glyph])]`` for the complete enough sets among ``pictures``, an iterable of ``(lump, picture)``."""
    found = {}
    for lump, picture in pictures:
        for row in SETS:
            shown = character(row, lump.name)
            if shown is not None:
                found.setdefault(row.code, {}).setdefault(shown, (lump, picture))
    result = []
    for row in SETS:
        glyphs = found.get(row.code, {})
        if row.code == LETTERS and chr(BAR) in glyphs and not {"x", "z", "|"} & set(glyphs):
            glyphs["|"] = glyphs.pop(chr(BAR))
        if len(glyphs) >= MINIMUM:
            result.append((row, [Glyph(ord(shown), shown, *glyphs[shown]) for shown in sorted(glyphs)]))
    return result


def build(row, glyphs):
    """The decoded-font dict (``font_decode`` shape): colour slot 0 is clear, slot n is the palette colour ``raw_color_map[n]``."""
    used = sorted({pixel for glyph in glyphs for pixel, alpha in zip(glyph.picture.pixels, glyph.picture.alpha) if alpha})
    bits = next((bits for bits in (1, 2, 4, 8) if len(used) < 1 << bits), None)
    if bits is None:
        raise ValueError("the set uses all 256 colours")
    slot = {pixel: number for number, pixel in enumerate(used, 1)}
    zero = next((glyph.picture.width for glyph in glyphs if glyph.character == "0"), None)
    rows = []
    for glyph in glyphs:
        picture = glyph.picture
        advance = picture.width
        if row.code == MARKS:
            advance = picture.width - picture.left + 1
        elif row.code != LETTERS and glyph.character.isdigit() and zero:
            advance = zero
        rows.append({"code": glyph.code, "width": picture.width, "height": picture.height, "offset_x": -picture.left,
                     "offset_y": -picture.top, "advance": advance,
                     "slots": bytes(slot[pixel] if alpha else 0 for pixel, alpha in zip(picture.pixels, picture.alpha))})
    height = max(1, *(glyph["offset_y"] + glyph["height"] for glyph in rows))
    space = SPACE if row.code == LETTERS else zero or SPACE
    rows.append({"code": 32, "width": 0, "height": 0, "offset_x": 0, "offset_y": 0, "advance": space, "slots": b""})
    if row.code == LETTERS:
        codes = {glyph["code"] for glyph in rows}
        rows.extend(dict(glyph, code=glyph["code"] + 32) for glyph in list(rows)
                    if 65 <= glyph["code"] <= 90 and glyph["code"] + 32 not in codes)
    return {"bits_per_pixel": bits, "font_height": height, "raw_color_map": [0, *used, *[0] * ((1 << bits) - 1 - len(used))],
            "glyphs": sorted(rows, key=lambda glyph: glyph["code"])}


def package(row, font, *, game, edition, number, palette):
    """A font package that Create draws in the font's own colours unless another one is chosen."""
    result = package_from_font(font, game=game, edition=edition, font_id=number, palette=palette, name=f"Doom · {row.name}",
                               palette_source="the WAD's first PLAYPAL palette", mapping={glyph["code"]: glyph["code"] for glyph in font["glyphs"]})
    result["default_colour"] = "font"
    result["provenance"]["unicode_mapping"] = ("suggested from the picture codes" + (
        "; lower-case letters are the capitals, as the game writes them" if row.code == LETTERS else ""))
    result["provenance"]["spacing"] = ("AUTHORED" if row.code == MARKS else "ENGINE-SOURCE BACKED"
                                       + ("" if row.code == LETTERS else "; the space is AUTHORED"))
    return result


def for_windows(font):
    """A copy of the font package ``font`` ready for Windows fonts, which have one colour: its name, and the colour slots to draw.

    Doom's letters have a dark edge that fills the gaps between them. Leaving it out keeps them readable (AUTHORED); a font with a
    character that has no other colour keeps every slot."""
    colours = font["font"]["raw_color_map"]
    palette = bytes.fromhex(font["palette"])
    ink = {slot for slot, index in enumerate(colours) if slot and max(palette[index * 3:index * 3 + 3]) >= SHADOW}
    drawn = [set(bytes.fromhex(glyph["slots"])) - {0} for glyph in font["font"]["glyphs"]]
    game = TITLES.get(font["provenance"]["game"], "Doom").replace(": Phase", "")
    result = dict(font, family=f"{game} {font['name'].removeprefix('Doom · ')}"[:31].strip())
    if all(slots & ink for slots in drawn if slots):
        result["ink_slots"] = sorted(ink)
    return result


def atlas(glyphs, palette):
    """All characters of a set on one picture, in their own colours, as a PNG; and each character's box in it."""
    wide = max(glyph.picture.width for glyph in glyphs) + 2
    high = max(glyph.picture.height for glyph in glyphs) + 2
    columns = min(16, len(glyphs))
    sheet = Image.new("RGBA", (wide * columns, high * -(-len(glyphs) // columns)))
    boxes = []
    for place, glyph in enumerate(glyphs):
        picture = glyph.picture
        x, y = place % columns * wide + 1, place // columns * high + 1
        image = Image.frombytes("P", (picture.width, picture.height), picture.pixels)
        image.putpalette(palette)
        sheet.paste(image.convert("RGBA"), (x, y), Image.frombytes("L", image.size, picture.alpha))
        boxes.append([x, y, picture.width, picture.height])
    output = BytesIO()
    sheet.save(output, "PNG")
    return output.getvalue(), boxes
