"""Check and package a frozen ScummBucket folder into the versioned Windows release ZIP.

Run by build_release.ps1 after PyInstaller. Each step stops the build on failure:

1. guard     refuse the build if any game data or game-derived output is in the folder;
2. smoke     run the frozen scummbucket-cli: --version must match, self-check must pass;
3. package   add release notes and BUILD-INFO.json (per-file SHA-256), write
             ScummBucket-<version>-windows-x64.zip with sorted entries and a fixed
             timestamp (the source commit's time), and its .sha256 file.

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
import zipfile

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


def write_zip(folder, archive, *, top, commit_time):
    """Sorted entries, fixed timestamps, so the archive layout is identical for identical inputs."""
    stamp = time.gmtime(max(commit_time, 315532800))[:6]  # ZIP cannot store dates before 1980
    partial = archive.with_name(archive.name + ".partial")
    with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in release_files(folder):
            info = zipfile.ZipInfo(f"{top}/{path.relative_to(folder).as_posix()}", date_time=stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            bundle.writestr(info, path.read_bytes())
    partial.replace(archive)
    checksum = sha256(archive)
    archive.with_name(archive.name + ".sha256").write_text(f"{checksum} *{archive.name}\n", encoding="ascii")
    return checksum


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--folder", type=Path, required=True, help="PyInstaller output folder (ScummBucket)")
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--commit-time", type=int, required=True, help="Commit time, Unix seconds")
    parser.add_argument("--notes", type=Path, nargs="*", default=[], help="Files copied into the release folder")
    parser.add_argument("--toolchain", type=Path, help="JSON from pip's inspection of the build environment")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--skip-smoke", action="store_true", help="Only for tests of this script")
    args = parser.parse_args(argv)

    archive = args.output_dir / f"ScummBucket-{args.version}-windows-x64.zip"
    if archive.exists():
        print(f"ERROR RELEASE_EXISTS: {archive} already exists; nothing was overwritten", file=sys.stderr)
        return 2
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
    args.output_dir.mkdir(parents=True, exist_ok=True)
    checksum = write_zip(args.folder, archive, top=f"ScummBucket-{args.version}", commit_time=args.commit_time)
    print(f"Wrote {archive} ({archive.stat().st_size:,} bytes, {len(info['files']) + 1} files)")
    print(f"SHA-256 {checksum}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
