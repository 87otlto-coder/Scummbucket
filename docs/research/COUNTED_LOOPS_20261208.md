# Counted loops: scenery flipbooks in the script evidence (8 December 2026)

Branch `feature/flipbook-loops`, based on `integration/research-into-workbench` at a5f5ad0.
Code: `scummbucket/script_loops.py` (new), `object_states.build_evidence` (wires it in),
`ObjectStateLibrary.counted_loops` (new reader), CLI summary line. Fields:
[SCRIPT_EVIDENCE_SCHEMA](SCRIPT_EVIDENCE_SCHEMA.md#counted-loops-added-8-december-2026-schema-string-unchanged).
Tests: `tests/test_script_loops.py` (synthetic bytes and descumm text only).

## Problem

Rooms animate scenery by stepping through object numbers (or image states) in loops. The object
evidence only resolved a variable from a constant in the same straight-line block, so a loop such
as MI1 Room 28 local 208 (`drawObject(Local[1]); breakHere; Local[1]++; unless (Local[1] >
Local[2]) goto …`) produced nothing.

## What was built

1. **Loop instructions kept** with descumm-verified spans (bytes fill the span to the next descumm
   start; constants and jump targets equal descumm's text): move, add, subtract, multiply,
   divide, increment, decrement, Exprmode (stack program, nested getRandomNr), getRandomNr,
   isEqual/isNotEqual/isGreater/isLess/isLessEqual/isGreaterEqual, equalZero/notEqualZero,
   jumpRelative. Indexed variables: a constant index is folded (`Var[334 + 2]` → `Var[336]`), a
   variable index is resolved when its value is known. ScummVM functions are listed in the module
   docstring and in `counted_loops.engine_source`.
2. **Arguments followed** per call site: `startScript`/`chainScript` arguments bind the callee's
   `Local[n]`, the rest are 0 (`getWordVararg` zeroes all 25). Random arguments are enumerated,
   one binding per value (at most 32).
3. **Counted-loop recogniser**: a static walk per binding unrolls loops whose variable, bound and
   step resolve; drawObject's same-box peers are cleared (`object_states.assignments`); timing
   from breakHere (6 jiffies, RUNTIME OBSERVED in Room 7 only) and delay. Bounded (20000
   instructions, 512 object operations per walk). Unresolved loops are UNKNOWN with the reason.
4. **Rooms**: walks start at every entry script and every object verb handler, and follow room
   local scripts and global scripts they start, with the call path recorded.
5. **Output**: loop runs appended to `sequences` (same step shape, `origin: "counted-loop"`,
   call path, binding, assumptions) and a `counted_loops` section. Earlier fields unchanged
   (checked against the backups below: every key other than `sequences`, `summary` and the new
   `counted_loops` is identical; the earlier `sequences` are the unchanged prefix; `summary` is
   identical apart from the new `counted_loops` entry).

## MI1 Room 28 (Scumm Bar), validated against descumm

The brief said the entry script starts 204 and 205, which start 208 and 209. descumm shows one
more level: entry (`Var[163] = (365 - 341) / 3` = 8) → `startScript(204)` → (when `VAR_MACHINE_SPEED
> 0`) `startScript(210,[],F)` → 210 loops for ever: `Local[1] = getRandomNr(Var[163])`,
`Local[0] = 341 + Local[1] * 3`, then `startScript(209,[Local[0]],F,R)` when the object has class
134, else `startScript(208,[Local[0]],F,R)`, then `delayVariable(getRandomNr(18) + 24)`. 204 sets
`Var[163] = (350 - 341) / 3` = 3 when `VAR_MACHINE_SPEED == 1`.

* **Bindings**: Local[0] ∈ {341, 344, …, 365} (9 values) with Var[163] = 8, {341 … 350} with
  Var[163] = 3. Var[163] is used after 210 yields (WaitForCamera) under the recorded assumption
  that no other script changes it meanwhile. 205 starts no flipbook.
* **208** (each pirate N = Local[0]): draws N, N+1, N+2, N+2, N+1, N, one frame apart: 0, 100,
  200, 300, 400, 500 ms, script ends at 600 ms. Both loops resolved, 3 iterations each. The three
  objects of each pirate share a box, so each draw clears the other two (peer_reset).
* **209**: depends on `getState(N) == 1` (not evaluated, both outcomes kept): N, N+1, N+2 or
  N+2, N+1, N, one frame apart (0, 100, 200 ms, ends 300 ms).
* Between two flipbooks 210 waits 24–42 jiffies (400–700 ms); 210 itself has no object loop, so
  this gap is in its descumm text and `call_path`, not in a run.
* Also resolved in the room: **206** (objects 335–340 and 370–372, one frame per step, repeating
  every 600 ms), **207** (369/368 alternating with delay 60 / 120 jiffies and a WaitForCamera
  each pass, AUTHORED 1000 ms; 100 passes), **204**'s setup loop (setState 341 … 365 step 3,
  untimed) and the entry script's 373–377 loop (untimed).
* **UNKNOWN**: local 200 (`drawObject(getRandomNr(2) + 325)`: object is one of 325–327).
* Room 28 now has 92 loop runs (208: 27, 209: 54, 206: 9, 207: 2) next to 2 straight-line runs.

## Counts

| | MI1 (DOS VGA floppy) | MI2 (DOS VGA) |
| --- | --- | --- |
| Scripts with an object loop | 59 | 62 |
| Object loops | 102 | 106 |
| Timed loops with a variable object or state | 44 | 69 |
| … resolved | 32 | 31 |
| … UNKNOWN | 12 | 38 |
| New loop sequences (object runs) | 378 | 84 |
| Rooms with new sequences | 20: 8, 11, 12, 14, 15, 25, 28, 37, 40, 41, 42, 50, 52, 70, 71, 74, 75, 77, 82, 86 | 18: 9, 14, 35, 43, 44, 47, 52, 55, 62, 79, 86, 87, 100, 104, 105, 106, 108, 110 |
| Runs by start | entry 350, verb handler 12, walked alone 16 | verb handler 45, entry 28, walked alone 11 |

"Timed loops with a variable object or state" is wider than the brief's estimate (about 30 MI1
scripts and 9 MI2 scripts drawing a variable object) because MI2 animates mostly by variable
image state (`drawObject(obj, setImage(Local[n]))`), which is counted here too.

