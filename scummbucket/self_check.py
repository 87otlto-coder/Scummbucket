"""Installation self-check: proves a copy of ScummBucket (source checkout or Windows release)
has its code, bundled data and runtime libraries. It never reads game files."""

from importlib import import_module
import json
from pathlib import Path
import pkgutil
import platform
import sys

from . import __version__

# Every module the Workbench and CLI may import lazily. A frozen build that misses one fails
# only when that feature is used, so the release build imports all of them here.
OPTIONAL_LIBRARIES = {
    "PIL": "Pillow (images, previews, GIF and PNG export)",
    "fontTools": "fonttools (Font Studio and Windows font export)",
    "tkinter": "Tk (the Workbench window)",
}


def run_checks():
    """Return a list of {"check", "ok", "detail"} rows."""
    import scummbucket

    rows = []

    def record(check, ok, detail):
        rows.append({"check": check, "ok": bool(ok), "detail": detail})

    package_dir = Path(scummbucket.__file__).parent
    names = sorted(info.name for info in pkgutil.iter_modules([str(package_dir)]))
    failures = []
    for name in names:
        if name in ("__main__",):
            continue
        try:
            import_module(f"scummbucket.{name}")
        except Exception as exc:  # report every module, not just the first
            failures.append(f"{name}: {type(exc).__name__}: {exc}")
    record("modules", names and not failures,
           f"{len(names)} modules imported" if not failures else "; ".join(failures))

    semantics = package_dir / "curated_semantics.json"
    try:
        json.loads(semantics.read_bytes())
        record("bundled data", True, f"{semantics.name} readable")
    except (OSError, ValueError) as exc:
        record("bundled data", False, f"{semantics.name}: {exc}")

    sources = sorted(package_dir.glob("*.py"))
    # Compiled-room caches are keyed by a digest of these files (workbench_palette.compiler_digest);
    # without them every build would share one cache key.
    record("source digest", len(sources) >= len(names) - 1,
           f"{len(sources)} .py files found for the compiled-room cache key")

    for module, purpose in OPTIONAL_LIBRARIES.items():
        try:
            loaded = import_module(module)
            version = getattr(loaded, "__version__", None) or getattr(loaded, "TkVersion", "")
            record(module, True, f"{purpose}: {version}".rstrip(": "))
        except Exception as exc:
            record(module, False, f"{purpose}: {type(exc).__name__}: {exc}")
    return rows


def describe():
    return {
        "version": __version__,
        "python": platform.python_version(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "executable": sys.executable,
    }


def main(as_json=False):
    rows = run_checks()
    info = describe()
    if as_json:
        print(json.dumps({**info, "checks": rows}, indent=2))
    else:
        print(f"ScummBucket {info['version']} (Python {info['python']}"
              + (", release build" if info["frozen"] else ", source") + ")")
        for row in rows:
            print(f"  {'OK  ' if row['ok'] else 'FAIL'} {row['check']}: {row['detail']}")
    return 0 if all(row["ok"] for row in rows) else 1
