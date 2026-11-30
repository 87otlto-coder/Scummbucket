"""Compare an observed COST limb trace against archive-authored playback."""

import re

from .compiled_scene import integer
from .costume_playback import direct_poses
from .scene_compile import linked_costumes, read_archive, read_costume


def parse_actor_log(log, *, room, actor, animation):
    """Select the first matching start/advance segment matching the request."""
    trace = None
    for line in log.splitlines():
        match = re.search(r"SB-COST (start|advance) ([\d ]+)\s*!?$", line)
        if not match:
            continue
        values = [int(n) for n in match[2].split()]
        if len(values) != 22:
            raise ValueError("Malformed SB-COST trace row")
        source_room, source_actor, costume, frame, facing, time, *positions = values
        if (source_room, source_actor) != (room, actor):
            continue
        if match[1] == "start":
            if trace is not None:
                break
            if frame == animation:
                trace = {"costume": costume, "animation": frame, "facing": facing, "samples": []}
        if trace is None:
            continue
        if (costume, frame, facing) != (trace["costume"], trace["animation"], trace["facing"]):
            break
        samples = trace["samples"]
        samples.append({"tick": len(samples), "time_ms": time, "limb_positions": positions})
    if trace is None or len(trace["samples"]) < 2:
        raise ValueError("No matching actor start followed by an advance")
    return trace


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
