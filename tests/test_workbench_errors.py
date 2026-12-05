import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from scummbucket.workbench_errors import record_error


class WorkbenchErrorTests(unittest.TestCase):
    def test_empty_exception_has_an_actionable_summary_and_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "workbench.errors.log"
            try:
                raise RuntimeError()
            except RuntimeError as error:
                summary, details = record_error(path, "Play room:7", error)

            self.assertIn("Play room:7 failed", summary)
            self.assertIn("RuntimeError: The operation returned no error details.", summary)
            self.assertIn("Traceback (most recent call last)", details)
            self.assertIn(details, path.read_text(encoding="utf-8"))

            record_error(path, "Validate library", ValueError("Hash mismatch"))
            self.assertIn("Play room:7 failed", path.read_text(encoding="utf-8"))
            self.assertIn("Hash mismatch", path.read_text(encoding="utf-8"))

    def test_animated_room_failure_replaces_loading_with_verified_static(self):
        from scummbucket.asset_library import AssetId
        from scummbucket.workbench import Workbench

        app = Mock()
        app.preview_future = None
        app.generation = 0
        app.asset_id = asset = AssetId("monkey2", "dos-vga", "room:1")
        app.game.get.return_value = "portable"
        app.paths = {"portable": Path("catalogue.json")}
        app.records = {asset: {"kind": "room"}}
        app.linked_rooms = {}
        app.room_variants = {}
        app.options = [("Native room background", "room_layer", ".png"),
                       ("Palette cycle", "archive_palette_preview", ".zip")]
        app.role.current.return_value = 1

        Workbench.choose_media(app)
        _, _, _, current, failed = app.submit.call_args.args
        self.assertTrue(current())
        with patch("scummbucket.workbench.open_preview", return_value=("image", "verified")) as open_preview:
            failed(ValueError("Invalid palette source"))
            app.room_mode.set.assert_called_with("Static")
            app.role.current.assert_called_with(0)
            _, load, display, _, _ = app.submit.call_args.args
            display(load())
            open_preview.assert_called_once_with(app.library, asset, "room_layer")
            app.show_media.assert_called_once_with(("image", "verified"))
            app.timing_note.set.assert_called_with("Static fallback · Animated preview failed: Invalid palette source")

        app.generation += 1
        app.submit.reset_mock()
        failed(ValueError("Delayed error"))
        app.submit.assert_not_called()
