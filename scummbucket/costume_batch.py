"""Export compact transparent classic COST previews with persistent cursor tracks."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from math import lcm
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .asset_batch import json_bytes, snapshot
from .asset_media import confined_path, publish_file
from .archive_v4 import V4Archive
from .classic_costume import ClassicCostume
from .compiled_scene import load_scene_spec
from .costume_playback import CostumePlayback, DIRECTION_SLOTS
from .inspector import chunks
from .object_images import MAX_PIXELS, encode_png
from .scene_compile import linked_costumes, read_archive


def preview_canvas(costume, facing, tracks):
    """Bound every visible limb without enumerating the joint animation period."""
    step = -1 if facing == 270 and not costume.force_right else 1
    left = top = 0
    right = bottom = 1
    min_x = max_x = min_y = max_y = 0
    drawable = False
    for limb, (_, cursors, _) in enumerate(tracks):
        movements = []
        for cursor in sorted(set(cursors)):
            decoded = costume.limb(limb, cursor)
            if decoded is None:
                movements.append((0, 0))
                continue
            _, cel = decoded
            movements.append((step * cel.move_x, -cel.move_y))
            if cel.slots and any(cel.slots):
                drawable = True
                x = step * cel.rel_x
                end_x = x + step * (cel.width - 1)
                left = min(left, min_x + min(x, end_x))
                right = max(right, max_x + max(x, end_x) + 1)
                top = min(top, min_y + cel.rel_y)
                bottom = max(bottom, max_y + cel.rel_y + cel.height)
        dx, dy = zip(*movements)
        min_x, max_x = min_x + min(dx), max_x + max(dx)
        min_y, max_y = min_y + min(dy), max_y + max(dy)
    if not drawable:
        raise ValueError("Selection has no drawable cels; supply initialization if it inherits limbs")
    size = right - left, bottom - top
    if size[0] * size[1] > MAX_PIXELS:
        raise ValueError("Costume preview bounds exceed supported pixel count")
    return size, (-left, -top)


# ScummVM Actor::initActor: init frame 1, stand frame 3. Walk and talk frames only rewrite
# the limbs they name, so the rest of the body comes from these.
ENGINE_BASE_FRAMES = (1, 3)


def _limb_plan(costume, animation, facing):
    """(drawn limbs, explicitly cleared limbs) for a non-empty slot, else None."""
    from .costume_playback import _limb_records

    slot = 4 * animation + DIRECTION_SLOTS[facing]
    if slot > costume.max_animation_slot:
        return None
    pointer = costume.table_start + 34 + 2 * slot
    if costume.data[pointer:pointer + 2] == b"\0\0":
        return None
    try:
        records = list(_limb_records(costume, animation, facing))
    except ValueError:
        return None
    return ({limb for limb, start, _ in records if start != 65535},
            {limb for limb, start, _ in records if start == 65535})


def engine_base_layers(costume, animation, facing):
    """Base poses the engine would already show when this animation starts.

    Init (1) and stand (3) layer under every other frame when the costume has a stand
    frame. A base that explicitly clears a limb the target draws is a full pose of its
    own (for example a body cel that already has a head), so it is skipped. Without a
    stand frame, a scene pose that draws the target's limbs plus the rest of the body
    is used instead, and nothing is layered when no such pose exists.
    """
    target = _limb_plan(costume, animation, facing)
    if target is None or animation == 1:
        return []
    drawn, _ = target
    bases = [frame for frame in ENGINE_BASE_FRAMES if frame != animation and (animation != 3 or frame == 1)]
    plans = {frame: _limb_plan(costume, frame, facing) for frame in bases}
    compatible = [frame for frame in bases if plans[frame] is not None and not plans[frame][1] & drawn]
    if animation == 3 or plans.get(3) is not None:
        return [{"animation": frame, "ticks": 0} for frame in compatible]
    if compatible:
        return [{"animation": frame, "ticks": 0} for frame in compatible]
    for frame in range(costume.max_animation_slot // 4 + 1):
        if frame in (animation, *ENGINE_BASE_FRAMES):
            continue
        plan = _limb_plan(costume, frame, facing)
        if plan is not None and drawn < plan[0] and not plan[1] & drawn:
            return [{"animation": frame, "ticks": 0}]
    return []


def costume_package(costume, raw, source, palette, provenance_source, animation, facing,
                    tick_ms, preview_ms, initialization, layering="explicit"):
    player = CostumePlayback(costume)
    for step in initialization:
        player.select(step["animation"], facing)
        player.seek_cursors([player.cursor_track(limb) for limb in range(16)], step["ticks"])
    player.select(animation, facing)
    tracks = [player.cursor_track(limb) for limb in range(16)]
    size, origin = preview_canvas(costume, facing, tracks)
    members = {
        "background.png": encode_png(*size, bytes(size[0] * size[1] * 4), rgba=True),
        "preview.clut": palette,
        "costume.cost": raw,
    }

    def reference(name):
        return {"path": name, "sha256": sha256(members[name]).hexdigest()}

    spec = {
        "version": 3,
        "source": provenance_source,
        "duration_ms": preview_ms,
        "background": reference("background.png"),
        "palettes": {"preview": reference("preview.clut")},
        "sequences": {"actor": {
            "costume": reference("costume.cost"),
            "costume_palette": list(costume.palette),
            "costume_tracks": [{"cursors": draw, "loop_start": repeat} for _, draw, repeat in tracks],
            "native_scale": 255,
            "palette": "preview",
            "facing": facing,
            "tick_ms": tick_ms,
            "provenance": {
                "costume_id": source["id"], "source_offset": source["source_offset"],
                "source_length": source["byte_length"], "sha256": reference("costume.cost")["sha256"],
                "animation": animation, "facing": facing, "palette_room": provenance_source["room_id"],
                "palette_source": provenance_source.get("palette_source", "fallback room"),
                **({"archive_member": source["source"]} if "source" in source else {}),
                "initialization": initialization,
                "layering": layering,
                "motion": ("loop" if lcm(*(len(draw) - repeat for _, draw, repeat in tracks)) > 1
                           else "play-once" if any(len(set(draw)) > 1 for _, draw, _ in tracks) else "still"),
                "intro_ticks": max(repeat for _, _, repeat in tracks),
                "period_ticks": lcm(*(len(draw) - repeat for _, draw, repeat in tracks)),
            },
        }},
        "entities": [{"id": "actor", "states": [{"at_ms": 0, "sequence": "actor", "position": list(origin)}]}],
    }
    load_scene_spec(spec, members.__getitem__)
    members["scene.json"] = json_bytes(spec)
    buffer = BytesIO()
    with ZipFile(buffer, "w") as zipfile:
        for name, data in sorted(members.items()):
            zipfile.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    return buffer.getvalue(), spec["sequences"]["actor"]["provenance"]


def export_costumes(archive, output, *, palette_room, tick_ms=100, preview_ms=6000,
                    costume_ids=(), initializers=(), engine_layers=True, storage_palettes=True, progress=None):
    if type(tick_ms) is not int or tick_ms < 1 or not 1 <= preview_ms <= 600_000:
        raise ValueError("Use a positive tick and a preview of at most 600000 ms")
    v4 = V4Archive.open(archive)
    palettes = {}
    if v4 is not None:
        links = {row["id"]: dict(row, source_offset=row["offset"], byte_length=row["size"],
                                 room_id=row.get("location"))
                 for row in v4.entries if row["kind"] == "costume" and row["status"] == "located"}
        room_rows = {row["id"]: row for row in v4.entries if row["kind"] == "room"}
        archive_sources = v4.sources

        def room_palette(room_id):
            row = room_rows.get(room_id)
            if row is None or row.get("status", "located") != "located":
                return None
            return v4.background(room_id)["initial_palette"], row["sha256"]
    else:
        report, data = read_archive(archive)
        links = linked_costumes(report)
        room_rows = {row["room_id"]: row for row in report["scene_inventory"]["rooms"]}
        archive_sources = report["sources"]

        def room_palette(room_id):
            row = room_rows.get(room_id)
            if row is None:
                return None
            offset, length = row["room_offset"], row["room_size"]
            cluts = [child for child in chunks(data, offset + 8, offset + length, str(archive))
                     if child.tag == "CLUT" and child.length == 776]
            if len(cluts) != 1:
                return None
            return data[cluts[0].offset + 8:cluts[0].end], sha256(data[offset:offset + length]).hexdigest()

    def palette_for(room_id, kind):
        if room_id not in palettes:
            try:
                palettes[room_id] = room_palette(room_id)
            except (KeyError, ValueError):
                palettes[room_id] = None
        found = palettes[room_id]
        if found is None:
            return None
        palette, digest = found
        return palette, {"archive": archive_sources, "room_id": room_id, "room_sha256": digest,
                         "palette_source": kind}

    fallback = palette_for(palette_room, "fallback room")
    if fallback is None:
        raise ValueError(f"Palette room {palette_room} has no usable CLUT")
    selected = sorted(set(costume_ids) or links.keys())
    if set(selected) - links.keys():
        raise ValueError("One or more costume IDs have no linked COST resource")
    overrides = {}
    for row in initializers:
        key = row["costume"], row["animation"], row["facing"]
        steps = row["steps"]
        if (key in overrides or key[0] not in selected or type(key[1]) is not int or key[1] < 0
                or key[2] not in DIRECTION_SLOTS or any(
                    type(s["animation"]) is not int or s["animation"] < 0
                    or type(s["ticks"]) is not int or s["ticks"] < 0 for s in steps)):
            raise ValueError(f"Invalid or duplicate initializer for {key}")
        overrides[key] = steps
    output = Path(output).resolve()
    folder = confined_path(output, "costumes")
    folder.mkdir(parents=True, exist_ok=True)
    rows, media = [], []
    for position, costume_id in enumerate(selected):
        if progress is not None:
            progress(position, len(selected))
        source = links[costume_id]
        start = source["source_offset"]
        source_data = v4.data[source["source"]] if v4 is not None else data
        raw = source_data[start:start + source["byte_length"]]
        try:
            costume = ClassicCostume(raw)
        except ValueError as exc:
            rows.append({"costume": costume_id, "status": "failed", "reason": str(exc)})
            continue
        # A costume is drawn with the CLUT of the room it is stored in when that room has one.
        stored = palette_for(source.get("room_id"), "storage room") if storage_palettes else None
        palette, provenance_source = stored or fallback
        for slot in range(costume.max_animation_slot + 1):
            animation, facing = slot // 4, tuple(DIRECTION_SLOTS)[slot % 4]
            init = overrides.pop((costume_id, animation, facing), None)
            layering = "explicit"
            if init is None:
                init = engine_base_layers(costume, animation, facing) if engine_layers else []
                layering = ("none" if not init else "engine-default"
                            if all(step["animation"] in ENGINE_BASE_FRAMES for step in init) else "inferred-pose")
            row = {"costume": costume_id, "animation": animation, "facing": facing}
            rows.append(row)
            pointer = costume.table_start + 34 + 2 * slot
            if costume.data[pointer:pointer + 2] == b"\0\0":
                row["status"] = "empty"
                if layering == "explicit" and init:
                    row.update(status="failed", reason="Initializer targets an empty animation slot")
                continue
            try:
                package, provenance = costume_package(costume, raw, source, palette, provenance_source,
                                                       animation, facing, tick_ms, preview_ms, init, layering)
                digest = sha256(package).hexdigest()
                path = folder / f"{costume_id}-{animation}-{facing}-{digest}.zip"
                publish_file(path, BytesIO(package), digest)
            except (OSError, ValueError) as exc:
                row.update(status="failed", reason=str(exc))
            else:
                relative = path.relative_to(output).as_posix()
                row.update(status="playable", path=relative, period_ticks=provenance["period_ticks"],
                           layering=layering, motion=provenance["motion"])
                media.append({"key": f"costume:{costume_id}", "role": f"scene_costume_{animation}_{facing}",
                              "path": relative, "sha256": digest})
    for costume_id, animation, facing in sorted(overrides):
        rows.append(dict(costume=costume_id, animation=animation, facing=facing,
                         status="failed", reason="Initializer targets an unavailable direction"))
    manifest = {"schema": "scummbucket-media-input/1", "sources": archive_sources, "media": media}
    manifest_path = snapshot(output, "costume-media", manifest)
    result = {"schema": "scummbucket-costume-batch/1", "palette_room": palette_room, "tick_ms": tick_ms,
              "preview_ms": preview_ms, "media_manifest": manifest_path.name, "selections": rows}
    return dict(result, report=snapshot(output, "costume-batch", result).name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--palette-room", type=int, required=True)
    parser.add_argument("--costume", type=int, action="append", default=[])
    parser.add_argument("--tick-ms", type=int, default=100)
    parser.add_argument("--preview-ms", type=int, default=6000)
    parser.add_argument("--initializers", type=Path)
    parser.add_argument("--no-engine-layers", action="store_true",
                        help="Package each animation alone instead of over init (1) and stand (3)")
    args = parser.parse_args()
    try:
        initializers = json.loads(args.initializers.read_bytes()) if args.initializers else ()
        result = export_costumes(args.archive, args.output_dir, palette_room=args.palette_room,
                                 tick_ms=args.tick_ms, preview_ms=args.preview_ms,
                                 costume_ids=args.costume, initializers=initializers,
                                 engine_layers=not args.no_engine_layers)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"Costume batch failed: {exc}\n")
    counts = {status: sum(row["status"] == status for row in result["selections"])
              for status in ("playable", "empty", "failed")}
    print(json.dumps({key: result[key] for key in ("media_manifest", "report")} | counts))
    return 2 if counts["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
