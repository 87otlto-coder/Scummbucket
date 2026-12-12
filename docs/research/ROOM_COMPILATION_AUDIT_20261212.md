# Faithful room compilation: audit, part 1 (MI1 Room 28 and the transparency question)

12 December 2026. Branch `claude/project-thread-cuq3wd`, built on `feat/create-layer-groups`
(which already contains `integration/research-into-workbench`, `main` and commit 7b4e90e).
Everything below was checked against the owner's original game files in a private workspace; this
document holds ids, counts and script text references only, no game data.

Evidence labels: ARCHIVE DECODED, ENGINE-SOURCE BACKED, SCRIPT-STATIC ALIGNED, RUNTIME OBSERVED,
AUTHORED, UNKNOWN. Anything not proven is marked *suggested*.

## 1. Transparency hypothesis: refuted for MI1, nothing wrong found in MI2

Hypothesis (owner): object images show holes because palette colours are treated as transparent.

New tool: `python -m scummbucket transparency-audit <game> --output audit.json --markdown audit.md
--room 28`. For every object state of every room it counts the pixels that use the room's
transparent index, the pixels that become see-through, and which strip codecs signal transparency.

| Game | Object states | Decoded | Empty | With a transparent-codec strip | With any see-through pixel | Opaque pixels that carry the transparent index |
| --- | --- | --- | --- | --- | --- | --- |
| MI1 DOS VGA floppy (v4) | 939 | 606 | 333 | 0 | 0 | 0 |
| MI2 DOS VGA (v5) | 1597 | 1047 | 550 | 556 | 556 | 0 |

* **MI1**: no object image in the whole game uses a transparent strip codec (its 3,175 strips use codecs
  1, 14-18 and 26-28: raw and the opaque "basic" codecs), so no pixel is ever see-through. Every Room 28 object
  (chandelier 335-340, fire 325-327, pirates 341-369, chain 370-372) decodes as a fully opaque
  rectangle (ARCHIVE DECODED). The transparent index is irrelevant in MI1: v4 rooms have no TRNS
  block and the engine's default (255) is only applied by the transparent codecs, which MI1
  objects never use (ENGINE-SOURCE BACKED: ScummVM `room.cpp` falls back to 255 without TRNS;
  `gfx.cpp` applies it only for codecs 34-38, 44-48, 84-88, 124-128, 149).
* **MI2**: 556 states have transparent strips, as expected for v5 sprites. In no state is the TRNS
  index present inside an opaque strip, so even a colour-keyed renderer would not punch holes; the
  decoder honours each strip's own flag (`opaque_pixels_with_transparent_index` is 0 everywhere).
  364 states are mostly see-through and 59 mix transparent and opaque strips; these are listed in
  the full audit (part 2) for a visual check, not as defects.

So the missing candle bodies and patron pieces in MI1 Room 28 do **not** come from transparency.
What the decoded frames do show: chandelier frames 338-340 (the far swing) are drawn mostly in
palette index 0 (black) with yellow flames and a blue hat outline, while frames 335-337 show the blue
candles and the pirate in colour. If the original shows colour in those three frames, the decoder
is wrong for them; if it shows the dark silhouette, the art is as stored. This needs the original's
look (owner screenshot of the far swing), recorded as UNKNOWN until then.

## 2. Held pose after a non-repeating pass: the drinker (objects 362-364)

What the scripts do (SCRIPT-STATIC ALIGNED, descumm of Room 28):

* entry starts local 204, which sets the first piece of every pirate group (341, 344, ... 365) to
  state 1 and starts local 210 (when `VAR_MACHINE_SPEED > 0`).
* local 210 loops for ever: picks a group `341 + 3 * getRandomNr(Var[163])`, then
  `if classOfIs(group, [134])` (class 6 set) starts local 209, else local 208; waits 24-42 jiffies.
* local 208 draws first, second, third, third, second, first (one frame each).
* local 209 plays forward (first to third) when the first piece is in state 1, else backward.
* `drawObject` sets the drawn piece to state 1 and every object with the same position and size to
  state 0 (ENGINE-SOURCE BACKED, ScummVM `o5_drawObject`), so the last piece drawn stays on screen.

