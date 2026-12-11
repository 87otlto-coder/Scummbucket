# MI1 music and sound evidence (7 December 2026)

Monkey Island 1, English DOS VGA floppy (SCUMM v4, `000.LFL` MD5 `15e03ffbfeddb9c2aebc13dcb2a4a8f4`).
Generated with `python -m scummbucket music-labels <MI1 folder> --descumm <descumm.exe>
--special-edition-root F:\Dev\SCUMMBUCKET\FIXTURE`; the index (`music-labels.json` + 39 MIDI files)
stays in `%LOCALAPPDATA%\ScummBucket\music-labels\monkey-dos-vga-floppy` and is not committed.
descumm: ScummVM Tools 2.9.0 win32-x86_64, flags `-4 -o -h -i`.

## Formats (ENGINE-SOURCE BACKED)

Read in the ScummVM 2026.4.0 tree at `TOOLS\ScummVM-MI2-iMUSE-Trace-20261128`:

* `sound.cpp` `readSoundResourceSmallHeader`: a sound whose own tag is `RO` goes to iMUSE as
  `"RO"` + payload; a `SO` sound's first `AD` child goes through `convertADResource`.
* `midiparser_ro.cpp`: RO is one stream at 120 PPQN and a fixed 500 000 us quarter note, so
  240 ticks per second. `F0 n` / `F1 n` are delays, `Ax` a one-byte marker, `00` the end and
  `FF` the end with loop. `imuse_player.cpp`: RO has no MDhd, so the default speed applies.
* `convertADResource`: `0x80` marks music; speed byte gives the quarter note
  (500 000 × 256 / speed us at 480 PPQN), a play-once flag, 8 channels and 8 × 16 instrument
  bytes, then one track with a 160-tick lead-in. AdLib instruments are OPL registers, so the
  General MIDI preview reproduces only the notes (labelled "approximation").

`scummbucket/mi1_music.py` implements both conversions. All 39 music renditions (19 AdLib,
20 MT-32: 104–107 and 154–157 are byte-identical copies) convert with no diagnostics, and the
Windows MCI sequencer opens all 39 with a length within 0.5 s of the computed duration.
Sound 110's AdLib part needs the bounded-prefix recovery (a trailing chunk overruns the resource).

## Which sound plays: the sound-card table (SCRIPT-STATIC ALIGNED)

Global script 1 tests `VAR_SOUNDCARD == 4` (ScummVM `vars.cpp`: 4 = Roland for DOS MI1, 3 = AdLib)
and sets 19 music variables `Var[75..97]` to 150–168 in that branch and to 100–118 otherwise.
Every pair differs by exactly 50, and no other verified instruction writes these variables.
Rooms then start music only through those variables. This makes the 100+n / 150+n pairing
script evidence, independent of the earlier size heuristic.

## Pair comparison (AdLib 100+n against MT-32 150+n)

Percussion (channel 10) left out; AdLib aligned on the first note and stretched 0.9–1.1×; a match is
the same pitch within 60 ms. Verdict on the share of MT-32 notes matched: agree ≥ 90 %, partly ≥ 50 %.

