import unittest

from PIL import Image
from scummbucket.compiled_scene import CostumeSequence, Frame, Scene
from scummbucket.workbench_assets import natural_key
from scummbucket.workbench_playback import MODES, Playback, costume_audit, costume_playback


class WorkbenchPlaybackTests(unittest.TestCase):
    def test_intro_and_repeat_modes(self):
        timing = Playback("repeating", 500, 100, 200, 300)
        self.assertEqual(timing.advance(525, MODES[0]), (225, True))
        self.assertEqual(timing.advance(525, MODES[1]), (25, True))
        self.assertEqual(timing.advance(525, MODES[2]), (225, True))
        self.assertEqual(timing.advance(525, MODES[3]), (499, False))

    def test_natural_nested_sort(self):
        keys = ["object:10:1", "object:2:11", "object:2:9", "room:70", "room:7"]
        self.assertEqual(sorted(keys, key=natural_key),
                         ["object:2:9", "object:2:11", "object:10:1", "room:7", "room:70"])
        self.assertLess(natural_key("Animation 2 Â· Facing 90"), natural_key("Animation 2 Â· Facing 180"))


    def test_pose_and_one_shot_are_based_on_rendered_ticks(self):
        class SyntheticCostume(CostumeSequence):
            def sample(self, elapsed, palette, size, screen):
                tick = min(2, int(elapsed // self.tick_ms))
                colour = ("red","blue","blue")[tick] if self.facing else "red"
                return Frame(Image.new("RGBA",(1,1),colour),(0,0),0)

        for facing, expected in ((0,"Static pose"),(90,"One-shot")):
            sequence=SyntheticCostume(None,(((1,2,2),2),),facing,100,255,bytes(768),False)
            state=(0,sequence,(0,0),0,100,0,False,True,None,0)
            scene=Scene(Image.new("RGBA",(1,1)),(0,0),(1,1),6000,(("actor",(0,),(state,)),))
            result,timing=costume_playback(scene)
            self.assertTrue(timing.label.startswith(expected))
            if facing:
                self.assertEqual(timing.duration,200)
                again,playing=timing.advance(200,MODES[1])
                self.assertTrue(playing)
                self.assertEqual(result.frame_at(again).getpixel((0,0)),(255,0,0,255))

    def test_visible_loop_can_be_shorter_than_cursor_period(self):
        class DuplicateCels(CostumeSequence):
            def sample(self, elapsed, palette, size, screen):
                colour = ("red", "blue")[int(elapsed // self.tick_ms) % 2]
                return Frame(Image.new("RGBA", (1, 1), colour), (0, 0), 0)

        sequence = DuplicateCels(None, (((1, 2, 3, 4, 5, 6), 0),),
                                 0, 100, 255, bytes(768), False)
        state = (0, sequence, (0, 0), 0, 100, 0, False, True, None, 0)
        scene = Scene(Image.new("RGBA", (1, 1)), (0, 0), (1, 1), 6000,
                      (("actor", (0,), (state,)),))
        audit = costume_audit(scene)
        self.assertEqual((audit["period_ticks"], audit["visual_period_ticks"]), (6, 2))
        _, timing = costume_playback(scene)
        self.assertEqual((timing.duration, timing.period), (200, 200))
        self.assertEqual(timing.advance(325, MODES[0]), (125, True))

    def test_long_composite_is_sampled_and_never_certified_static(self):
        class LongCostume(CostumeSequence):
            def sample(self, elapsed, palette, size, screen):
                colour = "blue" if elapsed >= 14000 else "red"
                return Frame(Image.new("RGBA", (1, 1), colour), (0, 0), 0)

        sequence = LongCostume(None, (((1,) * 23, 0), ((2,) * 29, 0)),
                               0, 100, 255, bytes(768), False)
        state = (0, sequence, (0, 0), 0, 100, 0, False, True, None, 0)
        scene = Scene(Image.new("RGBA", (1, 1)), (0, 0), (1, 1), 6000,
                      (("actor", (0,), (state,)),))
        audit = costume_audit(scene)
        self.assertEqual((audit["kind"], audit["total_ticks"], audit["sampled_ticks"],
                          audit["unique_visible_poses"]), ("bounded", 667, 384, 2))
        result, timing = costume_playback(scene)
        self.assertEqual(result.duration_ms, 66700)
        self.assertEqual(timing.advance(6000, MODES[0]), (6000, True))
        self.assertEqual(timing.advance(66800, MODES[0]), (100, True))

    def test_mi1_initialization_requires_the_verified_resource_and_donor(self):
        from scummbucket.workbench_assets import media_options
        from scummbucket.workbench_costume_state import recovery_options

        record = {
            "kind": "costume", "key": "costume:1",
            "metadata": {"sha256": "845ee38d9d396673dcbd5dc95343ced8046d3e7d12e63c85a99c6586eca9dd69"},
            "media": [{"role": "scene_costume_1_180", "path": "initializer.zip"},
                      {"role": "scene_costume_4_180", "path": "cold.zip"}],
        }
        role = "scene_costume_4_180_initialized"
        recipe = recovery_options(record)[role]
        self.assertEqual((recipe.donor_role, recipe.steps), ("scene_costume_1_180", ((1, 0),)))
        self.assertIn(role, [item[1] for item in media_options(record)])
        self.assertEqual(recovery_options(dict(record, metadata={"sha256": "other"})), {})
        self.assertEqual(recovery_options(dict(record, media=record["media"][1:])), {})

    def test_character_defaults_are_candidates_only_for_existing_directions(self):
        from scummbucket.workbench_assets import media_options

        record = {"kind": "costume", "key": "costume:143", "metadata": {"sha256": "unseen"},
                  "semantics": {"classification": "character", "tags": []},
                  "media": [{"role": "scene_costume_4_90", "path": "talk.zip"}]}
        labels = [label for label, _, _ in media_options(record)]
        self.assertEqual(len(labels), 1)
        self.assertIn("Talking", labels[0])
        self.assertIn("engine-default candidate", labels[0])
        record["semantics"]["tags"] = ["compound or partial review"]
        self.assertNotIn("Talking", media_options(record)[0][0])

    def test_evidence_is_scoped_and_user_labels_take_precedence(self):
        from scummbucket.workbench_assets import ACTOR_DEFAULT_COSTUMES, animation_labels

        record = {"metadata": {"sha256": next(iter(ACTOR_DEFAULT_COSTUMES))}}
        self.assertEqual(animation_labels(record)["2"]["status"], "suggested")
        self.assertEqual(animation_labels({}), {})
        annotation = {"animations": {"2": {"type": "Other", "status": "user-confirmed"}}}
        self.assertEqual(animation_labels(record, annotation)["2"]["type"], "Other")
