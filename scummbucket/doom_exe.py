"""Reads the animation data out of the owner's own DOS ``DOOM.EXE`` or ``DOOM2.EXE`` (no Tk, no pictures).

A WAD holds a sprite's pictures; the order they play in and for how long are tables in the game program. This reader finds those tables by
their shape, so that it needs no addresses per version. Nothing of them is copied into this project: they are read from the owner's file
each time. The program is never run and never written.
"""

from collections import defaultdict, namedtuple
from hashlib import sha256
from pathlib import Path
import re
import struct
from zipfile import BadZipFile, ZipFile

from .doom_wad import WadError, find_wad

TICS_PER_SECOND = 35
MAX_BYTES = 8 * 1024 * 1024
PROGRAMS = {"doom": "doom.exe", "freedoom1": "doom.exe", "doom2": "doom2.exe", "freedoom2": "doom2.exe"}
BRIGHT, MISSILE = 0x8000, 0x10000
STATE, THING, WEAPON, CYCLE = struct.Struct("<IIiIIii"), struct.Struct("<23i"), struct.Struct("<6i"), struct.Struct("<i9s9si")

State = namedtuple("State", "sprite frame bright tics next")
Thing = namedtuple("Thing", "number spawn see pain melee missile death gib raising flags")
Weapon = namedtuple("Weapon", "up down ready attack flash")
Cycle = namedtuple("Cycle", "texture first last tics")            # an animated floor (or wall): names of its first and last picture
Program = namedtuple("Program", "states things weapons cycles source")
Step = namedtuple("Step", "sprite frame tics bright")             # tics is None for a picture that stays
Action = namedtuple("Action", "name steps loop")                  # steps run once; ``loop``: then again from the first
CYCLES = ("Stand", "Walk", "Idle", "In flight", "Ready")


def _runs(data, record, good, least):
    """The longest run of back-to-back records that all pass ``good``, as ``(offset, rows)``; None when shorter than ``least``."""
    best = None
    for phase in range(0, record.size, 4):
        start, rows = phase, []
        for at in range(phase, len(data) - record.size + 1, record.size):
            row = record.unpack_from(data, at)
            if good(row):
                if not rows:
                    start = at
                rows.append(row)
            else:
                if len(rows) >= least and (best is None or len(rows) > len(best[1])):
                    best = start, rows
                rows = []
        if len(rows) >= least and (best is None or len(rows) > len(best[1])):
            best = start, rows
    return best


def _names(data):
    at = data.find(b"TROO\0")
    names = []
    while at >= 0 and re.fullmatch(rb"[A-Z0-9]{4}\0", data[at:at + 5]):
        names.append(data[at:at + 4].decode())
        at += 8
    if len(names) < 50:
        raise WadError("no list of Doom sprite names in this program")
    return names


def _cycles(data):
    found, at = [], data.find(b"NUKAGE3\0") - 4
    while at >= 0 and at + CYCLE.size <= len(data):
        texture, last, first, tics = CYCLE.unpack_from(data, at)
        if texture not in (0, 1) or not 0 < tics < 1000:
            break
        found.append(Cycle(bool(texture), *(name.partition(b"\0")[0].decode("latin-1").upper() for name in (first, last)), tics))
        at += CYCLE.size
    return tuple(found)


def read_program(data, label):
    """The ``Program`` in the bytes of a DOS Doom executable. ``WadError`` when its tables are not found."""
    if data[:2] != b"MZ":
        raise WadError(f"{label} is not a DOS program")
    names = _names(data)
    # The first record is the empty state. Unused bytes around the table can look like states, but not with real pictures and links.
    found = _runs(data, STATE, lambda row: row[0] < len(names) and row[1] & ~BRIGHT < 29 and -1 <= row[2] <= 1000 and row[4] < 2000, 300)
    if found is None:
        raise WadError(f"no Doom animation table was found in {label}")
    states = tuple(State(names[row[0]], row[1] & ~BRIGHT, bool(row[1] & BRIGHT), row[2], row[4]) for row in found[1])
    if any(state.next >= len(states) for state in states):
        raise WadError(f"the animation table in {label} points outside itself")
    count = len(states)

    def thing(row):
        return (-1 <= row[0] < 10000 and 0 <= row[1] < count and 0 < row[2] <= 100000
                and all(0 <= row[place] < count for place in (3, 7, 10, 11, 12, 13, 22)) and 0 <= row[6] < 256)

    things = _runs(data, THING, thing, 50)
    if things is None:
        raise WadError(f"no Doom object table was found in {label}")

    def weapon(row):
        return (0 <= row[0] <= 5 and all(0 < state < count for state in row[1:5]) and 0 <= row[5] < count
                and len({states[state].sprite for state in row[1:4]}) == 1 and len(set(row[1:5])) == 4)

    weapons = _runs(data, WEAPON, weapon, 7)
    return Program(states, tuple(Thing(row[0], row[1], row[3], row[7], row[10], row[11], row[12], row[13], row[22], row[21])
                                 for row in things[1]),
                   tuple(Weapon(*row[1:]) for row in weapons[1]) if weapons else (), _cycles(data),
                   {"label": label, "size": len(data), "sha256": sha256(data).hexdigest()})


