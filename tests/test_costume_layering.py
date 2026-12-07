from types import SimpleNamespace
import unittest

from scummbucket.costume_batch import engine_base_layers
from scummbucket.workbench_assets import animation_labels, default_option, has_engine_actor_frames


def fake_costume(filled):
    """Animation table with 6 animations x 4 facings; `filled` holds (animation, slot) pairs."""
    table = bytearray(34 + 2 * 24)
    for animation, slot in filled:
        index = 34 + 2 * (4 * animation + slot)
        table[index:index + 2] = b"\x01\x00"
    return SimpleNamespace(table_start=0, data=bytes(table), max_animation_slot=23)


def costume_record(*roles):
    return {"kind": "costume", "key": "costume:99", "metadata": {"sha256": "0" * 64}, "semantics": {},
            "media": [{"role": role, "path": f"{role}.zip", "sha256": "0" * 64} for role in roles]}


class EngineLayerTests(unittest.TestCase):
    def test_walk_and_talk_layer_over_init_then_stand(self):
        costume = fake_costume({(1, 1), (3, 1), (4, 1)})
        self.assertEqual(engine_base_layers(costume, 4, 90),
                         [{"animation": 1, "ticks": 0}, {"animation": 3, "ticks": 0}])

    def test_stand_layers_over_init_and_init_stands_alone(self):
        costume = fake_costume({(1, 2), (3, 2)})
        self.assertEqual(engine_base_layers(costume, 3, 180), [{"animation": 1, "ticks": 0}])
        self.assertEqual(engine_base_layers(costume, 1, 180), [])

    def test_empty_or_missing_base_frames_are_skipped(self):
        costume = fake_costume({(3, 3)})
        self.assertEqual(engine_base_layers(costume, 2, 0), [{"animation": 3, "ticks": 0}])
        self.assertEqual(engine_base_layers(fake_costume(set()), 2, 0), [])


class DefaultViewTests(unittest.TestCase):
    def options(self, *roles):
        return [(role, role, ".zip") for role in roles]

    def test_opens_on_walk_before_init(self):
        options = self.options("scene_costume_1_90", "scene_costume_2_180", "scene_costume_2_90",
                               "scene_costume_4_180")
        self.assertEqual(default_option(options), 2)

    def test_traced_initialization_still_wins(self):
        options = self.options("scene_costume_2_90", "scene_costume_4_180_initialized")
        self.assertEqual(default_option(options), 1)

    def test_falls_back_to_talk_then_first(self):
        self.assertEqual(default_option(self.options("scene_costume_1_0", "scene_costume_4_180")), 1)
        self.assertEqual(default_option(self.options("scene_costume_6_0", "scene_costume_7_0")), 0)
        self.assertEqual(default_option([]), 0)

    def test_costumes_with_walk_and_talk_get_engine_default_labels(self):
        record = costume_record("scene_costume_2_90", "scene_costume_4_180")
        self.assertTrue(has_engine_actor_frames(record))
        labels = animation_labels(record)
        self.assertEqual(labels["2"]["type"], "Walking")
        self.assertEqual(labels["4"]["status"], "engine-default candidate")
        self.assertEqual(animation_labels(costume_record("scene_costume_2_90")), {})


if __name__ == "__main__":
    unittest.main()
