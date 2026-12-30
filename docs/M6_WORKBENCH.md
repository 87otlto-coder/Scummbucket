# Creative Workbench on Windows

From the current ScummBucket checkout, install the desktop extra using a Windows Python
installation with Tcl/Tk enabled.

```powershell
python -m pip install -e '.[workbench,fontstudio]'
python -m scummbucket.workbench
```

Under **Import game files**, choose **Game folder** or **Game file, ZIP, SE .pak or Doom .wad** and select an original DOS VGA game folder,
one of its resource files, or a ZIP containing the original game files.
Monkey Island uses `000.LFL` and the matching disk files. Monkey Island 2
uses `MONKEY2.000` and `MONKEY2.001`. Owners of the Steam *Monkey Island 2 Special Edition* can
instead choose the Steam game folder (for example `D:\SteamLibrary\steamapps\common\Monkey2`) or its
`monkey2.pak`: the classic DOS files inside the pak are copied once to
`%LOCALAPPDATA%\ScummBucket\pak-classic` and imported from there. The Special Edition's own art and
audio are not read. Refer to **Coverage** for details
on missing or unsupported media and see the displayed source location to
check which copy of the game was imported.

The installer and normal first launch contain no commercial game media.
Import reads the supplied game files and writes a private, validated cache
under `%LOCALAPPDATA%\ScummBucket\game-libraries`. Keep the original files
together. The app reuses a validated cache on repeat import of the same
source. It remembers local imports, the active game, window geometry and
annotations in `%LOCALAPPDATA%\ScummBucket\workbench.json`. Use
`--settings` to select a separate profile.

Under **Import game files → Advanced**, choose **Register portable catalogue** to
reuse a local catalogue and its associated media in place. Select the M4
portable `catalogue.json` or the consolidated M5 `library/catalogue.json`
under your private fixture output folder. The Workbench validates archive
provenance, referenced media hashes, and linked room and audio evidence.
The library selector distinguishes portable registrations from game-file
imports, even for the same edition. Both kinds of reference persist in
the local profile.

Select the matching library and choose **Open compiled scene ZIP** to
load a separate local package into Create. The package archive, room and
costume fingerprints must match the selected library. A portable library
works with its own provenance records and media when the original game
installation has moved.

## Quick start

1. Choose **Import game files** and select your original DOS game files.
   Wait for the new library to appear in the top selector.
2. In **Explore**, choose a category or search for a room, character, or cue.
   Choose an animation and facing in the media list. Known initialized
   variants are preferred when opening a costume. The raw selections remain
   available alongside them.
3. For MI2 music, choose **Music**, search for **Main Theme** or **Woodtick**,
   and play the packaged rendition when available. **Audio Studio** creates
   a new hardware audition from the original game files.
4. Choose **Fonts** and open **Font Studio** to preview mapped text and
   export the glyph preview or installable outlines.
5. Select a room or open a verified compiled scene ZIP. Choose **Use in
   Create**, add a costume or object from the Create picker, and position it.
   Save an editable `.scummscene` from **Create**.
6. In **Export**, enable GIF repeat for an animated wallpaper. Use **Loop
   Inspector** and **Export loop GIF** for a verified repeating interval.

## Explore

- Search by asset key, name, tags, group, verification status, facing angle,
  media role, or hardware. A space separates search terms. The category
  selector includes semantic categories, favourites, and your collections.
- Select a room for its native image. Zoom to an integer scale and drag the
  image to pan. Choose a compiled room animation from the media menu when one
  is packaged. Woodtick is MI2 `room:7`.
- Open a costume group or search for a costume key. The media menu lists
  packaged animation selections with their original facing angles. Use Play,
  Restart, the frame step buttons, or the scrub bar. Select an initialized
  role when the menu offers one. MI1 initialization recipes and Largo
  recovery use the verified costume resource fingerprints. **Original sequence** repeats verified
  repeating sections and holds genuine one-shots. **Repeat complete action**
  restarts the selected action with authored repetition. Explore shows the
  measured visible period alongside the cursor period when both are known.
  Search for **Walking**, **Standing** or **Talking** to find available
  directional selections with supporting labels. Engine-default candidates
  use the DOS actor defaults. Scripts can assign other actions.
