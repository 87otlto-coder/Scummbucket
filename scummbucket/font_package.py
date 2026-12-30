"""Font packages: a game font (or an edited copy) saved as one JSON file that Create can use.

A package holds the decoded glyph table exactly as ``font_decode`` reads it (colour slots per pixel,
width, height, offsets, advance), the Unicode map Font Studio uses, an optional room palette and
the actor talk colours found in the script evidence. It never writes game data: edits only change
the package. Everything here is pure and tested.

Metrics, stated plainly:

* Per glyph: width, height, x and y offset (signed bytes from the font) and advance. The advance is
  ``width + x offset`` (the value Font Studio has always used; its TTF/OTF ``hmtx`` widths carry it).
* Line height is the font's declared height byte.
* A baseline is **not** stored in SCUMM classic charsets. Font Studio's TTF/OTF export and the
  BMFont ``base`` use the declared height as an AUTHORED baseline.
* Kerning: classic bitmap fonts have **no kerning data**. Nothing is invented; an optional
  user-supplied kerning JSON is accepted and labelled AUTHORED.
"""

from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

SCHEMA = "scummbucket-font-package/1"


def _glyph_row(glyph):
    return {key: glyph[key] for key in ("code", "width", "height", "offset_x", "offset_y", "advance")} | {
        "slots": bytes(glyph["slots"]).hex()}


def ascii_suggestion(font, mapping):
    """``mapping`` plus code N -> U+N for printable ASCII codes 32-126 that the map leaves private-use.

    That the game fonts place printable characters at their ASCII codes is **suggested** (it fits
    the identified glyphs so far); explicit map entries always win."""
    taken = set(mapping.values())
    result = dict(mapping)
    for glyph in font["glyphs"]:
        code = glyph["code"]
        if 32 <= code <= 126 and result.get(code) == 0xE000 + code and code not in taken:
            result[code] = code
            taken.add(code)
    return result


def package_from_font(font, *, game, edition, font_id, resource_sha256=None, mapping=None,
                      palette=None, palette_source=None, talk_colours=(), name=None, suggest_ascii=False):
    """A new package dict for a decoded font (``mapping``: source code -> Unicode code point)."""
    from .font_studio import character_mapping

    mapping = mapping or character_mapping(font)
    if suggest_ascii:
        mapping = ascii_suggestion(font, mapping)
    return {
        "schema": SCHEMA,
        "name": name or f"{game} font {font_id}",
        "font": {"bits_per_pixel": font["bits_per_pixel"], "font_height": font["font_height"],
                 "raw_color_map": list(font.get("raw_color_map", [])),
                 "glyphs": [_glyph_row(glyph) for glyph in font["glyphs"]]},
        "unicode_mapping": {str(code): value for code, value in sorted(mapping.items())},
        "palette": bytes(palette).hex() if palette is not None else None,
        "palette_source": palette_source,
        "talk_colours": list(talk_colours),
        "kerning": [],
        "provenance": {"game": game, "edition": edition, "font_id": font_id, "resource_sha256": resource_sha256,
                       "glyphs": "ARCHIVE DECODED", "edits": [],
                       "unicode_mapping": "explicit map plus suggested ASCII 32-126" if suggest_ascii
                       else "explicit map and reversible private-use defaults"},
    }


