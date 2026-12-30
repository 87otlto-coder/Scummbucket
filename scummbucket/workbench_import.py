"""Build a private Workbench catalogue from user-selected original game files."""

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import struct

from .archive_v4 import MEMBER, V4Archive
from .asset_catalogue import build_catalogue
from .asset_coverage import make_media_manifest, requested_exports, sweep
from .asset_media import pack_media_manifests, validate_media
from .audio_media import export_audio_manifest
from .costume_batch import export_costumes
from .doom_import import VERSION as DOOM_VERSION, build_library, open_game
from .doom_wad import TITLES as DOOM_TITLES, Wad, is_wad_input
from .game_archive import open_archive
from .music import parse_sbl, pcm_wave, sound_rendition_chunks
from .room_delivery import export_rooms

# /6: MI1 sounds whose strict parse fails (sound 110) are catalogued by the bounded-prefix
# recovery, recorded on each rendition and in coverage.sound_recoveries.
# /7: room objects record solid covers and placeholders for both games (typical kit view).
IMPORT_SCHEMA = "scummbucket-game-import/7"
MI2_MEMBER = re.compile(r"MONKEY2\.00[01]", re.I)


def source_path(path):
    path = Path(path).resolve(strict=True)
    if path.is_dir() or path.suffix.casefold() in (".zip", ".pak", ".wad"):
        return path
    if path.is_file() and (MEMBER.fullmatch(path.name) or MI2_MEMBER.fullmatch(path.name)):
        return path.parent
    raise ValueError("Choose a game folder, a DOS game resource file, a ZIP containing the DOS files, "
                     "a Special Edition .pak or a Doom .wad")


class OutdatedImport(ValueError):
    """A game-file import made by an earlier Workbench; rebuild it from its recorded source."""

    def __init__(self, source):
        super().__init__(f"Import was made by an earlier Workbench version; rebuild it from {source}")
        self.source = source


def import_receipt(catalogue_path):
    catalogue_path = Path(catalogue_path)
    receipt = json.loads(catalogue_path.with_name("game-import.json").read_bytes())
    schema = receipt.get("schema")
    if schema != IMPORT_SCHEMA:
        if (isinstance(schema, str) and schema.startswith("scummbucket-game-import/")
                and isinstance(receipt.get("source"), str)):
            raise OutdatedImport(receipt["source"])
        raise ValueError("Expected a Workbench game-file import receipt")
    payload = catalogue_path.read_bytes()
    if sha256(payload).hexdigest() != receipt.get("catalogue_sha256"):
        raise ValueError("Imported catalogue differs from the recorded import")
    if receipt.get("doom_version") != DOOM_VERSION and json.loads(payload).get("game") in DOOM_TITLES and isinstance(receipt.get("source"), str):
        raise OutdatedImport(receipt["source"])
    return receipt


def checked_archive(source):
    if is_wad_input(source):
        return open_game(source)
    archive = open_archive(source)
    if not isinstance(archive, V4Archive) and archive.report["status"] != "success":
        diagnostics = archive.report["diagnostics"]
        messages = "; ".join(row["message"] for row in diagnostics[:4])
        raise ValueError(messages or "The selected files do not form a supported DOS VGA game")
    return archive


def native_samples(catalogue, inspection, workspace):
    report, data = inspection
    entries = {row["id"]: row for row in report["directory_links"]["entries"]
               if row["directory"] == "DSOU" and row["status"] == "linked"}
    samples, issues = [], []
    for asset in catalogue["assets"]:
        metadata = asset["metadata"]
        if asset["kind"] != "sound" or not any(row["tag"] == "SBL " for row in metadata.get("renditions", [])):
            continue
        sound = metadata["id"]
        try:
            entry = entries[sound]
            start = entry["source_offset"]
            _, children = sound_rendition_chunks(data, start, start + entry["byte_length"])
            intervals = [(first, last) for tag, first, last in children if tag == b"SBL "]
            if len(intervals) != 1:
                raise ValueError("Expected one native Sound Blaster rendition")
            info, pcm = parse_sbl(data, *intervals[0])
            path = workspace / f"native-sample-{sound}.wav"
            path.write_bytes(pcm_wave(pcm, info["sample_rate"]))
            samples.append((sound, path))
        except (KeyError, ValueError, struct.error) as exc:
            issues.append({"sound": sound, "reason": str(exc)})
    if not samples:
        return None, issues
    output = workspace / "audio"
    rendered = export_audio_manifest(catalogue, [], output, sampled=samples, inspection=inspection)
    return output / rendered["media_manifest"], issues


