# Special Edition: parked (11 December 2026)

Owner decision, 11 December 2026: the Special Edition (SE) is kept aside for a possible later
compatibility effort. Nothing was deleted. By default the Workbench names, describes and plays
every sound from the original DOS game files only. SE code is in separate `special_edition_*`
modules that a normal game-files import and the default Workbench never call.

## How to turn it back on

1. In the Workbench, open **Native audio ▾** and tick **Show Special Edition media (parked, opt-in)**.
2. Restart the Workbench. The setting is stored as `"special_edition_media": true` in
   `%LOCALAPPDATA%\ScummBucket\workbench.json`.

With the opt-in on, the music-labels index is read as stored, so SE cue names come back as display
names, and a sound's media list offers its SE recordings. These are decoded with vgmstream from the
banks named in the index. To rebuild an index with SE inputs, use these commands (they are
unchanged):

```powershell
python -m scummbucket music-labels "D:\old\mi2.zip" --descumm "F:\Dev\SCUMMBUCKET\TOOLS\scummvm-tools-2.9.0\scummvm-tools-2.9.0-win32-x86_64\descumm.exe" --cue-map "F:\Dev\SCUMMBUCKET\FIXTURE\REPORTS\MI2SE_Music\MI2SE_CueMap_20261124_091453.csv" --implementation "F:\Dev\SCUMMBUCKET\FIXTURE\mi2remastered\audio_extracted\MI2_MUSIC_IMPLEMENTATION.csv" --remaster-folder "F:\Dev\SCUMMBUCKET\FIXTURE\mi2remastered\audio_extracted" --vgmstream "F:\Dev\SCUMMBUCKET\TOOLS\vgmstream\vgmstream-cli.exe"
```

These are the owner's local files as of 11 December 2026 (checked on that date).

## What was set aside

| Item | Where it is now | Default behaviour |
| --- | --- | --- |
| SE cue-map and implementation parsing (`parse_cue_map`, `parse_implementation`, `humanize`, cue display names) | `scummbucket/special_edition_labels.py` lines 21–73 (moved from `music_labels.py`) | Loaded only when `music-labels` gets `--cue-map` or `--implementation` |
| SE naming of DOS sounds (`special_edition_row`); new rows also carry the tag `special-edition-derived` | `scummbucket/special_edition_labels.py` line 75; called from `music_labels.py` line 270 | Not reached without a cue map |
| MI1 SE file search (`find_special_edition`) | `scummbucket/special_edition_labels.py` line 117 (moved from `mi1_music.py`); called from `cli.py` lines 419–422 | Only with `--special-edition-root` |
| SE recordings in the media list and their vgmstream decoding (`options`, `prepare`, `render_stream`, `BANK_LABELS`) | `scummbucket/special_edition_music.py` (moved from `workbench_music.py`) | Never offered unless the opt-in is on (`workbench_music.py` lines 63–66, 86–88) |
| Opt-in setting and its menu entry | `scummbucket/special_edition_settings.py` | Off |
| SE label on a decoded SE recording | `scummbucket/workbench.py`, `show_media` ("… (parked, opt-in)") | Unreachable while the opt-in is off |
| CLI options `--cue-map`, `--implementation`, `--remaster-folder`, `--vgmstream` | `scummbucket/cli.py` lines 122–127 | Unchanged; optional |
| SE-derived names in the generated `music-labels.json` (`sounds[n].display_name` where `status` is `named`, `sounds[n].special_edition`, `sounds[n].implementation`, `remaster`, overlay rows tagged `special edition name`) | `%LOCALAPPDATA%\ScummBucket\music-labels\monkey2-dos-vga\music-labels.json` (91 named MI2 sounds on the owner's machine) | Kept in the file untouched. The Workbench reads it through `music_labels.game_file_view` (line 333), which drops every SE field and rebuilds names and descriptions from script starts and room names |
| Sound-role rule (music has an MT-32 version, is never sampled, and lasts 10 s or more) | `scummbucket/workbench_descriptions.py` lines 13–17 | Unchanged. The rule uses only renditions and MIDI length. It was first checked against the SE cue list, and its comment says so |
| SE research and tools | `docs/MI2SE_*.md`, `tools/mi2se_*.ps1`, `docs/MUSIC_LABELS.md` (SE sections) | Already separate; not used by the Workbench |

`curated_semantics.json` holds no SE-derived names, so nothing there needed tagging or moving.

## Classic data inside the Special Edition pak (13 December 2026)

The Steam MI2 SE's `monkey2.pak` also holds the original DOS VGA game files (`classic/en/monkey2.000`
and `.001`), byte-identical to the owner's DOS files. `scummbucket/kapl_pak.py` and
`scummbucket/pak_source.py` copy only those classic files out of the pak so it can be imported like a
DOS game folder. They do not read the remastered art or audio and do not call any `special_edition_*`
module, so this does not reopen the parked work. See
[docs/research/KAPL_PAK_FORMAT_20261213.md](research/KAPL_PAK_FORMAT_20261213.md).

## What the default shows instead

Each MI2 sound gets its name from the game files: `Audio cue N · room` when a room script starts it,
`Audio cue N · global script, room` when only a global script starts it, and `Audio cue N`
otherwise. Its description lists the descumm-verified script starts, labelled SCRIPT-STATIC ALIGNED.
Music or effect classification still comes from the renditions and MIDI length. No SE cue name is
shown unless the opt-in is on.
