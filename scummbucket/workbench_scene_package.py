"""Encode a Workbench scene for independent playback by the compiled renderer."""

from hashlib import sha256
from io import BytesIO
import json
from tempfile import TemporaryFile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image

from .asset_media import publish_file
from .compiled_scene import CostumeSequence, load_scene_spec
from .mirror import MirroredCostumeSequence


def track_data(track):
    return {"times": track.times, "positions": track.positions, "jumps": sorted(track.jumps)}


def scene_metadata(scene):
    return {"source": scene.source, "tracks": scene.track_provenance}


SCENE_FORMAT_VERSION = 5


def encode_scene(scene):
    """``(scene.json dict, {member path: bytes})`` for a compiled scene ZIP (format version 5).

    Version 5 adds flipped costumes (``"mirror": "horizontal"`` on a costume sequence; frame sequences
    are stored already mirrored), size tracks (``scale_motion``) and a time window (``window_ms``)."""
    members = {}
    palettes = {}
    specs = {}
    offset = getattr(scene, "time_offset_ms", 0)
    full = getattr(scene, "source_duration_ms", None) or scene.duration_ms
    spec = {"version": SCENE_FORMAT_VERSION, "duration_ms": full, "size": scene.size,
            "camera": (scene.camera_track.at(0) if scene.camera_track else scene.camera),
            "source": scene.source, "palettes": palettes,
            "sequences": specs, "entities": [], "occlusion_masks": {},
            "motion": {key: track_data(track) for key, track in scene.motion.items()},
            "room_horizon_ms": scene.room_horizon_ms, "palette_horizon_ms": scene.palette_horizon_ms,
            "palette_excerpt": scene.palette_excerpt,
            "show_background": scene.show_background, "freeze_palette": scene.freeze_palette,
            "show_masks": scene.show_masks, "authored_order": sorted(scene.authored_order)}
    if scene.camera_track:
        spec["camera_track"] = track_data(scene.camera_track)
    if offset or full != scene.duration_ms:
        spec["window_ms"] = [offset, offset + scene.duration_ms]
    if getattr(scene, "scale_motion", None):
        spec["scale_motion"] = {key: {"times": list(track.times), "percent": [p[0] for p in track.positions]}
                                for key, track in scene.scale_motion.items()}

    def bytes_ref(payload):
        digest = sha256(payload).hexdigest()
        path = f"data/{digest}"
        members.setdefault(path, payload)
        return {"path": path, "sha256": digest}

    def palette_ref(colors):
        name = sha256(colors).hexdigest()
        if name not in palettes:
            palettes[name] = bytes_ref(colors)
        return name

    def png(image):
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return bytes_ref(buffer.getvalue())

    timeline_name = None
    if scene.palette_frames:
        timeline_name = "room"
        palettes[timeline_name] = bytes_ref(scene.palette_frames[0])
        spec["palette_timeline"] = {
            **bytes_ref(b"".join(scene.palette_frames[1:])),
            "palette": timeline_name, "times_ms": scene.palette_times[1:]}

    def picture(image, animated):
        if not animated:
            return png(image)
        alpha = image.info.get("scummbucket_alpha")
        ref = bytes_ref(image.tobytes() + (alpha.tobytes() if alpha else b""))
        ref.update(size=image.size, palette=timeline_name,
                   encoding="indexed8-alpha" if alpha else "indexed8")
        if not alpha and "transparency" in image.info:
            ref["transparent_index"] = image.info["transparency"]
        return ref

    spec["background"] = picture(scene.background, scene.background_animated)
    sequence_ids = {}
    mask_ids = {}
    if scene.room_depth_mask is not None:
        mask = Image.new("RGBA", scene.background.size)
        mask.putalpha(scene.room_depth_mask)
        spec["occlusion_masks"]["room-depth"] = png(mask)
        spec["room_depth_mask"] = "room-depth"
        mask_ids[id(scene.room_depth_mask)] = "room-depth"
    for entity, _, states in scene.entities:
        rows = []
        origins = scene.track_provenance.get(entity, ())
        for index, state in enumerate(states):
            start, sequence, pos, depth, scale, phase, loop, visible, mask, order = state
            provenance = origins[index] if index < len(origins) else {"kind": "authored renderer state"}
            key = id(sequence), json.dumps(provenance, sort_keys=True)
            sequence_id = sequence_ids.get(key)
            if sequence_id is None:
                sequence_id = sequence_ids[key] = f"sequence-{len(specs)+1}"
                asset = {"provenance": provenance}
                if isinstance(sequence, MirroredCostumeSequence):
                    asset["mirror"] = "horizontal"
                if isinstance(sequence, CostumeSequence):
                    asset.update(costume=bytes_ref(sequence.costume.data), facing=sequence.facing,
                                 tick_ms=sequence.tick_ms, native_scale=sequence.scale,
                                 costume_palette=list(sequence.costume.palette),
                                 costume_tracks=[{"cursors": cursors, "loop_start": repeat}
                                                   for cursors, repeat in sequence.tracks],
                                 palette=timeline_name if sequence.animated_palette else palette_ref(sequence.palette))
                else:
                    last = 0
                    frames = []
                    for frame in sequence.frames:
                        frames.append({**picture(frame.image, bool(frame.palette_name)), "offset": frame.offset,
                                       "duration_ms": frame.end_ms - last})
                        last = frame.end_ms
                    asset.update(frames=frames, loop_start_ms=sequence.loop_start_ms)
                specs[sequence_id] = asset
            row = {"at_ms": start, "sequence": sequence_id, "position": pos, "depth": depth,
                   "scale_percent": scale, "phase_ms": phase, "loop": loop,
                   "visible": visible, "draw_order": order}
            if mask is not None:
                key = id(mask)
                if key not in mask_ids:
                    name = mask_ids[key] = f"mask-{len(mask_ids)+1}"
                    rgba = Image.new("RGBA", mask.size)
                    rgba.putalpha(mask)
                    spec["occlusion_masks"][name] = png(rgba)
                row["occlusion_mask"] = mask_ids[key]
            rows.append(row)
        spec["entities"].append({"id": entity, "states": rows})
    return spec, members


def export_compiled_scene(scene, output, provenance=None):
    """Write the scene ZIP without replacing an existing file. ``provenance`` (a dict) is stored as
    ``scene-provenance.json`` inside the ZIP; players ignore it."""
    output = Path(output)
    spec, members = encode_scene(scene)
    manifest = json.dumps(spec, indent=2, sort_keys=True).encode("utf-8")
    load_scene_spec(json.loads(manifest), members.__getitem__)
    with TemporaryFile(dir=output.parent) as stream:
        with ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("scene.json", manifest)
            if provenance is not None:
                archive.writestr("scene-provenance.json", json.dumps(provenance, indent=2, sort_keys=True))
            for path in sorted(members):
                archive.writestr(path, members[path])
        stream.seek(0)
        digest = sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
        stream.seek(0)
        return publish_file(output, stream, digest.hexdigest())
