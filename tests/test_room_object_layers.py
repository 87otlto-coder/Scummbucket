"""Create's "add room objects": the room's own copy of an object is hidden only when a layer replaces it.

Regression test for commit 7b4e90e (feat/create-layer-groups): objects skipped for lacking a packaged
image used to have the room's copy hidden too, leaving holes in the picture.
"""

from types import SimpleNamespace
import unittest

from PIL import Image

from scummbucket.compiled_scene import Scene
from scummbucket.workbench_composition import Composition, HIDDEN_ROLE

try:
    from scummbucket.workbench_editor import SceneEditor
except ImportError as exc:  # tkinter missing on this Python
    SceneEditor, IMPORT_ERROR = None, exc


class FakeBinding:
    digest = "library"

    def __init__(self, roles):
        self.roles = roles  # asset key -> roles it has

    def has_role(self, asset, role):
        return role in self.roles.get(asset.key, ()) or role == HIDDEN_ROLE and asset.key in self.roles


def editor(roles):
    background = Image.new("RGBA", (64, 32))
    model = Composition(SimpleNamespace(game="monkey", edition="dos-vga-floppy", key="room:28"),
                        Scene(background, (0, 0), (64, 32), 1000, ()), 1000)
    fake = SimpleNamespace(model=model, sources={"library": FakeBinding(roles)}, library_digest="library",
                           serial=0)
    fake.update_model = lambda new, *_: setattr(fake, "model", new)
    return fake


def configuration(*objects):
    return {"physical_room": 28, "components": [
        {"object": number, "image": "IM01", "position": [8 * index, 0], "label": f"object {number}"}
        for index, number in enumerate(objects)]}


@unittest.skipIf(SceneEditor is None, "tkinter is not available")
class RoomObjectLayerTests(unittest.TestCase):
    def test_skipped_objects_keep_the_rooms_own_copy(self):
        fake = editor({"object:28:362": ("im01",), "object:28:363": ("im01",)})
        room = SimpleNamespace(game="monkey", edition="dos-vga-floppy")
        added, skipped = SceneEditor.add_room_objects(fake, room, configuration(362, 363, 364))
        self.assertEqual((added, skipped), (2, 1))
        hidden = fake.model.hidden_room_components
        self.assertEqual(hidden, frozenset({"room-object-362", "room-object-363"}))
        self.assertNotIn("room-object-364", hidden)  # no layer replaces it, so it stays in the room
        self.assertEqual(len(fake.model.layers), 2)


if __name__ == "__main__":
    unittest.main()