def validate(package):
    if package.get("schema") != SCHEMA:
        raise ValueError("Expected a ScummBucket font package")
    font = package["font"]
    bpp, height = font["bits_per_pixel"], font["font_height"]
    if bpp not in (1, 2, 4, 8) or type(height) is not int or not 1 <= height <= 255:
        raise ValueError("Font package has an invalid header")
    seen = set()
    for glyph in font["glyphs"]:
        code, width, rows = glyph["code"], glyph["width"], glyph["height"]
        if (type(code) is not int or not 0 <= code <= 255 or code in seen
                or not 0 <= width <= 255 or not 0 <= rows <= 255
                or not -128 <= glyph["offset_x"] <= 127 or not -128 <= glyph["offset_y"] <= 127):
            raise ValueError(f"Font package glyph {code} is invalid")
        slots = bytes.fromhex(glyph["slots"])
        if len(slots) != width * rows or any(slot >= 1 << bpp for slot in slots):
            raise ValueError(f"Font package glyph {code} has invalid pixels")
        seen.add(code)
    mapping = package.get("unicode_mapping", {})
    if set(map(int, mapping)) - seen or len(set(mapping.values())) != len(mapping):
        raise ValueError("Font package Unicode map is invalid")
    if package.get("palette") is not None and len(bytes.fromhex(package["palette"])) != 768:
        raise ValueError("Font package palette must have 256 RGB entries")
    validate_kerning(package.get("kerning", []), seen)
    return package


def validate_kerning(pairs, codes):
    for pair in pairs:
        if (not isinstance(pair, dict) or pair.get("first") not in codes or pair.get("second") not in codes
                or type(pair.get("amount")) is not int or not -64 <= pair["amount"] <= 64):
            raise ValueError("Kerning pairs need first and second source codes in the font and an amount of -64..64")


def font_of(package):
    """The decoded-font dict (``font_decode`` shape) of a package."""
    font = package["font"]
    return {"bits_per_pixel": font["bits_per_pixel"], "font_height": font["font_height"],
            "raw_color_map": list(font.get("raw_color_map", [])),
            "glyphs": [dict(glyph, slots=bytes.fromhex(glyph["slots"])) for glyph in font["glyphs"]]}


def mapping_of(package):
    return {int(code): value for code, value in package.get("unicode_mapping", {}).items()}


def encode(package):
    return (json.dumps(validate(package), indent=1, sort_keys=True) + "\n").encode("utf-8")


def write_package(path, package):
    """Write a new package file (never replaces one); returns its SHA-256."""
    from .extraction import _write_new_verified

    return _write_new_verified(Path(path), encode(package))


def read_package(path):
    data = Path(path).read_bytes()
    return validate(json.loads(data)), sha256(data).hexdigest()


# -- metrics ------------------------------------------------------------------------------------

def metrics(package_or_font):
    font = font_of(package_or_font) if "schema" in package_or_font else package_or_font
    glyphs = [{key: glyph[key] for key in ("code", "width", "height", "offset_x", "offset_y", "advance")}
              for glyph in font["glyphs"]]
    lowest = max((g["offset_y"] + g["height"] for g in glyphs if g["height"]), default=font["font_height"])
    return {"line_height": font["font_height"],
            "baseline": None,
            "authored_baseline_px": font["font_height"],
            "lowest_pixel_row": lowest,
            "bits_per_pixel": font["bits_per_pixel"],
            "glyphs": glyphs,
            "kerning": "none in the font data (classic SCUMM bitmap fonts have no kerning table)",
            "advance_rule": "advance = width + x offset (Font Studio rule; TTF/OTF hmtx widths carry it)",
            "baseline_note": "SCUMM classic charsets store no baseline; the declared height is used as an "
                             "AUTHORED baseline by the TTF/OTF and BMFont exports"}


def read_kerning(path, package):
    """User kerning JSON: ``[{"first": "A", "second": "V", "amount": -1}, ...]`` (characters or codes)."""
    rows = json.loads(Path(path).read_bytes())
    if isinstance(rows, dict):
        rows = rows.get("kerning", rows.get("pairs"))
    if not isinstance(rows, list):
        raise ValueError("Kerning JSON must be a list of {first, second, amount}")
    reverse = {chr(value): code for code, value in mapping_of(package).items()}
    codes = {glyph["code"] for glyph in package["font"]["glyphs"]}

    def code(value):
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value in reverse:
            return reverse[value]
        raise ValueError(f"Kerning names {value!r}, which is not in the font's Unicode map")

    pairs = [{"first": code(row["first"]), "second": code(row["second"]), "amount": row["amount"]}
             for row in rows]
    validate_kerning(pairs, codes)
    return pairs


# -- edits (always produce a new package dict) --------------------------------------------------

