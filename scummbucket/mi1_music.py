"""MI1 (SCUMM v4, DOS VGA floppy) music as standard MIDI files.

MI1 keeps every music piece twice (see ``workbench_descriptions.mi1_sound_overlay``): an
AdLib + PC-speaker sound and an MT-32-only sound. Both note streams are MIDI-like and are
rewritten here as format-0 Standard MIDI Files that the Windows sequencer plays.

The formats are ENGINE-SOURCE BACKED, read in the ScummVM source tree kept under
``TOOLS/ScummVM-MI2-iMUSE-Trace-20261128`` (ScummVM 2026.4.0):

* ``engines/scumm/sound.cpp`` ``readSoundResourceSmallHeader``: a v4 sound whose own tag is
  ``RO`` is handed to iMUSE as ``"RO"`` + payload; a ``SO`` sound's first ``AD`` child is
  converted by ``convertADResource``.
* ``engines/scumm/midiparser_ro.cpp`` (``MidiParser_RO``): RO payloads are a single stream at
  120 PPQN and a fixed 500000 us quarter note (240 ticks per second). ``F0 n`` adds n ticks
  (``F1 n`` adds n + 256), ``Ax`` is a one-byte marker, ``Cx`` takes one data byte, ``8x``,
  ``9x`` and ``Bx`` take two, ``00`` ends the stream and ``FF`` ends it and loops.
* ``engines/scumm/imuse/imuse_player.cpp`` ``start_seq_sound``: an RO resource has no MDhd
  block, so the player keeps the default speed (128) and the parser's own tempo applies.
* ``convertADResource``: after two skipped bytes, ``0x80`` marks music. Byte 1 is the speed
  (quarter note = 500000 * 256 / speed us, MI1 is neither Indy3 nor Loom), byte 2 is the
  play-once flag (0 loops), byte 8 the instrument count, then 8 channel bytes and 8 x 16
  instrument bytes; the rest is one MIDI track at 480 PPQN, events first, then deltas, after
  a constant lead-in of 160 ticks.

AdLib instruments are OPL register sets with no General MIDI program, so an AdLib preview on
a General MIDI synth is an approximation of the notes only. MT-32 programs are played as
General MIDI programs, which is also an approximation of the timbre (as for MI2).
"""

from collections import Counter

RO_PPQN = 120
RO_TEMPO = 500000
AD_PPQN = 480
AD_LEAD_IN = AD_PPQN // 3
AD_HEADER = 0x11 + 8 * 16
DRUM_CHANNEL = 9
ENGINE_SOURCE = {
    "project": "ScummVM", "version": "2026.4.0",
    "tree": r"TOOLS\ScummVM-MI2-iMUSE-Trace-20261128",
    "files": ["engines/scumm/sound.cpp (readSoundResourceSmallHeader, convertADResource)",
              "engines/scumm/midiparser_ro.cpp (MidiParser_RO)",
              "engines/scumm/imuse/imuse_player.cpp (start_seq_sound, setSpeed)",
              "engines/scumm/imuse/imuse.cpp (findStartOfSound)"],
}


def vlq(value):
    """Standard MIDI variable-length quantity."""
    if value < 0:
        raise ValueError("Negative MIDI delta")
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append(0x80 | (value & 0x7F))
        value >>= 7
    return bytes(reversed(out))


def read_vlq(data, cursor):
    value = 0
    for _ in range(4):
        if cursor >= len(data):
            raise ValueError("Truncated variable-length quantity")
        byte = data[cursor]
        cursor += 1
        value = (value << 7) | (byte & 0x7F)
        if byte < 0x80:
            return value, cursor
    raise ValueError("Variable-length quantity longer than four bytes")