## Every timed variable-object loop left UNKNOWN

MI1 (12):

| Script | Loop | Reason |
| --- | --- | --- |
| global 152 | 0x93–0x1eb | not reached: an earlier loop's exit test reads Var[11], set outside the script |
| room 28 local 200 | 0x0–0x15 | object is a random choice 325–327 |
| room 30 local 201 | 0x1f–0x4a | object read from Var[224], set outside the script |
| room 31 local 207 | 0x0–0x1b | exit test is `getState(Local[1]) == 0` |
| room 35 local 209 | 0x0–0x35 | object is a random choice 462–471 |
| room 37 local 206 | 0x0–0x1d | exit test depends on a random value (0–2) |
| room 51 local 201 | 0x0–0x24 | object is a random choice 613–615 |
| room 59 local 202 | 0x6–0x2e, 0x3a–0x62 | object is a random choice (687–689, 684–686); exit test also reads `getState(682)` |
| room 59 local 205 | 0x0–0xa4 | exit test is `getState(Local[3]) == 0` |
| room 75 local 202 | 0x4–0x35 | object is a random choice 777–779 |
| room 78 local 200 | 0x0–0x24 | object is a random choice 821–837 |

MI2 (38), grouped by the summary's reason class:

* **Random value (22)**: global 128 (state 1–15), global 60 (state 1–3), room 20 local 209,
  room 22 local 203 (2 loops), room 24 local 200, room 44 local 201 (state random; object 0, 465
  or 466 from game-state Var[524]), room 47 local 203 (3 loops, state 2–6), room 47 local 212
  (repeat count 5–10 from getRandomNr), room 55 locals 201–207 (7 loops: a random state redrawn
  until it differs from the previous one), room 75 local 200, room 79 local 217, room 81 local
  206, room 97 local 213.
* **Not reached (12)**: global 48 (5 loops; a large dispatcher whose walks end first), room 19
  local 203 (1), room 33 local 204 (2, behind an unresolved Var[309] test), room 34 local 201
  (3; the walks cycle in the script's main loop first; this is the Room 34 object 358 states 2–15
  case), room 55 local 202 (after `stopScript(0)`).
* **Variable set elsewhere (3)**: global 130 (Var[11]), room 33 local 204 (2, state from Var[309]).
* **Indexed variable (1)**: room 19 local 205 (state read through an indexed variable).

The per-loop reasons are in `counted_loops.scripts[].visits[].loops[].reasons`.

## Evidence and limits

* Loop runs are SCRIPT-STATIC ALIGNED: static walks of descumm-verified instructions. Nothing is
  RUNTIME OBSERVED. A run for one binding of a random argument is one possible outcome, not what
  the game shows at a given moment; `binding_sources` and `assumptions` say which choices and
  untested branches it rests on.
* Frame length 6 jiffies is RUNTIME OBSERVED in Room 7 only; waits and variable delays are
  AUTHORED 1000 ms (as before).
* Calls inside global scripts are not followed. Object verb handlers are walked with unknown
  locals. Nested Exprmode opcodes other than getRandomNr (getActorX/Y, getActorFacing, …) are
  not decoded: those instructions are unverified and the variable they write becomes unknown
  (MI1: 57 of 14 803 decoded instructions, MI2: 69 of 29 976; every other decoded instruction
  agrees with its bytes and descumm's text).
* A repeating walk keeps one period; operations before the period that do not repeat are counted
  in `lead_in_operations` and dropped from the run (e.g. 206's first pass starts in another phase).
* Workbench: loop runs reach the existing suggested sequences through `room_sequences` (first run
  per object wins, straight-line runs come first). The Workbench description does not yet show
  `origin`, `binding` or `assumptions`; that belongs to the Workbench thread (its files were out of
  scope here).

## Rebuilt evidence files

`python -m scummbucket object-states <game> --descumm descumm.exe` (ScummVM Tools 2.9.0) into
`%LOCALAPPDATA%\\ScummBucket\\object-states\\`:

| Game | Backup kept | New file |
| --- | --- | --- |
| monkey-dos-vga-floppy | `object-states.schema2-backup-20261208.json` (6 417 766 bytes) | 9 497 076 bytes, 1651 scripts, 0 failed |
| monkey2-dos-vga | `object-states.schema2-backup-20261208.json` (8 906 056 bytes) | 11 151 827 bytes, 2144 scripts, 0 failed |
