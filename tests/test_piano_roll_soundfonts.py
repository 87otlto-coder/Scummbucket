import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from scummbucket import piano_roll, soundfonts


def vlq(value):
    out = [value & 0x7F]
    value >>= 7
    while value:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    return bytes(reversed(out))


def smf(events, division=480, tempo=500000, fmt=0):
    track = b"\x00\xff\x51\x03" + tempo.to_bytes(3, "big")
    last = 0
    for tick, data in events:
        track += vlq(tick - last) + data
        last = tick
    track += b"\x00\xff\x2f\x00"
    return (b"MThd" + (6).to_bytes(4, "big") + fmt.to_bytes(2, "big") + (1).to_bytes(2, "big")
            + division.to_bytes(2, "big") + b"MTrk" + len(track).to_bytes(4, "big") + track)


class PianoRollTests(unittest.TestCase):
    def test_notes_have_lengths_and_channels(self):
        data = smf([(0, b"\x90\x3c\x64"), (480, b"\x80\x3c\x00"), (480, b"\x91\x40\x50"), (960, b"\x91\x40\x00")])
        roll = piano_roll.parse(data)
        self.assertEqual([(n.channel, n.pitch) for n in roll.notes], [(0, 60), (1, 64)])
        self.assertAlmostEqual(roll.notes[0].end, 0.5)  # 480 ticks at 120 bpm
        self.assertAlmostEqual(roll.notes[1].start, 0.5)
        self.assertAlmostEqual(roll.duration, 1.0)
        self.assertEqual(roll.channels, [0, 1])

    def test_tempo_change_and_running_status(self):
        tempo_change = b"\xff\x51\x03" + (1000000).to_bytes(3, "big")
        data = smf([(0, b"\x90\x3c\x64"), (480, tempo_change), (480, b"\x3c\x00"), (960, b"\x3e\x40"),
                    (1440, b"\x3e\x00")])
        roll = piano_roll.parse(data)
        self.assertAlmostEqual(roll.notes[0].end, 0.5)
        self.assertAlmostEqual(roll.notes[1].start, 0.5 + 1.0)  # slower tempo after tick 480

    def test_unterminated_note_is_closed_and_junk_is_rejected(self):
        roll = piano_roll.parse(smf([(0, b"\x90\x3c\x64"), (480, b"\x90\x40\x64")]))
        self.assertEqual(len(roll.notes), 2)
        self.assertGreaterEqual(roll.notes[0].end, roll.notes[0].start)
        with self.assertRaises(ValueError):
            piano_roll.parse(b"not midi at all")
        with self.assertRaises(ValueError):
            piano_roll.parse(smf([(0, b"\x90\x3c\x64")])[:-6])

    def test_pitch_range_has_margin(self):
        roll = piano_roll.parse(smf([(0, b"\x90\x3c\x64"), (10, b"\x80\x3c\x00")]))
        low, high = roll.pitch_range()
        self.assertLess(low, 60)
        self.assertGreater(high, 60)
        self.assertEqual(piano_roll.Roll((), 0).pitch_range(), (48, 84))


def preferences(data=None):
    return SimpleNamespace(data=data or {})


class SoundfontTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.font = self.folder / "Gold.sf2"
        self.font.write_bytes(b"RIFF" + (4).to_bytes(4, "little") + b"sfbk")
        self.exe = self.folder / "fluidsynth.exe"
        self.exe.write_bytes(b"x")

    def test_only_real_soundfonts_register(self):
        bad = self.folder / "bad.sf2"
        bad.write_bytes(b"RIFF\0\0\0\0WAVE")
        with self.assertRaises(ValueError):
            soundfonts.add_font({}, bad)
        with self.assertRaises(ValueError):
            soundfonts.add_font({}, self.folder / "missing.sf2")
        data = soundfonts.add_font({}, self.font)
        self.assertEqual(soundfonts.registered(preferences(data))[0]["name"], "Gold")
        self.assertEqual(len(soundfonts.registered(preferences(soundfonts.add_font(data, self.font)))), 1)

    def test_remove_and_missing_files_drop_out(self):
        data = soundfonts.add_font({}, self.font)
        identifier = soundfonts.registered(preferences(data))[0]["id"]
        self.assertEqual(soundfonts.registered(preferences(soundfonts.remove_font(data, identifier))), [])
        self.font.unlink()
        self.assertEqual(soundfonts.registered(preferences(data)), [])

    def test_options_need_a_renderer_and_a_font(self):
        data = soundfonts.add_font({}, self.font)
        rows = [{"tag": "ADL"}, {"tag": "SPK"}]
        if soundfonts.find_renderer(preferences(dict(data))) is None:  # no FluidSynth on PATH here
            self.assertEqual(soundfonts.options(preferences(dict(data)), rows), [])
        data[soundfonts.RENDERER_KEY] = str(self.exe)
        options = soundfonts.options(preferences(data), rows)
        self.assertEqual([label for label, _, _ in options],
                         ["Soundfont · Gold · AdLib notes", "Soundfont · Gold · PC speaker notes"])
        self.assertTrue(all(soundfonts.handles(role) and suffix == ".wav" for _, role, suffix in options))
        self.assertFalse(soundfonts.handles("music_midi_ADL"))

    def test_render_runs_the_command_and_checks_the_result(self):
        calls = []

        def good(args, **kwargs):
            calls.append(args)
            Path(args[args.index("-F") + 1]).write_bytes(b"RIFF" + b"\0" * 80)
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        output = soundfonts.render(self.exe, self.font, "song.mid", self.folder / "out" / "a.wav", run=good)
        self.assertTrue(output.is_file())
        self.assertFalse(output.with_suffix(".partial.wav").exists())
        self.assertEqual(calls[0][0], str(self.exe))
        self.assertEqual(calls[0][-2:], [str(self.font), "song.mid"])

        def bad(args, **kwargs):
            return SimpleNamespace(returncode=1, stdout="", stderr="fluidsynth: error\nbank not found")

        with self.assertRaisesRegex(ValueError, "bank not found"):
            soundfonts.render(self.exe, self.font, "song.mid", self.folder / "b.wav", run=bad)
        self.assertFalse((self.folder / "b.wav").exists())

    def test_prepare_renders_once_and_caches(self):
        midi_dir = self.folder / "labels" / "midi"
        midi_dir.mkdir(parents=True)
        (midi_dir / "s.mid").write_bytes(smf([(0, b"\x90\x3c\x64"), (10, b"\x80\x3c\x00")]))
        music = SimpleNamespace(entry=lambda asset: (self.folder / "labels", {}, {"midi": [{"tag": "ADL", "file": "s.mid"}]}))
        data = dict(soundfonts.add_font({}, self.font), **{soundfonts.RENDERER_KEY: str(self.exe)})
        role = f"music_sf_{soundfonts.registered(preferences(data))[0]['id']}_ADL"
        asset = SimpleNamespace(key="sound:1")
        runs = []
        original = soundfonts.render
        soundfonts.render = lambda renderer, font, midi, output, **kw: (
            runs.append(output), Path(output).parent.mkdir(parents=True, exist_ok=True),
            Path(output).write_bytes(b"RIFF" + b"\0" * 80))
        self.addCleanup(setattr, soundfonts, "render", original)
        first, _ = soundfonts.prepare(preferences(data), music, asset, role, self.folder / "cache")
        second, _ = soundfonts.prepare(preferences(data), music, asset, role, self.folder / "cache")
        self.assertEqual(first, second)
        self.assertEqual(len(runs), 1)
        with self.assertRaisesRegex(ValueError, "no longer registered"):
            soundfonts.prepare(preferences({}), music, asset, role, self.folder / "cache")


if __name__ == "__main__":
    unittest.main()


class FakeCanvas:
    def __init__(self):
        self.items, self.moved = [], None

    def delete(self, tag):
        self.items = [item for item in self.items if tag not in item[2]]

    def _add(self, kind, args, kw):
        tags = kw.get("tags", ())
        self.items.append((kind, args, (tags,) if isinstance(tags, str) else tuple(tags)))

    def create_rectangle(self, *args, **kw): self._add("rect", args, kw)
    def create_line(self, *args, **kw): self._add("line", args, kw)
    def create_text(self, *args, **kw): self._add("text", args, kw)
    def coords(self, tag, *values): self.moved = (tag, values)


class RollViewTests(unittest.TestCase):
    def test_tags_follow_the_hardware(self):
        from scummbucket import workbench_roll as view

        self.assertEqual(view.tag_for("music_midi_ADL"), "ADL")
        self.assertEqual(view.tag_for("music_sf_0123abcd_SPK"), "SPK")
        self.assertEqual(view.tag_for("audio_mt32_97c09b87"), "ROL")
        self.assertEqual(view.tag_for("audio_pcspk"), "SPK")
        self.assertIsNone(view.tag_for("image"))

    def test_draw_places_notes_and_a_playhead(self):
        from scummbucket import workbench_roll as view

        roll = piano_roll.parse(smf([(0, b"\x90\x3c\x64"), (480, b"\x80\x3c\x00")]))
        canvas = FakeCanvas()
        geometry = view.draw(canvas, roll, 800, 400, [(0.0, 1.0)])
        self.assertIsNotNone(geometry)
        self.assertTrue(any(item[0] == "line" and "roll-head" in item[2] for item in canvas.items))
        view.move_playhead(canvas, geometry, 0.25)
        self.assertEqual(canvas.moved[0], "roll-head")
        self.assertGreater(canvas.moved[1][0], geometry["left"])
        self.assertIsNone(view.draw(FakeCanvas(), roll, 50, 50))
        view.draw(canvas, roll, 800, 400)  # redraw replaces, not stacks
        self.assertEqual(sum(1 for item in canvas.items if "roll-head" in item[2]), 1)
