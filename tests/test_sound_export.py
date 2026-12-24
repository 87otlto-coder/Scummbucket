"""Explore › Export audio…: one sound to WAV, FLAC, OGG or MP3 without a scene (synthetic audio only)."""

import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import types
import unittest
import wave

from scummbucket import music_cues as mc
from scummbucket import sound_export as se
from scummbucket.asset_library import AssetId
from scummbucket.asset_media import digest_file

RATE = 8000


def ramp(path, seconds=3):
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1), out.setsampwidth(2), out.setframerate(RATE)
        out.writeframes(b"".join(struct.pack("<h", n % 1000) for n in range(RATE * seconds)))
    return path


class SoundExportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.wav = ramp(self.root / "source.wav")
        self.ffmpeg = self.root / "ffmpeg"
        self.ffmpeg.write_text("x")

    def fake_run(self, command, **_):
        Path(command[-1]).write_bytes(b"encoded " + Path(command[command.index("-i") + 1]).name.encode())
        return types.SimpleNamespace(returncode=0, stderr=b"")

    def test_wav_is_an_exact_copy_with_provenance(self):
        before = digest_file(self.wav)
        result = se.export_sound(self.wav, self.root / "out.wav", "wav", provenance={"asset": "sound:7"})
        self.assertEqual(digest_file(self.root / "out.wav"), before)
        self.assertEqual(digest_file(self.wav), before)
        record = json.loads(Path(result["provenance"]).read_bytes())
        self.assertEqual((record["asset"], record["format"], record["loop"]), ("sound:7", "wav", None))
        self.assertEqual(record["source_wav_sha256"], record["sha256"])

    def test_cue_sheet_travels_with_the_copy(self):
        mc.write_sidecar(self.wav, mc.make_sheet("source.wav", RATE, RATE * 3, [
            mc.make_cue("Start", "start", 0, RATE, "AUTHORED", "authored")]))
        se.export_sound(self.wav, self.root / "out.wav", "wav")
        self.assertEqual(mc.read_sidecar(self.root / "out.wav")["wav"], "out.wav")

    def test_seamless_loop_has_the_loop_length_and_no_cue_sheet(self):
        mc.write_sidecar(self.wav, mc.make_sheet("source.wav", RATE, RATE * 3))
        result = se.export_sound(self.wav, self.root / "loop.wav", "wav", loop=(0.5, 2.0))
        with wave.open(str(self.root / "loop.wav")) as made:
            self.assertEqual(made.getnframes(), RATE * 1.5)
        self.assertIsNone(mc.read_sidecar(self.root / "loop.wav"))
        self.assertEqual(json.loads(Path(result["provenance"]).read_bytes())["loop"]["start_seconds"], 0.5)

    def test_encoded_formats_use_ffmpeg_and_warn_about_mp3_loops(self):
        result = se.export_sound(self.wav, self.root / "a.mp3", "mp3", ffmpeg=self.ffmpeg, loop=(0.5, 2.0),
                                 run=self.fake_run)
        self.assertEqual((self.root / "a.mp3").read_bytes(), b"encoded loop.wav")
        self.assertIn("will not loop seamlessly", result["message"])
        result = se.export_sound(self.wav, self.root / "b.flac", "flac", ffmpeg=self.ffmpeg, run=self.fake_run)
        self.assertNotIn("loop", result["message"])
        self.assertEqual(json.loads(Path(result["provenance"]).read_bytes())["quality"], "5")

    def test_never_overwrites_and_leaves_nothing_after_a_refusal(self):
        existing = self.root / "out.wav"
        existing.write_bytes(b"mine")
        with self.assertRaises(FileExistsError):
            se.export_sound(self.wav, existing, "wav")
        self.assertEqual(existing.read_bytes(), b"mine")
        for beside in ("n.wav.provenance.json", "c.wav.cues.json"):
            (self.root / beside).write_text("{}")
            target = self.root / beside.partition(".wav")[0]
            with self.assertRaises(FileExistsError):
                se.export_sound(self.wav, target.with_suffix(".wav"), "wav")
            self.assertFalse(target.with_suffix(".wav").exists())
        with self.assertRaisesRegex(ValueError, "ffmpeg"):
            se.export_sound(self.wav, self.root / "x.mp3", "mp3")
        with self.assertRaisesRegex(ValueError, "does not fit"):
            se.export_sound(self.wav, self.root / "x.wav", "wav", loop=(1.0, 9.0))
        self.assertEqual(list(self.root.glob("x.*")), [])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
    def test_real_encodes(self):
        for fmt, codec in (("mp3", "mp3"), ("ogg", "vorbis"), ("flac", "flac")):
            output = self.root / f"real.{fmt}"
            se.export_sound(self.wav, output, fmt, ffmpeg=shutil.which("ffmpeg"), rate="44100")
            probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,sample_rate:format=duration",
                                    "-of", "json", str(output)], capture_output=True, check=True)
            found = json.loads(probe.stdout)
            self.assertEqual((found["streams"][0]["codec_name"], found["streams"][0]["sample_rate"]), (codec, "44100"))
            self.assertAlmostEqual(float(found["format"]["duration"]), 3, delta=0.1)

    def test_names_and_evidence(self):
        self.assertEqual(se.file_stem("LeChuck: theme?", "Soundfont · GM/GS · AdLib notes"),
                         "LeChuck- theme- - Soundfont - GM-GS - AdLib notes")
        self.assertEqual(se.file_stem("Theme", "AdLib", loop=True), "Theme - AdLib - loop")
        self.assertEqual(se.evidence_label("audio_mt32_0123456789abcdef"), "RUNTIME OBSERVED")
        self.assertEqual(se.evidence_label("audio_soundblaster"), "ARCHIVE DECODED")
        self.assertEqual(se.evidence_label("music_sf_x_ADL"), "SYNTHETIC")
        self.assertEqual(se.evidence_label("se_new_4"), "UNKNOWN")


class VersionListTests(unittest.TestCase):
    def test_only_wav_versions_of_sounds_are_offered(self):
        from scummbucket.workbench_audio_export import sound_versions

        sound, room = AssetId("monkey", "e", "sound:7"), AssetId("monkey", "e", "room:1")
        ref = {"role": "audio_adlib_0123456789abcdef", "path": "a.wav", "sha256": "0" * 64}
        app = types.SimpleNamespace(
            records={sound: {"kind": "sound", "metadata": {"id": 7}, "media": [ref, {**ref, "role": "x", "path": "x.json"}]},
                     room: {"kind": "room", "metadata": {"id": 1}, "media": [ref]}},
            preferences=types.SimpleNamespace(annotation=lambda _: {}, data={}),
            music=types.SimpleNamespace(entry=lambda _: (None, None, None)))
        self.assertEqual(sound_versions(app, sound), [("AdLib", ref["role"])])
        self.assertEqual(sound_versions(app, room), [])
        self.assertEqual(sound_versions(app, None), [])


if __name__ == "__main__":
    unittest.main()
