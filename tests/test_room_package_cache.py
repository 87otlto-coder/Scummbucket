import json
import tempfile
from hashlib import sha256
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from scummbucket import workbench_palette
from scummbucket.workbench_palette import archive_room_package, compiler_digest


class RoomPackageCacheTests(unittest.TestCase):
    def test_code_digest_names_the_package_and_older_builds_are_dropped(self):
        digest = compiler_digest()
        self.assertRegex(digest, r"^[0-9a-f]{16}$")
        self.assertEqual(digest, compiler_digest())
        library = SimpleNamespace(archive_sources=lambda *a: [], catalogue_digest=lambda *a: "cat",
                                  open_scene_package=lambda *a: (room, "scene"))
        room = SimpleNamespace(game="monkey", edition="dos-vga-floppy")
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(workbench_palette, "checked_archive", return_value=SimpleNamespace(sources=[])), \
                mock.patch.object(workbench_palette, "source_fingerprints", return_value=[]):
            cache = Path(folder)
            recipe = {"room": 31}
            recipe_digest = sha256(json.dumps(recipe, sort_keys=True).encode()).hexdigest()
            stale = [cache / f"probe-0000000000000000-cat-{recipe_digest}.zip", cache / f"probe-cat-{recipe_digest}.zip"]
            target = cache / f"probe-{digest}-cat-{recipe_digest}.zip"
            for path in [*stale, target]:
                path.write_bytes(b"zip")
            scene, path = archive_room_package(library, room, "c", "s", cache, recipe,
                                               validate=lambda scene: None, label="probe")
            self.assertEqual((scene, path), ("scene", target))
            self.assertFalse(any(path.exists() for path in stale))


if __name__ == "__main__":
    unittest.main()
