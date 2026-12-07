# Room objects in Explore and Create

The game import decodes every room object (MI1 and MI2) into `room-objects.json` next to the
catalogue: name, position, size, image states, action (verb) table, parent and the index's
initial state. All of it is ARCHIVE DECODED. Which state the game shows at a given moment comes
from scripts and is **not** established here.

| Role | Meaning |
|---|---|
| Object with image | Named or interactive object that has images (items, doors, signs that change) |
| Scenery piece | Unnamed image with no actions (decor, script-swapped graphics) |
| Click area | Named or interactive object with no image (painted into the background) |
| Helper | No image and no actions |

## Explore

* **By type / By room** view selector. Objects are grouped under their room either way; the room
  view also lists the background and assets stored with that room (storage, not usage).
* Same-named objects in a room collapse (`coffin ×5`); object previews read "State N", with
  depth masks after the states. Object tags count in hexadecimal (`im0a` = state 10).
* **Assembled · Room objects**: background plus every image object at its decoded position,
  compiled from the original game files. *Room layers…* toggles groups and single objects and
  picks the state of multi-state objects. Images that are one colour the room never uses
  (likely placeholders, e.g. Woodtick door and hatch) start hidden.
* **Click areas** outlines interactive boxes with their names.

## Create

*Use in Create* on an assembled room adds one layer per object at its decoded position, in its
chosen state (or hidden). Object layers offer **Hidden (state 0)** as a waypoint image, so state
changes — door opening, an item disappearing — are ordinary keyframes on the timeline.

## Script-backed states (`object-states`)

```powershell
python -m scummbucket object-states F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA --descumm F:\Dev\SCUMMBUCKET\TOOLS\scummvm-tools-2.9.0\scummvm-tools-2.9.0-win32-x86_64\descumm.exe
```

The command disassembles every script with external descumm and writes
`%LOCALAPPDATA%\ScummBucket\object-states\<game>-<edition>\object-states.json`. The game import
does not depend on it; without the file the Workbench behaves as before. Details, evidence
levels and validation: [OBJECT_STATE_EVIDENCE_20261207](research/OBJECT_STATE_EVIDENCE_20261207.md).

With the file present, *Room layers…* on **Assembled · Room objects** offers:

* **Arrangement · As entered (script-backed)**: states the room's entry script sets
  unconditionally (SCRIPT-STATIC ALIGNED), including a room-local script it starts, up to that
  script's first yield. Every other object uses the index's initial state (ARCHIVE DECODED);
  state 0 is hidden. The default stays **First state**.
* **Suggest script-backed state sequences as Create keyframes**: objects with an ordered, timed
  run of constant state changes in one straight-line block get those changes as waypoints when
  the room opens in Create. Delays are converted at 60 jiffies per second (ENGINE-SOURCE
  BACKED); breakHere at 6 jiffies per frame (RUNTIME OBSERVED in Room 7 only); waits and
  variable delays get 1 s (AUTHORED). Repeating blocks repeat to the end of the scene.
