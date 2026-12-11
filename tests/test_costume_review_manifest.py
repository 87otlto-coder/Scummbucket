"""Synthetic coverage tests for the exhaustive MI1 review manifest."""
from hashlib import sha256
from types import SimpleNamespace
import unittest

from scummbucket.classic_costume import ClassicCostume
from scummbucket.costume_review_manifest import build_review_manifest, selection_record


def fixture():
    # v4 CO, one declared animation with four directional slots.
    # First slot has a one-pixel cel; second is empty; third has zero
    # selected limbs; fourth has an invalid animation record pointer.
    raw = bytearray(105)
    raw[:4] = len(raw).to_bytes(4, "little")
    raw[4:8] = b"CO" + bytes([3, 0x58])
    raw[9] = 1

    def ptr(offset, target):
        raw[offset:offset + 2] = target.to_bytes(2, "little")

    ptr(24, 80)
    ptr(26, 86)
    ptr(58, 68)
    ptr(62, 74)
    ptr(64, 65535)
    raw[68:73] = bytes([0, 128, 0, 0, 0])
    ptr(86, 92)
    ClassicCostume.header.pack_into(raw, 92, 1, 1, 0, 0, 0, 0)
    raw[104] = 0x11
    return bytes(raw)


class CostumeReviewManifestTests(unittest.TestCase):
    def test_directional_statuses_and_timing(self):
        costume = ClassicCostume(fixture())
        rows = [selection_record(costume, slot) for slot in range(4)]
        self.assertEqual([r["facing"] for r in rows], [270, 90, 180, 0])
        self.assertEqual([r["status"] for r in rows],
                         ["drawable_standalone", "empty",
                          "no_drawable_standalone", "decode_failed"])
        self.assertEqual(rows[0]["cursor_span_ticks"], 1)
        self.assertEqual(rows[0]["preview_bounds"], [1, 1])
        self.assertIsNone(rows[0]["original_tick_ms"])
        self.assertEqual(rows[2]["legacy_batch_status"], "failed")
        self.assertEqual(rows[3]["legacy_batch_status"], "failed")

    def test_manifest_retains_unresolved_and_unused_directory_entries(self):
        raw = fixture()
        archive = SimpleNamespace(game="monkey", edition="dos-vga-floppy",
                                  sources=[], data={"DISK01.LEC": raw},
                                  entries=[
            dict(kind="costume", id=1, status="located", source="DISK01.LEC",
                 offset=0, size=len(raw), sha256=sha256(raw).hexdigest()),
            dict(kind="costume", id=2, status="unresolved", reason="invalid chunk"),
            dict(kind="costume", id=3, status="unused"),
            dict(kind="room", id=4, status="located")
        ])
        manifest = build_review_manifest(archive)
        self.assertEqual(manifest, build_review_manifest(archive))
        self.assertEqual(manifest["costume_counts"],
                         {"opened": 1, "unresolved": 1, "unused": 1})
        self.assertEqual(manifest["legacy_batch_counts"],
                         {"playable": 1, "empty": 1, "failed": 2})
        self.assertEqual(len(manifest["selections"]), 4)
        self.assertEqual(manifest["costumes"][1]["reason"], "invalid chunk")


if __name__ == "__main__":
    unittest.main()
