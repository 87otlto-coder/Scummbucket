"""Boundary inspection and half-open loop sampling for compiled scenes."""

from bisect import bisect_right
from dataclasses import dataclass, replace
from fractions import Fraction
import json
from math import ceil, lcm
from pathlib import Path

from PIL import ImageChops

from .compiled_scene import CostumeSequence

MODES = ("Strict seamless", "Creative seamless", "Standard repeat")
EPSILON = Fraction(1, 1000)
MAX_PERIOD = 600_000


@dataclass(frozen=True)
class LoopRegion:
    start: int
    end: int

    def validate(self, duration):
        if not 0 <= self.start < self.end <= duration:
            raise ValueError(f"Loop region must satisfy 0 ≤ start < end ≤ {duration} ms")

    @property
    def length(self):
        return self.end - self.start

    def wrap(self, time):
        return time if time < self.end else self.start + (time - self.start) % self.length


@dataclass(frozen=True)
class Finding:
    track: str
    status: str
    detail: str


@dataclass
class LoopReport:
    findings: list[Finding]
    first: object
    last: object
    boundary: object
    difference: object

    def allowed(self, mode):
        if mode not in MODES:
            raise ValueError(f"Unknown loop export mode: {mode}")
        statuses = {row.status for row in self.findings}
        if mode == MODES[0]:
            return statuses <= {"Compatible"}
        if mode == MODES[1]:
            return statuses <= {"Compatible", "Authored"}
        return True


def animation_state(state, time):
    start, sequence, _, _, _, offset, repeat, *_ = state
    elapsed = time - start + offset
    if isinstance(sequence, CostumeSequence):
        tick = elapsed // sequence.tick_ms
        phases = tuple(
            0 if len(cursors) == 1 else
            tick if tick < len(cursors) else intro + (tick - intro) % (len(cursors) - intro)
            for cursors, intro in sequence.tracks)
        if any(len(cursors) > 1 for cursors, _ in sequence.tracks):
            return phases, elapsed % sequence.tick_ms
        return phases
    if len(sequence.frames) == 1:
        return 0
    if elapsed < sequence.ends[-1]:
        return elapsed
    if repeat:
        intro = sequence.loop_start_ms
        return intro + (elapsed - intro) % (sequence.ends[-1] - intro)
    return sequence.ends[-1]


def palette_period(scene, start=0):
    """Check the complete recorded timeline, then a tail after a palette introduction."""
    times, palettes = scene.palette_times, scene.palette_frames
    horizon = scene.palette_horizon_ms or scene.duration_ms
    period = recorded_palette_period(times, palettes, horizon)
    anchor = bisect_right(times, start) - 1
    if period is not None or anchor <= 0:
        return period
    origin = times[anchor]
    return recorded_palette_period(tuple(time - origin for time in times[anchor:]),
                                   palettes[anchor:], horizon - origin)


