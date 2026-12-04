import tempfile
import unittest
from pathlib import Path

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
