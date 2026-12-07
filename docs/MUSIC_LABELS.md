# Music labels and playback (MI2 DOS)

`scummbucket music-labels` builds a local index that gives Monkey Island 2 DOS sound slots
readable names and makes them playable in the Workbench. Game data, remaster audio and the
generated index all stay on your machine; nothing here is committed.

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