def smf(division, events, tempo, end_tick=0):
    """Format-0 SMF from (tick, message bytes) pairs, with a tempo and an end-of-track event."""
    body = bytearray(b"\x00\xff\x51\x03" + tempo.to_bytes(3, "big"))
    now = 0
    for tick, message in sorted(events, key=lambda row: row[0]):
        body += vlq(tick - now) + message
        now = tick
    body += vlq(max(end_tick, now) - now) + b"\xff\x2f\x00"
    header = b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big") \
        + division.to_bytes(2, "big")
    return header + b"MTrk" + len(body).to_bytes(4, "big") + bytes(body)


def marker(text):
    data = text.encode("ascii")
    return b"\xff\x06" + vlq(len(data)) + data


def chunk_payload(chunk, tag):
    """Payload of one v4 chunk (6-byte little-endian length + 2-character tag header)."""
    if len(chunk) < 6 or chunk[4:6] != tag.encode("ascii"):
        raise ValueError(f"Expected a v4 {tag} chunk")
    length = int.from_bytes(chunk[:4], "little")
    if length != len(chunk):
        raise ValueError(f"{tag} chunk length {length} differs from its {len(chunk)} bytes")
    return chunk[6:]


# -- MT-32 (RO) ----------------------------------------------------------------------------------

def parse_ro(payload):
    """Events of an RO stream, following MidiParser_RO::parseNextEvent byte for byte."""
    events, markers, diagnostics = [], [], Counter()
    tick, cursor, end = 0, 0, None
    while cursor < len(payload):
        byte = payload[cursor]
        cursor += 1
        if byte in (0xF0, 0xF1):
            if cursor >= len(payload):
                diagnostics["truncated delay"] += 1
                break
            tick += payload[cursor] + (256 if byte == 0xF1 else 0)
            cursor += 1
            continue
        if byte >> 4 == 0xA:
            markers.append(tick)
            continue
        if byte == 0x00:
            end = "end"
            break
        if byte == 0xFF:
            end = "loop"
            break
        if byte < 0x80:
            # MidiParser_RO returns such a byte as an event without parameters.
            diagnostics["data byte without status"] += 1
            continue
        command = byte >> 4
        width = {0xC: 1, 0x8: 2, 0x9: 2, 0xB: 2}.get(command)
        if width is None:
            # 0xD/0xE and other 0xF bytes take no parameters in MidiParser_RO.
            diagnostics[f"parameterless {byte:#04x}"] += 1
            continue
        if cursor + width > len(payload):
            diagnostics["truncated event"] += 1
            break
        message = bytes([byte]) + payload[cursor:cursor + width]
        cursor += width
        if command == 0x9 and message[2] == 0:
            message = bytes([0x80 | (byte & 0x0F), message[1], 0x40])
        events.append((tick, message))
    if end is None:
        diagnostics["no end byte"] += 1
    return {"events": events, "markers": markers, "end_tick": tick, "end": end or "data_end",
            "trailing_bytes": len(payload) - cursor, "diagnostics": dict(diagnostics)}


def ro_midi(chunk):
    """(SMF bytes, details) for a v4 ``RO`` chunk (header included)."""
    parsed = parse_ro(chunk_payload(chunk, "RO"))
    events = list(parsed["events"])
    events += [(tick, marker("iMUSE marker")) for tick in parsed["markers"]]
    if parsed["end"] == "loop":
        events.append((parsed["end_tick"], marker("loop to start")))
    data = smf(RO_PPQN, events, RO_TEMPO, parsed["end_tick"])
    details = {key: parsed[key] for key in ("end", "end_tick", "trailing_bytes", "diagnostics")}
    details.update(markers=len(parsed["markers"]), ppqn=RO_PPQN, tempo_us=RO_TEMPO,
                   loops=parsed["end"] == "loop")
    return data, details


# -- AdLib (AD) ----------------------------------------------------------------------------------

def ad_header(chunk):
    """Decode the header convertADResource reads; ``music`` is False for sound effects."""
    payload = chunk_payload(chunk, "AD")
    source = payload[2:]
    if not source:
        raise ValueError("Empty AD resource")
    if source[0] != 0x80:
        return {"music": False}
    if len(source) < AD_HEADER:
        raise ValueError("AD music header is truncated")
    speed = source[1]
    if not speed:
        raise ValueError("AD music speed is zero")
    return {"music": True, "speed": speed, "play_once": bool(source[2]), "instruments": source[8],
            "channels": list(source[9:17]), "tempo_us": 500000 * 256 // speed,
            "track": source[AD_HEADER:]}


