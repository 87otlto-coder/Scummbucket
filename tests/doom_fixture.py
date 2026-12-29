"""Tiny made-up WADs for the Doom tests. Nothing here comes from a game."""

import struct

PALETTE = bytes(value for index in range(256) for value in (index, 255 - index, index // 2))


def picture(width, height, columns, left=0, top=0):
    """``columns``: per column a list of ``(row, pixels)`` posts."""
    table, body = [], b""
    for posts in columns:
        table.append(8 + 4 * width + len(body))
        for row, pixels in posts:
            body += bytes([row, len(pixels), 0]) + bytes(pixels) + b"\0"
        body += b"\xff"
    return struct.pack("<HHhh", width, height, left, top) + struct.pack(f"<{width}I", *table) + body


def solid(width, height, index, left=0, top=0):
    # A post holds at most 128 rows, as in the game's own files.
    posts = [(row, [index] * min(128, height - row)) for row in range(0, height, 128)]
    return picture(width, height, [posts] * width, left, top)


def sound(samples=b"\x80\x90\xa0", rate=11025, form=3, count=None):
    return struct.pack("<HHI", form, rate, len(samples) if count is None else count) + samples


def mus(score):
    return b"MUS\x1a" + struct.pack("<HHHHHH", len(score), 16, 1, 0, 0, 0) + bytes(score)


def patch_names(*names):
    return struct.pack("<I", len(names)) + b"".join(name.encode().ljust(8, b"\0") for name in names)


def recipes(*rows):
    """``rows``: ``(name, width, height, [(x, y, patch number), ...])``."""
    bodies = [struct.pack("<8sIhhIh", name.encode(), 0, width, height, 0, len(parts))
              + b"".join(struct.pack("<hhhhh", *part, 1, 0) for part in parts) for name, width, height, parts in rows]
    offsets, at = [], 4 + 4 * len(rows)
    for body in bodies:
        offsets.append(at)
        at += len(body)
    return struct.pack(f"<I{len(rows)}I", len(rows), *offsets) + b"".join(bodies)


def wad(lumps, kind=b"IWAD"):
    body, directory = b"", b""
    for name, data in lumps:
        directory += struct.pack("<II8s", 12 + len(body), len(data), name.encode("latin-1"))
        body += data
    return struct.pack("<4sII", kind, len(lumps), 12 + len(body)) + body + directory


def game(*, level="MAP01", extra=(), sprites=None, titlepic=True):
    """The smallest WAD that has everything the importer reads."""
    sprites = sprites if sprites is not None else [
        *((f"TROO{frame}1", solid(3, 4, 10 + number, left=1, top=4)) for number, frame in enumerate("ABCDE")),
        ("TROOA2A8", picture(3, 2, [[(0, [1, 2])], [(1, [3])], []], left=2, top=2)),
        ("TROOB2B8", solid(3, 2, 7, left=2, top=2)),
        ("TROOI0", solid(2, 2, 8)), ("TROOJ0", solid(2, 1, 9)),
    ]
    return [
        (level, b""), ("THINGS", b"\0" * 10), ("PLAYPAL", PALETTE * 14), ("COLORMAP", bytes(range(256)) * 34),
        *([("TITLEPIC", solid(320, 200, 5))] if titlepic else []), ("STBAR", solid(4, 2, 6)), ("ODD", b"not a picture"),
        ("DSPISTOL", sound()), ("DPPISTOL", b"\0\0\1\0\5"),
        ("D_RUNNIN", mus([0x40, 0, 30, 0x90, 0x80 | 60, 100, 70, 0x80, 60, 70, 0x60])),
        ("S_START", b""), *sprites, ("S_END", b""),
        ("P_START", b""), ("P1_START", b""), ("WALL", solid(4, 4, 20)), ("DOOR", solid(2, 2, 21)), ("P1_END", b""), ("P_END", b""),
        ("F_START", b""), ("F1_START", b""), ("FLOOR", bytes(range(64)) * 64), ("F1_END", b""), ("F_END", b""),
        ("PNAMES", patch_names("WALL", "door", "GONE")),
        ("TEXTURE1", recipes(("BRICK", 4, 4, [(0, 0, 0), (1, 1, 1)]), ("LOST", 4, 4, [(0, 0, 2)]))),
        *extra,
    ]
