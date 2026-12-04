import os
import struct
import unittest

from scummbucket.archive_v4 import V4Archive, decode_masks
from scummbucket.classic_costume import ClassicCostume
from scummbucket.costume_playback import CostumePlayback
from scummbucket.game_archive import open_archive


class MaskTests(unittest.TestCase):
    def test_v4_mask_strip_offsets_may_share_a_suffix(self):
        # A complete first strip may extend beyond its neighbour's start.
        plane = struct.pack("<HHH", 9, 6, 7) + bytes([2, 0x82, 0x80])
        with self.assertRaises(ValueError):
            decode_masks(plane[:-1], 16, 2)
        mask = decode_masks(plane + bytes(2), 16, 2)["zp01"]
        self.assertEqual((mask[0], mask[6], mask[8], mask[16], mask[24]), (255, 255, 255, 255, 255))


class SoundRenditionTests(unittest.TestCase):
    @staticmethod
    def chunk(tag, payload):
        return struct.pack("<I2s", len(payload) + 6, tag) + payload

    def test_bounded_prefix_is_explicit_and_does_not_read_past_parent(self):
        wa = self.chunk(b"WA", b"speaker")
        ad = self.chunk(b"AD", b"adlib")
        nested = self.chunk(b"SO", self.chunk(b"WA", b"other"))
        invalid = struct.pack("<I2s", 256, b"SO") + b"short"
        parent = self.chunk(b"SO", wa + ad + nested + invalid)
        archive = object.__new__(V4Archive)
        archive.data = {"disk": parent + b"\x00" * 300}
        entry = {"source": "disk", "offset": 0, "size": len(parent)}
        with self.assertRaisesRegex(ValueError, "Invalid v4 chunk length"):
            archive.sound_renditions(entry)
        rows = archive.sound_renditions(entry, allow_bounded_prefix=True)
        self.assertEqual([row["hardware"] for row in rows], ["pcspk", "adlib"])
        self.assertEqual([row["size"] for row in rows], [len(wa), len(ad)])
        for row in rows:
            self.assertEqual(row["recovery"]["parent_end"], len(parent))
            self.assertIn("Invalid v4 chunk length", row["recovery"]["diagnostic"])
        archive.data["disk"] = self.chunk(b"SO", invalid)
        entry["size"] = len(archive.data["disk"])
        with self.assertRaises(ValueError):
            archive.sound_renditions(entry, allow_bounded_prefix=True)

    def test_valid_container_stays_strict_and_has_no_recovery_marker(self):
        archive = object.__new__(V4Archive)
        raw = self.chunk(b"SO", self.chunk(b"AD", b"valid"))
        archive.data = {"disk": raw}
        entry = {"source": "disk", "offset": 0, "size": len(raw)}
        strict = archive.sound_renditions(entry)
        self.assertEqual(strict, archive.sound_renditions(entry, allow_bounded_prefix=True))
        self.assertNotIn("recovery", strict[0])


@unittest.skipUnless(os.environ.get("SCUMMBUCKET_MI1_ARCHIVE"), "Private MI1 fixture absent")
class PrivateMI1Tests(unittest.TestCase):
    def test_archive_and_native_room_background(self):
        archive = open_archive(os.environ["SCUMMBUCKET_MI1_ARCHIVE"])
        self.assertEqual((archive.game, archive.edition), ("monkey", "dos-vga-floppy"))
        self.assertEqual(archive.inventory()["counts"]["room"], 83)
        background = archive.background(7)
        self.assertEqual((background["width"], background["height"]), (320, 144))
        self.assertEqual(len(background["initial_palette"]), 768)
        self.assertEqual(len(background["masks"]["zp01"]), 320 * 144)

    def test_font_and_costume_use_shared_rendering_models(self):
        archive = open_archive(os.environ["SCUMMBUCKET_MI1_ARCHIVE"])
        self.assertEqual(len(archive.fonts()), 4)
        font = archive.font(archive.fonts()[0])
        self.assertEqual((font["font_height"], font["bits_per_pixel"]), (8, 1))
        self.assertTrue(any(glyph["code"] == ord("M") and any(glyph["slots"]) for glyph in font["glyphs"]))
        entry, = [row for row in archive.entries if row["kind"] == "costume" and row["id"] == 1]
        start = entry["offset"]
        costume = ClassicCostume(archive.data[entry["source"]][start:start + entry["size"]])
        player = CostumePlayback(costume)
        player.select(1, 180)
        self.assertTrue(any(costume.limb(i, cursor) is not None for i, cursor in enumerate(player.pose())))