- In the costume Inspector, **Costume palette** chooses a physical room's
  CLUT from the matching archive for Explore. The packaged palette is
  provisional. **Preview initialization** seeds the selected action with
  another selection in the same direction as an authored experiment.
  These two controls affect Explore only.
- Choose object states, depth-mask images, a font atlas, or individual glyph
  PNGs from the media menu. Select a WAV rendition and use Play and Stop.
- Edit a display name, description, classification, tags, group, or
  comma-separated collections through **Edit annotation**. This metadata is
  stored per game, edition, and stable asset key. The inspector shows the
  installed catalogue's semantics and your annotations independently.
  Tag audio `music` or `sound effect` to include it in the corresponding
  category. Use **Audio** to browse all sound resources.
- Use **Validate library** to verify packaged media hashes in the background,
  **Coverage** for the installed catalogue's diagnostics, and **Export media**
  to copy the selected portable file with hash verification. Coverage also
  counts classifications by evidence level and shows available preview and
  WAV references. **Audit native costume selections** runs the cold-start
  decoder audit against the matching original archive.

## Review unknowns

Choose **Unknown costume roles**, **Unknown object roles**, or **Unknown
audio roles** in Explore. **Classified, identity unknown** finds assets
with a role and no name or character group. The Inspector shows the
underlying resource type and the recorded classification evidence. Object
rows can show the physical room and stored states. Audio rows show the
native renditions recorded by the catalogue.

**Review classifications** opens a thumbnail queue for unknown costume
roles. Change the queue using its filter and choose **Open in Explore** to
inspect the selected asset or audition its audio. Personal edits apply to
the selected game, edition and asset. **Props or components** includes
suggested C5 visual candidates. **Sampled audio** lists records with a
Sound Blaster rendition. An audio rendition identifies the hardware
format, and stored object states identify available images. Assign
specific cue roles and animation behavior when the evidence supports them.

## Current coverage

Imported libraries contain native room and object images, masks, fonts,
and supported standalone costume selections. Room scripts are outside
the importer's playback scope. Costume packages use their decoded cursor
tracks and a preview palette. The importer also indexes audio resources
and exports playable WAVs for supported embedded MI2 Sound Blaster
samples. Audio Studio uses an optional game-compatible DOS renderer for
AdLib, Roland MT-32, and PC Speaker auditions in either edition.

## Audio and Font Studio

- In Explore select **Music** and search for **Main Theme** or **Woodtick**.
  Select the sound and open **Audio Studio** in the Inspector. Leave **Has
  packaged media** clear when searching for native sounds without bundled WAVs.
- On the first render, select the supported ScummVM audio renderer executable.
  Supply the matching DOS game folder or ZIP. If the backend needs runtime
  DLLs, supply their folder. For MT-32, supply the matching ROM directory
  when the ROMs are outside the game folder or the input is a ZIP.
- Set the audition duration and choose **Render and export**. Enter a new
  folder name. Select **Play** by the rendered hardware variant. The new
  directory holds the WAVs and their provenance. Standalone auditions play
  one sound resource. Woodtick's gameplay transitions and suite remain
  separate from the single cue. **Open existing audition** accepts earlier
  C7 manifests for the selected sound.
- Choose **Audio** for all sound records, or **Synthesized audio candidates**
  to find resources with a supported synthesizer rendition. Search by its
  displayed name or generic **Audio cue** number. For a packaged WAV, choose its
  rendition in the Explore media selector and use **Play** or **Export
  media**. An archive rendition may be present even when there is no playable
  local WAV. Audio Studio exposes absent and failed hardware variants.
- Choose **Fonts**, select a font and open **Font Studio**. Choose a Unicode
  JSON map such as `{"83":"S","99":"c","117":"u","109":"m"}` if those codes
  match the selected font, enter `Scumm`, and choose **Preview glyphs**.
  The decimal-code field is available for native slots. **Export glyph
  package** writes the transparent preview PNG and glyph data. Select TTF
  or OTF to include an installable font using FontTools.
