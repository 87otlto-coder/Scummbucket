import os
from pathlib import Path
import unittest

from scummbucket.classic_costume import ClassicCostume, TruncatedCelError, apply_depth, compose
from scummbucket.classic_scale import paint_scaled
from scummbucket.costume_playback import direct_poses
from scummbucket.scene_compile import read_costume


def sample(runs=b"\x11\x02\x20\x03"):
    # Two 3-pixel columns. The transparent run and extended run use local slots.
    chunk = bytearray(124)
    chunk[:4] = b"COST"
    chunk[8:10] = bytes([11, 0x58])
    chunk[10:13] = bytes([99, 42, 7])

    def pointer(offset, target):
        chunk[offset:offset+2] = (target - 2).to_bytes(2, "little")

    pointer(26, 96)
    pointer(28, 104)
    pointer(30, 104)
    pointer(76, 86)  # Walking toward the left
    chunk[86:94] = bytes([0, 192, 0, 0, 2, 3, 0, 0])
    chunk[96:100] = bytes([0, 0x78, 0, 0x79])
    pointer(104, 112)
    ClassicCostume.header.pack_into(chunk, 112, 2, 3, -1, -2, 1, 1)
    chunk.extend(runs)
    chunk[4:8] = len(chunk).to_bytes(4, "big")
    return ClassicCostume(bytes(chunk))


def sample_32(runs=bytes([0x0b, 0xfb])):
    # Minimal synthetic v5 32-color COST: two columns, three pixels each.
    # Local slot 0 is transparent, slot 1 maps to index 42, slot 31 to 77.
    chunk = bytearray(140)
    chunk[:4] = b"COST"
    chunk[8:10] = bytes([11, 0x59])
    chunk[11] = 42
    chunk[41] = 77

    def pointer(offset, target):
        chunk[offset:offset + 2] = (target - 2).to_bytes(2, "little")

    pointer(42, 112)
    pointer(44, 120)
    pointer(92, 100)  # Animation 8 (walking left), shifted by 16 colors.
    chunk[100:108] = bytes([0, 192, 0, 0, 2, 3, 0, 0])
    chunk[112:116] = bytes([0, 0x78, 0, 0x79])
    pointer(120, 128)
    ClassicCostume.header.pack_into(chunk, 128, 2, 3, 0, -2, 0, 0)
    chunk.extend(runs)
    chunk[4:8] = len(chunk).to_bytes(4, "big")
    return ClassicCostume(bytes(chunk))


