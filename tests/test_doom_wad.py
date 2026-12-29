"""The Doom WAD reader, music converter and texture assembly (made-up data only)."""

import json
import struct
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scummbucket import piano_roll
from scummbucket.cli import main
from scummbucket.doom_music import convert_mus, decode_music
from scummbucket.doom_textures import assemble, column_runs, decode_recipes
from scummbucket.doom_wad import (Wad, WadError, decode, decode_colormaps, decode_flat, decode_palettes, decode_picture, decode_sound,
                                  find_wad, inventory, sprite_views)
from tests import doom_fixture as fx


class PictureTests(unittest.TestCase):
    def test_posts_leave_gaps_transparent(self):
        found = decode_picture(fx.picture(2, 4, [[(0, [1]), (2, [2, 3])], []], left=-3, top=9))
        self.assertEqual((found.width, found.height, found.left, found.top), (2, 4, -3, 9))
        self.assertEqual(found.pixels, bytes([1, 0, 0, 0, 2, 0, 3, 0]))
        self.assertEqual(found.alpha, bytes([255, 0, 0, 0, 255, 0, 255, 0]))

    def test_columns_may_share_their_data(self):
        data = bytearray(fx.solid(2, 1, 4))
        data[12:16] = data[8:12]
        self.assertEqual(decode_picture(bytes(data)).pixels, b"\4\4")

    def test_every_cut_is_an_error_not_a_crash(self):
        whole = fx.picture(2, 4, [[(0, [1]), (2, [2, 3])], [(1, [9])]])
        for length in range(len(whole)):
            with self.subTest(length=length), self.assertRaises(WadError):
                decode_picture(whole[:length])

    def test_bad_pictures_are_refused(self):
        inside = bytearray(fx.solid(1, 1, 4))
        inside[8:12] = struct.pack("<I", 4)
        for data, reason in ((fx.picture(1, 2, [[(1, [1, 2])]]), "below the picture"), (bytes(inside), "inside the header"),
                             (struct.pack("<HHhh", 0, 5, 0, 0), "not plausible"),
                             (fx.picture(1, 300, [[(200, [1]), (100, [1])]]), "tall pictures")):
            with self.subTest(reason=reason), self.assertRaisesRegex(WadError, reason):
                decode_picture(data)

    def test_flat_palette_and_light_tables(self):
        self.assertEqual(decode_flat(b"\7" * 4096).alpha, b"\xff" * 4096)
        self.assertEqual(len(decode_palettes(fx.PALETTE * 14)), 14)
        self.assertEqual(len(decode_colormaps(bytes(256 * 34))), 34)
        for reader, data in ((decode_flat, b"\7" * 4095), (decode_palettes, b"\0" * 767), (decode_colormaps, b"")):
            with self.assertRaises(WadError):
                reader(data)


class SoundTests(unittest.TestCase):
    def test_the_stored_rate_and_count_are_used(self):
        found = decode_sound(fx.sound(b"\1\2\3", rate=22050) + b"xx")
        self.assertEqual((found.rate, found.samples, found.trailing), (22050, b"\1\2\3", 2))

    def test_bad_sounds_are_refused(self):
        for data in (b"\3\0", fx.sound(form=0), fx.sound(rate=0), fx.sound(b""), fx.sound(count=4)):
            with self.subTest(data=data), self.assertRaises(WadError):
                decode_sound(data)


class SpriteNameTests(unittest.TestCase):
    def test_a_second_view_shares_the_picture(self):
        self.assertEqual(sprite_views("TROOA2A8"), ("TROO", [(0, 2), (0, 8)]))
        self.assertEqual(sprite_views("VILE\\0"), ("VILE", [(27, 0)]))

    def test_other_names_are_refused(self):
        for name in ("TROO", "TROOA", "TROOA9", "TROOA1A", "TROOa1"):
            with self.subTest(name=name), self.assertRaises(WadError):
                sprite_views(name)


