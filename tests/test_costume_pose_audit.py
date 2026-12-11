"""Synthetic tests for native anchored pose recurrence; no game data."""
from hashlib import sha256
from struct import pack, pack_into
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scummbucket.classic_costume import ClassicCostume
from scummbucket.costume_pose_audit import (
    anchored_pose_signature, audit_archive, audit_selection, shortest_period, v5_costume_archive,
)


def fixture(commands=(0, 1, 1, 0)):
    raw = bytearray(130)
    raw[:4] = len(raw).to_bytes(4, "little")
    raw[4:8] = b"CO" + bytes([3, 0x58])
    # Visible cels map to both background sentinels, not transparent slots.
    raw[9:11] = bytes([0, 255])
    def ptr(offset, value):
        pack_into("<H", raw, offset, value)
    ptr(24, 88)
    ptr(26, 100)
    ptr(58, 68)
    ptr(60, 73)
    ptr(64, 78)
    raw[68:73] = bytes([0, 128, 0, 0, 3])
    raw[73:78] = bytes([0, 128, 0, 0, 0x83])
    raw[78:83] = bytes([0, 128, 4, 0, 0])
    raw[88:93] = bytes([*commands, 0x79])
    ptr(100, 104)
    ptr(102, 117)
    pack_into("<HHhhhh", raw, 104, 1, 1, 0, 0, 0, 0)
    pack_into("<HHhhhh", raw, 117, 1, 1, 1, 0, 0, 0)
    raw[116] = 0x11
    raw[129] = 0x21
    return bytes(raw)


