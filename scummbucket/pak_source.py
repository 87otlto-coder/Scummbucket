"""Find the classic DOS game files inside a Special Edition KAPL pak and make them importable.

Only the classic data files are touched. The remastered art and audio in the same pak stay parked
(docs/SPECIAL_EDITION_PARKED.md); nothing here reads them or calls the ``special_edition_*`` modules.
The pak is opened read-only, and extracted copies go to ScummBucket's own local-data folder, never
next to the pak.
"""

from datetime import datetime, timezone
import json
from pathlib import Path, PurePosixPath
import re
import shutil

from .kapl_pak import PakError, entry_sha256, extract_entries, file_sha256, iter_entry, local_data_root, read_pak

CLASSIC_PAIR = {"monkey2": ("MONKEY2.000", "MONKEY2.001")}
# Owner-verified on 13 December 2026: these classic files in the Steam MI2 SE monkey2.pak
# (classic/en/) are byte-identical to the owner's original DOS VGA MONKEY2.000/.001.
VERIFIED_CLASSIC = {
    "MONKEY2.000": (11135, "cde7aa8980317e3a750fbb3b49884cdddaf1ff3d4231a0c840b22cceed9033f1"),
    "MONKEY2.001": (9080329, "ad045372e0d49626503bb50fca29a687ec8e01ef75d9b8bca702a366d143819e"),
}
# The owner's MI1 DOS VGA floppy files (project-file copy, hashed 13 December 2026). Used only to
# report whether a pak's classic MI1 files are the same release; nothing imports MI1 from a pak yet.
KNOWN_MI1_FLOPPY = {
    "000.LFL": (8357, "a31b3955c1c8be2ee36efffd97d7641441cd8717db58539ee88566c5b50e442c"),
    "901.LFL": (2264, "0d341d1dfec0399083ef2c274cbb3464e1f1fba16090450f48f9551aabe3a023"),
    "902.LFL": (3335, "2b76090dc87fcae88fa1a850adac84e3314713fda193f6c6312822593e285608"),
    "903.LFL": (2019, "6b5426627b7e7704779ecf40116c66a6563f036776611d4bc5cd033e985c221c"),
    "904.LFL": (4368, "9c90c965b6f110a057cc7524e044984123b3940dcba81c6487abe7388b29a415"),
    "DISK01.LEC": (1099338, "bfa0d618af787a251dc19ef657795adc54a15dd08599082df16c9052a6711b06"),
    "DISK02.LEC": (1114187, "311f4c3c149a667afaaf11797f7a7eff88019690a8d1d0746043ea45ea455515"),
    "DISK03.LEC": (1181719, "200cdd63c19fbbc967c0fffa3d5838127ae38f12fe479adc778c7ae6703b583f"),
    "DISK04.LEC": (1046757, "05be108877a3702a7775ece78d46f4fbd8447b383f77d5599179aa2e1b9d67cb"),
}
PROBE_BYTES = 1 << 16
PAK_NAMES = {"monkey2.pak": "monkey2", "monkey1.pak": "monkey1"}
PROVENANCE = "pak-source.json"
_CLASSIC_NAME = re.compile(r"monkey2\.00[01]", re.I)
_LOOSE_GAME = re.compile(r"(monkey2\.00[01]|disk0\d\.lec|000\.lfl)", re.I)


def classic_entries(pak):
    """Entries under a top-level ``classic`` folder, plus any MONKEY2.000/.001 anywhere."""
    rows = []
    for entry in pak.entries:
        parts = PurePosixPath(entry.name).parts
        in_classic = len(parts) > 1 and parts[0].casefold() == "classic"
        if not (in_classic or _CLASSIC_NAME.fullmatch(parts[-1])):
            continue
        language = parts[1] if in_classic and len(parts) > 2 else None
        rows.append({"entry": entry.name, "file": parts[-1], "language": language, "size": entry.size,
                     "offset": entry.absolute_offset, "data_offset": entry.data_offset,
                     "compressed": bool(entry.compressed)})
    return rows


