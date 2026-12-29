"""Name MI2 DOS sounds from the game files: DOS script usage, room names and MIDI renditions.

The index records which room or global script starts each sound (descumm-verified script
relationships), the RNAM room names, and a MIDI conversion of every AdLib/MT-32 rendition. The
Workbench names sounds from those game-file facts only (``game_file_view``).

Special Edition cue tables are parked (docs/SPECIAL_EDITION_PARKED.md): ``build_labels`` still
accepts ``cue_map``/``implementation``/``remaster_folder`` for a later compatibility effort and keeps
what they add in separate fields, and ``special_edition_labels`` holds that code. Nothing here is
committed: the index is generated from the owner's files.
"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import zipfile

SCHEMA = "scummbucket-music-labels/1"
OVERLAY_SCHEMA = "scummbucket-semantic-overlay/1"
MI2_INDEX = re.compile(r"MONKEY2\.000", re.I)
START_OPERATIONS = {"startSound", "startMusic"}
ROOM_TAGS = {"LSCR", "ENCD", "EXCD", "VERB"}
TAG_NAMES = {"MUS": "MUS", "MID": "Stored MIDI",
             "ROL": "Roland MT-32", "ADL": "AdLib", "SPK": "PC speaker", "SBL": "Sound Blaster"}


def _digest(path):
    return sha256(Path(path).read_bytes()).hexdigest() if path else None


def read_index(source):
    """Return the raw MI2 index member from a game folder or ZIP."""
    source = Path(source)
    if source.is_file() and source.suffix.casefold() == ".zip":
        with zipfile.ZipFile(source) as archive:
            for info in archive.infolist():
                if MI2_INDEX.fullmatch(Path(info.filename).name):
                    return archive.read(info)
    elif source.is_dir():
        for path in source.iterdir():
            if MI2_INDEX.fullmatch(path.name):
                return path.read_bytes()
    raise ValueError("Choose the MI2 DOS game folder or ZIP containing MONKEY2.000")


def room_names(index, key=0x69):
    """Decode the RNAM block at the start of an MI2 (SCUMM v5) index."""
    data = bytes(byte ^ key for byte in index)
    if data[:4] != b"RNAM":
        raise ValueError("MI2 index does not start with an RNAM block")
    size = int.from_bytes(data[4:8], "big")
    body, cursor, names = data[8:size], 0, {}
    while cursor < len(body) and body[cursor] != 0:
        if cursor + 10 > len(body):
            raise ValueError("Truncated RNAM entry")
        raw = bytes(byte ^ 0xFF for byte in body[cursor + 1:cursor + 10])
        names[body[cursor]] = raw.split(b"\0")[0].decode("ascii", "replace")
        cursor += 10
    return names


def script_sound_starts(document):
    """Collect constant sound starts from any script-relationship document.

    Works with ``mi2-script-relationships/1`` audits and with catalogues that
    embed them. Room-bound scripts count toward their room; global scripts are
    kept separately because the room that stores them says nothing about use.
    """
    rooms = defaultdict(Counter)
    globals_ = defaultdict(set)

    def walk(node, room=None, tag=None, script=None):
        if isinstance(node, dict):
            if "source_room" in node and ("relationships" in node or "tag" in node):
                room, tag, script = node.get("source_room"), node.get("tag", "SCRP"), node.get("id")
            if node.get("operation") in START_OPERATIONS:
                operand = (node.get("operands") or {}).get("sound_id", {})
                if operand.get("mode") == "constant":
                    sound = operand["value"]
                    if tag in ROOM_TAGS:
                        rooms[sound][room] += 1
                    else:
                        globals_[sound].add((script, room))
            for value in node.values():
                walk(value, room, tag, script)
        elif isinstance(node, list):
            for value in node:
                walk(value, room, tag, script)

    walk(document)
    return rooms, {sound: [{"script": script, "stored_in_room": stored}
                           for script, stored in sorted(scripts, key=lambda item: (item[0] is None, item))
                           if script is not None]
                   for sound, scripts in globals_.items()}


def audit_script_starts(source, descumm):
    """Disassemble room, object and global scripts with descumm and collect sound starts."""
    from .script_relationships import audit_global_scripts, audit_object_scripts, audit_room_scripts

    return script_sound_starts([audit(source, descumm) for audit in
                                (audit_room_scripts, audit_object_scripts, audit_global_scripts)])


def playable_midi(data):
    """Return Windows-playable MIDI bytes and the number of sequences in the original.

    MI2 stores format-2 MIDI (independent sequences), which the Windows
    sequencer refuses. The first sequence is rewritten as format 0.
    """
    if data[:4] != b"MThd" or int.from_bytes(data[4:8], "big") != 6:
        raise ValueError("Not a standard MIDI file")
    fmt, tracks, division = (int.from_bytes(data[at:at + 2], "big") for at in (8, 10, 12))
    if fmt != 2:
        return data, tracks
    cursor = 14
    if data[cursor:cursor + 4] != b"MTrk":
        raise ValueError("MIDI file has no track after its header")
    length = int.from_bytes(data[cursor + 4:cursor + 8], "big")
    track = data[cursor:cursor + 8 + length]
    header = b"MThd" + (6).to_bytes(4, "big") + (0).to_bytes(2, "big") + (1).to_bytes(2, "big") + division.to_bytes(2, "big")
    return header + track, tracks


def _varlen(data, cursor):
    value = 0
    while True:
        byte = data[cursor]
        cursor += 1
        value = (value << 7) | (byte & 0x7F)
        if byte < 0x80:
            return value, cursor


def midi_duration(data):
    """Seconds until the last event of the longest track (format 0 or 1, PPQN timing)."""
    division = int.from_bytes(data[12:14], "big")
    if division & 0x8000 or not division:
        raise ValueError("Only PPQN-timed MIDI is supported")
    cursor, tracks = 14, []
    while cursor + 8 <= len(data) and data[cursor:cursor + 4] == b"MTrk":
        length = int.from_bytes(data[cursor + 4:cursor + 8], "big")
        tracks.append(data[cursor + 8:cursor + 8 + length])
        cursor += 8 + length
    tempo_changes, ends = [(0, 500000)], []
    for track in tracks:
        tick, at, status = 0, 0, None
        while at < len(track):
            delta, at = _varlen(track, at)
            tick += delta
            byte = track[at]
            if byte == 0xFF:
                kind = track[at + 1]
                length, at = _varlen(track, at + 2)
                if kind == 0x51 and length == 3:
                    tempo_changes.append((tick, int.from_bytes(track[at:at + 3], "big")))
                at += length
                if kind == 0x2F:
                    break
            elif byte in (0xF0, 0xF7):
                length, at = _varlen(track, at + 1)
                at += length
            else:
                if byte & 0x80:
                    status, at = byte, at + 1
                elif status is None:
                    raise ValueError("MIDI running status without a status byte")
                at += 1 if status & 0xF0 in (0xC0, 0xD0) else 2
        ends.append(tick)
    tempo_changes.sort()
    seconds, last_tick, tempo = 0.0, 0, tempo_changes[0][1]
    end = max(ends, default=0)
    for tick, value in tempo_changes:
        if tick > end:
            break
        seconds += (tick - last_tick) * tempo / division / 1e6
        last_tick, tempo = tick, value
    return seconds + (end - last_tick) * tempo / division / 1e6


def export_midi(source, folder):
    """Export every DOS MIDI rendition as a Windows-playable file. Returns {sound: [rows]}."""
    from .music import inventory as music_inventory

    folder.mkdir(parents=True, exist_ok=True)
    result = defaultdict(list)
    with TemporaryDirectory(prefix="scummbucket-midi-") as temporary:
        temporary = Path(temporary) / "inventory"
        music_inventory(source, temporary, set(range(1, 256)))
        inventory = json.loads((temporary / "inventory.json").read_bytes())
        for sound in inventory["sounds"]:
            for index, rendition in enumerate(sound.get("renditions", [])):
                tag = rendition.get("tag", "").strip()
                original = temporary / f"{sound['id']:03d}_{index:02d}.mid"
                if not original.exists():
                    continue
                data, sequences = playable_midi(original.read_bytes())
                name = f"{sound['id']}_{tag}.mid"
                (folder / name).write_bytes(data)
                result[sound["id"]].append({
                    "tag": tag, "file": name, "sequences": sequences,
                    "duration_seconds": round(midi_duration(data), 3),
                    "rendition_sha256": rendition.get("sha256")})
    return dict(result)


def _global_text(rows, names):
    parts = [f"script {row['script']}" + (f" stored with room {row['stored_in_room']} "
                                          f"({names.get(row['stored_in_room'], 'unnamed')})"
                                          if row.get("stored_in_room") is not None else "")
             for row in rows[:4]]
    return ("global " + ", ".join(parts) + (" …" if len(rows) > 4 else "")) if rows else ""


def _room_text(starts, names):
    return ", ".join(f"room {room} ({names.get(room, 'unnamed')})" for room in sorted(starts))


def build_labels(source, output, *, cue_map=None, implementation=None, scripts=None, script_starts=None,
                 edition="dos-vga", remaster_folder=None, vgmstream=None, include_midi=True):
    """Write ``music-labels.json`` (and ``midi/``) into ``output``. Returns the document."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    index = read_index(source)
    names = room_names(index)
    cues, implementation_rows = [], {}
    if cue_map or implementation:
        # Special Edition inputs are parked (docs/SPECIAL_EDITION_PARKED.md) and only loaded when given.
        from .special_edition_labels import parse_cue_map, parse_implementation, special_edition_row

        cues = parse_cue_map(cue_map) if cue_map else []
        implementation_rows = parse_implementation(implementation) if implementation else {}
    if isinstance(scripts, (str, Path)):
        scripts = json.loads(Path(scripts).read_bytes())
    if script_starts is not None:
        room_starts, global_starts = script_starts
    else:
        room_starts, global_starts = script_sound_starts(scripts) if scripts is not None else ({}, {})
    midi = {}
    if include_midi:
        midi_dir = output / "midi"
        if midi_dir.exists():
            shutil.rmtree(midi_dir)
        midi = export_midi(source, midi_dir)

    by_sound = defaultdict(lambda: {"original": [], "new": []})
    for row in cues:
        by_sound[row["sound"]][row["bank"]].append(row)

    sounds, overlay = {}, []
    for sound in sorted(set(by_sound) | set(room_starts) | set(global_starts) | set(midi)):
        new = [row for row in by_sound[sound]["new"] if not row["transition"]]
        original = [row for row in by_sound[sound]["original"] if not row["transition"]]
        starts = room_starts.get(sound, Counter())
        start_rooms = {room: count for room, count in starts.items() if room is not None}
        evidence, tags = [], []
        entry = {"rooms": [{"room": room, "name": names.get(room), "starts": count}
                           for room, count in sorted(start_rooms.items())],
                 "global_scripts": global_starts.get(sound, []),
                 "special_edition": [{"bank": row["bank"], "bank_file": row["bank_file"],
                                      "stream": row["stream"], "cue": row["cue"]}
                                     for row in original + new],
                 "implementation": implementation_rows.get(sound, []),
                 "midi": midi.get(sound, [])}
        if new:
            # Parked Special Edition naming: only reached when a cue map was supplied.
            row, display = special_edition_row(sound, new, start_rooms, global_starts.get(sound, []), names, edition)
            overlay.append(row)
            entry.update(display_name=display, status="named")
        elif start_rooms or global_starts.get(sound):
            where = "; ".join(filter(None, (_room_text(start_rooms, names),
                                            _global_text(global_starts.get(sound, []), names))))
            first = names.get(min(start_rooms)) if start_rooms else None
            display = f"Audio cue {sound}" + (f" · {first}" if first else "")
            evidence.append(f"DOS scripts start sound {sound}: {where}")
            overlay.append({"game": "monkey2", "edition": edition, "key": f"sound:{sound}",
                            "classification": "unclassified", "display_name": display,
                            "description": f"Started by DOS scripts in {where}.",
                            "tags": ["script context"], "evidence": evidence, "verification": "unverified"})
            entry.update(display_name=display, status="script_context")
        else:
            entry.update(status="no_context")
        sounds[str(sound)] = entry

    document = {
        "schema": SCHEMA, "game": "monkey2", "edition": edition,
        "sources": {"index_sha256": sha256(index).hexdigest(), "cue_map_sha256": _digest(cue_map),
                    "implementation_sha256": _digest(implementation),
                    "scripts_sha256": sha256(json.dumps(scripts, sort_keys=True).encode()).hexdigest()
                    if scripts is not None else ("descumm" if script_starts is not None else None)},
        "remaster": {"folder": str(remaster_folder) if remaster_folder else None,
                     "vgmstream": str(vgmstream) if vgmstream else None},
        "rooms": {str(room): name for room, name in sorted(names.items())},
        "sounds": sounds,
        "overlay": {"schema": OVERLAY_SCHEMA, "assets": overlay},
        "summary": dict(Counter(entry["status"] for entry in sounds.values()),
                        midi_files=sum(len(entry["midi"]) for entry in sounds.values())),
    }
    (output / "music-labels.json").write_text(json.dumps(document, indent=2), encoding="utf-8")
    return document


