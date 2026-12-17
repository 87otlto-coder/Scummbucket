# Releasing ScummBucket for Windows

A release is one setup program, `ScummBucket-<version>-setup.exe` (Inno Setup), and its
`.sha256` file. The owner chose an installer only, with no portable ZIP (17 December 2026).

What the installer does:

- installs for the current user without administrator rights, by default into
  `%LOCALAPPDATA%\Programs\ScummBucket` (the setup offers an all-users install if you prefer);
- adds a Start menu entry (a desktop shortcut is an unticked option) and an entry in Windows
  Settings › Apps for uninstalling;
- upgrades an earlier version in place (same Windows AppId), replacing its bundled libraries;
- leaves `%LOCALAPPDATA%\ScummBucket` (settings, imported libraries, caches) untouched, also on
  uninstall. That folder is shared with source checkouts.

What it installs:

| File | What it is |
| --- | --- |
| `ScummBucket.exe` | The Workbench (no console window) |
| `scummbucket-cli.exe` | The command-line tools, including `self-check` |
| `_internal\` | Python 3.12, Tk, Pillow, fonttools and ScummBucket itself (with its `.py` sources, which key the compiled-room cache) |
| `BUILD-INFO.json` | Version, source commit, build toolchain (including Inno Setup), self-check result and the SHA-256 of every file |
| `CHANGELOG.md`, `README-RELEASE.txt` | What changed; how to start and uninstall it |

No Python installation is needed. A release contains no game data: the build fails if any game
file or game-derived media is in the folder.

## Version numbers

- The version is written in one place: `__version__` in `scummbucket/__init__.py`. `pyproject.toml`
  reads it (`dynamic = ["version"]`); the Workbench title bar, `--version`, export provenance
  (`scene-provenance.json`), the installer, the Windows Apps list and `BUILD-INFO.json` show it.
- Form: `MAJOR.MINOR.PATCH`, with `aN`, `bN` or `rcN` for test builds (PEP 440, e.g. `0.2.0rc1`).
  While the major number is 0, a minor step may change saved formats; a patch step only fixes.
- Tags are `v<version>` (e.g. `v0.1.0`), on `main` only, created by the owner.
- `CHANGELOG.md` has one `## [<version>] - YYYY-MM-DD` section per release and an `## [Unreleased]`
  section for work merged since.

## Making a release (owner)

1. On a branch: set `__version__`, move the `Unreleased` notes into a dated section for it, open a
   pull request. The Windows release workflow builds the installer and tests it on the PR.
2. Merge into `main` (owner approval).
3. Tag the merge commit and push the tag:
   `git tag -a v0.1.0 -m "ScummBucket 0.1.0"` then `git push origin v0.1.0`.
4. The workflow checks the tag equals `v<version>` and the changelog section is dated, runs the
   unit tests, builds, tests the installer and creates a **draft** GitHub release with the setup
   program and its `.sha256`. Pre-release versions are marked pre-release.
5. Download the draft's setup program, check it on your machine (below), then press Publish on
   GitHub. Nothing is published without that step.

## Building locally

From a clean checkout on Windows, with Python 3.12 (python.org build, which includes Tk) and
[Inno Setup 6](https://jrsoftware.org/isinfo.php):

```powershell
pwsh -File packaging\windows\build_release.ps1 -OutputDir F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\releases
```

The script refuses uncommitted changes (`-AllowDirty` builds anyway and marks the commit `-dirty`),
finds `ISCC.exe` (PATH, the usual Inno Setup 6 folders, or `-Iscc <path>`), creates a fresh virtual
environment, installs the toolchain from `packaging/windows/requirements-build.txt` with
`--require-hashes`, runs the unit tests (`-SkipTests` skips them) and freezes with PyInstaller
(`packaging/windows/scummbucket.spec`). Then `packaging/windows/package_release.py prepare`:

1. refuses the build if the folder holds game files (`.000`, `.001`, `.lfl`, `.pak`, …) or media
   (`.png`, `.wav`, `.ttf`, …) outside Tcl/Tk's own data folders;
2. runs the frozen `scummbucket-cli.exe --version` (must equal the version) and `self-check --json`
   (every module imports, bundled data present, Pillow, fonttools and Tk load);
3. writes `BUILD-INFO.json` into the folder.

Inno Setup (`packaging/windows/scummbucket.iss`) then builds the setup program and
`package_release.py checksum` writes `<setup>.sha256`. An existing setup program is never
overwritten. `-NoInstaller` stops after the checked folder. Default output folder: `dist\` in the
checkout (ignored by git).

`packaging/windows/test_installer.ps1` installs a setup program silently into a temporary folder,
checks the files, Start menu entry and Apps entry, runs the installed `self-check`, starts the
Workbench for 20 seconds with temporary settings (it must keep running and log no error), then
uninstalls and checks everything is gone except `%LOCALAPPDATA%\ScummBucket`. It refuses to run
where ScummBucket is already installed, so it is meant for CI, not your own machine.

## Checking a release on your machine

```powershell
Get-FileHash ScummBucket-0.1.0-setup.exe   # compare with the .sha256 file
```

Run the setup program, then start ScummBucket from the Start menu, import a game, open a room,
play a sound and run one export. The hosted build cannot do these: it has no game files.
`scummbucket-cli.exe self-check` in the install folder checks the installation itself.

## CI rules this follows

`.github/workflows/windows-release.yml` runs on `windows-latest` only (its image includes Inno
Setup 6). Pull requests that touch packaging build and test the installer without the unit tests
(the regular test workflow covers them) and upload nothing. Manual runs upload only when "upload"
is ticked. Tag runs upload the installer to pass it to the draft-release job. Every upload expires
after 3 days, and after a successful upload the retention job keeps only the three newest
successful `scummbucket-windows-installer` artifacts, re-checking each artifact's name before
deleting it and printing a ledger ([incident policy](ACTIONS_INCIDENT_2026-11-11.md)). Release
attachments hold the setup program and checksum only.

## Not done yet

- **Code signing**: the setup program and the programs are unsigned, so Windows SmartScreen warns
  on first start ("More info › Run anyway"). Signing needs a certificate the owner buys.
- **Licence**: the repository has no licence file, so the installer shows no licence page.
- **Bit-for-bit rebuilds**: the toolchain is hash-pinned, but PyInstaller's executables and the
  setup program are not guaranteed byte-identical between builds; `BUILD-INFO.json` records the
  hashes of each build.
