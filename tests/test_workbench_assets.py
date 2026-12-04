import tempfile
import unittest
from pathlib import Path

from scummbucket.asset_library import AssetId
from scummbucket.workbench_assets import Preferences, matches, media_options


class WorkbenchAssetTests(unittest.TestCase):
    def test_annotations_persist_by_game_and_edition(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "preferences.json"
            asset = AssetId("monkey", "dos-vga-floppy", "costume:1")
            other = AssetId("monkey2", "dos-vga", "costume:1")
            Preferences(path).annotate(asset, {"name": "My costume", "collections": ["Actors"]})
            reopened = Preferences(path)
            self.assertEqual(reopened.annotation(asset)["collections"], ["Actors"])
            self.assertEqual(reopened.annotation(other), {})
            reopened.annotate(other, {"favourite": True})
            self.assertEqual(Preferences(path).annotation(asset)["name"], "My costume")

    def test_asset_filter_uses_user_and_source_metadata(self):
        record = {
            "key": "costume:16", "kind": "costume", "metadata": {"id": 16},
            "semantics": {"classification": "character", "verification": "verified",
                          "display_name": "Largo", "tags": ["woodtick"]},
            "media": [{"role": "scene_costume_2_270", "path": "preview.zip"}],
        }
        annotation = {"name": "Lead", "favourite": True, "collections": ["Actors"]}
        self.assertTrue(matches(record, annotation, "Characters", "lead woodtick 270"))
        self.assertTrue(matches(record, annotation, "Favourites", "largo verified"))
        self.assertTrue(matches(record, annotation, "Collection · Actors", "animation 2", True))
        self.assertFalse(matches(record, annotation, "Rooms", "lead"))
        self.assertEqual(media_options(record)[0][1:], ("scene_costume_2_270", ".zip"))

    def test_room_preview_defaults_to_native_background(self):
        record = {"kind": "room", "media": [
            {"role": "scene_example", "path": "room.zip"},
            {"role": "room_thumbnail", "path": "thumbnail.png"},
            {"role": "room_layer", "path": "native.png"},
        ]}
        self.assertEqual([role for _, role, _ in media_options(record)], ["room_layer", "scene_example"])