def load_labels(path):
    document = json.loads(Path(path).read_bytes())
    if document.get("schema") != SCHEMA:
        raise ValueError(f"Expected {SCHEMA}")
    return document


def _where(entry, names):
    rooms = {row["room"]: row["starts"] for row in entry.get("rooms", ())}
    return "; ".join(filter(None, (_room_text(rooms, names), _global_text(entry.get("global_scripts", []), names))))


def game_file_name(sound, entry, names):
    """A name made only from game-file facts: the sound number and where scripts start it."""
    rooms = [row for row in entry.get("rooms", ()) if row.get("name")]
    if rooms:
        return f"Audio cue {sound} · {rooms[0]['name']}"
    stored = [row["stored_in_room"] for row in entry.get("global_scripts", ())
              if row.get("stored_in_room") is not None and names.get(row["stored_in_room"])]
    if stored:
        return f"Audio cue {sound} · global script, {names[stored[0]]}"
    return f"Audio cue {sound}"


def game_file_view(document):
    """The labels with every Special Edition-derived field removed (the Workbench default).

    Names, descriptions and statuses are rebuilt from the game files (script starts, room names,
    MIDI renditions). The stored document is not changed; its Special Edition fields stay in the
    generated file for the opt-in (docs/SPECIAL_EDITION_PARKED.md).
    """
    names = {int(room): name for room, name in document.get("rooms", {}).items()}
    sounds, overlay = {}, []
    for number, entry in document.get("sounds", {}).items():
        entry = dict(entry, special_edition=[], implementation=[])
        entry.pop("display_name", None)
        where = _where(entry, names)
        if where:
            name = game_file_name(int(number), entry, names)
            entry.update(display_name=name, status="script_context")
            overlay.append({"game": document["game"], "edition": document["edition"], "key": f"sound:{number}",
                            "classification": "unclassified", "display_name": name,
                            "description": f"Started by DOS scripts in {where}.",
                            "tags": ["script context"],
                            "evidence": [f"SCRIPT-STATIC ALIGNED: DOS scripts start sound {number}: {where}"],
                            "verification": "unverified"})
        else:
            entry["status"] = "no_context"
        sounds[number] = entry
    if document.get("game") == "monkey":
        # MI1 sounds are named by workbench_descriptions.mi1_sound_overlay; its stored overlay (built by
        # mi1_music from game files only) is kept as it is.
        overlay = list(document.get("overlay", {}).get("assets", ()))
    view = dict(document, sounds=sounds, remaster={"folder": None, "vgmstream": None},
                overlay={"schema": OVERLAY_SCHEMA, "assets": overlay})
    view.pop("special_edition", None)
    return view

