# Releasing ScummBucket for Windows

A release is a portable ZIP, `ScummBucket-<version>-windows-x64.zip`, holding one folder:

| File | What it is |
| --- | --- |
| `ScummBucket.exe` | The Workbench (no console window) |
| `scummbucket-cli.exe` | The command-line tools, including `self-check` |
| `_internal\` | Python 3.12, Tk, Pillow, fonttools and ScummBucket itself (with its `.py` sources, which key the compiled-room cache) |
| `BUILD-INFO.json` | Version, source commit, build toolchain, self-check result and the SHA-256 of every file |
| `CHANGELOG.md`, `README-RELEASE.txt` | What changed; how to start it |

Unzip anywhere and run `ScummBucket.exe`. No Python installation is needed. Settings and caches
stay in `%LOCALAPPDATA%\ScummBucket`, shared with source checkouts. A release contains no game data;
the build fails if any game file or game-derived media is in the folder.

## Version numbers

- The version is written in one place: `__version__` in `scummbucket/__init__.py`. `pyproject.toml`
  reads it (`dynamic = ["version"]`); the Workbench title bar, `--version`, export provenance
  (`scene-provenance.json`) and `BUILD-INFO.json` show it.
- Form: `MAJOR.MINOR.PATCH`, with `aN`, `bN` or `rcN` for test builds (PEP 440, e.g. `0.2.0rc1`).
  While the major number is 0, a minor step may change saved formats; a patch step only fixes.
- Tags are `v<version>` (e.g. `v0.1.0`), on `main` only, created by the owner.
- `CHANGELOG.md` has one `## [<version>] - YYYY-MM-DD` section per release and an `## [Unreleased]`
  section for work merged since.

## Making a release (owner)

1. On a branch: set `__version__`, move the `Unreleased` notes into a dated section for it, open a
   pull request. The Windows release workflow builds and smoke-tests it on the PR.
2. Merge into `main` (owner approval).
3. Tag the merge commit and push the tag:
   `git tag -a v0.1.0 -m "ScummBucket 0.1.0"` then `git push origin v0.1.0`.
4. The workflow checks the tag equals `v<version>` and the changelog section is dated, runs the
   unit tests, builds, smoke-tests and creates a **draft** GitHub release with the ZIP and its
   `.sha256`. Pre-release versions are marked pre-release.
5. Download the draft's ZIP, check it on your machine (below), then press Publish on GitHub.
   Nothing is published without that step.

## Building locally

From a clean checkout on Windows, with Python 3.12 (python.org build, which includes Tk):

```powershell
pwsh -File packaging\windows\build_release.ps1 -OutputDir F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\releases
```

The script refuses uncommitted changes (`-AllowDirty` builds anyway and marks the commit `-dirty`),
creates a fresh virtual environment, installs the toolchain from
`packaging/windows/requirements-build.txt` with `--require-hashes`, runs the unit tests
(`-SkipTests` skips them), freezes with PyInstaller (`packaging/windows/scummbucket.spec`) and
hands the folder to `packaging/windows/package_release.py`, which:

1. refuses the build if the folder holds game files (`.000`, `.001`, `.lfl`, `.pak`, …) or media
   (`.png`, `.wav`, `.ttf`, …) outside Tcl/Tk's own data folders;
2. runs the frozen `scummbucket-cli.exe --version` (must equal the version) and `self-check --json`
   (every module imports, bundled data present, Pillow, fonttools and Tk load);
3. writes `BUILD-INFO.json`, then the ZIP with sorted entries and the source commit's timestamp,
   then `<zip>.sha256`. An existing ZIP is never overwritten.

Default output folder: `dist\` in the checkout (ignored by git).

## Checking a release on your machine

```powershell
Get-FileHash ScummBucket-0.1.0-windows-x64.zip   # compare with the .sha256 file
.\ScummBucket-0.1.0\scummbucket-cli.exe self-check
.\ScummBucket-0.1.0\ScummBucket.exe
```

Then import a game and open a room, play a sound and run one export. The hosted build cannot do
these: it has no game files.

## CI rules this follows

`.github/workflows/windows-release.yml` runs on `windows-latest` only. Pull requests that touch
packaging build without tests (the regular test workflow covers them) and upload nothing. Manual
runs upload only when "upload" is ticked. Tag runs upload the ZIP to pass it to the draft-release
job. Every upload expires after 3 days, and after a successful upload the retention job keeps only
the three newest successful `scummbucket-windows-portable` artifacts, re-checking each artifact's
name before deleting it and printing a ledger ([incident policy](ACTIONS_INCIDENT_2026-11-11.md)).
Release attachments hold the ZIP and checksum only.

## Not done yet

- **Installer**: there is no `.exe`/`.msi` installer (Start menu entry, uninstaller). The portable
  ZIP needs none; an installer can be added on top of the same folder (Inno Setup or WiX).
- **Code signing**: the programs are unsigned, so Windows SmartScreen warns on first start
  ("More info › Run anyway"). Signing needs a certificate the owner buys.
- **Licence**: the repository has no licence file, so the release states none.
- **Bit-for-bit rebuilds**: entry order and timestamps in the ZIP are fixed and the toolchain is
  hash-pinned, but PyInstaller's executables are not guaranteed byte-identical between builds;
  `BUILD-INFO.json` records the hashes of each build.
