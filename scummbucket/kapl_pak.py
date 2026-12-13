"""Read-only reader for the KAPL ``.pak`` archives that ship with the Steam Special Editions.

Written from the observed file format only (the owner's directory dump of monkey2.pak, 13 December
2026; see docs/research/KAPL_PAK_FORMAT_20261213.md for the evidence and what is still unconfirmed).
No engine or third-party source code was consulted or copied.

Layout as read here (all integers little-endian):

* Header, 40 bytes: magic ``KAPL``, version (float32, 1.0), then eight uint32 fields:
  index start, entry table start, name table start, data start, index size, entry table size,
  name table size, data size.
* Entry table: ``entry table size / 20`` entries of five uint32 values:
  data offset (relative to data start), name offset (relative to the name table start), size,
  size repeated, compressed flag.
* Name table: null-terminated names. Not necessarily in entry order: monkey2.pak's entry 0 names
  offset 21507. Each entry's name is read at its recorded offset.
* The index region is not interpreted; only its bounds are checked.

Nothing here writes to the pak. Every field is checked against the others and against the file
size, so a pak that does not follow this layout is refused rather than read wrongly.
"""

from dataclasses import asdict, dataclass
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import struct

MAGIC = b"KAPL"
VERSION = 1.0
HEADER = struct.Struct("<4sf8I")
ENTRY = struct.Struct("<5I")
CHUNK = 1 << 20
MAX_ENTRIES = 200_000
_DRIVE = re.compile(r"^[A-Za-z]:")


