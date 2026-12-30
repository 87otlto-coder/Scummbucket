"""A made-up Doom WAD as a Workbench library: catalogue, names, animation previews and reopening."""

import json
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

from scummbucket import doom_adlib, workbench_pickers
from scummbucket.asset_library import AssetId, AssetLibrary
from scummbucket.asset_semantics import parse_overlay
from scummbucket.compiled_scene import Sequence
from scummbucket.doom_animation import FRAME_MS, GAME_NOTE, HOLD_MS, NOTE
from scummbucket.sound_export import evidence_label
from scummbucket.workbench_assets import inspector_sections, media_options
from scummbucket.workbench_descriptions import overlays
from scummbucket.workbench_import import OutdatedImport, build_import, import_receipt, source_path
from scummbucket.workbench_music import MusicLibrary
from scummbucket.workbench_native_audio import folder_for, wav_note
from scummbucket.workbench_roll import tag_for
from scummbucket.workbench_sources import SourceLibrary, layer_options
from tests import doom_fixture as fx


class DoomImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name).resolve()
        cls.wad = cls.root / "DOOM2.WAD"
        cls.wad.write_bytes(fx.wad(fx.game()))
        cls.before = cls.wad.read_bytes()
        cls.path, cls.receipt = build_import(cls.wad, cls.root / "cache")
        cls.document = json.loads(cls.path.read_bytes())
        overlay = overlays(cls.document)
        parse_overlay(overlay)
        cls.library = AssetLibrary(generated_overlays=(overlay,))
        cls.identity = cls.library.register(cls.path, verify=True)
        cls.records = dict(cls.library.query(*cls.identity))
        cls.by_name = {record["metadata"]["name"]: (asset, record) for asset, record in cls.records.items()}

    def picture(self, name, role="im01"):
        return Image.open(self.library.media_path(self.by_name[name][0], role))

    def test_receipt_reuse_and_untouched_source(self):
        self.assertEqual(source_path(self.wad), self.wad)
        self.assertEqual(import_receipt(self.path)["source"], str(self.wad))
        self.assertEqual(self.receipt["decode_failures"], 1)        # the texture whose patch is missing
        again, receipt = build_import(self.wad, self.root / "cache")
        self.assertEqual((again, receipt["reused"]), (self.path, True))
        self.assertEqual(self.wad.read_bytes(), self.before)
        problems = json.loads(self.path.with_name("import-coverage.json").read_bytes())["problems"]
        self.assertIn(("LOST", "failed"), {(row["name"], row["status"]) for row in problems})

    def test_kinds_names_and_groups(self):
        kinds = {name: (record["kind"], record["metadata"].get("group")) for name, (_, record) in self.by_name.items()}
        self.assertEqual(kinds, {"TITLEPIC": ("room", None), "STBAR": ("object", "picture"), "DSPISTOL": ("sound", None),
                                 "D_RUNNIN": ("sound", "music"), "TROO": ("object", "sprite"), "WALL": ("object", "patch"),
                                 "DOOR": ("object", "patch"), "FLOOR": ("object", "flat"), "BRICK": ("object", "texture")})
        semantics = self.by_name["FLOOR"][1]["semantics"]
        self.assertEqual((semantics["display_name"], semantics["asset_group"]["name"]),
                         ("Floor or ceiling · FLOOR", "Floors and ceilings"))
        self.assertEqual(semantics["classification"], "surface_texture")
        imp = self.by_name["TROO"][1]["semantics"]
        self.assertEqual((imp["display_name"], imp["classification"], imp["verification"], imp["asset_group"]["name"]),
                         ("Imp · TROO", "creature", "suggested", "Monsters"))
        self.assertEqual(self.by_name["DSPISTOL"][1]["semantics"]["display_name"], "Pistol shot · DSPISTOL")
        self.assertEqual(self.by_name["D_RUNNIN"][1]["semantics"]["display_name"], "MAP01 Entryway · D_RUNNIN")
        order = sorted(self.by_name, key=lambda name: self.by_name[name][1]["metadata"]["list_order"])
        self.assertEqual((order[0], order[-1]), ("TROO", "STBAR"))
        self.assertEqual(self.by_name["D_RUNNIN"][1]["semantics"]["classification"], "music")

    def test_pictures_use_the_first_palette(self):
        self.assertEqual(self.picture("TITLEPIC", "room_layer").getpixel((319, 199)), (5, 250, 2, 255))
        self.assertEqual(self.picture("FLOOR").getpixel((63, 0)), (63, 192, 31, 255))
        brick = self.picture("BRICK")
        self.assertEqual((brick.getpixel((0, 0))[0], brick.getpixel((1, 1))[0], brick.getpixel((3, 3))[0]), (20, 21, 20))
        self.assertEqual(self.picture("TROO", "im_f00_2").getpixel((2, 0)), (0, 0, 0, 0))

    def test_sprite_views_and_animations(self):
        asset, record = self.by_name["TROO"]
        labels = {role: label for label, role, _ in media_options(record)}
        self.assertEqual(labels["im_f00_2"], "Frame A · angle 2 (mirrored: frame A · angle 8)")
        self.assertEqual(labels["bundle_first4_a1"], "Animation · First four frames, repeating · Front")
        self.assertEqual(set(labels) - set(role for role in labels if role.startswith("im_")),
                         {"bundle_first4_a1", "bundle_all_a1", "bundle_all_a2", "bundle_all_a8", "bundle_all_a0"})
        self.assertIn("im_f00_1", [role for _, role in layer_options(record)])
        source = SourceLibrary(self.path, self.library, self.identity)
        sequence, origin = source.selection(asset, "bundle_first4_a1")
        self.assertIsInstance(sequence, Sequence)
        self.assertEqual(sequence.ends, tuple(FRAME_MS * n for n in (1, 2, 3, 4)))
        self.assertEqual(origin["selection"]["note"], NOTE)
        self.assertIn("PLAYPAL", origin["palette"]["context"])
        drawn, mirrored = (source.selection(asset, f"bundle_all_a{angle}")[0].sample(0, True) for angle in (2, 8))
        self.assertEqual(drawn.offset, (-2, -2))
        self.assertEqual(mirrored.offset, drawn.offset)
        still, context = source.selection(asset, "im_f00_1")
        self.assertEqual(context["resource"]["lump"], "TROOA1")

    def test_sound_and_music(self):
        asset, record = self.by_name["DSPISTOL"]
        self.assertEqual([option[:2] for option in media_options(record)], [("Digital sound effect", "audio_dmx")])
        with wave.open(str(self.library.media_path(asset, "audio_dmx"))) as stored:
            self.assertEqual((stored.getframerate(), stored.readframes(9)), (11025, b"\x80\x90\xa0"))
        self.assertEqual(evidence_label("audio_dmx"), "ARCHIVE DECODED")
        self.assertIn("ARCHIVE DECODED", wav_note(self.library, asset, "audio_dmx"))
        self.assertIn(("Stored sound", "8-bit mono, 11,025 Hz, 3 samples"), dict(inspector_sections(asset, record, {}))["Catalogue"])

        music = MusicLibrary(self.root / "none")
        music.add_catalogue(self.path, self.document)
        asset = self.by_name["D_RUNNIN"][0]
        (label, role, suffix), = music.options(asset)
        self.assertIn("not the game's instruments", label)
        kind, (path, seconds, _) = music.prepare(asset, role, None)
        self.assertEqual((kind, suffix, path.read_bytes()[:4], seconds), ("midi", ".mid", b"MThd", 1.0))
        self.assertEqual(music.options(AssetId(*self.identity, "sound:999999")), [])
        self.assertEqual(len(music.overlays()), 1)

    def test_no_native_render_is_offered(self):
        workbench = SimpleNamespace(import_info={"x": {}}, editions={"x": self.identity}, libraries={"x": self.library})
        self.assertIsNone(folder_for(workbench, "x"))

    def test_without_a_full_screen_picture_only_the_animations_are_missing(self):
        path = self.root / "bare.wad"
        path.write_bytes(fx.wad(fx.game(titlepic=False)))
        catalogue, _ = build_import(path, self.root / "bare-cache")
        document = json.loads(catalogue.read_bytes())
        sprite = next(asset for asset in document["assets"] if asset["metadata"].get("name") == "TROO")
        self.assertFalse([ref for ref in sprite["media"] if ref["role"].startswith("bundle_")])
        self.assertIn("not built", document["coverage"]["sprite_animations"])

    def test_a_repeated_or_misnamed_sprite_lump_is_reported(self):
        path = self.root / "odd.wad"
        path.write_bytes(fx.wad(fx.game(sprites=[("TROOA1", fx.solid(1, 1, 1)), ("TROOA1", fx.solid(1, 1, 2)), ("TROO", fx.solid(1, 1, 3))])))
        catalogue, receipt = build_import(path, self.root / "odd-cache")
        reasons = [row["reason"] for row in json.loads(catalogue.read_bytes())["coverage"]["problems"] if row["status"] == "failed"]
        self.assertEqual(receipt["decode_failures"], 3)
        self.assertTrue(any("already stored" in reason for reason in reasons))
        self.assertTrue(any("not a sprite frame name" in reason for reason in reasons))

    def test_a_failed_import_leaves_nothing_behind(self):
        path = self.root / "colourless.wad"
        path.write_bytes(fx.wad([row for row in fx.game() if row[0] != "PLAYPAL"]))
        cache = self.root / "failed-cache"
        with self.assertRaisesRegex(ValueError, "PLAYPAL"):
            build_import(path, cache)
        self.assertEqual(list(cache.iterdir()), [])

    def test_a_library_of_an_earlier_doom_import_is_built_again(self):
        path, _ = build_import(self.wad, self.root / "old-cache")
        receipt = path.with_name("game-import.json")
        document = json.loads(receipt.read_bytes())
        document.pop("doom_version")
        receipt.write_text(json.dumps(document), encoding="utf-8")
        with self.assertRaises(OutdatedImport) as raised:
            import_receipt(path)
        self.assertEqual(raised.exception.source, str(self.wad))


