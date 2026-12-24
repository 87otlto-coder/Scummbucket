"""Report a recorded fault once, and only when the Workbench did not close normally.

Python's faulthandler writes to the crash log from a first-chance exception handler on Windows. It
also records faults that Windows then handles itself, such as COM errors inside a file dialog, so an
entry alone does not prove a crash. A session that closes normally files its entries away. Entries
still in the log at the next launch therefore come from a session that did not close normally.

Nothing is deleted: every log is renamed to a dated copy beside the original. When several Workbench
windows share a settings file they also share the log, and the last one to close files it away.
"""

from datetime import datetime
import faulthandler
from pathlib import Path

from .workbench_errors import record_error

SHARING_VIOLATION = 32  # Windows: another running Workbench has the log open


class SurvivedFault(Exception):
    """A fault was recorded, but the Workbench kept running and closed normally."""


def file_away(path, label):
    """Rename a log that has entries to a dated name beside it. Return the new path, or None."""
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    if not info.st_size:
        return None
    stamp = datetime.fromtimestamp(info.st_mtime).strftime("%Y%m%d-%H%M%S")
    target, number = path.with_name(f"{path.stem}-{label}-{stamp}{path.suffix}"), 2
    while target.exists():
        target = path.with_name(f"{path.stem}-{label}-{stamp}-{number}{path.suffix}")
        number += 1
    try:
        path.rename(target)
    except PermissionError as exc:
        if getattr(exc, "winerror", None) == SHARING_VIOLATION:
            return None
        raise
    return target


class CrashLog:
    """The fault log of one Workbench session."""

    def __init__(self, settings):
        settings = Path(settings)
        self.path = settings.with_suffix(".crash.log")
        self.errors_path = settings.with_suffix(".errors.log")
        self.previous = None  # the filed log of an earlier session that did not close normally
        self.error = None     # why that log could not be filed away
        self.stream = None

    def start(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.previous = file_away(self.path, "reported")
        except OSError as exc:
            self.error = exc
        self.stream = self.path.open("a", encoding="utf-8")
        faulthandler.enable(file=self.stream)

    def finish(self):
        """Close the log after a normal exit, noting any survived fault in the error log."""
        if self.stream is None:
            return
        faulthandler.disable()
        self.stream.close()
        self.stream = None
        try:
            survived = file_away(self.path, "survived")
        except OSError as exc:
            record_error(self.errors_path, f"File away the crash log {self.path}", exc)
            return
        if survived:
            record_error(self.errors_path, "An operation in the last session", SurvivedFault(
                f"Windows reported a fault, but ScummBucket kept running and closed normally. Details: {survived}"))

    def notice(self):
        if self.previous is None:
            return None
        return f"ScummBucket did not close normally last time. The fault details are in {self.previous}"