def _blocks(data, layout):
    """Walk top-level blocks: v5 = 4-byte tag + big-endian size; v4 = little-endian size + 2-byte tag."""
    tags, offset = [], 0
    while offset + (8 if layout == "v5" else 6) <= len(data) and len(tags) < 12:
        if layout == "v5":
            tag, size = data[offset:offset + 4], int.from_bytes(data[offset + 4:offset + 8], "big")
            minimum = 8
        else:
            size, tag = int.from_bytes(data[offset:offset + 4], "little"), data[offset + 4:offset + 6]
            minimum = 6
        if not (tag.isalnum() and tag.upper() == tag and minimum <= size):
            break
        tags.append({"offset": offset, "tag": tag.decode("ascii"), "size": size})
        offset += size
    return tags


def probe_classic(head, size):
    """Describe a classic file from its first bytes: which XOR key and block layout make sense.

    Facts only: the first blocks under each key/layout that parse as plausible SCUMM blocks.
    """
    findings = []
    for key in (0x00, 0x69, 0xFF):
        decoded = bytes(value ^ key for value in head)
        for layout in ("v5", "v4"):
            blocks = _blocks(decoded, layout)
            if blocks and blocks[0]["size"] <= size:
                findings.append({"xor_key": f"0x{key:02X}", "layout": layout, "first_blocks": blocks})
    return {"first_bytes": head[:16].hex(" "), "plausible": findings}


def classic_report(pak, *, hashes=True, probe=True):
    """Classic files, their languages, SHA-256 values and whether they match a known DOS release."""
    entries = pak.by_name()
    rows = classic_entries(pak)
    for row in rows:
        entry = entries[row["entry"]]
        if hashes and not row["compressed"]:
            row["sha256"] = entry_sha256(pak, entry)
        if probe and not row["compressed"]:
            head = b""
            for block in iter_entry(pak, entry):
                head += block
                if len(head) >= PROBE_BYTES:
                    break
            row["probe"] = probe_classic(head[:PROBE_BYTES], row["size"])
        known = VERIFIED_CLASSIC.get(row["file"].upper())
        row["matches_verified_dos_vga"] = (None if known is None or "sha256" not in row
                                           else (row["size"], row["sha256"]) == known)
        floppy = KNOWN_MI1_FLOPPY.get(row["file"].upper())
        if floppy is not None:
            row["matches_owner_mi1_floppy"] = (row["size"], row.get("sha256")) == floppy
    languages = sorted({row["language"] for row in rows if row["language"]})
    return {"pak": str(pak.path), "pak_size": pak.file_size, "entries": len(pak.entries),
            "by_top_level": pak.counts_by_top_level(), "languages": languages, "classic_files": rows}


def find_pak(folder):
    """A known SE pak directly inside ``folder`` (case-insensitive), or None."""
    folder = Path(folder)
    matches = sorted(path for path in folder.iterdir() if path.is_file() and path.name.casefold() in PAK_NAMES)
    if len(matches) > 1:
        raise PakError("PAK_AMBIGUOUS", f"{folder} holds more than one Special Edition pak: "
                                        + ", ".join(path.name for path in matches))
    return matches[0] if matches else None


def pak_input(path):
    """The pak to read for ``path``, or None when the input is not a pak or an SE game folder.

    A folder that already holds loose DOS game files keeps the existing import behaviour.
    """
    path = Path(path)
    if path.is_file():
        return path if path.suffix.casefold() == ".pak" else None
    if path.is_dir():
        if any(_LOOSE_GAME.fullmatch(child.name) for child in path.iterdir()):
            return None
        return find_pak(path)
    return None


def select_pair(pak, language=None):
    """Pick the MONKEY2.000/.001 pair for one language folder. Refuses ambiguity instead of guessing."""
    rows = [row for row in classic_entries(pak) if _CLASSIC_NAME.fullmatch(row["file"])]
    if not rows:
        found = ", ".join(row["entry"] for row in classic_entries(pak)) or "none"
        raise PakError("PAK_NO_MI2_CLASSIC",
                       f"{pak.path.name} holds no MONKEY2.000/.001 classic files (classic files found: {found}). "
                       "Only the Monkey Island 2 classic data is supported from a pak so far.")
    languages = sorted({row["language"] or "" for row in rows})
    if language is None:
        language = "en" if "en" in languages else (languages[0] if len(languages) == 1 else None)
        if language is None:
            raise PakError("PAK_LANGUAGE_AMBIGUOUS",
                           f"{pak.path.name} holds classic files for {', '.join(languages)}; choose one language")
    chosen = {row["file"].upper(): row for row in rows if (row["language"] or "") == language}
    missing = [name for name in CLASSIC_PAIR["monkey2"] if name not in chosen]
    if missing:
        raise PakError("PAK_PAIR_INCOMPLETE", f"Language {language!r} lacks {', '.join(missing)} "
                                              f"(languages found: {', '.join(languages)})")
    if len([row for row in rows if (row["language"] or "") == language]) != 2:
        raise PakError("PAK_PAIR_AMBIGUOUS", f"Language {language!r} holds more than one MONKEY2.000/.001 pair")
    return language, [chosen[name] for name in CLASSIC_PAIR["monkey2"]]