def read_track(track):
    """Channel events of one SMF track body: (tick, message), plus counts of what was dropped."""
    events, dropped = [], Counter()
    tick, cursor, status, ended = 0, 0, None, False
    while cursor < len(track):
        delta, cursor = read_vlq(track, cursor)
        tick += delta
        if cursor >= len(track):
            raise ValueError("Track ends after a delta time")
        byte = track[cursor]
        if byte == 0xFF:
            if cursor + 2 > len(track):
                raise ValueError("Truncated meta event")
            kind = track[cursor + 1]
            length, cursor = read_vlq(track, cursor + 2)
            cursor += length
            if kind == 0x2F:
                ended = True
                break
            dropped[f"meta {kind:#04x}"] += 1
            continue
        if byte in (0xF0, 0xF7):
            length, cursor = read_vlq(track, cursor + 1)
            cursor += length
            dropped["sysex"] += 1
            continue
        if byte & 0x80:
            status = byte
            cursor += 1
        elif status is None:
            raise ValueError("Running status without a status byte")
        width = 1 if status >> 4 in (0xC, 0xD) else 2
        if cursor + width > len(track):
            raise ValueError("Truncated channel event")
        message = bytes([status]) + track[cursor:cursor + width]
        cursor += width
        if message[0] >> 4 == 0x9 and message[2] == 0:
            message = bytes([0x80 | (message[0] & 0x0F), message[1], 0x40])
        events.append((tick, message))
    if cursor > len(track):
        raise ValueError("Track event runs past the resource")
    return {"events": events, "end_tick": tick, "ended": ended, "dropped": dict(dropped),
            "trailing_bytes": len(track) - cursor}


def ad_midi(chunk):
    """(SMF bytes, details) for a v4 ``AD`` music chunk (header included)."""
    header = ad_header(chunk)
    if not header["music"]:
        raise ValueError("AD resource is a sound effect, not music")
    # convertADResource writes the lead-in delta and then the stored track, which starts with
    # an event; reading "lead-in + track" as an ordinary SMF track reproduces that.
    track = read_track(vlq(AD_LEAD_IN) + header["track"])
    events = list(track["events"])
    if not header["play_once"]:
        events.append((track["end_tick"], marker("loop to start")))
    data = smf(AD_PPQN, events, header["tempo_us"], track["end_tick"])
    details = {key: header[key] for key in ("speed", "play_once", "instruments", "channels", "tempo_us")}
    details.update(ppqn=AD_PPQN, lead_in_ticks=AD_LEAD_IN, end_tick=track["end_tick"], ended=track["ended"],
                   dropped=track["dropped"], trailing_bytes=track["trailing_bytes"],
                   loops=not header["play_once"])
    return data, details


# -- notes and comparison ------------------------------------------------------------------------

def midi_notes(data):
    """Note-ons of a format-0 SMF as (seconds, channel, pitch), honouring tempo changes."""
    division = int.from_bytes(data[12:14], "big")
    length = int.from_bytes(data[18:22], "big")
    track = data[22:22 + length]
    tempo, last_tick, seconds = 500000, 0, 0.0
    notes = []
    tick, cursor, status = 0, 0, None
    while cursor < len(track):
        delta, cursor = read_vlq(track, cursor)
        tick += delta
        seconds += (tick - last_tick) * tempo / division / 1e6
        last_tick = tick
        byte = track[cursor]
        if byte == 0xFF:
            kind = track[cursor + 1]
            size, cursor = read_vlq(track, cursor + 2)
            if kind == 0x51:
                tempo = int.from_bytes(track[cursor:cursor + size], "big")
            cursor += size
            if kind == 0x2F:
                break
            continue
        if byte in (0xF0, 0xF7):
            size, cursor = read_vlq(track, cursor + 1)
            cursor += size
            continue
        if byte & 0x80:
            status, cursor = byte, cursor + 1
        width = 1 if status >> 4 in (0xC, 0xD) else 2
        if status >> 4 == 0x9 and track[cursor + 1]:
            notes.append((seconds, status & 0x0F, track[cursor]))
        cursor += width
    return notes