class MusicTests(unittest.TestCase):
    def test_notes_times_volumes_and_percussion(self):
        song = convert_mus(fx.mus([0x40, 0, 30, 0x90, 0x80 | 60, 100, 70, 0x9F, 38, 0x81, 0x0C, 0x80, 60, 0, 0x10, 61, 0x60]))
        roll = piano_roll.parse(song.midi)
        notes = {(note.channel, note.pitch): note for note in roll.notes}
        self.assertEqual(notes[0, 60].velocity, 100)
        self.assertAlmostEqual(notes[0, 60].start, 0)
        self.assertAlmostEqual(notes[9, 38].start, 0.5, places=3)              # MUS channel 15 is MIDI's drum channel
        self.assertAlmostEqual(notes[0, 60].end, 0.5 + 140 / 140, places=3)    # a two-byte pause: 1 × 128 + 12
        self.assertEqual(notes[0, 61].velocity, 100)                           # no volume given: the channel's last one
        self.assertAlmostEqual(song.seconds, 1.5)
        self.assertEqual((song.tag, song.notes), ("MUS", 3))

    def test_channels_after_the_drum_channel_move_up(self):
        song = convert_mus(fx.mus([0x19, 60, 0x1E, 61, 0x60]))
        self.assertIn(bytes([0x9A, 60]), song.midi)
        self.assertIn(bytes([0x9F, 61]), song.midi)

    def test_bend_controllers_and_system_events(self):
        song = convert_mus(fx.mus([0x20, 128, 0x20, 255, 0x40, 3, 90, 0x30, 11, 0x30, 15, 0x50, 0x70, 1, 0x60]))
        for event in ([0xE0, 0, 64], [0xE0, 64, 127], [0xB0, 7, 90], [0xB0, 123, 0]):
            self.assertIn(bytes(event), song.midi)
        self.assertEqual(song.skipped, 2)       # the unused system event and the unused event kind

    def test_every_cut_and_bad_byte_is_an_error(self):
        whole = fx.mus([0x40, 0, 30, 0x90, 0x80 | 60, 100, 0x81, 0x0C, 0x60])
        for length in range(len(whole)):
            with self.subTest(length=length), self.assertRaises(WadError):
                convert_mus(whole[:length])
        with self.assertRaisesRegex(WadError, "out of range"):
            convert_mus(fx.mus([0x00, 200, 0x60]))
        with self.assertRaisesRegex(WadError, "pause"):
            convert_mus(fx.mus([0xD0, *[0xFF] * 40, 0, 0x60]))

    def test_a_stored_midi_file_is_kept_as_it_is(self):
        midi = convert_mus(fx.mus([0x10, 60, 0x60])).midi
        self.assertEqual(decode_music(midi)[:2], ("MID", midi))
        with self.assertRaises(WadError):
            decode_music(b"MThd\0\0")


class TextureTests(unittest.TestCase):
    def build(self, parts, patches, size=(2, 4)):
        recipe, = decode_recipes(fx.recipes(("T", *size, parts)))
        pictures = {name: column_runs(decode_picture(data)) for name, data in patches.items()}
        return assemble(recipe, list(patches), pictures.__getitem__)

    def test_later_patches_cover_earlier_ones_and_gaps_show_through(self):
        made = self.build([(0, 0, 0), (1, 1, 1)], {"A": fx.solid(2, 4, 1), "B": fx.picture(1, 3, [[(0, [2]), (2, [3])]])})
        self.assertEqual(made.picture.pixels, bytes([1, 1, 1, 2, 1, 1, 1, 3]))
        self.assertEqual((made.patches, made.uneven, made.bare), (["A", "B"], False, 0))

    def test_a_patch_above_the_top_starts_with_its_first_pixels(self):
        made = self.build([(0, -1, 0)], {"A": fx.picture(1, 3, [[(0, [1, 2, 3])]])}, size=(1, 4))
        self.assertEqual(made.picture.pixels, bytes([1, 2, 0, 0]))
        self.assertEqual(made.picture.alpha, bytes([255, 255, 0, 0]))

    def test_differences_from_the_game_and_bare_columns_are_reported(self):
        made = self.build([(1, 2, 0)], {"A": fx.solid(3, 4, 1)})
        self.assertEqual((made.uneven, made.bare), (True, 1))
        self.assertEqual(made.picture.pixels, bytes([0, 0, 0, 0, 0, 1, 0, 1]))

    def test_damaged_recipes_are_refused(self):
        data = fx.recipes(("T", 2, 4, [(0, 0, 0)]))
        for length in range(len(data)):
            with self.subTest(length=length), self.assertRaises(WadError):
                decode_recipes(data[:length])
        with self.assertRaisesRegex(WadError, "not in the list"):
            self.build([(0, 0, 5)], {"A": fx.solid(1, 1, 1)})


class FileTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_every_entry_gets_a_status(self):
        wad = Wad(fx.wad(fx.game()), "made-up.wad")
        self.assertEqual((wad.game, wad.recognised), ("doom2", False))
        self.assertTrue(wad.edition.startswith("unrecognised-"))
        found = {result.lump.name: (result.lump.kind, result.status) for result in decode(wad)}
        self.assertEqual(len(list(decode(wad))), len(wad.lumps))
        for name, expected in {"MAP01": ("level", "structure"), "THINGS": ("level", "unsupported"), "TITLEPIC": ("picture", "decoded"),
                               "ODD": ("other", "unsupported"), "DPPISTOL": ("pc_speaker", "unsupported"), "WALL": ("patch", "decoded"),
                               "P1_START": ("marker", "structure"), "FLOOR": ("flat", "decoded"), "TROOA2A8": ("sprite", "decoded"),
                               "D_RUNNIN": ("music", "decoded"), "TEXTURE1": ("wall_textures", "decoded")}.items():
            self.assertEqual(found[name], expected, name)

    def test_damage_is_reported_and_the_rest_is_read(self):
        report = inventory(Wad(fx.wad(fx.game(extra=[("DSBAD", b"\1\0\0\0\0\0\0\0")])), "made-up.wad"))
        self.assertEqual(report["status"], "partial")
        failed = {row["name"]: row["reason"] for row in report["problems"] if row["status"] == "failed"}
        self.assertEqual(set(failed), {"DSBAD", "LOST"})
        self.assertIn("GONE is not in this WAD", failed["LOST"])
        self.assertIn({"kind": "texture", "status": "decoded", "count": 1}, report["counts"])

    def test_an_entry_past_the_end_fails_alone(self):
        data = bytearray(fx.wad(fx.game()))
        entry = struct.unpack_from("<I", data, 8)[0] + 16 * 7
        self.assertEqual(bytes(data[entry + 8:entry + 16]), b"DSPISTOL")
        data[entry:entry + 4] = struct.pack("<I", len(data))
        failed = [result for result in decode(Wad(bytes(data), "x")) if result.status == "failed"]
        self.assertEqual([result.lump.name for result in failed], ["DSPISTOL"])

    def test_wrong_files_are_refused_with_the_reason(self):
        other = [row for row in fx.game() if not row[0].startswith("TROO")]
        broken = bytearray(fx.wad(fx.game()))
        broken[4:8] = struct.pack("<I", 1 << 20)
        for data, reason in ((b"", "not a WAD"), (b"ZWAD" + b"\0" * 20, "not a WAD"), (bytes(broken), "damaged"),
                             (fx.wad(fx.game(), b"PWAD"), "add-on"), (fx.wad(other), "not one of Doom")):
            with self.subTest(reason=reason), self.assertRaisesRegex(WadError, reason):
                Wad(data, "made-up.wad")

    def test_folder_and_zip_need_exactly_one_wad(self):
        self.assertIsNone(find_wad(self.root))
        path = self.root / "ONE.WAD"
        path.write_bytes(fx.wad(fx.game(level="E1M1")))
        self.assertEqual(Wad.open(self.root).game, "doom")
        package = self.root / "game.zip"
        with ZipFile(package, "w") as archive:
            archive.write(path, "DOOM/ONE.WAD")
        self.assertEqual(Wad.open(package).sha256, Wad.open(path).sha256)
        (self.root / "two.wad").write_bytes(b"")
        with self.assertRaisesRegex(WadError, "ONE.WAD, two.wad"):
            find_wad(self.root)

    def test_command_line_inventory(self):
        path, report = self.root / "one.wad", self.root / "report.json"
        path.write_bytes(fx.wad(fx.game()))
        self.assertEqual(main(["wad", str(path), "--output", str(report)]), 2)       # one texture lacks its patch
        self.assertEqual(json.loads(report.read_bytes())["game"], "doom2")
        self.assertEqual(main(["wad", str(path), "--output", str(report)]), 2)       # never overwrites
        self.assertEqual(main(["wad", str(self.root / "none.wad")]), 2)


if __name__ == "__main__":
    unittest.main()