- **Windows 11 fonts.** In Font Studio choose **This font as .ttf…** (asks for
  the font name, default `MI2 Font 1`) or **All game fonts as .ttf…** (a new
  `<game>-windows-fonts` folder with `manifest.json`). Double-click a `.ttf`
  and choose **Install**, or select several in Explorer, right-click and choose
  **Install**. With "Map codes 32-126 to ASCII" on (the default) you can type
  with it in any Windows program. Your glyph edits are included. The font is
  one colour and is pixel-exact at its line height in pixels and whole
  multiples (an 8 px font at 6, 12 or 18 pt at 100 % scaling). Command line:
  `python -m scummbucket windows-fonts <game folder> --output-dir <new folder>`.
  Doom fonts work the same way in Font Studio, but not on the command line.

## Error reporting

Failed operations display an error banner above the workspace tabs. Open **Error
details** for the operation, error type, and traceback, including when a
Windows or Tcl/Tk exception supplies no message. The banner stays visible
until dismissed. Playback pauses if a frame fails.

The Workbench appends Python errors to `workbench.errors.log` beside the
settings file. Fatal interpreter faults can leave a traceback in
`workbench.crash.log` in the same folder. If ScummBucket did not close normally, the next launch
flags the fault once and renames the log to `workbench.crash-reported-<date>.log`.

An entry in that log does not always mean a crash. Windows also reports faults that it then handles
itself, for example inside a Save as dialog. When ScummBucket keeps running and closes normally, the
log becomes `workbench.crash-survived-<date>.log`, with a line in `workbench.errors.log` and no
banner. No log is deleted. Keep these logs private because diagnostics can include local catalogue
paths.

## Create a scene

1. In **Explore**, select a room and choose **Use in Create**. The native
   background starts an empty composition. Selecting a compiled room instead
   keeps its packaged animation and cast in the background.
2. Drag a costume or object from the room library onto the canvas. Double-click
   or press Enter to place it near the middle of the view. You can also send a
   specific costume selection or object image state from **Explore**.
3. Drag a visible layer on the canvas to move it at the playhead. **Layer
   properties** sets visibility, scale, depth, and room-mask occlusion.
   **Up** and **Down** change tie-breaking draw order.
4. At 0 ms, choose an animation and enter a starting position. Use **Set
   waypoint** to add another position and choose which animation starts
   there. To add a wait, give two consecutive waypoints the same coordinates.
   Select **Face travel direction** to use a matching packaged facing for
   each movement segment when available. **Patrol return** adds a trip back
   to the starting point using the media selected in the waypoint editor.
5. Use the scrub bar or click a timeline track to review the movement.
   For a panorama, set a smaller **Viewport width** and add horizontal
   camera positions at two or more playhead times.

The editor uses existing packaged costume palette and initialization data.
Scene authoring is in memory at this checkpoint. Project save and reopening,
audio and text tracks, and movie export come in later checkpoints.

## Inspect and export a loop

Open **Loop Inspector** from Create. **Export loop GIF** writes the inspected
interval as a continuously repeating GIF. It applies the selected boundary
mode and excludes the scene introduction. PNG loop export supports an
introduction and multiple exported repetitions. The separate GIF command
in Export uses the entire scene timeline.

The start and end define the repeating
region. With **Repeat** enabled, playback plays the introduction once and
then repeats that region. **Preview seam** repeatedly plays the cut between
the end and start. The inspector shows the last sampled frame and the
difference between the first frame and the exact endpoint. A black
difference image means those exact endpoint pixels match.

**Loop path tools** closes a layer's route, generates a repeatable wandering
route from a seed and bounds, or inserts an off-screen circulation reset.
For circulation, position both reset points outside the entire moving sprite
and camera viewport. The inspector checks their rendered bounds. Use **Close
camera path** to match the camera at the loop boundaries. Set a layer's
**Phase (ms)** to offset its animation while retaining packaged timing.

