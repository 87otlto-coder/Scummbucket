import struct
from types import SimpleNamespace
import unittest

from scummbucket.asset_coverage import cold_start_coverage
from scummbucket.font_decode import decode_font, render_glyph_run
from scummbucket.music import sound_rendition_chunks
from scummbucket.palette_probe import decode_room_background_indexed, PaletteProbeError
from scummbucket.costume_playback import CostumePlayback, direct_poses


def chunk(tag, payload):
    return tag + struct.pack(">I", len(payload)+8) + payload


class M4CoverageTests(unittest.TestCase):
    def test_long_joint_cycle_is_proven_by_independent_limb_periods(self):
        class Fixture:
            table_start = 10
            commands = 80

            @property
            def max_animation_slot(self):
                return self.data[8]

            def __init__(self):
                self.data = bytearray(182)
                self.data[44] = 50
                self.data[50:61] = struct.pack("<HHBHBHB", 0xE000, 0, 46, 47, 52, 100, 0x81)

            def pointer(self, position):
                return self.data[position]

            def limb(self, number, position):
                return position, SimpleNamespace(slots=b"\x01")

        result = cold_start_coverage(Fixture(), 0, 270)
        self.assertEqual(result["status"], "long_cycle_decoded")
        self.assertEqual(result["joint_cursor_period_ticks"], 2491)
        self.assertEqual(result["joint_cursor_settle_ticks"], 1)
        self.assertEqual(result["drawable_cursors"], 102)

    def test_bitmap_text_honors_signed_bearings_and_explicit_slot_colors(self):
        try:
            import PIL
        except ImportError:
            self.skipTest("Pillow is required")
        payload = bytes(21) + struct.pack("<BBHII", 2, 3, 2, 12, 17)
        payload += struct.pack("<BBbbB", 2, 1, -1, 1, 0b01000000)
        payload += struct.pack("<BBbbB", 1, 2, 1, -1, 0b00100000)
        font = decode_font(chunk(b"CHAR", payload))
        image, origin = render_glyph_run(font, [0, 1], {1: (1, 2, 3), 2: (23, 45, 67)})
        self.assertEqual(origin, (1, 1))
        self.assertEqual(image.size, (4, 4))
        self.assertEqual(image.getpixel((0, 2)), (1, 2, 3, 255))
        self.assertEqual(image.getpixel((3, 1)), (23, 45, 67, 255))
        self.assertEqual(sum(channel == 255 for channel in image.getchannel("A").tobytes()), 2)
        with self.assertRaisesRegex(ValueError, "slot 2"):
            render_glyph_run(font, [0, 1], {1: (1, 2, 3)})

    def test_stateful_costume_inherits_and_advances_hidden_limbs(self):
        class Fixture:
            table_start = 10
            commands = 140
            max_animation_slot = 15

            def pointer(self, pos):
                return int.from_bytes(self.data[pos:pos + 2], "little")

        fixture = Fixture()
        fixture.data = bytearray(150)
        fixture.data[8] = 15
        fixture.data[140:150] = bytes((0, 0x7c, 1, 0x78, 2, 0x79, 0x7a, 3, 0x7b, 4))
        for index, offset, record in (
            (0, 90, (0, 192, 0, 0, 4, 7, 0, 130)),
            (4, 100, (0, 128, 5, 0, 0)),
            (8, 110, (0, 128, 6, 0, 0)),
            (12, 120, (0, 64, 255, 255)),
        ):
            struct.pack_into("<H", fixture.data, 44 + index * 2, offset)
            fixture.data[offset:offset + len(record)] = bytes(record)
        playback = CostumePlayback(fixture)
        playback.select(0, 270)
        self.assertEqual(playback.pose()[:2], (0, 7))
        playback.tick()
        self.assertEqual(playback.pose()[:2], (2, 8))
        playback.select(1, 270)
        playback.tick()
        self.assertEqual(playback.pose()[:2], (65535, 9))
        playback.select(2, 270)
        self.assertEqual(playback.pose()[:2], (4, 9))
        self.assertEqual((playback.animation_counter, playback.sound_counter), (1, 1))
        playback.select(3, 270)
        playback.tick()
        self.assertEqual(playback.pose()[:2], (0, 65535))

        from scummbucket.compiled_scene import CostumeSequence
        from scummbucket.workbench_costume_state import CostumeTimeline, initial_player, with_tracks

        timeline = CostumeTimeline()
        base = CostumeSequence(fixture, (), 270, 100, 255, bytes(768), False)
        first = {"selection": {"animation": 0}}
        follow = {"selection": {"animation": 1}}
        initial, _ = with_tracks(base, initial_player(base, first["selection"]), 270)
        timeline.select(initial, first, 0, 100)
        state, origin, phase = timeline.select(base, follow, 100, 100)
        self.assertEqual(state.tracks[1][0][0], 9)
        self.assertEqual(origin["transition"]["previous_animation"], 0)
        self.assertEqual(phase, 0)

    def test_sound_rendition_boundaries_and_zero_length_wrapper(self):
        rendition = struct.pack(">4sI", b"ADL ", 1) + b"x"
        for declared in (0, len(rendition)):
            with self.subTest(declared=declared):
                sound = chunk(b"SOUN", struct.pack(">4sI", b"SOU ", declared) + rendition)
                self.assertEqual(sound_rendition_chunks(sound, 0, len(sound)),
                                 (declared, [(b"ADL ", 16, len(sound))]))
                with self.assertRaises(ValueError):
                    sound_rendition_chunks(sound, 0, len(sound) - 1)

    def test_font_slot_order_and_offsets(self):
        payload = bytes(21) + struct.pack("<BBHII", 2, 8, 2, 0, 12)
        payload += struct.pack("<BBbbB", 2, 2, -1, 1, 0b00011011)
        f = decode_font(chunk(b"CHAR", payload))
        self.assertEqual(f["declared_slots"], 2)
        self.assertEqual(f["glyphs"][0]["code"], 1)
        self.assertEqual(f["glyphs"][0]["slots"], bytes([0,1,2,3]))
        self.assertEqual(f["glyphs"][0]["advance"], 1)
        with self.assertRaises(ValueError):
            decode_font(chunk(b"CHAR", payload[:-1]))

    def test_mixed_transparent_and_opaque_room_strips(self):
        smap = chunk(b"SMAP", struct.pack("<II", 16, 25) +
                     bytes([1])+bytes([5])*8+bytes([149])+bytes([5,6])*4)
        room = chunk(b"ROOM", chunk(b"RMHD",struct.pack("<HH",16,1))+
                     chunk(b"CLUT",bytes(768))+chunk(b"TRNS",bytes([5,0]))+
                     chunk(b"RMIM",chunk(b"IM00",smap)))
        with self.assertRaises(PaletteProbeError):
            decode_room_background_indexed(room, room_offset=0, room_length=len(room))
        r = decode_room_background_indexed(room,room_offset=0,room_length=len(room),
                                           allow_transparency=True)
        self.assertEqual(r["indexed_pixels"],bytes([5])*8+bytes([5,6])*4)
        self.assertEqual(r["alpha"],bytes([255])*8+bytes([0,255])*4)
        self.assertEqual(r["transparent_strips"],1)

    def test_blank_cel_preserves_tick_and_stop_is_not_accepted(self):
        class Fixture:
            table_start = 10
            commands = 80

            @property
            def max_animation_slot(self):
                return self.data[8]
            def __init__(self, code):
                self.data = bytearray(100)
                self.data[8] = 3
                self.data[50:55] = bytes([0,128,0,0,1])
                self.data[80:82] = bytes([0,code])
            def pointer(self, pos):
                return 50
        poses,mode,start = direct_poses(Fixture(0x7b),0,0)
        self.assertEqual([p[0] for p in poses],[0,1])
        self.assertEqual(mode,"cycle")
        with self.assertRaises(ValueError):
            direct_poses(Fixture(0x79),0,0)
