"""Synthetic object-relationship tests: no original game data."""
from hashlib import sha256
import struct
from types import SimpleNamespace
import unittest

from scummbucket.object_relationship_audit import audit_archive, compare_background, verb_table


def chunk(tag, body):
    return struct.pack("<I2s", len(body) + 6, tag) + body


def bitmap(value, tail=b""):
    return struct.pack("<II", 73, 8) + bytes([1]) + bytes([value]) * 64 + tail


def fixture():
    data = bytearray()
    entries = []
    children = []
    def add(kind, oid, tag, raw, room=None):
        offset = len(data)
        data.extend(raw)
        e = dict(kind=kind, id=oid, status="located", source="DISK01.LEC",
                 offset=offset, size=len(raw), sha256=sha256(raw).hexdigest())
        if room is not None:
            e["room"] = room
        entries.append(e)
        return e

    parts = [(b"HD", struct.pack("<HH", 8, 8)), (b"PA", bytes([0, 3]) + bytes(768)),
             (b"CC", struct.pack(">HBB", 20, 2, 3) + bytes(60)),
             (b"BM", bitmap(2))]
    room = chunk(b"RO", b"".join(chunk(tag, body) for tag, body in parts))
    add("room", 1, b"RO", room)
    start = 6
    for tag, body in parts:
        end = start + 6 + len(body)
        children.append(SimpleNamespace(tag=tag.decode(), offset=start, end=end))
        start = end
    for oid in (1, 2, 3, 4):
        body = bytearray(14)
        struct.pack_into("<H", body, 0, oid)
        body[5], body[11] = 1, 8
        add("object_code", oid, b"OC", chunk(b"OC", body), 1)
        entries.append(dict(kind="global_object", id=oid, object_class=0, owner=15, state=0))
    # One nonzero mask, one valid empty image, one missing counterpart,
    # one malformed mask whose color pixels are still decodable.
    valid_mask = struct.pack("<HH", 6, 4) + bytes([0x88, 0x80])
    invalid_mask = struct.pack("<HH", 5, 4) + bytes([0x88])
    for oid, body in ((1, bitmap(3, valid_mask)), (2, b""), (4, bitmap(2, invalid_mask))):
        add("object_image", oid, b"OI", chunk(b"OI", struct.pack("<H", oid) + body), 1)
    entries.append(dict(kind="room", id=2, status="unresolved", reason="synthetic"))
    return SimpleNamespace(game="monkey", edition="dos-vga-floppy", sources=[],
                           data={"DISK01.LEC": bytes(data)}, entries=entries,
                           room_children={1: children})


class ObjectRelationshipTests(unittest.TestCase):
    def test_pairs_empty_mask_and_palette(self):
        report = audit_archive(fixture())
        self.assertEqual(report["summary"]["objects"], 4)
        self.assertEqual(report["summary"]["pairing"], {"paired": 3, "ambiguous_or_unpaired": 1})
        self.assertEqual(report["summary"]["bitmaps"], {"decoded": 2, "empty": 1, "unpaired": 1})
        first, empty, unpaired, failed = report["objects"]
        self.assertEqual(first["masks"]["zp01"]["set_pixels"], 8)
        self.assertEqual(first["palette_cycle_index_intersections"], {"1": [3]})
        self.assertEqual(first["background_comparison"]["different_indices"], 64)
        self.assertEqual(first["opaque_pixels"], 64)
        self.assertEqual(empty["bitmap_status"], "empty")
        self.assertEqual(unpaired["status"], "ambiguous_or_unpaired")
        self.assertEqual(failed["mask_status"], "failed")
        self.assertEqual(failed["background_comparison"]["different_indices"], 0)
        self.assertEqual(report["rooms"][0]["background_cycle_indices"], {"1": [2]})
        self.assertEqual(report["room_directory_diagnostics"][0]["id"], 2)
        self.assertTrue(all(r["runtime_membership"] == "unverified" for r in report["objects"]))

    def test_clipping_and_transparency(self):
        row = compare_background(bytes([1, 2, 3, 4]), bytes([255, 0, 255, 255]),
                                 (4, 1), (-1, 0), bytes([2, 7]), (2, 1))
        self.assertEqual((row["opaque_in_bounds"], row["different_indices"]), (1, 1))
        row = compare_background(bytes([1, 2, 3, 4]), bytes([255]) * 4,
                                 (4, 1), (1, 0), bytes([0, 1]), (2, 1))
        self.assertEqual((row["opaque_in_bounds"], row["different_indices"]), (1, 0))

    def test_verb_bounds_and_resource_hash(self):
        self.assertEqual(verb_table(bytes(20))["diagnostic"], None)
        self.assertIsNotNone(verb_table(bytes(19))["diagnostic"])
        archive = fixture()
        entry = next(e for e in archive.entries if e["kind"] == "object_image" and e["id"] == 1)
        entry["sha256"] = "0" * 64
        row = audit_archive(archive)["objects"][0]
        self.assertEqual(row["bitmap_status"], "decode_failed")
        self.assertIn("hash mismatch", row["bitmap_error"])


if __name__ == "__main__":
    unittest.main()
