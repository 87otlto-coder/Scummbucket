from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from scummbucket.asset_catalogue import build_catalogue
from scummbucket.asset_coverage import sweep
from scummbucket.asset_media import media_inventory, pack_media
from scummbucket.compiled_scene import load_scene
from scummbucket.costume_batch import export_costumes
from test_m4_scene_acceptance import Image, acceptance_archive


@unittest.skipIf(Image is None, "Pillow is required")
class CostumeBatchTests(unittest.TestCase):
    def test_portable_tracks_keep_initialized_limbs_and_resume(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "fixture.zip"
            acceptance_archive(archive, long_cycle=True)
            output = root / "library"
            catalogue = build_catalogue(sweep(archive))
            options = dict(palette_room=1, tick_ms=1, preview_ms=5000)
            cold = export_costumes(archive, output, **options)
            init = [{"costume": 1, "animation": 1, "facing": 270,
                     "steps": [{"animation": 0, "ticks": 3}]}]
            warm = export_costumes(archive, output, initializers=init, **options)
            self.assertEqual(export_costumes(archive, output, initializers=init, **options), warm)
            def selection(result, animation):
                return next(row for row in result["selections"] if row["animation"] == animation
                            and row["facing"] == 270)

            manifest = json.loads((output / warm["media_manifest"]).read_bytes())
            package = root / "portable"
            self.assertEqual(pack_media(catalogue, manifest, output, package)["status"], "success")
            inventory = media_inventory(json.loads((package / "catalogue.json").read_bytes()), package)
            tracks = next(row["tracks"] for row in inventory["resources"] if row["key"] == "costume:1")
            self.assertEqual(sum(bool(row["scene_roles"]) for row in tracks), 2)
            archive.unlink()

            first = selection(warm, 0)
            self.assertGreater(first["period_ticks"], 2000)
            scene = load_scene(output / first["path"])
            self.assertEqual(scene.frame_at(0).tobytes(),
                             scene.frame_at(first["period_ticks"]).tobytes())
            self.assertNotEqual(scene.frame_at(0).tobytes(), scene.frame_at(1).tobytes())
            self.assertTrue(scene.frame_at(0).getchannel("A").getbbox())
            with ZipFile(output / first["path"]) as bundle:
                self.assertEqual(len(bundle.namelist()), 4)
                with Image.open(BytesIO(bundle.read("background.png"))) as background:
                    self.assertIsNone(background.getchannel("A").getbbox())

            self.assertEqual(selection(cold, 1)["status"], "failed")
            self.assertIn("supply initialization", selection(cold, 1)["reason"])
            warm_frame = load_scene(output / selection(warm, 1)["path"]).frame_at(0)
            self.assertIsNotNone(warm_frame.getchannel("A").getbbox())
