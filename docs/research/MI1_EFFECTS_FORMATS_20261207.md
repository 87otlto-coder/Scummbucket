# MI1 sound effects: PC-speaker `WA` and AdLib `AD` effect formats (7 December 2026)

Research only; no Workbench code. Monkey Island 1, English DOS VGA floppy (SCUMM v4).
Phase advanced: P5 (audio extraction). All format statements are ENGINE-SOURCE BACKED from the
ScummVM 2026.4.0 tree at `F:\Dev\SCUMMBUCKET\TOOLS\ScummVM-MI2-iMUSE-Trace-20261128`; counts are
ARCHIVE DECODED from the local game files (read-only, nothing committed).

## What the archive holds

`V4Archive.sound_renditions` over the 109 located sounds, first chunk of each kind (the one
ScummVM uses, see below):

| Renditions | Sounds |
| --- | ---: |
| AdLib `AD` effect (no music flag) + PC-speaker `WA` | 70 |
| AdLib `AD` music (flag `0x80`) + PC-speaker `WA` | 20 |
| MT-32 `RO` only | 19 |

So every non-MT-32 sound has both an AdLib and a PC-speaker version. All 90 `WA` chunks
(64 to 11,565 bytes) use exactly one of the four channel pointers.

## Which chunk ScummVM plays

`sound.cpp`, `ScummEngine::readSoundResourceSmallHeader` (v4 is `GF_SMALL_HEADER`, not
`GF_OLD_BUNDLE`): it walks the `SO` container, remembers the **first** `AD` and the first `WA`
(nested `SO` wrappers are entered), then:

* with a PC-speaker or PCjr device (`MDT_PCSPK`/`MDT_PCJR`) and a `WA` present, the resource
  becomes the `WA` chunk *including its 6-byte header*;
* otherwise, with an `AD` present, `convertADResource` turns it into an `ADL ` (music) or
  `ASFX` (effect) MIDI-like resource for iMUSE;
* `scumm.cpp` `ScummEngine::setupMusic`: v3–v4 with PC speaker/PCjr use `Player_V2`.

## PC-speaker `WA` format (`players/player_v2base.cpp`, `player_v2.cpp`)

* Header: `_header_len` is 6 for v4. Byte 6 is the priority, byte 7 "restartable", then four
  little-endian channel start offsets at bytes 8, 10, 12, 14 (PC speaker; PCjr reads them at
  16+). Offsets are from the start of the chunk header. Observed priorities: 100 (27 sounds),
  127 (19), 10 (11), 120 (6), 5 (5), 115 (4) and others; restartable is 0 in every sound.
* Per channel, a byte-code stream (`Player_V2Base::execute_cmd`):
  `F8 n` hull (volume envelope) curve, `F9 n` frequency-modulation curve, `FA` clear channel,
  `FB` return, `FC w` call subroutine, `FD w` clear another channel, `FE p w` loop counter,
  `FF p w` set a channel parameter word (`p/2` indexes the `channel_data` struct: tempo,
  transpose, inter-note pause, deltas…; `p = 0` ends). Bytes below `F8` are notes: a
  length index into `note_lengths` (× tempo) and a note byte, or a long form with an
  11-bit duration; note `7F` is a rest; the high bit of a note ends a chord.
* Pitch: `spk_freq_table[note % 12] >> octave` gives a PIT divisor (1,193,000 Hz clock).
* Timing: `Player_V2` runs `nextTick` at a fixed **236 Hz** (`FREQ_HZ`). Each tick advances
  volume and frequency deltas, the frequency-modulation table (`freqmod_table`, 0x502 signed
  bytes) and the hull curves (`hulls`, about 270 words).
* Output (`generateSpkSamples`): only the first channel with volume and time left sounds; a
  square wave at the PIT frequency, then a one-pole low-pass (`SPK_DECAY`). The PC speaker has
  no volume, so the hull only gates the note on and off.

## AdLib effect `AD` format (`sound.cpp` `convertADResource`, `ASFX` branch)

* After the 6-byte chunk header and two more bytes, a byte other than `0x80` marks an effect.
* Up to three parallel tracks, each a run of chunks ended by a byte that is not 1, 2 or 0x80:
  `01` + 14 bytes = OPL instrument (modulator/carrier characteristics, levels,
  attack/decay, sustain/release, waveforms, feedback); `02` + 10 bytes = a tone with
  "extra flags" parameter-modulation blocks (`convert_extraflags`) that sweep OPL
  parameters over time; `80` = rest. `FF` ends the resource.
* ScummVM converts this into MIDI-like events plus SysEx-carried OPL instrument data with
  parameter modulation, at 473/4 Hz ticks, and plays it through its iMUSE AdLib driver
  (`imuse/drivers/adlib.cpp`). All 70 effects start with an instrument chunk (`01`).

## What rendering to WAV would take

| | PC speaker `WA` | AdLib `AD` effect |
| --- | --- | --- |
| Parser | Small (the byte-code above) | Small |
| Synthesis | Square wave + low-pass; one voice | OPL2 FM emulation plus the iMUSE AdLib driver's parameter modulation |
| Engine-specific data needed | `hulls`, `freqmod_table`/`_offsets`/`_lengths`, `note_lengths`, `spk_freq_table` | `ADLIB_INSTR_MIDI_HACK`, `convert_extraflags`, the AdLib driver's modulation code |
| Independent check | none committed; an `SDL_PCM_CAPTURE`-style ScummVM recording with the PC speaker device | same, with the AdLib device |

**Decision: no PC-speaker converter in this change.** The sequencer itself is short, but a
faithful render depends on ScummVM's `hulls` and `freqmod_table` data and on its exact tick
order. Re-creating those means copying GPL-licensed expression from `player_v2base.cpp`, and
ScummBucket has no license decision for that (see
[P4_INTEGRATION_CODE_LICENSE_REVIEW_20261112](P4_INTEGRATION_CODE_LICENSE_REVIEW_20261112.md):
the repository has no LICENSE file). A render without them would be SYNTHETIC, not the game's
sound, and there is no reference capture to measure it against. The project rule "Do not copy
engine code without a documented license decision" therefore blocks it; this is an owner
decision, recorded as deferred in the feature register.

Two routes, either needing the owner's go-ahead:

1. **Capture route (no copying):** run the existing instrumented ScummVM with
   `music_driver=pcspk` (or `adlib`) and record each effect through the SDL PCM capture
   already used for MI2 (`docs/SDL_PCM_CAPTURE.md`). Output is RUNTIME OBSERVED.
2. **Port route:** decide that ScummBucket (or a separate GPL-3 module) may adapt
   `Player_V2Base`/`Player_V2`, then port with attribution and validate against route 1.

AdLib effects need an OPL emulator in either case; route 1 is the practical one.

## Not verified

* No `WA` or `AD` effect has been played or recorded in this work.
* Which device the original game would use is a player setting, not game data.
