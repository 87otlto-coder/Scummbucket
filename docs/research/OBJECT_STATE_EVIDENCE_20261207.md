# Object states set by scripts: descumm-aligned evidence (7 December 2026)

Branch `feature/object-state-evidence`, based on `integration/research-into-workbench` at `9842d52`.
Phases advanced: P4 (script-controlled scenery) and P6 (Workbench exposure).

## Method

* **Inputs (read-only):** MI2 DOS VGA `MONKEY2.000/.001` (the `.001` SHA-256
  `ad045372e0d49626503bb50fca29a687ec8e01ef75d9b8bca702a366d143819e`); MI1 English DOS VGA
  floppy `000.LFL` + `DISK01-04.LEC`. No game data, script text or generated evidence files are
  committed.
* **Disassembler:** ScummVM Tools 2.9.0 `descumm.exe` (win32-x86_64 build, SHA-256
  `e93733904ae647985e2a498d7c564cb0d37c85ea3ecea87d15f230c08b6955c5`), extracted to
  `F:\Dev\SCUMMBUCKET\TOOLS\scummvm-tools-2.9.0\`. Flags `-5 -o -h -i` (MI2), `-4 -o -h -i` (MI1).
* **Engine source (ENGINE-SOURCE BACKED):** ScummVM commit
  `7d2709da5136866589f7602f5f5a7b17de03420e`, `engines/scumm/script_v5.cpp` (`setupOpcodes`,
  `o5_setState`, `o5_drawObject`, `o5_setClass`, `o5_setOwnerOf`, `o5_pickupObject`,
  `o5_breakHere`, `o5_delay`, `o5_delayVariable`, `o5_wait`), `script_v4.cpp` (v4 overrides:
  the whole `0x05`/`0x25`… family is `drawObject` with GF_SMALL_HEADER operands
  `obj, x, y`; `0x50/0xD0` is `o4_pickupObject`), `object.cpp` (`drawRoomObjects`: state 0 is
  not drawn; state is masked with `0xF`), `scumm.cpp` (script delays are decremented in
  jiffies, 60 per second).
* **Alignment:** every script boundary is a descumm-emitted instruction whose opcode byte
  matches the original bytes (`script_relationships.verified_starts`). Object operands are
  decoded from the original bytes between that start and the next one; the decode must consume
  exactly that span, and its constants must equal the numbers descumm prints for the line
  (variable references excluded). Only rows that pass both are used.
* **Variables:** an operand is resolved only when the same straight-line block (no jump target,
  jump, stop, yield, script call, or other mention of the variable in between) assigns it a
  constant with an immediate `move`; such rows are labelled `resolved_variable`, separate from
  `constant`.
* **drawObject peer reset:** `o5_drawObject` sets every local object with the identical
  rectangle to state 0 before setting the drawn object's state. The analysis applies this using
  the decoded object rectangles (`peer_reset` rows).

Nothing here establishes that a branch runs, which story state the player is in, or what the
engine draws. Static order and delays are SCRIPT-STATIC ALIGNED; they are not RUNTIME OBSERVED.

## Corpus results

| | MI2 (v5) | MI1 (v4) |
| --- | ---: | ---: |
| Script chunks enumerated | 2,144 | 1,651 |
| ┗ global / entry / exit / local / verb chunks | 167 / 110 / 110 / 612 / 1,145 | 170 / 83 / 83 / 376 / 939 |
| Disassembled and boundary-verified | **1,692** | **1,183** |
| No verb entries / empty body (nothing to disassemble) | 452 / 0 | 466 / 2 |
| Failed | **0** | **0** |
| Object operations with a known object (drawObject / setState / setClass / setOwnerOf / pickupObject) | 894 / 478 / 531 / 179 / 426 | 541 / 311 / 440 / 115 / 134 |
| Object operations whose object is a runtime variable | 233 | 201 |
| Constant operands agreeing with descumm text | **2,741 / 2,741** | **1,742 / 1,742** |
| State operands resolved from same-block constants | 7 | 0 |
| Distinct objects referenced | 545 | 451 |
| Rooms whose entry script settles at least one state | 16 (111 object states) | 15 (67) |
| Conditional entry-script state changes (shown, not applied) | 185 | 365 |
| Timed straight-line state sequences | 86 | 75 |
| Image objects in kits that get a suggested sequence | 57 | 69 |

MI2 scripts assign `VAR_TIMER_NEXT` the constants 6 (5 times), 0 (2) and 2 (2), and variables
in 6 places. Every Room 7 SBP4 capture sample recorded `VAR_TIMER_NEXT = 6` (RUNTIME OBSERVED),
so breakHere is converted at 6 jiffies (100 ms). That is a Room 7 observation, not a game-wide
constant.

## Validation targets

### MI2 Room 34, object 358 (16 image states)

Referenced only from Room 34 local scripts 201 and 202: `drawObject(358, setImage 1)` (5 + 2),
`setState(358, 0)` (4 + 2), and `drawObject(358, setImage Var[100])` (2 + 2). In LSCR 201 the
variable is computed at runtime: `Var[100] = getRandomNr(2)`, `Var[100] += Var[483]`, and a
value of 16 is replaced by 15. `Var[483]` is written by globals 64, 92, 118 and 120. So states
2–15 are reachable only through runtime values; no instruction selects state 16 directly, and
this code clamps 16 to 15. **Which states appear, and in what order, stays UNKNOWN statically.**
The verified constant run (state 1, one frame, then 0, in a repeating block) is offered as a
suggested sequence.

### MI2 Room 103 (`open-cred`) mask objects

All 18 image objects (1116–1133, two images each, index state 0) are referenced only by
global 52, which draws each with state 1 and with state 2 (36 constant `drawObject` rows).
Room 103's entry script sets no object state, and no room-103 script uses a variable object.
Order within global 52 is not a per-object timed run, so no sequence is suggested.

### MI2 Room 7, Woodtick door (41) and hatch (42)

**No instruction with a known object operand references 41 or 42** in any MI2 script. Both have
index state 0 and are flat single-colour images. One Room 7 script operation and 232 elsewhere
use a variable object, so a dynamic reference cannot be ruled out: **UNKNOWN, but no static
evidence that they are ever drawn.** They stay hidden by default.

### MI2 Room 13, Largo's door (108) and laundry claim ticket (111)

Room 13 ENCD sets 108 to 1 or 2 and 111 to 0, 2 or 3 on **conditional** paths only (nothing
settled at entry). LSCR 200 sets 108 and 100 to 1; LSCR 213 sets 108 to 0/1/2 and 111 to
0/1/2/3 with `setClass(111, …)` calls; global 53 sets 108 and 100 to 1. This agrees with
ScummVM's MI2 Room 13 workaround in `o5_setState` (script 200 `setState(108, 1)`; "script
13-213 … properly resets the state of the … laundry claim ticket part of the door"): the
static evidence finds exactly those scripts touching those objects (ENGINE-SOURCE cross-check).
**Runtime cross-check BLOCKED:** the Largo ScummVM traces (`ScummVM-ActorTrace-Largo-20261202`
and the `M4-Largo-*` captures) load a Room 7 save and log actor and palette state; no capture
covers Room 13 or logs object states.

### MI2 single-image objects that start hidden

The reported 252 figure could not be reproduced from the repository. With a reproducible
definition (image objects in kits, one image state, index state 0) there are **428**; **228**
now have at least one descumm-verified reference with a known object. Of the 328 that the
earlier byte-pattern survey gave no candidate, **129** are now referenced. The rest have no
constant reference; variable-object operations could still reach them (UNKNOWN).

### MI1 Room 28 (Scumm Bar) pirates

Index state 0 for all 48 image objects and nothing settled by the entry script, so *As entered*
shows none of them: the room's look comes from local scripts started by the entry script.
Constant evidence: LSCR 207 draws 369, waits 60 jiffies, draws 368 (resetting same-rectangle
369 to 0), waits 120 jiffies and loops: a 3,000 ms two-frame cycle, offered as a suggested
sequence for 368 and 369. The pirate groups (341–367 in same-rectangle triples) are animated by
LSCR 208/209 (`drawObject(Local[1])` counted loops over `Local[0]..Local[0]+2`), started by
LSCR 210 with `Local[0] = 341 + 3 × random`, and LSCR 200/206 animate 325–327, 335–340 and
370–372 the same way. All of these use variable object operands, so **their frames and order
are UNKNOWN under the current rules**. A counted-loop recogniser would turn them into evidence;
it is not implemented here.

## Workbench

* `ObjectStateLibrary` loads evidence files from `%LOCALAPPDATA%\ScummBucket\object-states`.
* Room-object kits keep **First state** as default and add **As entered (script-backed ·
  SCRIPT-STATIC ALIGNED)** when the room has entry evidence.
* Image objects with a suggested sequence can carry it to Create as waypoints (opt-in
  checkbox), with each sequence's script, states, duration and repeat period shown.

## Limitations

* Static reading only; conditional paths, story state, other scripts and runtime variables
  decide what is shown.
* Global scripts started from an entry script are not followed; room-local ones are followed
  up to their first yield or branch.
* Counted loops and computed objects are not interpreted.
* `drawRoomObjects` masks state with `0xF`; how state 16 behaves for object 358 was not tested
  and this code path never sets it.
* breakHere duration is a Room 7 runtime observation applied everywhere.