class GameProgramTests(unittest.TestCase):
    """The same WAD with a game program, an AdLib bank and a moving floor beside it."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name).resolve()
        game = cls.root / "game"
        game.mkdir()
        floors = [(f"NUKAGE{number}", bytes([number]) * 4096) for number in (1, 2, 3)]
        rows = [*fx.game(), ("GENMIDI", fx.bank()), ("F_START", b""), *floors, ("F_END", b"")]
        (game / "DOOM2.WAD").write_bytes(fx.wad(rows))
        (game / "doom2.exe").write_bytes(fx.program())
        cls.wad = game / "DOOM2.WAD"
        cls.path, cls.receipt = build_import(cls.wad, cls.root / "cache")
        cls.document = json.loads(cls.path.read_bytes())
        cls.library = AssetLibrary(generated_overlays=(overlays(cls.document),))
        cls.identity = cls.library.register(cls.path, verify=True)
        cls.by_name = {record["metadata"]["name"]: (asset, record) for asset, record in dict(cls.library.query(*cls.identity)).items()}

    def test_the_program_is_part_of_the_provenance(self):
        self.assertEqual([Path(row["label"]).name for row in self.document["sources"]], ["DOOM2.WAD", "doom2.exe"])
        self.assertIn("the game's own", self.receipt["sprite_animations"])

    def test_named_animations_with_the_programs_timing(self):
        asset, record = self.by_name["TROO"]
        options = media_options(record)
        shown = workbench_pickers.groups(record, options)
        self.assertEqual([name for name, _ in shown], ["Stand  ↻", "Walk  ↻", "Attack", "Death", "Other sequence 1", "Single pictures"])
        self.assertEqual([title for title, _ in dict(shown)["Walk  ↻"]], ["Front", "Front, turned left", "Front, turned right"])
        self.assertEqual(dict(shown)["Death"], [("One view", "bundle_death_a0")])
        self.assertEqual(record["metadata"]["bundle_actions"], {"Walking": "bundle_walk_a1", "Idle": "bundle_stand_a1"})
        source = SourceLibrary(self.path, self.library, self.identity)
        walk, origin = source.selection(asset, "bundle_walk_a1")
        self.assertEqual(walk.ends, (171, 286))         # 3 + 3 and 4 of 35 tics a second
        self.assertEqual(origin["selection"]["note"], GAME_NOTE)
        death = source.selection(asset, "bundle_death_a0")[0]
        self.assertEqual(death.ends, (143, 143 + HOLD_MS))

    def test_a_moving_floor_is_offered_on_each_of_its_pictures(self):
        for name in ("NUKAGE1", "NUKAGE2", "NUKAGE3"):
            asset, record = self.by_name[name]
            self.assertEqual(record["metadata"]["bundle_loops"], ["bundle_moving_a0"])
            self.assertEqual(record["semantics"]["classification"], "environmental_effect")
        sequence = SourceLibrary(self.path, self.library, self.identity).selection(asset, "bundle_moving_a0")[0]
        self.assertEqual(sequence.ends, (229, 457, 686))

    def test_adlib_version_is_rendered_once_and_can_be_stopped(self):
        asset, record = self.by_name["D_RUNNIN"]
        (label, role, suffix), = doom_adlib.options(record)
        self.assertEqual((role, suffix), ("music_opl_MUS", ".wav"))
        self.assertEqual(evidence_label(role), "SYNTHETIC")
        self.assertEqual(tag_for(role), "MUS")
        music, cache = MusicLibrary(self.root / "none"), self.root / "renders"
        music.add_catalogue(self.path, self.document)

        def stop(_):
            raise doom_adlib.Stopped("enough")

        with self.assertRaises(doom_adlib.Stopped):
            doom_adlib.prepare(record, music, asset, role, cache, stop)
        self.assertFalse(cache.exists())
        path, _ = doom_adlib.prepare(record, music, asset, role, cache)
        with wave.open(str(path)) as stored:
            self.assertEqual((stored.getframerate(), stored.getnchannels(), stored.getsampwidth()), (49716, 1, 2))
            self.assertTrue(any(stored.readframes(49716)))
        self.assertEqual(doom_adlib.prepare(record, music, asset, role, cache, stop), (path, None))     # saved, so nothing is made
        self.assertEqual([item.name for item in cache.iterdir()], [path.name])

    def test_a_program_that_cannot_be_read_is_reported(self):
        folder = self.root / "broken"
        folder.mkdir()
        (folder / "DOOM2.WAD").write_bytes(self.wad.read_bytes())
        (folder / "DOOM2.EXE").write_bytes(b"MZ nothing here")
        path, receipt = build_import(folder / "DOOM2.WAD", self.root / "broken-cache")
        self.assertIn("no list of Doom sprite names", receipt["sprite_animations"])
        sprite = next(asset for asset in json.loads(path.read_bytes())["assets"] if asset["metadata"]["name"] == "TROO")
        self.assertEqual(sprite["metadata"]["bundle_origin_note"], NOTE)


if __name__ == "__main__":
    unittest.main()
