# Changelog

All notable changes to ScummBucket. Versions follow `MAJOR.MINOR.PATCH` (with `aN`, `bN` or `rcN`
for test builds); the version is written only in `scummbucket/__init__.py`. Each release is tagged
`v<version>` and built by the Windows release workflow ([docs/RELEASING.md](docs/RELEASING.md)).

Supported editions: *The Secret of Monkey Island* DOS VGA floppy (SCUMM v4) and *Monkey Island 2:
LeChuck's Revenge* DOS VGA (SCUMM v5), imported from the owner's own game files. ScummBucket ships
no game data; every asset comes from the files you import.

## [Unreleased]

## [0.1.0] - not yet released

First versioned Windows release: a setup program, `ScummBucket-0.1.0-setup.exe`, that installs
`ScummBucket.exe` (the Workbench) and `scummbucket-cli.exe` (the command-line tools) for your user
account, with a Start menu entry and an uninstaller. No Python installation is needed.

### Release and packaging
- One version source (`scummbucket/__init__.py`), shown in the Workbench title bar, by
  `--version`, in export provenance and in the release's `BUILD-INFO.json`.
- `scummbucket self-check` (and `scummbucket-cli.exe self-check`) checks that an installation has
  all of its modules, bundled data and libraries. It reads no game files.
- Windows build (`packaging/windows/build_release.ps1`) with a hash-pinned toolchain, a
  game-data guard, a smoke test of the frozen program and an Inno Setup installer; CI installs it,
  starts the Workbench and uninstalls it on every build.

### What the Workbench does in this release
- **Import** the original game folder or ZIP (and the classic files inside the MI2 Special
  Edition's `monkey2.pak`) into a catalogue with room-object inventory and costume motion.
- **Explore** every room, costume, object, sound, script and font, searchable and classified, with
  costume previews, assembled rooms (script-backed object sequences, actors on walk boxes, room
  phases, MI1 colour cycling) and Room layers.
- **Native audio**: renders AdLib, MT-32 and PC-speaker sounds with the game's own instruments
  through an external ScummVM build; MI1 sound names, rooms and seamless loops; soundfont
  renditions and a piano roll.
- **Create**: compose scenes from rooms, objects, costumes, text in game fonts and audio tracks,
  with keyframes and collapsible side panels.
- **Export**: PNG sequence, GIF, sprite sheet with JSON, MP4 (external ffmpeg), mixed audio as
  WAV, FLAC, OGG or MP3, compiled scene ZIP, with a `scene-provenance.json` for every export.
- **Font Studio**: font packages, glyph editing, BMFont export, and Windows-installable `.ttf`
  files for one font or all fonts of a game.

### Known limitations
See [PROJECT_STATUS.md](PROJECT_STATUS.md) ("Open gates and known gaps"). In short: room phases,
object sequences and actor placement come from scripts and are not runtime-observed; frame length
outside MI2 Room 7 is AUTHORED; music stitching covers the MI2 Woodtick village only; ffmpeg,
FluidSynth, descumm and the ScummVM audio renderer are external programs you install yourself.