def _stamp(path):
    stat = Path(path).stat()
    return stat.st_size, stat.st_mtime_ns


def extract_classic(pak, output, *, language=None, files=None):
    """Write the chosen MI2 classic files, under their DOS names, into a new folder ``output``."""
    language, pair = select_pair(pak, language)
    if files:
        wanted = {name.upper() for name in files}
        unknown = wanted - {row["file"].upper() for row in pair}
        if unknown:
            raise PakError("PAK_UNKNOWN_FILE", f"Not a classic file in this pak: {', '.join(sorted(unknown))}")
        pair = [row for row in pair if row["file"].upper() in wanted]
    entries = pak.by_name()
    before = _stamp(pak.path)
    records = extract_entries(pak, [entries[row["entry"]] for row in pair], output, flatten=True)
    if _stamp(pak.path) != before:
        raise PakError("PAK_CHANGED", f"{pak.path} changed while it was being read; discard {output}")
    for record in records:
        record["file"] = record["file"].upper()
        old = Path(output) / PurePosixPath(record["entry"]).name
        if old.name != record["file"]:
            old.rename(old.with_name(record["file"]))
        known = VERIFIED_CLASSIC.get(record["file"])
        record["matches_verified_dos_vga"] = known == (record["size"], record["sha256"])
    return language, records


def provenance(pak, language, records):
    return {"schema": "scummbucket-pak-source/1", "pak": str(pak.path), "pak_size": pak.file_size,
            "pak_format": "KAPL 1.0", "language": language, "files": records,
            "extracted_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "note": "Classic DOS data files only; Special Edition media is parked and was not read."}


def resolve_source(path, cache_root=None, *, language=None):
    """Return ``(game_source, provenance)``. Non-pak inputs come back unchanged with ``None``.

    For a pak (or a Steam game folder holding one), the MI2 classic files are extracted once into
    ``<cache_root>/monkey2-<language>-<hash>`` and reused after their hashes are checked again.
    """
    pak_path = pak_input(path)
    if pak_path is None:
        return Path(path), None
    pak = read_pak(pak_path)
    language, pair = select_pair(pak, language)
    entries = pak.by_name()
    digests = {row["file"].upper(): entry_sha256(pak, entries[row["entry"]]) for row in pair}
    cache_root = Path(cache_root) if cache_root is not None else local_data_root() / "pak-classic"
    target = cache_root / f"monkey2-{language or 'root'}-{digests['MONKEY2.001'][:16]}"
    record = target / PROVENANCE
    if target.exists():
        for name, digest in digests.items():
            if not (target / name).is_file() or file_sha256(target / name) != digest:
                raise PakError("PAK_CACHE_MISMATCH",
                               f"{target} does not hold the expected {name}. It was left untouched; "
                               "remove it yourself if it is not needed, then import again.")
        saved = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
        return target, dict(saved, reused=True, cache_folder=str(target))
    cache_root.mkdir(parents=True, exist_ok=True)
    staging = cache_root / f".{target.name}.new"
    if staging.exists():
        shutil.rmtree(staging)
    language, records = extract_classic(pak, staging, language=language)
    for row in records:
        if digests[row["file"]] != row["sha256"]:
            shutil.rmtree(staging, ignore_errors=True)
            raise PakError("PAK_CHANGED", f"{row['entry']} read differently twice; nothing was cached")
    document = provenance(pak, language, records)
    (staging / PROVENANCE).write_text(json.dumps(document, indent=2), encoding="utf-8")
    try:
        staging.rename(target)
    except OSError:
        shutil.rmtree(staging, ignore_errors=True)
        if not target.exists():
            raise
    return target, dict(document, reused=False, cache_folder=str(target))
