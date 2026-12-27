"""Render every synthesized sound of a game-files library with its own instruments, in one action.

A game-files import (``workbench_import``) records the original game folder or ZIP it was built
from. This module turns that library into native WAVs without any portable catalogue, packing step
or manually attached folder:

1. ``prepare_game`` gives the external renderer a loose copy of the original archive members
   (extracted once into the library's native-audio folder and checked against the catalogue's
   SHA-256 provenance; the original files are only read).
2. ``plan`` lists one job per AdLib (``ADL``), Roland MT-32 (``ROL``) and PC-speaker (``SPK``)
   rendition in the catalogue, with a capture length: one full pass of the piece's MIDI length plus
   a tail for music (from the local music-labels index), and ``EFFECT_SECONDS`` otherwise. Bounded
   prefix recoveries already recorded in the catalogue (MI1 sound 110) are rendered through the same
   path; nothing needs a special command.
3. ``render_library`` runs the jobs with ``audio_batch.run`` (resumable: verified captures in the
   folder are reused) and writes ``renders/media.json``, which ``AssetLibrary.attach_audio`` attaches
   on every load, plus ``native-audio.json``: every job's outcome in plain words.

The renderer is the external, separately built ScummVM capture tool (see docs/MUSIC_LABELS.md).
Nothing from ScummVM is copied here: a sound the renderer cannot produce is reported with the reason.
"""

from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
import sys
from pathlib import Path
import shutil
import struct
from zipfile import ZipFile

from .audio_media import json_payload, same_archives

SCHEMA = "scummbucket-native-audio/1"
HARDWARE = {"ADL ": "adlib", "ROL ": "mt32", "SPK ": "pcspk"}
HARDWARE_TITLES = {"adlib": "AdLib", "mt32": "Roland MT-32", "pcspk": "PC speaker"}
EFFECT_SECONDS = 12
TAIL_SECONDS = 3
MAX_SECONDS = 600


def library_folder(settings_root, game, edition, catalogue_sha256, sources=()):
    """Native audio folder of a game-files library, under the Workbench settings folder.

    The renders depend on the original files, not on where they were imported from. So a library uses
    the folder with the most renders made from the same files (``sources``), even when another import
    made it. A folder of its own is named only when there is none.
    """
    own = Path(settings_root) / "native-audio" / f"{game}-{edition}-{catalogue_sha256[:16]}"
    best, most = own, 0
    for path in sorted(own.parent.glob(f"{game}-{edition}-*/renders/media.json")) if sources else ():
        found, count = _rendered(path, path.stat().st_mtime_ns)
        if same_archives(found, list(sources)) and (count > most or count == most and path.parents[1] == own):
            best, most = path.parents[1], count
    return best


@lru_cache(maxsize=32)
def _rendered(path, modified):
    """(original files, number of entries) of a ``media.json``; nothing when it cannot be read."""
    try:
        document = json.loads(path.read_bytes())
        return document["sources"], len(document["media"])
    except (KeyError, OSError, TypeError, ValueError):
        return None, 0


def _basename(label):
    return label.rsplit("!", 1)[-1].replace("\\", "/").rsplit("/", 1)[-1].upper()


def prepare_game(source, catalogue, folder):
    """Return ``(loose game folder, MI1 source archive or None)`` for the external renderer.

    A loose game folder is used in place. Members of a ZIP are extracted once into ``folder/game``
    and every extracted file must match the catalogue's recorded size and SHA-256.
    """
    source = Path(source)
    wanted = {_basename(row["label"]): (row["size"], row["sha256"]) for row in catalogue["sources"]}
    mi1 = catalogue["game"] == "monkey"
    if source.is_dir():
        return source, None
    if not source.is_file():
        raise ValueError(f"The original game files are no longer at {source}. Import them again.")
    game = Path(folder) / "game"
    game.mkdir(parents=True, exist_ok=True)

    def matches(path, size, digest):
        return path.is_file() and path.stat().st_size == size and sha256(path.read_bytes()).hexdigest() == digest

    if not all(matches(game / name, *expected) for name, expected in wanted.items()):
        with ZipFile(source) as archive:
            found = {}
            for info in archive.infolist():
                name = info.filename.replace("\\", "/").rsplit("/", 1)[-1].upper()
                if name in wanted and not info.is_dir():
                    if name in found:
                        raise ValueError(f"{source} holds more than one {name}")
                    found[name] = info
            missing = sorted(set(wanted) - set(found))
            if missing:
                raise ValueError(f"{source} no longer holds {', '.join(missing)}")
            for name, info in found.items():
                data = archive.read(info)
                if (len(data), sha256(data).hexdigest()) != wanted[name]:
                    raise ValueError(f"{name} in {source} differs from the imported game files")
                staged = game / (name + ".partial")
                staged.write_bytes(data)
                staged.replace(game / name)
    return game, (source if mi1 else None)


