# Music labels and playback (MI2 DOS)

`scummbucket music-labels` builds a local index that gives Monkey Island 2 DOS sound slots
readable names and makes them playable in the Workbench. Game data, remaster audio and the
generated index all stay on your machine; nothing here is committed.

> **11 December 2026:** Special Edition naming and playback are parked
> ([SPECIAL_EDITION_PARKED.md](SPECIAL_EDITION_PARKED.md)). By default the Workbench names every sound
> from the game files (sound number, the rooms or global scripts that start it) and ignores the Special
> Edition fields below unless the opt-in is on. Native playback: [NATIVE_AUDIO.md](NATIVE_AUDIO.md).

## What it uses

| Input | Role | Evidence label |
|---|---|---|
| MI2 DOS game (`MONKEY2.000/.001`) | Room names (RNAM), native ROL/ADL MIDI renditions | ARCHIVE DECODED |
| Script relationship catalogue (`--scripts`) or `--descumm` | Which room or global script starts each sound | SCRIPT-STATIC ALIGNED |
| Special Edition cue map CSV (`--cue-map`) | Names such as `mx177_SE_FatCreepBridge_lp` | names are AUTHORED by the remaster |
| `MI2_MUSIC_IMPLEMENTATION.csv` (`--implementation`) | Bar length, loop points per `track{N}` | AUTHORED by the remaster |
| `MusicOriginal.xwb`, `MusicNew.xwb` + vgmstream | Optional remaster playback | decoded on demand |

The Special Edition keeps the DOS sound numbers: `track177` and `mx177_…` are DOS sound 177.
That was checked against the scripts. For example, 101 Woodtick is started in room 7 `woodtick`,
114 MardiGras in rooms 55/56, and 177 by global script 124, which is stored with room 26 `phatt-isl`.

## Status of each label

* **named**: a Special Edition name exists. Shown as `Fat Creep Bridge (cue 177)`, classification
  `music`, verification `suggested`. Tags say whether the script room name agrees.
* **script_context**: no remaster name, but a DOS script starts the sound. Shown as
  `Audio cue 26 · grill`, left `unclassified` and `unverified`.
* **no_context**: nothing to go on yet, and the sound is left as it was.

Curated semantics (`curated_semantics.json`) always win over generated labels.

## Build

```
python -m scummbucket music-labels "F:\…\MonkeyIsland2_DOS_VGA" ^
  --cue-map "…\MI2SE_CueMap_….csv" --implementation "…\MI2_MUSIC_IMPLEMENTATION.csv" ^
  --scripts "…\M4-room-script-catalogue-….json" ^
  --remaster-folder "…\mi2remastered\audio_extracted" --vgmstream "…\vgmstream-cli.exe"
```

Without `--output-dir`, the index is written to
`%LOCALAPPDATA%\ScummBucket\music-labels\monkey2-dos-vga\`, where the Workbench looks for it.

## Playback in the Workbench

Every sound with a MIDI rendition gets **DOS music · Roland MT-32 / AdLib · MIDI preview**.
iMUSE stores the music as format-2 MIDI. The index keeps the first sequence as format 0, and Windows
plays it through its General MIDI synth, so the instruments are an approximation of MT-32/AdLib.
When the remaster folder and vgmstream are set, named cues also get **Special Edition · original
soundtrack recording** and **· new arrangement**. Each stream is decoded once into the Workbench
`music-cache` folder.

## MI1 (DOS VGA floppy)

The same command accepts the MI1 game folder. It converts every music rendition to a standard MIDI
file and, with `--descumm`, adds script evidence:

```
python -m scummbucket music-labels "F:\…\MonkeyIsland_DOS_VGA" --descumm "…\descumm.exe" ^
  --special-edition-root "F:\Dev\SCUMMBUCKET\FIXTURE"
```

The index goes to `%LOCALAPPDATA%\ScummBucket\music-labels\monkey-dos-vga-floppy\`.

| Input | Role | Evidence label |
|---|---|---|
| MI1 `RO` sounds (150–168) | MT-32 stream → MIDI (MidiParser_RO: 120 PPQN, 240 ticks/s) | ENGINE-SOURCE BACKED |
| MI1 `AD` music (100–118) | AdLib track → MIDI (convertADResource tempo, lead-in, loop flag) | ENGINE-SOURCE BACKED |
| descumm of every script | startSound/stopSound with constant or variable operands; the global-script-1 sound-card table | SCRIPT-STATIC ALIGNED |
| Special Edition search | Records whether MI1 Special Edition files exist (none so far) | — |

In the Workbench, a MIDI preview is labelled **General MIDI approximation (not the game's
instruments) · AdLib notes** or **· Roland MT-32 notes**: AdLib instruments are OPL settings with no
General MIDI equivalent and MT-32 timbres are mapped, so only the notes are reproduced. Where a
native render exists the preview is hidden unless **Native audio ▾ › Show approximate MIDI previews**
is on (see [NATIVE_AUDIO.md](NATIVE_AUDIO.md)). Sound descriptions name the rooms that
start each sound and, for music, the AdLib/MT-32 partner with the note-comparison result. See
`docs/research/MI1_AUDIO_EVIDENCE_20261207.md`.

## Rendering MI1 music with the game's own instruments

**Superseded for everyday use (11 December 2026):** the Workbench now renders and attaches every
synthesized sound of a game-files library itself (**Native audio ▾ › Render native audio for this
library**, see [NATIVE_AUDIO.md](NATIVE_AUDIO.md)). The batch command below still works for scripted runs.

The MIDI previews above use General MIDI timbres. To hear MI1 music as the game plays it, render each
piece through the ScummVM audio renderer (OPL emulation for AdLib, munt for MT-32 with your ROMs), the
same route as MI2:

```powershell
python -B -m scummbucket.audio_batch $game $renderer $catalogue $checklist $out --sounds 100-118,150-168 `
  --music-labels "$env:LOCALAPPDATA\ScummBucket\music-labels\monkey-dos-vga-floppy\music-labels.json" `
  --existing $existingOutput --runtime-bin 'C:\msys64\ucrt64\bin' --rom-dir $mi2Folder --source-archive $mi1Zip --workers 4
```

`--sounds` limits the run to those IDs (MI1 AdLib music is 100-118, MT-32 music 150-168). `--music-labels`
captures each sound for one full pass of its computed length plus a 3 s tail instead of a flat duration.
Rendered WAVs appear in the Workbench as **AdLib** or **Roland MT-32** media, listed before the MIDI preview.

To attach the delivery folder (the one holding `media.json`) to your normal game-files library, choose
**Import game files… › Advanced › Attach rendered audio folder…** with that library selected. The Workbench checks
that the audio was rendered from the same original files and re-hashes every file; it then remembers the folder and
attaches it each time that library opens. The library's catalogue is not changed, so compiled scenes stay valid. A
folder rendered from different game files is ignored for this library (no error), and a failing folder is named in
the status line. No portable package is needed.
