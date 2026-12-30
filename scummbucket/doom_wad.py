"""Read-only reader for Doom WAD files (no Tk and no image library in here).

Written from published format descriptions, not from Doom source code; no code or table is copied from it
(docs/DOOM_WAD.md lists the references and the licence decision). ``decode`` walks every directory entry once and gives each one
a status, so nothing in a file is skipped without a reason:

* ``decoded``: the bytes were read as the stated format;
* ``structure``: a namespace marker or another empty entry, which holds no data;
* ``unsupported``: a known or unknown kind of data this reader does not read;
* ``failed``: the data does not fit the format its place or name says it has.
"""

from collections import Counter, namedtuple
from hashlib import md5, sha256
from pathlib import Path
import re
import struct
from zipfile import BadZipFile, ZipFile

FLAT_SIDE = 64
PALETTE_BYTES = 768
COLORMAP_BYTES = 256
SCREEN = (320, 200)
MAX_SIDE = 4096             # a sanity limit for the picture test, far above anything a Doom engine draws
MAX_WAD_BYTES = 512 * 1024 * 1024

TITLES = {"doom": "Doom", "doom2": "Doom II", "freedoom1": "Freedoom: Phase 1", "freedoom2": "Freedoom: Phase 2"}
# MD5 of whole files. Doom and Doom II: https://doomwiki.org/wiki/DOOM.WAD and /DOOM2.WAD (read 29 December 2026).
# Freedoom: computed from its 0.13.0 release.
KNOWN = {
    "981b03e6d1dc033301aa3095acc437ce": ("doom", "1.1"),
    "792fd1fea023d61210857089a7c1e351": ("doom", "1.2"),
    "54978d12de87f162b9bcc011676cb3c0": ("doom", "1.666"),
    "11e1cd216801ea2657723abc86ecb01f": ("doom", "1.8"),
    "1cd63c5ddff1bf8ce844237f580e9cf3": ("doom", "1.9"),
    "c4fe9fd920207691a9f493668e0a2083": ("doom", "1.9-ultimate"),
    "30e3c2d0350b67bfbf47271970b74b2f": ("doom2", "1.666"),
    "d9153ced9fd5b898b36cc5844e35b520": ("doom2", "1.666-german"),
    "ea74a47a791fdef2e9f2ea8b8a9da13b": ("doom2", "1.7"),
    "d7a07e5d3f4625074312bc299d7ed33f": ("doom2", "1.7a"),
    "c236745bb01d89bbb866c8fed81b6f8c": ("doom2", "1.8"),
    "3cb02349b3df649c86290907eed64e7b": ("doom2", "1.8-french"),
    "25e1459ca71d321525f84628f45ca8cd": ("doom2", "1.9"),
    "b93be13d05148dd01614bc205a03648e": ("freedoom1", "0.13.0"),
    "cd666466759b5e5f63af93c5f0ffd0a1": ("freedoom2", "0.13.0"),
}

LEVEL = re.compile(r"E\dM\d|MAP\d\d")
LEVEL_PARTS = frozenset({"THINGS", "LINEDEFS", "SIDEDEFS", "VERTEXES", "SEGS", "SSECTORS", "NODES", "SECTORS", "REJECT",
                         "BLOCKMAP"})
MARKER = re.compile(r"(?:FF?|SS?|PP?)\d?_(?:START|END)")
NAMESPACES = {"F": "flat", "FF": "flat", "S": "sprite", "SS": "sprite", "P": "patch", "PP": "patch"}
SPRITE_NAME = re.compile(r"(.{4})([A-\]])([0-8])(?:([A-\]])([0-8]))?", re.S)
# Kinds this reader names but does not read, with the reason shown to the user.
DEFERRED = {"pc_speaker": "PC speaker sounds are not read",
            "level": "levels are not read",
            "instruments": "Gravis UltraSound instrument lists are not read; the sounds themselves are not in the WAD", "demo": "recorded demos are not read",
            "text_screen": "the text-mode exit screen is not read"}
EXACT = {"PLAYPAL": "palette", "COLORMAP": "colormap", "TEXTURE1": "wall_textures", "TEXTURE2": "wall_textures",
         "PNAMES": "patch_names", "GENMIDI": "adlib_bank", "DMXGUS": "instruments", "DMXGUSC": "instruments",
         "ENDOOM": "text_screen"}
PREFIXES = (("DS", "sound"), ("DP", "pc_speaker"), ("D_", "music"), ("DEMO", "demo"))