def render_sources(catalogue, game, source_archive):
    """Archive provenance the renderer will record, checked against the catalogue's fingerprints."""
    from .asset_library import source_fingerprints

    if catalogue["game"] == "monkey":
        from .archive_v4 import V4Archive

        archive = V4Archive.open(source_archive or game)
        if archive is None:
            raise ValueError("The original MI1 files could not be read")
        sources = archive.sources
    else:
        from .inspector import inspect_archive

        report, data = inspect_archive(game)
        if data is None:
            raise ValueError(f"The original MI2 files could not be read: {report['diagnostics']}")
        sources = report["sources"]
    if source_fingerprints(sources) != source_fingerprints(catalogue["sources"]):
        raise ValueError("The game files at the recorded location differ from the imported ones")
    return sources


def music_lengths(labels):
    """Longest MIDI length per sound from a music-labels index (seconds, float)."""
    lengths = {}
    for number, entry in (labels or {}).get("sounds", {}).items():
        values = [row["duration_seconds"] for row in entry.get("midi", ()) if row.get("duration_seconds")]
        if values:
            lengths[int(number)] = max(values)
    return lengths


def capture_seconds(sound, lengths):
    """One full pass plus a tail; effects without a MIDI length get ``EFFECT_SECONDS``."""
    if sound in lengths:
        return min(MAX_SECONDS, max(EFFECT_SECONDS, int(lengths[sound]) + 1 + TAIL_SECONDS))
    return EFFECT_SECONDS


def plan(catalogue, labels=None, sounds=None):
    """One job per synthesized rendition: ``{sound, hardware, tag, seconds, recovery}``."""
    lengths = music_lengths(labels)
    jobs = []
    for asset in catalogue["assets"]:
        if asset["kind"] != "sound":
            continue
        number = asset["metadata"].get("id")
        if sounds is not None and number not in sounds:
            continue
        seen = set()
        for row in asset["metadata"].get("renditions", ()):
            hardware = HARDWARE.get(row["tag"])
            if hardware is None or hardware in seen:
                continue  # the engine plays the first rendition of each kind
            seen.add(hardware)
            jobs.append({"sound": number, "hardware": hardware, "tag": row["tag"],
                         "seconds": capture_seconds(number, lengths), "recovery": bool(row.get("recovery"))})
    return sorted(jobs, key=lambda job: (job["sound"], job["hardware"]))


def wa_notes(chunk):
    """Count notes in each PC-speaker ``WA`` channel by a linear walk of its byte code.

    The command sizes are from ``docs/research/MI1_EFFECTS_FORMATS_20261207.md`` (semantics read
    from ScummVM's ``Player_V2Base::execute_cmd``; nothing is copied). Calls, returns and loops are
    not followed, so a nonzero count is a lower bound; zero means the channel holds no note at all
    before it ends (``FF 00``). Returns ``[(channel offset, notes, rests)]``.
    """
    if len(chunk) < 16 or chunk[4:6] != b"WA":
        raise ValueError("Expected a v4 WA chunk with its 6-byte header")
    sizes = {0xF8: 1, 0xF9: 1, 0xFA: 0, 0xFB: 0, 0xFC: 2, 0xFD: 2, 0xFE: 3}
    results = []
    for offset in struct.unpack_from("<4H", chunk, 8):
        if not offset:
            continue
        position, notes, rests = offset, 0, 0
        while position < len(chunk):
            opcode = chunk[position]
            position += 1
            if opcode == 0xFF:
                if position + 3 > len(chunk):
                    break
                parameter = chunk[position]
                position += 3
                if parameter == 0:
                    break
            elif opcode >= 0xF8:
                position += sizes[opcode]
            elif not opcode & 0x80:
                if position >= len(chunk):
                    break
                note = chunk[position] & 0x7F
                position += 1
                if note == 0x7F:
                    rests += 1
                else:
                    notes += 1
            else:
                position += 1
                if opcode & 0x10:
                    rests += 1
                else:
                    position += 1
                    notes += 1
        results.append((offset, notes, rests))
    return results


