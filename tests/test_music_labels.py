import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scummbucket.asset_library import AssetId, AssetLibrary
from scummbucket.asset_semantics import parse_overlay
from scummbucket.music_labels import (
    build_labels, game_file_view, midi_duration, playable_midi, room_names, script_sound_starts,
)
from scummbucket.special_edition_labels import humanize, parse_cue_map, parse_implementation
from scummbucket.special_edition_music import render_stream
from scummbucket.workbench_music import MusicLibrary


def rnam(entries):
    body = b"".join(bytes([room]) + bytes(c ^ 0xFF for c in name.encode().ljust(9, b"\0")) for room, name in entries)
    block = b"RNAM" + (8 + len(body) + 1).to_bytes(4, "big") + body + b"\0"
    return bytes(byte ^ 0x69 for byte in block)


def track(events):
    return b"MTrk" + len(events).to_bytes(4, "big") + events


def midi(fmt, tracks, division=480):
    return (b"MThd" + (6).to_bytes(4, "big") + fmt.to_bytes(2, "big") + len(tracks).to_bytes(2, "big")
            + division.to_bytes(2, "big") + b"".join(tracks))


# Tempo 500000 us per quarter; note on, then 960 ticks (two quarters) later note off; end of track.
ONE_SECOND = bytes([0x00, 0xFF, 0x51, 0x03, 0x07, 0xA1, 0x20, 0x00, 0x90, 60, 100,
                    0x87, 0x40, 0x80, 60, 0, 0x00, 0xFF, 0x2F, 0x00])

CUE_MAP = """"Bank","Stream","CueName"
"MusicOriginal.xwb","68","track177"
"MusicOriginal.xwb","177","track104_T12"
"MusicNew.xwb","100","mx177_SE_FatCreepBridge_lp"
"MusicNew.xwb","14","mx101_SE_Woodtick_lp"
"MusicNew.xwb","177","mx111_SE_Woodshop_lp_T12"
"MusicNew.xwb","3","mx109_SE_VoodooA"
"MusicNew.xwb","4","mx109_SE_VoodooB"
"""

SCRIPTS = {"room_scripts": [
    {"tag": "LSCR", "source_room": 7, "id": 200, "relationships": [
        {"operation": "startSound", "operands": {"sound_id": {"mode": "constant", "value": 101}}}]},
    {"tag": "ENCD", "source_room": 11, "id": None, "relationships": [
        {"operation": "startSound", "operands": {"sound_id": {"mode": "constant", "value": 26}}},
        {"operation": "startSound", "operands": {"sound_id": {"mode": "variable", "value": 5}}}]}],
    "scripts": [{"source_room": 26, "id": 124, "relationships": [
        {"operation": "startSound", "operands": {"sound_id": {"mode": "constant", "value": 177}}},
        {"operation": "stopSound", "operands": {"sound_id": {"mode": "constant", "value": 101}}}]}]}


