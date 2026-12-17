ScummBucket for Windows (64-bit)
================================

Start the Workbench:    ScummBucket.exe
Command-line tools:     scummbucket-cli.exe --help
Check this copy:        scummbucket-cli.exe self-check

Keep the whole folder together: the programs use the _internal folder beside them. No Python
installation is needed. Unzip to any folder you can write to; there is no installer, and
nothing is written outside the folder except your settings and caches in
%LOCALAPPDATA%\ScummBucket (shared with source checkouts of ScummBucket).

This release contains no game data. Import your own game files from the Workbench
(Import game files...). Supported: The Secret of Monkey Island DOS VGA floppy and
Monkey Island 2: LeChuck's Revenge DOS VGA (also the classic files inside the MI2 Special
Edition's monkey2.pak).

Optional external programs, installed separately: ffmpeg (MP4, FLAC, OGG, MP3), FluidSynth
(soundfont renditions), ScummVM Tools' descumm (script evidence) and the ScummVM audio renderer
(native audio). See the documentation in the source repository.

BUILD-INFO.json lists the version, the source commit, the build toolchain and the SHA-256 of
every file in this folder. CHANGELOG.md lists what changed.
