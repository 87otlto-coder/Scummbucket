"""Moving previews of Doom sprites and moving floors, as one-entity compiled scenes.

A WAD holds the pictures only; their order and timing are in the game program. With the owner's own DOOM.EXE or DOOM2.EXE beside the WAD
(``doom_exe``) the animations are the game's own, ARCHIVE DECODED from that file. Without it, every sequence is AUTHORED: frames in letter
order, at one steady speed. The pictures and their positions around the sprite's origin are ARCHIVE DECODED either way.
"""

from collections import defaultdict, namedtuple
from hashlib import sha256
from io import BytesIO
from itertools import groupby
import json
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image

from .doom_exe import TICS_PER_SECOND

FRAME_MS = 114              # AUTHORED: about 4 of the game's 35 steps a second
HOLD_MS = 1000              # AUTHORED: how long a preview shows a picture that stays for good in the game, such as a dead body
# Which way the sprite looks on screen at the eight view angles.
VIEWS = {0: "One view", 1: "Front", 2: "Front, turned left", 3: "Facing left", 4: "Back, turned left", 5: "Back",
         6: "Back, turned right", 7: "Facing right", 8: "Front, turned right"}
NOTE = ("Frames ARCHIVE DECODED · order (by letter) and speed AUTHORED: the WAD does not hold the game's own. For those, keep the game's "
        "DOOM.EXE or DOOM2.EXE beside the WAD and import again")
GAME_NOTE = "Frames, order and speed ARCHIVE DECODED (from the WAD and the game program) · a picture that stays for good is held for 1 s (AUTHORED)"

Sequence = namedtuple("Sequence", "role group title loop frames")
Shown = namedtuple("Shown", "lump picture mirrored ms")


def views_by_frame(rows):
    """``{(frame, angle): (lump, picture, mirrored)}`` for ``(lump, picture, views)`` rows of one sprite."""
    found = {}
    for lump, picture, views in rows:
        for mirrored, view in enumerate(views):
            found.setdefault(tuple(view), (lump, picture, bool(mirrored)))
    return found


def sequences(rows):
    """AUTHORED sequences: per view angle the first four frames as a loop and all frames once; frames without angles once.

    A sprite with frames without angles only, such as a torch, gets them as a loop."""
    found, by_angle, result = views_by_frame(rows), defaultdict(list), []
    for frame, angle in sorted(found):
        by_angle[angle].append(Shown(*found[frame, angle], FRAME_MS))
    turning = {angle: frames for angle, frames in by_angle.items() if angle and len(frames) > 1}
    for angle, frames in turning.items():
        if len(frames) > 4:
            result.append(Sequence(f"bundle_first4_a{angle}", "First four frames, repeating", VIEWS[angle], True, frames[:4]))
    for angle, frames in turning.items():
        result.append(Sequence(f"bundle_all_a{angle}", "All frames with view angles", VIEWS[angle], len(frames) <= 4, frames))
    if len(by_angle[0]) > 1:
        result.append(Sequence("bundle_all_a0", "Frames without view angles", VIEWS[0], not turning, by_angle[0]))
    return result


def milliseconds(tics):
    """Whole milliseconds for each number of tics; the rounding never adds up over the sequence."""
    at = [round(sum(tics[:place]) * 1000 / TICS_PER_SECOND) for place in range(len(tics) + 1)]
    return [after - before for before, after in zip(at, at[1:])]


def game_sequences(actions, found):
    """``(sequences, missing)`` for one sprite's ``doom_exe.Action`` rows, per view angle.

    ``found`` maps ``(sprite, frame, angle)`` to ``(lump, picture, mirrored)``. An action with a picture that the WAD lacks is not built;
    ``missing`` names it."""
    result, missing = [], []
    for action in actions:
        steps = [(key, list(group)) for key, group in groupby(action.steps, key=lambda step: (step.sprite, step.frame, step.tics is None))]
        tics = [sum(step.tics or 0 for step in group) for _, group in steps]
        lengths = [HOLD_MS if key[2] else length for (key, _), length in zip(steps, milliseconds(tics))]
        pictures = [key[:2] for key, _ in steps]
        angles = [angle for angle in range(1, 9) if any((*picture, angle) in found for picture in pictures)] or [0]
        slug = "".join(letter if letter.isalnum() else "_" for letter in action.name.lower())
        for angle in angles:
            frames = [found.get((*picture, angle)) or found.get((*picture, 0)) for picture in pictures]
            if None in frames:
                missing.append(f"{action.name}, {VIEWS[angle].lower()}")
                continue
            result.append(Sequence(f"bundle_{slug}_a{angle}", action.name, VIEWS[angle], action.loop,
                                   [Shown(*frame, ms) for frame, ms in zip(frames, lengths)]))
    return result, missing


def package(sequence, *, name, png_of, sources, room, note, kind="doom-sprite"):
    """The compiled scene ZIP of one sequence. ``png_of(lump, picture, mirrored)`` gives the frame's PNG bytes.

    The game draws a mirrored view in the same rectangle as the stored one, so the offset does not change (``r_things.c``,
    ENGINE-SOURCE BACKED)."""
    members, frames = {}, []

    def member(payload):
        digest = sha256(payload).hexdigest()
        members[f"data/{digest}.png"] = payload
        return {"path": f"data/{digest}.png", "sha256": digest}

    left = max(picture.left for _, picture, *_ in sequence.frames)
    top = max(picture.top for _, picture, *_ in sequence.frames)
    size = [max(1, max(picture.width - picture.left for _, picture, *_ in sequence.frames) + left),
            max(1, max(picture.height - picture.top for _, picture, *_ in sequence.frames) + top)]
    for lump, picture, mirrored, ms in sequence.frames:
        frames.append({**member(png_of(lump, picture, mirrored)), "offset": [-picture.left, -picture.top], "duration_ms": ms})
    blank = BytesIO()
    Image.new("RGBA", tuple(size)).save(blank, "PNG")
    provenance = {"kind": kind, "sprite": name, "sequence": sequence.role, "loop": sequence.loop, "note": note,
                  "frames": [{"lump": lump.name, "index": lump.index, "mirrored": mirrored} for lump, _, mirrored, _ in sequence.frames]}
    spec = {"version": 5, "duration_ms": sum(frame["duration_ms"] for frame in frames), "size": size, "camera": [0, 0],
            "source": {"archive": sources, "room_id": room["id"], "room_sha256": room["source_sha256"]},
            "palettes": {}, "background": member(blank.getvalue()), "occlusion_masks": {}, "motion": {},
            "sequences": {"s": {"provenance": provenance, "frames": frames}},
            "entities": [{"id": "sprite", "states": [{"at_ms": 0, "sequence": "s", "position": [left, top]}]}]}
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path, payload in [("scene.json", json.dumps(spec).encode()), *members.items()]:
            archive.writestr(ZipInfo(path), payload)        # ZipInfo's fixed date keeps the bytes reproducible
    return output.getvalue()
