"""MI1 music conversion, sound script evidence and labels (synthetic bytes only, no game data)."""

import json
from pathlib import Path
import struct
import tempfile
import unittest

from scummbucket.archive_v4 import V4Archive
from scummbucket.asset_library import AssetId
from scummbucket.asset_semantics import parse_overlay
from scummbucket.mi1_music import (AD_LEAD_IN, ad_header, ad_midi, compare_notes,
                                   midi_notes, parse_ro, read_track, ro_midi, vlq)
from scummbucket.music_labels import SCHEMA, midi_duration
from scummbucket.special_edition_labels import find_special_edition
from scummbucket.object_states import sound_evidence, soundcard_tables
from scummbucket.room_delivery import catalogue_renditions
from scummbucket.script_relationships import object_events, sound_operation_name
from scummbucket.workbench_descriptions import overlays
from scummbucket.workbench_music import MusicLibrary


def chunk(tag, payload):
    return struct.pack("<I2s", len(payload) + 6, tag) + payload


# RO: program 0 on channel 9 (MIDI ch 8), marker, delay 240 ticks (1 s) as F0 240,
# note on 60, F1 4 = 260 ticks, note "on" with velocity 0 (an off), loop.
RO_PAYLOAD = bytes([0xC8, 0x00, 0xA0, 0xF0, 240, 0x91, 60, 100, 0xF1, 4, 0x91, 60, 0, 0xFF])


def ad_chunk(track, *, speed=128, play_once=1, music=True):
    header = bytes([0x80 if music else 0x01, speed, play_once, 0, 0, 0, 0, 0, 8]) + bytes(range(1, 9))
    payload = b"\x7f\x00" + header + bytes(8 * 16) + track
    return chunk(b"AD", payload)


# Stored AD track: event first, then delta: note on, 120 ticks, note off, 0, end of track.
AD_TRACK = bytes([0x90, 60, 64, 120, 0x80, 60, 64, 0, 0xFF, 0x2F, 0x00])


class RolandTests(unittest.TestCase):
    def test_ro_stream_follows_midiparser_ro(self):
        parsed = parse_ro(RO_PAYLOAD)
        self.assertEqual(parsed["markers"], [0])
        self.assertEqual(parsed["end"], "loop")
        self.assertEqual(parsed["events"], [(0, bytes([0xC8, 0])), (240, bytes([0x91, 60, 100])),
                                            (500, bytes([0x81, 60, 0x40]))])
        self.assertEqual(parsed["diagnostics"], {})

    def test_ro_midi_runs_at_240_ticks_per_second(self):
        data, details = ro_midi(chunk(b"RO", RO_PAYLOAD))
        self.assertEqual(data[:4], b"MThd")
        self.assertTrue(details["loops"])
        self.assertAlmostEqual(midi_duration(data), 500 / 240, places=3)
        self.assertEqual(midi_notes(data), [(1.0, 1, 60)])

    def test_missing_end_and_parameterless_bytes_are_reported(self):
        parsed = parse_ro(bytes([0xE0, 0x90, 60, 90]))
        self.assertEqual(parsed["end"], "data_end")
        self.assertEqual(parsed["diagnostics"], {"parameterless 0xe0": 1, "no end byte": 1})

    def test_chunk_length_must_match(self):
        with self.assertRaisesRegex(ValueError, "length"):
            ro_midi(chunk(b"RO", RO_PAYLOAD) + b"x")


