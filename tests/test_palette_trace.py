"""Synthetic external palette trace comparison tests (NOT runtime captures)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path
import unittest

from scummbucket.cli import main
from scummbucket.inspector import XOR_KEY, inspect, _read_pair
from scummbucket.palette_probe import (
    advance_palette, decode_room_background_indexed, prepare_cycles,
)
from scummbucket.palette_trace import (
    TraceInvalid, compare_palette_samples, verify_palette_trace,
)
from scummbucket.palette_timing_audit import compare_timing
from scummbucket.scene_compile import read_archive
from test_inspector import index, make_zip
from test_palette_probe import fixture


class PrivatePaletteTimingRegression(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("SCUMMBUCKET_M4_NORMAL_TRACE")
                         and os.environ.get("SCUMMBUCKET_M4_GAME"), "Private palette fixtures unavailable")
    def test_room23_normal_trace_matches_all_256_updates(self):
        trace = json.loads(Path(os.environ["SCUMMBUCKET_M4_NORMAL_TRACE"]).read_bytes())
        archive, data = read_archive(os.environ["SCUMMBUCKET_M4_GAME"])
        room = next(room for room in archive["scene_inventory"]["rooms"] if room["room_id"] == 23)
        bg = decode_room_background_indexed(data, room_offset=room["room_offset"], room_length=room["room_size"])
        result = compare_timing(bg["initial_palette"], room, trace, archive["sources"][1]["sha256"])
        self.assertEqual((result["samples_checked"], result["samples_matched"]), (256, 256))
        self.assertEqual(result["archive_palette_difference_indices"], [1, 2, 3, 6])


class PaletteTraceTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.archive = self.root / "test-game.zip"
        make_zip(self.archive, a=index(), b=fixture())
        self.inspection = inspect(self.archive)
        self.assertEqual(self.inspection["status"], "success")
        _, original, _, _ = _read_pair(self.archive)
        self.original_sha = hashlib.sha256(original).hexdigest()
        decoded = bytes(value ^ XOR_KEY for value in original)
        room = self.inspection["resources"]["rooms"][0]
        self.bg = decode_room_background_indexed(
            decoded, room_offset=room["room_offset"], room_length=room["room_size"])
        self.records = room["palette_cycles"]
        self.palette = self.bg["initial_palette"]
        self.trace = self.make_trace()
        self.trace_path = self.root / "trace.json"
        self.save_trace()

    def make_trace(self):
        cycles, issues = prepare_cycles(self.records)
        self.assertEqual(issues, [])
        palette = bytearray(self.palette)
        pairs = ((2, 4), (4, 2), (0, 0), (5, 5))
        samples = []
        for seq, (timer, next_timer) in enumerate(pairs, 1):
            advance_palette(palette, cycles, delta=max(timer, next_timer))
            samples.append({
                "sequence": seq, "var_timer": timer,
                "var_timer_next": next_timer,
                "palette_rgb_hex": palette.hex(),
            })
        return {
            "schema_version": "0.1", "room_id": 1,
            "game_resource_sha256": self.original_sha,
            "capture_point": "after_cyclePalette_before_palManipulate",
            "engine_commit": "synthetic-2026",
            "capture_method": "synthetic unit test, NOT ScummVM",
            "initial_palette_rgb_hex": self.palette.hex(),
            "samples": samples,
        }

    def save_trace(self):
        self.trace_path.write_text(json.dumps(self.trace, indent=2), encoding="utf-8")

    def test_timed_compiler_audit_detects_first_color_divergence(self):
        for sample, time in zip(self.trace["samples"], [0, 9, 31, 104]):
            sample["elapsed_ms"] = time
        room = {"room_id": 1, "palette_cycles": self.records}
        different_archive_palette = b"\xff" + self.palette[1:]
        report = compare_timing(different_archive_palette, room, self.trace, self.original_sha)
        self.assertEqual(report["samples_matched"], 4)
        self.assertEqual(report["archive_palette_difference_indices"], [0])
        self.trace["samples"][1]["palette_rgb_hex"] = different_archive_palette.hex()
        report = compare_timing(self.palette, room, self.trace, self.original_sha)
        self.assertEqual(report["first_mismatch"],
                         {"sequence": 2, "elapsed_ms": 9, "differing_palette_indices": [0]})

    def test_observed_initial_counter_controls_first_rotation(self):
        trace = self.trace
        trace["samples"] = trace["samples"][:1]
        sample = trace["samples"][0]
        sample.update(elapsed_ms=0, var_timer=1, var_timer_next=0)
        room = {"room_id": 1, "palette_cycles": self.records}
        unknown = compare_timing(self.palette, room, trace, self.original_sha)
        details = unknown["first_divergence_details"]
        self.assertEqual(details["predicted_rotations"], [])
        self.assertEqual(details["cycles_intersecting_divergence"][0]["rotation_would_require_counter_at_least"], 3)
        self.assertEqual(details["indices"][0]["index"], 5)
        trace["initial_cycle_counters"] = {"1": 3}
        observed = compare_timing(self.palette, room, trace, self.original_sha)
        self.assertEqual(observed["samples_matched"], 1)
        self.assertTrue(observed["initial_cycle_counters_observed"])

    def test_all_matching_palettes_success_but_not_authenticated(self):
        outcome = compare_palette_samples(
            self.palette, self.records, self.trace, room_id=1,
            source_sha=self.original_sha)
        self.assertEqual(outcome["status"], "success")
        self.assertEqual(outcome["samples_checked"], 4)
        self.assertEqual(outcome["samples_matched"], 4)
        self.assertEqual(outcome["samples_mismatched"], 0)
        self.assertEqual(outcome["first_mismatch_sequence"], None)
        self.assertFalse(outcome["trace_authenticated"])
        self.assertFalse(outcome["gameplay_execution_verified"])
        self.assertEqual([s["counter_delta"] for s in outcome["samples"]],
                         [4, 4, 0, 5])
        self.assertEqual([len(s["rotation_events"]) for s in outcome["samples"]],
                         [1, 1, 0, 1])

    def test_first_palette_mismatch_reports_differing_indices(self):
        # Sequence 2 rotates back to the original palette. Deliberately
        # change one color to demonstrate an exact, observable mismatch.
        changed = bytearray(self.palette)
        changed[5 * 3] ^= 1
        self.trace["samples"][1]["palette_rgb_hex"] = changed.hex()
        outcome = compare_palette_samples(
            self.palette, self.records, self.trace, room_id=1,
            source_sha=self.original_sha)
        self.assertEqual(outcome["first_mismatch_sequence"], 2)
        self.assertEqual(outcome["samples"][1]["first_differing_palette_indices"], [5])

    def test_initial_palette_divergence_is_explicit(self):
        wrong = bytearray(self.palette)
        wrong[3] ^= 1
        self.trace["initial_palette_rgb_hex"] = wrong.hex()
        with self.assertRaises(TraceInvalid) as caught:
            compare_palette_samples(
                self.palette, self.records, self.trace, room_id=1,
                source_sha=self.original_sha)
        self.assertEqual(caught.exception.code, "TRACE_INITIAL_PALETTE_MISMATCH")

    def test_corrupt_provenance_and_sequence_rejected(self):
        original = self.trace["game_resource_sha256"]
        self.trace["game_resource_sha256"] = "a" * 64
        with self.assertRaises(TraceInvalid) as caught:
            compare_palette_samples(self.palette, self.records, self.trace,
                                    room_id=1, source_sha=original)
        self.assertEqual(caught.exception.code, "TRACE_SOURCE_MISMATCH")
        self.trace["game_resource_sha256"] = original
        self.trace["samples"][0]["sequence"] = 2
        with self.assertRaises(TraceInvalid) as caught:
            compare_palette_samples(self.palette, self.records, self.trace,
                                    room_id=1, source_sha=original)
        self.assertEqual(caught.exception.code, "TRACE_SEQUENCE_INVALID")

    def test_rejects_bad_capture_point_bad_rgb_and_bool_timers(self):
        self.trace["capture_point"] = "after_palManipulate"
        with self.assertRaises(TraceInvalid) as caught:
            compare_palette_samples(self.palette, self.records, self.trace,
                                    room_id=1, source_sha=self.original_sha)
        self.assertEqual(caught.exception.code, "TRACE_CAPTURE_POINT_INVALID")
        self.trace["capture_point"] = "after_cyclePalette_before_palManipulate"
        self.trace["samples"][0]["palette_rgb_hex"] = "GG"
        with self.assertRaises(TraceInvalid) as caught:
            compare_palette_samples(self.palette, self.records, self.trace,
                                    room_id=1, source_sha=self.original_sha)
        self.assertEqual(caught.exception.code, "TRACE_PALETTE_INVALID")
        self.trace["samples"][0]["palette_rgb_hex"] = self.palette.hex()
        self.trace["samples"][0]["var_timer"] = True
        with self.assertRaises(TraceInvalid) as caught:
            compare_palette_samples(self.palette, self.records, self.trace,
                                    room_id=1, source_sha=self.original_sha)
        self.assertEqual(caught.exception.code, "TRACE_TIMER_INVALID")

    def test_input_result_source_unchanged(self):
        before = self.archive.read_bytes()
        result = verify_palette_trace(self.archive, self.trace_path, room_id=1)
        self.assertEqual(result["status"], "success", result["diagnostics"])
        self.assertEqual(result["result"]["samples_checked"], 4)
        self.assertEqual(self.archive.read_bytes(), before)
        self.assertEqual(result["source"]["resource_sha256"], self.original_sha)
        self.assertEqual(result["trace_sha256"],
                         hashlib.sha256(self.trace_path.read_bytes()).hexdigest())

    def test_incorrect_room_and_missing_trace_report_errors(self):
        report = verify_palette_trace(self.archive, self.trace_path, room_id=2)
        self.assertEqual(report["status"], "failed")
        self.assertIn("TRACE_ROOM_NOT_FOUND", [e["code"] for e in report["diagnostics"]])
        report = verify_palette_trace(self.archive, self.root / "not-found.json", room_id=1)
        self.assertEqual(report["status"], "failed")
        self.assertIn("TRACE_INPUT_ERROR", [e["code"] for e in report["diagnostics"]])

    def test_invalid_json_and_oversized_trace_are_failures(self):
        self.trace_path.write_text("{invalid", encoding="utf-8")
        result = verify_palette_trace(self.archive, self.trace_path, room_id=1)
        self.assertEqual(result["status"], "failed")
        self.assertIn("TRACE_INPUT_ERROR", [e["code"] for e in result["diagnostics"]])
        self.trace_path.write_bytes(b"0" * (1024 * 1024 + 1))
        result = verify_palette_trace(self.archive, self.trace_path, room_id=1)
        self.assertEqual(result["status"], "failed")
        self.assertIn("TRACE_SIZE_INVALID", [e["code"] for e in result["diagnostics"]])

    def test_full_verifier_exposes_mismatch_diagnostic(self):
        changed = bytearray(self.palette)
        changed[5 * 3] ^= 1
        self.trace["samples"][2]["palette_rgb_hex"] = changed.hex()
        self.save_trace()
        result = verify_palette_trace(self.archive, self.trace_path, room_id=1)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["result"]["first_mismatch_sequence"], 3)
        self.assertIn("RUNTIME_PALETTE_MISMATCH",
                      [d["code"] for d in result["diagnostics"]])

    def test_cli_json_and_never_overwrite_report(self):
        report_path = self.root / "result.json"
        stdout = io.StringIO()
        argv = ["verify-palette-trace", str(self.archive), "--room", "1",
                "--trace", str(self.trace_path), "--output", str(report_path),
                "--json"]
        with contextlib.redirect_stdout(stdout):
            self.assertEqual(main(argv), 0)
        self.assertEqual(json.loads(stdout.getvalue())["status"], "success")
        self.assertEqual(json.loads(report_path.read_text())["status"], "success")
        old = report_path.read_bytes()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(argv), 2)
        self.assertEqual(report_path.read_bytes(), old)


if __name__ == "__main__":
    unittest.main()