def _edited(package, glyphs, note):
    result = json.loads(json.dumps(package))
    result["font"]["glyphs"] = glyphs
    result["provenance"]["edits"] = [*package["provenance"].get("edits", []), note]
    result["provenance"]["glyphs"] = "ARCHIVE DECODED with AUTHORED edits"
    return validate(result)


def set_pixels(package, code, pixels):
    """Set ``{(x, y): slot}`` in one glyph (the glyph editor's pixel grid)."""
    glyphs = json.loads(json.dumps(package["font"]["glyphs"]))
    glyph = next((g for g in glyphs if g["code"] == code), None)
    if glyph is None:
        raise ValueError(f"The font has no glyph {code}")
    slots = bytearray.fromhex(glyph["slots"])
    limit = 1 << package["font"]["bits_per_pixel"]
    for (x, y), slot in pixels.items():
        if not (0 <= x < glyph["width"] and 0 <= y < glyph["height"] and 0 <= slot < limit):
            raise ValueError(f"Pixel {x},{y} or slot {slot} is outside glyph {code}")
        slots[y * glyph["width"] + x] = slot
    glyph["slots"] = slots.hex()
    return _edited(package, glyphs, {"glyph": code, "kind": "pixels", "count": len(pixels)})


def image_slots(image, bits_per_pixel):
    """Colour slots from an RGBA image drawn with Font Studio's preview shades (alpha < 128 = slot 0)."""
    from .font_decode import preview_colors

    shades, _ = preview_colors(bits_per_pixel)
    image = image.convert("RGBA")
    slots = bytearray()
    for red, green, blue, alpha in image.getdata():
        if alpha < 128:
            slots.append(0)
            continue
        grey = (red + green + blue) // 3
        slots.append(min(range(1, len(shades)), key=lambda slot: abs(shades[slot] - grey)) if len(shades) > 1 else 1)
    return bytes(slots)


def replace_glyph(package, code, image, *, offset_x=None, offset_y=None, advance=None):
    """Replace one glyph with a PNG (any size up to 255x255). Advance follows the new width unless given."""
    if not (1 <= image.width <= 255 and 1 <= image.height <= 255):
        raise ValueError("A glyph image must be 1 to 255 pixels wide and high")
    glyphs = json.loads(json.dumps(package["font"]["glyphs"]))
    index = next((n for n, g in enumerate(glyphs) if g["code"] == code), None)
    old = glyphs[index] if index is not None else {"code": code, "offset_x": 0, "offset_y": 0}
    dx = old["offset_x"] if offset_x is None else offset_x
    new = {"code": code, "width": image.width, "height": image.height, "offset_x": dx,
           "offset_y": old["offset_y"] if offset_y is None else offset_y,
           "advance": image.width + dx if advance is None else advance,
           "slots": image_slots(image, package["font"]["bits_per_pixel"]).hex()}
    if index is None:
        glyphs.append(new)
        glyphs.sort(key=lambda g: g["code"])
    else:
        glyphs[index] = new
    result = _edited(package, glyphs, {"glyph": code, "kind": "replaced from image",
                                       "size": [image.width, image.height]})
    if str(code) not in result["unicode_mapping"]:
        result["unicode_mapping"][str(code)] = 0xE000 + code
    return validate(result)


