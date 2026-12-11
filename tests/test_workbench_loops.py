from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from scummbucket.compiled_scene import CostumeSequence, Frame, PositionTrack, Scene, Sequence
from scummbucket.workbench_composition import circulation_route, seeded_route
from scummbucket.workbench_loops import (
    MODES, LoopRegion, animation_state, export_loop_gif, export_loop_png, inspect_loop, suggest_lengths,
)


class LoopTests(unittest.TestCase):
    def scene(self, motion=None, sequence=None, end_state=None, **kwargs):
        background = Image.new("RGBA", (12, 6), "black")
        red, blue = [Image.new("RGBA", (1, 1), colour) for colour in ("red", "blue")]
        sequence = sequence or Sequence((Frame(red, (0, 0), 20), Frame(blue, (0, 0), 40)), (20, 40))
        first = (0, sequence, (5, 3), 0, 100, 0, True, True, None, 0)
        states = (first, end_state) if end_state else (first,)
        return Scene(background, (0, 0), background.size, 300,
                     (("actor", tuple(state[0] for state in states), states),),
                     motion={"actor": motion} if motion else {}, **kwargs)

    def test_strict_loop_uses_boundary_state_not_last_sample(self):
        scene = self.scene(motion=PositionTrack((0, 40, 80), ((5, 3), (7, 3), (5, 3))))
        report = inspect_loop(scene, LoopRegion(0, 80), 25)
        self.assertTrue(report.allowed(MODES[0]))
        self.assertEqual(suggest_lengths(scene, LoopRegion(0, 80), 25)[0][0], 80)
        self.assertFalse(inspect_loop(scene, LoopRegion(0, 60)).allowed(MODES[1]))

    def test_gif_exports_only_the_inspected_half_open_period(self):
        scene = self.scene()
        name, times, (state,) = scene.entities[0]
        state = (*state[:6], True, *state[7:])
        scene = replace(scene, entities=((name, times, (state,)),))
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "loop.gif"
            result = export_loop_gif(scene, LoopRegion(20, 100), target, 50, MODES[0])
            self.assertEqual(result["duration_ms"], 80)
            with Image.open(target) as image:
                self.assertEqual(image.info["loop"], 0)
                self.assertEqual(image.convert("RGBA").getpixel((5, 3)), (0, 0, 255, 255))
                self.assertEqual(image.n_frames, 4)
            blocked = Path(temp) / "blocked.gif"
            with self.assertRaisesRegex(ValueError, "blocked"):
                export_loop_gif(scene, LoopRegion(20, 80), blocked, 50, MODES[0])
            self.assertFalse(blocked.exists())

    def test_equal_pixels_do_not_hide_animation_phase(self):
        pose = Image.new("RGBA", (1, 1), "red")
        seq = Sequence((Frame(pose, (0, 0), 20), Frame(pose, (0, 0), 40)), (20, 40))
        report = inspect_loop(self.scene(sequence=seq), LoopRegion(0, 20))
        self.assertIsNone(report.difference.getbbox(alpha_only=False))
        self.assertIn("phase", report.findings[1].detail)
        self.assertFalse(report.allowed(MODES[1]))

    def test_offscreen_reset_is_creative_and_visible_reset_is_rejected(self):
        region = LoopRegion(0, 80)
        for left, expected in ((-4, "Authored"), (2, "Incompatible")):
            path = circulation_route((5, 3), "walk", region, left, 18)
            track = PositionTrack(tuple(p.time for p in path), tuple(p.position for p in path),
                                  frozenset(p.time for p in path if p.jump))
            report = inspect_loop(self.scene(motion=track), region)
            self.assertEqual(report.findings[1].status, expected)
            self.assertEqual(report.allowed(MODES[1]), expected == "Authored")
            self.assertFalse(report.allowed(MODES[0]))

    def test_palette_needs_timing_evidence_and_camera_must_return(self):
        frames = tuple(bytes([n]) * 768 for n in (1, 2, 1, 2, 1))
        scene = self.scene(palette_times=(0, 20, 40, 60, 80), palette_frames=frames, palette_horizon_ms=100)
        self.assertTrue(inspect_loop(scene, LoopRegion(0, 80)).allowed(MODES[0]))
        unknown = self.scene(palette_times=(0, 20, 40), palette_frames=frames[:3], palette_horizon_ms=100)
        self.assertFalse(inspect_loop(unknown, LoopRegion(0, 80)).allowed(MODES[1]))
        moving = self.scene(camera_track=PositionTrack((0, 80), ((0, 0), (1, 0))))
        self.assertFalse(inspect_loop(moving, LoopRegion(0, 80)).allowed(MODES[0]))

    def test_recorded_palette_intro_can_be_excluded_from_strict_loop(self):
        palettes = tuple(bytes([n]) * 768 for n in (9, 1, 2, 1, 2, 1, 2))
        scene = self.scene(palette_times=(0, 10, 30, 50, 70, 90, 110),
                           palette_frames=palettes, palette_horizon_ms=120)
        self.assertTrue(inspect_loop(scene, LoopRegion(10, 50)).allowed(MODES[0]))
        self.assertFalse(inspect_loop(scene, LoopRegion(0, 40)).allowed(MODES[0]))

    def test_intro_and_repetition_are_half_open_and_deterministic(self):
        scene = self.scene()
        region = LoopRegion(40, 120)
        with tempfile.TemporaryDirectory() as temp:
            a, b = Path(temp) / "a", Path(temp) / "b"
            for output in (a, b):
                self.assertEqual(export_loop_png(scene, region, output, 25, 2, MODES[0]), 5)
            payload = json.loads((a / "loop.json").read_text())
            self.assertEqual([row["source_ms"] for row in payload["frames"]], ["0", "40", "80", "40", "80"])
            for path in a.iterdir():
                self.assertEqual(path.read_bytes(), (b / path.name).read_bytes())
            with self.assertRaises(ValueError):
                export_loop_png(scene, LoopRegion(0, 60), Path(temp) / "blocked", 25, 2, MODES[0])
            self.assertFalse((Path(temp) / "blocked").exists())

    def test_seeded_wander_is_reproducible_and_closes(self):
        args = ((5, 3), "walk", 0, 100, (2, 2, 9, 5), 4)
        path = seeded_route(*args, 11)
        self.assertEqual(path, seeded_route(*args, 11))
        self.assertNotEqual(path, seeded_route(*args, 12))
        self.assertEqual(path[0].position, path[-1].position)
        self.assertTrue(all(2 <= p.position[0] <= 9 and 2 <= p.position[1] <= 5 for p in path))


    def test_costume_cursor_slots_and_subtick_phase_detect_inherited_state(self):
        sequence = CostumeSequence(None, (((4, 7, 7), 1),), 90, 100, 255, bytes(768), False)
        state = (0, sequence, (0, 0), 0, 100, 0, False, True, None, 0)
        self.assertNotEqual(animation_state(state, 100), animation_state(state, 200))
        self.assertEqual(animation_state(state, 100), animation_state(state, 300))
        self.assertNotEqual(animation_state(state, 100), animation_state(state, 301))

    def test_visual_properties_at_end_cannot_mask_prior_animation_reset(self):
        image = Image.new("RGBA", (1, 1), "red")
        seq = Sequence((Frame(image, (0, 0), 20), Frame(image, (0, 0), 40)), (20, 40))
        terminal = (60, seq, (5, 3), 0, 100, 0, True, True, None, 0)
        result = inspect_loop(self.scene(sequence=seq, end_state=terminal), LoopRegion(0, 60))
        self.assertIn("explicit animation reset", result.findings[1].detail)
        self.assertFalse(result.allowed(MODES[1]))
