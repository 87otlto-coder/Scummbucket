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

**Native audio ▾ › Render this sound** renders only the selected sound.

## Where the files go

`%LOCALAPPDATA%\ScummBucket\native-audio\<game>-<edition>-<first 16 hex digits of the catalogue SHA-256>\`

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
- **General MIDI approximation (not the game's instruments)**: notes only. Where a native render
  exists, this is hidden unless **Native audio ▾ › Show approximate MIDI previews** is ticked.
  Where none exists, it is the only option.

When a rendition could not be rendered, the preview note says why in plain words:
- **Silent by design**: for example, MI1's PC-speaker versions of music 101–103, 108, 109 and
  114–116 set up their channels and end without a single note.
- **Unsupported**: the external renderer produced silence or failed, and the reason is given.

## Exporting music

**Export media** on a MIDI preview explains that a `.mid` holds only the notes. It cannot carry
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
- "Silent by design" is ARCHIVE DECODED. A walk of the `WA` byte code finds no note before the
  channel ends, and the renderer's own run produced silence. See
  `docs/research/MI1_EFFECTS_FORMATS_20261207.md` for the format.