def replace_atlas(package, atlas, layout):
    """Replace every glyph from an edited copy of Font Studio's atlas PNG and its characters JSON.

    The JSON's ``atlas_rect`` gives where each glyph sits; sizes and offsets stay as in the JSON."""
    if layout.get("schema") != "scummbucket-font-atlas/1":
        raise ValueError("Choose the characters JSON that came with the atlas (scummbucket-font-atlas/1)")
    if list(atlas.size) != list(layout["size"]):
        raise ValueError(f"The atlas must stay {layout['size'][0]}x{layout['size'][1]} pixels")
    bpp = package["font"]["bits_per_pixel"]
    by_code = {g["code"]: g for g in json.loads(json.dumps(package["font"]["glyphs"]))}
    for entry in layout["glyphs"]:
        if entry["code"] not in by_code:
            raise ValueError(f"The atlas names glyph {entry['code']}, which the font lacks")
        x, y, width, height = entry["atlas_rect"]
        glyph = by_code[entry["code"]]
        if (width, height) != (glyph["width"], glyph["height"]):
            raise ValueError(f"Glyph {entry['code']} changed size in the JSON; edit sizes one glyph at a time")
        if width and height:
            glyph["slots"] = image_slots(atlas.crop((x, y, x + width, y + height)), bpp).hex()
    return _edited(package, sorted(by_code.values(), key=lambda g: g["code"]),
                   {"kind": "replaced from atlas", "glyphs": len(layout["glyphs"])})


def glyph_image(package, code, scale=1):
    """A glyph drawn with the preview shades (for the editor and for re-import)."""
    from PIL import Image
    from .font_decode import preview_colors

    glyph = next(g for g in package["font"]["glyphs"] if g["code"] == code)
    _, colours = preview_colors(package["font"]["bits_per_pixel"])
    width, height = max(1, glyph["width"]), max(1, glyph["height"])
    slots = bytes.fromhex(glyph["slots"]) or b"\0"
    image = Image.frombytes("RGBA", (width, height), b"".join(colours[s] for s in slots))
    return image.resize((width * scale, height * scale), Image.Resampling.NEAREST) if scale != 1 else image


# -- BMFont --------------------------------------------------------------------------------------

def slot_rgba(package, colours=None):
    """Slot -> RGBA bytes: preview shades unless explicit ``{slot: (r, g, b)}`` colours are given."""
    from .font_decode import preview_colors

    _, shades = preview_colors(package["font"]["bits_per_pixel"])
    result = {slot: shades[slot] for slot in range(len(shades))}
    for slot, rgb in (colours or {}).items():
        result[slot] = bytes(rgb) + b"\xff"
    result[0] = bytes(4)
    return result


