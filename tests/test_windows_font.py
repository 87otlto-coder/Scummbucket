"""Windows-installable TrueType export of font packages (synthetic fonts only)."""

import importlib.util
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

from scummbucket import font_package as fp
from scummbucket.font_studio import check_family, default_family
from tests.test_font_package_text import package, synthetic_font

HAS_FONTTOOLS = importlib.util.find_spec("fontTools") is not None


class FamilyNameTests(unittest.TestCase):
    def test_default_names_are_short_and_distinct(self):
        self.assertEqual(default_family("monkey2", 1), "MI2 Font 1")
        self.assertEqual(default_family("monkey", 4, edited=True), "MI1 Font 4 Edited")
        self.assertLessEqual(len(default_family("unknown-long-game-name", 255, edited=True)), 31)

    def test_windows_limits(self):
        self.assertEqual(check_family("  My   Pirate Font "), "My Pirate Font")
        for bad in ("", "x" * 32, "Bad/Name", "Ümlaut"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_family(bad)


@unittest.skipUnless(HAS_FONTTOOLS, "fontTools not installed")
class WindowsFontTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def font(self, raw):
        from fontTools.ttLib import TTFont
        return TTFont(BytesIO(raw))

    def test_metadata_windows_needs(self):
        raw, report = fp.windows_font(package())
        font = self.font(raw)
        self.assertIn("glyf", font)
        os2 = font["OS/2"]
        self.assertEqual(os2.version, 4)
        self.assertTrue(os2.fsSelection & 0x40, "REGULAR bit")
        self.assertTrue(os2.ulCodePageRange1 & 1, "Latin 1 code page")
        self.assertEqual(os2.achVendID, "NONE")
        windows = {r.nameID: r.toUnicode() for r in font["name"].names if r.platformID == 3}
        self.assertEqual((windows[1], windows[2], windows[4], windows[6]),
                         ("MI2 Font 4", "Regular", "MI2 Font 4", "MI2-Font-4"))
        self.assertIn("ARCHIVE DECODED from monkey2 dos-vga font 4", windows[10])
        self.assertEqual(font["gasp"].gaspRange, {0xFFFF: 0})
        cmap = font.getBestCmap()
        self.assertEqual(cmap[ord("A")], "slot065")
        self.assertEqual(cmap[32], "slot032")
        self.assertEqual(font["hmtx"].metrics["slot065"][0], 3 * 64)
        self.assertEqual(report["family"], "MI2 Font 4")
        self.assertEqual(report["ascii_characters"], 3)
        self.assertEqual(report["pixel_exact_sizes_px"][:2], [4, 8])
        self.assertNotIn("warning", report)

    def test_glyphs_render_pixel_exact_at_line_height(self):
        from PIL import Image, ImageDraw, ImageFont

        raw, _ = fp.windows_font(package())
        actual = Image.new("L", (12, 12))
        ImageDraw.Draw(actual).text((2, 6), "A", font=ImageFont.truetype(BytesIO(raw), 4), fill=255, anchor="ls")
        glyph = synthetic_font()["glyphs"][1]  # "A" 3x2 at y offset 1; line top at 6 - 4
        expected = Image.new("L", (12, 12))
        mask = bytes(255 if slot else 0 for slot in glyph["slots"])
        expected.paste(Image.frombytes("L", (3, 2), mask), (2, 3))
        self.assertEqual(actual.tobytes(), expected.tobytes())

    def test_private_use_only_map_warns(self):
        pkg = fp.package_from_font(synthetic_font(), game="monkey2", edition="dos-vga", font_id=4)
        _, report = fp.windows_font(pkg)
        self.assertEqual(report["ascii_characters"], 0)
        self.assertIn("private-use", report["warning"])

    def test_edits_reach_the_font_and_name(self):
        edited = fp.set_pixels(package(), 65, {(2, 0): 1})
        raw, report = fp.windows_font(edited)
        self.assertEqual(report["family"], "MI2 Font 4 Edited")
        self.assertIn("AUTHORED edits", report["evidence"]["glyph_shapes"])
        self.assertNotEqual(raw, fp.windows_font(package())[0])

    def test_export_writes_new_ttf_and_report_only(self):
        report = fp.export_windows_font(package(), self.root / "Pirate", family="Pirate Font")
        ttf = self.root / "Pirate.ttf"
        self.assertEqual(report["file"], "Pirate.ttf")
        self.assertEqual(json.loads((self.root / "Pirate.ttf.json").read_text())["family"], "Pirate Font")
        self.assertEqual(self.font(ttf.read_bytes())["name"].getDebugName(1), "Pirate Font")
        with self.assertRaises(FileExistsError):
            fp.export_windows_font(package(), ttf)

    def test_all_fonts_of_a_game_with_failures_listed(self):
        class Archive:
            game, edition, sources = "monkey", "dos-vga-floppy", [{"label": "synthetic"}]

            def fonts(self):
                return [{"id": 1, "sha256": "ab"}, {"id": 2}]

            def font(self, row):
                if row["id"] == 2:
                    raise ValueError("synthetic decode failure")
                return synthetic_font()

        manifest = fp.export_windows_fonts(Archive(), self.root / "fonts")
        self.assertEqual(manifest["summary"], {"success": 1, "failed": 1})
        self.assertEqual(sorted(p.name for p in (self.root / "fonts").iterdir()), ["MI1 Font 1.ttf", "manifest.json"])
        self.assertEqual(manifest["fonts"][1]["error"], "synthetic decode failure")
        with self.assertRaises(FileExistsError):
            fp.export_windows_fonts(Archive(), self.root / "fonts")

    @unittest.skipUnless(importlib.util.find_spec("ots"), "opentype-sanitizer not installed")
    def test_passes_opentype_sanitizer(self):
        import ots

        path = self.root / "check.ttf"
        path.write_bytes(fp.windows_font(package())[0])
        self.assertEqual(ots.sanitize(str(path), str(self.root / "clean.ttf")).returncode, 0)

    @unittest.skipUnless(sys.platform == "win32", "Windows font loader check")
    def test_windows_loads_the_font_and_maps_keyboard_characters(self):
        import ctypes
        from ctypes import wintypes

        gdi = ctypes.WinDLL("gdi32")
        user = ctypes.WinDLL("user32")
        gdi.AddFontResourceExW.argtypes = gdi.RemoveFontResourceExW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD,
                                                                                 ctypes.c_void_p]
        gdi.CreateFontW.restype = wintypes.HFONT
        gdi.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wintypes.DWORD] * 8 + [wintypes.LPCWSTR]
        gdi.SelectObject.restype = wintypes.HGDIOBJ
        gdi.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        gdi.GetTextFaceW.argtypes = [wintypes.HDC, ctypes.c_int, wintypes.LPWSTR]
        gdi.GetGlyphIndicesW.argtypes = [wintypes.HDC, wintypes.LPCWSTR, ctypes.c_int,
                                         ctypes.POINTER(wintypes.WORD), wintypes.DWORD]
        gdi.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        user.GetDC.restype = wintypes.HDC
        user.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        FR_PRIVATE, GGI_MARK_NONEXISTING_GLYPHS = 0x10, 1

        fp.export_windows_font(package(), self.root / "SB Check.ttf", family="SB Check Font")
        path = str(self.root / "SB Check.ttf")
        self.assertEqual(gdi.AddFontResourceExW(path, FR_PRIVATE, None), 1)
        try:
            dc = user.GetDC(None)
            font = gdi.CreateFontW(-8, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 0, 0, "SB Check Font")
            previous = gdi.SelectObject(dc, font)
            face = ctypes.create_unicode_buffer(64)
            gdi.GetTextFaceW(dc, 64, face)
            indices = (wintypes.WORD * 3)()
            gdi.GetGlyphIndicesW(dc, "AB\u00e9", 3, indices, GGI_MARK_NONEXISTING_GLYPHS)
            gdi.SelectObject(dc, previous)
            gdi.DeleteObject(font)
            user.ReleaseDC(None, dc)
            self.assertEqual(face.value, "SB Check Font")
            self.assertNotEqual(indices[0], 0xFFFF)
            self.assertNotEqual(indices[1], 0xFFFF)
            self.assertEqual(indices[2], 0xFFFF, "unmapped characters must stay missing, not fall back")
        finally:
            gdi.RemoveFontResourceExW(path, FR_PRIVATE, None)


if __name__ == "__main__":
    unittest.main()