Lump = namedtuple("Lump", "index name offset size kind")
Picture = namedtuple("Picture", "width height left top pixels alpha")       # row by row: palette indices, and 0 or 255
Sound = namedtuple("Sound", "rate samples trailing")
View = namedtuple("View", "frame angle")
Result = namedtuple("Result", "lump status reason value")


class WadError(ValueError):
    """The file, or one piece of data in it, does not fit the format."""


# --- decoders --------------------------------------------------------------------------------------------------------

def decode_palettes(data):
    """PLAYPAL: palettes of 256 RGB colours, 0 to 255 per channel. The first one is normal play."""
    if not data or len(data) % PALETTE_BYTES:
        raise WadError(f"a palette lump must be a multiple of {PALETTE_BYTES} bytes, not {len(data):,}")
    return [data[at:at + PALETTE_BYTES] for at in range(0, len(data), PALETTE_BYTES)]


def decode_colormaps(data):
    """COLORMAP: tables that replace each palette index by another, for light levels and special effects."""
    if not data or len(data) % COLORMAP_BYTES:
        raise WadError(f"a light table lump must be a multiple of {COLORMAP_BYTES} bytes, not {len(data):,}")
    return [data[at:at + COLORMAP_BYTES] for at in range(0, len(data), COLORMAP_BYTES)]


def decode_flat(data):
    if len(data) != FLAT_SIDE * FLAT_SIDE:
        raise WadError(f"a floor or ceiling texture is {FLAT_SIDE * FLAT_SIDE:,} bytes, not {len(data):,}")
    return Picture(FLAT_SIDE, FLAT_SIDE, 0, 0, bytes(data), b"\xff" * len(data))


def decode_picture(data):
    """Doom's column-based picture: a header, one offset per column, then runs of pixels ("posts") down each column."""
    if len(data) < 8:
        raise WadError("too short for a picture header")
    width, height, left, top = struct.unpack_from("<HHhh", data)
    if not (0 < width <= MAX_SIDE and 0 < height <= MAX_SIDE):
        raise WadError(f"picture size {width} × {height} is not plausible")
    first = 8 + 4 * width
    if len(data) < first:
        raise WadError("the column table runs past the end of the data")
    # Filled column by column, then turned into rows.
    pixels, alpha = bytearray(width * height), bytearray(width * height)
    for column, start in enumerate(struct.unpack_from(f"<{width}I", data, 8)):
        at, previous = start, -1
        if at < first:
            raise WadError(f"column {column} starts inside the header")
        while True:
            if at >= len(data):
                raise WadError(f"column {column} has no end marker")
            row = data[at]
            if row == 255:
                break
            if at + 1 >= len(data):
                raise WadError(f"column {column} runs past the end of the data")
            length = data[at + 1]
            if height > 254 and row <= previous:
                raise WadError("tall pictures with relative rows are not supported")
            if at + 4 + length > len(data):
                raise WadError(f"column {column} runs past the end of the data")
            if row + length > height:
                raise WadError(f"column {column} draws below the picture ({row} + {length} > {height})")
            place = column * height + row
            pixels[place:place + length] = data[at + 3:at + 3 + length]
            alpha[place:place + length] = b"\xff" * length
            previous = row
            at += length + 4
    return Picture(width, height, left, top, b"".join(pixels[row::height] for row in range(height)),
                   b"".join(alpha[row::height] for row in range(height)))


def decode_sound(data):
    """A digital sound effect: an 8-byte header, then unsigned 8-bit mono samples at the stored rate."""
    if len(data) < 8:
        raise WadError("too short for a sound header")
    form, rate, count = struct.unpack_from("<HHI", data)
    if form != 3:
        raise WadError(f"sound format {form} is not digital sound (3)")
    if not rate:
        raise WadError("the sample rate is zero")
    if not count:
        raise WadError("the sound has no samples")
    if count > len(data) - 8:
        raise WadError(f"the header promises {count:,} samples but {len(data) - 8:,} are stored")
    return Sound(rate, bytes(data[8:8 + count]), len(data) - 8 - count)


def sprite_views(name):
    """``(four-letter sprite name, [views])`` for a sprite lump. A second view is the same picture, mirrored."""
    match = SPRITE_NAME.fullmatch(name)
    if match is None:
        raise WadError(f"{name} is not a sprite frame name")
    sprite, *parts = match.groups()
    return sprite, [View(ord(frame) - ord("A"), int(angle)) for frame, angle in zip(parts[::2], parts[1::2]) if frame]


