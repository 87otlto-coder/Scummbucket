"""Native audio from game-files libraries: planning, extraction, outcomes and plain-word endings.

Synthetic data only; nothing here reads a game file or runs the external renderer.
"""

from hashlib import sha256
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest import mock
from zipfile import ZipFile

from scummbucket import audio_batch, native_audio
from scummbucket.music_labels import game_file_view


def sound(number, *tags, recovery=False):
    renditions = [{"tag": tag, "sha256": "b" * 64, **({"recovery": {"method": "x"}} if recovery else {})}
                  for tag in tags]
    return {"kind": "sound", "key": f"sound:{number}", "references": [],
            "metadata": {"id": number, "renditions": renditions}}


def wa_chunk(body, channel_offset=16):
    header = struct.pack("<I", 6 + 2 + 8 + len(body))[:4] + b"WA"
    return header + bytes([127, 0]) + struct.pack("<4H", channel_offset, 0, 0, 0) + body


class PlanTests(unittest.TestCase):
    def test_one_job_per_synthesized_rendition_with_music_lengths(self):
        catalogue = {"game": "monkey", "assets": [
            sound(1, "SPK ", "ADL "), sound(110, "SPK ", "ADL ", recovery=True), sound(150, "ROL "),
            sound(7, "SBL "), sound(8), {"kind": "room", "key": "room:1", "metadata": {"id": 1}}]}
        labels = {"sounds": {"110": {"midi": [{"duration_seconds": 93.6}]},
                             "150": {"midi": [{"duration_seconds": 29.5}, {"duration_seconds": 30.1}]},
                             "1": {"midi": [{"duration_seconds": 0.4}]}}}
        jobs = native_audio.plan(catalogue, labels)
        self.assertEqual([(job["sound"], job["hardware"]) for job in jobs],
                         [(1, "adlib"), (1, "pcspk"), (110, "adlib"), (110, "pcspk"), (150, "mt32")])
        seconds = {job["sound"]: job["seconds"] for job in jobs}
        # Music: one full pass rounded up plus a 3 s tail; effects never shorter than EFFECT_SECONDS.
        self.assertEqual(seconds, {1: native_audio.EFFECT_SECONDS, 110: 97, 150: 34})
        self.assertTrue(all(job["recovery"] for job in jobs if job["sound"] == 110))
        self.assertEqual([job["sound"] for job in native_audio.plan(catalogue, labels, {150})], [150])

    def test_capture_length_is_capped(self):
        self.assertEqual(native_audio.capture_seconds(5, {5: 9999.0}), native_audio.MAX_SECONDS)


class PcSpeakerTests(unittest.TestCase):
    def test_a_channel_that_ends_before_any_note_is_silent_by_design(self):
        # Clear channel 1, set parameters, choose a hull curve, then FF 00 ends the channel.
        silent = wa_chunk(bytes([0xFD, 0x32, 0x00, 0xFF, 0x12, 0xE8, 0xFF, 0xF8, 0x08, 0xFF, 0x00, 0x00, 0x00]))
        self.assertEqual(native_audio.wa_notes(silent), [(16, 0, 0)])

    def test_notes_and_rests_are_counted(self):
        # Short-form note 0x3C, short-form rest (0x7F), long-form note, long-form rest, then the end.
        body = bytes([0x02, 0x3C, 0x02, 0x7F, 0x81, 0x10, 0x40, 0x91, 0x10, 0xFF, 0x00, 0x00, 0x00])
        self.assertEqual(native_audio.wa_notes(wa_chunk(body)), [(16, 2, 2)])

    def test_rejects_other_chunks(self):
        with self.assertRaises(ValueError):
            native_audio.wa_notes(b"\x10\x00\x00\x00AD" + bytes(10))


def smf(*events):
    track = b"".join(events) + b"\x00\xff\x2f\x00"
    return (b"MThd" + (6).to_bytes(4, "big") + b"\x00\x00\x00\x01\x01\xe0" + b"MTrk"
            + len(track).to_bytes(4, "big") + track)