Available export modes are **Strict seamless** for matching states,
**Creative seamless** for explicit authored techniques that the inspector
can verify, and **Standard repeat** for visually unverified or incompatible
seams. The PNG manifest records the mode, findings, sampling times and
authored changes. Each repetition excludes its terminal frame. An
introduction can be included once.

For packaged animated rooms, the default is the packaged timeline. When the
original sequence has no established repeat period, you can opt to repeat
the first clip of one room track or repeat a palette excerpt with matching
endpoint colours. These are authored playback decisions. Duration suggestions
align known periods within ten minutes. Reinspect the scene after using a
suggestion. Audio loop inspection is planned alongside audio tracks.

Costume previews identify static poses and use the packaged cursor cycle
and tick interval when the visible action can be measured. Long composite
periods use a bounded preview. The tick speed in these packages is authored.
Reconstructed room tracks take precedence when available; the Room layers
control can include the original packaged cast, which is hidden by default.
Link room ZIP adds a local, hash-pinned package without editing the catalogue.

## Scene documents and review

Use **Use in Create** on a room to open an independent scene tab. Existing
scenes keep their verified library when you switch games in Explore.
**Save** and **Save As** store editable `.scummscene` recipes. Register the
matching library before reopening a project. Imported compiled tracks keep
their package fingerprint and play as a base layer; artist-added layers,
camera, duration and loop edits remain editable. The Workbench writes local
recovery recipes every 15 seconds for unsaved scenes and lists them in
**Recent / recover**.

In Create, zoom at the pointer with the mouse wheel and pan with middle
drag or Space+drag. Right-click a visible unlocked sprite to select it or
open its layer actions. Right-click an empty point with an unlocked layer
selected to create a waypoint at the playhead. Drag a layer to edit one
waypoint and undo the gesture with Ctrl+Z. The editor's view stays separate
from the authored camera. **Shortcuts** lists the full keyboard reference.

In Explore, **Review classifications** opens a paged thumbnail sheet.
Select a batch and assign a classification, tags, a character group or a
collection. The reviewer distinguishes catalogue evidence, suggestions
and personal labels. Preview a costume selection to label the same
animation number across its packaged directions. The room library
prefers a user-labelled Walking selection when placing a costume.
Semantic overlays can be exported and imported independently of catalogues.

## Compose with multiple games

Open a room in Create. Use the **Asset library** selector above the room
asset list to browse another registered library, or select a costume or
object in Explore and click **Use in Create**. The layer properties show
its game, edition, and resource key. The selected scene retains its own
source libraries and the current camera. Use **Ctrl+D** or an empty
canvas click to deselect. **Ctrl+Shift+D** duplicates the selected layer.
**Escape** cancels a gesture, or deselects when the canvas is idle.

Each authored layer uses a verified catalogue fingerprint and a validated
media selection. Standalone costumes retain their packaged source CLUT,
cursor tracks, and initialization. Object colours come from the decoded
source image. The destination room contributes ordering and its depth mask.
Custom palette remapping and independent animated palettes for standalone
costumes are outside the supported selection formats.

Editable project files record each library independently. Register the
matching catalogues before reopening. Projects saved before the multi-game
update still use their original room library. The **Export** workspace can
write a PNG sequence with a provenance manifest, an animated GIF, or a
self-contained compiled scene ZIP. A compiled ZIP plays through the shared
renderer. Opening it in Workbench verifies its declared source libraries
and exposes the package as a playback base for additional authored layers.
GIF encoding quantizes colours.

## Animation fidelity and layer controls

Create commits numeric fields on Enter or focus loss. Visibility, locking and
room-mask occlusion update when toggled. Scale is a percentage of the layer's
native size. Depth sets the primary draw order. Use the layer ordering controls
to resolve ties between authored layers. A room depth mask can cover part of the
layer behind scenery. Camera framing and canvas zoom have separate controls.

