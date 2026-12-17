"""Export native SCUMM glyph evidence and optional installable OpenType fonts."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .asset_coverage import font_media
from .font_decode import preview_colors, render_glyph_run
from .game_archive import open_archive

PIXEL_UNITS = 64
GAME_SHORT_NAMES = {"monkey": "MI1", "monkey2": "MI2"}
FAMILY_CHARACTERS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -")


def default_family(game, font_id, *, edited=False):
    """A short family name Windows can list and install side by side, e.g. ``MI2 Font 1``."""
    return f"{GAME_SHORT_NAMES.get(game, game)} Font {font_id}{' Edited' if edited else ''}"[:31].strip()


def check_family(name):
    """Windows (GDI) font family names are at most 31 characters; keep them to plain letters and digits."""
    name = " ".join(str(name).split())
    if not 1 <= len(name) <= 31 or not set(name) <= FAMILY_CHARACTERS:
        raise ValueError("A Windows font name needs 1 to 31 letters, digits, spaces or hyphens")
    return name


def character_mapping(font, supplied=None):
    """Unspecified source codes use reversible Unicode private-use addresses."""
    codes = {glyph["code"] for glyph in font["glyphs"]}
    mapping = {code: 0xE000 + code for code in sorted(codes)}
    if supplied is not None:
        if not isinstance(supplied, dict):
            raise ValueError("Character mapping must be a JSON object")
        for key, char in supplied.items():
            if not isinstance(key, str) or key not in {str(code) for code in codes}:
                raise ValueError(f"Character map references absent source code {key!r}")
            if not isinstance(char, str) or len(char) != 1 or 0xD800 <= ord(char) <= 0xDFFF:
                raise ValueError("Each mapped character must be one Unicode scalar value")
            mapping[int(key)] = ord(char)
    if len(set(mapping.values())) != len(mapping):
        raise ValueError("Two source glyphs map to the same character")
    return mapping


def glyph_runs(glyph):
    """Yield nontransparent horizontal spans without changing pixel boundaries."""
    width, height = glyph["width"], glyph["height"]
    for y in range(height):
        row = glyph["slots"][y * width:(y + 1) * width]
        x = 0
        while x < width:
            if not row[x]:
                x += 1
                continue
            start = x
            while x < width and row[x]:
                x += 1
            yield start, y, x


def glyph_contours(glyph):
    """Trace the boundary of the union of all opaque unit pixel cells."""
    edges = {}
    for start, row, stop in glyph_runs(glyph):
        for x in range(start, stop):
            points = ((x, row), (x + 1, row), (x + 1, row + 1), (x, row + 1))
            for a, b in zip(points, points[1:] + points[:1]):
                if a in edges.get(b, ()):
                    edges[b].remove(a)
                    if not edges[b]:
                        del edges[b]
                else:
                    edges.setdefault(a, set()).add(b)

    def take(a, b):
        edges[a].remove(b)
        if not edges[a]:
            del edges[a]
        return b

    while edges:
        first = min(edges)
        previous, current = first, take(first, min(edges[first]))
        contour = [first]
        while current != first:
            dx, dy = current[0] - previous[0], current[1] - previous[1]
            x, y = current
            candidates = ((x - dy, y + dx), (x + dx, y + dy), (x + dy, y - dx))
            following = next(point for point in candidates if point in edges[current])
            if following != candidates[1]:
                contour.append(current)
            previous, current = current, take(current, following)
        yield contour


def outline_font(font, mapping, name, *, ttf, description=None):
    """An installable TrueType (``ttf``) or CFF OpenType font of the pixel silhouettes.

    The metadata follows what Windows 11 expects of an installable Regular face: Windows name
    records, OS/2 version 4 with the REGULAR style bit and code page bits worked out from the
    character map, and (TrueType) a ``gasp`` table that asks for no smoothing so pixels stay
    square. ``description`` (name ID 10) carries the provenance."""
    try:
        from fontTools.fontBuilder import FontBuilder
        from fontTools.pens.t2CharStringPen import T2CharStringPen
        from fontTools.pens.ttGlyphPen import TTGlyphPen
    except ImportError as exc:
        raise ValueError("Install scummbucket[fontstudio] for TTF/OTF export") from exc

    height = font["font_height"]
    units = max(16, height * PIXEL_UNITS)
    names = {code: f"slot{code:03}" for code in mapping}
    outlines, metrics = {}, {}
    ascent, descent = units, 0
    for glyph in [dict(code=None, width=0, height=0, advance=height,
                       offset_x=0, offset_y=0, slots=b""), *font["glyphs"]]:
        key = names.get(glyph["code"], ".notdef")
        advance = glyph["advance"] * PIXEL_UNITS
        if not 0 <= advance <= 65535:
            raise ValueError(f"Unsupported installable-font advance for {key}: {advance}")
        pen = TTGlyphPen(None) if ttf else T2CharStringPen(advance, None)
        left = None
        for contour in glyph_contours(glyph):
            points = [((x + glyph["offset_x"]) * PIXEL_UNITS,
                       (height - glyph["offset_y"] - y) * PIXEL_UNITS) for x, y in contour]
            if ttf:
                points.reverse()
            pen.moveTo(points[0])
            for point in points[1:]:
                pen.lineTo(point)
            pen.closePath()
            for x, y in points:
                left = x if left is None else min(left, x)
                ascent, descent = max(ascent, y), min(descent, y)
        outlines[key] = pen.glyph() if ttf else pen.getCharString()
        metrics[key] = advance, left if left is not None else 0

    builder = FontBuilder(units, isTTF=ttf)
    font_obj = builder.font
    font_obj["head"].created = font_obj["head"].modified = 2082844800
    font_obj.recalcTimestamp = False
    builder.setupGlyphOrder(list(outlines))
    builder.setupCharacterMap({value: names[code] for code, value in mapping.items()})
    name = check_family(name)
    records = {"familyName": name, "styleName": "Regular", "uniqueFontIdentifier": f"ScummBucket: {name}",
               "fullName": name, "psName": name.replace(" ", "-"), "version": "Version 1.000"}
    if description:
        records["description"] = description
    builder.setupNameTable(records)
    if ttf:
        builder.setupGlyf(outlines)
    else:
        builder.setupCFF(name.replace(" ", "-"), {"FullName": name, "FamilyName": name},
                         outlines, {})
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=ascent, descent=descent)
    builder.setupOS2(version=4, sTypoAscender=ascent, sTypoDescender=descent, sTypoLineGap=0,
                     usWinAscent=ascent, usWinDescent=-descent, achVendID="NONE",
                     fsSelection=0x40 | 0x80)  # REGULAR, USE_TYPO_METRICS
    font_obj["OS/2"].recalcCodePageRanges(font_obj)
    if ttf:
        from fontTools.ttLib import newTable

        gasp = newTable("gasp")
        gasp.version = 1
        gasp.gaspRange = {0xFFFF: 0}  # no grid-fitting or smoothing at any size
        font_obj["gasp"] = gasp
    builder.setupPost()
    output = BytesIO()
    builder.save(output)
    return output.getvalue()


def export_font(source, font_id, output, *, formats=(), supplied_mapping=None, preview_codes=()):
    archive = open_archive(source)
    return export_native_font(archive, font_id, output, formats=formats,
                              supplied_mapping=supplied_mapping, preview_codes=preview_codes)


def find_font(archive, font_id):
    matches = [row for row in archive.fonts() if row["id"] == font_id]
    if len(matches) != 1:
        raise ValueError(f"No unique native font {font_id}")
    row = matches[0]
    return row, archive.font(row)


def export_native_font(archive, font_id, output, *, formats=(), supplied_mapping=None, preview_codes=()):
    row, font = find_font(archive, font_id)
    mapping = character_mapping(font, supplied_mapping)
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".font-", dir=output.parent) as temporary:
        package = Path(temporary) / "package"
        package.mkdir()
        files = {}

        def write(name, data):
            (package / name).write_bytes(data)
            files[name] = sha256(data).hexdigest()

        for name, data, _ in font_media(font, dict(row, source_offset=row["offset"]), True):
            write(name, data)
        family = default_family(archive.game, font_id)
        for fmt in dict.fromkeys(formats):
            if fmt not in {"ttf", "otf"}:
                raise ValueError(f"Unsupported font format {fmt}")
            write(f"font-{font_id:03}.{fmt}", outline_font(font, mapping, family, ttf=fmt == "ttf"))
        origin = None
        if preview_codes:
            shades, _ = preview_colors(font["bits_per_pixel"])
            image, origin = render_glyph_run(
                font, preview_codes, {slot: [shade] * 3 for slot, shade in enumerate(shades)})
            buffer = BytesIO()
            image.save(buffer, "PNG")
            write("preview.png", buffer.getvalue())
        manifest = dict(schema="scummbucket-font-studio/1", game=archive.game,
                        edition=archive.edition, sources=archive.sources, resource=row,
                        unicode_mapping={str(k): f"U+{v:04X}" for k, v in mapping.items()},
                        mapping_scope="Explicit overrides and reversible private use defaults",
                        outline_scope="Monochrome pixel silhouette; native slots retained in PNG atlas",
                        source_top_to_authored_baseline_px=font["font_height"],
                        units_per_pixel=PIXEL_UNITS, preview_codes=list(preview_codes),
                        preview_origin=origin, files=files)
        (package / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        package.rename(output)
    return manifest
