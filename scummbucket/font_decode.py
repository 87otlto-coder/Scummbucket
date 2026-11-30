"""SCUMM v5 CHAR glyph decoding; color slots are preserved, not runtime colors."""
from struct import unpack_from


def decode_font(chunk):
    """Return header metadata and native glyph color slots (zero transparent)."""
    if len(chunk) < 33 or chunk[:4] != b'CHAR' or int.from_bytes(chunk[4:8], 'big') != len(chunk):
        raise ValueError('Expected complete CHAR chunk')
    base = 29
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
                raw_color_map=list(chunk[13:29]), glyphs=glyphs)
