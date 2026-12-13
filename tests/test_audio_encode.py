"""Mixed audio export as WAV, FLAC, OGG and MP3: commands, chapter metadata, refusals (fake ffmpeg),
and a real encode checked with ffprobe when ffmpeg is installed."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import types
import unittest

from scummbucket import audio_encode as ae
from scummbucket import audio_mix as am
from scummbucket import music_cues as mc
from test_audio_mix import constant

RATE = 48000


def sheet(loop_status=None):
    cues = [mc.make_cue("Start", "start", 0, RATE, "AUTHORED", "authored"),
            mc.make_cue("Marker 0; a=b", "marker", 48000, RATE, "ARCHIVE DECODED", "decoded"),
            mc.make_cue("Hook 1", "hook", 48000, RATE, "ARCHIVE DECODED", "decoded")]
    loops = [{"name": "l", "start_frame": 0, "end_frame": 96000, "evidence": "x", "status": loop_status}] \
        if loop_status else []
    return mc.make_sheet("x.wav", RATE, 96000, cues, loops)


class CommandTests(unittest.TestCase):
    def test_exact_arguments_per_format(self):
        flac = ae.encode_command("ffmpeg", "mix.wav", "meta.txt", "out.flac", "flac", "5")
        self.assertEqual(flac, ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-i", "mix.wav",
                                "-f", "ffmetadata", "-i", "meta.txt", "-map_metadata", "1", "-map_chapters", "1",
                                "-map", "0:a", "-c:a", "flac", "-compression_level", "5", "-ar", "48000", "-ac", "2",
                                "-f", "flac", "out.flac"])
        ogg = ae.encode_command("ffmpeg", "mix.wav", "meta.txt", "out.ogg", "ogg", "6")
        self.assertIn("-map_metadata:s:a:0", ogg)
        self.assertEqual(ogg[ogg.index("-c:a"):ogg.index("-ar")], ["-c:a", "libvorbis", "-q:a", "6"])
        mp3 = ae.encode_command("ffmpeg", "mix.wav", None, "out.mp3", "mp3", "VBR V2", rate="44100", channels="1")
        self.assertNotIn("-map_chapters", mp3)
        self.assertEqual(mp3[mp3.index("-c:a"):], ["-c:a", "libmp3lame", "-q:a", "2", "-ar", "44100", "-ac", "1",
                                                   "-id3v2_version", "3", "-write_xing", "1", "-f", "mp3", "out.mp3"])
        cbr = ae.encode_command("ffmpeg", "a", None, "b", "mp3", "320 kbps")
        self.assertEqual(cbr[cbr.index("libmp3lame") + 1:cbr.index("-ar")], ["-b:a", "320k"])
        with self.assertRaises(ValueError):
            ae.encode_command("ffmpeg", "a", None, "b", "wav", None)

    def test_chapter_metadata_text(self):
        text, count = ae.chapters_metadata(sheet(), title="Woodtick")
        self.assertEqual(count, 2)
        self.assertTrue(text.startswith(";FFMETADATA1\ntitle=Woodtick\n"))
        self.assertIn("[CHAPTER]\nTIMEBASE=1/48000\nSTART=0\nEND=48000\ntitle=Start [authored]\n", text)
        self.assertIn("START=48000\nEND=96000\ntitle=Hook 1 [decoded] / Marker 0\\; a\\=b [decoded]\n", text)
        vorbis, count = ae.chapters_metadata(sheet(), style="vorbis")
        self.assertIn("CHAPTER000=00:00:00.000\nCHAPTER000NAME=Start [authored]\n", vorbis)
        self.assertIn("CHAPTER001=00:00:01.000\n", vorbis)
        self.assertEqual(ae.vorbis_time(48000 * 3725 + 24000, RATE), "01:02:05.500")

    def test_loop_note_only_for_mp3_with_a_real_loop(self):
        self.assertIn("will not loop seamlessly", ae.loop_note(sheet("decoded"), "mp3"))
        self.assertIsNone(ae.loop_note(sheet("decoded"), "flac"))
        self.assertIsNone(ae.loop_note(sheet("suggested"), "mp3"))
        self.assertIsNone(ae.loop_note(sheet(), "mp3"))

    def test_preferences(self):
        self.assertEqual(ae.load({})["format"], "wav")
        saved = ae.save({"other": 1}, dict(ae.defaults(), format="mp3", quality={"mp3": "320 kbps", "ogg": "99"}))
        self.assertEqual(saved["other"], 1)
        state = ae.load(saved)
        self.assertEqual((state["format"], state["quality"]["mp3"], state["quality"]["ogg"]), ("mp3", "320 kbps", "6"))
        self.assertEqual(ae.load({ae.PREFERENCE_KEY: "bad"}), ae.defaults())


class ExportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.wav = constant(self.root / "theme.wav", RATE, 2000)
        mc.write_sidecar(self.wav, mc.make_sheet(self.wav.name, RATE, RATE, [
            mc.make_cue("Marker 0", "marker", 24000, RATE, "ARCHIVE DECODED", "decoded")],
            [{"name": "loop", "start_frame": 0, "end_frame": RATE, "evidence": "x", "status": "decoded"}]))
        self.source = self.wav.read_bytes()
        self.entries = [(am.track_from_file(self.wav), self.wav)]

    def test_missing_ffmpeg_is_refused_with_the_mp4_message(self):
        with self.assertRaisesRegex(ValueError, "needs ffmpeg"):
            ae.export_mixed_audio(self.root / "a.mp3", self.entries, 0, 1000, "mp3", ffmpeg=None)
        with self.assertRaisesRegex(ValueError, "needs ffmpeg"):
            ae.export_mixed_audio(self.root / "a.mp3", self.entries, 0, 1000, "mp3", ffmpeg=self.root / "none.exe")
        self.assertFalse((self.root / "a.mp3").exists())

    def test_fake_ffmpeg_gets_the_command_and_a_sidecar_is_written(self):
        fake = self.root / "ffmpeg.exe"
        fake.write_bytes(b"")
        seen = {}

        def run(command, **kwargs):
            seen["command"] = command
            seen["metadata"] = Path(command[command.index("ffmetadata") + 2]).read_text(encoding="utf-8")
            Path(command[-1]).write_bytes(b"ID3 fake mp3")
            return types.SimpleNamespace(returncode=0, stderr=b"")

        result = ae.export_mixed_audio(self.root / "mix.mp3", self.entries, 0, 1000, "mp3", quality="192 kbps",
                                       ffmpeg=fake, run=run)
        self.assertEqual((self.root / "mix.mp3").read_bytes(), b"ID3 fake mp3")
        self.assertEqual(result["chapters"], 2)
        self.assertIn("will not loop seamlessly", result["message"])
        self.assertIn("title=theme: Marker 0 [decoded]", seen["metadata"])
        self.assertTrue(seen["command"][-1].endswith("mix.partial.mp3"))
        side = mc.read_sidecar(self.root / "mix.mp3")
        self.assertEqual((side["wav"], side["provenance"]["format"], side["provenance"]["quality"]),
                         ("mix.mp3", "mp3", "192 kbps"))
        self.assertEqual(self.wav.read_bytes(), self.source)
        self.assertFalse(list(self.root.glob("*.partial*")))
        with self.assertRaises(FileExistsError):
            ae.export_mixed_audio(self.root / "mix.mp3", self.entries, 0, 1000, "mp3", ffmpeg=fake, run=run)

    def test_failed_encode_leaves_nothing(self):
        fake = self.root / "ffmpeg.exe"
        fake.write_bytes(b"")
        run = lambda command, **kwargs: types.SimpleNamespace(returncode=1, stderr=b"Unknown encoder 'libmp3lame'")
        with self.assertRaisesRegex(ValueError, "Unknown encoder"):
            ae.export_mixed_audio(self.root / "mix.mp3", self.entries, 0, 1000, "mp3", ffmpeg=fake, run=run)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["ffmpeg.exe", "theme.wav", "theme.wav.cues.json"])

    def test_encode_file_without_a_sidecar_adds_no_chapters(self):
        fake = self.root / "ffmpeg.exe"
        fake.write_bytes(b"")
        bare = constant(self.root / "bare.wav", 4800, 5)
        seen = {}

        def run(command, **kwargs):
            seen["command"] = command
            Path(command[-1]).write_bytes(b"fLaC")
            return types.SimpleNamespace(returncode=0, stderr=b"")

        result = ae.encode_file(bare, self.root / "bare.flac", "flac", ffmpeg=fake, run=run)
        self.assertNotIn("ffmetadata", seen["command"])
        self.assertEqual((result["chapters"], result["sidecar"]), (0, None))
        with self.assertRaises(ValueError):
            ae.encode_file(bare, self.root / "bare.wav2", "wav", ffmpeg=fake, run=run)

    def test_wav_needs_no_ffmpeg(self):
        result = ae.export_mixed_audio(self.root / "mix.wav", self.entries, 0, 1000, "wav")
        self.assertEqual(len(mc.read_wav_cues(self.root / "mix.wav")["cues"]), 2)
        self.assertTrue(Path(result["sidecar"]).is_file())
        with self.assertRaises(ValueError):
            ae.export_mixed_audio(self.root / "b.wav", self.entries, 0, 1000, "wav", rate="44100")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
    def test_real_ffmpeg_encodes_each_format_with_chapters(self):
        for fmt, codec in (("flac", "flac"), ("ogg", "vorbis"), ("mp3", "mp3")):
            output = self.root / f"tone.{fmt}"
            ae.export_mixed_audio(output, self.entries, 0, 1000, fmt, ffmpeg=shutil.which("ffmpeg"))
            probe = subprocess.run([shutil.which("ffprobe"), "-v", "error", "-show_chapters", "-show_entries",
                                    "stream=codec_name,sample_rate,channels", "-of", "compact", str(output)],
                                   capture_output=True, text=True, check=True).stdout
            self.assertIn(f"codec_name={codec}|sample_rate=48000|channels=2", probe, fmt)
            self.assertIn("tag:title=theme: Marker 0 [decoded]", probe, fmt)
            self.assertTrue(mc.sidecar_path(output).is_file())
        self.assertEqual(self.wav.read_bytes(), self.source)


if __name__ == "__main__":
    unittest.main()
