"""Doom's letter and digit sets as fonts, and the MIDI player's long paths. Made-up data only."""

import sys
import tempfile
from pathlib import Path
import unittest
from unittest import mock

import doom_fixture as fx
from scummbucket import workbench_music
from scummbucket.asset_library import AssetId, AssetLibrary
from scummbucket.doom_import import PACKAGE_ROLE, build_library, open_game, overlay_rows
from scummbucket.font_package import read_package
from scummbucket.text_layer import default_settings as default_text_settings, layout, render
from scummbucket.workbench_music import MCI_PATH, MidiPlayer, short_copy

LETTERS = [(f"STCFN{code:03}", fx.solid(2 if code == 73 else 3, 5, 0 if code == 65 else code)) for code in (*range(65, 91), 121)]
DIGITS = [(f"WINUM{digit}", fx.solid(2 if digit == 1 else 4, 6, 100 + digit)) for digit in range(10)]
OTHERS = [("WIMINUS", fx.solid(3, 1, 9, top=-3)), ("STGNUM0", fx.solid(2, 2, 3)), ("STGNUM1", fx.solid(2, 2, 3))]


def library(folder, *extra):
    source = Path(folder) / "DOOM2.WAD"
    source.write_bytes(fx.wad(fx.game(extra=extra)))
    wad = open_game(source)
    build_library(wad, Path(folder) / "library")
    found = AssetLibrary()
    identity = found.register(Path(folder) / "library" / "catalogue.json", edition=wad.edition, verify=True)
    return found, identity


class FontTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.library, cls.identity = library(folder.name, *LETTERS, *DIGITS, *OTHERS)
        cls.records = {record["metadata"]["name"]: (asset, record) for asset, record in cls.library.query(*cls.identity)}

    def package(self, name):
        return read_package(self.library.media_path(self.records[name][0], PACKAGE_ROLE))[0]

    def test_a_set_becomes_one_font_and_its_pictures_leave_the_objects(self):
        self.assertEqual({name for name, (_, record) in self.records.items() if record["kind"] == "font"}, {"STCFN", "WINUM"})
        self.assertFalse({name for name, _ in (*LETTERS, *DIGITS)} & set(self.records))
        self.assertNotIn("WIMINUS", self.records)
        self.assertEqual(self.records["STGNUM0"][1]["kind"], "object")      # two digits are not a set
        metadata = self.records["WINUM"][1]["metadata"]
        self.assertEqual("".join(glyph["character"] for glyph in metadata["glyphs"]), "-0123456789")
        self.assertTrue(all(glyph["sha256"] for glyph in metadata["glyphs"]))

    def test_the_atlas_shows_each_character_in_its_own_colours(self):
        from PIL import Image

        asset, record = self.records["WINUM"]
        with Image.open(self.library.media_path(asset, "atlas")) as image:
            for glyph in record["metadata"]["glyphs"]:
                x, y, wide, high = glyph["atlas_box"]
                index = 9 if glyph["character"] == "-" else 100 + int(glyph["character"])
                self.assertEqual(image.crop((x, y, x + wide, y + high)).getcolors(), [(wide * high, (index, 255 - index, index // 2, 255))])

    def test_text_is_drawn_in_the_fonts_own_colours_and_black_is_not_clear(self):
        package = self.package("STCFN")
        self.assertEqual(package["default_colour"], "font")
        settings = dict(default_text_settings("aB"), colour={"mode": "font"})
        image = render(package, settings)[0]
        self.assertEqual(image.getpixel((0, 0)), (0, 255, 0, 255))          # palette colour 0 of the fixture; lower case is the capital
        self.assertEqual(image.getpixel((3, 0)), (66, 189, 33, 255))
        self.assertEqual([x for _, _, x, _ in layout(package, "I A|A")[0]], [0, 2, 6, 9, 12])

    def test_digits_all_take_the_width_of_the_zero(self):
        placed = layout(self.package("WINUM"), "1-10")[0]
        self.assertEqual([x for _, _, x, _ in placed], [0, 4, 7, 11])
        glyph = next(glyph for glyph in self.package("WINUM")["font"]["glyphs"] if glyph["code"] == ord("-"))
        self.assertEqual(glyph["offset_y"], 3)

    def test_explore_names_the_fonts_and_says_what_is_in_them(self):
        catalogue = {"game": self.identity[0], "edition": self.identity[1],
                     "assets": [{"key": asset.key, "kind": record["kind"], "metadata": record["metadata"]}
                                for asset, record in self.records.values() if record["kind"] == "font"]}
        rows = {row["display_name"]: row for row in overlay_rows(catalogue)}
        self.assertEqual(set(rows), {"Small red letters · STCFN", "Between levels digits · WINUM"})
        self.assertIn("11 characters: - 0 1", rows["Between levels digits · WINUM"]["description"])


class MidiPathTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def long_file(self, data=b"MThd made up"):
        deep = self.folder / ("a" * 64) / "midi"
        deep.mkdir(parents=True, exist_ok=True)
        path = deep / ("b" * 64 + ".mid")
        path.write_bytes(data)
        return path

    def test_only_a_long_path_is_played_from_a_copy(self):
        short = self.folder / "a.mid"
        short.write_bytes(b"x")
        self.assertEqual(short_copy(short, self.folder / "copies"), short)
        copy = short_copy(self.long_file(), self.folder / "copies")
        self.assertEqual((copy.read_bytes(), copy.suffix, copy.parent), (b"MThd made up", ".mid", self.folder / "copies"))
        self.assertEqual(short_copy(self.long_file(), self.folder / "copies"), copy)
        copy.write_bytes(b"damaged")
        self.assertEqual(short_copy(self.long_file(), self.folder / "copies").read_bytes(), b"MThd made up")

    def test_the_player_never_sends_a_long_path(self):
        player, sent = MidiPlayer(), []
        with mock.patch.object(player, "_send", sent.append), \
                mock.patch.object(workbench_music.tempfile, "gettempdir", return_value=str(self.folder)[:60]):
            player.play(self.long_file())
        self.assertLessEqual(len(sent[0].split('"')[1]), MCI_PATH)

    @unittest.skipUnless(sys.platform == "win32", "the Windows MIDI player")
    def test_windows_finds_the_copy_of_a_file_it_does_not_find_by_its_long_path(self):
        import ctypes

        def answer(path):
            code = ctypes.windll.winmm.mciSendStringW(f'open "{path}" type sequencer alias scummbucketprobe', None, 0, 0)
            ctypes.windll.winmm.mciSendStringW("close scummbucketprobe", None, 0, 0)
            return code

        track = b"\0\x90\x3c\x40\x60\x80\x3c\x40\0\xff\x2f\0"
        path = self.long_file(b"MThd\0\0\0\6\0\0\0\1\0\x60MTrk" + len(track).to_bytes(4, "big") + track)
        long, short = answer(path), answer(short_copy(path))
        print(f"MCI answers: long path ({len(str(path))} characters) {long}, short copy {short}")
        self.assertNotEqual(short, 275)         # MCIERR_FILE_NOT_FOUND


if __name__ == "__main__":
    unittest.main()
