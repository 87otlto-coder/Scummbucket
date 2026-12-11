"""SCUMM v5 CHAR glyph decoding; color slots are preserved, not runtime colors."""
from struct import unpack_from

from .object_images import MAX_PIXELS, encode_png


def decode_font(chunk):
    """Return header metadata and native glyph color slots (zero transparent)."""
    if len(chunk) < 33 or chunk[:4] != b'CHAR' or int.from_bytes(chunk[4:8], 'big') != len(chunk):
        raise ValueError('Expected complete CHAR chunk')
    return decode_glyph_table(chunk, 29)


def decode_v4_font(data):
    """Decode one complete VGA floppy charset file."""
    if len(data) < 25 or int.from_bytes(data[:4], "little") + 15 != len(data):
        raise ValueError("Expected complete v4 LFL charset")
    return decode_glyph_table(data, 21)


def decode_glyph_table(chunk, base):
    bpp, height, count = unpack_from('<BBH', chunk, base)
    end = base + 4 + count * 4
    if bpp not in (1, 2, 4, 8) or not 1 <= count <= 256 or not height or end > len(chunk):
        raise ValueError('Unsupported CHAR header')
    pointers = [unpack_from('<I', chunk, base + 4 + i * 4)[0] for i in range(count)]
    offsets = sorted({base + p for p in pointers if p})
    if any(p < end or p + 4 > len(chunk) for p in offsets):
        raise ValueError('Invalid glyph offset')
    limits = dict(zip(offsets, offsets[1:] + [len(chunk)]))
    glyphs = []
    for code, rel in enumerate(pointers):
        if not rel:
            continue
        pos = base + rel
        w, h, dx, dy = unpack_from('<BBbb', chunk, pos)
        area = w * h
        size = (area * bpp + 7) // 8
        start = pos + 4
        if start + size > limits[pos]:
            raise ValueError(f'Truncated glyph {code}')
        packed = chunk[start:start + size]
        pixels = bytes((packed[i * bpp // 8] >> (8 - bpp - i * bpp % 8)) & ((1 << bpp) - 1)
                       for i in range(area))
        glyphs.append(dict(code=code, width=w, height=h, offset_x=dx, offset_y=dy,
                           advance=w + dx, source_offset=pos, slots=pixels))
    return dict(bits_per_pixel=bpp, font_height=height, declared_slots=count,
                raw_color_map=list(chunk[base - 16:base]), glyphs=glyphs)


def render_glyph_run(font, codes, colors):
    """Render character codes with explicit RGB slot colors and return the pen origin."""
    from PIL import Image

    glyphs = {glyph["code"]: glyph for glyph in font["glyphs"]}
    pen = 0
    left = top = right = 0
    bottom = font["font_height"]
    placed = []
    for code in codes:
        if code not in glyphs:
            raise ValueError(f"Font has no glyph for code {code}")
        glyph = glyphs[code]
        x, y = pen + glyph["offset_x"], glyph["offset_y"]
        width, height = glyph["width"], glyph["height"]
        placed.append((x, y, width, height, glyph["slots"]))
        if width and height:
            left, top = min(left, x), min(top, y)
            right, bottom = max(right, x + width), max(bottom, y + height)
        pen += glyph["advance"]
        left, right = min(left, pen), max(right, pen)
    size = max(1, right - left), max(1, bottom - top)
    if size[0] * size[1] > MAX_PIXELS:
        raise ValueError("Glyph run exceeds pixel limit")
    image = Image.new("RGBA", size)
    rgba = {0: bytes(4)}
    for x, y, width, height, slots in placed:
        if not width or not height:
            continue
        for slot in set(slots).difference(rgba):
            color = colors.get(slot)
            if (not isinstance(color, (list, tuple, bytes)) or len(color) != 3
                    or any(type(channel) is not int or not 0 <= channel <= 255 for channel in color)):
                raise ValueError(f"Font color slot {slot} requires three RGB bytes")
            rgba[slot] = bytes(color) + b"\xff"
        sprite = Image.frombytes("RGBA", (width, height), b"".join(rgba[slot] for slot in slots))
        image.alpha_composite(sprite, (x - left, y - top))
    return image, (-left, -top)


def preview_colors(bits_per_pixel):
    last = (1 << bits_per_pixel) - 1
    shades = [slot * 255 // last for slot in range(last + 1)]
    colors = [bytes(4), *(bytes([shade, shade, shade, 255]) for shade in shades[1:])]
    return shades, colors


def glyph_png(glyph, colors):
    width, height = glyph["width"], glyph["height"]
    if not width or not height:
        return None
    pixels = b"".join(colors[slot] for slot in glyph["slots"])
    return encode_png(width, height, pixels, rgba=True)


def font_atlas(font):
    """Lay out native glyph rectangles with a reversible slot preview palette."""
    glyphs = font["glyphs"]
    cell_width = max((glyph["width"] for glyph in glyphs), default=0) + 2
    cell_height = max((glyph["height"] for glyph in glyphs), default=0) + 2
    columns = min(16, max(1, len(glyphs)))
    rows = max(1, (len(glyphs) + columns - 1) // columns)
    width, height = cell_width * columns, cell_height * rows
    if width * height > MAX_PIXELS:
        raise ValueError("Font atlas exceeds pixel limit")
    shades, colors = preview_colors(font["bits_per_pixel"])
    pixels = bytearray(width * height * 4)
    mapping = []
    for index, glyph in enumerate(glyphs):
        x, y = (index % columns) * cell_width + 1, (index // columns) * cell_height + 1
        w, h = glyph["width"], glyph["height"]
        for line in range(h):
            start = ((y + line) * width + x) * 4
            pixels[start:start + w * 4] = b"".join(colors[slot] for slot in glyph["slots"][line*w:(line+1)*w])
        mapping.append({**{key: value for key, value in glyph.items() if key != "slots"},
                        "atlas_rect": [x, y, w, h]})
    metadata = {key: value for key, value in font.items() if key != "glyphs"}
    metadata.update(schema="scummbucket-font-atlas/1", size=[width, height], glyphs=mapping,
                    transparent_slot=0, preview_slot_shades=shades)
    return encode_png(width, height, pixels, rgba=True), metadata