AGREE_SHARE = 0.9
PARTLY_SHARE = 0.5
MATCH_WINDOW = 0.06
STRETCH_STEP = 0.0025
STRETCH_STEPS = 40


def _matched(aligned, by_pitch, window):
    claimed, matched = set(), 0
    for at, pitch in aligned:
        best = None
        for other, index in by_pitch.get(pitch, ()):
            gap = abs(other - at)
            if index not in claimed and gap <= window and (best is None or gap < best[0]):
                best = (gap, index)
        if best:
            claimed.add(best[1])
            matched += 1
    return matched


def compare_notes(adlib, mt32, *, window=MATCH_WINDOW):
    """Compare the AdLib and MT-32 note-ons of one piece.

    Percussion (MIDI channel 10) is left out of the MT-32 side; the AdLib rendition has no
    channel 10 and plays rhythm on melodic channels. Both sides are aligned on their first
    note, and the AdLib timeline is stretched by each factor from 0.9 to 1.1 in steps of
    0.0025; for each factor every AdLib note claims the nearest unclaimed MT-32 note of the
    same pitch within ``window`` seconds, and the factor with the most matches is kept.

    * ``agree``: at least 90 % of the MT-32 notes matched;
    * ``partly``: at least 50 % matched;
    * ``differ``: fewer (a different arrangement or length, not necessarily a different cue).
    """
    left = sorted((at, pitch) for at, channel, pitch in adlib if channel != DRUM_CHANNEL)
    right = sorted((at, pitch) for at, channel, pitch in mt32 if channel != DRUM_CHANNEL)
    result = {"adlib_notes": len(left), "mt32_notes": len(right), "window_seconds": window,
              "mt32_matched": 0.0, "adlib_matched": 0.0, "stretch": None, "verdict": "differ"}
    if not left or not right:
        return result
    by_pitch = {}
    for index, (at, pitch) in enumerate(right):
        by_pitch.setdefault(pitch, []).append((at, index))
    best = (-1, 1.0)
    for step in range(-STRETCH_STEPS, STRETCH_STEPS + 1):
        factor = 1 + step * STRETCH_STEP
        aligned = [((at - left[0][0]) * factor + right[0][0], pitch) for at, pitch in left]
        matched = _matched(aligned, by_pitch, window)
        if matched > best[0] or (matched == best[0] and abs(factor - 1) < abs(best[1] - 1)):
            best = (matched, factor)
    matched, factor = best
    share = matched / len(right)
    verdict = "agree" if share >= AGREE_SHARE else "partly" if share >= PARTLY_SHARE else "differ"
    result.update(mt32_matched=round(share, 4), adlib_matched=round(matched / len(left), 4),
                  stretch=round(factor, 4), verdict=verdict,
                  adlib_seconds=round(left[-1][0], 3), mt32_seconds=round(right[-1][0], 3))
    return result


# -- music labels index for the Workbench --------------------------------------------------------

EDITION = "dos-vga-floppy"
GAME = "monkey"
ADLIB_NOTE = "approximation: AdLib notes on the Windows General MIDI synth, AdLib instruments not reproduced"
START_OPERATIONS = ("startSound", "startMusic")
ROOM_KINDS = ("entry", "exit", "local", "verb")


def _renditions(archive, entry):
    """Renditions strictly, or by the bounded-prefix recovery (recorded on each row)."""
    try:
        return archive.sound_renditions(entry)
    except ValueError:
        return archive.sound_renditions(entry, allow_bounded_prefix=True)


