"""Compile supported archive room and object images into a playback package."""

from hashlib import sha256
from io import BytesIO
from itertools import groupby
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .archive_v4 import V4Archive
from .classic_costume import ClassicCostume
from .compiled_scene import integer, load_scene, pair
from .costume_playback import DIRECTION_SLOTS, CostumePlayback, direct_poses, pose_png, scaled_pose
from .inspector import chunks, inspect_archive
from .object_images import _decode_zplane, decode_object_state, encode_png
from .room_boxes import actor_placement, adjust_into_box, room_walk_boxes
from .palette_probe import MAX_SIMULATED_TICKS, advance_palette, decode_room_background_indexed, prepare_cycles


INDEX_PALETTE = bytes(channel for index in range(256) for channel in (index, index, index))


def palette_updates(timing, duration):
    if not isinstance(timing, dict):
        raise ValueError("palette_cycle must be an object")
    if timing.keys() == {"tick_ms", "counter_delta"}:
        tick = integer(timing["tick_ms"], "palette tick duration", 1)
        delta = integer(timing["counter_delta"], "palette counter delta", 1)
        if delta > 65535 or (duration - 1) // tick > MAX_SIMULATED_TICKS:
            raise ValueError("Palette schedule exceeds supported counter or tick limits")
        yield from ((time, {"counter_delta": delta}) for time in range(tick, duration, tick))
        return
    if timing.keys() != {"updates"} or not isinstance(timing["updates"], list):
        raise ValueError("palette_cycle requires tick_ms and counter_delta or an updates list")
    if len(timing["updates"]) > MAX_SIMULATED_TICKS:
        raise ValueError("Palette schedule exceeds supported event count")
    previous = 0
    for update in timing["updates"]:
        if not isinstance(update, dict) or update.keys() not in (
                {"at_ms", "counter_delta"}, {"at_ms", "index", "rgb"}):
            raise ValueError("Palette updates require at_ms and either counter_delta or index and rgb")
        time = integer(update["at_ms"], "palette time", 1)
        if not previous <= time < duration:
            raise ValueError("Palette updates must have ascending, in-range times")
        previous = time
        yield time, update


def timeline_cycles(room, initial_counters=None):
    cycles, diagnostics = prepare_cycles(room["palette_cycles"])
    if any(row["severity"] == "error" for row in diagnostics):
        raise ValueError("Room palette cycle has invalid timing")
    if initial_counters is not None:
        if not isinstance(initial_counters, dict) or set(initial_counters) != {str(c["id"]) for c in cycles}:
            raise ValueError("Initial cycle counters must cover exactly the authored cycle IDs")
        for cycle in cycles:
            counter = integer(initial_counters[str(cycle["id"])], "initial cycle counter")
            if counter > 65535:
                raise ValueError("Initial cycle counter must be at most 65535")
            cycle["counter"] = counter
    return cycles, diagnostics


def palette_timeline(room, initial, timing, duration, *, initial_counters=None):
    duration = integer(duration, "duration_ms", 1)
    updates = list(palette_updates(timing, duration))
    cycles, diagnostics = timeline_cycles(room, initial_counters)
    if not cycles and "tick_ms" in timing:
        raise ValueError("Room has no palette cycle records")
    palette = bytearray(initial)
    frames = bytearray()
    times = []
    previous = initial
    for time, simultaneous in groupby(updates, key=lambda item: item[0]):
        for _, update in simultaneous:
            if "counter_delta" in update:
                delta = integer(update["counter_delta"], "palette counter delta")
                if delta > 65535:
                    raise ValueError("Palette counter delta must be at most 65535")
                advance_palette(palette, cycles, delta=delta)
            else:
                index = integer(update["index"], "palette index")
                rgb = update["rgb"]
                if (index > 255 or not isinstance(rgb, list) or len(rgb) != 3
                        or any(type(channel) is not int or not 0 <= channel <= 255 for channel in rgb)):
                    raise ValueError("Palette edits require a byte index and three RGB bytes")
                palette[3 * index:3 * index + 3] = bytes(rgb)
        if palette != previous:
            previous = bytes(palette)
            times.append(time)
            frames.extend(previous)
    return times, frames, diagnostics