def recorded_palette_period(times, palettes, horizon):
    for i, (period, palette) in enumerate(zip(times[1:], palettes[1:]), 1):
        if period * 2 > horizon:
            break
        if palette != palettes[0] or i * 2 >= len(times) or times[i * 2] != period * 2:
            continue
        next_transition = times[len(times) % i] + period * (len(times) // i)
        if next_transition >= horizon and all(
                palettes[j] == palettes[j % i] and times[j] == times[j % i] + period * (j // i)
                for j in range(i, len(times))):
            return period
    return None


def drawable_on_screen(draws, key, size):
    row = draws.get(key)
    if row is None:
        return False
    (x, y), alpha = row
    box = alpha.getbbox()
    return bool(box and x + box[0] < size[0] and x + box[2] > 0 and
                y + box[1] < size[1] and y + box[3] > 0)


def draw_positions(scene, time):
    return {name: (position, alpha) for name, _, position, alpha in scene.drawables_at(time)}


def inspect_loop(scene, region, fps=30):
    region.validate(scene.duration_ms)
    fps = Fraction(fps)
    if not 0 < fps <= 240:
        raise ValueError("Frame rate must be greater than zero and at most 240")
    probe = replace(scene, duration_ms=scene.duration_ms + 1)
    start, end = region.start, region.end
    before = end - EPSILON
    findings = []
    camera_matches = scene.camera_at(start) == scene.camera_at(end)
    findings.append(Finding("Camera", "Compatible" if camera_matches else "Incompatible",
                            "Same viewport position" if camera_matches else "Set the end camera position to the start"))
    start_draws = draw_positions(probe, start)
    end_draws = draw_positions(probe, end)
    for entity in scene.entities:
        key = entity[0]
        first = scene.entity_state_at(entity, start)
        arriving = scene.entity_state_at(entity, before)
        final = scene.entity_state_at(entity, end)
        reset_at_boundary = arriving[0] != final[0]
        mismatches = []
        if first[2] != final[2]:
            mismatches.append("position")
        if first[7] != final[7]:
            mismatches.append("visibility")
        if first[3:5] != final[3:5] or first[8:] != final[8:]:
            mismatches.append("depth, scale, mask or draw order")
        if first[7] or final[7]:
            if getattr(first[1], "facing", None) != getattr(final[1], "facing", None):
                mismatches.append("facing")
            if first[1] != final[1]:
                mismatches.append("animation or object state")
            elif animation_state(first, start) != animation_state(final, end):
                mismatches.append("animation phase")
            if reset_at_boundary and (arriving[1] != final[1] or
                                      animation_state(arriving, end) != animation_state(final, end)):
                mismatches.append("explicit animation reset")

        motion = scene.motion.get(key)
        jumps = sorted(time for time in motion.jumps if start <= time <= end) if motion else []
        exposed = any(
            drawable_on_screen(draw_positions(probe, time - EPSILON), key, scene.size) or
            drawable_on_screen(draw_positions(probe, time), key, scene.size)
            for time in jumps)
        before_draws = draw_positions(probe, before) if reset_at_boundary else end_draws
        concealed = not any(drawable_on_screen(draws, key, scene.size)
                            for draws in (start_draws, end_draws, before_draws))
        if exposed:
            status, detail = "Incompatible", "A reset is visible. Move both reset points outside the camera."
        elif mismatches and not concealed:
            status, detail = "Incompatible", "Boundary mismatch: " + ", ".join(mismatches) + (
                ". Match the endpoints or adjust the loop duration.")
        elif mismatches or jumps:
            status, detail = "Authored", "Off-screen or hidden reset checked against the rendered sprite bounds"
        else:
            status, detail = "Compatible", "Position, visibility, animation and draw state agree"
        findings.append(Finding(key, status, detail))

    if scene.room_horizon_ms is not None and end > scene.room_horizon_ms:
        findings.append(Finding("Room motion", "Unverified", "Loop extends beyond the packaged room timeline"))

    if scene.palette_frames:
        if scene.palette_at(start) != scene.palette_at(end):
            palette = Finding("Palette", "Incompatible", "Palette values differ across the boundary")
        elif len(scene.palette_frames) == 1:
            palette = Finding("Palette", "Compatible", "Static palette")
        elif scene.palette_excerpt:
            length = scene.palette_excerpt[1] - scene.palette_excerpt[0]
            palette = Finding("Palette", "Authored" if not region.length % length else "Unverified",
                              f"Repeated source excerpt runs every {length} ms")
        else:
            period = palette_period(scene, start)
            valid = end <= (scene.palette_horizon_ms or scene.duration_ms) and period and not region.length % period
            palette = Finding("Palette", "Compatible" if valid else "Unverified",
                              f"Recorded palette period is {period} ms" if valid
                              else "Matching colours alone do not establish the palette cycle phase")
        findings.append(palette)

    step = 1000 / fps
    last_time = start + (ceil(region.length / step) - 1) * step
    first_image = probe.frame_at(start)
    boundary = probe.frame_at(end)
    last_image = probe.frame_at(last_time)
    difference = ImageChops.difference(first_image, boundary)
    equal = difference.getbbox(alpha_only=False) is None
    findings.append(Finding("Rendered boundary", "Compatible" if equal else "Incompatible",
                            "Exact endpoint matches the first frame" if equal
                            else "Exact endpoint differs from the first frame"))
    return LoopReport(findings, first_image, last_image, boundary, difference)


def suggest_lengths(scene, region, fps=30, count=4):
    periods = [Fraction(1000, Fraction(fps)).numerator]
    minimum = 1
    for entity in scene.entities:
        state = scene.entity_state_at(entity, region.start)
        begin, sequence, _, _, _, offset, repeat, visible, *_ = state
        if not visible:
            continue
        if isinstance(sequence, CostumeSequence):
            for cursors, intro in sequence.tracks:
                if len(cursors) > 1:
                    if region.start - begin + offset < intro * sequence.tick_ms:
                        return (), "Move the loop start past the costume initialization."
                    periods.append(sequence.tick_ms * (len(cursors) - intro))
        elif len(sequence.frames) > 1:
            if repeat:
                if region.start - begin + offset < sequence.loop_start_ms:
                    return (), "Move the loop start past the animation introduction."
                periods.append(sequence.ends[-1] - sequence.loop_start_ms)
            elif region.start - begin + offset < sequence.ends[-1]:
                return (), "An active clip has no repeat period. Start later or use a repeating clip."
    if scene.palette_frames and len(scene.palette_frames) > 1:
        period = (scene.palette_excerpt[1] - scene.palette_excerpt[0]) if scene.palette_excerpt else palette_period(scene, region.start)
        if not period:
            return (), "The packaged palette has no established repeat period."
        periods.append(period)
    for track in [*scene.motion.values(), scene.camera_track]:
        if track:
            minimum = max(minimum, max((t - region.start for t in track.times), default=0))
    common = 1
    for period in periods:
        common = lcm(common, period)
        if common > MAX_PERIOD:
            return (), "No common period within 10 minutes. Adjust a wait or use a concealed reset."
    first = max(1, ceil(minimum / common))
    lengths = tuple(common * n for n in range(first, first + count) if common * n <= MAX_PERIOD)
    return lengths, "Candidate lengths align active animation periods and sampling. Inspect the chosen region again."


def export_loop_gif(scene, region, output, fps, mode):
    from .scene_gif import export_scene_gif

    region.validate(scene.duration_ms)
    report = inspect_loop(scene, region, fps)
    if not report.allowed(mode):
        raise ValueError(f"{mode} is blocked by the Loop Inspector.")
    return export_scene_gif(scene, output, fps, loop=True, start_ms=region.start, end_ms=region.end)


def export_loop_png(scene, region, output, fps, repetitions, mode, include_intro=True, modifications=()):
    region.validate(scene.duration_ms)
    fps = Fraction(fps)
    if not 1 <= fps <= 240 or not 1 <= repetitions <= 100:
        raise ValueError("Use a frame rate from 1 to 240 and 1 to 100 repetitions")
    step = 1000 / fps
    segments = [(0, region.start, "intro")] if include_intro and region.start else []
    segments += [(region.start, region.end, "loop")] * repetitions
    frame_count = sum(ceil((end - start) / step) for start, end, _ in segments)
    if frame_count > 12000 or frame_count * scene.size[0] * scene.size[1] > 600_000_000:
        raise ValueError("Loop export exceeds the frame or pixel budget")
    report = inspect_loop(scene, region, fps)
    if not report.allowed(mode):
        raise ValueError(f"{mode} is blocked by the Loop Inspector. Adjust the reported tracks or choose Standard repeat.")
    output = Path(output)
    output.mkdir(parents=False, exist_ok=False)
    index = 0
    rows = []
    for start, end, segment in segments:
        for frame in range(ceil((end - start) / step)):
            time = start + frame * step
            name = f"frame-{index:06d}.png"
            scene.frame_at(time).save(output / name)
            rows.append({"file": name, "source_ms": str(time), "segment": segment,
                         "duration_ms": str(min(step, end - time))})
            index += 1
    (output / "loop.json").write_text(json.dumps({
        "mode": mode, "region_ms": [region.start, region.end], "fps": str(fps),
        "repetitions": repetitions, "authored_changes": list(modifications),
        "source": scene.source, "tracks": scene.track_provenance,
        "findings": [vars(row) for row in report.findings], "frames": rows,
    }, indent=2), encoding="utf-8")
    return index
