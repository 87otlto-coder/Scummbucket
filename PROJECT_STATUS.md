# ScummBucket status — 13 December 2026

**Current focus: the Creative Workbench, driven by script evidence. Overall project incomplete.**
Editions in scope: *The Secret of Monkey Island*, DOS VGA floppy (SCUMM v4) and *Monkey Island 2:
LeChuck's Revenge*, DOS VGA (SCUMM v5), both imported from the owner's original files. The MI2
Special Edition is parked (opt-in only, 11 December 2026). No other edition, platform or general SCUMM script
interpreter is claimed.

## Where the work is

| Line | State |
| --- | --- |
| `integration/research-into-workbench` | The working line. Research and Workbench branches merge here after owner review. |
| `main` | Integration was merged into `main` on 11 December 2026 (pull request #34, merge commit `ede7556`), at the owner's instruction, as a project milestone. |
| Pull request #34 | Merged. |
| Pull requests #17–#22 and #25–#33 | Closed on 13 December 2026 as superseded: every commit on their branches is reachable from `main` (checked with `git rev-list`). The branches are kept. Pull request #8 was not checked and is unchanged. |
| Stack merge, 13 December 2026 | Pull requests #37 (faithful room compilation), #38 (Create export, fonts, music cues), #39 (Special Edition pak import) and #40 (Create layout, audio formats), plus the palette fix, merged into `main` with merge commits (no squash). Restore point: branch `backup/main-before-stack-merge-20261213` at `dcb3c77`. Not yet tried on Windows by the owner when merged: Render with cues and the stitched sequence on real renders, real sound playback, MP4 and MP3 export with ffmpeg, the pak import on a fresh machine. |
| BigR adapters, 13 December 2026 | Removed: `bigr_export.py`, `bigr_animation_export.py`, their tests and docs, and the BigR build steps in CI. They were never exposed in the Workbench, and the Export tab's nearest-neighbour upscale covers the same need. Recover them from the commit before this change (`6aae9a0`) if ever wanted. Older research notes still mention BigR as a record. |
| `fix/import-cache-permissions`, `fix/mi2se-export-parse` | Not yet in integration (2 and 1 commits). |

## Supported game versions

| Game | Release | Status |
| --- | --- | --- |
| The Secret of Monkey Island | DOS VGA floppy, SCUMM v4 | Verified with the owner's files |
| Monkey Island 2: LeChuck's Revenge | DOS VGA, SCUMM v5 | Verified with the owner's files |
| Monkey Island 2: LeChuck's Revenge | Classic files inside the Steam Special Edition's `monkey2.pak` | Byte-identical to the owner's DOS VGA files (SHA-256, owner, 13 December 2026); opened through the pak reader ([format note](docs/research/KAPL_PAK_FORMAT_20261213.md)) |
| The Secret of Monkey Island | Steam Special Edition `monkey1.pak` | Not supported: a different release (SCUMM v5-layout `monkey1.000/.001`, not the floppy v4 files); [report](docs/research/MI1_SE_PAK_REPORT_20261213.md) |

Every other release, language and platform is untested. Special Edition media stays parked.

## What the Workbench does now

- **Import**: "Import game files…" reads the original game folder or ZIP with a progress bar, and
  builds the catalogue, room-object inventory and costume motion. Portable catalogues and compiled
  scenes are under Advanced.
- **Explore**: every room, costume, object, sound, script and font, searchable and classified.
  Costumes preview with the engine's init and stand layering in their storage room's palette.
  Music shows the matching AdLib and MT-32 versions.
- **Native audio** (11 December 2026, branch `feat/native-audio-from-game-files`, pushed as
  `claude/project-thread-7xm11b`): **Native audio ▾ › Render native audio for this library**
  renders every AdLib, MT-32 and PC-speaker sound of a game-files library with the game's own
  instruments, then attaches the renders on every load. On the owner's machine MI1 has 191 native
  renders and 8 silent by design; MI2 has 399 native and 2 silent by design; neither has any
  unsupported. General MIDI previews are hidden where a native render exists. The Special Edition
  is parked behind an opt-in ([docs/NATIVE_AUDIO.md](docs/NATIVE_AUDIO.md),
  [docs/SPECIAL_EDITION_PARKED.md](docs/SPECIAL_EDITION_PARKED.md)).
- **MI1 sound names, rooms and loops** (11 December 2026): every MI1 sound has a name from the game
  data (music pairs share a name; effects are named after the rooms whose scripts start them), all
  `suggested` except the owner-verified main theme, with the evidence in
  [docs/research/MI1_SOUND_CLASSIFICATION_20261211.md](docs/research/MI1_SOUND_CLASSIFICATION_20261211.md).
  In the By room view each room lists the sounds it starts ("Sounds started here"; 81 sounds tied to 37
  rooms). The 24 pieces the game loops (12 AdLib, 12 MT-32) play as seamless loops, with the loop points
  derived from the game data and checked against the renders. The 6 effects nothing starts and the 15
  empty sound slots are hidden by default (Tools › Show unused sounds and empty slots).
- **Export audio from Explore** (24 December 2026): Export audio… on the selected sound, or right-click it,
  writes WAV, FLAC, OGG or MP3 with no Create scene. MI1 pieces with known loop points can be exported as
  one seamless loop. Not yet tried on Windows by the owner.
- **Explorer layout** (11 December 2026): opens maximized; rarely used commands (Validate library,
  Coverage, Native audio, Link room ZIP, Costume palette, Studio, Review classifications) are in one
  **Tools ▾** menu; Room layers and Soundfonts open as closeable side panels; sort by name, type or
  room; double-click an asset to play it; Loop checkbox; mouse-wheel zoom and middle-button pan on
  the preview; rooms open on their assembled preview when they have one.
- **Soundfonts and piano roll** (11 December 2026): Tools › Soundfonts… registers `.sf2` files and
  FluidSynth (an external program; no synthesizer code is in the project). Each registered font adds
  an alternative rendition of a sound's MIDI notes to its preview list; it re-voices the notes and is
  not the chip ([docs/SOUNDFONTS.md](docs/SOUNDFONTS.md)). Sounds with a MIDI version show a piano roll
  with a playhead and loop markers.
- **Assembled rooms**: a room's objects in a typical, as-entered or complete arrangement, with
  - script-backed object sequences (including counted-loop flipbooks and restarted one-shots);
  - actors placed by the room's scripts, scaled and depth-masked by the walk box under their
    feet, moved onto the nearest box when placed outside every box, and settled at their last walk;
  - a **room phase** picker from the story variables the scripts test;
  - MI1 colour cycling, the game's camera range when the evidence has it, and per-room
    corrections from research (MI1 rooms 15, 36 and 60);
  - Room layers to switch every object and actor on or off, and export of the current frame (PNG)
    or the loop (GIF).
- **Create**: compose scenes from rooms, objects and costumes with keyframes.
- **Create export, fonts and music cues** (12 December 2026, merged into main with the stack; was pull request 38):
  - Export tab: start/end window (or the loop region), nearest-neighbour upscale, crop, solo layer or
    group, PNG sequence, GIF, sprite sheet with JSON, MP4 through an external ffmpeg (with the scene's
    audio), and compiled scene ZIP format 5 (flips, size keys, time window). Every export writes a
    `scene-provenance.json`.
  - Font Studio: font packages (`.sbfont.json`) with a suggested ASCII map, metrics, user kerning,
    BMFont export, glyph editing and atlas import. Create: text layers in a game font (colour, anchor,
    wrap, typewriter reveal), saved in projects. The fonts store no baseline and no kerning.
  - Music cues: Tools › Music cues › Render with cues writes a `.cues.json` beside a native render
    (MI2 decoded markers and hooks, observed jumps, loops; MI1 loop points; room starts) and exports
    WAVs with cue/smpl chunks. Stitched room sequence (MI2 Woodtick village only) joins the Woodtick
    preset's rendered themes and bridges as a resumable job ([design note](docs/MI2_MUSIC_STITCHING_DESIGN_20261212.md)).
  - Create audio: WAV tracks on the timeline with cue marks, preview with the picture (Windows),
    mixed WAV with cues, audio in MP4, and audio-only (blank) scenes.
- **Special Edition pak import** (13 December 2026, merged into main with the stack; was pull request 39): Import game files and every game-input command
  accept `monkey2.pak` or the Steam MI2 SE folder. Only the classic DOS files are copied out, to
  `%LOCALAPPDATA%\ScummBucket\pak-classic`, with a provenance record. `pak-list` and `pak-extract`
  list and copy them. Run on the owner's real pak on 13 December: both classic files match, inspect succeeds.
- **Create layout and audio formats** (13 December 2026, merged into main with the stack; was pull request 40): Create's right-hand column is in collapsible sections
  (Layer properties, Camera, Audio tracks) with "Only one section open at a time" on by default, and
  remembers them per scene kind; audio-only scenes open on Audio tracks. The Export tab scrolls and
  no longer clips at narrow widths or 150 % scaling. Export mixed audio… writes WAV, FLAC, OGG or MP3
  (the last three through the external ffmpeg, with chapters and a `.cues.json`); the stitched
  sequence can also write one of those.
- **Other games** (24 December 2026, game files only since 26 December): Import game files… › Other games loads the
  separate ScummBucketBridge folder and opens Mortal Kombat 1, 2 and 3, Super Mario Bros., Super Mario Bros. 3 and Tetris (Tengen) from their original files
  ([docs/BRIDGE_PLUGIN.md](docs/BRIDGE_PLUGIN.md)).
- **One entry per game** (27 December 2026): importing a game again replaces its entry in the game list; scenes still
  open with the library they were made with ([docs/LIBRARY_LIST.md](docs/LIBRARY_LIST.md)).
- **Doom WAD importer** (29 December 2026, draft pull request, not merged): Import game files… also opens a Doom, Doom II or
  Freedoom `.wad`: named pictures and sprites, sounds, music and wall textures. With `DOOM2.EXE` beside the WAD the animations
  have the game's own order and speed, and songs can play with the WAD's AdLib instruments. Checked with the owner's Doom II 1.9
  and Freedoom on Linux; the owner tried the first version on Windows. Doom (1) is not checked ([docs/DOOM_WAD.md](docs/DOOM_WAD.md)).
- **Owner reviews**: costume identifications in `scummbucket/curated_semantics.json`, 30 by the
  owner so far (25 MI1, 5 MI2), each with its script evidence.

The full capability list, with evidence level and what is deferred, is in
[docs/FEATURE_REGISTER.md](docs/FEATURE_REGISTER.md).

## Script evidence

`python -m scummbucket object-states <game folder or ZIP> --descumm <descumm.exe>` disassembles every
script of a game with ScummVM Tools' descumm and writes `object-states.json` to the Workbench settings
folder. It records object, actor, sound, camera and walk operations at descumm-verified instruction
starts, their conditions (guards), counted loops, variable writers, external operations and phase
variables. Both games disassemble without failures and agree with descumm on every decoded
instruction except a small number of nested expression opcodes (57 of 14,803 in MI1, 69 of 29,976 in
MI2). Everything it produces is SCRIPT-STATIC ALIGNED unless a note says otherwise; nothing in it is
observed at runtime. Rebuild it after evidence changes (the camera decoder of 8 December needs a
rebuild before the Workbench can show camera ranges).

## Validation

| Check | Result |
| --- | --- |
| Owner's local Windows suite (11 December, integration at `28e797f`) | 956 run, 24 skipped, 0 failed |
| Owner's local Windows suite (9 December, integration at `3a2c709`) | 885 run, 24 skipped, 0 failed |
| Hosted Windows CI (pull request #34, integration at `3a2c709`, 9 December) | 885 run, 23 skipped, 0 failed. The one failure in every run since 6 December was a test comparing the runner's short temp path (`RUNNER~1`) with its expanded form; fixed in `5ac1bab`. |
| Assembled-room sweep | All 274 room kits of both games build with and without a phase and external actors (cloud check, 8 December). |
| Native recaptures (6 December) | Room 24 RNG 64/64 and Rooms 7, 24, 35 independent Z-planes (215 frames) with zero mismatches; Room 7 navigation export 1,149 frames exact. |

## Open gates and known gaps

- **Room 7 scale phase**: four frames (1273 in the actor-state replay; 128, 129 and 332 in the
  holdout) differ because the engine recomputes Guybrush's scale between the two observations. The
  strict full-recording gate is not met.
- **Runtime confirmation**: room phases, object sequences, actor placement and the MI1 room
  corrections are read from scripts, not observed. A ScummVM debugger session (`room N`) or capture
  is the way to confirm them; an attempt on 8 December could not reach the debugger console.
- **Frame length**: the 100 ms frame (6 jiffies) is RUNTIME OBSERVED for MI2 Room 7 only; elsewhere,
  and for MI1, it is AUTHORED. Palette cycle cadence for MI1 is also AUTHORED (90 ms).
- **Rooms the scripts build** (MI1 39 and 58, 17 MI2 rooms) show their pieces at stored positions.
- **Click-to-play**: object verb handlers are in the evidence but the Workbench does not play them.
- **Audio**: MI1 and MI2 play native renders made by an external ScummVM build (see
  [docs/NATIVE_AUDIO.md](docs/NATIVE_AUDIO.md)); none of ScummVM's tables or code is copied. Sounds
  that scripts start by variable, and costume-driven sound commands, were not traced, so "unused"
  means no fixed-number start was found. MI1 effect names are suggestions, not owner-verified. Piano-roll
  timing comes from the MIDI conversion and can differ slightly from a chip capture. The soundfont
  render path has had one real-world test only (the renderer must be the x64 FluidSynth build on x64
  Windows).
- **Music stitching** covers only the nine rendered Woodtick village transitions; other MI2 areas
  are not stitched with a game rule, and MI1 has no stitching (plain stop/start). The stitched job and
  Render with cues have not yet been run on the owner's machine against real renders.
- **Documentation**: research findings from before 7 December are summarised in the feature
  register's earlier-findings section; the research notes remain the detailed record.

## Working rules

Develop on a new branch from integration; the owner merges into integration. Claude proposes when integration should go into `main`, and merges it once the owner approves.
Run the full suite before every push. CI uses Windows runners only (see
[docs/ACTIONS_INCIDENT_2026-11-11.md](docs/ACTIONS_INCIDENT_2026-11-11.md)). Never modify the
original game files, and keep game data, captures and remaster audio off GitHub. ScummVM source is
read for semantics and cited, not copied. Evidence labels: ARCHIVE DECODED, ENGINE-SOURCE BACKED,
SCRIPT-STATIC ALIGNED, RUNTIME OBSERVED, ACCEPTED (OWNER), UNKNOWN, AUTHORED.

Local layout on the owner's machine: source `F:\Dev\SCUMMBUCKET\SOURCE\ScummBucket`, private fixtures
and tools in the sibling `FIXTURE` and `TOOLS` folders, Workbench settings and evidence under
`%LOCALAPPDATA%\ScummBucket`.

The project status as of 16 November 2026 (P4 research: Room 7 complete-state replay, COST corpus,
selector initialisation) is in the history of this file and in `docs/research/P4_*`.