def export_midi(archive, folder):
    """Write ``<sound>_ROL.mid`` / ``<sound>_ADL.mid`` for every MI1 music rendition."""
    from hashlib import sha256
    from .music_labels import midi_duration

    folder.mkdir(parents=True, exist_ok=True)
    result, failures = {}, []
    for entry in archive.entries:
        if entry["kind"] != "sound" or entry.get("status") != "located":
            continue
        try:
            renditions = _renditions(archive, entry)
        except ValueError as exc:
            failures.append({"sound": entry["id"], "reason": str(exc)})
            continue
        seen = set()
        for rendition in renditions:
            tag = rendition["tag"].strip()
            if tag not in ("ROL", "ADL") or tag in seen:
                continue
            seen.add(tag)
            data = archive.data[entry["source"]][rendition["offset"]:rendition["offset"] + rendition["size"]]
            try:
                if tag == "ADL":
                    if not ad_header(data)["music"]:
                        continue
                    midi, details = ad_midi(data)
                else:
                    midi, details = ro_midi(data)
            except ValueError as exc:
                failures.append({"sound": entry["id"], "tag": tag, "reason": str(exc)})
                continue
            name = f"{entry['id']}_{tag}.mid"
            (folder / name).write_bytes(midi)
            row = {"tag": tag, "file": name, "sequences": 1, "duration_seconds": round(midi_duration(midi), 3),
                   "loops": details["loops"], "rendition_sha256": rendition["sha256"],
                   "midi_sha256": sha256(midi).hexdigest(), "details": details,
                   "evidence": "ENGINE-SOURCE BACKED conversion (" + ("convertADResource" if tag == "ADL"
                                                                     else "MidiParser_RO") + ")"}
            if tag == "ADL":
                row["note"] = ADLIB_NOTE
            if rendition.get("recovery"):
                row["recovery"] = rendition["recovery"]
            result.setdefault(entry["id"], []).append(row)
    return result, failures


def compare_pairs(folder, midi, tables):
    """Note comparison for each AdLib/MT-32 pair a script selects by sound card."""
    pairs = []
    for variable, table in sorted(tables.items(), key=lambda item: item[1].get("otherwise", 0)):
        if not {"when", "otherwise"} <= table.keys() or table.get("also_set_by"):
            continue
        mt32, adlib = table["when"], table["otherwise"]
        files = {row["tag"]: folder / row["file"] for sound in (mt32, adlib) for row in midi.get(sound, ())
                 if (sound, row["tag"]) in ((mt32, "ROL"), (adlib, "ADL"))}
        pair = {"variable": variable, "script": table["script"], "card": table["card_name"],
                "mt32": mt32, "adlib": adlib,
                "evidence": f"SCRIPT-STATIC ALIGNED: {table['script']} sets {variable} to {mt32} when "
                            f"VAR_SOUNDCARD is {table['card']} ({table['card_name']}), otherwise to {adlib}"}
        if set(files) != {"ROL", "ADL"}:
            pair["comparison"] = None
            pair["reason"] = "one side has no MIDI rendition"
        else:
            pair["comparison"] = compare_notes(midi_notes(files["ADL"].read_bytes()),
                                               midi_notes(files["ROL"].read_bytes()))
        pairs.append(pair)
    return pairs


