"""Font packages (metrics, edits, BMFont) and Create text layers."""

import importlib.util
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from scummbucket import font_package as fp
from scummbucket import text_layer as tl
from scummbucket.font_decode import decode_glyph_table, preview_colors


def synthetic_font():
    """A 2-bpp font: 'A' (65) 3x2, space (32) 0x0 advance 2, 'B' (66) 2x3 with negative y offset."""
    glyphs = {65: (3, 2, 0, 1, bytes([1, 2, 1, 1, 0, 1])), 32: (0, 0, 2, 0, b""),
              66: (2, 3, 1, -1, bytes([3, 3, 1, 0, 3, 3]))}
    return {"bits_per_pixel": 2, "font_height": 4, "raw_color_map": list(range(16)),
            "glyphs": [{"code": code, "width": w, "height": h, "offset_x": dx, "offset_y": dy, "advance": w + dx,
                        "slots": slots} for code, (w, h, dx, dy, slots) in sorted(glyphs.items())]}


def package(**kw):
    palette = bytearray(768)
    palette[3:6] = bytes([10, 20, 30])
    palette[6:9] = bytes([40, 50, 60])
    palette[9:12] = bytes([70, 80, 90])
    palette[15 * 3:15 * 3 + 3] = bytes([255, 255, 0])
    pkg = fp.package_from_font(synthetic_font(), game="monkey2", edition="dos-vga", font_id=4,
                               mapping={32: 32, 65: 65, 66: 66}, palette=bytes(palette), palette_source={"room": 1})
    pkg.update(kw)
    return fp.validate(pkg)


class FontPackageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_roundtrip_never_overwrites(self):
        path = self.root / "font.sbfont.json"
        digest = fp.write_package(path, package())
        loaded, again = fp.read_package(path)
        self.assertEqual(digest, again)
        self.assertEqual(fp.font_of(loaded)["glyphs"][1]["slots"], bytes([1, 2, 1, 1, 0, 1]))
        with self.assertRaises(FileExistsError):
            fp.write_package(path, package())

    def test_metrics_say_what_the_font_holds(self):
        report = fp.metrics(package())
        self.assertEqual(report["line_height"], 4)
        self.assertIsNone(report["baseline"])
        self.assertIn("no kerning", report["kerning"])
        self.assertEqual([g["advance"] for g in report["glyphs"]], [2, 3, 3])
        self.assertEqual(report["lowest_pixel_row"], 3)

    def test_decoded_table_feeds_a_package(self):
        # A real glyph table layout (as decode_glyph_table reads it) round-trips through a package.
        header = bytearray(21) + bytes([1, 3]) + (1).to_bytes(2, "little") + (8).to_bytes(4, "little")
        glyph = bytes([2, 3, 0, 0, 0b10011100])
        data = bytes(header) + glyph
        font = decode_glyph_table(data, 21)
        pkg = fp.package_from_font(font, game="monkey", edition="dos-vga-floppy", font_id=1)
        self.assertEqual(fp.font_of(pkg)["glyphs"][0]["slots"], bytes([1, 0, 0, 1, 1, 1]))
        self.assertEqual(pkg["unicode_mapping"], {"0": 0xE000})

    def test_pixel_edit_and_glyph_and_atlas_import(self):
        edited = fp.set_pixels(package(), 65, {(2, 1): 3})
        self.assertEqual(fp.font_of(edited)["glyphs"][1]["slots"][5], 3)
        self.assertEqual(edited["provenance"]["edits"][0]["glyph"], 65)
        with self.assertRaises(ValueError):
            fp.set_pixels(package(), 65, {(3, 0): 1})
        shades, colours = preview_colors(2)
        image = Image.new("RGBA", (4, 2))
        image.putpixel((0, 0), (shades[3],) * 3 + (255,))
        image.putpixel((3, 1), (shades[1],) * 3 + (255,))
        replaced = fp.replace_glyph(package(), 65, image)
        glyph = next(g for g in fp.font_of(replaced)["glyphs"] if g["code"] == 65)
        self.assertEqual((glyph["width"], glyph["advance"], glyph["slots"][0], glyph["slots"][7]), (4, 4, 3, 1))
        added = fp.replace_glyph(package(), 67, image)
        self.assertEqual(added["unicode_mapping"]["67"], 0xE043)
        from scummbucket.font_decode import font_atlas
        atlas_png, layout = font_atlas(fp.font_of(package()))
        atlas = Image.open(BytesIO(atlas_png)).convert("RGBA")
        x, y, _, _ = next(e for e in layout["glyphs"] if e["code"] == 66)["atlas_rect"]
        atlas.putpixel((x + 1, y), (shades[2],) * 3 + (255,))
        swapped = fp.replace_atlas(package(), atlas, json.loads(json.dumps(layout)))
        self.assertEqual(next(g for g in fp.font_of(swapped)["glyphs"] if g["code"] == 66)["slots"][1], 2)
        self.assertEqual(fp.font_of(swapped)["glyphs"][1]["slots"], fp.font_of(package())["glyphs"][1]["slots"])

    def test_bmfont_text_format(self):
        text, png, report = fp.bmfont(package(kerning=[{"first": 65, "second": 66, "amount": -1}]), "f.png")
        lines = text.splitlines()
        self.assertTrue(lines[0].startswith('info face="monkey2 font 4" size=4'))
        self.assertIn("common lineHeight=4 base=4", lines[1])
        b = next(line for line in lines if line.startswith("char id=66 "))
        self.assertIn("width=2 height=3 xoffset=1 yoffset=-1 xadvance=3", b)
        self.assertIn("kerning first=65 second=66 amount=-1", text)
        self.assertEqual(report["kerning_pairs"], 1)
        Image.open(BytesIO(png)).verify()
        plain, _, report = fp.bmfont(package(), "f.png")
        self.assertNotIn("kernings", plain)
        self.assertIn("no kerning", report["kerning_note"])
        out = fp.export_bmfont(package(), self.root / "game.fnt")
        self.assertTrue(Path(out["png"]).is_file())
        with self.assertRaises(FileExistsError):
            fp.export_bmfont(package(), self.root / "game.fnt")

    def test_user_kerning_json(self):
        path = self.root / "kern.json"
        path.write_text(json.dumps([{"first": "A", "second": "B", "amount": 2}]))
        self.assertEqual(fp.read_kerning(path, package()), [{"first": 65, "second": 66, "amount": 2}])
        path.write_text(json.dumps([{"first": "Z", "second": "B", "amount": 2}]))
        with self.assertRaises(ValueError):
            fp.read_kerning(path, package())

    @unittest.skipUnless(importlib.util.find_spec("fontTools"), "fontTools not installed")
    def test_ttf_carries_advance_widths(self):
        from fontTools.ttLib import TTFont
        from scummbucket.font_studio import character_mapping, outline_font, PIXEL_UNITS
        font = synthetic_font()
        raw = outline_font(font, character_mapping(font), "Advance Test", ttf=True)
        with TTFont(BytesIO(raw)) as exported:
            for glyph in font["glyphs"]:
                self.assertEqual(exported["hmtx"].metrics[f"slot{glyph['code']:03}"][0],
                                 glyph["advance"] * PIXEL_UNITS)