class AdLibTests(unittest.TestCase):
    def test_header_and_tempo_follow_convert_ad_resource(self):
        header = ad_header(ad_chunk(AD_TRACK, speed=128))
        self.assertTrue(header["music"])
        self.assertEqual(header["tempo_us"], 1000000)
        self.assertEqual(header["channels"], list(range(1, 9)))
        self.assertTrue(header["play_once"])

    def test_ad_midi_has_lead_in_and_real_duration(self):
        data, details = ad_midi(ad_chunk(AD_TRACK))
        self.assertTrue(details["ended"])
        self.assertFalse(details["loops"])
        # 160-tick lead-in at 480 PPQN and 1 s per quarter note.
        self.assertAlmostEqual(midi_notes(data)[0][0], AD_LEAD_IN / 480, places=6)
        self.assertAlmostEqual(midi_duration(data), (AD_LEAD_IN + 120) / 480, places=6)

    def test_looping_music_and_effects(self):
        _, details = ad_midi(ad_chunk(AD_TRACK, play_once=0))
        self.assertTrue(details["loops"])
        self.assertFalse(ad_header(ad_chunk(AD_TRACK, music=False))["music"])
        with self.assertRaisesRegex(ValueError, "sound effect"):
            ad_midi(ad_chunk(AD_TRACK, music=False))

    def test_track_reader_handles_running_status_and_sysex(self):
        track = vlq(0) + bytes([0x90, 60, 64]) + vlq(10) + bytes([62, 64]) + vlq(0) \
            + bytes([0xF0, 2, 0x7D, 0xF7]) + vlq(5) + bytes([0xFF, 0x2F, 0])
        read = read_track(track)
        self.assertEqual([tick for tick, _ in read["events"]], [0, 10])
        self.assertEqual(read["dropped"], {"sysex": 1})
        self.assertEqual(read["end_tick"], 15)


class ComparisonTests(unittest.TestCase):
    def test_identical_notes_agree_and_drums_are_ignored(self):
        notes = [(index * 0.5, 0, 60 + index % 5) for index in range(20)]
        result = compare_notes(notes, notes + [(0.1, 9, 36)])
        self.assertEqual(result["verdict"], "agree")
        self.assertEqual(result["mt32_notes"], 20)

    def test_slightly_slower_rendition_still_agrees(self):
        adlib = [(index * 0.5, 0, 60 + index % 5) for index in range(40)]
        mt32 = [(at * 1.03 + 0.2, 1, pitch) for at, _, pitch in adlib]
        self.assertEqual(compare_notes(adlib, mt32)["verdict"], "agree")

    def test_different_notes_differ(self):
        adlib = [(index * 0.5, 0, 60) for index in range(20)]
        mt32 = [(index * 0.5, 0, 70) for index in range(20)]
        self.assertEqual(compare_notes(adlib, mt32)["verdict"], "differ")
        self.assertEqual(compare_notes([], mt32)["verdict"], "differ")


class SoundScriptTests(unittest.TestCase):
    def test_sound_opcodes(self):
        self.assertEqual(sound_operation_name(0x1C), "startSound")
        self.assertEqual(sound_operation_name(0x9C), "startSound")
        self.assertEqual(sound_operation_name(0xBC), "stopSound")
        self.assertEqual(sound_operation_name(0x82), "startMusic")
        self.assertEqual(sound_operation_name(0x20), "stopMusic")
        self.assertIsNone(sound_operation_name(0xA0))

    def test_object_events_keep_sound_operations_with_operand_modes(self):
        body = bytes([0x1C, 7, 0x9C, 0x5F, 0x00, 0x3C, 7, 0x20, 0x00])
        text = ("[0000] (1C) startSound(7);\n[0002] (9C) startSound(Var[95]);\n[0005] (3C) stopSound(7);\n"
                "[0007] (20) stopMusic();\n[0008] (00) stopObjectCode();\nEND")
        start, variable, stop, music, _ = object_events(body, text, 4)
        self.assertEqual((start["kind"], start["operands"]["sound"]), ("sound", {"mode": "constant", "value": 7}))
        self.assertEqual(variable["operands"]["sound"], {"mode": "variable", "variable": "Var[95]"})
        self.assertEqual((stop["operation"], music["operation"], music["operands"]), ("stopSound", "stopMusic", {}))
        self.assertTrue(all(event["text_agrees"] for event in (start, variable, stop, music)))

    @staticmethod
    def rows(extra_writer=False):
        table = [
            {"offset": 0, "opcode": 0x48, "kind": "control", "operation": "goto", "target": 15,
             "text": "unless (VAR_SOUNDCARD == 4) goto 000F;"},
            {"offset": 7, "opcode": 0x1A, "kind": "other", "text": "Var[95] = 166;"},
            {"offset": 12, "opcode": 0x18, "kind": "control", "operation": "goto", "target": 20, "text": "goto 0014;"},
            {"offset": 15, "opcode": 0x1A, "kind": "other", "text": "Var[95] = 116;"},
            {"offset": 20, "opcode": 0x00, "kind": "control", "operation": "stopObjectCode", "text": "stopObjectCode();"}]

        def sound(offset, operand, operation="startSound"):
            return {"offset": offset, "opcode": 0x1C, "kind": "sound", "operation": operation, "text": "",
                    "operands": {"sound": operand}, "text_agrees": True}
        room = [{"offset": 0, "opcode": 0x1A, "kind": "other", "text": "Var[100] = 31;"},
                sound(5, {"mode": "variable", "variable": "Var[100]"}),
                sound(8, {"mode": "variable", "variable": "Var[95]"}),
                sound(11, {"mode": "constant", "value": 7}, "stopSound"),
                sound(13, {"mode": "variable", "variable": "Local[2]"})]
        rows = [{"label": "global 1", "kind": "global", "room": None, "status": "verified", "events": table},
                {"label": "room 2 entry", "kind": "entry", "room": 2, "status": "verified", "events": room}]
        if extra_writer:
            rows.append({"label": "global 9", "kind": "global", "room": None, "status": "verified",
                         "events": [{"offset": 0, "opcode": 0x1A, "kind": "other", "text": "Var[95] = 3;"}]})
        return rows

    def test_soundcard_table_and_references(self):
        tables = soundcard_tables(self.rows())
        self.assertEqual({key: tables["Var[95]"][key] for key in ("when", "otherwise", "card_name")},
                         {"when": 166, "otherwise": 116, "card_name": "Roland MT-32"})
        evidence = sound_evidence(self.rows())
        refs = evidence["references"]
        self.assertEqual(sorted(refs), ["116", "166", "31", "7"])
        self.assertEqual(refs["31"][0]["mode"], "resolved_variable")
        self.assertEqual({ref["soundcard"] for ref in refs["116"] + refs["166"]},
                         {"Roland MT-32", "not Roland MT-32"})
        self.assertEqual([row["variable"] for row in evidence["unresolved"]], ["Local[2]"])

    def test_other_writers_disable_the_table(self):
        evidence = sound_evidence(self.rows(extra_writer=True))
        self.assertTrue(evidence["soundcard_tables"]["Var[95]"]["also_set_by"])
        self.assertNotIn("166", evidence["references"])


