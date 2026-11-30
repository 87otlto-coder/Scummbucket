"""Compare multi-actor draws with uniform native scaling in private ScummVM R23E1 captures."""
import argparse
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, ImageChops

from scummbucket.classic_scale import paint_scaled

from scummbucket.compiled_scene import Frame, Scene, Sequence
from scummbucket.costume_playback import pose_png
from scummbucket.scene_compile import actor_palette, linked_costumes, read_archive, read_costume
from scummbucket.scene_verify import compare_frame


def verify(archive, capture, *, retain_draws=True):
    report, data = read_archive(archive)
    links = linked_costumes(report)
    counts = {"frames": 0, "mismatches": 0, "reversed_mismatches": 0, "skipped_scaled": 0}
    rooms = {}
    failed_frames = []
    retained_frames = 0
    previous_context = None
    previous_frame = None
    last_draws = {}
    for path in sorted(capture.glob("engine-*.bin"), key=lambda f: int(f.stem.split("-")[1])):
        header, payload = path.read_bytes().split(b"\nDATA\n", 1)
        lines = header.splitlines()
        token = lines[0].split()
        frame = int(token[1])
        records = [list(map(int, line.split()[1:])) for line in lines if line.startswith(b"draw_actor ")]
        if any(len(row) != 58 for row in records):
            raise ValueError(f"Invalid actor draw record in {path.name}")
        room_line, = (line for line in lines if line.startswith(b"scene "))
        room = int(room_line.split()[1])
        camera, = (line.split() for line in lines if line.startswith(b"camera "))
        context = (room, tuple(camera[3:7]))
        if context != previous_context or previous_frame != frame - 1:
            last_draws.clear()
            previous_context = context
        previous_frame = frame
        visible = {int(line.split()[1]) for line in lines
                   if line.startswith(b"actor ") and line.split()[4] == b"1"}
        last_draws = {actor: row for actor, row in last_draws.items() if actor in visible}
        issued = {row[0] for row in records}
        retained = [row for actor, row in last_draws.items() if actor not in issued] if retain_draws else []
        last_draws.update((row[0], row) for row in records if row[0] in visible)
        if len(issued) < 2:
            continue
        if retained:
            retained_frames += 1
        records = retained + records
        if any(row[4] != row[5] or not 1 <= row[4] <= 255 for row in records):
            counts["skipped_scaled"] += 1
            continue
        if token[0] != b"R23E1" or camera[5:7] != [b"320", b"144"]:
            raise ValueError(f"Unsupported capture format or geometry: {path.name}")
        z_planes = int(token[6])
        size = (320, 144)
        area = 320 * 144
        stride = area // 8
        palette = payload[2304:3072]
        back = payload[3072:3072 + area]
        front = payload[3072 + area:3072 + 2 * area]
        masks_start = 3072 + 2 * area
        if len(payload) != masks_start + z_planes * stride + 320 * 200:
            raise ValueError(f"Invalid capture payload length: {path.name}")

        def rgba(indices):
            image = Image.frombytes("P", size, indices)
            image.putpalette(palette)
            return image.convert("RGBA")

        entities = []
        for order, row in enumerate(records):
            _, x, y, plane, scale, _, facing, cost, _, stopped = row[:10]
            if not 0 <= plane < z_planes:
                raise ValueError(f"Invalid actor clipping plane in {path.name}")
            costume = read_costume(data, links[cost])
            costume.palette = actor_palette(costume, {
                str(i): row[26 + i] for i in range(1, costume.colors)})
            positions = [65535 if stopped & (1 << i) else cursor
                         for i, cursor in enumerate(row[10:26])]
            if scale == 255:
                png, offset = pose_png(costume, positions, facing, palette)
                with Image.open(BytesIO(png)) as source:
                    sprite = source.convert("RGBA")
            else:
                black, white = bytearray(area), bytearray(bytes([255]) * area)
                for pixels in (black, white):
                    paint_scaled(costume, pixels, size[0], x, y, facing, positions, scale)
                alpha = ImageChops.invert(ImageChops.difference(
                    Image.frombytes("L", size, bytes(black)), Image.frombytes("L", size, bytes(white))))
                sprite = rgba(bytes(black))
                sprite.putalpha(alpha)
                x = y = 0
                offset = (0, 0)
            seq = Sequence((Frame(sprite, tuple(offset), 1),), (1,))
            start = masks_start + plane * stride
            mask = Image.frombytes("1", size, payload[start:start + stride]).convert("L") if plane else None
            entities.append((seq, (x, y), mask))

        backdrop, reference = rgba(back), rgba(front)

        def render(draws):
            rows = []
            for order, (seq, position, mask) in enumerate(draws):
                state = (0, seq, position, order, 100, 0, False, True, mask, 0)
                rows.append((str(order), (0,), (state,)))
            return Scene(backdrop, (0, 0), size, 1, tuple(rows)).frame_at(0)

        stats = rooms.setdefault(room, {"frames": 0, "exact": 0, "mismatches": 0,
                                        "order_controls": 0, "reversed_mismatches": 0,
                                        "scaled_frames": 0, "scaled_exact": 0})
        comparison = compare_frame(render(entities), reference)
        normal = comparison["mismatches"]
        if normal:
            failed_frames.append({"frame": frame, "room": room,
                                  "visible_without_draw": sorted(visible - issued),
                                  **comparison})
        reverse = compare_frame(render(reversed(entities)), reference)["mismatches"]
        counts["frames"] += 1
        counts["mismatches"] += normal
        counts["reversed_mismatches"] += reverse
        stats["frames"] += 1
        scaled = any(row[4] != 255 for row in records)
        stats["scaled_frames"] += scaled
        stats["scaled_exact"] += scaled and normal == 0
        stats["exact"] += normal == 0
        stats["mismatches"] += normal
        stats["order_controls"] += normal == 0 and reverse > 0
        stats["reversed_mismatches"] += reverse
    if not counts["frames"]:
        raise ValueError("No supported multi-actor frames")
    return {**counts, "rooms": rooms, "failed_frames": failed_frames, "retained_frames": retained_frames}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--no-retention", action="store_true", help="Discard prior draw state as a control")
    args = parser.parse_args()
    result = verify(args.archive, args.capture, retain_draws=not args.no_retention)
    print(json.dumps(result, indent=2))
    raise SystemExit(2 if result["mismatches"] else 0)
