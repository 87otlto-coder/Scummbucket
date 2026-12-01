from hashlib import sha256
import json
from pathlib import Path
import struct
import tempfile
import unittest

from scummbucket.asset_catalogue import build_catalogue
from scummbucket.asset_coverage import main as coverage_main
from scummbucket.asset_media import pack_media, validate_media
from test_m4_scene_acceptance import acceptance_archive
from test_inspector import chunk


class MediaBatchTests(unittest.TestCase):
    def test_room_depth_mask_and_font_atlas_publish_portable_links(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is required")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "synthetic.zip"
            char = chunk("CHAR", bytes(21) + struct.pack("<BBHII", 2, 5, 2, 12, 17)
                         + struct.pack("<BBbbB", 2, 2, -1, 2, 0b00011011)
                         + struct.pack("<BBbb", 0, 0, 2, 0))
            acceptance_archive(archive, font_chunk=char)
            layers, fonts = root / "layers", root / "fonts"
            report, manifest = root / "report.json", root / "media.json"
            args = [str(archive), "--room-images", str(layers), "--room-depth-masks",
                    "--font-images", str(fonts), "--font-glyph-images"]
            self.assertEqual(coverage_main([*args, "--output", str(report), "--media-manifest", str(manifest)]), 0)
            generated = json.loads(manifest.read_bytes())
            self.assertEqual({r["role"] for r in generated["media"]},
                             {"room_layer", "zp01", "atlas", "character_map", "glyph_000"})
            package = root / "portable"
            self.assertEqual(pack_media(build_catalogue(json.loads(report.read_bytes())),
                                        generated, root, package)["status"], "success")
            catalogue = json.loads((package / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(catalogue, package), {"references": 5, "unique_files": 5})
            with Image.open(layers / "room-001-zp01.png") as pixels:
                self.assertEqual([pixels.getpixel((x, 0)) for x in range(8)], [0, 0, 0, 0, 0, 255, 0, 0])
            mapping = json.loads((fonts / "font-001-characters-with-glyphs.json").read_bytes())
            self.assertEqual(mapping["glyphs"][0]["atlas_rect"], [1, 1, 2, 2])
            self.assertEqual(mapping["glyphs"][0]["offset_x"], -1)
            self.assertEqual(mapping["glyphs"][0]["advance"], 1)
            self.assertEqual(mapping["glyphs"][1]["glyph_image"], {"status": "zero_area"})
            glyph_ref = mapping["glyphs"][0]["glyph_image"]
            packed_font = next(asset for asset in catalogue["assets"] if asset["key"] == "font:1")
            glyph_link = next(media for media in packed_font["media"] if media["role"] == "glyph_000")
            self.assertEqual(glyph_ref, {k: glyph_link[k] for k in ("role", "sha256")})
            with Image.open(fonts / "font-001-atlas.png") as pixels:
                self.assertEqual([pixels.getpixel((x, y)) for y in (1, 2) for x in (1, 2)],
                                 [(0, 0, 0, 0), (85, 85, 85, 255), (170, 170, 170, 255), (255, 255, 255, 255)])
                with Image.open(package / glyph_link["path"]) as glyph:
                    self.assertEqual(glyph.size, (2, 2))
                    self.assertEqual(glyph.tobytes(), pixels.crop((1, 1, 3, 3)).tobytes())
            repeat = root / "media-repeat.json"
            self.assertEqual(coverage_main([*args, "--output", str(root / "repeat.json"),
                "--media-manifest", str(repeat), "--resume-room-images", "--resume-font-images"]), 0)
            self.assertEqual(manifest.read_bytes(), repeat.read_bytes())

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