Index classes (ARCHIVE DECODED): class 6 is set on 344, 350, 356 and 365 only. The drinker's group
(362) has no class 6, so the game plays local 208 and he **rests on 362** (seated, bottle down)
between passes; 363 and 364 (bottle raised) appear only during the 600 ms pass.

What was wrong: the kit took the first evidence run per object, which was local 209's forward
branch, for every group. The drinker therefore played 362, 363, 364 and held 364 (bottle raised)
until his next turn, so he "drinks most of the time". The owner's guess that the rest pose is the
bare background is ruled out: the Room 28 background has no pirate at that table, so hiding all
three pieces would remove him.

The rule, now in `suggested_keyframes()` (shared by Explore and Create):

1. One script per caller and argument binding. When the evidence records the branch a pass was
   started under, a `classOfIs` test on a passed argument is evaluated with the index classes
   (ARCHIVE DECODED; a script could change classes at runtime, which is not modelled). Evidence files
   built before this change have no branch record: the pass that needs no unevaluated condition is
   used and the description says "class test not in this evidence file (rebuild object-states)".
2. Passes take turns across the caller (all nine groups, whether 208 or 209), in argument order with
   a 550 ms gap (AUTHORED; the game picks at random).
3. A script with several branches for one binding (209: forward, backward) plays them in
   successive rounds, so class-6 groups alternate between their third and first piece.
4. Between passes the last piece drawn stays: the rest pose is what the pass ends on.

Tests: `tests/test_room_kit_held_pose.py` (sanitised shapes of the real evidence) and
`tests/test_script_loops.py::BranchRecordTests` (the call path now records `argument_names` and the
unevaluated conditions it sits `under`). **The owner must rebuild `object-states.json` once** for
rule 1 to use the class evidence.

## 3. Fireplace (objects 325-327): why it looks static

local 200 (started by the entry script, unconditionally) loops `drawObject(325 + getRandomNr(2))`
then `breakHere`: a random one of the three fire pieces every frame (SCRIPT-STATIC ALIGNED). The
counted-loop recogniser marks this loop UNKNOWN ("object is one of 325..327 (getRandomNr(2))"), so no
sequence reaches the kit and the fire keeps its first piece. Cause: missing keyframes, not wrong
roles. Planned fix (part 2): a seeded random flipbook, one frame per piece, labelled AUTHORED order.

## 4. Chandelier (335-340) and other Room 28 scenery

* local 206 cycles 335 → 340 (one frame each) and the chain 370-372 alongside, for ever
  (SCRIPT-STATIC ALIGNED). It runs only when `Var[195] < 3` (before the story moves on) and
  `VAR_MACHINE_SPEED > 0`; the right-hand chandelier is part of the room background and never moves.
* local 207 (368/369, a pirate who flips once a second for 100 cycles) runs only when
  `VAR_MACHINE_SPEED == 2`: shown today as if always on. Part 2 makes machine-speed branches a
  labelled option.
* When `Var[195] >= 3`, local 204 sets 335-369 to state 0 and removes actor 3: the pirates leave.

## 5. Room-object hiding (commit 7b4e90e)

Kept. `tests/test_room_object_layers.py` covers it: objects skipped for lacking a packaged image
keep the room's own copy (the test fails on the code before 7b4e90e and passes now).

## 6. Rooms most likely affected (first pass, new evidence and kit, default phase)

* Same script-choice or branch problem: MI1 12 (box 145-147 mixes locals 202 and 203; box 150-152
  mixes global 91 and local 201).
* Two pieces of one spot visible at once (symptom d): MI1 12 (150 + 152), 37 (484 + 485 at start),
  89 (283 + 287 at start); MI2 9 (77 + 84 at start), 105 (1139 + 1142), 107 (1147 + 1150,
  1148 + 1152 at start).
* Range movers whose passes should chain (from one position to the next): MI1 86 (873-877,
  878-882, local 201 moves between any two of five positions).
* Remaining rooms of the owner's heuristic list (MI1 11, 23, 50, 76, 79, 81, 82, 89; MI2 14, 28, 44,
  69, 79, 104, 105, 106) are covered by the full audit in part 2.
