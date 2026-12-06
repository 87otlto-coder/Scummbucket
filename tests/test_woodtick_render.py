import contextlib
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scummbucket.cli import main
from scummbucket.woodtick_render import render_woodtick


class WoodtickRenderTests(unittest.TestCase):
    def test_cli_passes_explicit_backend_and_fixture(self):
        with patch("scummbucket.woodtick_render.render_woodtick", return_value={"seconds": 1}) as render:
            with contextlib.redirect_stdout(io.StringIO()):
                status = main(["render-music", "game", "--renderer", "back-end",
                               "--save", "save", "--runtime-bin", "runtime",
                               "--output-dir", "output"])
        self.assertEqual(status, 0)
        render.assert_called_once_with(
            "game", "output", renderer="back-end", save="save", runtime_bin="runtime"
        )

    def test_cli_reports_backend_failure(self):
        stderr = io.StringIO()
        with patch("scummbucket.woodtick_render.render_woodtick", side_effect=ValueError("bad fixture")):
            with contextlib.redirect_stderr(stderr):
                status = main(["render-music", "game", "--renderer", "back-end",
                               "--save", "save", "--output-dir", "output"])
        self.assertEqual(status, 1)
        self.assertIn("bad fixture", stderr.getvalue())

    @unittest.skipUnless(os.name == "nt", "Windows backend")
    def test_unsupported_archive_does_not_launch_backend_or_make_output(self):
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            for name in ("MONKEY2.000", "MONKEY2.001"):
                (folder / name).write_bytes(b"unsupported")
            output = folder / "output"
            with patch("scummbucket.woodtick_render.subprocess.run") as run:
                with self.assertRaisesRegex(ValueError, "archive pair"):
                    render_woodtick(folder, output, renderer=folder / "backend", save=folder / "save")
                run.assert_not_called()
            self.assertFalse(output.exists())