# iMUSE sysex commands (manufacturer 0x7D) that cannot switch a part on. Semantics read from ScummVM's
# imuse/sysex_scumm.cpp (no code copied): 0 allocate part, 1 shut down part, 2 start of song,
# 16/17 AdLib instrument, 48 hook jump, 49 hook transpose, 64 marker, 80/81 loop.
_IMUSE_HARMLESS = {0, 1, 2, 16, 17, 48, 49, 64, 80, 81}


def imuse_parts_off(midi):
    """``(notes, reason)`` when every note of an iMUSE MIDI sits on a part allocated switched off.

    The allocate-part sysex (F0 7D 00 ch, then nibble pairs) carries a part-on bit in decoded byte 1.
    Returns ``None`` when any noted channel is on, has no allocation, or another sysex could turn
    a part on (hook part-on/off, parameter adjust, unknown commands): only then is the claim safe.
    """
    if midi[:4] != b"MThd":
        return None
    cursor, allocated, noted, notes = 8 + int.from_bytes(midi[4:8], "big"), {}, set(), 0
    while cursor + 8 <= len(midi):
        size = int.from_bytes(midi[cursor + 4:cursor + 8], "big")
        track, cursor = midi[cursor + 8:cursor + 8 + size], cursor + 8 + size
        if midi[cursor - 8 - size:cursor - size - 4] != b"MTrk":
            return None
        index, status = 0, 0

        def varlen():
            nonlocal index
            value = 0
            while True:
                byte = track[index]
                index += 1
                value = (value << 7) | (byte & 0x7F)
                if not byte & 0x80:
                    return value

        try:
            while index < len(track):
                varlen()
                byte = track[index]
                if byte == 0xFF:
                    index += 2
                    length = varlen()  # read first: varlen() moves index
                    index += length
                    continue
                if byte in (0xF0, 0xF7):
                    index += 1
                    length = varlen()
                    body = track[index:index + length]
                    index += length
                    if body[:1] != b"\x7d":
                        continue
                    command = body[1] if len(body) > 1 else None
                    if command not in _IMUSE_HARMLESS:
                        return None
                    if command == 0 and len(body) > 4:
                        flags = ((body[3] << 4) & 0xFF) | (body[4] & 0x0F)
                        allocated[body[2] & 0x0F] = bool(flags & 0x01)
                    continue
                if byte & 0x80:
                    status = byte
                    index += 1
                kind = status >> 4
                if kind == 0x9 and track[index + 1]:
                    noted.add(status & 0x0F)
                    notes += 1
                index += 1 if kind in (0xC, 0xD) else 2
        except IndexError:
            return None
    if not noted or any(allocated.get(channel) is not False for channel in noted):
        return None
    return notes, sorted(noted)


def silent_by_design(catalogue, source, sound, hardware="pcspk"):
    """Plain reason when a rendition provably plays nothing, else ``None``."""
    if catalogue["game"] == "monkey2" and hardware in ("adlib", "mt32"):
        return _imuse_silent(source, sound, hardware)
    if catalogue["game"] != "monkey" or hardware != "pcspk":
        return None
    from .archive_v4 import V4Archive

    archive = V4Archive.open(source)
    entry = next((row for row in archive.entries if row["kind"] == "sound" and row["id"] == sound
                  and row["status"] == "located"), None)
    if entry is None:
        return None
    rows = [row for row in archive.sound_renditions(entry, allow_bounded_prefix=True) if row["tag"] == "SPK "]
    if not rows:
        return None
    chunk = archive.data[entry["source"]][rows[0]["offset"]:rows[0]["offset"] + rows[0]["size"]]
    channels = wa_notes(chunk)
    if channels and not any(notes for _, notes, _ in channels):
        return (f"Silent by design: the game's PC-speaker version of sound {sound} sets up its channels and "
                f"ends without a single note ({len(chunk)} bytes). The original PC speaker plays nothing here.")
    return None


