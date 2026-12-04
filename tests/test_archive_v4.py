import os
import struct
import unittest

from scummbucket.archive_v4 import decode_masks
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