# --- the file --------------------------------------------------------------------------------------------------------

def _wad_members(source):
    with ZipFile(source) as package:
        return [info for info in package.infolist() if info.filename.lower().endswith(".wad")]


def find_wad(source):
    """The WAD in what the user picked: ``(file, member or None)``, or None when it holds no WAD.

    More than one WAD is an error that names them, because choosing one silently could open the wrong game."""
    source = Path(source)
    if source.is_dir():
        found = [(path, None) for path in sorted(source.iterdir()) if path.suffix.lower() == ".wad" and path.is_file()]
        names = [path.name for path, _ in found]
    elif source.suffix.lower() == ".wad":
        return source, None
    elif source.suffix.lower() == ".zip":
        try:
            found = [(source, info.filename) for info in _wad_members(source)]
        except BadZipFile:
            return None         # the caller's own ZIP reader reports it
        names = [member for _, member in found]
    else:
        return None
    if len(found) > 1:
        what = "Unpack it and choose" if source.is_file() else "Choose"
        raise WadError(f"{source} holds {len(found)} WAD files ({', '.join(names)}). {what} one .wad file.")
    return found[0] if found else None


def is_wad_input(source):
    """Whether ``find_wad`` applies: a ``.wad``, or a folder or ZIP with a WAD in it."""
    try:
        return find_wad(source) is not None
    except WadError:
        return True


def _read(path, member):
    if member is None:
        if path.stat().st_size > MAX_WAD_BYTES:
            raise WadError(f"{path} is larger than {MAX_WAD_BYTES:,} bytes")
        return path.read_bytes()
    with ZipFile(path) as package:
        if package.getinfo(member).file_size > MAX_WAD_BYTES:
            raise WadError(f"{member} is larger than {MAX_WAD_BYTES:,} bytes")
        return package.read(member)


class Wad:
    """One game WAD: its directory, identity and provenance. The file is only read."""

    def __init__(self, data, label):
        self.data = data
        self.sha256 = sha256(data).hexdigest()
        self.sources = [{"label": label, "size": len(data), "sha256": self.sha256}]
        self.type, self.lumps = self._directory(data, label)
        self.game, self.edition, self.recognised = self._identify(label)

    @classmethod
    def open(cls, source):
        found = find_wad(source)
        if found is None:
            raise WadError(f"No .wad file in {source}")
        path, member = found
        return cls(_read(path, member), str(path) if member is None else f"{path}!{member}")

    @staticmethod
    def _directory(data, label):
        if len(data) < 12 or data[:4] not in (b"IWAD", b"PWAD"):
            raise WadError(f"{label} is not a WAD file")
        count, table = struct.unpack_from("<II", data, 4)
        if table < 12 or table + 16 * count > len(data):
            raise WadError(f"{label} is damaged: its directory of {count:,} entries does not fit in the file")
        lumps, namespace, level = [], None, False
        for index in range(count):
            offset, size, raw = struct.unpack_from("<II8s", data, table + 16 * index)
            name = raw.split(b"\0", 1)[0].decode("latin-1").upper()
            level = LEVEL.fullmatch(name) is not None or level and name in LEVEL_PARTS
            if MARKER.fullmatch(name):
                kind = "marker"
                group, _, edge = name.partition("_")
                if group in NAMESPACES:         # inner markers such as F1_START only divide the outer range
                    namespace = NAMESPACES[group] if edge == "START" else None
            elif level:
                kind = "level"
            elif namespace:
                kind = namespace
            else:
                kind = EXACT.get(name) or next((kind for prefix, kind in PREFIXES if name.startswith(prefix)), "other")
            lumps.append(Lump(index, name, offset, size, kind))
        return data[:4].decode(), lumps

    def _identify(self, label):
        if self.type != "IWAD":
            raise WadError(f"{label} is an add-on WAD (PWAD). Add-ons need their base game and are not supported yet; "
                           "choose the game's own WAD, such as DOOM.WAD or DOOM2.WAD.")
        known = KNOWN.get(md5(self.data).hexdigest())
        if known:
            return *known, True
        names = {lump.name for lump in self.lumps}
        # Other games use the same container; the imp's sprite tells Doom's own from them.
        if not any(lump.kind == "sprite" and lump.name.startswith("TROO") for lump in self.lumps):
            raise WadError(f"{label} is a WAD, but not one of Doom, Doom II or Freedoom")
        number = 2 if "MAP01" in names else 1
        game = f"freedoom{number}" if "FREEDOOM" in names else "doom2" if number == 2 else "doom"
        return game, f"unrecognised-{self.sha256[:8]}", False

    def read(self, lump):
        if lump.offset + lump.size > len(self.data):
            raise WadError("the directory points past the end of the file")
        return self.data[lump.offset:lump.offset + lump.size]

    def only(self, name):
        """The data of a lump by name; as in the game, the last one of that name counts."""
        found = [lump for lump in self.lumps if lump.name == name]
        if not found:
            raise WadError(f"the WAD has no {name}")
        return self.read(found[-1])