@contextmanager
def staging_directory(parent, prefix):
    """A scratch folder that is later renamed into the shared library cache.

    tempfile.mkdtemp creates folders with mode 0o700, which Python 3.13+ on Windows turns
    into a protected ACL that only the folder's owner (plus SYSTEM and elevated
    Administrators) can open. A rename keeps that ACL, so a library built by one Windows
    identity (an elevated or sandboxed process) became unreadable to the person's normal
    Workbench. A plain mkdir inherits the cache folder's own permissions instead.
    """
    folder = Path(parent) / f"{prefix}{secrets.token_hex(8)}"
    folder.mkdir()
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


# Fallback folders tried when an earlier library for the same source cannot be opened.
LIBRARY_SLOTS = 8


def library_folder(cache, key):
    """Pick the cache folder for an import, skipping folders this user cannot open.

    Returns the folder and the list of inaccessible folders that were passed over. Those
    folders are left untouched: they may belong to another Windows account.
    """
    locked = []
    for index in range(LIBRARY_SLOTS):
        target = cache / (key if index == 0 else f"{key}-{index}")
        if not target.exists():
            return target, locked
        try:
            os.listdir(target)
            if (target / "game-import.json").exists():
                (target / "game-import.json").read_bytes()
        except PermissionError:
            locked.append(str(target))
            continue
        return target, locked
    raise PermissionError(
        f"Windows denies access to every local import folder for these game files: {', '.join(locked)}. "
        "They were probably created by another Windows account or an elevated program. "
        "Remove them as that account or an administrator, then import again.")


class Step(str):
    """A progress message that also carries how far the import is (0.0-1.0).

    It is still a plain string, so callers that only show text keep working.
    """

    def __new__(cls, text, fraction):
        step = super().__new__(cls, text)
        step.fraction = max(0.0, min(1.0, fraction))
        return step


def import_mi2(source, archive, workspace, library, costume_manifest, report=lambda text, fraction: None):
    inspection = archive.report, archive.data
    rooms, objects, fonts = (workspace / kind for kind in ("rooms", "objects", "fonts"))
    report("Decoding MI2 rooms, objects and fonts…", 0.31)
    coverage = sweep(source, rooms, object_images=objects, room_masks=True, font_images=fonts,
                     individual_glyphs=True, inspection=inspection, analyze_costumes=False)
    report("Cataloguing decoded MI2 assets…", 0.64)
    catalogue = build_catalogue(coverage)
    catalogue["edition"] = archive.edition
    exports = list(requested_exports(coverage, rooms, objects, fonts, True))
    graphics = make_media_manifest(exports, workspace / "graphics.json")
    graphics["sources"] = archive.sources
    manifest = json.loads(costume_manifest.read_bytes())
    manifests = [(graphics, workspace), (manifest, costume_manifest.parent)]
    report("Rendering MI2 sound samples…", 0.66)
    samples, failures = native_samples(catalogue, inspection, workspace)
    if samples:
        manifests.append((json.loads(samples.read_bytes()), samples.parent))
    catalogue["coverage"]["import_media_failures"] = [
        {"key": key, "role": row.get("role") if row else None,
         "reason": row.get("reason") if row else "Asset decoder did not produce this image"}
        for key, _, row in exports if row is None or row["status"] != "verified"
    ] + failures
    report("Packing MI2 media…", 0.68)
    packed = pack_media_manifests(catalogue, manifests, library)
    if packed["status"] != "success":
        failures = [row for row in packed["media"] if row["status"] == "failed"]
        raise ValueError(f"Media packing failed: {failures[0]}")
    return graphics["failed_exports"] + len(failures)


