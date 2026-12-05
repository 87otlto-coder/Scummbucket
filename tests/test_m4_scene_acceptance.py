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
from scummbucket.compiled_scene import load_scene
from scummbucket.object_images import export_object_images
from scummbucket.scene_compile import compile_scene
from scummbucket.scene_media import package_scene
from scummbucket.scene_delivery import deliver
from scummbucket.asset_catalogue import build_catalogue
from scummbucket.asset_coverage import sweep
from scummbucket.asset_media import pack_media, validate_media
from test_inspector import chunk, index, make_zip
from test_object_images import codec_pixels, synth_obim

try:
    from PIL import Image
except ImportError:
    Image = None


COLORS = {1: (0, 190, 220), 5: (220, 38, 28), 6: (22, 70, 225),
          7: (18, 201, 51), 8: (221, 42, 160)}


def acceptance_archive(path, *, long_cycle=False, font_chunk=b"", sound_chunk=b"", size=(8, 8),
                       strips_for_background=None):
    palette = bytearray(768)
    for slot, color in COLORS.items():
        palette[slot * 3:slot * 3 + 3] = bytes(color)
    width, height = size
    strips = width // 8
    pixels = b"\x01" + bytes([5, 6] * (height * 4))
    strip_data = strips_for_background or [pixels] * strips
    offset = 8 + 4 * strips
    offsets = []
    for payload in strip_data:
        offsets.append(struct.pack("<I", offset))
        offset += len(payload)
    bitmap = chunk("SMAP", b"".join(offsets + strip_data))
    column = bytes([0x88, 0x04]) * (height // 8)
    mask = chunk("ZP01", b"".join(struct.pack("<H", 8 + 2 * strips + i * len(column))
                                  for i in range(strips)) + column * strips)
    cycling = chunk("CYCL", bytes([1, 0, 0]) + struct.pack(">HHBB", 4096, 0, 5, 6) + b"\0")
    room = chunk("ROOM", chunk("RMHD", struct.pack("<HHH", width, height, 1)) + cycling
                 + chunk("CLUT", palette) + chunk("TRNS", b"\x05")
                 + chunk("RMIM", chunk("IM00", bitmap + mask)) + synth_obim()
                 + chunk("OBCD", chunk("CDHD", struct.pack("<H", 99) + bytes(11))))
    command_stream = bytes([0, 1] * 23 + [0] + [0, 1] * 26 + [0, 0x79]) if long_cycle else bytes([0, 1, 0, 0x79])
    table = 112 + len(command_stream)
    costume = bytearray(table + 8)
    costume[:4] = b"COST"
    costume[8:14] = bytes([7, 0xD8, 0, 5, 6, 7])
    for slot, target in ((26, 112), (28, table), (30, table + 4), (60, 86), (68, 96)):
        struct.pack_into("<H", costume, slot, target - 2)
    costume[86:94] = bytes([0, 192, 0, 0, 46 if long_cycle else 1,
                             47 if long_cycle else 2, 0, 52 if long_cycle else 0])
    costume[96:101] = bytes([0, 64, len(command_stream) - 1, 0, 0])
    costume[112:table] = command_stream
    for pointer, width, y, run in [(table, 2, 0, 0x12), (table + 2, 2, 0, 0x22),
                                   (table + 4, 1, 1, 0x31), (table + 6, 1, 1, 0x21)]:
        struct.pack_into("<H", costume, pointer, len(costume) - 2)
        costume.extend(struct.pack("<HHhhhhB", width, 1, 0, y, 0, 0, run))
    struct.pack_into(">I", costume, 4, len(costume))
    dcos = chunk("DCOS", struct.pack("<HBBII", 2, 0, 1, 0, len(room)))
    directory = index().replace(chunk("DCOS", struct.pack("<HBI", 1, 0, 0)), dcos)
    if font_chunk:
        dchr = chunk("DCHR", struct.pack("<HBBII", 2, 0, 1, 0, len(room) + len(costume)))
        directory = directory.replace(chunk("DCHR", struct.pack("<HBI", 1, 0, 0)), dchr)
    if sound_chunk:
        dsou = chunk("DSOU", struct.pack("<HBBII", 2, 0, 1, 0, len(room) + len(costume) + len(font_chunk)))
        directory = directory.replace(chunk("DSOU", struct.pack("<HBI", 1, 0, 0)), dsou)
    make_zip(path, a=directory,
             b=chunk("LECF", chunk("LOFF", b"\x01\x01" + struct.pack("<I", 30))
                     + chunk("LFLF", room + costume + font_chunk + sound_chunk)))


@unittest.skipIf(Image is None, "Pillow is required")
class TransparentSceneTests(unittest.TestCase):
    def test_transparent_v4_object_strips_merge_depth_and_opaque_strips_replace(self):
        from scummbucket.scene_compile import apply_v4_object_mask

        depth = bytearray([255] * 16)
        object_mask = bytes([0] * 16)
        apply_v4_object_mask(depth, (16, 1), (16, 1), (0, 0), object_mask, [0])
        self.assertEqual(depth, bytes([255] * 8 + [0] * 8))

    def test_codec88_alpha_survives_palette_preview_and_exports(self):
        from scummbucket.scene_gif import export_scene_gif
        from scummbucket.workbench_palette import NoVisiblePaletteChange, validate_preview
        from scummbucket.workbench_scene_package import export_compiled_scene

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "synthetic.zip"
            acceptance_archive(archive, size=(24, 8), strips_for_background=[
                b"\x01" + bytes([5] * 64), codec_pixels(88, 5), codec_pixels(88, 6),
            ])
            recipe = dict(room=1, duration_ms=200,
                          palette_cycle={"updates": [{"at_ms": 100, "index": 6, "rgb": [90, 80, 70]}]})
            manifest = compile_scene(archive, recipe, root / "scene")
            self.assertEqual(json.loads(manifest.read_bytes())["background"]["encoding"], "indexed8-alpha")
            scene = load_scene(manifest)
            initial, changed = scene.frame_at(0), scene.frame_at(100)
            self.assertEqual(initial.getpixel((0, 0)), (*COLORS[5], 255))
            self.assertEqual(initial.getpixel((8, 0)), (*COLORS[5], 0))
            self.assertEqual(initial.getpixel((16, 0)), (*COLORS[6], 255))
            self.assertEqual(changed.getpixel((16, 0)), (90, 80, 70, 255))
            alpha = initial.getchannel("A").tobytes()
            self.assertEqual(changed.getchannel("A").tobytes(), alpha)
            static = root / "static.png"
            initial.save(static)
            validate_preview(scene, static)
            Image.new("RGBA", scene.size).save(static)
            with self.assertRaisesRegex(ValueError, "pixels or alpha differ"):
                validate_preview(scene, static)
            recipe["palette_cycle"]["updates"][0]["index"] = 200
            invisible = compile_scene(archive, recipe, root / "unused-palette")
            with self.assertRaises(NoVisiblePaletteChange):
                validate_preview(load_scene(invisible))

            scene.export_png(root / "frames", 10)
            with Image.open(root / "frames/frame-000001.png") as png:
                self.assertEqual(png.tobytes(), changed.tobytes())
            package = root / "export.zip"
            export_compiled_scene(scene, package)
            self.assertEqual(load_scene(package).frame_at(100).tobytes(), changed.tobytes())
            gif = root / "export.gif"
            export_scene_gif(scene, gif, 10)
            with Image.open(gif) as preview:
                self.assertEqual(preview.n_frames, 2)
                for i in range(2):
                    preview.seek(i)
                    self.assertEqual(preview.convert("RGBA").getchannel("A").tobytes(), alpha)

    def test_gif_restores_transparency_after_a_sprite_leaves(self):
        from types import SimpleNamespace
        from scummbucket.scene_gif import export_scene_gif

        first = Image.new("RGBA", (2, 1), (255, 0, 0, 255))
        last = first.copy()
        last.putpixel((0, 0), (0, 0, 0, 0))
        scene = SimpleNamespace(size=first.size, duration_ms=200,
                                frame_at=lambda time: first if time < 100 else last)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "transparent.gif"
            export_scene_gif(scene, path, 10)
            with Image.open(path) as preview:
                preview.seek(1)
                self.assertEqual(preview.convert("RGBA").getpixel((0, 0))[3], 0)


@unittest.skipIf(Image is None, "Pillow is required")
class CrossRoomObjectTests(unittest.TestCase):
    def test_scene_uses_display_transparency_and_export_uses_source_transparency(self):
        def room(transparent, palette, objects=b""):
            bitmap = chunk("SMAP", struct.pack("<I", 12) + b"\x01" + bytes([6] * 64))
            return chunk("LFLF", chunk("ROOM", chunk("RMHD", struct.pack("<HHH", 8, 8, 1)) +
                                       chunk("CLUT", palette) + chunk("TRNS", bytes([transparent])) +
                                       chunk("RMIM", chunk("IM00", bitmap)) + objects))

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = root / "synthetic.zip"
            palette = bytearray(768)
            palette[15:18] = bytes(COLORS[5])
            palette[18:21] = bytes(COLORS[6])
            source_palette = bytearray(palette)
            source_palette[15:18] = bytes(COLORS[7])
            source = room(5, source_palette, synth_obim() +
                          chunk("OBCD", chunk("CDHD", struct.pack("<H", 99) + bytes(11))))
            display = room(6, palette)
            directory = index().replace(chunk("DROO", struct.pack("<HBBII", 2, 0, 1, 0, 0)),
                                        chunk("DROO", struct.pack("<HBBBIII", 3, 0, 1, 1, 0, 0, 0)))
            loff = chunk("LOFF", struct.pack("<BBIBI", 2, 1, 35, 2, 35 + len(source)))
            make_zip(archive, a=directory, b=chunk("LECF", loff + source + display))
            recipe = dict(room=2, duration_ms=1, objects=[
                dict(id="icon", object=99, source_room=1,
                     states=[dict(at_ms=0, image="IM01", position=[0, 0])]),
            ])
            manifest = compile_scene(archive, recipe, root / "scene")
            sequence, = json.loads(manifest.read_bytes())["sequences"].values()
            self.assertEqual(sequence["provenance"]["source_room"], 1)
            self.assertEqual(load_scene(manifest).frame_at(0).tobytes(), bytes((*COLORS[5], 255)) * 64)
            report = export_object_images(archive, root / "export", room_id=1, object_id=99)
            self.assertEqual(report["status"], "success", report["diagnostics"])
            with Image.open(root / "export" / report["states"][0]["image"]) as image:
                self.assertEqual(image.getchannel("A").tobytes(), bytes(64))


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
    def test_full_panorama_exports_playable_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "synthetic.zip"
            acceptance_archive(archive, size=(784, 144))
            recipe = acceptance_recipe()
            recipe.update(camera=[0, 0], size=[784, 144])
            recipe["actors"][1]["states"][0]["position"] = [780, 3]
            catalogue = build_catalogue(sweep(archive))
            manifest = compile_scene(archive, recipe, root / "compiled")
            bundled = package_scene(manifest, catalogue, root / "bundle")
            archive.unlink()
            scene = load_scene(root / "bundle" / bundled["package"])
            self.assertEqual(scene.size, (784, 144))
            self.assertEqual(scene.frame_at(0).getpixel((700, 100)), (*COLORS[5], 255))
            self.assertEqual(scene.frame_at(50).getpixel((700, 100)), (*COLORS[6], 255))
            draws = dict((name, sprite) for name, sprite, _, _ in scene.drawables_at(50))
            self.assertEqual(set(draws), {"one", "two", "prop"})
            self.assertIsNotNone(draws["one"].getchannel("A").getbbox())
            frames = root / "frames"
            self.assertEqual(scene.export_png(frames, 20), 2)
            with Image.open(frames / "frame-000001.png") as still:
                self.assertEqual(still.tobytes(), scene.frame_at(50).tobytes())
            gif = root / "preview.gif"
            self.assertEqual(main(["scene", "gif", str(manifest), "--output", str(gif),
                                   "--fps", "20", "--loop"]), 0)
            with Image.open(gif) as preview:
                self.assertEqual((preview.size, preview.n_frames), ((784, 144), 2))

    def test_delivery_links_playable_zip_preview_and_still(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "synthetic.zip"
            acceptance_archive(archive, size=(784, 144))
            recipe = acceptance_recipe()
            recipe.update(camera=[0, 0], size=[784, 144])
            recipe_path = root / "recipe.json"
            recipe_path.write_text(json.dumps(recipe), encoding="utf-8")
            catalogue = build_catalogue(sweep(archive))
            catalogue_path = root / "catalogue.json"
            catalogue_path.write_text(json.dumps(catalogue), encoding="utf-8")
            output = root / "delivery"
            result = deliver(archive, recipe_path, catalogue_path, output)
            archive.unlink()
            manifest = json.loads((output / result["media_manifest"]).read_bytes())
            packed = root / "portable"
            self.assertEqual(pack_media(catalogue, manifest, output, packed)["status"], "success")
            portable = json.loads((packed / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(portable, packed)["unique_files"], 3)
            scene = load_scene(output / "package" / result["package"])
            self.assertEqual(scene.size, (784, 144))
            self.assertEqual(scene.frame_at(50).getpixel((700, 100)), (*COLORS[6], 255))
            with self.assertRaises(FileExistsError):
                deliver(archive, recipe_path, catalogue_path, output)

    def test_long_cycle_samples_and_transitions_match_short_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "input.zip"
            acceptance_archive(archive, long_cycle=True)
            catalogue = build_catalogue(sweep(archive))
            catalogue_path = root / "catalogue.json"
            catalogue_path.write_text(json.dumps(catalogue), encoding="utf-8")
            manifests = {}
            period = 47 * 53
            for name, transition in (("long", period * 40 + 9), ("short", 9)):
                recipe = acceptance_recipe()
                recipe["duration_ms"] = transition + 4
                recipe["actors"] = recipe["actors"][:1]
                recipe["objects"] = []
                for state in recipe["actors"][0]["states"]:
                    state["tick_ms"] = 1
                recipe["actors"][0]["states"][1]["at_ms"] = transition
                recipe["actors"].append(dict(id="scaled", costume=1, stateful=True,
                    states=[dict(state, position=[5, 4], native_scale=192, occlusion_mask="ZP01")
                            for state in recipe["actors"][0]["states"]]))
                recipe["palette_cycle"]["updates"][0]["at_ms"] = 4
                path = root / (name + ".json")
                path.write_text(json.dumps(recipe), encoding="utf-8")
                output = root / name
                self.assertEqual(main(["scene", "compile", str(archive), "--recipe", str(path),
                                       "--output-dir", str(output)]), 0)
                manifests[name] = output / "scene.json"
            archive.rename(root / "archive-away.zip")
            spec = json.loads(manifests["long"].read_bytes())
            self.assertEqual(spec["version"], 3)
            sequence = next(row for row in spec["sequences"].values() if "costume_tracks" in row)
            self.assertEqual([len(row["cursors"]) for row in sequence["costume_tracks"][:2]], [47, 53])
            self.assertEqual(len(list((root / "long").glob("*.cost"))), 1)
            long, short = (load_scene(manifests[name]) for name in ("long", "short"))
            for offset in (1, -2, 0, -1, 2):
                with self.subTest(wrap_offset=offset):
                    self.assertEqual(long.frame_at(period + offset).tobytes(),
                                     long.frame_at(2 * period + offset).tobytes())
            for time in (10, 4, 8, 9, 12, 6):
                self.assertEqual(long.frame_at(period * 40 + time).tobytes(), short.frame_at(time).tobytes())
            bundle = root / "bundle"
            media_args = ["scene", "media-manifest", str(manifests["long"]), "--catalogue",
                          str(catalogue_path), "--output-dir", str(bundle)]
            for expected in ("written", "reused"):
                with redirect_stdout(StringIO()) as output:
                    self.assertEqual(main(media_args), 0)
                self.assertEqual(json.loads(output.getvalue())["package_status"], expected)
            media = json.loads((bundle / "media.json").read_bytes())
            package = root / "portable"
            self.assertEqual(pack_media(catalogue, media, bundle, package)["status"], "success")
            packed = json.loads((package / "catalogue.json").read_bytes())
            self.assertEqual(validate_media(packed, package), {"references": 2, "unique_files": 1})
            keys = {a["key"]: a["media"][0]["path"] for a in packed["assets"] if a.get("media")}
            self.assertEqual(set(keys), {"room:1", "costume:1"})
            self.assertEqual(keys["room:1"], keys["costume:1"])
            costume_path = root / "long" / sequence["costume"]["path"]
            costume_path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "Asset hash differs"):
                load_scene(manifests["long"])
            (root / "long").rename(root / "source-scene-away")
            relocated = package.rename(root / "relocated")
            zip_path = relocated / keys["costume:1"]
            self.assertEqual(main(["scene", "validate", str(zip_path)]), 0)
            self.assertEqual(load_scene(zip_path).frame_at(period * 40 + 10).tobytes(),
                             short.frame_at(10).tobytes())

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