def allocate(on):
    # F0, length, 7D 00 (allocate part) channel 0, nibble pairs: flags (part on = bit 0), priority, volume.
    body = bytes([0x7D, 0x00, 0x00, 0x00, 0x03 if on else 0x02, 0x00, 0x00, 0x07, 0x0F, 0xF7])
    return b"\x00\xf0" + bytes([len(body)]) + body


NOTE = b"\x00\xff\x03\x02ab" + b"\x10\x90\x40\x40" + b"\x10\x80\x40\x40"


class ImuseTests(unittest.TestCase):
    def test_notes_on_a_part_allocated_off_are_silent_by_design(self):
        self.assertEqual(native_audio.imuse_parts_off(smf(allocate(False), NOTE)), (1, [0]))

    def test_part_on_unallocated_or_switchable_parts_are_not_claimed(self):
        self.assertIsNone(native_audio.imuse_parts_off(smf(allocate(True), NOTE)))
        self.assertIsNone(native_audio.imuse_parts_off(smf(NOTE)))
        hook_part_on = b"\x00\xf0\x04\x7d\x32\x00\xf7"  # hook part on/off could switch it on
        self.assertIsNone(native_audio.imuse_parts_off(smf(allocate(False), hook_part_on, NOTE)))
        self.assertIsNone(native_audio.imuse_parts_off(b"RIFF"))


class MidiGateTests(unittest.TestCase):
    def test_midi_preview_hidden_for_silent_by_design_sounds(self):
        from types import SimpleNamespace as NS
        from scummbucket import workbench_native_audio as ui
        from scummbucket.asset_library import AssetId

        with TemporaryDirectory() as temp:
            folder = Path(temp)
            status = {"schema": native_audio.SCHEMA, "renditions": [
                {"sound": 130, "hardware": "adlib", "outcome": "silent_by_design", "reason": "x"},
                {"sound": 1, "hardware": "adlib", "outcome": "native"}]}
            (folder / "native-audio.json").write_text(json.dumps(status), encoding="utf-8")
            prefs = NS(data={}, path=folder / "workbench.json")
            workbench = NS(preferences=prefs, game=NS(get=lambda: "label"))
            with mock.patch.object(ui, "folder_for", return_value=folder):
                asset = lambda n: AssetId("monkey2", "dos-vga", f"sound:{n}")
                self.assertTrue(ui.midi_hidden(workbench, asset(130)))
                self.assertFalse(ui.midi_hidden(workbench, asset(1)))
                prefs.data["show_approximate_midi"] = True
                self.assertFalse(ui.midi_hidden(workbench, asset(130)))


