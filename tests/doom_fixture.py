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


def operator(flags=0x21, attack=0xF0, sustain=0x0F, waveform=0, scale=0, level=0):
    return bytes([flags, attack, sustain, waveform, scale, level])


def bank(**changes):
    """An AdLib bank of 175 equal instruments: one sine carrier, modulator silent. ``changes``: number -> the 36 bytes of one instrument."""
    voice = operator(level=63) + b"\0" + operator() + b"\0" + struct.pack("<h", 0)
    plain = struct.pack("<HBB", 0, 128, 0) + voice + voice
    rows = [changes.get(f"i{number}", plain) for number in range(175)]
    return b"#OPL_II#" + b"".join(rows) + b"".join(f"Tone {number}".encode().ljust(32, b"\0") for number in range(175))


def program(*, states=None, things=True):
    """A made-up DOS program with tables of Doom's shape. The imp's states are 1 to 13; nothing is taken from a game."""
    names = ["TROO", "BAL1", "PUNG", "LAMP"] + [f"X{number:03}" for number in range(60)]
    rows = [(0, 0, -1, 0)]                                                  # sprite, frame, tics, next state
    rows += [(0, 0, 10, 2), (0, 1, 10, 1)]                                  # 1: stand
    rows += [(0, 0, 3, 4), (0, 0, 3, 5), (0, 1, 4, 3)]                      # 3: walk
    rows += [(0, 4, 8, 7), (0, 3 | 0x8000, 6, 3)]                           # 6: attack, back into the walk
    rows += [(0, 8, 5, 9), (0, 9, -1, 0)]                                   # 8: death, stays
    rows += [(0, 2, 7, 11), (0, 3, 7, 0)]                                   # 10: a sequence that only code would start
    rows += [(3, 0, 4, 13), (3, 1, 4, 12)]                                  # 12: a lamp
    rows += [(2, 0, 1, 14), (2, 0, 1, 15), (2, 1, 1, 16), (2, 1, 4, 17), (2, 2, 4, 14)]    # 14: a weapon: ready, up, down, attack
    if states:
        rows = states(rows)
    rows += [(4 + number % 60, 0, -1, 0) for number in range(320 - len(rows))]
    table = b"".join(struct.pack("<IIiIIii", sprite, frame, tics, 0, follow, 0, 0) for sprite, frame, tics, follow in rows)

    def thing(number, spawn, see=0, death=0, melee=0, missile=0, flags=0):
        fields = [number, spawn, 60, see, 0, 8, 0, 0, 0, 0, melee, missile, death, 0, 0, 8, 1 << 20, 1 << 20, 100, 0, 0, flags, 0]
        return struct.pack("<23i", *fields)

    things = (thing(3001, 1, see=3, death=8, melee=6, missile=6) + thing(34, 12) + b"".join(thing(100 + n, 20 + n) for n in range(60))) if things else b""
    weapons = struct.pack("<6i", 5, 15, 16, 14, 17, 0) * 8
    cycles = b"".join(struct.pack("<i9s9si", *row) for row in ((0, b"NUKAGE3", b"NUKAGE1", 8), (1, b"FALL9", b"FALL1", 8))) + b"\xff" * 26
    return (b"MZ" + b"\x90" * 62 + weapons + b"\xff" * 64 + table + b"\xff" * 64 + things + b"\xff" * 64
            + b"".join(name.encode() + b"\0\xee\xee\xee" for name in names) + b"\0" * 8 + cycles)
