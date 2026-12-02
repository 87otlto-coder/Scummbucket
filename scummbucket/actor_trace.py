"""Compare an observed COST limb trace against archive-authored playback."""

import re

from .compiled_scene import integer
from .costume_playback import CostumePlayback, direct_poses
from .scene_compile import linked_costumes, read_archive, read_costume


def actor_log_rows(log):
    for line in log.splitlines():
        match = re.search(r"SB-COST (start|advance|direction) ([\d ]+)\s*!?$", line)
        if not match:
            continue
        values = [int(n) for n in match[2].split()]
        if len(values) != 22:
            raise ValueError("Malformed SB-COST trace row")
        yield match[1], values


def parse_actor_log(log, *, room, actor, animation):
    """Select the first matching start/advance segment matching the request."""
    trace = None
    for kind, values in actor_log_rows(log):
        source_room, source_actor, costume, frame, facing, time, *positions = values
        if (source_room, source_actor) != (room, actor):
            continue
        if kind == "start":
            if trace is not None:
                break
            if frame == animation:
                trace = {"costume": costume, "animation": frame, "facing": facing, "samples": []}
        if trace is None:
            continue
        if kind == "direction":
            break
        if (costume, frame, facing) != (trace["costume"], trace["animation"], trace["facing"]):
            break
        samples = trace["samples"]
        samples.append({"tick": len(samples), "time_ms": time, "limb_positions": positions})
    if trace is None or len(trace["samples"]) < 2:
        raise ValueError("No matching actor start followed by an advance")
    return trace


def compare_actor_timeline(archive, log, *, room, actor):
    """Replay observed selections and ticks from fresh state without seeding cursors."""
    report, data = read_archive(archive)
    costumes = linked_costumes(report)
    playback = cold = None
    resource_id = previous_selection = None
    last_time = -1
    mismatches = []
    cold_mismatches = []
    samples = starts = advances = turns = inherited = 0
    for kind, row in actor_log_rows(log):
        source_room, source_actor, resource, animation, facing, time, *positions = row
        if (source_room, source_actor) != (room, actor):
            continue
        if playback is None and kind == "direction":
            continue
        if time < last_time:
            raise ValueError("Actor timeline times must be nondecreasing")
        last_time = time
        if resource != resource_id:
            if kind != "start" or resource not in costumes:
                raise ValueError("Actor timeline must start with a linked costume selection")
            resource_id = resource
            playback = CostumePlayback(read_costume(data, costumes[resource]))
        selection = animation, facing
        if kind == "start":
            before = tuple(playback.limbs)
            playback.select(*selection)
            cold = CostumePlayback(playback.costume)
            cold.select(*selection)
            previous_selection = selection
            starts += 1
            inherited += sum(old is not None and old is new for old, new in zip(before, playback.limbs))
        elif kind == "direction":
            if animation != previous_selection[0]:
                raise ValueError("Actor direction event changes the animation")
            playback.turn(facing)
            cold.turn(facing)
            previous_selection = selection
            turns += 1
        else:
            if selection != previous_selection:
                raise ValueError("Actor timeline advances without a matching selection")
            playback.tick()
            cold.tick()
            advances += 1
        if any(not 0 <= value <= 65535 for value in positions):
            raise ValueError("Actor cursor is outside uint16")
        for predictor, differences in ((playback, mismatches), (cold, cold_mismatches)):
            for limb, (state, value) in enumerate(zip(predictor.limbs, positions)):
                expected = state.cursor | (0x8000 if state.hold_last else 0) if state is not None else 65535
                if expected != value:
                    differences.append({"sample": samples, "time_ms": time, "limb": limb,
                                        "expected": expected, "observed": value})
        samples += 1
    if starts < 2 or not advances:
        raise ValueError("Actor timeline requires consecutive selections and at least one advance")
    return {"room": room, "actor": actor, "samples": samples, "selections": starts, "direction_changes": turns,
            "retained_limb_states_at_selection": inherited, "mismatches": mismatches,
            "cold_start_mismatches": cold_mismatches,
            "scope": "cursor and one-shot flag comparison using externally observed selections, directions and advances"}


def compare_actor_trace(archive, trace):
    """Predict from elapsed animation ticks; observed cursors only score the result."""
    resource = integer(trace["costume"], "costume ID")
    animation = integer(trace["animation"], "animation")
    facing = integer(trace["facing"], "facing")
    report, data = read_archive(archive)
    costumes = linked_costumes(report)
    if resource not in costumes:
        raise ValueError(f"No linked COST resource {resource}")
    poses, mode, loop_start = direct_poses(read_costume(data, costumes[resource]), animation, facing)
    rows = trace["samples"]
    if not rows:
        raise ValueError("Actor trace needs at least one sample")
    previous_tick = previous_time = -1
    compared = set()
    mismatches = []
    wrapped = False
    for sample in rows:
        tick = integer(sample["tick"], "sample tick")
        time = integer(sample["time_ms"], "sample time")
        if tick <= previous_tick or time < previous_time:
            raise ValueError("Sample ticks must increase and times must be nondecreasing")
        previous_tick, previous_time = tick, time
        observed = sample["limb_positions"]
        if not isinstance(observed, list) or len(observed) != 16 or any(
                type(value) is not int or not 0 <= value <= 65535 for value in observed):
            raise ValueError("Each sample needs sixteen uint16 limb positions")
        index = tick
        if index >= len(poses):
            if mode == "once":
                index = len(poses) - 1
            else:
                index = loop_start + (index - loop_start) % (len(poses) - loop_start)
                wrapped = True
        compared.add(index)
        for limb, (expected, value) in enumerate(zip(poses[index], observed)):
            # The runtime high bit marks a one-shot limb, except for the inactive sentinel.
            cursor = value if value == 65535 else value & 0x7fff
            if expected != cursor:
                mismatches.append({"tick": tick, "limb": limb, "expected": expected,
                                   "observed": cursor})
    return {"costume": resource, "animation": animation, "facing": facing,
            "playback": mode, "samples": len(rows), "poses_covered": len(compared),
            "poses_total": len(poses), "sampled_after_wrap": wrapped, "mismatches": mismatches}
