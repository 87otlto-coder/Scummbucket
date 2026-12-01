from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from scummbucket.asset_catalogue import build_catalogue
from scummbucket.asset_coverage import main as coverage_main
from scummbucket.asset_media import pack_media, validate_media
from test_m4_scene_acceptance import acceptance_archive


class MediaBatchTests(unittest.TestCase):
    def test_native_export_manifest_skips_conflicting_file_and_preserves_decode_status(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "synthetic.zip"
            acceptance_archive(archive)
            layers, states = root / "layers", root / "states"
            args = [str(archive), "--room-images", str(layers), "--object-images", str(states)]
            report, manifest = root / "report.json", root / "media.json"
            self.assertEqual(coverage_main([*args, "--output", str(report), "--media-manifest", str(manifest)]), 0)
            generated = json.loads(manifest.read_bytes())
            self.assertEqual(len(generated["media"]), 9)
            package = root / "package"
            metadata = build_catalogue(json.loads(report.read_bytes()))
            self.assertEqual(pack_media(metadata, generated, root, package)["status"], "success")
            packaged = json.loads((package / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(packaged, package), {"references": 9, "unique_files": 4})
            conflict = states / "object-001-00099-im01.png"
            conflict.write_bytes(b"changed")
            report, manifest = root / "resume.json", root / "resume-media.json"
            self.assertEqual(coverage_main([*args, "--output", str(report), "--media-manifest", str(manifest),
                                            "--resume-room-images", "--resume-object-images"]), 2)
            self.assertEqual(conflict.read_bytes(), b"changed")
            self.assertEqual(json.loads(report.read_bytes())["objects"][0]["states"][0]["status"], "decoded")
            partial = json.loads(manifest.read_bytes())
            self.assertEqual((len(partial["media"]), partial["failed_exports"]), (8, 1))

    def test_resume_deduplicate_relocate_and_reject_corruption(self):
        report = dict(schema="mi2-asset-coverage/1", sources=[], summary={},
                      rooms=[{"id": 1}], objects=[{"id": 2, "room": 1}], costumes=[],
                      fonts=[], scripts=[], sounds=[])
        catalogue = build_catalogue(report)
        metadata = b'{"synthetic":true}'
        digest = sha256(metadata).hexdigest()
        manifest = {"schema": "scummbucket-media-input/1", "media": [
            {"key": "object:1:2", "role": "metadata", "path": "one.json", "sha256": digest},
            {"key": "room:1", "role": "metadata", "path": "two.json", "sha256": digest},
        ]}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            first, second = root / "one.json", root / "two.json"
            first.write_bytes(metadata)
            second.write_bytes(b"invalid")
            output = root / "package"
            failed = pack_media(catalogue, manifest, root, output)
            self.assertEqual([row["status"] for row in failed["media"]], ["written", "failed"])
            self.assertFalse((output / "catalogue.json").exists())
            second.write_bytes(metadata)
            completed = pack_media(catalogue, manifest, root, output)
            self.assertEqual([row["status"] for row in completed["media"]], ["reused", "reused"])
            self.assertEqual(completed["catalogue"], "written")
            self.assertEqual(pack_media(catalogue, manifest, root, output)["catalogue"], "reused")
            moved = output.rename(root / "moved")
            packaged = json.loads((moved / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(packaged, moved), {"references": 2, "unique_files": 1})
            path, = (moved / "media").iterdir()
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Media hash differs"):
                validate_media(packaged, moved)