class TextLayerTests(unittest.TestCase):
    def test_layout_wraps_at_spaces(self):
        placed, widths, size = tl.layout(package(), "AB AB AB", width=7)
        rows = sorted({y for _, _, _, y in placed})
        self.assertEqual(rows, [0, 4, 8])
        self.assertEqual(widths, [6, 6, 6])
        self.assertEqual(size, (6, 12))
        _, widths, _ = tl.layout(package(), "AB AB", width=None)
        self.assertEqual(widths, [14])
        _, _, size = tl.layout(package(), "A\nB")
        self.assertEqual(size[1], 8)
        with self.assertRaisesRegex(ValueError, "Unicode map"):
            tl.layout(package(), "AZ")

    def test_kerning_only_when_switched_on(self):
        pkg = package(kerning=[{"first": 65, "second": 66, "amount": -1}])
        self.assertEqual(tl.layout(pkg, "AB")[1], [6])
        self.assertEqual(tl.layout(pkg, "AB", kerning=True)[1], [5])

    def test_render_colours(self):
        settings = dict(tl.default_settings("A"), colour={"mode": "rgb", "rgb": [200, 0, 0], "other_slots": "same"})
        image, anchor = tl.render(package(), settings)
        self.assertEqual(anchor, (0, 0))
        self.assertEqual(image.getpixel((0, 1)), (200, 0, 0, 255))
        self.assertEqual(image.getpixel((1, 1)), (200, 0, 0, 255))
        settings["colour"] = {"mode": "rgb", "rgb": [200, 0, 0], "other_slots": "font"}
        self.assertEqual(tl.render(package(), settings)[0].getpixel((1, 1)), (40, 50, 60, 255))
        settings["colour"] = {"mode": "palette", "index": 15}
        self.assertEqual(tl.render(package(), settings)[0].getpixel((0, 1)), (255, 255, 0, 255))
        settings["colour"] = {"mode": "font"}
        self.assertEqual(tl.render(package(), settings)[0].getpixel((0, 1)), (10, 20, 30, 255))
        settings["colour"] = {"mode": "palette", "index": 15}
        with self.assertRaisesRegex(ValueError, "no palette"):
            tl.render(package(palette=None), settings)

    def test_anchor_and_effects(self):
        settings = dict(tl.default_settings("AB"), anchor="bottom")
        image, anchor = tl.render(package(), settings)
        self.assertEqual(anchor, (3, 5))  # centre of 6 px; bottom of 4 px plus 1 px raised by B's offset
        settings.update(outline=[0, 0, 0], shadow=[9, 9, 9])
        bordered, anchor2 = tl.render(package(), settings)
        self.assertEqual(bordered.size, (image.width + 2, image.height + 2))
        self.assertEqual(anchor2, (anchor[0] + 1, anchor[1] + 1))
        self.assertEqual(bordered.getpixel((0, 3)), (0, 0, 0, 255))

    def test_typewriter_sequence(self):
        settings = dict(tl.default_settings("AB A"), ms_per_char=100, reveal_delay_ms=50)
        sequence = tl.sequence(package(), settings)
        self.assertEqual(sequence.ends, (50, 150, 250, 350, 450))
        first, last = sequence.frames[0].image, sequence.frames[-1].image
        self.assertIsNone(first.getchannel("A").getbbox())
        self.assertEqual(last.tobytes(), tl.render(package(), settings)[0].tobytes())
        self.assertEqual(len(tl.sequence(package(), tl.default_settings("AB")).frames), 1)

    def test_settings_validation(self):
        for bad in ({"text": 3}, dict(tl.default_settings(), anchor="middle"),
                    dict(tl.default_settings(), colour={"mode": "rgb", "rgb": [1, 2]}),
                    dict(tl.default_settings(), width=0), dict(tl.default_settings(), ms_per_char=-1)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                tl.validate_settings(bad)

    def test_talk_colour_presets(self):
        evidence = {"actors": {"actors": {
            "1": {"names": {"Guybrush": 4}, "talk_colors": {"15": 4}},
            "3": {"names": {"Largo": 1, "pirate": 1}, "talk_colors": {"12": 2, "6": 1}},
            "4": {"names": {}, "talk_colors": {}}}}}
        rows = tl.talk_colour_presets(evidence)
        self.assertEqual([(r["actor"], r["index"], r["status"]) for r in rows],
                         [(1, 15, "script"), (3, 12, "suggested"), (3, 6, "suggested")])
        self.assertIn("Guybrush", rows[0]["label"])
        self.assertEqual(tl.talk_colour_presets(None), [])


if __name__ == "__main__":
    unittest.main()


class CreateTextLayerTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "font.sbfont.json"
        fp.write_package(self.path, package())

    def test_compile_and_project_roundtrip(self):
        from dataclasses import asdict, replace
        from scummbucket.asset_library import AssetId
        from scummbucket.compiled_scene import Scene
        from scummbucket.workbench_composition import Composition, Layer, Waypoint
        from scummbucket.workbench_project import restore_recipe, MULTI_SCHEMA
        from scummbucket.workbench_text_source import FontPackageSource, resolve_font_package

        source = FontPackageSource.open(self.path)
        room = AssetId("monkey2", "dos-vga", "room:1")
        base = Composition(room, Scene(Image.new("RGBA", (40, 20), (0, 0, 0, 255)), (0, 0), (40, 20), 1000, ()), 1000)
        settings = dict(tl.default_settings("AB"), ms_per_char=100,
                        colour={"mode": "rgb", "rgb": [255, 0, 0], "other_slots": "same"})
        layer = Layer("Text", source.asset, [Waypoint(0, (5, 5), "text")], source=source.digest, text=settings)
        model = replace(base, layers={"layer-1": layer})
        scene = model.compile(None, None, bind_layer=lambda l: source, text_for=source.text_selection)
        # The first character shows at once; B (drawn from x 9, y 4) appears after 100 ms.
        self.assertEqual(scene.frame_at(50).getpixel((5, 6)), (255, 0, 0, 255))
        self.assertEqual(scene.frame_at(50).getpixel((9, 4)), (0, 0, 0, 255))
        self.assertEqual(scene.frame_at(150).getpixel((9, 4)), (255, 0, 0, 255))
        self.assertEqual(scene.frame_at(999).getpixel((9, 4)), (255, 0, 0, 255))  # holds, does not loop
        self.assertEqual(scene.track_provenance["layer-1"][0]["kind"], "text layer")
        with self.assertRaisesRegex(ValueError, "font package"):
            model.compile(None, None, bind_layer=lambda l: source)
        document = {"schema": MULTI_SCHEMA, "room": asdict(room), "duration": 1000,
                    "sources": {source.digest: source.project_ref()},
                    "layers": [{"id": "layer-1", **asdict(layer)}], "camera": [[0, [0, 0]]],
                    "viewport_width": None, "palette_excerpt": None, "room_clip": None,
                    "loop": {"start": 0, "end": 1000}, "groups": {}}
        restored, _ = restore_recipe(json.loads(json.dumps(document)), base)
        self.assertEqual(restored.layers["layer-1"].text, settings)
        legacy = json.loads(json.dumps(document))
        legacy["layers"][0].pop("text")
        self.assertIsNone(restore_recipe(legacy, base)[0].layers["layer-1"].text)
        broken = json.loads(json.dumps(document))
        broken["layers"][0]["text"]["anchor"] = "nowhere"
        with self.assertRaises(ValueError):
            restore_recipe(broken, base)
        moved = self.root / "moved"
        moved.mkdir()
        (moved / "font.sbfont.json").write_bytes(self.path.read_bytes())
        found = resolve_font_package({**source.project_ref(), "path": str(self.root / "gone" / "font.sbfont.json")},
                                     moved / "scene.scummscene")
        self.assertEqual(found.digest, source.digest)
        with self.assertRaises(FileNotFoundError):
            resolve_font_package({**source.project_ref(), "path": str(self.root / "gone.json")}, self.root / "x" / "p")


class AsciiSuggestionTests(unittest.TestCase):
    def test_ascii_only_fills_private_use_entries(self):
        from scummbucket.font_studio import character_mapping
        font = synthetic_font()
        pkg = fp.package_from_font(font, game="monkey", edition="dos-vga-floppy", font_id=1,
                                   mapping=character_mapping(font, {"66": "Z"}), suggest_ascii=True)
        self.assertEqual(fp.mapping_of(pkg), {32: 32, 65: 65, 66: ord("Z")})
        self.assertIn("suggested", pkg["provenance"]["unicode_mapping"])
