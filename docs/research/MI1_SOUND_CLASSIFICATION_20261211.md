# MI1 sounds: names, rooms and classification (11 December 2026)

Monkey Island 1, English DOS VGA floppy. Names are SUGGESTED (from room names in the game files, not from
cue titles); sounds 110 and 160 keep the owner-verified "Main theme" name. No Special Edition data is used.

Evidence: ARCHIVE DECODED (catalogue renditions), SCRIPT-STATIC ALIGNED (`object-states.json` `sounds.played_in`,
a start in a script does not prove the branch runs), RUNTIME OBSERVED (the native renders in
`native-audio.json` and each capture's `manifest.json` peak). The per-sound data is in
`MI1_SOUND_CLASSIFICATION_20261211.json`; the names are in `scummbucket/curated_semantics.json`.

## The 124 slots

| Kind | Slots | Count |
| --- | --- | ---: |
| Music, AdLib + PC speaker | 100-118 | 19 |
| Music, Roland MT-32 | 150-168 | 19 |
| Sound effects, AdLib + PC speaker | 1-71 | 71 |
| Empty (no data) | 72, 74, 76, 78, 80, 82, 84, 86, 88, 90, 92, 94, 95, 96, 97 | 15 |

No effect has a Roland MT-32 version. Nothing is PC-speaker only: every effect and every music piece also has
an AdLib version.

## Music (AdLib n / MT-32 n+50)

| Sound | Name | Where scripts start it |
| --- | --- | --- |
| 100 / 150 | Church cutscene theme | church cutscene (45); globals 117, 118 (SCUMM Bar, jail, crossing, Sword Master) |
| 101 / 151 | SCUMM Bar | bar (28) |
| 102 / 152 | Ship deck | sh-deck (19) |
| 103 / 153 | Church | church (78), High Street (34) |
| 104-107 / 154-157 | Part title jingle (Part One, copies 2-4) | room 96; globals 119 (dock cutscene), 104 (ship deck), 128 (Hell cliff). Byte-identical copies |
| 108 / 158 | Lookout | lookout (38) |
| 109 / 159 | Forest | damnfores (58) |
| 110 / 160 | Main theme: opening credits (owner verified) | global 149 |
| 111 / 161 | Ghost ship deck | gh-deck (77) |
| 112 / 162 | Melee Island | melee (85) |
| 113 / 163 | Circus tent | circus-te (51); global 127 |
| 114 / 164 | High Street | high-stre (34) |
| 115 / 165 | Voodoo Lady's hut | fortune (29), hellhall (65); global 105 |
| 116 / 166 | Monkey Island | monkey-1 to monkey-5 (2-6), monkey-he (12) |
| 117 / 167 | Dock cutscene theme (1) | global 140, dock cutscene (83) |
| 118 / 168 | Dock cutscene theme (2) | cu-dock (83); global 140 |

The PC-speaker versions of 101, 102, 103, 108, 109, 114, 115 and 116 are silent by design (they set up their
channels and end without a note), so those pieces play on AdLib and MT-32 only.

**Loops.** 12 AdLib and 12 MT-32 pieces loop in the game (listed in `docs/NATIVE_AUDIO.md`); the SCUMM Bar piece
(101 / 151) loops back at 22.8 s / 22.4 s. 102, 110, 117 and the four jingles play once.

## Effects: what they really are

**71 effect slots, 20 groups of identical AdLib data.** 56 slots are copies of another slot;
the remaining 15 are unique. Identical-data groups:

- 1, 7, 23, 39
- 2, 37
- 4, 36
- 5, 38, 41, 57
- 6, 21, 55
- 10, 11
- 12, 13, 31, 62
- 14, 50
- 16, 17, 61
- 18, 43
- 20, 28, 29, 34, 42
- 22, 33, 49, 60
- 24, 58
- 30, 32
- 35, 40
- 44, 69
- 45, 52, 70
- 46, 63, 67
- 51, 56
- 65, 68, 71

**Every effect renders audibly** (AdLib render peak 4,102 to 17,857 of 32,767), so none is silent. What can feel
like "plays nothing" is length: **37 effects have an AdLib version of 0.3 s or less** (a click or blip):
1, 2, 3, 5, 6, 7, 9, 12, 13, 21, 22, 23, 26, 31, 33, 35, 37, 38, 39, 40, 41, 44, 46, 49, 55, 57, 59, 60, 62, 63, 64, 65, 66, 67, 68, 69, 71.

**Started by a script (46):** 2, 3, 4, 5, 6, 7, 10, 11, 12, 15, 16, 20, 21, 22, 28, 29, 30, 31, 32, 34, 35, 36, 37, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 58, 61, 62, 63, 64, 65, 67, 68, 69, 70, 71.

**No script found starts them (21):** 1, 8, 9, 13, 17, 18, 19, 23, 24, 25, 33, 38, 39, 40, 41, 54, 55, 56, 57, 59, 60. 15 of them are byte-identical copies of an effect a script does start (1, 13, 17, 18, 23, 24, 33, 38, 39, 40, 41, 55, 56, 57, 60); 6 have no used sibling (8, 9, 19, 25, 54, 59). Caveat: global script 98 starts `Var[100]` and a few other scripts start variables that
could not be resolved, so these could still be reached that way. Costume-driven sound commands were not
checked (UNKNOWN).

**Only stopped by scripts, never started with a fixed number (4):** 14, 26, 27, 66 (14 in global 89,
26 and 27 in the foyer's local 209, 66 in global 105).

**AdLib short, PC speaker keeps sounding (6):** 4, 26, 27, 36, 48, 66. The PC-speaker version is still audible when
the 12 s capture ends, while the AdLib version is a short sound. This is the one place where the PC-speaker
version contains more than the AdLib one.

## Per effect

| Sound | Name | AdLib s | PC speaker s | Flags |
| ---: | --- | ---: | ---: | --- |
| 1 | Copy of sound 7 (1) | 0.16 | 0.05 | blip, no-start, duplicate |
| 2 | Governor's mansion foyer sound (2) | 0.21 | 0.19 | blip, duplicate |
| 3 | Ship hull sound (3) | 0.26 | 0.19 | blip |
| 4 | Meathook's house sound (4) | 3.2 | past 12 | pc-continues, duplicate |
| 5 | General store sound (5) | 0.17 | 0.04 | blip, duplicate |
| 6 | General store sound (6) | 0.17 | 0.04 | blip, duplicate |
| 7 | General store sound (7) | 0.16 | 0.05 | blip, duplicate |
| 8 | Unused sound (8) | 3.0 | 1.5 | no-start |
| 9 | Unused sound (9) | 0.16 | 0.01 | blip, no-start |
| 10 | Crossing sound (10) | 5.2 | 4.2 | duplicate |
| 11 | Governor's mansion foyer sound (11) | 5.2 | 4.2 | duplicate |
| 12 | Crossing sound (12) | 0.19 | 0.12 | blip, duplicate |
| 13 | Copy of sound 12 (13) | 0.18 | 0.12 | blip, no-start, duplicate |
| 14 | Stop-only sound (14) | 3.4 | 3.1 | stop-only, duplicate |
| 15 | Dock cutscene sound (15) | 4.7 | 6.1 | - |
| 16 | Dock cutscene sound (16) | 2.3 | 2.0 | duplicate |
| 17 | Copy of sound 16 (17) | 2.3 | 2.0 | no-start, duplicate |
| 18 | Copy of sound 43 (18) | 2.2 | 2.3 | no-start, duplicate |
| 19 | Unused sound (19) | 2.5 | 2.0 | no-start |
| 20 | Copy of sound 28 (20) | 2.9 | 1.4 | duplicate |
| 21 | General store sound (21) | 0.17 | 0.04 | blip, duplicate |
| 22 | Village sound (22) | 0.16 | 0.04 | blip, duplicate |
| 23 | Copy of sound 7 (23) | 0.16 | 0.05 | blip, no-start, duplicate |
| 24 | Copy of sound 58 (24) | 0.68 | 0.12 | no-start, duplicate |
| 25 | Unused sound (25) | 1.4 | 2.3 | no-start |
| 26 | Stop-only sound (26) | 0.16 | past 12 | blip, stop-only, pc-continues |
| 27 | Stop-only sound (27) | 0.59 | past 12 | stop-only, pc-continues |
| 28 | Ship galley sound (28) | 2.9 | 1.4 | duplicate |
| 29 | Ship deck sound (29) | 2.9 | 1.4 | duplicate |
| 30 | Ship deck sound (30) | 1.5 | 3.6 | duplicate |
| 31 | Ship galley sound (31) | 0.19 | 0.12 | blip, duplicate |
| 32 | Fork in the road sound (32) | 1.5 | 3.6 | duplicate |
| 33 | Copy of sound 22 (33) | 0.16 | 0.04 | blip, no-start, duplicate |
| 34 | Governor's mansion foyer sound (34) | 2.9 | 1.4 | duplicate |
| 35 | Forest sound (35) | 0.16 | 0.05 | blip, duplicate |
| 36 | Forest sound (36) | 3.2 | past 12 | pc-continues, duplicate |
| 37 | Forest sound (37) | 0.21 | 0.19 | blip, duplicate |
| 38 | Copy of sound 5 (38) | 0.17 | 0.04 | blip, no-start, duplicate |
| 39 | Copy of sound 7 (39) | 0.16 | 0.05 | blip, no-start, duplicate |
| 40 | Copy of sound 35 (40) | 0.16 | 0.05 | blip, no-start, duplicate |
| 41 | Copy of sound 5 (41) | 0.17 | 0.04 | blip, no-start, duplicate |
| 42 | Fork in the road sound (42) | 2.9 | 1.4 | duplicate |
| 43 | Vista sound (43) | 2.2 | 2.3 | duplicate |
| 44 | Vista sound (44) | 0.16 | 0.01 | blip, duplicate |
| 45 | Vista sound (45) | 0.49 | 0.43 | duplicate |
| 46 | Vista sound (46) | 0.16 | 0.05 | blip, duplicate |
| 47 | Jail sound (47) | 1.1 | 1.6 | - |
| 48 | Kitchen sound (48) | 0.46 | past 12 | pc-continues |
| 49 | Sword trainer's house sound (49) | 0.16 | 0.04 | blip, duplicate |
| 50 | Sword trainer's house sound (50) | 3.4 | 3.1 | duplicate |
| 51 | Ghost ship room sound (51) | 1.2 | 0.68 | duplicate |
| 52 | Ghost ship room sound (52) | 0.49 | 0.43 | duplicate |
| 53 | Ghost ship hull sound (53) | 1.9 | 1.9 | - |
| 54 | Unused sound (54) | 0.65 | 0.1 | no-start |
| 55 | Copy of sound 6 (55) | 0.17 | 0.04 | blip, no-start, duplicate |
| 56 | Copy of sound 51 (56) | 1.3 | 0.68 | no-start, duplicate |
| 57 | Copy of sound 5 (57) | 0.17 | 0.04 | blip, no-start, duplicate |
| 58 | Ghost ship hull sound (58) | 0.68 | 0.12 | duplicate |
| 59 | Unused sound (59) | 0.26 | 0.43 | blip, no-start |
| 60 | Copy of sound 22 (60) | 0.16 | 0.04 | blip, no-start, duplicate |
| 61 | Circus tent sound (61) | 2.3 | 2.0 | duplicate |
| 62 | Circus tent sound (62) | 0.19 | 0.12 | blip, duplicate |
| 63 | Ship hull sound (63) | 0.16 | 0.05 | blip, duplicate |
| 64 | Ship hull sound (64) | 0.16 | 0.05 | blip |
| 65 | Ship hull sound (65) | 0.16 | 0.05 | blip, duplicate |
| 66 | Stop-only sound (66) | 0.22 | past 12 | blip, stop-only, pc-continues |
| 67 | Kitchen sound (67) | 0.16 | 0.05 | blip, duplicate |
| 68 | Low Street sound (68) | 0.16 | 0.05 | blip, duplicate |
| 69 | Kitchen sound (69) | 0.16 | 0.01 | blip, duplicate |
| 70 | Kitchen sound (70) | 0.49 | 0.43 | duplicate |
| 71 | Kitchen sound (71) | 0.16 | 0.05 | blip, duplicate |

## Rooms in the explorer

In the **By room** view each room lists the sounds its scripts start under **Sounds started here**
(81 sounds across 37 rooms; the SCUMM Bar lists 100, 101, 150 and 151). A shared global script counts only
when at most 4 rooms call it, so broad routines do not put a sound in every room. The 28 sounds no room
starts are the unreferenced effects above plus 110 and 160 (started by global script 149).

## Not verified

* No listening check. Peaks and durations come from the renders, not from ears.
* Names are places, not what the sound is. Naming a sound after its prop (a door, a bell) needs the object
  verb that starts it; only 3 effects (3, 31, 53) are started from object verbs.
* Where-started rooms are static: a start in a script does not prove the branch runs.