def _music(data):
    from .doom_music import decode_music

    return decode_music(data)


def _recipes(data):
    from .doom_textures import decode_recipes

    return decode_recipes(data)


def _patch_names(data):
    from .doom_textures import decode_patch_names

    return decode_patch_names(data)


def _bank(data):
    from .doom_opl import decode_instruments

    return decode_instruments(data)


READERS = {"music": _music, "adlib_bank": _bank, "wall_textures": _recipes, "patch_names": _patch_names, "palette": decode_palettes, "colormap": decode_colormaps, "flat": decode_flat, "patch": decode_picture,
           "sprite": decode_picture, "sound": decode_sound}


def decode(wad):
    """Yield one ``Result`` per directory entry. A picture outside the named ranges is recognised by its structure alone."""
    for lump in wad.lumps:
        if lump.kind == "marker" or not lump.size:
            yield Result(lump, "structure", "no data", None)
            continue
        if lump.kind in DEFERRED:
            yield Result(lump, "unsupported", DEFERRED[lump.kind], None)
            continue
        try:
            data = wad.read(lump)
            if lump.kind == "other":
                try:
                    yield Result(lump._replace(kind="picture"), "decoded", "", decode_picture(data))
                except WadError as exc:
                    yield Result(lump, "unsupported", f"unknown data; not a picture: {exc}", None)
                continue
            yield Result(lump, "decoded", "", READERS[lump.kind](data))
        except WadError as exc:
            yield Result(lump, "failed", str(exc), None)


def textures(wad, results):
    """Assemble every wall texture whose recipe is in ``results``: one ``Result`` of kind ``texture`` each.

    A patch is looked up by name in the whole file and, as in the game, the last one counts."""
    from .doom_textures import assemble, column_runs

    results = list(results)
    names = next((result.value for result in reversed(results) if result.lump.kind == "patch_names" and result.value is not None), None)
    pictures = {result.lump.name: result.value for result in results
                if result.lump.kind in ("patch", "sprite", "picture") and result.value is not None}
    runs = {}

    def runs_of(name):
        if name not in pictures:
            raise WadError(f"its patch {name} is not in this WAD")
        if name not in runs:
            runs[name] = column_runs(pictures[name])
        return runs[name]

    for result in results:
        if result.lump.kind != "wall_textures" or result.value is None:
            continue
        for recipe in result.value:
            lump = result.lump._replace(name=recipe.name, kind="texture")
            try:
                if names is None:
                    raise WadError("the WAD has no readable list of patch names")
                yield Result(lump, "decoded", "", assemble(recipe, names, runs_of))
            except WadError as exc:
                yield Result(lump, "failed", str(exc), None)


def summary(results):
    """Counts and every entry that was not decoded, for reports. ``results`` are the ones ``decode`` gave."""
    counts, problems = Counter(), []
    for result in results:
        counts[result.lump.kind, result.status] += 1
        if result.status in ("unsupported", "failed"):
            problems.append({"index": result.lump.index, "name": result.lump.name, "kind": result.lump.kind,
                             "status": result.status, "reason": result.reason})
    return ([{"kind": kind, "status": status, "count": count} for (kind, status), count in sorted(counts.items())], problems)


def inventory(wad):
    """A JSON-ready report of the whole file. Every entry is decoded to find its status; nothing is written."""
    results = list(decode(wad))
    results += textures(wad, results)
    counts, problems = summary(results)
    return {"schema": "scummbucket-wad-inventory/1", "status": "partial" if any(row["status"] == "failed" for row in problems) else "success",
            "game": wad.game, "title": TITLES[wad.game], "edition": wad.edition, "recognised_edition": wad.recognised,
            "sources": wad.sources, "entries": len(wad.lumps), "counts": counts, "problems": problems}