def build_labels(source, output, *, evidence=None, special_edition_search=None):
    """Write the MI1 ``music-labels.json`` (and ``midi/``) into ``output``. Returns the document.

    ``evidence`` is an object-states document (``object_states.build_evidence``) whose
    ``sounds`` section gives the script evidence; without it no script context is claimed.
    """
    import json
    from pathlib import Path
    import shutil
    from .archive_v4 import V4Archive
    from .music_labels import OVERLAY_SCHEMA, SCHEMA
    from .room_objects import decode_room_names

    archive = V4Archive.open(Path(source))
    if archive is None:
        raise ValueError("Choose the MI1 DOS VGA floppy game folder or ZIP containing 000.LFL")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    names = decode_room_names(archive.data["000.LFL"], 0)
    midi_dir = output / "midi"
    if midi_dir.exists():
        shutil.rmtree(midi_dir)
    midi, failures = export_midi(archive, midi_dir)
    sound_section = (evidence or {}).get("sounds")
    references = (sound_section or {}).get("references", {})
    tables = (sound_section or {}).get("soundcard_tables", {})
    pairs = compare_pairs(midi_dir, midi, tables)

    located = sorted(entry["id"] for entry in archive.entries
                     if entry["kind"] == "sound" and entry.get("status") == "located")
    sounds = {}
    for number in located:
        refs = references.get(str(number), [])
        starts = [ref for ref in refs if ref["operation"] in START_OPERATIONS]
        stops = [ref for ref in refs if ref["operation"] not in START_OPERATIONS]
        rooms = Counter(ref["room"] for ref in starts if ref["kind"] in ROOM_KINDS and ref["room"] is not None)
        globals_ = sorted({ref["script"] for ref in starts if ref["kind"] == "global"},
                          key=lambda label: int(label.split()[-1]))
        entry = {"rooms": [{"room": room, "name": names.get(room), "starts": count}
                           for room, count in sorted(rooms.items())],
                 "global_scripts": [{"script": int(label.split()[-1]), "stored_in_room": None} for label in globals_],
                 "special_edition": [], "implementation": [], "midi": midi.get(number, []),
                 "script": {"starts": len(starts), "stops": len(stops),
                            "modes": dict(Counter(ref["mode"] for ref in starts)),
                            "soundcard": sorted({ref["soundcard"] for ref in starts if ref.get("soundcard")}),
                            "references": refs}}
        entry["status"] = "script_context" if starts else "no_context"
        sounds[str(number)] = entry

    started = {int(number) for number, entry in sounds.items() if entry["script"]["starts"]}
    document = {
        "schema": SCHEMA, "game": GAME, "edition": EDITION,
        "sources": {"archive": archive.sources,
                    "scripts": "descumm" if sound_section is not None else None,
                    "disassembler": (evidence or {}).get("disassembler")},
        "engine_source": ENGINE_SOURCE,
        "remaster": {"folder": None, "vgmstream": None},
        "special_edition": special_edition_search or {"status": "not searched"},
        "rooms": {str(room): name for room, name in sorted(names.items())},
        "sounds": sounds,
        "pairs": pairs,
        "script_evidence": None if sound_section is None else {
            "summary": sound_section["summary"], "soundcard_tables": tables,
            "unresolved": sound_section["unresolved"]},
        "midi_failures": failures,
        "overlay": {"schema": OVERLAY_SCHEMA, "assets": []},
        "summary": {"midi_files": sum(len(rows) for rows in midi.values()),
                    "script_context": len(started), "no_context": len(located) - len(started),
                    "not_started": sorted(set(located) - started) if sound_section is not None else None,
                    "pairs": dict(Counter((pair["comparison"] or {}).get("verdict", "not compared") for pair in pairs))},
    }
    (output / "music-labels.json").write_text(json.dumps(document, indent=2), encoding="utf-8")
    return document


def find_special_edition(root):
    """Look (read-only) for MI1 Special Edition files under ``root``.

    The MI1 Special Edition ships ``Monkey1.pak``; audio banks are XACT ``.xwb``/``.xsb``.
    Banks in a folder whose path names MI2 (``mi2``, ``monkey2``) are left out.
    """
    from pathlib import Path

    root = Path(root)
    found = []
    if root.is_dir():
        for path in root.rglob("*"):
            name = path.name.casefold()
            lowered = str(path.parent).casefold()
            if not path.is_file() or "mi2" in lowered or "monkey2" in lowered:
                continue
            if name == "monkey1.pak" or path.suffix.casefold() in (".xwb", ".xsb"):
                found.append({"path": str(path), "size": path.stat().st_size})
    return {"status": "present" if found else "absent", "searched": str(root), "files": found}
