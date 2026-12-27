# Native audio from your game files (11 December 2026)

Every AdLib, Roland MT-32 and PC-speaker sound in MI1 (DOS VGA floppy) and MI2 (DOS VGA) can play in
the Workbench with the game's own instruments, rendered from your original game files. This needs
no portable catalogue, no packing step and no attached folder. MI2's Sound Blaster samples are
decoded at import, as before.

## What you do

1. **Import game files…** as usual (game folder or ZIP).
2. **Native audio ▾ › Render native audio for this library.** The first time, the Workbench asks
   for three paths and remembers them:
   - Renderer: `F:\Dev\SCUMMBUCKET\TOOLS\ScummVM-MI2-Audio\scummvm-monkey-dos-audio-m5-v4.exe`
   - Runtime folder: `C:\msys64\ucrt64\bin`
   - MT-32 ROM folder: `F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA`

Rendering runs in the background with a progress bar. MI1 has 199 renditions and MI2 has 401; on
the owner's PC each game takes roughly 15–45 minutes. If you close the Workbench or choose
**Stop rendering**, renders already finished are kept, and the next **Render native audio** carries
on from there. The renders are attached every time the library opens.

**Native audio ▾ › Render this sound** renders only the selected sound. Earlier renders of other sounds stay.

## Where the files go

`%LOCALAPPDATA%\ScummBucket\native-audio\<game>-<edition>-<first 16 hex digits of the catalogue SHA-256>\`

Another import of the same original files uses the same folder (the one with the most renders), so a
game imported again from another place keeps its renders.

- `game\`: a copy of the archive members, only when you imported from a ZIP. It is extracted once
  and checked against the imported files' SHA-256. The original ZIP is only read.
- `renders\captures\`: one folder per render, holding the renderer's log, manifest and WAV.
- `renders\links\` and `renders\media.json`: hash-checked WAVs and evidence, attached automatically.
- `native-audio.json`: every rendition's outcome in plain words.

None of this is in Git.

## What the media list shows

- **AdLib**, **Roland MT-32**, **PC Speaker**: native renders. Selecting one shows how it ends:
  - "ended by itself at N s": the renderer reported the sound stopping.
  - "loops": the renderer saw it jump back. The WAV is one fixed-length capture, not a seamless loop.
  - "sound stops at N s": the signal ends, but the player reported no end. The PC-speaker player
    never reports one.
  - "cut at the N s capture length": the sound was still playing when the capture ended.

  MI2 music renders also say they are one standalone render of the resource. They do not play the
  game's in-room iMUSE transitions between pieces, such as Woodtick's.
- **Sound Blaster**: MI2's sampled effects, decoded from the game files (sampled audio).
- **General MIDI approximation (not the game's instruments)**: notes only. Hidden where a native
  render exists, and where the native render is silent by design, unless **Native audio ▾ › Show
  approximate MIDI previews** is ticked. Shown only where no native render exists at all.

When a rendition could not be rendered, the preview note says why in plain words:
- **Silent by design**: for example, MI1's PC-speaker versions of music 101–103, 108, 109 and
  114–116 set up their channels and end without a single note.
- **Silent by design** (MI2): sound 130's AdLib and MT-32 versions put all 13 notes on an iMUSE
  part that is allocated switched off, and nothing in the sound switches it on. No DOS script starts
  sound 130. Its General MIDI preview is hidden (owner decision, 11 December 2026), so the media list
  says why there is nothing to play.
- **Unsupported**: the external renderer produced silence or failed, and the reason is given.

## Results on the owner's machine (11 December 2026)

| Game | Renditions | Native | Silent by design | Unsupported |
| --- | --- | --- | --- | --- |
| MI1 DOS VGA floppy | 199 (90 AdLib, 19 MT-32, 90 PC speaker) | 191 | 8 (PC-speaker music 101–103, 108, 109, 114–116) | 0 |
| MI2 DOS VGA | 401 (194 AdLib, 142 MT-32, 65 PC speaker) | 399 | 2 (sound 130, AdLib and MT-32) | 0 |

MI2's 8 Sound Blaster samples (sounds 11, 13, 25, 26, 63 and 70–72) are decoded at import and all
play. MI1 has 15 empty sound slots with no data.

## Looping music (MI1)

The game loops 12 AdLib and 12 MT-32 pieces of MI1 music: AdLib 100, 101, 103, 108, 109, 111-116, 118 and
MT-32 150, 151, 153, 158, 159, 161-166, 168. An MT-32 (RO) stream jumps back to its first tick, an AdLib
track to its 160-tick lead-in; the end times come from the game data (`scummbucket/mi1_music_loops.py`,
checked against each rendition's SHA-256, so they only apply to the same bytes). Checked against the
renders: 151's capture repeats every 22.445 s against 22.446 s from the data, and the renderer logged
101's jump at 22.741 s against 22.762 s from the data.

The rendered WAV is one pass plus the start of the next, so it ends mid-restart. The Workbench therefore
plays these pieces as a seamless loop (a loop file built from the capture, cached in the temp folder,
with a short cross-fade over the real continuation so there is no click). **Native audio ▾ › Loop music
that loops in the game** turns that off to hear the plain capture once. The note under the player says
where the game loops. Exporting still writes the plain capture.

Play-once pieces (102, 110, 117, 152, 160, 167 and the four 9 s jingles 104-107 and 154-157) are not looped.

## Exporting music

**Export audio…** (the button beside the version list, or right-click the sound) saves the sound directly,
with no Create scene: choose the version, WAV, FLAC, OGG or MP3 (the last three need ffmpeg), and for
MI1 music that loops in the game, the render as it is or one seamless loop.

**Export audio…** on a MIDI preview explains that a `.mid` holds only the notes. It cannot carry
AdLib FM instrument settings or MT-32 sounds. The dialog offers the native WAV instead: the
version with the real instruments, as one standalone pass.

## Evidence

- Renders come from the external ScummVM-based renderer (OPL emulation for AdLib, munt with your
  ROMs for MT-32). Each capture records the renderer's SHA-256 and the archive provenance, and the
  catalogue rendition's SHA-256 is checked before a WAV is attached. ScummBucket contains no ScummVM
  code, tables or envelopes (owner decision, 11 December 2026).
- Capture length is one full pass of the longest MIDI rendition plus 3 s, from the music-labels
  index, which is built from the game files if missing. Effects with no MIDI length get 12 s. This is
  AUTHORED, and the ending note above says what the capture shows.
- "Silent by design" is ARCHIVE DECODED and agrees with the renderer's silent run. For MI1 PC
  speaker, a walk of the `WA` byte code finds no note before the channel ends. For MI2 iMUSE, the
  allocate-part sysex leaves the part-on bit clear and no other message could set it. Those
  semantics were read from ScummVM's `imuse/sysex_scumm.cpp`; no code was copied. Out of all 336
  MI2 MIDI renditions, the check flags only sound 130.
- Ending notes use the last sample louder than 64 (about -54 dBFS, AUTHORED threshold). The
  PC-speaker player leaves a faint hum after a sound ends, so the last non-zero sample would
  otherwise read as "still playing". See
  `docs/research/MI1_EFFECTS_FORMATS_20261207.md` for the format.