class CostumeTests(unittest.TestCase):
    def test_empty_cel_draws_nothing_and_keeps_limb_movement(self):
        raw = bytearray(sample().data[:124])
        ClassicCostume.header.pack_into(raw, 112, 0, 0, -72, -86, 1, -1)
        raw[97] = 1
        raw[106:108] = (len(raw) - 2).to_bytes(2, "little")
        raw.extend(ClassicCostume.header.pack(1, 1, 0, 0, 0, 0) + b"\x11")
        raw[4:8] = len(raw).to_bytes(4, "big")
        costume = ClassicCostume(bytes(raw))
        pose = [0, 1] + [65535] * 14
        pixels, placements = compose(costume, bytes(16), 4, 1, 1, 90, pose)
        self.assertEqual([p["limb"] for p in placements], [0, 1])
        self.assertEqual(placements[0]["size"], [0, 0])
        self.assertEqual(placements[1]["origin"], [2, 2])
        self.assertEqual(pixels, bytes(10) + bytes([42]) + bytes(5))
        scaled = bytearray(16)
        paint_scaled(costume, scaled, 4, 1, 1, 90, pose, 255)
        self.assertEqual(bytes(scaled), pixels)

    def test_truncated_cel_reports_missing_pixels_at_resource_boundary(self):
        raw = bytearray(sample(b"\x12\x21").data)
        ClassicCostume.header.pack_into(raw, 112, 2, 2, 0, 0, 0, 0)
        with self.assertRaises(TruncatedCelError) as failure:
            ClassicCostume(bytes(raw)).limb(0, 0)
        self.assertEqual(failure.exception.details, {
            "cel_offset": 112, "payload_offset": 124, "resource_limit": 126,
            "decoded_pixels": 3, "required_pixels": 4,
        })

    def test_archive_costume_cannot_borrow_pixels_from_next_resource(self):
        raw = bytearray(sample(b"\x12\x21").data)
        ClassicCostume.header.pack_into(raw, 112, 2, 2, 0, 0, 0, 0)
        prefix = b"archive"
        archive = prefix + raw + b"CHAR" + bytes(8)
        costume = read_costume(archive, {"source_offset": len(prefix), "byte_length": len(raw)})
        with self.assertRaises(TruncatedCelError) as failure:
            costume.limb(0, 0)
        self.assertEqual(failure.exception.details["decoded_pixels"], 3)
        self.assertEqual(failure.exception.details["resource_limit"], len(raw))

    def test_columns_palette_transparency_mirroring_and_limb_motion(self):
        costume = sample()
        state = [0, 0] + [65535] * 14
        result, limbs = compose(costume, bytes([9]) * 12, 4, 1, 2, 270, state)
        self.assertEqual([p["origin"] for p in limbs], [[2, 0], [1, -1]])
        self.assertEqual(list(result), [7, 7, 42, 9, 7, 7, 9, 9, 9, 7, 9, 9])

    def test_reverse_tick_wrap_skips_event_and_stops_retained_limb(self):
        costume = sample()
        for observed, drawn in [(0, 2), (2, 0)]:
            state = [observed, 0] + [65535] * 14
            self.assertEqual(costume.drawn_walk_positions(2, 270, state), [drawn] + [65535] * 15)
            self.assertEqual(state[1], 0)
        with self.assertRaises(ValueError):
            costume.drawn_walk_positions(2, 270, [1, 0] + [65535] * 14)

    def test_rejects_malformed_runs_and_pointers(self):
        for runs in (b"\x17", b"\x10", b"\x10\x00", b"\x13"):
            with self.subTest(runs=runs), self.assertRaises(ValueError):
                sample(runs).limb(0, 0)
        with self.assertRaises(ValueError):
            sample().limb(2, 0)

    def test_32_color_palette_and_three_bit_rle(self):
        for encoded in (bytes([0x0b, 0xfb]), bytes([0x08, 0x03, 0xfb])):
            with self.subTest(encoded=encoded):
                costume = sample_32(encoded)
                self.assertEqual(costume.colors, 32)
                self.assertEqual(len(costume.palette), 32)
                cel = costume.limb(0, 0)[1]
                self.assertEqual(cel.slots, bytes([1] * 3 + [31] * 3))
                state = [0] + [65535] * 15
                result, placements = compose(
                    costume, bytes([9]) * 12, 4, 1, 2, 90, state
                )
                self.assertEqual(result, bytes([9, 42, 77, 9] * 3))
                self.assertEqual(placements[0]["origin"], [1, 0])

    def test_32_color_local_zero_is_transparent(self):
        costume = sample_32(bytes([0x03, 0xfb]))
        state = [0] + [65535] * 15
        result, _ = compose(costume, bytes([9]) * 12, 4, 1, 2, 90, state)
        self.assertEqual(result, bytes([9, 9, 77, 9] * 3))

    def test_32_color_invalid_runs_are_rejected(self):
        for encoded in (bytes([0x08]), bytes([0x08, 0x00]), bytes([0x17]), bytes([0x0b, 0xfc])):
            with self.subTest(encoded=encoded), self.assertRaises(ValueError):
                sample_32(encoded).limb(0, 0)

    def test_zero_area_cel_moves_next_limb_without_drawing_pixels(self):
        # Synthetic first limb has no pixels but moves the origin of limb 1.
        # Keep the second limb at an independently addressed cel.
        from struct import pack_into
        data = bytearray(sample().data)
        offset = len(data)
        data.extend(bytes(15))
        data[30:32] = (offset - 2).to_bytes(2, "little")
        data[offset:offset + 2] = offset.to_bytes(2, "little")
        ClassicCostume.header.pack_into(data, 112, 0, 0, 0, 0, 2, -1)
        ClassicCostume.header.pack_into(data, offset + 2, 1, 3, 0, 0, 0, 0)
        data[offset + 14] = 0x13  # Slot 1, length 3.
        data[4:8] = len(data).to_bytes(4, "big")
        source = bytes(data)
        costume = ClassicCostume(source)

        zero_cel = costume.limb(0, 0)[1]
        self.assertEqual((zero_cel.width, zero_cel.height), (0, 0))
        self.assertEqual((zero_cel.move_x, zero_cel.move_y), (2, -1))
        self.assertEqual(zero_cel.slots, b"")
        pixels, placed = compose(
            costume, bytes([9]) * 36, 6, 1, 1, 90,
            [0, 0] + [65535] * 14)
        self.assertEqual([p["origin"] for p in placed], [[1, 1], [3, 2]])
        self.assertEqual([p["size"] for p in placed], [[0, 0], [1, 3]])
        for y in range(6):
            for x in range(6):
                expected = 42 if x == 3 and y in (2, 3, 4) else 9
                self.assertEqual(pixels[y * 6 + x], expected)
        self.assertEqual(costume.data, source)

    def test_unknown_costume_format_remains_unsupported(self):
        cost = bytearray(sample_32().data)
        cost[9] = 0x60
        with self.assertRaisesRegex(ValueError, "16/32-color"):
            ClassicCostume(bytes(cost))

    def test_partial_animation_retains_base_limbs_and_honors_explicit_clear(self):
        data = bytearray(sample().data)
        data[68:70] = (86 - 2).to_bytes(2, "little")
        data[76:78] = (91 - 2).to_bytes(2, "little")
        data[84:86] = (len(data) - 2).to_bytes(2, "little")
        data[8] = 12
        data[86:91] = bytes([0, 64, 0, 0, 0])
        data[91:96] = bytes([0, 128, 0, 0, 0])
        data.extend(bytes([0, 64, 255, 255]))
        data[4:8] = len(data).to_bytes(4, "big")
        costume = ClassicCostume(bytes(data))
        poses, _, _ = direct_poses(costume, 2, 270)
        self.assertEqual(poses[0][:2], (0, 65535))
        poses, _, _ = direct_poses(costume, 2, 270, base_animation=1)
        self.assertEqual(poses[0][:2], (0, 0))
        poses, _, _ = direct_poses(costume, 3, 270, base_animation=1)
        self.assertEqual(poses[0][:2], (65535, 65535))

    def test_one_shot_limb_holds_its_terminal_cel(self):
        raw = bytearray(sample().data)
        raw[90] = 0x82
        raw[93] = 0x81
        raw[97:101] = bytes(4)
        poses, mode, start = direct_poses(ClassicCostume(bytes(raw)), 2, 270)
        self.assertEqual(mode, "once")
        self.assertEqual([pose[:2] for pose in poses], [(0, 3), (1, 4), (2, 4)])
        raw[93] = 1
        poses, mode, start = direct_poses(ClassicCostume(bytes(raw)), 2, 270)
        self.assertEqual((mode, start), ("intro-cycle", 2))
        self.assertEqual([pose[:2] for pose in poses], [(0, 3), (1, 4), (2, 3), (2, 4)])

    def test_mask_preserves_background_indices(self):
        self.assertEqual(apply_depth(bytes(range(8)), bytes([30])*8, b"\x81"),
                         bytes([30, 1, 2, 3, 4, 5, 6, 30]))
    @unittest.skipUnless(os.getenv("SCUMMBUCKET_COSTUME_FIXTURE"), "private Room 23 evidence")
    def test_all_original_frame_pairs(self):
        from tools.verify_room23_costume import verify
        result = verify(Path(os.environ["SCUMMBUCKET_COSTUME_FIXTURE"]))
        self.assertEqual([r["id"] for r in result["frames"]], list(range(1, 88)))
        self.assertEqual(result["totals"], {"control": 0, "normal": 0})
        self.assertEqual(sum(r["suppressed_indices"] for r in result["frames"]), 2036)
        self.assertEqual(result["frames"][29]["suppressed_indices"], 546)
