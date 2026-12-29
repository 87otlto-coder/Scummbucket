"""Moving previews of Doom sprites, as one-entity compiled scenes.

The WAD holds the frames only; their order and timing are in the game program. Every sequence here is therefore AUTHORED: frames in
letter order, at one steady speed. The pictures and their positions around the sprite's origin are ARCHIVE DECODED.
"""

from collections import defaultdict, namedtuple
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image

FRAME_MS = 114              # AUTHORED: about 4 of the game's 35 steps a second
# Which way the sprite looks on screen at the four main view angles; the others are halfway between.
FACING = {1: " (front)", 3: " (facing right)", 5: " (back)", 7: " (facing left)"}
NOTE = "Frames ARCHIVE DECODED · order (by letter) and speed AUTHORED: the WAD does not hold the game's own"

Sequence = namedtuple("Sequence", "role group title loop frames")


def views_by_frame(rows):
    """``{(frame, angle): (lump, picture, mirrored)}`` for ``(lump, picture, views)`` rows of one sprite."""
    found = {}
    for lump, picture, views in rows:
        for mirrored, view in enumerate(views):
            found.setdefault(tuple(view), (lump, picture, bool(mirrored)))
    return found


def sequences(rows):
    """The sequences to offer: per view angle the first four frames as a loop and all frames once; frames without angles once.

    A sprite with frames without angles only, such as a torch, gets them as a loop."""
    found, by_angle, result = views_by_frame(rows), defaultdict(list), []
    for frame, angle in sorted(found):
        by_angle[angle].append(found[frame, angle])
    turning = {angle: frames for angle, frames in by_angle.items() if angle and len(frames) > 1}
    for angle, frames in turning.items():
        if len(frames) > 4:
            result.append(Sequence(f"bundle_first4_a{angle}", "First four frames, repeating", f"Angle {angle}{FACING.get(angle, '')}", True, frames[:4]))
    for angle, frames in turning.items():
        result.append(Sequence(f"bundle_all_a{angle}", "All frames with view angles", f"Angle {angle}{FACING.get(angle, '')}", len(frames) <= 4, frames))
    if len(by_angle[0]) > 1:
        result.append(Sequence("bundle_all_a0", "Frames without view angles", "All frames", not turning, by_angle[0]))
    return result


def package(sequence, *, name, png_of, sources, room):
    """The compiled scene ZIP of one sequence. ``png_of(lump, picture, mirrored)`` gives the frame's PNG bytes.

    The game draws a mirrored view in the same rectangle as the stored one, so the offset does not change (``r_things.c``,
    ENGINE-SOURCE BACKED)."""
    members, frames = {}, []

    def member(payload):
        digest = sha256(payload).hexdigest()
        members[f"data/{digest}.png"] = payload
        return {"path": f"data/{digest}.png", "sha256": digest}

    left = max(picture.left for _, picture, _ in sequence.frames)
    top = max(picture.top for _, picture, _ in sequence.frames)
    size = [max(1, max(picture.width - picture.left for _, picture, _ in sequence.frames) + left),
            max(1, max(picture.height - picture.top for _, picture, _ in sequence.frames) + top)]
    for lump, picture, mirrored in sequence.frames:
        frames.append({**member(png_of(lump, picture, mirrored)), "offset": [-picture.left, -picture.top], "duration_ms": FRAME_MS})
    blank = BytesIO()
    Image.new("RGBA", tuple(size)).save(blank, "PNG")
    provenance = {"kind": "doom-sprite", "sprite": name, "sequence": sequence.role, "loop": sequence.loop, "note": NOTE,
                  "frames": [{"lump": lump.name, "index": lump.index, "mirrored": mirrored} for lump, _, mirrored in sequence.frames]}
    spec = {"version": 5, "duration_ms": FRAME_MS * len(frames), "size": size, "camera": [0, 0],
            "source": {"archive": sources, "room_id": room["id"], "room_sha256": room["source_sha256"]},
            "palettes": {}, "background": member(blank.getvalue()), "occlusion_masks": {}, "motion": {},
            "sequences": {"s": {"provenance": provenance, "frames": frames}},
            "entities": [{"id": "sprite", "states": [{"at_ms": 0, "sequence": "s", "position": [left, top]}]}]}
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for path, payload in [("scene.json", json.dumps(spec).encode()), *members.items()]:
            archive.writestr(ZipInfo(path), payload)        # ZipInfo's fixed date keeps the bytes reproducible
    return output.getvalue()
