"""PARKED: Special Edition cue tables for naming DOS sounds (see docs/SPECIAL_EDITION_PARKED.md).

Moved out of ``music_labels`` so a normal game-files import and the default Workbench never load
it. ``music_labels.build_labels`` imports it only when a cue map or implementation table is given
(``scummbucket music-labels --cue-map … --implementation …``). The Workbench shows what it adds only
with the "Show Special Edition media (parked)" opt-in.

The Special Edition keys its music by the original DOS sound numbers (``track177`` and
``mx177_SE_FatCreepBridge_lp`` both belong to DOS sound 177).
"""

from collections import defaultdict
import csv
import re

ORIGINAL_CUE = re.compile(r"track(?P<sound>\d+)(?:_(?P<part>T?\d+))?$")
NEW_CUE = re.compile(r"mx(?P<sound>\d+)_SE_(?P<name>[A-Za-z0-9]+)(?P<rest>(?:_[A-Za-z0-9]+)*)$")
TAG = "special-edition-derived"


def humanize(name):
    """FatCreepBridge -> Fat Creep Bridge; Dread01 -> Dread."""
    base = re.sub(r"\d+$", "", name) or name
    words = re.findall(r"[A-Z]+(?=[A-Z][a-z]|\b|\d)|[A-Z]?[a-z]+|[A-Z]+|\d+", base)
    return " ".join(words) or base


def parse_cue_map(path):
    """Read a Special Edition cue map (columns Bank, Stream, CueName)."""
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if not {"Bank", "Stream", "CueName"} <= row.keys():
                raise ValueError("Cue map needs Bank, Stream and CueName columns")
            bank = row["Bank"].strip()
            kind = ("original" if bank.casefold().startswith("musicoriginal") else
                    "new" if bank.casefold().startswith("musicnew") else None)
            cue = row["CueName"].strip()
            match = (ORIGINAL_CUE if kind == "original" else NEW_CUE).fullmatch(cue) if kind else None
            if not match:
                continue
            transition = ("T" in (match.groupdict().get("part") or "")
                          or any(token.startswith("T") for token in (match.groupdict().get("rest") or "").split("_")))
            rows.append({"bank": kind, "bank_file": bank, "stream": int(row["Stream"]), "cue": cue,
                         "sound": int(match["sound"]), "transition": transition,
                         "name": match.groupdict().get("name")})
    return rows


def parse_implementation(path):
    """Read MI2_MUSIC_IMPLEMENTATION.csv rows keyed by DOS sound number."""
    result = defaultdict(list)
    with open(path, newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            value = {key: (text or "").strip() for key, text in row.items() if key}
            match = ORIGINAL_CUE.fullmatch(value.get("CUE_NAME", ""))
            if match:
                result[int(match["sound"])].append({
                    "cue": value["CUE_NAME"], "transition": value.get("Transition_Type", ""),
                    "bar_length": value.get("Bar_Length", ""), "offset": value.get("Offset", ""),
                    "bars_total": value.get("Bars_Total", ""), "loop_to": value.get("Loop_To", "")})
    return dict(result)


def _cue_display(rows):
    bases = []
    for row in rows:
        label = humanize(row["name"])
        if label not in bases:
            bases.append(label)
    return " / ".join(bases[:3]) + (" / …" if len(bases) > 3 else "")



def special_edition_row(sound, new, start_rooms, global_rows, names, edition):
    """Overlay row naming ``sound`` from its Special Edition cues. Returns ``(row, display name)``."""
    from .music_labels import _global_text, _room_text

    evidence, tags = [], []
    display = _cue_display(new)
    evidence.extend(f"Special Edition cue {row['cue']} ({row['bank_file']} stream {row['stream']})"
                    for row in new[:4])
    tags = ["music", "special edition name", TAG]
    words = {word.casefold() for row in new for word in re.findall(r"[A-Z][a-z]+", row["name"])}
    matching = sorted(room for room in start_rooms
                      if names.get(room) and set(re.split(r"[^a-z]+", names[room].casefold())) & words)
    if start_rooms:
        evidence.append(f"DOS room scripts start sound {sound} in {_room_text(start_rooms, names)}")
    if global_rows:
        evidence.append(f"DOS global scripts start sound {sound}: {_global_text(global_rows, names)}")
    stored = sorted({row["stored_in_room"] for row in global_rows if row.get("stored_in_room") is not None})
    stored_matching = [room for room in stored if room not in matching and names.get(room)
                       and set(re.split(r"[^a-z]+", names[room].casefold())) & words]
    if matching:
        evidence.append(f"Room name agrees with the cue name: {_room_text(matching, names)}")
        tags.append("room name agrees")
    if stored_matching:
        evidence.append("Storage room of the starting global script agrees with the cue name: "
                        + _room_text(stored_matching, names))
        if "room name agrees" not in tags:
            tags.append("storage room name agrees")
    context = []
    if start_rooms:
        context.append(f"Started by DOS room scripts in {_room_text(start_rooms, names)}.")
    if global_rows:
        context.append(f"Started by DOS {_global_text(global_rows, names)}.")
    description = (f"Special Edition name for DOS sound {sound}. "
                   + (" ".join(context) if context else
                      "No DOS script starts it with a fixed number; the name rests on the "
                      "Special Edition tables."))
    row = {"game": "monkey2", "edition": edition, "key": f"sound:{sound}",
           "classification": "music", "display_name": f"{display} (cue {sound})",
           "description": description, "tags": tags, "evidence": evidence, "verification": "suggested"}
    return row, display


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