def _imuse_silent(source, sound, hardware):
    from tempfile import TemporaryDirectory

    from .music import inventory

    tag = {"adlib": "ADL", "mt32": "ROL"}[hardware]
    with TemporaryDirectory(prefix="scummbucket-imuse-") as temporary:
        folder = Path(temporary) / "inventory"
        try:
            inventory(source, folder, {sound})
            rows = json.loads((folder / "inventory.json").read_bytes())["sounds"]
        except (OSError, ValueError, KeyError):
            return None
        for entry in rows:
            for index, rendition in enumerate(entry.get("renditions", ())):
                path = folder / f"{entry['id']:03d}_{index:02d}.mid"
                if entry["id"] != sound or rendition.get("tag", "").strip() != tag or not path.is_file():
                    continue
                found = imuse_parts_off(path.read_bytes())
                if found:
                    notes, channels = found
                    return (f"Silent by design: sound {sound}'s {HARDWARE_TITLES[hardware]} version has {notes} "
                            f"notes, but the only instrument part{'s' if len(channels) > 1 else ''} they use "
                            "(MIDI channel " + ", ".join(str(channel + 1) for channel in channels) + ") "
                            "is set up switched off, and nothing in the sound switches it on. Only a game "
                            "script could turn it on.")
    return None


def outcomes(report, jobs, *, silent=None):
    """Per job: ``native`` (with how it ends), ``silent_by_design`` or ``unsupported`` with the reason."""
    silent = silent or {}
    results = {(row["sound"], row["hardware"]): row for row in report.get("renditions", ())}
    rows = []
    for job in jobs:
        key = job["sound"], job["hardware"]
        result = results.get(key, {})
        status = result.get("status", "not_attempted")
        row = {"sound": job["sound"], "hardware": job["hardware"], "seconds": job["seconds"]}
        if status in ("rendered", "verified_existing"):
            ending = ENDINGS.get(result.get("kind"), result.get("kind"))
            evidence, audible = capture_ending(result["capture"]) if result.get("capture") else (None, None)
            if evidence is not None:
                text = ending_text(dict(evidence, capture_kind=result.get("kind")), audible)
                ending = ("ended by itself" if text.startswith("ended") else
                          ENDINGS["loop"] if text.startswith("loops") else
                          "stops before the capture ends" if text.startswith("sound stops") else ending)
                row["ending_text"] = text
            row.update(outcome="native", ending=ending)
        elif key in silent:
            row.update(outcome="silent_by_design", reason=silent[key])
        elif status == "failed":
            row.update(outcome="unsupported", reason=plain_reason(result.get("reason", "")))
        else:
            row.update(outcome="not_rendered", reason="Not rendered yet. Choose Render native audio.")
        rows.append(row)
    return rows


ENDINGS = {
    "complete_track": "ended by itself",
    "loop": "loops (the renderer observed it jump back)",
    "default_path_preview": "cut at the capture length",
    "contextual_preview": "rendered from a saved game",
}


AUDIBLE = 64  # sample magnitude (about -54 dBFS); the PC-speaker player leaves a +-2 hum after a sound ends