| Variable | AdLib | MT-32 | AdLib s | MT-32 s | Loops | MT-32 notes matched | AdLib notes matched | Verdict | Started in |
|---|---|---|---|---|---|---|---|---|---|
| Var[76] | 100 | 150 | 29.9 | 29.5 | yes/yes | 78% of 534 | 56% of 754 | partly | 45 cu-church; global 117, 118, 127 |
| Var[75] | 101 | 151 | 22.8 | 22.4 | yes/yes | 85% of 380 | 58% of 561 | partly | 28 bar |
| Var[77] | 102 | 152 | 74.1 | 72.7 | no/no | 39% of 1027 | 38% of 1059 | differ | 19 sh-deck |
| Var[78] | 103 | 153 | 56.3 | 56.6 | yes/yes | 100% of 197 | 100% of 197 | agree | 34 high-stre, 78 church |
| Var[81] | 104 | 154 | 9.3 | 9.1 | no/no | 97% of 126 | 71% of 171 | agree | 96 part1 |
| Var[82] | 105 | 155 | 9.3 | 9.1 | no/no | 97% of 126 | 71% of 171 | agree | global 119 |
| Var[83] | 106 | 156 | 9.3 | 9.1 | no/no | 97% of 126 | 71% of 171 | agree | global 104 |
| Var[84] | 107 | 157 | 9.3 | 9.1 | no/no | 97% of 126 | 71% of 171 | agree | global 128 |
| Var[85] | 108 | 158 | 23.4 | 22.4 | yes/yes | 98% of 247 | 65% of 374 | agree | 38 lookout |
| Var[86] | 109 | 159 | 39.7 | 39.9 | yes/yes | 100% of 286 | 71% of 403 | agree | 58 damnfores |
| Var[87] | 110 | 160 | 92.2 | 93.6 | no/no | 46% of 1903 | 33% of 2653 | differ | global 149 |
| Var[88] | 111 | 161 | 25.8 | 25.4 | yes/yes | 87% of 312 | 53% of 513 | partly | 77 gh-deck |
| Var[89] | 112 | 162 | 30.5 | 60.6 | yes/yes | 39% of 550 | 40% of 536 | differ | 85 melee |
| Var[92] | 113 | 163 | 23.8 | 44.8 | yes/yes | 42% of 722 | 70% of 431 | differ | 51 circus-te; global 127 |
| Var[93] | 114 | 164 | 39.7 | 41.9 | yes/yes | 100% of 245 | 68% of 362 | agree | 34 high-stre |
| Var[94] | 115 | 165 | 29.1 | 28.6 | yes/yes | 99% of 198 | 56% of 353 | agree | 29 fortune, 65 hellhall; global 105 |
| Var[95] | 116 | 166 | 25.4 | 50.6 | yes/yes | 21% of 266 | 19% of 294 | differ | 2–6 monkey-1…5, 12 monkey-he |
| Var[96] | 117 | 167 | 56.5 | 54.9 | no/no | 99% of 506 | 72% of 701 | agree | global 140 |
| Var[97] | 118 | 168 | 44.2 | 42.8 | yes/yes | 99% of 418 | 63% of 658 | agree | 83 cu-dock; global 140 |

11 agree, 3 partly, 5 differ. Loop flags agree in all 19 pairs (AdLib play-once flag against the
RO `FF`/no-end byte), and durations agree within 6 % except 112, 113 and 116, whose MT-32 version is
about twice as long. "Differ" means a different arrangement or length for the same scripted moment,
not a different cue: the script table pairs all 19. The AdLib side has more melodic notes in 16 of
19 pairs (it plays rhythm on melodic channels; the MT-32 side has a drum channel).

Only "agree" pairs are described as "MT-32 version of sound N"; the others say "plays instead of
sound N" with the match share.

## Script evidence for sounds (SCRIPT-STATIC ALIGNED)

`script_relationships.object_events` now keeps `startSound`, `stopSound`, `startMusic` and
`stopMusic` (opcodes from ScummVM `script_v5.cpp`; v4 inherits them) with constant or variable
operands, and `object_states.sound_evidence` collects them. Of 1,651 MI1 scripts, 1,183 disassemble
with verified instruction boundaries; none failed.

| Operation | Constant | Sound-card variable | Other variable |
|---|---|---|---|
| startSound | 99 | 36 | 11 |
| stopSound | 31 | 36 | 3 |

No `startMusic`/`stopMusic` occur in MI1; descumm's text agrees with every constant operand.
88 sound numbers are referenced; 84 of the 109 located sounds are started by some script. All 38
music sounds (100–118, 150–168) are started, through the sound-card variables.

**No script starts** (with a resolvable number): 1, 8, 9, 13, 14, 17, 18, 19, 23, 24, 25, 26, 27,
33, 38, 39, 40, 41, 54, 55, 56, 57, 59, 60, 66 (25 effects). 14, 26, 27 and 66 are stopped by a
script but never started with a constant. Costume sound commands, which can start effects, were not
checked (UNKNOWN).

**Unresolved operands (14):** `Var[100]` in global 98 (six starts; the variable takes many unrelated
values elsewhere), `Var[163]` in room 58 (three), and locals in global 159 and rooms 53 and 75.

## Special Edition

No MI1 Special Edition files (`Monkey1.pak`, XACT banks outside MI2 folders) exist under
`F:\Dev\SCUMMBUCKET\FIXTURE`; the search is recorded in the index. Task 5 (cue-name mapping) is
blocked on those files.

## Not verified

* No runtime capture confirms which variable value a real MT-32 or AdLib session uses, or what the
  instruments sound like. MIDI previews are General MIDI approximations.
* Where-played rooms are static: a start in a room script does not prove the branch runs.
* RO `Ax` markers are kept as MIDI marker meta events; their iMUSE meaning for MI1 is UNKNOWN.