class OutcomeTests(unittest.TestCase):
    def test_outcomes_say_native_silent_or_unsupported_in_plain_words(self):
        jobs = [{"sound": 1, "hardware": "adlib", "seconds": 12}, {"sound": 101, "hardware": "pcspk", "seconds": 26},
                {"sound": 130, "hardware": "mt32", "seconds": 40}, {"sound": 5, "hardware": "adlib", "seconds": 12}]
        report = {"renditions": [
            {"sound": 1, "hardware": "adlib", "status": "rendered", "kind": "complete_track"},
            {"sound": 101, "hardware": "pcspk", "status": "failed", "reason": "rendered silence"},
            {"sound": 130, "hardware": "mt32", "status": "failed",
             "reason": "The selected sound or saved room music state rendered silence"}]}
        rows = native_audio.outcomes(report, jobs, silent={(101, "pcspk"): "Silent by design: no notes"})
        self.assertEqual([row["outcome"] for row in rows], ["native", "silent_by_design", "unsupported", "not_rendered"])
        self.assertEqual(rows[0]["ending"], "ended by itself")
        self.assertIn("produced silence", rows[2]["reason"])

    def test_endings(self):
        rate = 48000
        base = {"sample_rate": rate, "capture_frames": 12 * rate}
        self.assertIn("ended by itself at 9.0 s", native_audio.ending_text(
            dict(base, capture_kind="complete_track", last_nonzero_pcm_frame=9 * rate - 1)))
        self.assertIn("loops", native_audio.ending_text(dict(base, capture_kind="loop", jumps=[1, 2])))
        self.assertIn("not a seamless loop", native_audio.ending_text(dict(base, capture_kind="loop", jumps=[1])))
        self.assertIn("sound stops at 2.0 s", native_audio.ending_text(
            dict(base, capture_kind="default_path_preview", last_nonzero_pcm_frame=2 * rate - 1,
                 trailing_zero_pcm_frames=10 * rate)))
        self.assertIn("cut at the 12 s capture length", native_audio.ending_text(
            dict(base, capture_kind="default_path_preview", last_nonzero_pcm_frame=12 * rate - 1,
                 trailing_zero_pcm_frames=0)))
        self.assertIn("sampled audio", native_audio.ending_text({"hardware": "soundblaster"}))
        # A jump the renderer traced means the piece loops, whatever the capture kind says.
        looped = dict(base, capture_kind="default_path_preview", last_nonzero_pcm_frame=12 * rate - 1,
                      jumps=[{"frame": int(29.9 * rate)}])
        self.assertIn("jump back at 29.9 s", native_audio.ending_text(looped))
        # A faint idle hum after the sound is not "still playing".
        hum = dict(base, capture_kind="default_path_preview", last_nonzero_pcm_frame=12 * rate - 1,
                   trailing_zero_pcm_frames=0)
        self.assertIn("sound stops at 0.04 s", native_audio.ending_text(hum, audible=0.037))

    def test_audible_end_ignores_a_faint_hum(self):
        import array
        import wave

        with TemporaryDirectory() as temp:
            path = Path(temp) / "beep.wav"
            rate = 1000
            samples = array.array("h", [3000, -3000] * 50 + [2, -2] * 950)  # 0.1 s beep, then hum
            with wave.open(str(path), "wb") as stream:
                stream.setnchannels(1)
                stream.setsampwidth(2)
                stream.setframerate(rate)
                stream.writeframes(samples.tobytes())
            self.assertAlmostEqual(native_audio.audible_end(path), 0.1)
            self.assertIsNone(native_audio.audible_end(Path(temp) / "missing.wav"))


