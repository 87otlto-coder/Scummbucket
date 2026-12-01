"""Archive-to-CLI acceptance with independently authored synthetic pixels."""

from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import struct
import tempfile
import unittest

from scummbucket.cli import main
from test_inspector import chunk, index, make_zip
from test_object_images import synth_obim

try:
    from PIL import Image
except ImportError:
    Image = None


COLORS = {1: (0, 190, 220), 5: (220, 38, 28), 6: (22, 70, 225),
          7: (18, 201, 51), 8: (221, 42, 160)}


def acceptance_archive(path):
    palette = bytearray(768)
    for slot, color in COLORS.items():
        palette[slot * 3:slot * 3 + 3] = bytes(color)
    bitmap = chunk("SMAP", struct.pack("<I", 12) + b"\x01" + bytes([5, 6] * 32))
    mask = chunk("ZP01", struct.pack("<H", 10) + bytes([0x88, 0x04]))
    cycling = chunk("CYCL", bytes([1, 0, 0]) + struct.pack(">HHBB", 4096, 0, 5, 6) + b"\0")
    room = chunk("ROOM", chunk("RMHD", struct.pack("<HHH", 8, 8, 1)) + cycling
                 + chunk("CLUT", palette) + chunk("TRNS", b"\x05")
                 + chunk("RMIM", chunk("IM00", bitmap + mask)) + synth_obim()
                 + chunk("OBCD", chunk("CDHD", struct.pack("<H", 99) + bytes(11))))
    costume = bytearray(128)
    costume[:4] = b"COST"
    costume[8:14] = bytes([7, 0xD8, 0, 5, 6, 7])
    for slot, target in ((26, 112), (28, 120), (30, 124), (60, 86), (68, 96)):
        struct.pack_into("<H", costume, slot, target - 2)
    costume[86:94] = bytes([0, 192, 0, 0, 1, 2, 0, 0])
    costume[96:101] = bytes([0, 64, 3, 0, 0])
    costume[112:116] = bytes([0, 1, 0, 0x79])
    for pointer, width, y, run in [(120, 2, 0, 0x12), (122, 2, 0, 0x22), (124, 1, 1, 0x31)]:
        struct.pack_into("<H", costume, pointer, len(costume) - 2)
        costume.extend(struct.pack("<HHhhhhB", width, 1, 0, y, 0, 0, run))
    struct.pack_into(">I", costume, 4, len(costume))
    dcos = chunk("DCOS", struct.pack("<HBBII", 2, 0, 1, 0, len(room)))
    make_zip(path, a=index().replace(chunk("DCOS", struct.pack("<HBI", 1, 0, 0)), dcos),
             b=chunk("LECF", chunk("LOFF", b"\x01\x01" + struct.pack("<I", 30))
                     + chunk("LFLF", room + costume)))


def expected_frame(time):
    swapped = time >= 50
    first_actor_color = (6 if time in (25, 50) else 5)
    second_actor_color = 6 if time < 50 else 8
    image = Image.new("RGBA", (5, 5))
    for y in range(1, 6):
        for x in range(2, 7):
            index = (5 if x % 2 == 0 else 6)
            if time >= 75 and x == 2 and y >= 4:
                index = 1
            if y == 2 and x in (3, 4):
                # The expected final color already accounts for the cycle.
                color = COLORS[first_actor_color]
            elif (x, y) == (3, 3) and time < 50:
                color = COLORS[7]
            elif (x, y) == (6, 3):
                color = COLORS[second_actor_color]
            else:
                color = COLORS[11 - index if swapped and index in (5, 6) else index]
            image.putpixel((x - 2, y - 1), (*color, 255))
    return image


def acceptance_recipe():
    actor = dict(animation=0, facing=270, tick_ms=25, position=[3, 2], depth=1)
    other = dict(actor, position=[5, 3], tick_ms=50, phase_ms=50, loop=True,
                 occlusion_mask="ZP01")
    return dict(room=1, duration_ms=100, camera=[2, 1], size=[5, 5], room_masks=["ZP01"],
                palette_cycle={"updates": [{"at_ms": 50, "counter_delta": 4}]},
                actors=[
                    dict(id="one", costume=1, stateful=True, states=[
                        dict(actor, at_ms=0), dict(actor, at_ms=50, animation=1)]),
                    dict(id="two", costume=1, palette_overrides={"1": 8},
                         states=[dict(other, at_ms=0)]),
                ], objects=[dict(id="prop", object=99, states=[
                    {"at_ms": 0, "image": "IM01", "position": [-5, 4]},
                    {"at_ms": 75, "image": "IM02", "position": [-5, 4]},
                ])])


@unittest.skipIf(Image is None, "Pillow is required")
class HeldOutSceneAcceptance(unittest.TestCase):
    def test_cli_compiles_replays_and_detects_missing_mask(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "input.zip"
            acceptance_archive(archive)
            recipe = acceptance_recipe()
            recipe_path = root / "recipe.json"
            recipe_path.write_text(json.dumps(recipe), encoding="utf-8")
            scene = root / "scene"
            self.assertEqual(main(["scene", "compile", str(archive), "--recipe", str(recipe_path),
                                   "--output-dir", str(scene)]), 0)
            del recipe["actors"][1]["states"][0]["occlusion_mask"]
            recipe_path.write_text(json.dumps(recipe), encoding="utf-8")
            control = root / "control"
            self.assertEqual(main(["scene", "compile", str(archive), "--recipe", str(recipe_path),
                                   "--output-dir", str(control)]), 0)
            archive.rename(root / "archived-input.zip")
            references = []
            for time in (0, 25, 50, 75):
                path = root / f"expected-{time}.png"
                expected_frame(time).save(path)
                references.append(dict(time_ms=time, path=path.name, sha256=sha256(path.read_bytes()).hexdigest()))
            manifest = root / "references.json"
            manifest.write_text(json.dumps(dict(version=1, frames=references)), encoding="utf-8")
            with redirect_stdout(StringIO()) as report:
                self.assertEqual(main(["scene", "verify-pixels", str(scene / "scene.json"),
                                       "--references", str(manifest)]), 0)
            result = json.loads(report.getvalue())
            self.assertEqual((result["pixels"], result["mismatches"]), (100, 0))
            with redirect_stdout(StringIO()) as report:
                self.assertEqual(main(["scene", "verify-pixels", str(control / "scene.json"),
                                       "--references", str(manifest)]), 2)
            self.assertGreater(json.loads(report.getvalue())["mismatches"], 0)
            frames = root / "frames"
            self.assertEqual(main(["scene", "render", str(scene / "scene.json"), "--fps", "40",
                                   "--output-dir", str(frames)]), 0)
            for index, time in enumerate((0, 25, 50, 75)):
                with Image.open(frames / f"frame-{index:06}.png") as actual:
                    self.assertEqual(actual.tobytes(), expected_frame(time).tobytes())
