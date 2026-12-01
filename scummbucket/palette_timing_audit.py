"""Compare the scene compiler palette schedule with a timed reference trace."""

import argparse
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from .extraction import _write_new_verified
from .palette_probe import PaletteProbeError, advance_palette, decode_room_background_indexed
from .palette_trace import MAX_TRACE_SIZE, TraceInvalid, _rgb_hex, _validate_trace
from .scene_compile import palette_timeline, read_archive, timeline_cycles


def divergence_details(room, initial, samples, counters, mismatch):
    cycles, _ = timeline_cycles(room, counters)
    palette = bytearray(initial)
    for sample in samples[:mismatch["sequence"]]:
        before = bytes(palette)
        counters_before = {cycle["id"]: cycle["counter"] for cycle in cycles}
        delta = max(sample["var_timer"], sample["var_timer_next"])
        rotations = advance_palette(palette, cycles, delta=delta)
    changed = mismatch["differing_palette_indices"]
    observed = sample["observed_palette"]
    return {
        "var_timer": sample["var_timer"], "var_timer_next": sample["var_timer_next"],
        "counter_delta": delta, "predicted_rotations": rotations,
        "indices": [
            {"index": i, "before_rgb": list(before[3*i:3*i+3]),
             "expected_rgb": list(palette[3*i:3*i+3]), "observed_rgb": list(observed[3*i:3*i+3])}
            for i in changed],
        "cycles_intersecting_divergence": [
            {"id": cycle["id"], "range": [cycle["start_color"], cycle["end_color"]],
             "direction": cycle["direction_from_flag_bit_1"], "delay": cycle["delay_counter_units"],
             "predicted_counter_before": counters_before[cycle["id"]],
             "predicted_counter_after": cycle["counter"],
             "rotation_would_require_counter_at_least": max(0, cycle["delay_counter_units"] - delta)}
            for cycle in cycles if any(cycle["start_color"] <= i <= cycle["end_color"] for i in changed)],
    }


def import_cycle_state(raw, trace, room):
    """Validate a paired pre/post capture and extract independently observed counters."""
    lines = raw.decode("ascii").splitlines()
    header = "SBP4STATE\t1\tsequence\tposition\tRGB\tcycle_id,counter,delay,flags,start,end"
    if not lines or lines[0] != header or len(lines) != 1 + 2 * len(trace["samples"]):
        raise ValueError("Palette state capture header or sample count differs")
    snapshots = []
    for index, line in enumerate(lines[1:]):
        sequence, position, rgb, *encoded = line.split("\t")
        if int(sequence) != index // 2 + 1 or position != ("after" if index % 2 else "before"):
            raise ValueError("Palette state samples are out of order")
        state = [tuple(map(int, item.split(","))) for item in encoded]
        if len(state) != 16 or any(len(c) != 6 or c[0] != i or
                                   any(not 0 <= v <= 65535 for v in c)
                                   for i, c in enumerate(state, 1)):
            raise ValueError("Invalid captured cycle state")
        snapshots.append((_rgb_hex(rgb, "Capture palette"), state))
    initial = _rgb_hex(trace["initial_palette_rgb_hex"], "Initial palette")
    if snapshots[0][0] != initial:
        raise ValueError("Pre-update state palette differs from the trace baseline")
    cycles, _ = timeline_cycles(room)
    expected = [(c["id"], c["delay_counter_units"], c["flags_raw"], c["start_color"], c["end_color"])
                for c in cycles]
    baseline_counters = {str(c[0]): snapshots[0][1][c[0] - 1][1] for c in expected}
    if "initial_cycle_counters" in trace and trace["initial_cycle_counters"] != baseline_counters:
        raise ValueError("Sidecar counters disagree with the trace baseline counters")
    palette_changes = []
    state_changes = []
    for sequence, sample in enumerate(trace["samples"], 1):
        before, after = snapshots[2*sequence - 2:2*sequence]
        if after[0] != _rgb_hex(sample["palette_rgb_hex"], "Observed palette"):
            raise ValueError(f"Post-update state palette disagrees at sample {sequence}")
        prior = snapshots[2*sequence - 3] if sequence > 1 else before
        changed_indices = [i for i in range(256) if prior[0][3*i:3*i+3] != before[0][3*i:3*i+3]]
        if changed_indices:
            palette_changes.append({"sequence": sequence, "indices": changed_indices})
        changed_ids = [i for i, (a, b) in enumerate(zip(prior[1], before[1]), 1) if a != b]
        if changed_ids:
            state_changes.append({"sequence": sequence, "cycle_ids": changed_ids})
    actual = [(c[0], *snapshots[0][1][c[0] - 1][2:]) for c in expected]
    if actual != expected:
        raise ValueError("Initial effective cycle definitions differ from authored room cycles")
    modeled, _ = timeline_cycles(room, baseline_counters)
    palette = bytearray(initial)
    counter_mismatches = []
    for sequence, sample in enumerate(trace["samples"], 1):
        delta = max(sample["var_timer"], sample["var_timer_next"])
        advance_palette(palette, modeled, delta=delta)
        observed = snapshots[2 * sequence - 1][1]
        differing = [
            {"id": cycle["id"], "expected": cycle["counter"],
             "observed": observed[cycle["id"] - 1][1]}
            for cycle in modeled if cycle["counter"] != observed[cycle["id"] - 1][1]
        ]
        if differing:
            counter_mismatches.append({"sequence": sequence, "cycles": differing})
    return baseline_counters, {"inter_update_palette_changes": palette_changes,
                               "inter_update_cycle_state_changes": state_changes,
                               "counter_mismatches": counter_mismatches}


