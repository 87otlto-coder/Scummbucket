"""Compare a prepared indexed capture against stateful viewport replay."""

import argparse
from collections import Counter
from copy import copy
import json
from pathlib import Path

from scummbucket.classic_costume import apply_depth
from scummbucket.classic_scale import paint_scaled
from scummbucket.indexed_viewport import IndexedViewport
from scummbucket.scene_compile import actor_palette, linked_costumes, read_archive, read_costume


WIDTH, HEIGHT = 320, 144
PIXELS = WIDTH * HEIGHT
MASK_SIZE = PIXELS // 8


def verify(archive, capture, room, *, fresh_viewport=False):
    inventory, data = read_archive(archive)
    links = linked_costumes(inventory)
    costumes = {}
    viewport = None
    prior_draws = set()
    counts = Counter(frames=0, exact_frames=0, mismatched_pixels=0, restores=0)
    differences = []
    backend_differences = []
    paths = sorted(capture.glob("engine-*.bin"), key=lambda path: int(path.stem.split("-")[1]))
    for path in paths:
        header, separator, payload = path.read_bytes().partition(b"DATA\n")
        lines = header.splitlines()
        if not separator or not lines[0].startswith(b"R23E1 "):
            raise ValueError(f"Invalid indexed capture frame {path.name}")
        top, depth_planes = map(int, lines[0].split()[5:7])
        text_planes = [line for line in lines if line.startswith(b"text_plane ")]
        if text_planes and text_planes != [b"text_plane 320 200 253"]:
            raise ValueError(f"Unexpected indexed text plane in {path.name}")
        surface_bytes = WIDTH * 200
        if len(payload) != 4 * 768 + 2 * PIXELS + depth_planes * MASK_SIZE + surface_bytes * (1 + bool(text_planes)):
            raise ValueError(f"Unexpected indexed capture payload size in {path.name}")
        if int(next(line for line in lines if line.startswith(b"scene ")).split()[1]) != room:
            viewport = None
            prior_draws.clear()
            continue
        camera_line = next(line for line in lines if line.startswith(b"camera ")).split()
        camera_center, camera = int(camera_line[1]), int(camera_line[3])
        background = payload[3072:3072 + PIXELS]
        reference = payload[3072 + PIXELS:3072 + 2 * PIXELS]
        masks_start = 3072 + 2 * PIXELS
        backend_start = masks_start + depth_planes * MASK_SIZE
        masks = payload[masks_start:backend_start]
        if not 0 <= top <= 200 - HEIGHT:
            raise ValueError(f"Viewport is outside the backend surface in {path.name}")
        backend = payload[backend_start + top * WIDTH:backend_start + top * WIDTH + PIXELS]
        backend_mismatch = sum(a != b for a, b in zip(reference, backend))
        counts["backend_exact_frames"] += not backend_mismatch
        counts["backend_mismatched_pixels"] += backend_mismatch
        if backend_mismatch:
            backend_differences.append({"frame": path.name, "pixels": backend_mismatch,
                                        "camera_center_x": camera_center, "viewport_origin_x": camera})

        if viewport is not None and camera != viewport.camera_x:
            counts["camera_changes"] += 1
        if viewport is None or fresh_viewport:
            viewport = IndexedViewport(WIDTH, HEIGHT, camera, background)
        elif camera != viewport.camera_x:
            shift = camera - viewport.camera_x
            viewport.scroll_to(camera)
            width = min(abs(shift), WIDTH)
            viewport.restore(WIDTH - width if shift > 0 else 0, 0, width, HEIGHT, -1, background)

        drawn = set()
        for line in lines:
            if line.startswith(b"restore "):
                at_camera, x, y, width, height, fill = map(int, line.split()[1:])
                if at_camera != camera:
                    raise ValueError(f"Restore precedes a camera change in {path.name}")
                viewport.restore(x, y, width, height, fill, background)
                counts["restores"] += 1
            elif line.startswith(b"draw_actor "):
                actor, x, y, depth, sx, sy, facing, resource, _, stopped, *fields = map(int, line.split()[1:])
                drawn.add(actor)
                if sx != sy or len(fields) != 48 or not 0 <= depth < depth_planes:
                    raise ValueError(f"Unsupported actor draw in {path.name}")
                if resource not in costumes:
                    costumes[resource] = read_costume(data, links[resource])
                costume = copy(costumes[resource])
                costume.palette = actor_palette(costume, {
                    str(i): color for i, color in enumerate(fields[16:16 + costume.colors]) if i
                })
                pose = [65535 if value == 65535 or stopped & (1 << i) else value & 32767
                        for i, value in enumerate(fields[:16])]
                before = bytes(viewport.pixels)
                paint_scaled(costume, viewport.pixels, WIDTH, x, y, facing, pose, sx)
                if depth:
                    viewport.pixels[:] = apply_depth(viewport.pixels, before,
                                                     masks[depth * MASK_SIZE:(depth + 1) * MASK_SIZE])
        counts["frames_omitting_a_prior_draw"] += bool(prior_draws - drawn)
        prior_draws = drawn
        if text_planes:
            text_offset = backend_start + surface_bytes + top * WIDTH
            text = payload[text_offset:text_offset + PIXELS]
            composed_mismatch = sum((base if overlay == 253 else overlay) != actual
                                    for base, overlay, actual in zip(viewport.pixels, text, backend))
            counts["text_plane_frames"] += 1
            counts["text_composite_exact_frames"] += not composed_mismatch
            counts["text_composite_mismatched_pixels"] += composed_mismatch
        mismatch = sum(a != b for a, b in zip(viewport.pixels, reference))
        counts.update(frames=1, exact_frames=not mismatch, mismatched_pixels=mismatch)
        if mismatch:
            differences.append({"frame": path.name, "pixels": mismatch})
    if not counts["frames"] or not counts["restores"]:
        raise ValueError("Capture has no room frames with restore evidence")
    return {"summary": dict(counts), "differences": differences, "backend_differences": backend_differences}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--room", required=True, type=int)
    parser.add_argument("--fresh-viewport", action="store_true", help="Reset to the back buffer before each frame")
    args = parser.parse_args()
    try:
        report = verify(args.archive, args.capture, args.room, fresh_viewport=args.fresh_viewport)
    except (OSError, KeyError, ValueError, StopIteration) as exc:
        parser.exit(2, f"Viewport replay failed: {exc}\n")
    print(json.dumps(report, indent=2))
    return 2 if report["differences"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
