import importlib.util
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import wave

from scummbucket.font_studio import character_mapping, glyph_runs, outline_font
from scummbucket.mi2_audio_render import audition_wav


class FontStudioTest(unittest.TestCase):
    font = {"font_height": 8, "glyphs": [
        {"code": 65, "width": 3, "height": 2, "offset_x": -1, "offset_y": 1,
         "advance": 2, "slots": bytes([1, 2, 0, 0, 0, 3])},
        {"code": 66, "width": 0, "height": 0, "offset_x": 0, "offset_y": 0,
         "advance": 2, "slots": b""},
    ]}

    def test_mapping_reversible_by_default_and_explicit_when_supplied(self):
        self.assertEqual(character_mapping(self.font, {"65": "A"}), {65: 65, 66: 0xE042})
        for mapping in ({"99": "Z"}, {"65": "AB"}, {"65": "A", "66": "A"}):
            with self.subTest(mapping=mapping), self.assertRaises(ValueError):
                character_mapping(self.font, mapping)

    def test_runs_keep_exact_coordinates_for_all_opaque_slots(self):
        self.assertEqual(list(glyph_runs(self.font["glyphs"][0])), [(0, 0, 2), (2, 1, 3)])

    @unittest.skipUnless(importlib.util.find_spec("fontTools"), "Optional OpenType exporter dependency absent")
    def test_real_ttf_and_otf_metrics_cmap_and_bounds(self):
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.ttLib import TTFont

        for ttf in (True, False):
            with self.subTest(ttf=ttf):
                raw = outline_font(self.font, character_mapping(self.font), "ScummBucket Test", ttf=ttf)
                with TTFont(BytesIO(raw)) as exported:
                    self.assertIn("glyf" if ttf else "CFF ", exported)
                    self.assertEqual(exported.getBestCmap(), {0xE041: "slot065", 0xE042: "slot066"})
                    self.assertEqual(exported["hmtx"].metrics["slot065"], (128, -64))
                    glyphs = exported.getGlyphSet()
                    pen = BoundsPen(glyphs)
                    glyphs["slot065"].draw(pen)
                    self.assertEqual(pen.bounds, (-64, 320, 128, 448))

    @unittest.skipUnless(importlib.util.find_spec("fontTools") and importlib.util.find_spec("PIL"),
                         "OpenType raster validation needs FontTools and Pillow")
    def test_shared_pixel_edges_and_holes_rasterize_at_native_size(self):
        from PIL import Image, ImageDraw, ImageFont

        slots = bytes([1, 1, 1, 1, 0, 1, 1, 1, 1])
        glyph = dict(self.font["glyphs"][0], width=3, height=3, slots=slots)
        source = dict(self.font, glyphs=[glyph])
        expected = Image.new("L", (16, 16))
        expected.paste(Image.frombytes("L", (3, 3), bytes(255 * p for p in slots)), (3, 5))
        for ttf in (True, False):
            with self.subTest(ttf=ttf):
                raw = outline_font(source, character_mapping(source), "ScummBucket Test", ttf=ttf)
                font = ImageFont.truetype(BytesIO(raw), 8)
                actual = Image.new("L", expected.size)
                ImageDraw.Draw(actual).text((4, 12), chr(0xE041), font=font, fill=255, anchor="ls")
                self.assertEqual(actual.tobytes(), expected.tobytes())



class AudioAuditionTest(unittest.TestCase):
    def test_reads_metadata_from_actual_wav(self):
        from hashlib import sha256

        with TemporaryDirectory() as directory:
            path = Path(directory) / "sample.wav"
            with wave.open(str(path), "wb") as wav:
                wav.setparams((1, 1, 8000, 0, "NONE", "not compressed"))
                wav.writeframes(bytes([1, 2, 3, 4]))
            self.assertEqual(audition_wav(path), {"frames": 4, "sample_rate": 8000, "channels": 1,
                                                "sample_width_bytes": 1,
                                                "sha256": sha256(path.read_bytes()).hexdigest()})