class CostumePoseAuditTests(unittest.TestCase):
    def test_loop_hold_empty_control_only(self):
        costume = ClassicCostume(fixture())
        a, b, c, d = [audit_selection(costume, slot) for slot in range(4)]
        self.assertEqual(a["behavior"], "repeating_visual_sequence")
        self.assertEqual((a["intro_ticks"], a["cursor_period_ticks"],
                          a["visual_period_ticks"], a["distinct_anchored_poses"]),
                         (0, 4, 4, 2))
        self.assertTrue(a["recurrence_verified"])
        self.assertEqual(b["behavior"], "changing_then_hold")
        self.assertEqual((b["intro_ticks"], b["cursor_period_ticks"],
                          b["visual_period_ticks"], b["distinct_anchored_poses"]),
                         (3, 1, 1, 2))
        self.assertEqual(c["behavior"], "empty")
        self.assertEqual(d["behavior"], "no_drawable_cold_start")
        self.assertIsNone(a["original_tick_ms"])

    def test_visual_period_shorter_than_cursor_period(self):
        for commands, expected in [((0, 0, 0, 0), ("static_pose", 1)),
                                   ((0, 1, 0, 1), ("repeating_visual_sequence", 2))]:
            row = audit_selection(ClassicCostume(fixture(commands)), 0)
            self.assertEqual(row["cursor_period_ticks"], 4)
            self.assertEqual((row["behavior"], row["visual_period_ticks"]), expected)

    def test_identical_decoded_cels_reuse_signatures_without_collapsing_ticks(self):
        costume = ClassicCostume(fixture())
        with patch("scummbucket.costume_pose_audit.anchored_pose_signature",
                   wraps=anchored_pose_signature) as signature:
            row = audit_selection(costume, 0)
        self.assertEqual(signature.call_count, 2)
        self.assertEqual(row["cursor_period_ticks"], 4)
        self.assertEqual(row["visual_period_ticks"], 4)
        self.assertEqual(row["distinct_anchored_poses"], 2)
        hashes = row["pose_sha256"]
        self.assertEqual(hashes[0], hashes[3])
        self.assertEqual(hashes[1], hashes[2])
        self.assertNotEqual(hashes[0], hashes[1])
        # Equal appearance must not merge cels with different relative origins.
        raw = bytearray(fixture((0, 1, 0, 1)))
        raw[10] = raw[9]  # same mapped palette index
        raw[129] = 0x11   # same local palette slot; second cel still displaced
        row = audit_selection(ClassicCostume(bytes(raw)), 0)
        self.assertEqual(row["distinct_anchored_poses"], 2)
        self.assertEqual(row["visual_period_ticks"], 2)

    def test_anchored_signatures_distinguish_sentinel_colors_and_displacement(self):
        costume = ClassicCostume(fixture())
        for cursor, x, color in [(0, 0, 0), (1, -1, 255)]:
            positions = [cursor] + [65535] * 15
            expected = sha256(pack("<4i", x, 0, 1, 1)
                              + bytes([color, 255])).hexdigest()
            result = anchored_pose_signature(costume, 270, positions, (4, 3), (2, 1))
            self.assertEqual(result, (expected, True))
            self.assertEqual(anchored_pose_signature(costume, 270, positions,
                                                     (8, 6), (4, 3)), result)
        self.assertEqual(anchored_pose_signature(costume, 270, [65535] * 16,
                                                 (4, 3), (2, 1)),
                         (sha256(pack("<4i", 0, 0, 0, 0)).hexdigest(), False))

    def test_bounded_and_failed_are_not_static(self):
        self.assertEqual(audit_selection(ClassicCostume(fixture()), 0,
                                         tick_cap=7)["behavior"], "bounded_unexamined")
        raw = bytearray(fixture())
        raw[58:60] = b"\xff\xff"
        self.assertEqual(audit_selection(ClassicCostume(bytes(raw)), 0)["behavior"],
                         "decode_failed")
        self.assertEqual(shortest_period(["a", "b", "a"]), 3)
        self.assertEqual(shortest_period(["a", "b", "a", "b"]), 2)

    def test_archive_inventory_preserves_unresolved_and_unused(self):
        raw = fixture()
        archive = SimpleNamespace(game="monkey", edition="dos-vga-floppy",
                                  sources=[], data={"DISK01.LEC": raw},
                                  entries=[dict(kind="costume", id=1, status="located",
                                                source="DISK01.LEC", offset=0,
                                                size=len(raw), sha256=sha256(raw).hexdigest()),
                                           dict(kind="costume", id=2, status="unresolved"),
                                           dict(kind="costume", id=3, status="unused")])
        report = audit_archive(archive)
        self.assertEqual(report["resource_counts"],
                         {"opened": 1, "unresolved": 1, "unused": 1})
        self.assertEqual(report["counts"], {"repeating_visual_sequence": 1,
                                           "changing_then_hold": 1, "empty": 1,
                                           "no_drawable_cold_start": 1})
        self.assertEqual(len(audit_archive(archive, costume_ids=[1])["resources"]), 1)


    def test_v5_adapter_preserves_links_unlinked_and_failed_slots(self):
        # The v5 two-byte pointer base means the same payload can be wrapped
        # by an eight-byte COST header rather than a six-byte CO header.
        original = fixture()
        raw = b"COST" + (len(original) + 2).to_bytes(4, "big") + original[6:]
        data = raw + raw
        physical = [dict(tag="COST", room_id=9, offset=0, length=len(raw)),
                    dict(tag="COST", room_id=10, offset=len(raw), length=len(raw))]
        links = [
            dict(directory="DCOS", id=0, room_number_raw=0,
                 room_relative_offset=0, status="unused"),
            dict(directory="DCOS", id=1, room_number_raw=9,
                 room_relative_offset=20, room_id=9, status="linked",
                 source_offset=0, byte_length=len(raw)),
            dict(directory="DCOS", id=2, room_number_raw=10,
                 room_relative_offset=20, status="failed"),
        ]
        report = dict(detected_game={"id": "monkey2", "edition_confidence": "structural"},
                      sources=[], resources={"resource_inventory": physical},
                      directory_links={"entries": links}, index={"DCOS": {"slots": 3}})
        archive = v5_costume_archive(report, data)
        result = audit_archive(archive)
        self.assertEqual(result["game"], "monkey2")
        self.assertEqual(result["resource_counts"], {"unused": 1, "opened": 1, "unresolved": 1})
        self.assertEqual(result["unlinked_physical_costumes"][0]["offset"], len(raw))
        self.assertEqual(result["unlinked_physical_costumes"][0]["sha256"], sha256(raw).hexdigest())
        self.assertEqual(len(result["selections"]), 4)
        for row in result["selections"]:
            expected = audit_selection(ClassicCostume(original), row["slot"])
            self.assertEqual({k: v for k, v in row.items() if k != "costume"}, expected)
        links[1]["byte_length"] -= 1
        self.assertEqual(v5_costume_archive(report, data).entries[1]["status"], "unresolved")
        links.pop()
        with self.assertRaisesRegex(ValueError, "Incomplete DCOS"):
            v5_costume_archive(report, data)


if __name__ == "__main__":
    unittest.main()
