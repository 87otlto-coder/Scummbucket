"""Doom's game program, names and AdLib instruments, on made-up data."""

from array import array
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scummbucket import doom_exe, doom_names, doom_opl
from scummbucket.asset_semantics import CLASSIFICATIONS
from scummbucket.doom_animation import milliseconds
from scummbucket.doom_music import convert_mus
from scummbucket.doom_wad import WadError
from tests import doom_fixture as fx


class ProgramTests(unittest.TestCase):
    def test_tables_are_found_by_their_shape(self):
        program = doom_exe.read_program(fx.program(), "DOOM2.EXE")
        self.assertEqual((program.states[1].sprite, program.states[1].tics, program.states[7].bright), ("TROO", 10, True))
        self.assertEqual((program.things[0].number, program.things[0].see), (3001, 3))
        self.assertEqual(len(program.weapons), 8)
        self.assertEqual(program.cycles, (doom_exe.Cycle(False, "NUKAGE1", "NUKAGE3", 8), doom_exe.Cycle(True, "FALL1", "FALL9", 8)))
        shifted = doom_exe.read_program(fx.program()[:64] + b"\xff" * 12 + fx.program()[64:], "other version")
        self.assertEqual(shifted[:4], program[:4])

    def test_actions_keep_order_time_and_loops(self):
        found = doom_exe.actions(doom_exe.read_program(fx.program(), "x"))
        text = {action.name: ("".join(f"{chr(65 + step.frame)}{step.tics or ''}" for step in action.steps), action.loop) for action in found["TROO"]}
        self.assertEqual(text, {"Stand": ("A10B10", True), "Walk": ("A3A3B4", True), "Attack": ("E8D6", False),
                                "Death": ("I5J", False), "Other sequence 1": ("C7D7", False)})
        self.assertEqual([(action.name, action.loop) for action in found["LAMP"]], [("Idle", True)])
        self.assertEqual([action.name for action in found["PUNG"]], ["Fire"])

    def test_a_start_before_a_cycle_belongs_to_no_other_action(self):
        # The walk begins with a pause of its own; the attack then returns to the cycle, not to the pause.
        def states(rows):
            rows[3], rows[5], rows[7] = (0, 0, 20, 4), (0, 1, 4, 4), (0, 3, 6, 4)
            return rows

        found = {action.name: action for action in doom_exe.actions(doom_exe.read_program(fx.program(states=states), "x"))["TROO"]}
        self.assertEqual([step.tics for step in found["Walk"].steps], [3, 4])
        self.assertTrue(found["Walk"].loop)
        self.assertEqual(len(found["Attack"].steps), 2)

    def test_what_is_not_doom_is_refused(self):
        for data, reason in ((b"PK", "not a DOS program"), (b"MZ" + b"\0" * 9000, "sprite names")):
            with self.assertRaisesRegex(WadError, reason):
                doom_exe.read_program(data, "x.exe")
        names = fx.program()[fx.program().index(b"TROO\0"):]
        with self.assertRaisesRegex(WadError, "no Doom animation table"):
            doom_exe.read_program(b"MZ" + names, "x.exe")
        with self.assertRaisesRegex(WadError, "no Doom object table"):
            doom_exe.read_program(fx.program(things=False), "x.exe")

    def test_the_program_is_found_beside_the_wad(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "DOOM2.WAD").write_bytes(b"IWAD")
            self.assertIsNone(doom_exe.find_program(folder, "doom2"))
            (folder / "Doom2.exe").write_bytes(b"MZ1")
            self.assertEqual(doom_exe.find_program(folder / "DOOM2.WAD", "doom2")[0], b"MZ1")
            self.assertEqual(doom_exe.find_program(folder, "doom2")[0], b"MZ1")
            self.assertIsNone(doom_exe.find_program(folder, "doom"))
            with ZipFile(folder / "both.zip", "w") as package:
                package.writestr("base/DOOM2.WAD", b"IWAD")
                package.writestr("base/DOOM2.EXE", b"MZ2")
                package.writestr("other/DOOM2.EXE", b"MZ3")
            data, label = doom_exe.find_program(folder / "both.zip", "doom2")
            self.assertEqual((data, label.endswith("both.zip!base/DOOM2.EXE")), (b"MZ2", True))

    def test_rounding_does_not_add_up(self):
        self.assertEqual(sum(milliseconds([1] * 35)), 1000)