def import_wad(source, wad, library, pak_notes, report):
    """Fill the new folder ``library`` from a Doom WAD, with the same receipt and coverage files as the SCUMM imports."""
    failed = build_library(wad, library, lambda done, total: report(
        f"Decoding pictures, sprites and sounds… {done:,} of {total:,} entries", 0.02 + 0.68 * done / max(1, total)))
    report("Validating the source provenance and media hashes…", 0.70)
    if checked_archive(source).sources != wad.sources:
        raise ValueError("Game files changed during import. Run the import again with a stable source.")
    path = library / "catalogue.json"
    catalogue = json.loads(path.read_bytes())
    validation = validate_media(catalogue, library)
    if not validation["references"]:
        raise ValueError("The selected WAD has no picture or sound that can be read")
    (library / "import-coverage.json").write_text(json.dumps(catalogue["coverage"], indent=2), encoding="utf-8")
    (library / "game-import.json").write_text(json.dumps({
        "schema": IMPORT_SCHEMA, "source": str(source), "catalogue_sha256": sha256(path.read_bytes()).hexdigest(),
        "asset_count": len(catalogue["assets"]), **validation, "decode_failures": len(failed), "doom_version": DOOM_VERSION,
        "sprite_animations": catalogue["coverage"]["sprite_animations"],
        "unavailable_costume_selections": 0, **pak_notes}, indent=2), encoding="utf-8")


def publish_library(library, target, final, notes, pak_notes, report):
    """Move a finished library into the cache, or use the one another import put there meanwhile."""
    report("Saving the local import…", 0.97)
    receipt = import_receipt(library / "catalogue.json")
    try:
        library.rename(target)
    except FileExistsError:
        cached = import_receipt(final)
        validate_media(json.loads(final.read_bytes()), target)
        return final, dict(cached, reused=True, **notes, **pak_notes)
    return final, dict(receipt, reused=False, **notes)


