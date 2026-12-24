import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scummbucket.workbench_crash_log import CrashLog, file_away

FAULT = "Windows fatal exception: code 0x80010012\n"
ROOT = Path(__file__).resolve().parents[1]


class CrashLogTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.settings = self.folder / "workbench.json"
        self.log = self.folder / "workbench.crash.log"
        self.errors = self.folder / "workbench.errors.log"

    def session(self):
        # The suite's own faulthandler setup must not change.
        for name in ("enable", "disable"):
            patcher = patch(f"scummbucket.workbench_crash_log.faulthandler.{name}")
            patcher.start()
            self.addCleanup(patcher.stop)
        log = CrashLog(self.settings)
        log.start()
        return log

    def test_leftover_fault_is_reported_once_and_kept(self):
        self.log.write_text(FAULT, encoding="utf-8")
        first = self.session()
        self.assertIn(str(first.previous), first.notice())
        self.assertEqual(first.previous.read_text(encoding="utf-8"), FAULT)
        first.finish()

        second = self.session()
        self.assertIsNone(second.notice())
        second.finish()
        self.assertTrue(first.previous.exists())

    def test_fault_in_a_session_that_closes_normally_is_not_reported_as_a_crash(self):
        first = self.session()
        first.stream.write(FAULT)
        first.finish()
        kept = list(self.folder.glob("workbench.crash-survived-*.log"))
        self.assertEqual([path.read_text(encoding="utf-8") for path in kept], [FAULT])
        self.assertIn(str(kept[0]), self.errors.read_text(encoding="utf-8"))

        second = self.session()
        self.assertIsNone(second.notice())
        second.finish()

    def test_clean_sessions_leave_no_logs_behind(self):
        for _ in range(2):
            log = self.session()
            self.assertIsNone(log.notice())
            log.finish()
        self.assertEqual([path.name for path in self.folder.iterdir()], [self.log.name])

    def test_dated_copies_are_never_overwritten(self):
        copies = set()
        for text in ("one", "two", "three"):
            self.log.write_text(text, encoding="utf-8")
            os.utime(self.log, (1_797_712_691, 1_797_712_691))
            copies.add(file_away(self.log, "reported"))
        self.assertEqual({path.read_text(encoding="utf-8") for path in copies}, {"one", "two", "three"})

    def test_log_that_cannot_be_moved_is_reported_unless_another_window_has_it(self):
        self.log.write_text(FAULT, encoding="utf-8")
        denied = PermissionError("denied")
        with patch.object(Path, "rename", side_effect=denied):
            log = self.session()
            self.assertIs(log.error, denied)
            log.finish()
        self.assertIn("denied", self.errors.read_text(encoding="utf-8"))
        denied.winerror = 32
        with patch.object(Path, "rename", side_effect=denied):
            log = self.session()
            self.assertIsNone(log.error)
            self.assertIsNone(log.notice())
            log.finish()
        self.assertEqual(self.log.read_text(encoding="utf-8"), FAULT)

    def child(self, body):
        return subprocess.run([sys.executable, "-c", "import sys\n"
                               "from scummbucket.workbench_crash_log import CrashLog\n"
                               "log = CrashLog(sys.argv[1])\nlog.start()\n" + body, str(self.settings)],
                              cwd=ROOT, capture_output=True, text=True, timeout=60)

    def test_process_that_really_dies_is_reported_at_the_next_start(self):
        result = self.child("import faulthandler\nfaulthandler._sigsegv()\nlog.finish()\n")
        self.assertNotEqual(result.returncode, 0)
        log = self.session()
        self.assertIsNotNone(log.notice())
        self.assertIn("most recent call first", log.previous.read_text(encoding="utf-8"))
        log.finish()

    @unittest.skipUnless(sys.platform == "win32", "Windows structured exceptions")
    def test_handled_windows_fault_is_logged_although_the_process_survives(self):
        # The code recorded on the owner's machine. ctypes handles it, as Windows' own dialog code can.
        result = self.child("import ctypes\n"
                            "try:\n    ctypes.windll.kernel32.RaiseException(0x80010012, 0, 0, None)\n"
                            "except OSError:\n    print('survived')\n"
                            "log.finish()\n")
        self.assertEqual((result.returncode, result.stdout.strip()), (0, "survived"), result.stderr)
        kept = list(self.folder.glob("workbench.crash-survived-*.log"))
        self.assertEqual(len(kept), 1)
        self.assertIn("0x80010012", kept[0].read_text(encoding="utf-8"))
        log = self.session()
        self.assertIsNone(log.notice())
        log.finish()


if __name__ == "__main__":
    unittest.main()