class PakError(ValueError):
    """The pak cannot be read, or the requested extraction is refused. ``code`` names the reason."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PakEntry:
    index: int
    name: str
    data_offset: int      # relative to the data start, as stored
    name_offset: int      # relative to the name table start, as stored
    size: int
    size_dup: int
    compressed: int
    absolute_offset: int  # data start + data offset: the byte position in the pak

    @property
    def top_level(self):
        return self.name.split("/", 1)[0] if "/" in self.name else ""

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class PakHeader:
    version: float
    index_start: int
    entries_start: int
    names_start: int
    data_start: int
    index_size: int
    entries_size: int
    names_size: int
    data_size: int


@dataclass
class Pak:
    path: Path
    file_size: int
    header: PakHeader
    entries: list

    def by_name(self):
        return {entry.name: entry for entry in self.entries}

    def counts_by_top_level(self):
        counts = {}
        for entry in self.entries:
            key = entry.top_level or "(root)"
            counts[key] = counts.get(key, 0) + 1
        return dict(sorted(counts.items()))


def _check_region(label, start, size, file_size):
    if start < HEADER.size or start + size > file_size:
        raise PakError("PAK_REGION_OUT_OF_BOUNDS",
                       f"The {label} ({start}..{start + size}) lies outside the file (size {file_size})")


def read_pak(path):
    """Read and validate a KAPL pak's header and directory. Opens the file read-only."""
    path = Path(path)
    file_size = path.stat().st_size
    with open(path, "rb") as handle:
        raw = handle.read(HEADER.size)
        if len(raw) < HEADER.size:
            raise PakError("PAK_TRUNCATED", f"{path} is too small to be a KAPL pak ({len(raw)} bytes)")
        magic, version, *fields = HEADER.unpack(raw)
        if magic != MAGIC:
            raise PakError("PAK_MAGIC", f"{path} does not start with KAPL (found {magic!r})")
        if version != VERSION:
            raise PakError("PAK_VERSION", f"{path} has KAPL version {version}; only {VERSION} is supported")
        header = PakHeader(version, *fields)
        regions = [("index", header.index_start, header.index_size),
                   ("entry table", header.entries_start, header.entries_size),
                   ("name table", header.names_start, header.names_size),
                   ("data area", header.data_start, header.data_size)]
        for label, start, size in regions:
            _check_region(label, start, size, file_size)
        ordered = sorted((start, start + size, label) for label, start, size in regions if size)
        for (_, end, first), (start, _, second) in zip(ordered, ordered[1:]):
            if start < end:
                raise PakError("PAK_REGION_OVERLAP", f"The {first} overlaps the {second}")
        if header.entries_size % ENTRY.size:
            raise PakError("PAK_ENTRY_TABLE", f"Entry table size {header.entries_size} is not a multiple of "
                                              f"{ENTRY.size}")
        count = header.entries_size // ENTRY.size
        if count > MAX_ENTRIES:
            raise PakError("PAK_ENTRY_LIMIT", f"Entry table claims {count} entries (limit {MAX_ENTRIES})")
        handle.seek(header.entries_start)
        table = handle.read(header.entries_size)
        handle.seek(header.names_start)
        names = handle.read(header.names_size)
    if len(table) != header.entries_size or len(names) != header.names_size:
        raise PakError("PAK_TRUNCATED", f"{path} ended inside its directory")

    # Every name in the name table starts at offset 0 or right after a null. Names are not stored
    # in entry order (monkey2.pak), so each entry's name is looked up by its offset, and the
    # entries must use every name start exactly once.
    starts, cursor, limit = [], 0, len(names.rstrip(b"\0"))
    while cursor < limit:
        end = names.find(b"\0", cursor)
        if end < 0:
            raise PakError("PAK_NAMES", f"The name at {cursor} is not null-terminated inside the name table")
        starts.append(cursor)
        cursor = end + 1
    if len(starts) != count:
        raise PakError("PAK_NAMES", f"The name table holds {len(starts)} names for {count} entries")
    valid_starts, used = set(starts), {}
    entries, seen = [], {}
    for index, values in enumerate(ENTRY.iter_unpack(table)):
        data_offset, name_offset, size, size_dup, compressed = values
        if name_offset not in valid_starts:
            raise PakError("PAK_NAME_OFFSET", f"Entry {index} names offset {name_offset}, which is not the start "
                                              "of a name in the name table")
        if name_offset in used:
            raise PakError("PAK_NAME_OFFSET", f"Entries {used[name_offset]} and {index} share the name at "
                                              f"offset {name_offset}")
        used[name_offset] = index
        try:
            name = names[name_offset:names.index(b"\0", name_offset)].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise PakError("PAK_NAMES", f"Name {index} is not valid UTF-8: {exc}") from None
        if not name:
            raise PakError("PAK_NAMES", f"Entry {index} has an empty name")
        if name in seen:
            raise PakError("PAK_DUPLICATE_NAME", f"{name!r} appears twice (entries {seen[name]} and {index})")
        seen[name] = index
        if compressed not in (0, 1):
            raise PakError("PAK_COMPRESSED_FLAG", f"{name!r} has compressed flag {compressed}; expected 0 or 1")
        if not compressed and size != size_dup:
            raise PakError("PAK_SIZE_MISMATCH", f"{name!r} records sizes {size} and {size_dup}")
        if data_offset + max(size, size_dup) > header.data_size:
            raise PakError("PAK_ENTRY_OUT_OF_BOUNDS",
                           f"{name!r} ({data_offset}+{max(size, size_dup)}) runs past the data area "
                           f"({header.data_size} bytes)")
        entries.append(PakEntry(index, name, data_offset, name_offset, size, size_dup, compressed,
                                header.data_start + data_offset))

    spans = sorted((entry.data_offset, entry.data_offset + entry.size, entry.name)
                   for entry in entries if entry.size)
    for (_, end, first), (start, _, second) in zip(spans, spans[1:]):
        if start < end:
            raise PakError("PAK_ENTRY_OVERLAP", f"{first!r} overlaps {second!r} in the data area")
    return Pak(path, file_size, header, entries)


def safe_relative_path(name):
    """Return the entry name as a relative path, or refuse a name that could leave the output folder."""
    if "\\" in name or ":" in name or _DRIVE.match(name) or name.startswith("/"):
        raise PakError("PAK_UNSAFE_NAME", f"Refusing {name!r}: absolute path, drive letter or backslash")
    parts = PurePosixPath(name).parts
    if not parts or any(part in ("", ".", "..") for part in name.split("/")):
        raise PakError("PAK_UNSAFE_NAME", f"Refusing {name!r}: empty, '.' or '..' path component")
    return Path(*parts)