def v4_palette_timeline(records, initial, timing, duration):
    if not records:
        raise ValueError("Room has no v4 palette cycle records")
    counters = {row["id"]: row["start"] for row in records}
    palette = bytearray(initial)
    previous = bytes(initial)
    times, frames = [], bytearray()
    for time, simultaneous in groupby(palette_updates(timing, duration), key=lambda row: row[0]):
        for _, update in simultaneous:
            if update.get("counter_delta") != 1:
                raise ValueError("V4 palette updates advance one cycle step")
            for record in records:
                start, end, number = record["start"], record["end"], record["id"]
                target = start + (counters[number] - start + 1) % (end - start + 1)
                counters[number] = target
                for index in range(start, end + 1):
                    source = start + (target - index) % (end - start + 1)
                    palette[index * 3:index * 3 + 3] = initial[source * 3:source * 3 + 3]
        if palette != previous:
            times.append(time)
            frames.extend(palette)
            previous = bytes(palette)
    return times, frames, []


def read_archive(archive):
    report, data = inspect_archive(archive)
    if data is None or report["status"] != "success":
        raise ValueError("Archive inspection failed: " + json.dumps(report["diagnostics"]))
    return report, data


def linked_costumes(report):
    return {entry["id"]: entry for entry in report["directory_links"]["entries"]
            if entry["directory"] == "DCOS" and entry["status"] == "linked"}


def read_costume(data, entry):
    start, length = entry["source_offset"], entry["byte_length"]
    return ClassicCostume(data[start:start + length])


def actor_palette(costume, overrides):
    """Resolve explicit local slot overrides without changing room colors."""
    if not isinstance(overrides, dict):
        raise ValueError("Actor palette_overrides must be a mapping")
    palette = bytearray(costume.palette)
    for slot, color in overrides.items():
        if slot not in {str(i) for i in range(1, costume.colors)}:
            raise ValueError(f"Unsupported actor palette slot {slot}")
        color = integer(color, "actor palette index")
        if color > 255:
            raise ValueError("Actor palette index must be in 0..255")
        if color != 255:
            palette[int(slot)] = color
    return bytes(palette)


def inspect_costume(archive, resource_id):
    """Report playable direct-cel ranges without writing or rendering assets."""
    report, data = read_archive(archive)
    costumes = linked_costumes(report)
    if resource_id not in costumes:
        raise ValueError(f"No linked COST resource {resource_id}")
    source = costumes[resource_id]
    costume = read_costume(data, source)
    sequences = []
    for index in range(costume.max_animation_slot + 1):
        animation = index // 4
        facing = (270, 90, 180, 0)[index % 4]
        row = {"animation": animation, "facing": facing}
        try:
            poses, mode, loop_start = direct_poses(costume, animation, facing)
            active = {(limb, position) for pose in poses for limb, position in enumerate(pose)
                      if position != 65535}
            if not active:
                raise ValueError("Animation has no active cels")
            decoded = [costume.limb(limb, position) for limb, position in sorted(active)]
            if not any(cel is not None and cel[1].slots for cel in decoded):
                raise ValueError("Animation contains only hidden cels")
            row.update(status="supported", ticks=len(poses), playback=mode, loop_start_tick=loop_start)
        except ValueError as exc:
            row.update(status="unsupported", reason=str(exc))
        sequences.append(row)
    return {"costume_id": resource_id, "source": source, "palette_slots": costume.colors,
            "scope": "direct cel decoding; timing and palette fidelity are not verified",
            "sequences": sequences}


def apply_v4_object_mask(mask, room_size, sprite_size, position, pixels, transparent_strips):
    room_width, room_height = room_size
    width, height = sprite_size
    x, y = position
    transparent = set(transparent_strips)
    for row in range(max(0, -y), min(height, room_height - y)):
        for column in range(max(0, -x), min(width, room_width - x)):
            spot = (y + row) * room_width + x + column
            value = pixels[row * width + column]
            if column // 8 in transparent:
                mask[spot] |= value
            else:
                mask[spot] = value


