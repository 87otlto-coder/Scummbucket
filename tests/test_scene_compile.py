import json
from pathlib import Path
import struct
import tempfile
import unittest

from scummbucket.cli import main
from scummbucket.compiled_scene import load_scene
from test_inspector import chunk, index, make_zip
from test_object_images import synth_obim
from test_palette_probe import fixture

try:
    import PIL
except ImportError:
    PIL = None


@unittest.skipIf(PIL is None, "Pillow is required")
class SceneCompileTests(unittest.TestCase):
    def test_archive_to_timed_object_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "synthetic.zip"
            bitmap = fixture()[38:]
            rmim = bitmap.index(b"RMIM")
            im00 = bitmap.index(b"IM00")
            mask = chunk("ZP01", struct.pack("<H", 10) + bytes([0x88, 0x80]))
            children = bitmap[:rmim] + chunk(
                "RMIM", bitmap[rmim + 8:im00] + chunk("IM00", bitmap[im00 + 8:] + mask))
            children += chunk("TRNS", b"\x05") + synth_obim()
            children += chunk("OBCD", chunk("CDHD", struct.pack("<H", 99) + bytes(11)))
            loff = chunk("LOFF", b"\x01\x01" + struct.pack("<I", 30))
            make_zip(archive, a=index(), b=chunk("LECF", loff + chunk("LFLF", chunk("ROOM", children))))
            recipe = root / "recipe.json"
            recipe.write_text(json.dumps({
                "room": 1, "duration_ms": 200, "room_masks": ["ZP01"],
                "objects": [{"id": "prop", "object": 99, "states": [
                    {"at_ms": 0, "image": "IM01", "position": [0, 0]},
                    {"at_ms": 100, "image": "IM02", "position": [0, 0], "occlusion_mask": "ZP01"},
                ]}],
            }), encoding="utf-8")
            out = root / "package"
            self.assertEqual(main(["scene", "compile", str(archive), "--recipe", str(recipe),
                                   "--output-dir", str(out)]), 0)
            scene = load_scene(out / "scene.json")
            self.assertEqual(scene.frame_at(0).getpixel((0, 0)), (250, 10, 20, 255))
            self.assertEqual(scene.frame_at(100).getpixel((0, 0)), (250, 10, 20, 255))
            self.assertEqual(scene.frame_at(100).getpixel((1, 0)), (0, 0, 0, 255))
            self.assertEqual(scene.export_png(root / "frames", 10), 2)
