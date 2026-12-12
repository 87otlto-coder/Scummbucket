"""Audio cue sheets, WAV cue/smpl chunks and stitched MI2 room sequences (synthetic data only)."""

from array import array
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest
import wave
import zipfile

from scummbucket import music_cues as mc
from scummbucket import music_stitch as ms

RATE = 48000


def write_wav(path, frames, value=1000, channels=2, rate=RATE):
    samples = array("h", [value] * (frames * channels))
    if sys.byteorder == "big":
        samples.byteswap()
    with wave.open(str(path), "wb") as writer:
        writer.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        writer.writeframes(samples.tobytes())
    return Path(path)


def tempo_event(tick, value):
    return {"track": 0, "type": "tempo", "tick": tick, "microseconds_per_quarter": value}


def control(kind, tick, **imuse):
    # 480 PPQN at 500000 µs per quarter: one tick is 1/960 s.
    return {"track": 0, "tick": tick, "linear_microseconds": tick * 500000 / 480, "imuse": {"type": kind, **imuse}}


class CueSheetTests(unittest.TestCase):
    def test_wav_copy_carries_cues_labels_and_decoded_loop_only(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = write_wav(Path(folder) / "sound.wav", 4800)
            original = wav.read_bytes()
            cues = [mc.make_cue("Room entry", "room_entry", 0, RATE, "SCRIPT-STATIC ALIGNED", "decoded"),
                    mc.make_cue("Marker 0", "marker", 2400, RATE, "ARCHIVE DECODED", "decoded")]
            loops = [{"name": "decoded", "start_frame": 100, "end_frame": 4000, "evidence": "x", "status": "decoded"},
                     {"name": "guess", "start_frame": 200, "end_frame": 300, "evidence": "x", "status": "suggested"}]
            sheet = mc.make_sheet(wav.name, RATE, 4800, cues, loops)
            result = mc.write_wav_with_cues(wav, Path(folder) / "copy.wav", sheet)
            self.assertEqual((result["cue_points"], result["loops"]), (2, 1))
            self.assertEqual(wav.read_bytes(), original)
            found = mc.read_wav_cues(Path(folder) / "copy.wav")
            self.assertEqual(found["cues"], [(1, 0, "Room entry [decoded]"), (2, 2400, "Marker 0 [decoded]")])
            self.assertEqual(found["loops"], [(100, 4000)])
            with wave.open(str(Path(folder) / "copy.wav"), "rb") as reader:
                self.assertEqual(reader.getnframes(), 4800)
            with self.assertRaises(FileExistsError):
                mc.write_wav_with_cues(wav, Path(folder) / "copy.wav", sheet)

    def test_sheet_for_another_wav_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = write_wav(Path(folder) / "sound.wav", 4800)
            with self.assertRaises(ValueError):
                mc.write_wav_with_cues(wav, Path(folder) / "copy.wav", mc.make_sheet("x", RATE, 999))

    def test_sidecar_round_trip_and_never_replaces_other_files(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = write_wav(Path(folder) / "sound.wav", 480)
            sheet = mc.make_sheet(wav.name, RATE, 480, [mc.make_cue("Start", "start", 0, RATE, "x", "observed")])
            mc.write_sidecar(wav, sheet)
            self.assertEqual(mc.read_sidecar(wav)["cues"][0]["name"], "Start")
            mc.write_sidecar(wav, sheet)  # a cue sheet may be refreshed
            other = write_wav(Path(folder) / "other.wav", 480)
            mc.sidecar_path(other).write_text('{"mine": true}')
            with self.assertRaises(ValueError):
                mc.write_sidecar(other, sheet)
            self.assertEqual(mc.sidecar_path(other).read_text(), '{"mine": true}')

    def test_unknown_kind_or_status_is_refused(self):
        with self.assertRaises(ValueError):
            mc.make_cue("x", "drum", 0, RATE, "x", "decoded")
        with self.assertRaises(ValueError):
            mc.make_cue("x", "marker", 0, RATE, "x", "certain")

    def test_control_cues_stop_at_the_straight_pass_horizon(self):
        events = [tempo_event(0, 500000),
                  control("marker", 960, marker_ids=[0]),
                  control("jump_hook", 1920, hook_id=1, destination_track=2, destination_absolute_tick=0),
                  control("jump_hook", 2880, hook_id=0, destination_track=0, destination_absolute_tick=480),
                  control("marker", 3840, marker_ids=[0])]
        cues, loops, notes = mc.control_cues(events, RATE, RATE * 10, ppqn=480)
        self.assertEqual([(c["kind"], c["frame"]) for c in cues], [("marker", 48000), ("hook", 96000), ("hook", 144000)])
        self.assertIn("(if armed)", cues[1]["name"])
        self.assertEqual(loops[0]["start_frame"], 24000)
        self.assertEqual(loops[0]["end_frame"], 144000)
        self.assertIn("1 later", notes[0])
        # An observed jump earlier than the hook-0 wrap pulls the horizon in.
        cues, _, _ = mc.control_cues(events, RATE, RATE * 10, ppqn=480, observed_jump_frames=[50000])
        self.assertEqual([c["frame"] for c in cues], [48000])

    def test_tick_seconds_follows_tempo_changes(self):
        events = [tempo_event(0, 500000), tempo_event(480, 250000)]
        self.assertAlmostEqual(mc.tick_seconds(events, 480, 960), 0.75)

    def test_render_cues_and_observed_loop(self):
        evidence = {"jump_events": ["MI2A jump frame=96000 sound=103 from_track=0 to_track=0 "
                                    "source_tick=1920 destination_tick=480", "noise"]}
        cues, frames = mc.render_cues(evidence, RATE, RATE * 3)
        self.assertEqual(frames, [96000])
        self.assertEqual(cues[0]["status"], "observed")
        loops = mc.observed_loops(cues, [tempo_event(0, 500000)], 480, RATE)
        self.assertEqual((loops[0]["start_frame"], loops[0]["end_frame"]), (24000, 96000))

    def test_build_sheet_mi1_loop_and_room_entry(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = write_wav(Path(folder) / "sound.wav", RATE * 2)
            sheet = mc.build_sheet(wav, mi1_points=(0.5, 1.5), rooms=(33,))
            kinds = [c["kind"] for c in sheet["cues"]]
            self.assertEqual(kinds, ["room_entry", "loop_start", "loop_end"])
            self.assertIn("room 33", sheet["cues"][0]["name"])
            self.assertEqual(sheet["loops"][0]["start_frame"], 24000)
            self.assertEqual(sheet["wav_sha256"], sha256(wav.read_bytes()).hexdigest())
            plain = mc.build_sheet(wav)
            self.assertEqual(plain["cues"][0]["kind"], "start")
            self.assertIn("No markers", plain["notes"][0])

    def test_native_sheet_reads_the_matching_rendition(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = write_wav(Path(folder) / "sound.wav", RATE * 4)
            asked = []

            def reader(source, sound, tag):
                asked.append((source, sound, tag))
                return [tempo_event(0, 500000), control("marker", 960, marker_ids=[0])], 480

            sheet = mc.native_sheet(wav, game="monkey2", sound=103, hardware="mt32", game_source="mi2.zip",
                                    rooms=(9,), control_reader=reader)
            self.assertEqual(asked, [("mi2.zip", 103, "ROL ")])
            self.assertEqual([c["kind"] for c in sheet["cues"]], ["room_entry", "marker"])
            self.assertEqual(sheet["provenance"]["hardware"], "mt32")
            missing = mc.native_sheet(wav, game="monkey2", sound=103, hardware="adlib")
            self.assertIn("need the original game files", missing["notes"][0])
            mi1 = mc.native_sheet(wav, game="monkey", sound=10, hardware="adlib", mi1_points=(1.0, 3.0))
            self.assertIn("MI1 music has no iMUSE", mi1["notes"][0])
            self.assertEqual(len(mi1["loops"]), 1)


def make_preset(folder):
    """Two rooms (7 -> sound 101, 9 -> sound 103) with bridges both ways; constant-valued PCM."""
    folder = Path(folder)
    stage = folder / "stage"
    stage.mkdir()
    themes, bridges = [], []
    for sound, value in ((101, 1000), (103, 2000)):
        path = write_wav(stage / f"{sound}_Theme.wav", 96000 + 4800, value)
        themes.append({"sound": sound, "name": "Theme", "filename": path.name, "loop_wrap_frame": 96000,
                       "sha256": sha256(path.read_bytes()).hexdigest()})
    for n, (a, b, sa, sb) in enumerate(((7, 9, 101, 103), (9, 7, 103, 101)), 1):
        path = write_wav(stage / f"0{n}_A_to_B.wav", 48000, 3000)
        bridges.append({"change": n, "from_room": a, "to_room": b, "from_sound": sa, "to_sound": sb,
                        "transition_track": 1, "transition_source_tick": 1440, "bridge_frame": 1_000_000,
                        "marker_1_frame": 1_024_000, "outgoing_stop_frame": 1_036_000, "filename": path.name,
                        "sha256": sha256(path.read_bytes()).hexdigest()})
    (folder / "manifest.json").write_text(json.dumps({"renderer": "test", "themes": themes, "bridges": bridges}))
    with zipfile.ZipFile(folder / "Woodtick_Themes_and_Bridges.zip", "w") as bundle:
        for row in themes:
            bundle.write(stage / row["filename"], "themes/" + row["filename"])
        for row in bridges:
            bundle.write(stage / row["filename"], "bridges/" + row["filename"])
    return folder


TIMING = {"ppqn": 480, "tempo": [[0, 500000]], "loop_start_tick": 480, "loop_end_tick": 1920,
          "marker0_ticks": [960], "has_ticks": 10}


def prepare_job(folder):
    job = Path(folder) / "job"
    job.mkdir()
    (job / "timing.json").write_text(json.dumps({"101": TIMING, "103": TIMING}))
    return job


def frame_value(path, frame):
    samples = ms.read_pcm(path)
    return samples[frame * 2]


class StitchTests(unittest.TestCase):
    def test_parse_path(self):
        self.assertEqual(ms.parse_path("7, 9:103 7"), [(7, None), (9, 103), (7, None)])
        for bad in ("7", "7, x"):
            with self.assertRaises(ValueError):
                ms.parse_path(bad)

    def test_plan_refuses_pairs_without_a_bridge(self):
        with tempfile.TemporaryDirectory() as folder:
            preset = ms.Preset(make_preset(folder))
            rooms, changes = ms.plan(ms.parse_path("7 9 7"), preset)
            self.assertEqual([r["sound"] for r in rooms], [101, 103, 101])
            self.assertEqual([c["rule"] for c in changes], ["rendered-bridge"] * 2)
            with self.assertRaisesRegex(ValueError, "No rendered transition"):
                ms.plan(ms.parse_path("9 9:101"), preset)
            with self.assertRaisesRegex(ValueError, "no known music"):
                ms.plan(ms.parse_path("7 40"), preset)
            _, changes = ms.plan(ms.parse_path("9 9:101"), preset, allow_suggested=True, standalone=lambda s: s)
            self.assertEqual(changes[0]["rule"], "suggested-marker-cut")

    def test_theme_repeats_from_its_loop(self):
        theme = ms.Theme(array("h", range(0, 200)), 100, 40, faded_tail=10)  # 100 frames of stereo
        out, wraps = theme.frames(150)
        self.assertEqual(wraps, [90])
        self.assertEqual(out[90 * 2], 30 * 2)  # restarts at loop_start - faded_tail
        self.assertEqual(theme.occurrences(50, 100), 110)
        self.assertEqual(theme.occurrences(10, 100), None)

    def test_preset_extract_checks_hashes(self):
        with tempfile.TemporaryDirectory() as folder:
            preset = ms.Preset(make_preset(folder))
            row = preset.themes[101]
            out = Path(folder) / "out"
            out.mkdir()
            self.assertTrue(preset.extract(row["filename"], out, row["sha256"]).is_file())
            with self.assertRaisesRegex(ValueError, "differs"):
                preset.extract(row["filename"], Path(folder), "0" * 64)
            with self.assertRaises(ValueError):
                ms.Preset(out)

    def test_run_job_stitches_hands_over_and_resumes(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "preset").mkdir()
            preset = make_preset(Path(folder) / "preset")
            job = prepare_job(folder)
            seen = []
            result = ms.run_job(job, "7 9", preset_folder=preset, game_source=None, dwell_seconds=3,
                                last_seconds=3, progress=lambda name, fraction: seen.append(fraction))
            # Theme 101 is cut at its second pass of tick 1440 (frame 144000); marker 1 arrives 24000 later.
            self.assertEqual(result["seconds"], (168000 + 144000) / RATE)
            self.assertEqual(seen[-1], 1.0)
            wav = Path(result["wav"])
            self.assertEqual(frame_value(wav, 100000), 1000)   # theme 101, repeating
            self.assertEqual(frame_value(wav, 150000), 3000)   # bridge render only
            self.assertEqual(frame_value(wav, 170000), 5000)   # bridge stem + theme 103 from marker 1 (sum)
            self.assertEqual(frame_value(wav, 195000), 2000)   # bridge ended (48000 frames), theme 103 alone
            sheet = mc.read_sidecar(wav)
            kinds = {c["kind"] for c in sheet["cues"]}
            self.assertTrue({"room_entry", "transition", "outgoing_stop", "loop_start", "clip"} <= kinds)
            self.assertIn("sum of two", " ".join(sheet["notes"]))
            entry = next(c for c in sheet["cues"] if c["kind"] == "room_entry" and c["detail"]["room"] == 9)
            self.assertEqual((entry["frame"], entry["status"]), (168000, "observed"))
            self.assertEqual(len(mc.read_wav_cues(result["with_cues"])["cues"]), len(sheet["cues"]))
            stamp = wav.stat().st_mtime_ns
            again = ms.run_job(job, "7 9", preset_folder=preset, game_source=None, dwell_seconds=3, last_seconds=3)
            self.assertEqual(again, result)
            self.assertEqual(wav.stat().st_mtime_ns, stamp)
            with self.assertRaisesRegex(ValueError, "different stitched sequence"):
                ms.run_job(job, "7 9 7", preset_folder=preset, game_source=None, dwell_seconds=3, last_seconds=3)

    def test_run_job_can_be_stopped_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            preset_folder = Path(folder) / "preset"
            preset_folder.mkdir()
            preset = make_preset(preset_folder)
            job = prepare_job(folder)
            with self.assertRaisesRegex(ValueError, "Stopped"):
                ms.run_job(job, "7 9 7", preset_folder=preset, game_source=None, dwell_seconds=3,
                           last_seconds=1, cancelled=lambda: True)
            (job / "stitched-7-9-7.wav").write_bytes(b"left over")
            result = ms.run_job(job, "7 9 7", preset_folder=preset, game_source=None, dwell_seconds=3, last_seconds=1)
            self.assertTrue(result["wav"].endswith("stitched-7-9-7-2.wav"))
            self.assertEqual((job / "stitched-7-9-7.wav").read_bytes(), b"left over")
            self.assertEqual(result["rooms"], [7, 9, 7])


if __name__ == "__main__":
    unittest.main()
