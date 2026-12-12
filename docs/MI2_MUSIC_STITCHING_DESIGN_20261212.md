# MI2 music stitching and audio cues: what the evidence proves (12 December 2026)

This note comes before the code. It says what the earlier iMUSE research proves about how MI2 DOS
music joins up when the player moves between rooms, what it does not prove, and therefore what
ScummBucket may claim when it renders "with cues" or stitches a room sequence. Sources:
[MI2_DOS_IMUSE_EVIDENCE_20261127](MI2_DOS_IMUSE_EVIDENCE_20261127.md),
[MI2_DOS_IMUSE_INVENTORY](MI2_DOS_IMUSE_INVENTORY.md), [MI2_DOS_MUSIC_P1](MI2_DOS_MUSIC_P1.md),
[MI2_DOS_WOODTICK_RENDER](MI2_DOS_WOODTICK_RENDER.md),
[MI2_DOS_WOODTICK_TOUR_AUDIO](MI2_DOS_WOODTICK_TOUR_AUDIO.md), [NATIVE_AUDIO](NATIVE_AUDIO.md),
[research/MI1_AUDIO_EVIDENCE_20261207](research/MI1_AUDIO_EVIDENCE_20261207.md) and the code in
`music.py`, `woodtick_export.py`, `audio_runtime_audit.py` and `mi1_music_loops.py`.

## Proven

| Fact | Evidence level |
| --- | --- |
| Every MI2 MIDI rendition's iMUSE control events: markers (SysEx 0x7D/64), jump hooks (48) with hook id and destination track/beat/tick, loops (80). Archive-wide counts: 3,523 jump hooks, 858 markers. | ARCHIVE DECODED (`music.midi_events`, `music.imuse`) |
| Tick-to-seconds on a straight pass from the start of a track: all village themes use 480 PPQN and 442,477 µs per quarter, MDhd speed 128. | ARCHIVE DECODED; the "straight pass" assumption breaks at the first executed jump |
| Woodtick (room 7) → interior handoff: doorway script → global script 96 → trigger on (101, marker 0) → queued jump into transition track `var100` (random 1–5) at beat 4 tick 400 (tick 1840) → trigger on (101, marker 1) → stop/start the destination sound at track 0 tick 0. | SCRIPT-STATIC ALIGNED; RUNTIME OBSERVED for 7→9 with AdLib and Roland (marker 0 at tick 13360, jump to tick 1840, marker 1 at 1920, Bar starts at track 0 tick 0) |
| The interior themes (103, 104, 110, 111, 152) carry hook-1 exits at each marker 0 on track 0, each pointing at a different transition track (for example 103: tick 3760 → track 1, 7600 → track 2). | ARCHIVE DECODED |
| Nine village transitions (7→15, 15→7, 7→9, 9→7, 7→8, 8→7, 7→14, 14→7, 7→12): for each, the outgoing sound jumps into a transition track and the destination is started by marker 1 of that track; solo bridge PCM equals the master up to the handoff. | RUNTIME OBSERVED in the Woodtick preset (instrumented external ScummVM backend, pinned archive and room-7 save, AdLib only) |
| Loop wraps of the six village themes (101 one wrap per tour, others two; cycle lengths 99.115 s, 37.168 s, 35.398 s, 38.938 s, 35.398 s, 35.398 s). | RUNTIME OBSERVED (preset); the unconditional hook-0 wrap of 103 (40140 → 1740) also ARCHIVE DECODED |
| Jumps seen while rendering a single sound (`MI2A jump` lines in each native render's evidence). | RUNTIME OBSERVED for that render, 128-frame resolution |
| MI1: the 24 looped pieces' loop points. | ARCHIVE DECODED, checked against renders |
| Which rooms start which sound. | SCRIPT-STATIC ALIGNED (`object-states` `sounds.played_in`, MI1 classification) |

## Not proven (treated as suggested or not offered)

- **Any MI2 room pair outside the Woodtick village.** Other areas may use other global scripts,
  hooks or plain stop/start. ScummBucket does not stitch them with a "game rule". It can join two
  standalone renders at a decoded marker with a short fade, labelled **SUGGESTED**, or not at all.
- **When the player triggers the change.** The game waits for the next marker; which one depends on
  when the player walks through the door. The dwell time in each room is **AUTHORED**.
- **Which transition track Woodtick picks** (random 1–5). A stitched sequence uses the track the
  renderer actually played for that bridge; it is one possible outcome, not the only one.
- **12 → 7 (Inn back to Woodtick)**: not in the rendered tour, so no bridge exists for it.
- **Mixing**: the game plays the outgoing tail and the incoming theme through one synthesizer. Each
  bridge WAV is that mix (from the jump until 0.25 s after the outgoing sound stops), so the handoff
  is used as rendered. After the bridge ends the standalone destination theme takes over at the same
  offset from marker 1, with a 40 ms crossfade (**AUTHORED** splice). The two renders are separate
  synthesizer runs, so voice allocation may differ slightly at that splice.
- **Seconds from ticks after a jump**: once a hook fires, straight-pass times no longer apply; cues
  past the first observed jump come from render traces only.
- **Roland MT-32 stitching**: the bridges were rendered with AdLib only.
- **MI1**: v4 music has no iMUSE hooks; RO `Ax` markers exist but their meaning is UNKNOWN. Room
  changes in MI1 are plain stop/start as far as the scripts show. MI1 gets loop cues and room-entry
  cues, and no stitched sequence.

## What the code does with this

1. **Cue model** (`music_cues`): named cues with seconds and frames, each carrying one evidence
   label and a status (`observed`, `decoded`, `suggested`). Stored as `<wav>.cues.json` beside a
   rendered WAV. WAV `cue ` and `smpl` chunks are written only into **new** WAV copies (rendered
   WAVs stay byte-identical because the library checks their SHA-256), only for plain PCM, and a
   `smpl` loop only when the loop has an observed or decoded start and end inside the file.
2. **Render with cues** (MI2 and MI1): uses the existing native render of a sound (renders it if
   missing) and attaches decoded markers and hooks of track 0 (until the first observed jump),
   observed jumps and loop wraps from the render evidence, decoded MI1 loop points, and a room-entry
   cue naming the rooms whose scripts start the sound.
3. **Stitched room sequence** (MI2 village only): a resumable job that uses the Woodtick preset's
   rendered themes and bridges (rendering the preset first if the user points to the Woodtick
   backend). For each step it plays the room's theme for at least the chosen dwell, cuts at the
   bridge's own source tick (where the game would release that same transition), plays the bridge
   (whose second half is the destination started by marker 1, as rendered), and continues with the
   destination theme from where the bridge ends. Pairs without a
   rendered bridge are refused, or joined with the SUGGESTED marker cut if the user ticks that.
4. **Create audio**: rendered sounds placed on the timeline with their cues shown; the mix is a plain
   sum (AUTHORED placement and gain), exported as WAV with cues and muxed into MP4.