def compare_timing(initial, room, trace, source_sha):
    captured, samples = _validate_trace(trace, room_id=room["room_id"], source_sha=source_sha)
    elapsed = [item.get("elapsed_ms") for item in trace["samples"]]
    if (any(type(time) is not int or time < 0 for time in elapsed)
            or elapsed != sorted(set(elapsed))):
        raise ValueError("Trace elapsed_ms values must be nonnegative and strictly increasing")

    # Reserve scene time zero for the pre-update baseline. The offset preserves
    # all wall-clock intervals while placing the first observed update at 1 ms.
    updates = [{"at_ms": time + 1, "counter_delta": max(s["var_timer"], s["var_timer_next"])}
               for time, s in zip(elapsed, samples)]
    counters = trace.get("initial_cycle_counters")
    if "initial_cycle_counters" in trace and counters is None:
        raise ValueError("Initial cycle counters cannot be null")
    times, frames, diagnostics = palette_timeline(
        room, captured, {"updates": updates}, elapsed[-1] + 2, initial_counters=counters)
    results = []
    for time, sample in zip(elapsed, samples):
        index = bisect_right(times, time + 1) - 1
        actual = frames[index * 768:(index + 1) * 768] if index >= 0 else captured
        expected = sample["observed_palette"]
        differences = [i for i in range(256) if actual[3*i:3*i+3] != expected[3*i:3*i+3]]
        results.append({"sequence": sample["sequence"], "elapsed_ms": time,
                        "differing_palette_indices": differences})
    mismatches = [row for row in results if row["differing_palette_indices"]]
    deltas = Counter(update["counter_delta"] for update in updates)
    return {"status": "failed" if mismatches else "matched_from_captured_palette",
            "archive_palette_difference_indices": [
                i for i in range(256) if initial[3*i:3*i+3] != captured[3*i:3*i+3]],
            "baseline": ("captured_palette_and_cycle_counters" if counters is not None
                         else "captured_palette_zero_cycle_counters"),
            "initial_cycle_counters_observed": counters is not None,
            "scene_time_offset_ms": 1,
            "samples_checked": len(results), "samples_matched": len(results) - len(mismatches),
            "counter_delta_counts": {str(delta): count for delta, count in sorted(deltas.items())},
            "first_mismatch": mismatches[0] if mismatches else None,
            "first_divergence_details": (
                divergence_details(room, captured, samples, counters, mismatches[0]) if mismatches else None),
            "samples": results, "cycle_diagnostics": diagnostics,
            "trace_authenticated": False, "composited_pixels_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--state-sidecar", type=Path)
    parser.add_argument("--require-timer-delta", type=int,
                        help="Require this effective timer delta at every captured update")
    args = parser.parse_args()
    try:
        if not 1 <= args.trace.stat().st_size <= MAX_TRACE_SIZE:
            raise ValueError("Palette trace size is outside supported bounds")
        raw = args.trace.read_bytes()
        trace = json.loads(raw)
        if not isinstance(trace, dict):
            raise ValueError("Palette trace must be a JSON object")
        archive, data = read_archive(args.archive)
        room = next((r for r in archive["scene_inventory"]["rooms"] if r["room_id"] == trace.get("room_id")), None)
        if room is None:
            raise ValueError("Trace room is absent from the archive")
        bg = decode_room_background_indexed(data, room_offset=room["room_offset"], room_length=room["room_size"])
        archive_sha = archive["sources"][1]["sha256"]
        sidecar = None
        if args.state_sidecar:
            _validate_trace(trace, room_id=room["room_id"], source_sha=archive_sha)
            if not 1 <= args.state_sidecar.stat().st_size <= 2 * MAX_TRACE_SIZE:
                raise ValueError("Palette state sidecar size is outside supported bounds")
            sidecar_raw = args.state_sidecar.read_bytes()
            counters, sidecar = import_cycle_state(sidecar_raw, trace, room)
            trace["initial_cycle_counters"] = counters
            sidecar["sha256"] = sha256(sidecar_raw).hexdigest()
        report = compare_timing(bg["initial_palette"], room, trace, archive_sha)
        if sidecar is not None:
            report["state_sidecar"] = sidecar
            if sidecar["counter_mismatches"]:
                report["status"] = "failed"
        if args.require_timer_delta is not None:
            required = args.require_timer_delta
            if not 0 <= required <= 65535:
                raise ValueError("Required timer delta must be in 0..65535")
            matched = report["counter_delta_counts"].get(str(required), 0) == report["samples_checked"]
            report["timer_delta_requirement"] = {"delta": required, "matched": matched}
            if not matched:
                report["status"] = "failed"
        report.update(room_id=room["room_id"], archive_sha256=archive_sha, trace_sha256=sha256(raw).hexdigest())
        _write_new_verified(args.output, (json.dumps(report, indent=2) + "\n").encode())
    except (OSError, ValueError, TraceInvalid, PaletteProbeError) as exc:
        parser.exit(1, f"Palette timing audit error: {exc}\n")
    print(f"Matched {report['samples_matched']} of {report['samples_checked']} captured palette samples")
    if sidecar is not None:
        print(f"Counter mismatches: {len(sidecar['counter_mismatches'])} sampled updates")
    if args.require_timer_delta is not None and not report["timer_delta_requirement"]["matched"]:
        print(f"Required delta {args.require_timer_delta} was not present at every sampled update; "
              f"observed {report['counter_delta_counts']}")
    return 2 if report["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
