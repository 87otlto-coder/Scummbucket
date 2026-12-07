import unittest
from unittest import mock

from scummbucket import scene_media


def spec(component, sequences):
    return {"source": {"archive": ["game"], "room_id": 32, "room_sha256": "r" * 64,
                       "room_configuration": {"physical_room": 32, "room_sha256": "r" * 64,
                                              "components": [component]}},
            "sequences": sequences}


def catalogue(object_metadata):
    return {"sources": ["game"], "assets": [
        {"key": "room:32", "metadata": {"source_sha256": "r" * 64}},
        {"key": "object:32:333", "metadata": object_metadata}]}


class ConfigurationProvenanceTests(unittest.TestCase):
    def check(self, scene, cat):
        with mock.patch.object(scene_media, "validate_catalogue"):
            return scene_media.scene_catalogue_keys(scene, cat)

    def test_v5_objects_match_the_decoded_state_chunk(self):
        states = {"states": [{"tag": "IM01", "status": "decoded", "source_offset": 1200}]}
        sequence = {"object-333-IM01": {"provenance": {"state_tag": "IM01", "source_offset": 1200}}}
        component = {"object": 333, "image": "IM01", "sha256": "obim"}
        self.assertEqual(self.check(spec(component, sequence), catalogue(states)), ["room:32"])
        moved = {"object-333-IM01": {"provenance": {"state_tag": "IM01", "source_offset": 1300}}}
        with self.assertRaisesRegex(ValueError, "object provenance differs for object:32:333"):
            self.check(spec(component, moved), catalogue(states))
        with self.assertRaisesRegex(ValueError, "object provenance differs"):
            self.check(spec(dict(component, image="IM02"), sequence), catalogue(states))

    def test_v4_objects_still_compare_the_image_fingerprint(self):
        source = {"source": {"sha256": "a" * 64}}
        self.assertEqual(self.check(spec({"object": 333, "image": "IM01", "sha256": "a" * 64}, {}),
                                    catalogue(source)), ["room:32"])
        with self.assertRaisesRegex(ValueError, "object provenance differs"):
            self.check(spec({"object": 333, "image": "IM01", "sha256": "b" * 64}, {}), catalogue(source))


if __name__ == "__main__":
    unittest.main()