def compile_scene(archive, recipe, output):
    """Decode a room, explicitly timed object states and selected background masks."""
    output = Path(output).resolve()
    if output.exists():
        raise FileExistsError(output)
    if not isinstance(recipe, dict):
        raise ValueError("Scene recipe must be a JSON object")
    extra = recipe.keys() - {"room", "duration_ms", "camera", "size", "objects", "room_masks", "actors",
                             "palette_cycle", "room_configuration"}
    if extra:
        raise ValueError(f"Unsupported recipe fields: {', '.join(sorted(extra))}")

    room_id = recipe["room"]
    v4 = V4Archive.open(archive)
    if v4 is not None:
        key, offset, _ = v4.rooms[room_id]
        bg = v4.background(room_id)
        room, = [r for r in v4.entries if r["kind"] == "room" and r["id"] == room_id]
        provenance = {"archive": v4.sources, "room_id": room_id, "room_sha256": room["sha256"],
                      "background_offsets": {"archive_member": key, "room_offset": offset},
                      "background_diagnostics": []}
        costumes = {r["id"]: dict(r, source_offset=r["offset"], byte_length=r["size"])
                    for r in v4.entries if r["kind"] == "costume" and r["status"] == "located"}
    else:
        report, data = read_archive(archive)
        rooms = [r for r in report["scene_inventory"]["rooms"] if r["room_id"] == room_id]
        if len(rooms) != 1:
            raise ValueError(f"No unique archive room {room_id}")
        room = rooms[0]
        offset, size = room["room_offset"], room["room_size"]
        bg = decode_room_background_indexed(data, room_offset=offset, room_length=size,
                                            allow_transparency=True)
        room_chunks = chunks(data, offset + 8, offset + size, str(archive))
        im00 = bg["source"]["im00_offset"]
        im00_length = int.from_bytes(data[im00 + 4:im00 + 8], "big")
        plane_chunks = {p.tag: p for p in chunks(data, im00 + 8, im00 + im00_length,
                                                str(archive)) if p.tag.startswith("ZP")}
        provenance = {"archive": report["sources"], "room_id": room_id,
                      "room_sha256": sha256(data[offset:offset + size]).hexdigest(),
                      "background_offsets": bg["source"], "background_diagnostics": bg["diagnostics"]}
        costumes = linked_costumes(report)
    if "room_configuration" in recipe:
        configuration = recipe["room_configuration"]
        if configuration["physical_room"] != room_id or configuration["room_sha256"] != provenance["room_sha256"]:
            raise ValueError("Room configuration does not match the source resource")
        provenance["room_configuration"] = configuration
    width, height = bg["width"], bg["height"]
    mask_names = list(recipe.get("room_masks", []))
    actors_recipe = recipe.get("actors", [])
    if any(state.get("walk_box") or "z_plane" in state or "elevation" in state
           for actor in actors_recipe for state in actor["states"]):
        # Actors placed "in the room": scale and depth mask from the walk box under their feet.
        # Actors that ignore boxes keep their position; "z_plane" names the mask the script forces
        # (class AlwaysClip, ScummVM Actor::classChanged sets _forceClip) and "elevation" lifts the
        # drawing above the feet anchor (drawn at y - elevation; sorting and masks use the feet).
        boxes, slots = room_walk_boxes(v4, room_id, None if v4 is not None else data,
                                       () if v4 is not None else room_chunks)
        assembled_v4 = v4 is not None and "room_configuration" in recipe and "zp01" in bg["masks"]

        def plane_mask(plane):
            if assembled_v4 and plane == 1:
                return "assembled-room"
            name = f"zp{plane:02d}" if v4 is not None else f"ZP{plane:02d}"
            available = bg["masks"] if v4 is not None else plane_chunks
            if name not in available:
                return None
            if name not in mask_names:
                mask_names.append(name)
            return name

        actors_recipe = []
        for actor in recipe["actors"]:
            states = []
            for state in actor["states"]:
                state = dict(state)
                plane = None
                if state.pop("walk_box", False):
                    x, y = adjust_into_box(boxes, *pair(state["position"], "position"))
                    state["position"] = [x, y]
                    scale, plane = actor_placement(boxes, slots, x, y)
                    if "scale_percent" not in state:
                        state.setdefault("native_scale", scale)
                if "z_plane" in state:
                    plane = integer(state.pop("z_plane"), "actor z-plane")
                if plane and "occlusion_mask" not in state:
                    name = plane_mask(plane)
                    if name:
                        state["occlusion_mask"] = name
                if "elevation" in state:
                    elevation = integer(state.pop("elevation"), "actor elevation", -32768)
                    x, y = pair(state["position"], "position")
                    state["position"] = [x, y - elevation]
                states.append(state)
            actors_recipe.append(dict(actor, states=states))

    with TemporaryDirectory(prefix=".scene-", dir=output.parent) as temp:
        package = Path(temp) / "package"
        package.mkdir()

        def write(filename, payload):
            (package / filename).write_bytes(payload)
            return {"path": filename, "sha256": sha256(payload).hexdigest()}

        animated_palette = "palette_cycle" in recipe
        paint_palette = INDEX_PALETTE if animated_palette else bg["initial_palette"]

        def write_sprite(filename, png):
            if not animated_palette:
                return write(f"{filename}.png", png)
            from PIL import Image
            with Image.open(BytesIO(png), formats=["PNG"]) as pixels:
                # All RGB channels equal the original room palette index.
                indices = pixels.getchannel("R").tobytes()
                alpha = pixels.getchannel("A").tobytes()
                ref = write(f"{filename}.idx", indices + alpha)
                return dict(ref, encoding="indexed8-alpha", size=list(pixels.size), palette="room")

        background = bg["indexed_pixels"]
        encoding = "indexed8"
        if "alpha" in bg and 0 in bg["alpha"]:
            background += bg["alpha"]
            encoding = "indexed8-alpha"
        spec = {
            "version": 2 if animated_palette else 1, "duration_ms": recipe["duration_ms"],
            "background": dict(write("room.idx", background),
                               encoding=encoding, size=[width, height], palette="room"),
            "palettes": {"room": write("room.rgb", bg["initial_palette"])},
            "sequences": {}, "entities": [], "occlusion_masks": {},
            "source": provenance,
        }
        if animated_palette:
            timing, duration = recipe["palette_cycle"], recipe["duration_ms"]
            if v4 is not None:
                records = bg["cycles"]
                times, frames, diagnostics = v4_palette_timeline(records, bg["initial_palette"], timing, duration)
            else:
                records = room["palette_cycles"]
                times, frames, diagnostics = palette_timeline(room, bg["initial_palette"], timing, duration)
            spec["palette_timeline"] = dict(write("room-cycle.rgb", frames), palette="room", times_ms=times)
            spec["source"]["palette_cycle"] = dict(timing, records=records, diagnostics=diagnostics)
        for field in ("camera", "size"):
            if field in recipe:
                spec[field] = recipe[field]
        for name in mask_names:
            if v4 is not None:
                if name.lower() not in bg["masks"]:
                    raise ValueError(f"Room {room_id} has no background mask {name}")
                pixels = bg["masks"][name.lower()]
                mask_source = {}
            else:
                if name not in plane_chunks:
                    raise ValueError(f"Room {room_id} has no background mask {name}")
                plane = plane_chunks[name]
                pixels = _decode_zplane(data, plane, width=width, height=height)
                mask_source = {"source_offset": plane.offset}
            packed = bytes(sum((pixels[i + bit] != 0) << (7 - bit) for bit in range(8))
                           for i in range(0, len(pixels), 8))
            spec["occlusion_masks"][name] = dict(
                write(f"mask-{len(spec['occlusion_masks'])}.bin", packed), encoding="packed-msb",
                **mask_source)

        objects = recipe.get("objects", [])
        if objects and v4 is None:
            trans = [p for p in room_chunks if p.tag == "TRNS" and p.length >= 9]
            if len(trans) != 1:
                raise ValueError(f"Room {room_id} needs one TRNS chunk for object decoding")
            transparent = data[trans[0].offset + 8]
        configuration_mask = (bytearray(bg["masks"]["zp01"])
                              if v4 is not None and "room_configuration" in recipe and "zp01" in bg["masks"] else None)
        for obj in objects:
            object_id = obj["object"]
            source_room_id = integer(obj.get("source_room", room_id), "Object source room", 1)
            if v4 is None:
                source_rooms = [candidate for candidate in report["scene_inventory"]["rooms"]
                                if candidate["room_id"] == source_room_id]
                if len(source_rooms) != 1:
                    raise ValueError(f"No unique archive room {source_room_id} for object {object_id}")
                images = [o["image"]["source_offset"] for o in source_rooms[0]["objects"]
                          if o["object_id"] == object_id and o["image"] is not None]
                if len(images) != 1:
                    raise ValueError(f"Room {source_room_id} has no unique OBIM for object {object_id}")
            states = []
            for state in obj["states"]:
                tag = state["image"]
                key = f"object-{object_id}-{tag}"
                if source_room_id != room_id:
                    key = f"room-{source_room_id}-{key}"
                if key not in spec["sequences"]:
                    if v4 is not None:
                        decoded = v4.object_image(source_room_id, object_id, paint_palette)
                        if tag != "IM01" or decoded is None:
                            raise ValueError(f"No image {tag} for v4 object {object_id}")
                        meta, png, object_masks = decoded
                        if configuration_mask is not None and "zp01" in object_masks:
                            apply_v4_object_mask(configuration_mask, (width, height), meta["size"], state["position"],
                                                 object_masks["zp01"], meta["transparent_strips"])
                        if "room_configuration" in recipe:
                            component = next((row for row in configuration["components"]
                                              if row["object"] == object_id), {})
                            if component.get("sha256") != meta["sha256"]:
                                raise ValueError(f"Room configuration object {object_id} changed")
                    else:
                        meta, png, _ = decode_object_state(
                            data, obim_offset=images[0], state_tag=tag, palette=paint_palette,
                            transparent_color=transparent, include_masks=False)
                    ref = write_sprite(f"state-{len(spec['sequences'])}", png)
                    if source_room_id != room_id:
                        meta["source_room"] = source_room_id
                    spec["sequences"][key] = {
                        "provenance": meta, "frames": [dict(ref, duration_ms=1)]}
                states.append({**{k: v for k, v in state.items() if k != "image"},
                               "sequence": key})
            spec["entities"].append({"id": obj["id"], "states": states})

        if configuration_mask is not None:
            packed = bytes(sum((configuration_mask[i + bit] != 0) << (7 - bit) for bit in range(8))
                           for i in range(0, len(configuration_mask), 8))
            spec["occlusion_masks"]["assembled-room"] = dict(write("assembled-mask.bin", packed),
                                                              encoding="packed-msb")
            spec["room_depth_mask"] = "assembled-room"

        costume_assets = {}
        for actor_number, actor in enumerate(actors_recipe):
            resource_id = integer(actor["costume"], "costume ID")
            if resource_id not in costumes:
                raise ValueError(f"No linked COST resource {resource_id}")
            source = costumes[resource_id]
            start, length = source["source_offset"], source["byte_length"]
            source_data = v4.data[source["source"]] if v4 is not None else data
            raw = source_data[start:start + length]
            costume = ClassicCostume(raw)
            default_palette = costume.palette
            costume.palette = actor_palette(costume, actor.get("palette_overrides", {}))
            states = []
            authored_states = actor["states"]
            stateful = actor.get("stateful", False)
            if type(stateful) is not bool:
                raise ValueError("Actor stateful must be a boolean")
            # "if_present": the engine ignores an animation the costume lacks at this facing
            # (ScummVM ClassicCostumeLoader::costumeDecodeData returns when anim > numAnim).
            authored_states = [state for state in authored_states if not state.get("if_present") or
                               4 * integer(state["animation"], "COST animation")
                               + DIRECTION_SLOTS.get(state["facing"], 0) <= costume.max_animation_slot]
            if not authored_states:
                raise ValueError(f"COST {resource_id} has none of the actor's animations")
            authored_states[0] = dict(authored_states[0], at_ms=0)
            authored_states = [{k: v for k, v in state.items() if k != "if_present"} for state in authored_states]
            player = CostumePlayback(costume) if stateful else None
            for state_number, state in enumerate(authored_states):
                dynamic = False
                animation = integer(state["animation"], "COST animation")
                facing = integer(state["facing"], "COST facing")
                tick_ms = integer(state["tick_ms"], "COST tick duration", 1)
                native_scale = integer(state.get("native_scale", 255), "native scale", 1)
                if native_scale > 255:
                    raise ValueError("Native scale must be in 1..255")
                if "native_scale" in state and "scale_percent" in state:
                    raise ValueError("Choose native_scale or scale_percent for an actor state")
                key = f"costume-{resource_id}-{animation}-{facing}-{tick_ms}"
                base_animation = state.get("base_animation")
                if "base_animation" in state:
                    base_animation = integer(base_animation, "COST base animation")
                    key += f"-base-{base_animation}"
                if stateful:
                    if base_animation is not None or state.get("loop") or state.get("phase_ms", 0):
                        raise ValueError("Stateful actor states use their authored timeline without base_animation, loop, or phase_ms")
                    start_ms = integer(state["at_ms"], "actor state time")
                    stop_ms = integer(
                        authored_states[state_number + 1]["at_ms"]
                        if state_number + 1 < len(authored_states) else recipe["duration_ms"],
                        "actor state end", 1)
                    ticks = (stop_ms - start_ms + tick_ms - 1) // tick_ms
                    if ticks < 1:
                        raise ValueError("Stateful COST state must span at least one tick")
                    player.select(animation, facing)
                    dynamic = ticks > 2048
                    if dynamic:
                        cursor_tracks = [player.cursor_track(limb) for limb in range(16)]
                        if state_number + 1 < len(authored_states):
                            player.seek_cursors(cursor_tracks, (stop_ms - start_ms) // tick_ms)
                        mode, loop_start = "cursor-timeline", 0
                    else:
                        poses = [player.pose()]
                        for _ in range(1, ticks):
                            player.tick()
                            poses.append(player.pose())
                        if stop_ms == start_ms + ticks * tick_ms and state_number + 1 < len(authored_states):
                            player.tick()
                        mode, loop_start = "timeline", 0
                    key = f"costume-timeline-{actor_number}-{state_number}"
                if native_scale != 255:
                    viewport = pair(recipe.get("size", [width, height]), "size", 1)
                    camera = pair(recipe.get("camera", [0, 0]), "camera", 0)
                    x, y = pair(state["position"], "position")
                    screen = x - camera[0], y - camera[1]
                    key += f"-scale-{native_scale}-at-{x}-{y}"
                if costume.palette != default_palette:
                    key += f"-palette-{costume.palette.hex()}"
                if dynamic:
                    spec["version"] = 3
                    if resource_id not in costume_assets:
                        costume_assets[resource_id] = write(f"costume-{resource_id}.cost", raw)
                    spec["sequences"][key] = {
                        "costume": costume_assets[resource_id], "costume_palette": list(costume.palette),
                        "costume_tracks": [{"cursors": draw, "loop_start": repeat}
                                           for _, draw, repeat in cursor_tracks],
                        "native_scale": native_scale, "palette": "room", "facing": facing, "tick_ms": tick_ms,
                        "provenance": {"costume_id": resource_id, "source_offset": start,
                                       "source_length": length, "sha256": sha256(raw).hexdigest(),
                                       "animation": animation, "facing": facing, "playback": mode},
                    }
                elif key not in spec["sequences"]:
                    if not stateful:
                        poses, mode, loop_start = direct_poses(costume, animation, facing,
                                                               base_animation=base_animation)
                    sequence_number = len(spec["sequences"])
                    frames = []
                    pose_assets = {}
                    for tick, pose in enumerate(poses):
                        if stateful and pose in pose_assets:
                            frames.append(pose_assets[pose])
                            continue
                        if native_scale == 255:
                            png, anchor = pose_png(costume, pose, facing, paint_palette)
                        else:
                            image = scaled_pose(costume, pose, facing, paint_palette,
                                                viewport, screen, native_scale)
                            bounds = image.getchannel("A").getbbox() or (0, 0, 1, 1)
                            sprite = image.crop(bounds)
                            png = encode_png(*sprite.size, sprite.tobytes(), rgba=True)
                            anchor = [bounds[0] - screen[0], bounds[1] - screen[1]]
                        ref = write_sprite(f"actor-{sequence_number}-{tick}", png)
                        frame = dict(ref, duration_ms=tick_ms, offset=anchor)
                        frames.append(frame)
                        if stateful:
                            pose_assets[pose] = frame
                    spec["sequences"][key] = {"frames": frames, "loop_start_ms": loop_start * tick_ms, "provenance": {
                        "costume_id": resource_id, "source_offset": start, "source_length": length,
                        "sha256": sha256(raw).hexdigest(), "animation": animation, "facing": facing,
                        "base_animation": base_animation, "timing": "recipe tick_ms",
                        "palette": "destination room animated CLUT" if animated_palette else "destination room initial CLUT",
                        "playback": mode, "native_scale": native_scale, "effective_costume_palette": list(costume.palette),
                    }}
                if state.get("loop") and spec["sequences"][key]["provenance"]["playback"] == "once":
                    raise ValueError(f"COST animation {animation} is one-shot and cannot loop")
                states.append({**{k: v for k, v in state.items()
                                  if k not in ("animation", "facing", "tick_ms", "native_scale", "base_animation")},
                               "sequence": key})
            spec["entities"].append({"id": actor["id"], "states": states})

        manifest = package / "scene.json"
        manifest.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
        load_scene(manifest)
        package.rename(output)
    return output / "scene.json"