def iter_entry(pak, entry):
    """Yield an uncompressed entry's bytes in chunks. Refuses compressed entries."""
    if entry.compressed:
        raise PakError("PAK_COMPRESSED",
                       f"{entry.name!r} is stored compressed. ScummBucket does not know this compression and "
                       "will not guess; nothing was extracted.")
    remaining = entry.size
    with open(pak.path, "rb") as handle:
        handle.seek(entry.absolute_offset)
        while remaining:
            block = handle.read(min(CHUNK, remaining))
            if not block:
                raise PakError("PAK_TRUNCATED", f"{pak.path} ended inside {entry.name!r}")
            remaining -= len(block)
            yield block


def entry_sha256(pak, entry):
    digest = sha256()
    for block in iter_entry(pak, entry):
        digest.update(block)
    return digest.hexdigest()


def read_entry(pak, entry):
    return b"".join(iter_entry(pak, entry))


def file_sha256(path):
    digest = sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def extract_entries(pak, entries, output, *, flatten=False):
    """Extract entries into ``output``, which must not exist yet. Returns one record per file.

    Everything is written to a staging folder beside ``output`` and renamed into place only when every
    entry succeeded and its hash was re-read from disk, so a refusal leaves no partial output.
    """
    output = Path(output)
    if output.exists():
        raise PakError("OUTPUT_EXISTS", f"{output} already exists; choose a new folder")
    entries = list(entries)
    targets = {}
    for entry in entries:
        relative = Path(PurePosixPath(entry.name).name) if flatten else safe_relative_path(entry.name)
        if flatten:
            safe_relative_path(entry.name)
        key = str(relative).casefold()
        if key in targets:
            raise PakError("PAK_NAME_COLLISION", f"{entry.name!r} and {targets[key].name!r} would be written to "
                                                 "the same file")
        if entry.compressed:
            list(iter_entry(pak, entry))  # raises the compressed refusal before anything is written
        targets[key] = entry
    output.parent.mkdir(parents=True, exist_ok=True)
    staging = output.parent / f".{output.name}.partial-{secrets.token_hex(6)}"
    staging.mkdir()  # plain mkdir: inherits the parent's permissions (see workbench_import.staging_directory)
    try:
        records = []
        for entry in entries:
            relative = Path(PurePosixPath(entry.name).name) if flatten else safe_relative_path(entry.name)
            target = staging / relative
            if not target.resolve().is_relative_to(staging.resolve()):
                raise PakError("PAK_UNSAFE_NAME", f"Refusing {entry.name!r}: it resolves outside the output")
            target.parent.mkdir(parents=True, exist_ok=True)
            digest = sha256()
            with open(target, "xb") as handle:
                for block in iter_entry(pak, entry):
                    digest.update(block)
                    handle.write(block)
            if file_sha256(target) != digest.hexdigest():
                raise PakError("PAK_WRITE_VERIFY", f"{target} differs from the bytes read from the pak")
            records.append({"entry": entry.name, "file": relative.as_posix(), "offset": entry.absolute_offset,
                            "data_offset": entry.data_offset, "size": entry.size,
                            "sha256": digest.hexdigest()})
        staging.rename(output)
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    return records


def write_pak(path, files, *, compressed=(), name_order=None):
    """Build a KAPL pak in the layout read above. Used by tests to make small synthetic paks.

    ``name_order`` lists entry indexes in the order their names are stored (default: entry order).
    """
    order = list(range(len(files))) if name_order is None else list(name_order)
    positions, names = {}, b""
    for position in order:
        positions[position] = len(names)
        names += files[position][0].encode("utf-8") + b"\0"
    index = b"\0" * 8
    entries_size = ENTRY.size * len(files)
    index_start = HEADER.size
    entries_start = index_start + len(index)
    names_start = entries_start + entries_size
    data_start = names_start + len(names)
    table, data = [], b""
    for position, (name, payload) in enumerate(files):
        table.append(ENTRY.pack(len(data), positions[position], len(payload), len(payload),
                                int(name in compressed)))
        data += payload
    header = HEADER.pack(MAGIC, VERSION, index_start, entries_start, names_start, data_start,
                         len(index), entries_size, len(names), len(data))
    Path(path).write_bytes(header + index + b"".join(table) + names + data)
    return Path(path)


def local_data_root():
    """ScummBucket's local-data folder: %LOCALAPPDATA%\\ScummBucket (home folder elsewhere)."""
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ScummBucket"
