"""Compare the scene compiler palette schedule with a timed reference trace."""

import argparse
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path

from .extraction import _write_new_verified
from .palette_probe import PaletteProbeError, advance_palette, decode_room_background_indexed
from .palette_trace import MAX_TRACE_SIZE, TraceInvalid, _validate_trace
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
    return {"status": "failed" if mismatches else "matched_from_captured_palette",
            "archive_palette_difference_indices": [
                i for i in range(256) if initial[3*i:3*i+3] != captured[3*i:3*i+3]],
            "baseline": ("captured_palette_and_cycle_counters" if counters is not None
                         else "captured_palette_zero_cycle_counters"),
            "initial_cycle_counters_observed": counters is not None,
            "scene_time_offset_ms": 1,
            "samples_checked": len(results), "samples_matched": len(results) - len(mismatches),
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
        report = compare_timing(bg["initial_palette"], room, trace, archive_sha)
        report.update(room_id=room["room_id"], archive_sha256=archive_sha, trace_sha256=sha256(raw).hexdigest())
        _write_new_verified(args.output, (json.dumps(report, indent=2) + "\n").encode())
    except (OSError, ValueError, TraceInvalid, PaletteProbeError) as exc:
        parser.exit(1, f"Palette timing audit error: {exc}\n")
    print(f"Matched {report['samples_matched']} of {report['samples_checked']} captured palette samples")
    return 2 if report["first_mismatch"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