def build_import(path, cache, progress=lambda message: None, pak_cache=None):
    """Import original game files. A Special Edition pak (or the Steam folder holding it) is first
    reduced to its classic DOS files, copied once into ``pak_cache`` (default: beside ``cache``)."""
    source = source_path(path)
    cache = Path(cache).resolve()
    if source.is_dir() and cache.is_relative_to(source):
        raise ValueError("Choose a cache outside the original game folder")
    if any((folder / ".git").exists() for folder in (cache, *cache.parents)):
        raise ValueError("Game-derived libraries need a local cache outside Git worktrees")

    def report(text, fraction):
        progress(Step(text, fraction))

    from .pak_source import pak_input, resolve_source

    pak = None
    if pak_input(source) is not None:
        report("Reading the classic game files from the Special Edition pak…", 0.0)
        source, pak = resolve_source(source, Path(pak_cache) if pak_cache else cache.parent / "pak-classic")
        if not all(row.get("matches_verified_dos_vga") for row in pak.get("files", [])):
            report("The pak's classic files differ from the verified DOS VGA files; this release is untested.", 0.0)
    pak_notes = {"pak_source": pak} if pak else {}

    report("Checking original game files…", 0.0)
    archive = checked_archive(source)
    version = [DOOM_VERSION] if isinstance(archive, Wad) else []
    key = sha256(json.dumps([IMPORT_SCHEMA, str(source), archive.sources, *version], sort_keys=True).encode()).hexdigest()
    target, locked = library_folder(cache, key)
    notes = {"inaccessible_cache_folders": locked} if locked else {}
    if locked:
        report(f"Skipping {len(locked)} earlier import folder(s) this Windows account cannot open: "
               f"{', '.join(locked)}", 0.0)
    final = target / "catalogue.json"
    if target.exists():
        report("Checking the existing local import…", 0.5)
        receipt = import_receipt(final)
        catalogue = json.loads(final.read_bytes())
        if catalogue["sources"] != archive.sources:
            raise ValueError("Cached library provenance differs from the selected game files")
        validate_media(catalogue, target)
        report("Using the existing local import.", 1.0)
        return final, dict(receipt, reused=True, **notes, **pak_notes)

    cache.mkdir(parents=True, exist_ok=True)
    with staging_directory(cache, ".import-") as workspace:
        library = workspace / "library"
        if isinstance(archive, Wad):
            import_wad(source, archive, library, pak_notes, report)
            return publish_library(library, target, final, notes, pak_notes, report)
        costume_dir = workspace / "costume-build"
        report("Decoding costume animations…", 0.02)
        # The preview palette follows the package pipeline's existing defaults for these editions.
        palette_room = 7 if 7 in archive.rooms else min(archive.rooms, default=None)
        if palette_room is None:
            raise ValueError("No rooms found for the costume preview palette")
        costumes = export_costumes(source, costume_dir, palette_room=palette_room, progress=lambda done, total: report(
            f"Decoding costume animations… {done} of {total} costumes", 0.02 + 0.28 * done / max(1, total)))
        costume_manifest = costume_dir / costumes["media_manifest"]

        report("Decoding rooms, objects and fonts and cataloguing sounds…", 0.30)
        if isinstance(archive, V4Archive):
            result = export_rooms(source, library, include_fonts=True, include_objects=True,
                                  include_sounds=True, costume_manifest=costume_manifest,
                                  progress=lambda done, total: report(
                                      f"Decoding rooms and objects… {done} of {total} rooms", 0.30 + 0.40 * done / max(1, total)))
            failures = len(result["failures"])
        else:
            failures = import_mi2(source, archive, workspace, library, costume_manifest, report)

        path = library / "catalogue.json"
        catalogue = json.loads(path.read_bytes())
        report("Validating the source provenance and media hashes…", 0.70)
        if catalogue["sources"] != archive.sources or checked_archive(source).sources != archive.sources:
            raise ValueError("Game files changed during import. Run the import again with a stable source.")
        validation = validate_media(catalogue, library)
        if not any(ref["role"] == "room_layer" for asset in catalogue["assets"] for ref in asset.get("media", [])):
            raise ValueError("The selected archive did not yield a usable room background")
        failed_costumes = [row for row in costumes["selections"] if row["status"] == "failed"]
        receipt = {
            "schema": IMPORT_SCHEMA, "source": str(source),
            "catalogue_sha256": sha256(path.read_bytes()).hexdigest(),
            "asset_count": len(catalogue["assets"]), **validation,
            "decode_failures": failures, "unavailable_costume_selections": len(failed_costumes),
            **pak_notes,
        }
        motion = {}
        for row in costumes["selections"]:
            if row["status"] == "playable":
                role = f"scene_costume_{row['animation']}_{row['facing']}"
                motion.setdefault(f"costume:{row['costume']}", {})[role] = row["motion"]
        report("Decoding room object names, positions and actions…", 0.73)
        from .room_objects import FILENAME as ROOM_OBJECTS, object_inventory
        (library / ROOM_OBJECTS).write_text(json.dumps(object_inventory(archive, source), indent=1),
                                            encoding="utf-8")
        (library / "costume-motion.json").write_text(json.dumps(
            {"schema": "scummbucket-costume-motion/1", "costumes": motion}, indent=1, sort_keys=True), encoding="utf-8")
        (library / "import-coverage.json").write_text(json.dumps({
            "unavailable_costume_selections": failed_costumes,
            "coverage": catalogue.get("coverage", {}),
        }, indent=2), encoding="utf-8")
        (library / "game-import.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        return publish_library(library, target, final, notes, pak_notes, report)
