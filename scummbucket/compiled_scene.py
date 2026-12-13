"""Deterministic playback for compiled, provenance-labelled scene assets."""

from bisect import bisect_right
from dataclasses import dataclass, field
from fractions import Fraction
import hashlib
import json
from io import BytesIO
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile


def integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}")
    return value


def pair(value, label, minimum=-(2**31)):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{label} must have two integers")
    return tuple(integer(n, label, minimum) for n in value)


@dataclass(frozen=True)
class Frame:
    image: object
    offset: tuple
    end_ms: int
    palette_name: str | None = None


@dataclass(frozen=True)
class Sequence:
    frames: tuple
    ends: tuple
    loop_start_ms: int = 0

    def sample(self, elapsed, loop):
        duration = self.ends[-1]
        position = elapsed
        if elapsed >= duration:
            start = self.loop_start_ms
            position = start + (elapsed - start) % (duration - start) if loop else duration - 1
        return self.frames[bisect_right(self.ends, position)]


@dataclass(frozen=True)
class CostumeSequence:
    costume: object
    tracks: tuple
    facing: int
    tick_ms: int
    scale: int
    palette: bytes
    animated_palette: bool

    def sample(self, elapsed, palette, size, screen):
        from PIL import Image
        from .costume_playback import pose_png, sample_cursor, scaled_pose

        tick = int(elapsed // self.tick_ms)
        pose = tuple(sample_cursor(cursors, start, tick) for cursors, start in self.tracks)
        palette = palette if self.animated_palette else self.palette
        if self.scale != 255:
            sprite = scaled_pose(self.costume, pose, self.facing, palette, size, screen, self.scale)
            return Frame(sprite, (-screen[0], -screen[1]), 0)
        png, offset = pose_png(self.costume, pose, self.facing, palette)
        with Image.open(BytesIO(png), formats=["PNG"]) as sprite:
            return Frame(sprite.convert("RGBA"), offset, 0)


def portable_member(name):
    path = PurePosixPath(name)
    if not path.parts or path.is_absolute() or "\\" in name or ":" in name or ".." in path.parts:
        raise ValueError(f"Invalid portable scene asset path: {name}")
    return path.as_posix()


def load_scene(path):
    """Validate a scene manifest or a portable ZIP and load its referenced assets."""
    path = Path(path).resolve()
    if path.suffix.lower() == ".zip":
        try:
            with ZipFile(path) as archive:
                if len(set(archive.namelist())) != len(archive.namelist()):
                    raise ValueError("Portable scene has duplicate member names")
                return load_scene_spec(json.loads(archive.read("scene.json")),
                                       lambda name: archive.read(portable_member(name)))
        except (BadZipFile, KeyError) as exc:
            raise ValueError(f"Invalid portable scene package: {exc}") from exc
    root = path.parent

    def read_bytes(name):
        source = (root / name).resolve()
        if not source.is_relative_to(root):
            raise ValueError(f"Asset escapes package: {source}")
        return source.read_bytes()

    return load_scene_spec(json.loads(path.read_bytes()), read_bytes)


def load_scene_spec(spec, read_bytes):
    from PIL import Image

    if spec["version"] not in (1, 2, 3, 4, 5):
        raise ValueError("Unsupported scene format version")

    def asset_bytes(ref):
        data = read_bytes(ref["path"])
        if hashlib.sha256(data).hexdigest() != ref["sha256"]:
            raise ValueError(f"Asset hash differs: {ref['path']}")
        return data

    palettes = {}
    for name, ref in spec.get("palettes", {}).items():
        colors = asset_bytes(ref)
        if len(colors) != 768:
            raise ValueError(f"Palette {name} must contain exactly 256 RGB entries")
        palettes[name] = colors

    def image(ref, *, preserve_indices=False):
        encoding = ref.get("encoding", "png")
        if encoding == "png":
            with Image.open(BytesIO(asset_bytes(ref)), formats=["PNG"]) as pixels:
                return pixels.convert("RGBA")
        if encoding not in ("indexed8", "indexed8-alpha"):
            raise ValueError(f"Unsupported image encoding: {encoding}")
        width, height = pair(ref["size"], "indexed image size", 1)
        data = asset_bytes(ref)
        area = width * height
        if len(data) != area * (2 if encoding == "indexed8-alpha" else 1):
            raise ValueError("Indexed image has an invalid byte count")
        name = ref["palette"]
        if name not in palettes:
            raise ValueError(f"Unknown indexed palette: {name}")
        pixels = Image.frombytes("P", (width, height), data[:area])
        pixels.putpalette(palettes[name])
        transparent = ref.get("transparent_index")
        if transparent is not None:
            if integer(transparent, "transparent index") > 255:
                raise ValueError("Transparent index must be in 0..255")
            pixels.info["transparency"] = transparent
        if encoding == "indexed8-alpha":
            if transparent is not None:
                raise ValueError("Indexed image must use one transparency representation")
            pixels.info["scummbucket_alpha"] = Image.frombytes("L", (width, height), data[area:])
        if preserve_indices:
            return pixels
        return indexed_rgba(pixels)
    duration = integer(spec["duration_ms"], "duration_ms", 1)
    authored = spec["version"] >= 4
    palette_horizon = spec.get("palette_horizon_ms") if authored else None
    timeline = spec.get("palette_timeline")
    if ((spec["version"] == 2 and timeline is None)
            or (spec["version"] == 1 and timeline is not None)):
        raise ValueError("A palette timeline requires scene format version 2 or later")
    timeline_name = None
    palette_times = ()
    palette_frames = ()
    if timeline is not None:
        timeline_name = timeline["palette"]
        if timeline_name not in palettes:
            raise ValueError("Palette timeline must reference a known palette")
        timestamps = tuple(integer(time, "palette time", 1) for time in timeline["times_ms"])
        if timestamps != tuple(sorted(set(timestamps))) or any(time >= (palette_horizon or duration) for time in timestamps):
            raise ValueError("Palette times must increase and be inside the scene duration")
        data = asset_bytes(timeline)
        if len(data) != len(timestamps) * 768:
            raise ValueError("Palette timeline byte count does not match its timestamps")
        palette_times = (0, *timestamps)
        palette_frames = (palettes[timeline_name], *(data[i:i + 768] for i in range(0, len(data), 768)))

    background_ref = spec["background"]
    background_animated = (timeline_name is not None and background_ref.get("palette") == timeline_name
                           and background_ref.get("encoding") in ("indexed8", "indexed8-alpha"))
    background = image(background_ref, preserve_indices=background_animated)
    size = pair(spec.get("size", list(background.size)), "size", 1)
    camera = pair(spec.get("camera", [0, 0]), "camera", 0)
    if any(origin + extent > bound for origin, extent, bound in zip(camera, size, background.size)):
        raise ValueError("Camera viewport exceeds the background")
    sequences = {}
    for name, asset in spec["sequences"].items():
        if not asset.get("provenance"):
            raise ValueError(f"Sequence {name} needs provenance")
        if "costume_tracks" in asset:
            from .classic_costume import ClassicCostume

            if spec["version"] < 3:
                raise ValueError("Costume cursor tracks require scene format version 3 or later")
            raw_costume = asset_bytes(asset["costume"])
            costume = ClassicCostume(raw_costume)
            colors = bytes(asset["costume_palette"])
            if len(colors) != costume.colors:
                raise ValueError("Costume palette has an invalid length")
            costume.palette = colors
            if len(asset["costume_tracks"]) != 16:
                raise ValueError("Expected 16 costume limb tracks")
            tracks = []
            for limb, track in enumerate(asset["costume_tracks"]):
                cursors = tuple(integer(cursor, "costume cursor") for cursor in track["cursors"])
                start = integer(track["loop_start"], "costume limb loop start")
                if not 0 <= start < len(cursors) <= 128 or any(
                        cursor > 32767 and cursor != 65535 for cursor in cursors):
                    raise ValueError("Invalid costume limb track")
                for cursor in set(cursors):
                    costume.limb(limb, cursor)
                tracks.append((cursors, start))
            facing = integer(asset["facing"], "costume facing")
            scale = integer(asset["native_scale"], "native scale", 1)
            if facing not in (0, 90, 180, 270) or scale > 255:
                raise ValueError("Invalid costume facing or scale")
            palette_name = asset["palette"]
            provenance = asset["provenance"]
            if authored and "library" in provenance:
                if (provenance.get("resource_sha256") != hashlib.sha256(raw_costume).hexdigest()
                        or provenance.get("palette", {}).get("sha256") != hashlib.sha256(palettes[palette_name]).hexdigest()
                        or palette_name == timeline_name):
                    raise ValueError(f"Independent costume source or palette differs for {name}")
            kind = CostumeSequence
            if asset.get("mirror") is not None:
                if spec["version"] < 5 or asset["mirror"] != "horizontal":
                    raise ValueError("Mirrored costumes require scene format version 5 and mirror 'horizontal'")
                from .mirror import MirroredCostumeSequence
                kind = MirroredCostumeSequence
            sequences[name] = kind(costume, tuple(tracks), facing,
                integer(asset["tick_ms"], "costume tick duration", 1), scale,
                palettes[palette_name], palette_name == timeline_name)
            continue
        end = 0
        frames = []
        for frame in asset["frames"]:
            end += integer(frame["duration_ms"], "frame duration", 1)
            animated = (timeline_name is not None and frame.get("palette") == timeline_name
                        and frame.get("encoding") in ("indexed8", "indexed8-alpha"))
            frames.append(Frame(image(frame, preserve_indices=animated),
                                pair(frame.get("offset", [0, 0]), "offset"), end,
                                timeline_name if animated else None))
        if not frames:
            raise ValueError(f"Empty sequence: {name}")
        loop_start = integer(asset.get("loop_start_ms", 0), "sequence loop start")
        ends = tuple(frame.end_ms for frame in frames)
        if loop_start and loop_start not in ends[:-1]:
            raise ValueError(f"Loop start must be a frame boundary before the end: {name}")
        sequences[name] = Sequence(tuple(frames), ends, loop_start)

    masks = {}
    for name, ref in spec.get("occlusion_masks", {}).items():
        encoding = ref.get("encoding", "png-alpha")
        if encoding == "png-alpha":
            mask = image({**ref, "encoding": "png"}).getchannel("A")
        elif encoding == "packed-msb":
            width, height = background.size
            stride = (width + 7) // 8
            packed = asset_bytes(ref)
            if len(packed) != stride * height:
                raise ValueError(f"Occlusion mask {name} has an invalid byte count")
            mask = Image.frombytes("1", background.size, packed).convert("L")
        else:
            raise ValueError(f"Unsupported occlusion mask encoding: {encoding}")
        if mask.size != background.size or any(mask.histogram()[1:255]):
            raise ValueError(f"Occlusion mask {name} must match the background and have binary alpha")
        masks[name] = mask

    entities = []
    track_provenance = {}
    ids = set()
    for entity in spec["entities"]:
        name = entity["id"]
        if not isinstance(name, str) or not name or name in ids:
            raise ValueError(f"Invalid or duplicate entity ID: {name}")
        ids.add(name)
        states = []
        for key in entity["states"]:
            time = integer(key["at_ms"], "state time")
            if (not states and time != 0) or (states and states[-1][0] >= time) or time >= duration + int(authored):
                raise ValueError(f"Expected increasing in-range state times from zero: {name}")
            sequence = key["sequence"]
            if sequence not in sequences:
                raise ValueError(f"Unknown sequence {sequence} for {name}")
            loop, visible = key.get("loop", False), key.get("visible", True)
            if type(loop) is not bool or type(visible) is not bool:
                raise ValueError(f"Invalid loop or visibility flag: {name}")
            if isinstance(sequences[sequence], CostumeSequence) and (loop or (not authored and key.get("phase_ms", 0))):
                raise ValueError("Costume cursor sequences use their authored interval timing")
            mask_name = key.get("occlusion_mask")
            if mask_name is not None and mask_name not in masks:
                raise ValueError(f"Unknown occlusion mask {mask_name} for {name}")
            states.append((time, sequences[sequence], pair(key["position"], "position"),
                           integer(key.get("depth", 0), "depth", -(2**31)),
                           integer(key.get("scale_percent", 100), "scale_percent", 1),
                           integer(key.get("phase_ms", 0), "phase_ms"), loop, visible, masks.get(mask_name),
                           integer(key.get("draw_order", 0), "draw order", -(2**31))))
        if not states:
            raise ValueError(f"Empty entity timeline: {name}")
        entities.append((name, tuple(state[0] for state in states), tuple(states)))
        track_provenance[name] = tuple(spec["sequences"][key["sequence"]]["provenance"]
                                       for key in entity["states"])

    optional = {}
    played = duration
    if authored:
        def position_track(data):
            times = tuple(integer(time, "track time") for time in data["times"])
            positions = tuple(pair(position, "track position") for position in data["positions"])
            jumps = frozenset(integer(time, "track jump", 1) for time in data.get("jumps", []))
            if (not times or times[0] != 0 or times != tuple(sorted(set(times))) or times[-1] > duration
                    or len(positions) != len(times) or not jumps.issubset(times)):
                raise ValueError("Invalid authored position track")
            return PositionTrack(times, positions, jumps)

        motion = {name: position_track(track) for name, track in spec.get("motion", {}).items()}
        if motion.keys() - ids:
            raise ValueError("Position track refers to an unknown entity")
        camera_track = position_track(spec["camera_track"]) if "camera_track" in spec else None
        if camera_track and any(any(origin < 0 or origin + extent > bound for origin, extent, bound in
                                    zip(pos, size, background.size)) for pos in camera_track.positions):
            raise ValueError("Camera track exceeds the background")
        excerpt = spec.get("palette_excerpt")
        if excerpt is not None:
            excerpt = pair(excerpt, "palette excerpt", 0)
            if not palette_frames or not excerpt[0] < excerpt[1] <= (palette_horizon or duration):
                raise ValueError("Invalid authored palette excerpt")
        for name, default in (("show_background", True), ("freeze_palette", False), ("show_masks", False)):
            flag = spec.get(name, default)
            if type(flag) is not bool:
                raise ValueError(f"Invalid {name} flag")
            optional[name] = flag
        authored_order = frozenset(spec.get("authored_order", []))
        if authored_order - ids:
            raise ValueError("Draw order refers to an unknown entity")
        optional.update(authored_order=authored_order, motion=motion, camera_track=camera_track, palette_excerpt=excerpt,
                        room_horizon_ms=spec.get("room_horizon_ms"))
        if spec["version"] >= 5:
            scale_motion = {}
            for name, data in spec.get("scale_motion", {}).items():
                times = tuple(integer(time, "scale time") for time in data["times"])
                percents = tuple(integer(n, "scale percent", 1) for n in data["percent"])
                if (not times or times[0] != 0 or times != tuple(sorted(set(times))) or times[-1] > duration
                        or len(percents) != len(times) or name not in ids):
                    raise ValueError("Invalid scale track")
                scale_motion[name] = PositionTrack(times, tuple((n,) for n in percents))
            optional["scale_motion"] = scale_motion
            window = spec.get("window_ms")
            if window is not None:
                start, end = pair(window, "window_ms", 0)
                if not start < end <= duration:
                    raise ValueError("Scene window must lie inside the scene duration")
                optional.update(time_offset_ms=start, source_duration_ms=duration)
                played = end - start
        elif any(key in spec for key in ("scale_motion", "window_ms")):
            raise ValueError("Scale tracks and time windows require scene format version 5")

    return Scene(background, camera, size, played, tuple(entities),
                 palette_times, palette_frames, background_animated,
                 palette_horizon_ms=(palette_horizon or duration) if timeline is not None else None,
                 track_provenance=track_provenance, source=spec.get("source", {}),
                 room_depth_mask=masks[spec["room_depth_mask"]] if "room_depth_mask" in spec else None, **optional)


def indexed_rgba(pixels, palette=None):
    if palette is not None:
        pixels = pixels.copy()
        pixels.putpalette(palette)
    result = pixels.convert("RGBA")
    alpha = pixels.info.get("scummbucket_alpha")
    if alpha is not None:
        result.putalpha(alpha)
    return result


@dataclass(frozen=True)
class PositionTrack:
    times: tuple
    positions: tuple
    jumps: frozenset = frozenset()

    def at(self, elapsed):
        index = max(0, bisect_right(self.times, elapsed) - 1)
        start = self.positions[index]
        if index + 1 == len(self.times) or self.times[index + 1] in self.jumps:
            return start
        offset = max(0, elapsed - self.times[index])
        span = self.times[index + 1] - self.times[index]
        end = self.positions[index + 1]
        return tuple(round(a + (b - a) * offset / span) for a, b in zip(start, end))


@dataclass(frozen=True)
class Scene:
    background: object
    camera: tuple
    size: tuple
    duration_ms: int
    entities: tuple
    palette_times: tuple = ()
    palette_frames: tuple = ()
    background_animated: bool = False
    motion: dict = field(default_factory=dict)
    camera_track: PositionTrack | None = None
    palette_excerpt: tuple[int, int] | None = None
    palette_horizon_ms: int | None = None
    room_horizon_ms: int | None = None
    track_provenance: dict = field(default_factory=dict)
    show_background: bool = True
    freeze_palette: bool = False
    show_masks: bool = False
    source: dict = field(default_factory=dict)
    authored_order: frozenset = frozenset()
    room_depth_mask: object = None
    scale_motion: dict = field(default_factory=dict)
    # A time window (format version 5): scene time 0 is source time ``time_offset_ms`` and
    # ``duration_ms`` is the window length. ``source_duration_ms`` keeps the full source length.
    time_offset_ms: int = 0
    source_duration_ms: int | None = None

    def camera_at(self, time_ms):
        return self.camera_track.at(time_ms + self.time_offset_ms) if self.camera_track else self.camera

    def palette_at(self, time_ms):
        time_ms += self.time_offset_ms
        if self.freeze_palette:
            return self.palette_frames[0]
        if self.palette_excerpt:
            start, end = self.palette_excerpt
            time_ms = start + time_ms % (end - start)
        return self.palette_frames[bisect_right(self.palette_times, time_ms) - 1]

    def entity_state_at(self, entity, time_ms):
        name, times, states = entity
        time_ms += self.time_offset_ms
        state = states[bisect_right(times, time_ms) - 1]
        if name in self.motion:
            state = (*state[:2], self.motion[name].at(time_ms), *state[3:])
        if name in self.scale_motion:
            state = (*state[:4], self.scale_motion[name].at(time_ms)[0], *state[5:])
        return state

    def drawables_at(self, time_ms):
        from PIL import Image, ImageChops

        if not 0 <= time_ms < self.duration_ms:
            raise ValueError("Time outside scene duration")
        left, top = self.camera_at(time_ms)
        draws = []
        for entity in self.entities:
            name = entity[0]
            start, sequence, position, depth, scale, phase, loop, visible, mask, draw_order = self.entity_state_at(
                entity, time_ms)
            if visible:
                if isinstance(sequence, CostumeSequence):
                    screen = position[0] - left, position[1] - top
                    palette = self.palette_at(time_ms) if sequence.animated_palette else None
                    frame = sequence.sample(time_ms + self.time_offset_ms - start + phase, palette, self.size, screen)
                else:
                    frame = sequence.sample(time_ms + self.time_offset_ms - start + phase, loop)
                draws.append((depth, position[1], draw_order, name, position, scale, frame, mask))
        def draw_key(row):
            depth, y, order, name = row[:4]
            return (depth, 1, order, y, name) if name in self.authored_order else (depth, 0, y, order, name)
        for _, _, _, name, (x, y), scale, frame, mask in sorted(draws, key=draw_key):
            sprite = indexed_rgba(frame.image, self.palette_at(time_ms)) if frame.palette_name else frame.image
            if scale != 100:
                size = tuple(max(1, n * scale // 100) for n in sprite.size)
                sprite = sprite.resize(size, Image.Resampling.NEAREST)
            dx, dy = (n * scale // 100 for n in frame.offset)
            x, y = x + dx, y + dy
            original_alpha = sprite.getchannel("A")
            if mask is not None:
                occlusion = mask.crop((x, y, x + sprite.width, y + sprite.height))
                sprite = sprite.copy()
                sprite.putalpha(ImageChops.subtract(original_alpha, occlusion))
            yield name, sprite, (x - left, y - top), original_alpha

    def frame_at(self, time_ms):
        left, top = self.camera_at(time_ms)
        width, height = self.size
        background = self.background
        if self.background_animated:
            background = indexed_rgba(background, self.palette_at(time_ms))
        if self.show_background:
            canvas = background.crop((left, top, left + width, top + height))
        else:
            from PIL import Image
            canvas = Image.new("RGBA", self.size)
        for _, sprite, position, _ in self.drawables_at(time_ms):
            canvas.alpha_composite(sprite, position)
        if self.show_masks:
            mask = self.room_depth_mask
            if mask is None:
                mask = next((item for entity in self.entities
                             if (item := self.entity_state_at(entity, time_ms)[8]) is not None), None)
            if mask is not None:
                from PIL import Image
                layer = Image.new("RGBA", self.size, (255, 110, 55, 0))
                layer.putalpha(mask.crop((left, top, left + width, top + height)).point(lambda n: n // 3))
                canvas.alpha_composite(layer)
        return canvas

    def export_png(self, output, fps):
        fps = Fraction(fps)
        if not 0 < fps <= 240:
            raise ValueError("Expected FPS greater than zero and at most 240")
        output = Path(output)
        output.mkdir(parents=True, exist_ok=False)
        step = 1000 / fps
        count = 0
        while (time := count * step) < self.duration_ms:
            self.frame_at(time).save(output / f"frame-{count:06}.png")
            count += 1
        return count