| Shortcut | Selected layer action |
| --- | --- |
| Plus / Minus | Adjust native scale by five percentage points |
| H / L | Toggle visibility / canvas locking |
| Ctrl+] / Ctrl+[ | Move forward / backward in layer order |
| Alt+Up / Alt+Down | Adjust depth by one |
| Alt+Left / Alt+Right | Adjust initial animation phase by 100 ms |
| R | Cycle supported facing angles at the playhead |
| F2 | Rename |
| M | Toggle room-mask occlusion when the room supplies a mask |
| Ctrl+D / Ctrl+Shift+D | Deselect / duplicate |

The Walking and Idle buttons use the current direction and appear enabled when
a matching label exists. Labels from the actor defaults are suggestions tied to
specific costume hashes. A user classification takes precedence. A script
observation can verify a selection in one direction while its preview cadence
remains authored.

Create carries sampled limb state into the next action. A change of facing can
reselect each limb's recorded action for the new direction. Holding the same
action through multiple path points preserves the animation clock. An authored
phase is applied at the start of the layer. A standalone initialized Explore
selection replays from its seed when repeating the whole action. Largo's
initialized 180-degree selections 4 and 5 use the accepted Woodtick schedule
and the retained-limb behavior established by the native trace. The original
cold-start selections remain available.

When a packaged environmental scene exists, Explore prefers it. For rooms
with indexed palette cycles, choose **Palette cycle · archive-only preview**
or use **Animated** when no package is available. If the archive location is
known, Explore opens the palette preview automatically. The Workbench verifies the
original DOS files against the catalogue and keeps the resulting package in
the local settings directory. **Use in Create** carries over that palette
timeline, room dimensions, panorama and any supplied depth mask. Archive-only
palette previews use authored cadence and cover the palette mechanism.
Linked packages remain the way to supply observed or authored object states,
environmental actors and layered effects.

### Windows animation audit

| Library | Costume records | Packaged standalone roles | Render-audited selections | Poses | Repeats | One-shots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| MI1 consolidated M5 | 120 | 1,887 | 60 | 33 | 21 | 6 |
| MI2 portable M4 | 162 | 3,205 | 64 | 30 | 24 | 10 |

The audit compares cursor state and RGBA output, counts visible poses and
transparent samples, and records the intro, structural repeat period,
terminal hold, omitted limbs and applied initialization. The 384-tick cap
uses deterministic early and distributed samples for longer sequences, with
a visible bounded-audit label. A structural period may be longer than a
visible movement cycle. Large periods retain the packaged playback window.

For each game's sampled costume 1 at 90 degrees, selection 2 rendered
six walking frames, selection 3 rendered one standing pose, and selection 4
rendered six frames in the suggested talking action. The sampled package
cadence was 100 ms. Largo 4 rendered eight poses both ways, with limb 1
missing under cold start and retained by the seeded selection. Largo 5
remained one pose with the same restoration. Prior M4 native observations
registered 322 cold-start cursor mismatches versus zero on 320 persistent
samples with turn events. In the prior 90-degree draw probe, cold selection
differed by 368 pixels and persistent replay matched all 46,080 indexed
pixels. See [M4 native trace findings](M4_ASSET_COVERAGE.md#largos-woodtick-costume).

Private Windows checks exercised Woodtick, Scumm Bar, MI1 room 48 and MI2
room 23. They covered mixed-game colour isolation, layer edits, undo/redo,
project reopen, compiled ZIP reimport, PNG/GIF output and the populated
Woodtick loop. The private audit, screenshots and smoke scripts live under
FIXTURE/REPORTS/M6. No game media or private fixture files are needed by CI.

Coverage is sample-based. Broader initialization for MI1, Stan and other
costumes still needs per-selection evidence. Native time comparisons here
reuse earlier captures. Archive-derived scenery and alternate object states
beyond existing compiled packages still need the context that triggers them.

### MI2 room 36 pump preview

Archive palette previews retain the background opacity mask. Their initial
RGBA image is checked against the hash-verified static room image when the
catalogue supplies one. If compilation or comparison fails, Explore reports
the error and uses the validated static image. An archive palette schedule
that leaves every visible pixel unchanged also displays the static image.

For DOS VGA room 36, compilation retains 24 transparent pixels. Frame zero
matches the 320 × 144 static image byte for byte. The 4.8-second authored
archive schedule produces 96 distinct visible frames from 192 palette
snapshots, with up to 1,271 visible pixels changing from the initial frame.
PNG and compiled ZIP retain the alpha channel. GIF retains binary
transparency at its quantized palette and frame timing.

The archive contains five cycle ranges at palette entries 160–191. Object 366
is named **pump** and object 367 **path**. Both declare zero object image
states. The pump's verb handlers change bit 92 or dispatch local script 200.
Script 200 animates the player using costume 69, starts or stops sound 35,
toggles bit 92, then selects script 201 or 202. Those scripts ramp the five
cycle delays in opposite directions in VGA mode. Room entry also chooses
the delays from bit 92. The standalone preview demonstrates visible palette
motion at an authored cadence. It does not execute the pump cutscene or
reconstruct its saved state, phase or sound.

In the runtime strip renderer, a transparent source pixel leaves the
destination framebuffer pixel untouched. The editable scene instead exposes
the corresponding alpha hole. Native framebuffer equivalence would require
the destination contents and a runtime capture.

The DOS VGA catalogue audit covered all 110 room records. Rooms 20, 32, 36,
49, 74, 99–102 and 107 used transparency-aware strip codecs rejected by the
previous compiler. All ten now compile with alpha and match their static
catalogue images byte for byte at frame zero. Of those ten, room 36 alone
has archive palette cycle records.

### Verified MI1 maze configurations

For the DOS VGA floppy catalogue, select Room 39 or Room 58 and choose an
**Assembled** preview. The preview selector lists the available layouts.
**Static** displays the archive bitmap. The original game files are required
to build the local variant package. **Room layers** lets you inspect groups
or individual objects. **Use in Create** preserves the selected layout,
palette timeline and combined Z-plane. **Scene components** makes individual
object visibility editable and undoable in Create. Save, reopen and compiled
ZIP export preserve those edits. A visibility edit keeps the depth mask of
the verified layout.

Room 39 is a 640 × 144 panorama with 55 object image records, 52 image
payloads, 14 local scripts and walkboxes. Entry selects a group in
variable 263. Scripts 200 and 201 select the left and right layouts,
manage conflicting placements and enable walkboxes. Script 204 positions
the player using available entrances. The Workbench provides the observed
layout pair 9 and 18 with 20 active object image placements. The two halves
match the 320 × 144 ScummVM captures in indexed pixels, initial RGBA and
depth mask. The raw background uses none of the cycling colours 192–207.
The assembled scene puts those colours on scenery objects and produces 17
distinct visible frames over the authored preview, including the initial
palette. The Loop Inspector verifies the 90–1530 ms repeating excerpt for
the assembled scene. Frame zero is a separate initial palette.
Path rerolls, puzzle progression and runtime actor behavior remain in the
original game.

Room 58 is a 320 × 144 physical room with 34 object image records, 33 image
payloads, six local scripts and walkboxes. Its base bitmap is a flat fill.
Global script 1 maps logical rooms 201–220 to physical room 58. The room entry
script chooses component placements and enabled walkboxes by logical room,
with additional branches for game state. Locations 201, 202 and 220 match
the ScummVM entry pixels and masks. The stored palette range has a zero
delay. The verified entry scenery is static. Local scripts 201 and 202
also drive delayed, randomized costume 114 effects. Those effects and
navigation behavior have yet to be reconstructed in the Workbench.

The room coverage inventory includes 81 MI1 and 110 MI2 portable room
records. Three MI1 and 21 MI2 rooms contain indexed palette-cycle records.
One MI1 and two MI2 rooms already have catalogue-linked compiled scene ZIPs.
Twenty MI1 and thirteen MI2 rooms contain at least ten packaged object
images. That inventory is a research lead. A high object count does not
establish composition or animation. The two maze rooms have additional
engine-observed variants built locally from the archives.

Room 36 marks the pump separately under **Scripted interaction**. Its
palette preview remains available as an environmental effect. A failed
preview makes **Retry preview** available next to the media selector.
An obsolete load releases its result when a newer selection takes over.

See the [generalization report](research/C9_GENERALIZATION.md) for native and Workbench coverage.