def bmfont(package, image_name, *, colours=None, padding=1):
    """``(fnt text, atlas PNG bytes, report)`` in the AngelCode BMFont text format.

    Character ids are the Unicode values of Font Studio's map (private use U+E000+code when unmapped);
    xoffset, yoffset and xadvance are the font's own offsets and advance. ``base`` is the declared
    height (an AUTHORED baseline); ``lineHeight`` is the declared height."""
    from PIL import Image

    font = font_of(package)
    mapping = mapping_of(package)
    glyphs = [g for g in font["glyphs"] if g["code"] in mapping]
    colour = slot_rgba(package, colours)
    columns = 16
    cell_w = max((g["width"] for g in glyphs), default=1) + padding
    cell_h = max((g["height"] for g in glyphs), default=1) + padding
    rows = max(1, -(-len(glyphs) // columns))
    size = (padding + columns * cell_w, padding + rows * cell_h)
    atlas = Image.new("RGBA", size, (0, 0, 0, 0))
    lines = []
    for index, glyph in enumerate(glyphs):
        x, y = padding + (index % columns) * cell_w, padding + (index // columns) * cell_h
        if glyph["width"] and glyph["height"]:
            atlas.paste(Image.frombytes("RGBA", (glyph["width"], glyph["height"]),
                                        b"".join(colour[s] for s in glyph["slots"])), (x, y))
        lines.append(f"char id={mapping[glyph['code']]} x={x} y={y} width={glyph['width']} height={glyph['height']} "
                     f"xoffset={glyph['offset_x']} yoffset={glyph['offset_y']} xadvance={glyph['advance']} "
                     "page=0 chnl=15")
    height = font["font_height"]
    face = package.get("name", "ScummBucket font").replace('"', "'")
    header = [f'info face="{face}" size={height} bold=0 italic=0 charset="" unicode=1 stretchH=100 smooth=0 '
              f"aa=1 padding=0,0,0,0 spacing={padding},{padding} outline=0",
              f"common lineHeight={height} base={height} scaleW={size[0]} scaleH={size[1]} pages=1 packed=0 "
              "alphaChnl=0 redChnl=0 greenChnl=0 blueChnl=0",
              f'page id=0 file="{image_name}"', f"chars count={len(lines)}"]
    kerning = [pair for pair in package.get("kerning", []) if pair["first"] in mapping and pair["second"] in mapping]
    tail = [f"kernings count={len(kerning)}"] + [
        f"kerning first={mapping[p['first']]} second={mapping[p['second']]} amount={p['amount']}" for p in kerning]
    buffer = BytesIO()
    atlas.save(buffer, "PNG")
    report = {"glyphs": len(lines), "atlas_size": list(size), "line_height": height,
              "base": height, "base_note": "AUTHORED baseline (the font stores none)",
              "kerning_pairs": len(kerning),
              "kerning_note": "user-supplied (AUTHORED)" if kerning else "none (the font has no kerning data)"}
    return "\n".join(header + lines + (tail if kerning else [])) + "\n", buffer.getvalue(), report


def export_bmfont(package, output_fnt, *, colours=None):
    """Write ``name.fnt`` and ``name.png`` (new files only)."""
    from .extraction import _write_new_verified

    output_fnt = Path(output_fnt)
    image = output_fnt.with_suffix(".png")
    text, png, report = bmfont(package, image.name, colours=colours)
    if image.exists() or output_fnt.exists():
        raise FileExistsError(f"{output_fnt.name} or {image.name} already exists")
    _write_new_verified(image, png)
    _write_new_verified(output_fnt, text.encode("utf-8"))
    return dict(report, fnt=str(output_fnt), png=str(image))


# -- Windows fonts (.ttf) ------------------------------------------------------------------------

def default_windows_family(package):
    """The font name to suggest: the package's own ``family``, else one from its game and number."""
    from .font_studio import default_family

    provenance, edited = package["provenance"], bool(package["provenance"].get("edits"))
    own = package.get("family")
    if own:
        return own[:31 - len(" Edited")].strip() + " Edited" if edited else own
    return default_family(provenance["game"], provenance["font_id"], edited=edited)


def windows_font(package, *, family=None):
    """``(ttf bytes, report)``: a TrueType font Windows 11 can install with a double click.

    The outlines are the package's glyphs as square pixel silhouettes (colour slots are not kept:
    a TTF draws in one colour). Characters follow the package's Unicode map, so with the suggested
    ASCII map typing ``A`` in any Windows program draws the game's ``A``. One em is the declared
    line height, so the font is pixel-exact at that size in pixels and at whole multiples of it."""
    from .font_studio import check_family, outline_font

    validate(package)
    provenance = package["provenance"]
    family = check_family(family or default_windows_family(package))
    font, mapping = font_of(package), mapping_of(package)
    ink = package.get("ink_slots")
    if ink is not None:         # a font with shaded letters names the slots that are the letter itself
        font["glyphs"] = [dict(glyph, slots=bytes(slot if slot in ink else 0 for slot in glyph["slots"])) for glyph in font["glyphs"]]
    height = font["font_height"]
    ascii_count = sum(1 for value in mapping.values() if 32 <= value <= 126)
    private = sum(1 for value in mapping.values() if 0xE000 <= value <= 0xF8FF)
    sha = provenance.get("resource_sha256")
    description = (f"Glyphs {provenance['glyphs']} from {provenance['game']} {provenance['edition']} font "
                   f"{provenance['font_id']}" + (f" (resource SHA-256 {sha})" if sha else "") +
                   ". Monochrome pixel silhouettes; colour slots are not kept. Baseline AUTHORED "
                   "(declared height). Exported by ScummBucket for personal use.")
    data = outline_font(font, mapping, family, ttf=True, description=description)
    report = {"schema": "scummbucket-windows-font/1", "format": "TrueType (.ttf)", "family": family,
              "style": "Regular", "glyphs": len(font["glyphs"]), "characters": len(mapping),
              "ascii_characters": ascii_count, "private_use_characters": private,
              "line_height_px": height, "units_per_em": max(16, height * 64),
              "pixel_exact_sizes_px": [height * n for n in (1, 2, 3, 4)],
              "pixel_exact_sizes_pt_at_100_percent": [height * n * 3 / 4 for n in (1, 2, 3, 4)],
              "colour": "monochrome silhouette (any non-transparent slot is filled)" if ink is None else
              "monochrome silhouette without the letters' dark edge (AUTHORED choice of colour slots)",
              "kerning": "not written (classic SCUMM fonts have none; user kerning applies to BMFont and Create only)",
              "evidence": {"glyph_shapes": provenance["glyphs"], "unicode_mapping": provenance["unicode_mapping"],
                           "baseline": "AUTHORED (declared height)",
                           "rendering_hint": "AUTHORED gasp table: no smoothing"},
              "provenance": provenance, "package_name": package.get("name"),
              "sha256": sha256(data).hexdigest()}
    if not ascii_count:
        report["warning"] = ("No character is mapped to ASCII: every glyph sits in the Unicode private-use area "
                             "(U+E000 + code), so typing on a keyboard will not reach it. Use the suggested ASCII map.")
    return data, report


def export_windows_font(package, output, *, family=None):
    """Write ``output`` (a new ``.ttf``) and ``output.json`` beside it with the report. Never overwrites."""
    from .extraction import _write_new_verified

    output = Path(output)
    if output.suffix.lower() != ".ttf":
        output = output.with_name(output.name + ".ttf")
    sidecar = output.with_name(output.name + ".json")
    if output.exists() or sidecar.exists():
        raise FileExistsError(f"{output.name} or {sidecar.name} already exists")
    data, report = windows_font(package, family=family)
    report = dict(report, file=output.name)
    _write_new_verified(output, data)
    _write_new_verified(sidecar, (json.dumps(report, indent=2) + "\n").encode("utf-8"))
    return report


def export_windows_fonts(archive, output_dir, *, suggest_ascii=True):
    """Every font of a SCUMM game as Windows ``.ttf`` files in a new folder, plus ``manifest.json``."""
    def package(row):
        return package_from_font(archive.font(row), game=archive.game, edition=archive.edition, font_id=row["id"],
                                 resource_sha256=row.get("sha256"), suggest_ascii=suggest_ascii)

    return write_windows_fonts([(row["id"], lambda row=row: package(row)) for row in archive.fonts()], output_dir, {
        "game": archive.game, "edition": archive.edition, "sources": archive.sources,
        "unicode_mapping": "explicit map plus suggested ASCII 32-126" if suggest_ascii
        else "explicit map and reversible private-use defaults"})


def write_windows_fonts(fonts, output_dir, facts):
    """``fonts``: ``[(font id, function that gives its package)]``; ``facts`` go into ``manifest.json``.

    Fonts that fail are listed with their error; the others are still written."""
    from tempfile import TemporaryDirectory
    from .extraction import _write_new_verified

    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError(output_dir)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with TemporaryDirectory(prefix=".fonts-", dir=output_dir.parent) as temporary:
        staged = Path(temporary) / "fonts"
        staged.mkdir()
        for font_id, package in fonts:
            try:
                data, report = windows_font(package())
                name = f"{report['family']}.ttf"
                _write_new_verified(staged / name, data)
                rows.append(dict(report, file=name, font_id=font_id, status="success"))
            except (OSError, ValueError, KeyError) as exc:
                rows.append({"font_id": font_id, "status": "failed", "error": str(exc)})
        manifest = {"schema": "scummbucket-windows-fonts/1", **facts,
                    "install": "Select the .ttf files in Explorer, right-click and choose Install "
                               "(or Install for all users).",
                    "summary": {"success": sum(r["status"] == "success" for r in rows),
                                "failed": sum(r["status"] == "failed" for r in rows)},
                    "fonts": rows}
        _write_new_verified(staged / "manifest.json", (json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
        staged.rename(output_dir)
    return manifest