class MusicLabelTests(unittest.TestCase):
    def test_room_names_decode_rnam(self):
        self.assertEqual(room_names(rnam([(7, "woodtick"), (26, "phatt-isl")])), {7: "woodtick", 26: "phatt-isl"})

    def test_humanize_splits_camel_case_and_drops_part_numbers(self):
        self.assertEqual(humanize("FatCreepBridge"), "Fat Creep Bridge")
        self.assertEqual(humanize("Dread01"), "Dread")
        self.assertEqual(humanize("VoodooA"), "Voodoo A")

    def test_cue_map_separates_banks_and_transitions(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "map.csv"
            path.write_text(CUE_MAP, encoding="utf-8")
            rows = parse_cue_map(path)
        by_cue = {row["cue"]: row for row in rows}
        self.assertEqual(by_cue["track177"]["bank"], "original")
        self.assertEqual(by_cue["mx177_SE_FatCreepBridge_lp"]["sound"], 177)
        self.assertEqual(by_cue["mx177_SE_FatCreepBridge_lp"]["name"], "FatCreepBridge")
        self.assertTrue(by_cue["track104_T12"]["transition"])
        self.assertTrue(by_cue["mx111_SE_Woodshop_lp_T12"]["transition"])
        self.assertFalse(by_cue["mx101_SE_Woodtick_lp"]["transition"])

    def test_implementation_rows_tolerate_short_lines(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "impl.csv"
            path.write_text("CUE_NAME,Transition_Type,Bar_Length,Offset,Bars_Total,Loop_To\n"
                            "track101,Bar-sync,3.539,0.442,31,2\ntrack100_2,(none)\n", encoding="utf-8")
            rows = parse_implementation(path)
        self.assertEqual(rows[101][0]["bar_length"], "3.539")
        self.assertEqual(rows[100][0]["bar_length"], "")

    def test_script_starts_keep_room_and_global_scripts_apart(self):
        rooms, globals_ = script_sound_starts(SCRIPTS)
        self.assertEqual(dict(rooms[101]), {7: 1})
        self.assertEqual(dict(rooms[26]), {11: 1})
        self.assertNotIn(177, rooms)
        self.assertEqual(globals_[177], [{"script": 124, "stored_in_room": 26}])
        self.assertNotIn(5, rooms)

    def test_format_two_midi_becomes_playable_format_zero(self):
        data, sequences = playable_midi(midi(2, [track(ONE_SECOND), track(ONE_SECOND)]))
        self.assertEqual(sequences, 2)
        self.assertEqual(int.from_bytes(data[8:10], "big"), 0)
        self.assertEqual(int.from_bytes(data[10:12], "big"), 1)
        self.assertAlmostEqual(midi_duration(data), 1.0, places=3)
        unchanged, count = playable_midi(midi(1, [track(ONE_SECOND)]))
        self.assertEqual(count, 1)
        self.assertEqual(unchanged[8:10], (1).to_bytes(2, "big"))

    def build(self, folder):
        game = Path(folder) / "game"
        game.mkdir()
        (game / "MONKEY2.000").write_bytes(rnam([(7, "woodtick"), (11, "grill"), (26, "phatt-isl")]))
        cue_map = Path(folder) / "map.csv"
        cue_map.write_text(CUE_MAP, encoding="utf-8")
        return build_labels(game, Path(folder) / "labels" / "monkey2-dos-vga", cue_map=cue_map,
                            scripts=SCRIPTS, include_midi=False, remaster_folder=folder,
                            vgmstream=Path(folder) / "missing-vgmstream.exe")

    def test_build_labels_names_cues_and_records_evidence(self):
        with TemporaryDirectory() as folder:
            document = self.build(folder)
        overlay = {row["key"]: row for row in document["overlay"]["assets"]}
        parse_overlay(document["overlay"])
        self.assertEqual(overlay["sound:177"]["display_name"], "Fat Creep Bridge (cue 177)")
        self.assertEqual(overlay["sound:177"]["classification"], "music")
        self.assertIn("global script 124 stored with room 26 (phatt-isl)", overlay["sound:177"]["description"])
        self.assertIn("room name agrees", overlay["sound:101"]["tags"])
        self.assertEqual(overlay["sound:26"]["classification"], "unclassified")
        self.assertEqual(overlay["sound:26"]["display_name"], "Audio cue 26 · grill")
        self.assertEqual(document["sounds"]["109"]["display_name"], "Voodoo A / Voodoo B")
        self.assertEqual(document["summary"]["named"], 3)

    def test_curated_semantics_take_precedence_over_generated_labels(self):
        generated = {"schema": "scummbucket-semantic-overlay/1", "assets": [
            {"game": "monkey2", "edition": "dos-vga", "key": "sound:101", "classification": "music",
             "display_name": "Generated", "verification": "suggested", "evidence": ["test"]},
            {"game": "monkey2", "edition": "dos-vga", "key": "sound:177", "classification": "music",
             "display_name": "Fat Creep Bridge (cue 177)", "verification": "suggested", "evidence": ["test"]}]}
        library = AssetLibrary(generated_overlays=[generated])
        self.assertEqual(library.semantics(AssetId("monkey2", "dos-vga", "sound:101"))["display_name"], "Woodtick")
        self.assertEqual(library.semantics(AssetId("monkey2", "dos-vga", "sound:177"))["display_name"],
                         "Fat Creep Bridge (cue 177)")

    def test_music_library_offers_midi_and_special_edition_previews(self):
        with TemporaryDirectory() as folder:
            document = self.build(folder)
            index = Path(folder) / "labels" / "monkey2-dos-vga"
            (index / "midi").mkdir()
            data, _ = playable_midi(midi(2, [track(ONE_SECOND)]))
            (index / "midi" / "177_ROL.mid").write_bytes(data)
            document["sounds"]["177"]["midi"] = [{"tag": "ROL", "file": "177_ROL.mid", "sequences": 1,
                                                  "duration_seconds": 1.0}]
            (index / "music-labels.json").write_text(json.dumps(document), encoding="utf-8")
            asset = AssetId("monkey2", "dos-vga", "sound:177")
            # Default: the Special Edition is parked, so neither its media nor its names appear.
            music = MusicLibrary(Path(folder) / "labels")
            self.assertEqual([role for _, role, _ in music.options(asset, include_special_edition=True)],
                             ["music_midi_ROL"])
            with self.assertRaisesRegex(ValueError, "parked"):
                music.prepare(asset, "se_new_100", Path(folder) / "cache")
            names = {row["key"]: row for row in music.overlays()[0]["assets"]}
            self.assertNotIn("Fat Creep", json.dumps(names))
            self.assertTrue(names["sound:177"]["display_name"].startswith("Audio cue 177"))
            # Opt-in: the parked media and names come back unchanged.
            music = MusicLibrary(Path(folder) / "labels", special_edition=True)
            roles = [role for _, role, _ in music.options(asset, include_special_edition=True)]
            self.assertEqual(roles, ["music_midi_ROL", "se_original_68", "se_new_100"])
            self.assertEqual([role for _, role, _ in music.options(asset, include_midi=False)], [])
            kind, (path, seconds, _) = music.prepare(asset, "music_midi_ROL", Path(folder) / "cache")
            self.assertEqual((kind, path.name, seconds), ("midi", "177_ROL.mid", 1.0))
            with self.assertRaisesRegex(ValueError, "vgmstream-cli was not found"):
                music.prepare(asset, "se_new_100", Path(folder) / "cache")
            self.assertEqual(music.options(AssetId("monkey2", "dos-vga", "costume:1")), [])
            self.assertFalse(music.handles("audio_adlib"))

    def test_render_stream_requires_the_bank(self):
        with TemporaryDirectory() as folder:
            exe = Path(folder) / "vgmstream-cli.exe"
            exe.write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "bank was not found"):
                render_stream(exe, Path(folder) / "MusicNew.xwb", 1, Path(folder) / "out.wav")


if __name__ == "__main__":
    unittest.main()
