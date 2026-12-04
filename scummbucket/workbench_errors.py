"""Persistent diagnostics for the Windows Workbench."""

from datetime import datetime
import sys
import traceback


def describe_error(operation, error):
    message = str(error).strip() or "The operation returned no error details."
    return f"{operation} failed — {type(error).__name__}: {message}"


def record_error(path, operation, error):
    summary = describe_error(operation, error)
    details = f"{datetime.now().isoformat(timespec='seconds')} {summary}\n"
    details += "".join(traceback.format_exception(type(error), error, error.__traceback__))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as log:
            log.write(details + "\n")
    except OSError as log_error:
        details += f"Could not write the diagnostic log at {path}: {log_error}\n"
        if sys.stderr is not None:
            print(details, file=sys.stderr)
    return summary, details