class LabelsAndOverlayTests(unittest.TestCase):
    def test_overlay_uses_pairs_and_where_played(self):
        def sound(number, **parts):
            return {"kind": "sound", "key": f"sound:{number}", "metadata": {
                "id": number, "source": {"status": "located"},
                "renditions": [{"tag": f"{tag:<4}", "size": size} for tag, size in parts.items()]}}
        catalogue = {"game": "monkey", "edition": "dos-vga-floppy",
                     "assets": [sound(1, ADL=40), sound(7, ADL=60), sound(116, ADL=2000, SPK=900),
                                sound(166, ROL=4000)]}
        pair = {"variable": "Var[95]", "script": "global 1", "card": "Roland MT-32", "mt32": 166, "adlib": 116,
                "evidence": "SCRIPT-STATIC ALIGNED: global 1 sets Var[95]",
                "comparison": {"verdict": "agree", "mt32_matched": 0.97, "adlib_matched": 0.6,
                               "mt32_notes": 100, "adlib_notes": 160}}
        labels = {"rooms": {"2": "monkey-1"}, "pairs": [pair], "sounds": {
            "1": {"rooms": [], "global_scripts": [], "midi": [], "script": {"modes": {}}},
            "7": {"rooms": [{"room": 30, "name": "store", "starts": 1}], "global_scripts": [], "midi": [],
                  "script": {"modes": {"constant": 1}}},
            "116": {"rooms": [{"room": 2, "name": "monkey-1", "starts": 1}], "global_scripts": [],
                    "midi": [{"tag": "ADL", "duration_seconds": 25.4, "loops": True}],
                    "script": {"modes": {"soundcard_variable": 1}}},
            "166": {"rooms": [{"room": 2, "name": "monkey-1", "starts": 1}], "global_scripts": [],
                    "midi": [{"tag": "ROL", "duration_seconds": 25.0, "loops": True}],
                    "script": {"modes": {"soundcard_variable": 1}}}}}
        document = overlays(catalogue, labels=labels)
        parse_overlay(document)
        rows = {row["key"]: row for row in document["assets"]}
        self.assertEqual(rows["sound:166"]["display_name"], "Music piece 17 · MT-32")
        self.assertIn("notes agree", rows["sound:166"]["tags"])
        self.assertIn("MT-32 version of sound 116", rows["sound:166"]["description"])
        self.assertIn("room 2 (monkey-1)", rows["sound:116"]["description"])
        self.assertEqual(rows["sound:7"]["display_name"], "Sound effect 7 · store")
        self.assertIn("no script starts it", rows["sound:1"]["tags"])
        self.assertTrue(any(line.startswith("SCRIPT-STATIC ALIGNED") for line in rows["sound:7"]["evidence"]))

    def test_differing_pair_is_not_called_the_same_version(self):
        def sound(number, **parts):
            return {"kind": "sound", "key": f"sound:{number}", "metadata": {
                "id": number, "source": {"status": "located"},
                "renditions": [{"tag": f"{tag:<4}", "size": size} for tag, size in parts.items()]}}
        pair = {"script": "global 1", "mt32": 162, "adlib": 112, "evidence": "SCRIPT-STATIC ALIGNED",
                "comparison": {"verdict": "differ", "mt32_matched": 0.03, "adlib_matched": 0.03,
                               "mt32_notes": 500, "adlib_notes": 500}}
        catalogue = {"game": "monkey", "edition": "dos-vga-floppy",
                     "assets": [sound(112, ADL=3000), sound(162, ROL=5000)]}
        rows = {row["key"]: row for row in overlays(catalogue, labels={"pairs": [pair], "sounds": {}})["assets"]}
        self.assertIn("arrangement differs", rows["sound:162"]["tags"])
        self.assertNotIn("version of sound", rows["sound:162"]["description"])

    def test_workbench_marks_adlib_previews_as_approximations(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "monkey-dos-vga-floppy"
            folder.mkdir()
            document = {"schema": SCHEMA, "game": "monkey", "edition": "dos-vga-floppy", "remaster": {},
                        "overlay": {"schema": "scummbucket-semantic-overlay/1", "assets": []},
                        "sounds": {"116": {"midi": [{"tag": "ADL", "file": "116_ADL.mid", "duration_seconds": 25.4,
                                                     "note": "approximation"}], "special_edition": []},
                                   "166": {"midi": [{"tag": "ROL", "file": "166_ROL.mid", "duration_seconds": 25.0}],
                                           "special_edition": []}}}
            (folder / "music-labels.json").write_text(json.dumps(document), encoding="utf-8")
            library = MusicLibrary(directory)
            adlib = library.options(AssetId("monkey", "dos-vga-floppy", "sound:116"))
            mt32 = library.options(AssetId("monkey", "dos-vga-floppy", "sound:166"))
        # Owner decision (11 December 2026): every MIDI preview says it is not the game's instruments.
        self.assertEqual(adlib[0][0], "General MIDI approximation (not the game's instruments) · AdLib notes")
        self.assertEqual(mt32[0][0], "General MIDI approximation (not the game's instruments) · Roland MT-32 notes")

    def test_special_edition_search_reports_absence_and_skips_mi2_banks(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "mi2remastered").mkdir()
            (Path(directory) / "mi2remastered" / "MusicNew.xwb").write_bytes(b"x")
            self.assertEqual(find_special_edition(directory)["status"], "absent")
            (Path(directory) / "Monkey1.pak").write_bytes(b"x")
            self.assertEqual(find_special_edition(directory)["status"], "present")


class CatalogueRecoveryTests(unittest.TestCase):
    def test_strict_sounds_have_no_recovery_and_overrunning_ones_are_recorded(self):
        archive = object.__new__(V4Archive)
        good = chunk(b"SO", chunk(b"AD", b"valid"))
        archive.data = {"disk": good}
        rows, recovery = catalogue_renditions(archive, {"id": 1, "source": "disk", "offset": 0, "size": len(good)})
        self.assertIsNone(recovery)
        self.assertEqual(len(rows), 1)
        bad = chunk(b"SO", chunk(b"WA", b"pc") + chunk(b"AD", b"ad") + struct.pack("<I2s", 999, b"SO"))
        archive.data = {"disk": bad + bytes(64)}
        rows, recovery = catalogue_renditions(archive, {"id": 110, "source": "disk", "offset": 0, "size": len(bad)})
        self.assertEqual(recovery["renditions"], ["SPK", "ADL"])
        self.assertEqual(recovery["method"], "bounded_direct_hardware_prefix")
        self.assertTrue(all(row["recovery"] for row in rows))


if __name__ == "__main__":
    unittest.main()
