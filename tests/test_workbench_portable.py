from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from PIL import Image

from scummbucket.asset_catalogue import SCHEMA
from scummbucket.asset_library import AssetLibrary


class PortableWorkbenchTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.path = self.root / "catalogue.json"
        self.member = {"label": "original.dat", "size": 9, "sha256": "a" * 64}
        self.document = {"schema": SCHEMA, "game": "test", "edition": "dos",
                         "sources": [self.member], "assets": [
                             {"kind": "room", "key": "room:1", "references": [],
                              "metadata": {"id": 1, "source_sha256": "b" * 64}}]}
        self.path.write_text(json.dumps(self.document), encoding="utf-8")

    def package(self, *, source=None, image_hash=None):
        png = BytesIO()
        Image.new("RGBA", (2, 2), "blue").save(png, format="PNG")
        payload = png.getvalue()
        path = self.root / "scene.zip"
        spec = {"version": 1, "duration_ms": 100, "sequences": {}, "entities": [],
                "source": {"archive": [source or dict(self.member, label="relocated.dat")],
                           "room_id": 1, "room_sha256": "b" * 64},
                "background": {"path": "room.png", "sha256": image_hash or sha256(payload).hexdigest()}}
        with ZipFile(path, "w") as archive:
            archive.writestr("scene.json", json.dumps(spec))
            archive.writestr("room.png", payload)
        return path

    def test_scene_import_validates_archive_provenance_and_pixels(self):
        library = AssetLibrary()
        identity = library.register(self.path, verify=True)
        key, scene = library.open_scene_package(*identity, self.package())
        self.assertEqual(key.key, "room:1")
        self.assertEqual(scene.frame_at(0).getpixel((0, 0)), (0, 0, 255, 255))
        with self.assertRaisesRegex(ValueError, "fingerprints"):
            library.open_scene_package(*identity, self.package(source=dict(self.member, sha256="c" * 64)))
        with self.assertRaisesRegex(ValueError, "Asset hash"):
            library.open_scene_package(*identity, self.package(image_hash="c" * 64))

    def test_registration_rejects_corrupt_media_and_invalid_source_records(self):
        package = self.package()
        self.document["assets"][0]["media"] = [{"role": "scene_1", "path": package.name, "sha256": "0" * 64}]
        self.path.write_text(json.dumps(self.document), encoding="utf-8")
        library = AssetLibrary()
        with self.assertRaisesRegex(ValueError, "Media hash"):
            library.register(self.path, verify=True)
        self.assertEqual(library.editions(), ())
        self.document["assets"][0]["media"][0]["sha256"] = sha256(package.read_bytes()).hexdigest()
        self.document["sources"][0]["sha256"] = "invalid"
        self.path.write_text(json.dumps(self.document), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "provenance"):
            library.register(self.path, verify=True)
        self.assertEqual(library.editions(), ())

    def test_linked_scene_provenance_is_checked_before_registration(self):
        package = self.package(source=dict(self.member, sha256="c" * 64))
        self.document["assets"][0]["media"] = [
            {"role": "scene_1", "path": package.name, "sha256": sha256(package.read_bytes()).hexdigest()},
        ]
        self.path.write_text(json.dumps(self.document), encoding="utf-8")
        library = AssetLibrary()
        with self.assertRaisesRegex(ValueError, "fingerprints"):
            library.register(self.path, verify=True)
        self.assertEqual(library.editions(), ())