class PrepareGameTests(unittest.TestCase):
    def test_zip_members_are_extracted_once_and_checked(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            members = {"mi2/MONKEY2.000": b"index", "mi2/MONKEY2.001": b"resources"}
            archive = root / "mi2.zip"
            with ZipFile(archive, "w") as stream:
                for name, data in members.items():
                    stream.writestr(name, data)
                stream.writestr("mi2/readme.txt", b"other")
            catalogue = {"game": "monkey2", "sources": [
                {"label": f"{archive}!{name}", "size": len(data), "sha256": sha256(data).hexdigest()}
                for name, data in members.items()]}
            game, mi1_source = native_audio.prepare_game(archive, catalogue, root / "native")
            self.assertIsNone(mi1_source)
            self.assertEqual(sorted(path.name for path in game.iterdir()), ["MONKEY2.000", "MONKEY2.001"])
            self.assertEqual((game / "MONKEY2.001").read_bytes(), b"resources")
            catalogue["sources"][1]["sha256"] = "0" * 64
            with self.assertRaisesRegex(ValueError, "differs from the imported game files"):
                native_audio.prepare_game(archive, catalogue, root / "other")

    def test_missing_source_is_reported(self):
        with self.assertRaisesRegex(ValueError, "no longer at"):
            native_audio.prepare_game(Path("Z:/nowhere/mi2.zip"), {"game": "monkey2", "sources": []}, Path("."))

    def test_mi1_zip_keeps_the_archive_for_provenance(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            archive = root / "monkey.zip"
            with ZipFile(archive, "w") as stream:
                stream.writestr("monkey/000.LFL", b"x")
            catalogue = {"game": "monkey", "sources": [
                {"label": "monkey/000.LFL", "size": 1, "sha256": sha256(b"x").hexdigest()}]}
            game, source = native_audio.prepare_game(archive, catalogue, root / "native")
            self.assertEqual(source, archive)
            self.assertTrue((game / "000.LFL").is_file())


class BatchHookTests(unittest.TestCase):
    def test_recovery_rows_render_with_bounded_prefix_and_report_progress(self):
        calls, progress = [], []

        def fake_render(game, renderer, directory, **kwargs):
            calls.append((kwargs["sound"], kwargs["hardware"], kwargs.get("allow_bounded_prefix")))
            raise ValueError("The selected sound or saved room music state rendered silence")

        sources = [{"label": "x", "size": 1, "sha256": "a" * 64}]
        checklist = {"schema": "scummbucket-audio-capture-checklist/1", "sources": sources, "pending": [
            {"sound": 110, "hardware": "adlib", "tag": "ADL ", "recovery": True},
            {"sound": 1, "hardware": "pcspk", "tag": "SPK ", "recovery": False}]}
        with TemporaryDirectory() as temp, mock.patch.object(audio_batch, "render", fake_render), \
                mock.patch.object(audio_batch, "validate_catalogue"):
            report = audio_batch.run(Path(temp), Path(temp) / "r.exe", {"sources": sources}, checklist,
                                     Path(temp) / "out", default_seconds=5,
                                     progress=lambda done, total, row: progress.append((done, total)))
        self.assertEqual(sorted(calls), [(1, "pcspk", False), (110, "adlib", True)])
        self.assertEqual(sorted(progress), [(1, 2), (2, 2)])
        self.assertTrue(all(row["status"] == "failed" for row in report["renditions"]))

    def test_cancel_stops_new_work(self):
        sources = [{"label": "x", "size": 1, "sha256": "a" * 64}]
        checklist = {"schema": "scummbucket-audio-capture-checklist/1", "sources": sources,
                     "pending": [{"sound": n, "hardware": "adlib", "tag": "ADL "} for n in (1, 2, 3)]}
        with TemporaryDirectory() as temp, mock.patch.object(audio_batch, "render") as render, \
                mock.patch.object(audio_batch, "validate_catalogue"):
            audio_batch.run(Path(temp), Path(temp) / "r.exe", {"sources": sources}, checklist,
                            Path(temp) / "out", default_seconds=5, cancelled=lambda: True)
        render.assert_not_called()


class SharedFolderTests(unittest.TestCase):
    """Renders belong to the original files, so every import of the same files uses the same ones."""

    FIRST = [{"label": "old.zip!GAME.000", "size": 5, "sha256": "a" * 64}]
    SECOND = [{"label": "elsewhere/GAME.000", "size": 5, "sha256": "a" * 64}]

    def published(self, folder, sources, count):
        renders = folder / "renders"
        (renders / "links").mkdir(parents=True)
        rows = []
        for number in range(1, count + 1):
            (renders / "links" / f"{number}.wav").write_bytes(b"x")
            rows.append({"key": f"sound:{number}", "role": "audio_adlib_old", "sha256": "0" * 64,
                         "path": f"links/{number}.wav"})
        (renders / "media.json").write_text(json.dumps({"sources": sources, "media": rows}), encoding="utf-8")
        return renders

    def test_folder_with_most_renders_of_the_same_files_is_used(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            name = lambda digest: root / "native-audio" / f"monkey2-dos-vga-{digest * 16}"
            find = lambda sources: native_audio.library_folder(root, "monkey2", "dos-vga", "2" * 64, sources)
            self.assertEqual(find(self.SECOND), name("2"))
            self.published(name("1"), self.FIRST, 3)
            self.published(name("3"), [dict(self.FIRST[0], sha256="b" * 64)], 9)
            self.assertEqual(find(self.SECOND), name("1"))
            self.published(name("2"), self.SECOND, 1)
            self.assertEqual(find(self.SECOND), name("1"))
            self.published(name("4"), self.FIRST, 4)
            (name("4") / "renders" / "media.json").write_text("{", encoding="utf-8")
            self.assertEqual(find(self.SECOND), name("1"))

    def test_rendering_one_sound_from_another_copy_keeps_the_other_renders(self):
        def export(catalogue, captures, destination):
            destination.mkdir(parents=True)
            (destination / "new.wav").write_bytes(b"new")
            (destination / "media.json").write_text(json.dumps({"schema": "scummbucket-media-input/1", "media": [
                {"key": "sound:2", "role": "audio_adlib_new", "path": "new.wav",
                 "sha256": sha256(b"new").hexdigest()}]}), encoding="utf-8")

        checklist = {"schema": "scummbucket-audio-capture-checklist/1", "sources": self.SECOND,
                     "pending": [{"sound": 2, "hardware": "adlib", "tag": "ADL "}]}
        evidence = {"natural_end_verified": False, "trailing_zero_pcm_frames": 0, "loop_traversals": 0}
        with TemporaryDirectory() as temp:
            output = self.published(Path(temp), self.FIRST, 3)
            with mock.patch.multiple(audio_batch, render=mock.DEFAULT, validate_catalogue=mock.DEFAULT,
                                     export_audio_manifest=export, media_rows=lambda manifest, _: manifest["media"],
                                     verified_capture=lambda *_: (evidence, None, None)):
                report = audio_batch.run(output, output / "r.exe", {"sources": self.SECOND}, checklist, output,
                                         default_seconds=5)
            self.assertEqual([row["status"] for row in report["renditions"]], ["rendered"], report)
            rows = json.loads((output / "media.json").read_bytes())["media"]
            self.assertEqual([(row["key"], row["role"]) for row in rows], [
                ("sound:1", "audio_adlib_old"), ("sound:2", "audio_adlib_new"), ("sound:3", "audio_adlib_old")])

    def test_capture_of_another_copy_is_accepted_and_of_other_files_refused(self):
        from scummbucket import audio_media

        with TemporaryDirectory() as temp, mock.patch.object(audio_media, "audit_capture", return_value={}):
            folder = Path(temp)
            (folder / "console.log").write_text("", encoding="utf-8")
            (folder / "manifest.json").write_text(json.dumps({"archive_sources": self.FIRST, "mode": "trace-only",
                                                              "renderer_sha256": "c" * 64}), encoding="utf-8")
            audio_media.verified_capture(folder, self.SECOND)
            with self.assertRaisesRegex(ValueError, "provenance differ"):
                audio_media.verified_capture(folder, [dict(self.SECOND[0], sha256="b" * 64)])


class GameFileNameTests(unittest.TestCase):
    def test_default_view_drops_special_edition_names_and_keeps_game_file_facts(self):
        document = {
            "schema": "scummbucket-music-labels/1", "game": "monkey2", "edition": "dos-vga",
            "remaster": {"folder": "F:/se", "vgmstream": "F:/v.exe"}, "rooms": {"7": "woodtick", "26": "phatt-isl"},
            "sounds": {
                "101": {"rooms": [{"room": 7, "name": "woodtick", "starts": 2}], "global_scripts": [],
                        "special_edition": [{"bank": "new", "stream": 14, "cue": "mx101_SE_Woodtick_lp"}],
                        "implementation": [{"cue": "track101"}], "midi": [], "display_name": "Woodtick",
                        "status": "named"},
                "177": {"rooms": [], "global_scripts": [{"script": 124, "stored_in_room": 26}],
                        "special_edition": [{"bank": "new", "stream": 100, "cue": "mx177_SE_FatCreepBridge_lp"}],
                        "implementation": [], "midi": [], "display_name": "Fat Creep Bridge", "status": "named"},
                "9": {"rooms": [], "global_scripts": [], "special_edition": [], "implementation": [], "midi": [],
                      "status": "no_context"}},
            "overlay": {"schema": "scummbucket-semantic-overlay/1", "assets": [
                {"game": "monkey2", "edition": "dos-vga", "key": "sound:101", "display_name": "Woodtick (cue 101)"}]}}
        view = game_file_view(document)
        text = json.dumps(view)
        for hidden in ("Woodtick (cue", "Fat Creep", "mx101", "F:/se"):
            self.assertNotIn(hidden, text)
        self.assertEqual(view["sounds"]["101"]["display_name"], "Audio cue 101 · woodtick")
        self.assertEqual(view["sounds"]["177"]["display_name"], "Audio cue 177 · global script, phatt-isl")
        self.assertEqual(view["sounds"]["9"]["status"], "no_context")
        rows = {row["key"]: row for row in view["overlay"]["assets"]}
        self.assertIn("SCRIPT-STATIC ALIGNED", rows["sound:101"]["evidence"][0])
        # The stored document is untouched: the parked names stay available for the opt-in.
        self.assertEqual(document["sounds"]["101"]["display_name"], "Woodtick")


if __name__ == "__main__":
    unittest.main()
