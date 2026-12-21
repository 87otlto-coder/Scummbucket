"""Create audio tracks: mixing, cues, project round trip, blank stages and MP4 muxing (synthetic audio)."""

from array import array
from dataclasses import asdict, replace
from fractions import Fraction
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import wave

from scummbucket import audio_mix as am
from scummbucket import music_cues as mc

RATE = 48000


def write_wav(path, values, *, channels=2, rate=RATE, width=2):
    if width == 1:
        data = bytes(values)
    else:
        samples = array("h", values)
        if sys.byteorder == "big":
            samples.byteswap()
        data = samples.tobytes()
    with wave.open(str(path), "wb") as writer:
        writer.setparams((channels, width, rate, 0, "NONE", "not compressed"))
        writer.writeframes(data)
    return Path(path)


def constant(path, frames, value, **kwargs):
    channels = kwargs.get("channels", 2)
    return write_wav(path, [value] * (frames * channels), **kwargs)


class MixTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_read_wav_converts_mono_and_8_bit(self):
        rate, frames, samples = am.read_wav(write_wav(self.root / "m.wav", [10, -10], channels=1))
        self.assertEqual((rate, frames, list(samples)), (RATE, 2, [10, 10, -10, -10]))
        _, _, samples = am.read_wav(write_wav(self.root / "b.wav", [128, 255], channels=1, width=1))
        self.assertEqual(list(samples), [0, 0, 127 << 8, 127 << 8])
        (self.root / "bad.wav").write_bytes(b"nope")
        with self.assertRaises(ValueError):
            am.read_wav(self.root / "bad.wav")

    def test_mix_places_gains_mutes_windows_and_clips(self):
        a = am.track_from_file(constant(self.root / "a.wav", 4800, 1000))          # 100 ms
        b = am.track_from_file(constant(self.root / "b.wav", 4800, 30000), 50)     # starts at 50 ms
        entries = [(a, Path(a.path)), (b, Path(b.path))]
        pcm, clipped, notes = am.mix(entries, 0, 200)
        self.assertEqual(len(pcm), 9600 * 2)
        self.assertEqual(pcm[1000 * 2], 1000)
        self.assertEqual(pcm[3000 * 2], 31000)
        self.assertEqual(pcm[6000 * 2], 30000)
        self.assertEqual(pcm[8000 * 2], 0)
        self.assertEqual(clipped, 0)
        loud = replace(b, gain=200)
        pcm, clipped, notes = am.mix([(a, Path(a.path)), (loud, Path(b.path))], 0, 200)
        self.assertEqual(pcm[3000 * 2], 32767)
        self.assertGreater(clipped, 0)
        self.assertIn("clipped", notes[-1])
        pcm, _, _ = am.mix([(a, Path(a.path)), (replace(b, muted=True), Path(b.path))], 0, 200)
        self.assertEqual(pcm[3000 * 2], 1000)
        # A window that starts inside the tracks: scene time 75 ms is mix frame 0.
        pcm, _, _ = am.mix(entries, 75, 125)
        self.assertEqual(len(pcm) // 2, 2400)
        self.assertEqual(pcm[0], 31000)
        self.assertEqual(pcm[2000 * 2], 30000)

    def test_other_rates_are_resampled_and_noted(self):
        low = am.track_from_file(constant(self.root / "low.wav", 1100, 500, rate=22050))
        pcm, _, notes = am.mix([(low, Path(low.path))], 0, 50)
        self.assertEqual(pcm[100 * 2], 500)
        self.assertIn("resampled from 22050 Hz", notes[0])

    def test_cues_follow_the_track_and_keep_their_evidence(self):
        wav = constant(self.root / "s.wav", 9600, 100)
        sheet = mc.make_sheet(wav.name, RATE, 9600, [mc.make_cue("Marker 0", "marker", 4800, RATE, "ARCHIVE DECODED",
                                                                "decoded")],
                              [{"name": "loop", "start_frame": 0, "end_frame": 9600, "evidence": "x", "status": "decoded"}])
        mc.write_sidecar(wav, sheet)
        track = am.track_from_file(wav, 1000)
        cues, loops = am.track_cues([(track, wav)], 0, 2000)
        self.assertEqual([(c["kind"], c["frame"], c["status"]) for c in cues],
                         [("start", 48000, "authored"), ("marker", 52800, "decoded")])
        self.assertEqual((loops[0]["start_frame"], loops[0]["end_frame"]), (48000, 57600))
        marks = am.marker_times([(track, wav)])
        self.assertEqual(marks, [(track.name, 1000, 1200, [(1100, "decoded")])])
        output = self.root / "mix.wav"
        result = am.write_mix(output, [(track, wav)], 0, 2000)
        self.assertEqual(result["frames"], 96000)
        found = mc.read_wav_cues(output)
        self.assertEqual([offset for _, offset, _ in found["cues"]], [48000, 52800])
        self.assertEqual(found["loops"], [(48000, 57600)])
        side = mc.read_sidecar(output)
        self.assertIn("AUTHORED", side["notes"][0])
        self.assertEqual(side["provenance"]["window_ms"], [0, 2000])
        self.assertEqual([p.name for p in self.root.iterdir() if "partial" in p.name], [])
        with self.assertRaises(FileExistsError):
            am.write_mix(output, [(track, wav)], 0, 2000)

    def test_track_rows_validate_and_resolve_beside_the_project(self):
        wav = constant(self.root / "t.wav", 480, 7)
        track = am.track_from_file(wav, 25, "Theme")
        self.assertEqual(am.restore_tracks(json.loads(json.dumps(am.track_rows([track])))), (track,))
        self.assertEqual(am.restore_tracks(None), ())
        for bad in ({**asdict(track), "gain": 999}, {**asdict(track), "start_ms": -1}, {"name": "x"}):
            with self.assertRaises(ValueError):
                am.restore_tracks([bad])
        moved = self.root / "elsewhere"
        moved.mkdir()
        shutil.move(str(wav), moved / "t.wav")
        self.assertEqual(am.resolve_track(track, moved / "scene.scummscene"), (moved / "t.wav").resolve())
        with self.assertRaises(FileNotFoundError):
            am.resolve_track(track, self.root / "scene.scummscene")
        (moved / "t.wav").write_bytes((moved / "t.wav").read_bytes()[:-2] + b"\1\1")
        with self.assertRaisesRegex(ValueError, "changed"):
            am.resolve_track(track, moved / "scene.scummscene")

    def test_blank_stage_accepts_a_sprite_layer(self):
        from PIL import Image
        from scummbucket.compiled_scene import Frame, Scene, Sequence

        sprite = Image.new("RGBA", (4, 4), (255, 0, 0, 255))
        sequence = Sequence((Frame(sprite, (0, 0), 100),), (100,))
        base = am.blank_scene(am.blank_key(320, 200), 1000)
        scene = Scene(base.background, base.camera, base.size, base.duration_ms,
                      (("a", (0,), ((0, sequence, (10, 10), 0, 100, 0, False, True, None, 0),)),), source=base.source)
        self.assertEqual(base.background.mode, "RGBA")
        self.assertEqual(scene.frame_at(0).getpixel((11, 11))[:3], (255, 0, 0))

    def test_blank_stage(self):
        scene = am.blank_scene(am.blank_key(320, 200), 5000)
        self.assertEqual((scene.background.size, scene.duration_ms, scene.entities), ((320, 200), 5000, ()))
        self.assertEqual(scene.frame_at(0).getpixel((10, 10))[:3], (0, 0, 0))
        with self.assertRaises(ValueError):
            am.blank_key(123, 45)
        with self.assertRaises(ValueError):
            am.blank_scene("blank:12x34")


class ProjectAudioTests(unittest.TestCase):
    def test_project_round_trip_and_legacy_projects(self):
        from scummbucket.asset_library import AssetId
        from scummbucket.workbench_composition import Composition
        from scummbucket.workbench_project import MULTI_SCHEMA, restore_recipe

        with tempfile.TemporaryDirectory() as folder:
            wav = constant(Path(folder) / "t.wav", 480, 7)
            track = am.track_from_file(wav, 100, "Theme")
            room = AssetId("monkey2", "dos-vga", am.blank_key(320, 200))
            base = Composition(room, am.blank_scene(room.key, 1000), 1000)
            model = replace(base, audio=(track,))
            self.assertEqual(model.compile(None, None).duration_ms, 1000)
            document = {"schema": MULTI_SCHEMA, "room": asdict(room), "duration": 1000, "sources": {},
                        "layers": [], "camera": [[0, [0, 0]]], "viewport_width": None, "palette_excerpt": None,
                        "room_clip": None, "loop": {"start": 0, "end": 1000}, "groups": {},
                        "audio": [asdict(t) for t in model.audio]}
            restored, _ = restore_recipe(json.loads(json.dumps(document)), base)
            self.assertEqual(restored.audio, (track,))
            document.pop("audio")
            self.assertEqual(restore_recipe(document, base)[0].audio, ())


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
class Mp4AudioTests(unittest.TestCase):
    def test_mp4_carries_the_mixed_audio(self):
        from scummbucket import scene_export
        from scummbucket.export_transform import ExportOptions

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            wav = constant(root / "t.wav", 48000, 4000)
            track = am.track_from_file(wav)
            scene = am.blank_scene(am.blank_key(320, 200), 1000)
            mix = root / "scene.audio-mix.wav"
            am.write_mix(mix, [(track, wav)], 0, 1000)
            output = root / "scene.mp4"
            scene_export.export_mp4(scene, output, ExportOptions(fps=Fraction(10)), shutil.which("ffmpeg"), audio=mix)
            probe = subprocess.run([shutil.which("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type",
                                    "-of", "csv=p=0", str(output)], capture_output=True, text=True, check=True)
            self.assertTrue({"audio", "video"} <= set(probe.stdout.split()))
            chapters = subprocess.run([shutil.which("ffprobe"), "-v", "error", "-show_chapters", str(output)],
                                      capture_output=True, text=True, check=True)
            self.assertIn("t: track start [authored]", chapters.stdout)


if __name__ == "__main__":
    unittest.main()
