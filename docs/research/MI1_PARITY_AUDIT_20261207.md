# MI1 parity audit (7 December 2026)

What Monkey Island 2 (DOS VGA, SCUMM v5) has in ScummBucket that Monkey Island 1 (DOS VGA
floppy, SCUMM v4) still lacks. Cost is a rough effort guess; value is what the owner gets.
Rows marked **done here** were closed on `feature/mi1-parity-audio`; see
[MI1_AUDIO_EVIDENCE_20261207.md](MI1_AUDIO_EVIDENCE_20261207.md).

## Already at parity

Game import and catalogue, room backgrounds and z-plane masks, room objects and image states,
room names, fonts, costume previews and owner-reviewed costume roles (C1–C4), object-state
evidence (descumm-verified, v4 and v5), palette-cycle previews in the Workbench.

## Gaps

| Area | MI2 has | MI1 lacks | Cost | Value |
|---|---|---|---|---|
| Audio | MIDI previews of every music rendition (`music-labels`) | **done here**: RO → MIDI (MT-32) and AD → MIDI (AdLib) with real durations, Workbench previews | — | — |
| Audio | Script-backed sound roles and where-played rooms | **done here**: startSound/stopSound evidence, sound-card music table, room context for 84 sounds | — | — |
| Audio | Special Edition names, recordings and cue tables | No MI1 Special Edition files exist under `FIXTURE` (searched read-only) | Low once files exist | High for naming; blocked on files |
| Audio | Instrumented-ScummVM native audio renders (AdLib WAV, Woodtick suite, SDL PCM capture) | Only sound 110's two recovered renditions have native captures (`mi1_finalize`) | Medium: reuse the capture recorder with v4 sound numbers | Medium: real AdLib/MT-32 timbre instead of General MIDI |
| Audio | iMUSE inventory (MDhd/hooks/markers) | MI1 has no MDhd; RO markers and loops are now counted, AdLib iMUSE sysex is not | Low | Low |
| Audio | — | No archive-decoded preview for sound effects (1–71): AD effects take the separate ASFX path in `convertADResource`, and PC-speaker WA data is not decoded | Medium | Medium |
| Scripts | Room/object/global script relationship catalogue (`script_relationships.audit_*`, M4) | v5-only readers; MI1 has object-state evidence but no relationship catalogue (costumes, actors, rooms) | Medium: v4 chunk enumeration exists in `object_states.script_sources` | Medium: actor/costume initialization for scenes |
| Scripts | Byte-pattern candidates verified with `descumm -5` | No v4 candidate pass (`descumm_verification` is v5) | Low | Low (object-state pass already covers v4) |
| Palettes | Engine palette traces, CYCL phase periods, global lighting scripts, Room 7 pixel-verified compositing | No MI1 runtime palette capture; cycles decoded from archive only | High: needs v4 captures | High for P4 fidelity claims |
| Costumes | Independent COST corpus audit, selector initialization (3,474 selectors) | No v4 costume corpus/selector audit; reviews are visual | Medium | Medium |
| Rooms/objects | Exact-rectangle object groups, pseudo-room studies, cross-room banks | Not run on MI1 | Low–medium | Low–medium |
| Animation | Runtime actor traces, observed scene replay, BIGR exports, Room 7/23/24/35 scene packages | None for MI1 rooms | High | High, but each room is its own capture project |
| Labels | Curated music names from the Special Edition | MI1 music pieces are named "Music piece N" with room context only | Blocked on Special Edition files | High |

## Recommended order

1. Native MI1 audio captures for a few paired pieces (one "agree", one "differ") to settle what the
   MT-32 and AdLib arrangements really sound like.
2. MI1 Special Edition files, if the owner has them: run the same cue-name mapping as MI2.
3. A v4 script relationship catalogue (actors, costumes) to feed MI1 scene setup.
4. MI1 palette/runtime captures before any P4 fidelity claim for MI1 rooms.
