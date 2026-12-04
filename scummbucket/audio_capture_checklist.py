"""Prioritize native sequenced renditions that still need verified WAV captures."""

import argparse
from collections import Counter
import json
from math import ceil, isfinite
from pathlib import Path
import wave

from .audio_boundaries import audit_boundaries
from .audio_media import verified_capture
from .mi2_audio_render import DRIVERS, RATE


PRIORITIES = {
    "linear_end_candidate": 1,
    "independent_track_endpoints": 2,
    "authored_control_flow": 3,
    "runtime_dependency_possible": 3,
}


def observed_end_budget(evidence):
    if not evidence["natural_end_verified"] or evidence["trailing_zero_pcm_frames"] < evidence["mixer_block_frames"]:
        return None
    stop_frame = evidence["observed_stop"]["frame"]
    signal_end = evidence["last_nonzero_pcm_frame"] + 1
    # Allow half a second after both the signal and the entire stop block.
    floor = max(stop_frame + evidence["mixer_block_frames"], signal_end) + RATE // 2
    seconds = ceil(floor / RATE)
    if seconds > 600:
        return None
    return {"basis": "verified_trace_end", "seconds": seconds, "frames": seconds * RATE, "sample_rate": RATE,
            "stop_block_frame": stop_frame, "signal_end_frame_exclusive": signal_end,
            "minimum_frames": floor}


def initial_trace_window(rendition):
    estimates = [row.get("linear_microseconds") for row in rendition.get("track_endpoints", [])]
    if not estimates or any(type(value) not in (int, float) or not isfinite(value) or value < 0 for value in estimates):
        return None
    endpoint = max(estimates)
    seconds = ceil(endpoint / 1_000_000) + 2
    if seconds > 600:
        return None
    return {"basis": "static_endpoint_probe", "seconds": seconds, "endpoint_microseconds": endpoint}


def control_flow_capture(rendition):
    events = rendition.get("control_events", [])
    hooks = {event["hook_id"] for event in events if event["type"] == "jump_hook"}
    markers = {marker for event in events if event["type"] == "marker" for marker in event["marker_ids"]}
    conditional_hooks = sorted(hooks - {0})
    unknown = sum(event["type"] == "unknown" for event in events)
    default_probe = bool(0 in hooks or any(event["type"] == "loop" for event in events))
    return {
        "standalone_default_probe": default_probe,
        "conditional_jump_hooks": conditional_hooks,
        "marker_ids": sorted(markers),
        "unknown_events": unknown,
        "context_capture_needed": bool(conditional_hooks or markers or unknown),
    }


def capture_checklist(report, captures):
    hardware = {tag: driver for driver, (_, tag) in DRIVERS.items()}
    rows = {}
    for sound in report["sounds"]:
        for rendition in sound["renditions"]:
            tag = rendition["tag"]
            if tag not in hardware:
                continue
            key = sound["id"], tag
            if key in rows:
                raise ValueError(f"Ambiguous native rendition for sound {key[0]} / {tag!r}")
            rows[key] = dict(sound=key[0], tag=tag, hardware=hardware[tag], rendition=rendition)

    qualified = set()
    trace_ends = set()
    budgets = {}
    trace_only = set()
    failures = []
    for directory in captures:
        try:
            evidence, wav, _ = verified_capture(directory, report["sources"])
            key = evidence["sound"], evidence["rendition_tag"]
            if key not in rows:
                raise ValueError("Capture has no matching native sequenced rendition")
        except (EOFError, KeyError, OSError, TypeError, ValueError, wave.Error) as exc:
            failures.append({"directory": str(directory), "reason": str(exc)})
            continue
        if wav is not None:
            qualified.add(key)
        else:
            trace_only.add(key)
            if evidence["natural_end_verified"]:
                trace_ends.add(key)
                budget = observed_end_budget(evidence)
                if budget and (key not in budgets or budget["minimum_frames"] > budgets[key]["minimum_frames"]):
                    budgets[key] = budget

    pending = []
    trace_queue = []
    control_counts = Counter()
    for key, row in rows.items():
        if key in qualified:
            continue
        rendition = row["rendition"]
        status = rendition["boundary_status"]
        endpoints = rendition.get("track_endpoints", [])
        priority = 0 if key in trace_ends else PRIORITIES.get(status, 4)
        if priority in (1, 2) and not endpoints:
            priority = 4
        pending.append(dict(row, priority=priority, trace_only=key in trace_only,
                            observed_natural_end=key in trace_ends, capture_budget=budgets.get(key)))
        if status in ("authored_control_flow", "runtime_dependency_possible"):
            control = control_flow_capture(rendition)
            pending[-1]["control_flow_capture"] = control
            control_counts["standalone_default_probe"] += control["standalone_default_probe"]
            control_counts["context_capture_needed"] += control["context_capture_needed"]
            control_counts["standalone_without_context_flags"] += (
                control["standalone_default_probe"] and not control["context_capture_needed"])
        if key not in trace_only and priority in (1, 2):
            window = initial_trace_window(rendition)
            if window:
                trace_queue.append({**window, "sound": row["sound"], "hardware": row["hardware"],
                                    "tag": row["tag"], "boundary_status": status, "priority": priority})
    pending.sort(key=lambda row: (row["priority"], row["hardware"], row["sound"]))
    trace_queue.sort(key=lambda row: (row["priority"], row["seconds"], row["endpoint_microseconds"],
                                     row["hardware"], row["sound"]))
    return {"schema": "scummbucket-audio-capture-checklist/1", "sources": report["sources"],
            "eligible_wav_renditions": len(qualified),
            "pending_by_hardware": dict(Counter(row["hardware"] for row in pending)),
            "pending_by_priority": dict(Counter(row["priority"] for row in pending)),
            "pending": pending, "trace_queue": trace_queue, "control_flow_counts": dict(control_counts),
            "capture_failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--capture", action="append", type=Path, default=[])
    args = parser.parse_args()
    try:
        result = capture_checklist(audit_boundaries(args.archive), args.capture)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        parser.exit(2, f"Capture checklist failed: {exc}\n")
    print(json.dumps(result, indent=2))
    return 2 if result["capture_failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