class NameTests(unittest.TestCase):
    def test_names_types_and_groups(self):
        for kind, code, expected in (
                ("sprite", "POSS", ("Zombieman", "creature", "Monsters")), ("sprite", "SHOT", ("Shotgun (pickup)", "prop", "Weapons to pick up")),
                ("sound", "DSSGTDTH", ("Demon, death", "sound_effect", None)), ("sound", "DSVIPAIN", ("Arch-vile, pain", "sound_effect", None)),
                ("picture", "STFST21", ("Face, looking ahead, 40 to 59 % health", "interface_picture", "Status bar")),
                ("picture", "STCFN065", ("Small red letter A", "interface_picture", "Small red letters")),
                ("picture", "WILV12", ("Level name, E2M3", "interface_picture", "Between levels")),
                ("flat", "NUKAGE2", ("Nukage (toxic liquid)", "environmental_effect", "Moving floors")),
                ("texture", "SW1BRN1", ("Switch, not pressed", "interactive_scenery", "Switches")),
                ("texture", "STONE2", ("Stone or metal wall", "surface_texture", "Stone, brick, wood and flesh walls")),
                ("room", "TITLEPIC", ("Title screen", None, "Full screens"))):
            self.assertEqual(tuple(doom_names.label("doom2", kind, code)), expected, code)
        self.assertEqual(doom_names.label("doom", "music", "D_E1M1").name, "E1M1 Hangar")

    def test_unknown_codes_get_no_invented_name(self):
        for kind, code in (("sprite", "QQQQ"), ("sound", "DSQQQ"), ("music", "D_QQQ"), ("picture", "QQQ"), ("texture", "QQQ"), ("patch", "WALL"),
                           ("room", "QQQ"), ("flat", "QQQ")):
            self.assertIsNone(doom_names.label("doom2", kind, code), code)
        self.assertIsNone(doom_names.label("freedoom2", "music", "D_RUNNIN"))       # its songs are other songs

    def test_every_type_is_a_known_word(self):
        self.assertEqual(len(doom_names.SPRITES), 138)
        self.assertLessEqual({row.classification for row in doom_names.SPRITES.values()}, CLASSIFICATIONS)


def crossings(samples):
    return sum(before < 0 <= after for before, after in zip(samples, samples[1:]))


class AdlibTests(unittest.TestCase):
    def song(self, *score):
        return convert_mus(fx.mus(score)).midi

    def test_one_second_of_a_plain_tone(self):
        # Volume 127, note 69 (A) for 140 ticks. The made-up instrument multiplies by one, and the library writes an octave up.
        midi = self.song(0x40, 0, 0, 0x90, 0x80 | 69, 127, 0x81, 0x0C, 0x00, 69, 0x60)
        samples = doom_opl.render(midi, fx.bank())
        second = samples[:doom_opl.RATE]
        self.assertAlmostEqual(crossings(second), 880, delta=2)
        # Channel volume 100 of 127 leaves 6 steps of 0.75 dB on the carrier: 4084 x 10^(-4.5 / 20).
        self.assertAlmostEqual(max(second), 2433, delta=10)
        self.assertLessEqual(max(map(abs, samples)), 4085)
        self.assertLess(len(samples), doom_opl.RATE * 1.2)      # a fast release, so no long tail

    def test_volume_makes_it_quieter(self):
        loud, quiet = (max(doom_opl.render(self.song(0x40, 0, 0, 0x90, 0x80 | 69, volume, 70, 0x00, 69, 0x60), fx.bank())) for volume in (127, 30))
        self.assertLess(quiet, loud / 2)
        curve = [doom_opl.loudness(value) for value in range(128)]
        self.assertEqual((curve, curve[0], curve[127]), (sorted(curve), 0, 127))

    def test_only_nine_notes_sound_at_once(self):
        notes = [byte for note in range(60, 72) for byte in (0x10, 0x80 | note, 100)]
        rows, _ = doom_opl.sequence(self.song(0x40, 0, 0, *notes, 0x90, 80, 70, 0x60), doom_opl.decode_instruments(fx.bank()))
        self.assertEqual(len(rows), 13)
        sounding = sum(1 for row in rows if row.off > 0)
        self.assertLessEqual(sounding, 9)

    def test_a_drum_uses_its_own_instrument_and_other_keys_are_silent(self):
        instruments = doom_opl.decode_instruments(fx.bank())
        rows, _ = doom_opl.sequence(self.song(0x1F, 0x80 | 36, 100, 0x9F, 0x80 | 20, 100, 70, 0x60), instruments)
        self.assertEqual([row.instrument.name for row in rows], ["Tone 129"])

    def test_a_song_without_notes_and_a_damaged_bank(self):
        self.assertEqual(max(doom_opl.render(self.song(0x60), fx.bank()), default=0), 0)
        self.assertIsInstance(doom_opl.render(self.song(0x60), fx.bank()), array)
        for data in (b"", b"#OPL_II#" + b"\0" * 100):
            with self.assertRaises(WadError):
                doom_opl.decode_instruments(data)


if __name__ == "__main__":
    unittest.main()
