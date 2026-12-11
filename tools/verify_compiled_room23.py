"""Validate the compiled compositor against the private Room 23 walk fixture."""
import argparse
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from PIL import Image

from scummbucket.compiled_scene import Frame, Scene, Sequence
from scummbucket.costume_playback import pose_png
from scummbucket.inspector import chunks
from scummbucket.object_images import _decode_zplane
from scummbucket.palette_probe import decode_room_background_indexed
from scummbucket.scene_compile import INDEX_PALETTE, linked_costumes, read_archive, read_costume
from scummbucket.scene_verify import compare_frame


def verify(root):
    archive, data = read_archive(root / "GAMES/MonkeyIsland2_DOS_VGA")
    evidence = (root / "REPORTS/Room23/walk-20261110-a.json").read_bytes()
    if sha256(evidence).hexdigest() != "ab34f9c0ccbac98561494e4014addc5fb7a84258eaa5d577556e2bae129f9550":
        raise ValueError("Unexpected Room 23 walk manifest")
    poses = json.loads(evidence)["frames"]
    room = next(row for row in archive["scene_inventory"]["rooms"] if row["room_id"] == 23)
    bg = decode_room_background_indexed(
        data, room_offset=room["room_offset"], room_length=room["room_size"])
    size = bg["width"], bg["height"]
    if size != (320, 144):
        raise ValueError("Unexpected Room 23 geometry")
    area = size[0] * size[1]
    offset = bg["source"]["im00_offset"]
    end = offset + int.from_bytes(data[offset + 4:offset + 8], "big")
    plane, = (c for c in chunks(data, offset + 8, end, "Room 23") if c.tag == "ZP02")
    mask = Image.frombytes("L", size, _decode_zplane(data, plane, width=size[0], height=size[1]))
    costume = read_costume(data, linked_costumes(archive)[1])
    counts = {"control": 0, "normal": 0, "disabled_mask": 0}
    timed_frames = {"control": [], "normal": []}
    for pose in poses:
        limbs, facing = pose["limbs"], pose["facing"]
        if pose["moving"]:
            limbs = costume.drawn_walk_positions(pose["frame"], facing, limbs)
        if pose["plane"] not in (0, 2):
            raise ValueError("Unexpected Room 23 clipping plane")
        for mode in ("control", "normal"):
            capture = (root / f"CAPTURES/Room23/walk-20261110-a-{mode}"
                       / f"engine-{pose['id']:03}.bin").read_bytes()
            if sha256(capture).hexdigest() != pose[mode]["engine"]:
                raise ValueError(f"Capture hash differs for {mode}/{pose['id']}")
            raw = capture.split(b"\nDATA\n", 1)[1]
            palette, back, front = raw[2304:3072], raw[3072:3072 + area], raw[3072 + area:3072 + 2 * area]
            if back != bg["indexed_pixels"]:
                raise ValueError(f"Indexed background differs for {mode}/{pose['id']}")

            def rgba(indices):
                image = Image.frombytes("P", size, indices)
                image.putpalette(palette)
                return image.convert("RGBA")

            png, anchor = pose_png(costume, limbs, facing, INDEX_PALETTE)
            with Image.open(BytesIO(png)) as sprite:
                indexed = Image.frombytes("P", sprite.size, sprite.getchannel("R").tobytes())
                indexed.info["scummbucket_alpha"] = sprite.getchannel("A")
                sequence = Sequence((Frame(indexed, tuple(anchor), 1, "room"),), (1,))
            foreground = mask if mode == "normal" and pose["plane"] == 2 else None
            state = (pose[mode]["present_ms"], sequence, (pose["x"], pose["y"]),
                     0, 100, 0, False, True, foreground, 0)
            timed_frames[mode].append((state, palette, rgba(front)))

    first_mismatch = {"control": None, "normal": None}
    background = Image.frombytes("P", size, bg["indexed_pixels"])
    for mode, frames in timed_frames.items():
        origin = frames[0][0][0]
        times = tuple(state[0] - origin for state, _, _ in frames)
        if tuple(sorted(set(times))) != times:
            raise ValueError(f"Reference times must increase for {mode}")
        states = tuple((time, *state[1:]) for time, (state, _, _) in zip(times, frames))
        scene = Scene(background, (0, 0), size, times[-1] + 1, (("actor", times, states),),
                      times, tuple(palette for _, palette, _ in frames), True)
        unmasked = replace(scene, entities=(("actor", times, tuple(
            (*state[:8], None, state[9]) for state in states)),))
        for time, state, (_, _, reference) in zip(times, states, frames):
            comparison = compare_frame(scene.frame_at(time), reference)
            counts[mode] += comparison["mismatches"]
            if comparison["mismatches"] and first_mismatch[mode] is None:
                first_mismatch[mode] = {"time_ms": time, **comparison}
            if state[8] is not None:
                counts["disabled_mask"] += compare_frame(unmasked.frame_at(time), reference)["mismatches"]
    return {"frames_per_mode": len(poses), "background_indices_checked": len(poses) * area * 2,
            "rgba_pixels_checked": len(poses) * area * 2, "mismatches": counts,
            "first_mismatch": first_mismatch}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    result = verify(parser.parse_args().fixture)
    print(json.dumps(result, indent=2))
    counts = result["mismatches"]
    raise SystemExit(2 if counts["control"] or counts["normal"] or not counts["disabled_mask"] else 0)