def audible_end(wav_path, threshold=AUDIBLE):
    """Seconds up to the last sample louder than ``threshold`` (AUTHORED threshold), or None if unreadable."""
    import array
    import wave

    try:
        with wave.open(str(wav_path)) as stream:
            if stream.getsampwidth() != 2:
                return None
            rate, channels, frames = stream.getframerate(), stream.getnchannels(), stream.getnframes()
            block = rate  # one second of frames per read, from the end backwards
            position = frames
            while position > 0:
                start = max(0, position - block)
                stream.setpos(start)
                samples = array.array("h", stream.readframes(position - start))
                if sys.byteorder == "big":
                    samples.byteswap()
                if samples and max(samples) > threshold or samples and -min(samples) > threshold:
                    for index in range(len(samples) - 1, -1, -1):
                        if abs(samples[index]) > threshold:
                            return (start + index // channels + 1) / rate
                position = start
            return 0.0
    except (OSError, EOFError, ValueError, wave.Error):
        return None


def ending_text(evidence, audible=None):
    """How a native render ends, in plain words, from its capture evidence.

    ``audible`` is :func:`audible_end` of the WAV when known; it keeps a faint idle hum from reading
    as "still playing".
    """
    rate = evidence.get("sample_rate") or 48000
    length = evidence.get("capture_frames", 0) / rate
    kind = evidence.get("capture_kind")
    if evidence.get("hardware") == "soundblaster" or kind == "native_sample":
        return "sampled audio: the game's own Sound Blaster PCM, decoded from the game files"
    signal_end = audible if audible is not None else (evidence.get("last_nonzero_pcm_frame", -1) + 1) / rate
    end = f"{signal_end:.2f}" if signal_end < 1 else f"{signal_end:.1f}"
    if kind == "complete_track":
        return f"ended by itself at {end} s (one {length:.0f} s capture)"
    jumps = evidence.get("jumps") or evidence.get("jump_events") or ()
    if kind == "loop" or jumps:
        frames = [jump["frame"] for jump in jumps if isinstance(jump, dict) and jump.get("frame")]
        first = min(frames) / rate if frames else None
        where = f" at {first:.1f} s" if first else ""
        return (f"loops: the renderer saw it jump back{where} ({len(jumps)} time(s) in the {length:.0f} s "
                "capture); the WAV is a fixed length, not a seamless loop")
    if kind == "contextual_preview":
        return f"rendered from a saved game ({length:.0f} s)"
    silence = (length - audible) if audible is not None else evidence.get("trailing_zero_pcm_frames", 0) / rate
    if silence >= 0.5:
        return (f"sound stops at {end} s; the player reported no end, so the {length:.0f} s capture "
                "ends in silence")
    return f"cut at the {length:.0f} s capture length while still playing"


def capture_ending(capture):
    """(evidence, audible end) for a capture folder, from the renderer's own trace and its WAV."""
    from .audio_runtime_audit import audit_capture

    folder = Path(capture)
    try:
        evidence = audit_capture(folder)
        manifest = json.loads((folder / "manifest.json").read_bytes())
    except (OSError, ValueError, KeyError):
        return None, None
    return evidence, audible_end(folder / manifest.get("wav", ""))


STANDALONE_NOTE = ("one standalone render of this resource, not the game's in-room iMUSE transitions "
                   "between pieces")


def plain_reason(reason):
    if "rendered silence" in reason:
        return ("The external renderer produced silence for this rendition, and the game data does not show "
                "it is silent by design.")
    if "failed to start" in reason:
        return "The external renderer could not start this sound: " + reason
    if "requires" in reason and "ROM" in reason:
        return "Roland MT-32 rendering needs the MT-32 ROM files: " + reason
    return "The external renderer could not render it: " + reason


def render_library(catalogue, source, renderer, folder, *, runtime_bin=None, rom_dir=None, labels=None,
                   sounds=None, workers=2, progress=None, cancelled=None):
    """Render (or resume) native audio for a game-files library into ``folder``.

    Returns the status document also written to ``folder/native-audio.json``.
    """
    from .audio_batch import run

    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    renderer = Path(renderer)
    if not renderer.is_file():
        raise ValueError(f"The audio renderer was not found at {renderer}. Set it again in Native audio tools.")
    game, source_archive = prepare_game(source, catalogue, folder)
    sources = render_sources(catalogue, game, source_archive)
    jobs = plan(catalogue, labels, sounds)
    capture_catalogue = dict(catalogue, sources=sources)
    checklist = {"schema": "scummbucket-audio-capture-checklist/1", "sources": sources,
                 "pending": [{"sound": job["sound"], "hardware": job["hardware"], "tag": job["tag"],
                              "recovery": job["recovery"]} for job in jobs]}
    report = run(game, renderer, capture_catalogue, checklist, folder / "renders",
                 runtime_bin=runtime_bin, rom_dir=rom_dir, workers=workers, source_archive=source_archive,
                 seconds_by_sound={job["sound"]: job["seconds"] for job in jobs},
                 default_seconds=EFFECT_SECONDS, progress=progress, cancelled=cancelled)
    silent = {}
    for row in report["renditions"]:
        if row.get("status") == "failed":
            reason = silent_by_design(catalogue, source_archive or game, row["sound"], row["hardware"])
            if reason:
                silent[row["sound"], row["hardware"]] = reason
    previous = read_status(folder)
    rows = outcomes(report, jobs, silent=silent)
    if previous and sounds is not None:
        merged = {(row["sound"], row["hardware"]): row for row in previous.get("renditions", ())}
        merged.update({(row["sound"], row["hardware"]): row for row in rows})
        rows = [merged[key] for key in sorted(merged)]
    status = {"schema": SCHEMA, "game": catalogue["game"], "edition": catalogue.get("edition"),
              "renderer": str(renderer), "renderer_sha256": sha256(renderer.read_bytes()).hexdigest(),
              "renditions": rows, "summary": dict(Counter(row["outcome"] for row in rows))}
    staged = folder / "native-audio.json.partial"
    staged.write_bytes(json_payload(status))
    staged.replace(folder / "native-audio.json")
    return status


def read_status(folder):
    try:
        document = json.loads((Path(folder) / "native-audio.json").read_bytes())
    except (OSError, ValueError):
        return None
    return document if document.get("schema") == SCHEMA else None


def sound_status(status, sound):
    """Rows for one sound from a status document (empty when nothing was attempted)."""
    return [row for row in (status or {}).get("renditions", ()) if row["sound"] == sound]


def remove_extracted_game(folder):
    """Delete the extracted copy of the game files (the originals are untouched)."""
    shutil.rmtree(Path(folder) / "game", ignore_errors=True)


def loop_wav(wav_path, start, end, output, *, fade_ms=40):
    """Write one seamless loop of ``wav_path`` between ``start`` and ``end`` seconds.

    The capture runs past ``end`` into the next pass, so the loop begins with that real
    continuation (the last notes' release and the restart) and cross-fades into the pass proper;
    the sample that follows the final one is then the one the capture itself had there. Pure
    Python, 16-bit PCM only. Returns the loop length in seconds.
    """
    import array
    import wave

    with wave.open(str(wav_path), "rb") as source:
        rate, channels, width = source.getframerate(), source.getnchannels(), source.getsampwidth()
        frames = source.readframes(source.getnframes())
    if width != 2:
        raise ValueError("Loop playback needs 16-bit PCM")
    first, last = round(start * rate), round(end * rate)
    fade = round(fade_ms / 1000 * rate)
    samples = array.array("h")
    samples.frombytes(frames)
    if sys.byteorder == "big":
        samples.byteswap()
    total = len(samples) // channels
    if not 0 <= first < last or last + fade > total:
        raise ValueError(f"Loop {start}-{end} s does not fit in the {total / rate:.1f} s capture")
    body = samples[first * channels:last * channels]
    blended = array.array("h", body)
    for index in range(fade):
        weight = index / fade
        for channel in range(channels):
            tail = samples[(last + index) * channels + channel]
            head = body[index * channels + channel]
            blended[index * channels + channel] = round(tail * (1 - weight) + head * weight)
    if sys.byteorder == "big":
        blended.byteswap()
    with wave.open(str(output), "wb") as target:
        target.setnchannels(channels)
        target.setsampwidth(width)
        target.setframerate(rate)
        target.writeframes(blended.tobytes())
    return (last - first) / rate


def loop_points(game, metadata, role):
    """(start s, end s) when the native WAV ``role`` is a piece the game loops, else ``None``.

    From ``mi1_music_loops`` (MI1 DOS VGA floppy only), checked against the rendition's SHA-256 in
    the catalogue record's ``metadata`` so it applies only to the same game bytes.
    """
    from . import mi1_music_loops

    if game != "monkey" or not role.startswith("audio_"):
        return None
    hardware = role.removeprefix("audio_").partition("_")[0]
    digest = next((row["sha256"] for row in metadata.get("renditions", ()) if row.get("hardware") == hardware), None)
    return mi1_music_loops.loop_for(metadata.get("id"), hardware, digest)


def cached_loop(wav, points, folder=None):
    """The seamless loop of ``wav`` between ``points``, built once into ``folder`` (default: temp)."""
    import tempfile

    wav = Path(wav)
    key = sha256(f"{wav}|{wav.stat().st_mtime_ns}|{points}".encode()).hexdigest()[:20]
    target = Path(folder or Path(tempfile.gettempdir()) / "scummbucket-loops") / f"{key}.wav"
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        loop_wav(wav, *points, target)
    return target


def library_loop_points(library, asset_id, role):
    """``loop_points`` for the catalogue record of ``asset_id`` in an ``AssetLibrary`` (``None`` if absent)."""
    if not asset_id.key.startswith("sound:"):
        return None
    try:
        _, record = library.query(asset_id.game, asset_id.edition, key=asset_id.key)[0]
    except (IndexError, KeyError):
        return None
    return loop_points(asset_id.game, record.get("metadata", {}), role)