def find_program(source, game):
    """The matching EXE beside the WAD in what the user picked, as ``(bytes, label)``, or None."""
    wanted = PROGRAMS.get(game)
    found = find_wad(source)
    if wanted is None or found is None:
        return None
    path, member = found
    if member is None:
        for other in sorted(path.parent.iterdir()):
            if other.name.lower() == wanted and other.is_file():
                if other.stat().st_size > MAX_BYTES:
                    raise WadError(f"{other} is too large for a DOS Doom program")
                return other.read_bytes(), str(other)
        return None
    try:
        with ZipFile(path) as package:
            folder = member.rpartition("/")[0]
            for info in package.infolist():
                if info.filename.rpartition("/")[0] == folder and info.filename.rpartition("/")[2].lower() == wanted:
                    if info.file_size > MAX_BYTES:
                        raise WadError(f"{info.filename} is too large for a DOS Doom program")
                    return package.read(info), f"{path}!{info.filename}"
    except BadZipFile:
        pass
    return None


# --- animations ------------------------------------------------------------------------------------------------------

def _follow(states, start, stops):
    """``(steps, back, visited)`` from a state until it stays, ends, repeats or runs into the start of another action.

    ``back`` is ``(state, step number)`` that the sequence returns to, or None."""
    steps, seen, at, back = [], {}, start, None
    while at:
        if at in seen:
            back = at, seen[at]
            break
        if at in stops and at != start:
            break
        state = states[at]
        seen[at] = len(steps)
        if state.tics:
            steps.append(Step(state.sprite, state.frame, None if state.tics < 0 else state.tics, state.bright))
        if state.tics < 0:
            break
        at = state.next
    return tuple(steps), back, set(seen)


def _roles(thing):
    if thing.see and not thing.flags & MISSILE:
        attack = "Attack" if thing.melee == thing.missile or not (thing.melee and thing.missile) else None
        return (("Stand", thing.spawn), ("Walk", thing.see), ("Pain", thing.pain), (attack or "Close attack", thing.melee),
                (attack or "Ranged attack", thing.missile), ("Death", thing.death), ("Death in pieces", thing.gib),
                ("Rise again", thing.raising))
    if thing.flags & MISSILE:
        return ("In flight", thing.spawn), ("Impact", thing.death)
    return (("Idle", thing.spawn), ("Pain", thing.pain), ("Destroyed", thing.death))


def actions(program):
    """``{sprite: [Action]}`` in the game's own order and timing: named ones first, then sequences only the program's code starts."""
    result, used, known = defaultdict(list), {0}, defaultdict(set)

    def add(sprite, name, start, stops):
        steps, back, seen = _follow(program.states, start, stops)
        used.update(seen)
        if back and name in CYCLES:
            steps = steps[back[1]:]         # a one-time start before the cycle, as the Arachnotron has, is left out
        loop = back is not None and (name in CYCLES or not back[1])
        # The same pictures under two names are one animation; monsters keep an action of one picture, because it has a name.
        if not steps or steps in known[sprite] or name is None and len({step[:2] for step in steps}) < 2:
            return
        if name in ("Idle", "In flight", "Impact", "Ready", "Muzzle flash") and len({step[:2] for step in steps}) < 2:
            return
        known[sprite].add(steps)
        names = {action.name for action in result[sprite]}
        base, number = name or "Other sequence", 2
        if name is None:
            base = "Other sequence 1"
        title = "Effect" if base == "Idle" and not loop else base
        while title in names:
            title = f"{'Effect' if base == 'Idle' and not loop else name or 'Other sequence'} {number}"
            number += 1
        result[sprite].append(Action(title, steps, loop))

    # Monsters first, so that a corpse used as decoration does not take the name of the monster's own animation.
    for thing in sorted(program.things, key=lambda thing: not thing.see):
        roles = [(name, start) for name, start in _roles(thing) if start]
        if thing.see and not thing.pain and not thing.death:        # an invisible helper object that borrows a monster's picture
            for _, start in roles:
                used.update(_follow(program.states, start, ())[2])
            continue
        stops = {start for _, start in roles}
        cycles = {start: back[0] for name, start in roles if name in CYCLES and (back := _follow(program.states, start, stops)[1])}
        for name, start in roles:
            others = {state for role, state in cycles.items() if role != start}
            add(program.states[thing.spawn].sprite, name, start, stops | others)
    for weapon in program.weapons:
        stops = {weapon.up, weapon.down, weapon.ready, weapon.attack}
        used.update((weapon.up, weapon.down))
        add(program.states[weapon.ready].sprite, "Ready", weapon.ready, stops)
        add(program.states[weapon.ready].sprite, "Fire", weapon.attack, stops)
        if weapon.flash:
            add(program.states[weapon.flash].sprite, "Muzzle flash", weapon.flash, stops)
    left = [number for number in range(len(program.states)) if number not in used]
    followed = {program.states[number].next for number in left if program.states[number].next != number}
    for number in [number for number in left if number not in followed] + left:
        if number not in used:
            add(program.states[number].sprite, None, number, used - {number})
    return dict(result)
