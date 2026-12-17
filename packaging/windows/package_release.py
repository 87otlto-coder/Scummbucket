"""Check a frozen ScummBucket folder before the installer is built, and checksum the result.

Run by build_release.ps1. `prepare` runs after PyInstaller; each step stops the build on failure:

1. guard     refuse the build if any game data or game-derived output is in the folder;
2. smoke     run the frozen scummbucket-cli: --version must match, self-check must pass;
3. describe  add release notes and BUILD-INFO.json (source commit, toolchain, per-file SHA-256),
             which the installer then installs with the programs.

`checksum` writes <setup>.sha256 once Inno Setup has built the installer.

Standard library only, so it runs before or without the app's own dependencies.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

# Original game files and media the app produces from them. A release contains code only.
FORBIDDEN_SUFFIXES = {
    ".000", ".001", ".lfl", ".lec", ".pak", ".sou", ".mon", ".bun", ".la0", ".la1", ".la2",
    ".rom", ".gra", ".sog", ".sfx", ".mid", ".midi", ".wav", ".flac", ".ogg", ".mp3", ".mp4",
    ".webm", ".gif", ".png", ".ttf", ".otf", ".sf2",
}
# Tcl/Tk's own images (dialog icons and the like) are the only media a release may hold.
ALLOWED_LIBRARY_DIRS = ("_internal/_tcl_data/", "_internal/_tk_data/", "_internal/tcl8/")
FORBIDDEN_NAMES = {"monkey.000", "monkey.001", "monkey2.000", "monkey2.001", "000.lfl"}


class ReleaseError(RuntimeError):
    pass


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def release_files(folder):
    folder = Path(folder)
    return sorted((p for p in folder.rglob("*") if p.is_file()), key=lambda p: p.relative_to(folder).as_posix())


def guard_no_game_data(folder):
    """Return the relative paths that look like game data; the build fails on any."""
    folder = Path(folder)
    found = []
    for path in release_files(folder):
        relative = path.relative_to(folder).as_posix()
        if relative.startswith(ALLOWED_LIBRARY_DIRS):
            continue
        if path.suffix.lower() in FORBIDDEN_SUFFIXES or path.name.lower() in FORBIDDEN_NAMES:
            found.append(relative)
    return found


def smoke_test(cli, version):
    """Run the frozen command-line program; return the parsed self-check report."""
    shown = subprocess.run([str(cli), "--version"], capture_output=True, text=True, timeout=120)
    if shown.returncode != 0 or shown.stdout.strip() != f"ScummBucket {version}":
        raise ReleaseError(f"--version printed {shown.stdout.strip()!r} (exit {shown.returncode}); "
                           f"expected 'ScummBucket {version}'. {shown.stderr.strip()}")
    checked = subprocess.run([str(cli), "self-check", "--json"], capture_output=True, text=True, timeout=300)
    try:
        report = json.loads(checked.stdout)
    except ValueError:
        raise ReleaseError(f"self-check printed no report (exit {checked.returncode}): {checked.stderr.strip()}")
    failed = [f"{row['check']}: {row['detail']}" for row in report["checks"] if not row["ok"]]
    if checked.returncode != 0 or failed or not report.get("frozen"):
        raise ReleaseError("self-check failed in the frozen build: " + ("; ".join(failed) or "not frozen"))
    return report


def build_info(folder, *, version, commit, commit_time, toolchain, self_check):
    folder = Path(folder)
    return {
        "product": "ScummBucket",
        "version": version,
        "source_commit": commit,
        "source_commit_time_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(commit_time)),
        "platform": "windows-x64",
        "build_python": platform.python_version(),
        "toolchain": toolchain,
        "contains_game_data": False,
        # The build folder's path differs per build and says nothing about the release.
        "self_check": {key: value for key, value in self_check.items() if key != "executable"},
        "files": [{"path": p.relative_to(folder).as_posix(), "bytes": p.stat().st_size, "sha256": sha256(p)}
                  for p in release_files(folder) if p.name != "BUILD-INFO.json"],
    }


def write_checksum(path):
    """Write <file>.sha256 beside a release file (the format Get-FileHash users compare by eye)."""
    path = Path(path)
    checksum = sha256(path)
    path.with_name(path.name + ".sha256").write_text(f"{checksum} *{path.name}\n", encoding="ascii")
    return checksum


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    prepare = sub.add_parser("prepare", help="Guard, smoke-test and describe the frozen folder")
    prepare.add_argument("--folder", type=Path, required=True, help="PyInstaller output folder (ScummBucket)")
    prepare.add_argument("--version", required=True)
    prepare.add_argument("--commit", required=True)
    prepare.add_argument("--commit-time", type=int, required=True, help="Commit time, Unix seconds")
    prepare.add_argument("--notes", type=Path, nargs="*", default=[], help="Files copied into the folder")
    prepare.add_argument("--toolchain", type=Path, help="JSON from pip's inspection of the build environment")
    prepare.add_argument("--skip-smoke", action="store_true", help="Only for tests of this script")
    checksum = sub.add_parser("checksum", help="Write <file>.sha256 for a finished release file")
    checksum.add_argument("file", type=Path)
    args = parser.parse_args(argv)

    if args.command == "checksum":
        print(f"SHA-256 {write_checksum(args.file)}  {args.file.name}")
        return 0
    leaked = guard_no_game_data(args.folder)
    if leaked:
        print("ERROR GAME_DATA_IN_RELEASE: " + ", ".join(leaked), file=sys.stderr)
        return 2
    try:
        report = {"skipped": True} if args.skip_smoke else smoke_test(
            args.folder / ("scummbucket-cli.exe" if sys.platform == "win32" else "scummbucket-cli"), args.version)
    except (ReleaseError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"ERROR SMOKE_TEST_FAILED: {exc}", file=sys.stderr)
        return 2
    for note in args.notes:
        (args.folder / note.name).write_bytes(note.read_bytes())
    toolchain = json.loads(args.toolchain.read_text(encoding="utf-8")) if args.toolchain else {}
    info = build_info(args.folder, version=args.version, commit=args.commit, commit_time=args.commit_time,
                      toolchain=toolchain, self_check=report)
    (args.folder / "BUILD-INFO.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print(f"Checked {len(info['files'])} files: no game data, self-check passed; wrote BUILD-INFO.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
