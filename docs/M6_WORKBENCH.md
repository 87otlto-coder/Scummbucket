# Creative Workbench on Windows

From the M6 checkout, install the desktop extra using a Windows Python
installation with Tcl/Tk enabled.

```powershell
python -m pip install -e '.[workbench]'
python -m scummbucket.workbench
```

Choose **Register library** and open the existing portable `catalogue.json`.
Register a second one to switch games from the top selector. Legacy MI2
catalogues are registered as `dos-vga`. The application remembers registered
paths, the active library, window geometry, and your annotations in
`%LOCALAPPDATA%\ScummBucket\workbench.json`. Use `--settings` to select a
separate profile or repeat `--catalogue` to supply catalogues at launch.

## Explore

- Search by asset key, name, tags, group, verification status, facing angle,
  media role, or hardware. A space separates search terms. The category
  selector includes semantic categories, favourites, and your collections.
- Select a room for its native image. Zoom to an integer scale and drag the
  image to pan. Choose a compiled room animation from the media menu when one
  is packaged. Woodtick is MI2 `room:7`.
- Open a costume group or search for a costume key. The media menu lists
  packaged animation selections with their original facing angles. Use Play,
  Restart, the 30 Hz preview step buttons, or the scrub bar. The existing
  compiled scene renderer supplies the frame for the selected time.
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
  to copy the selected portable file with hash verification.

## Current coverage

Playback uses the room and costume packages already present in the registered
catalogues. Media availability depends on that catalogue. Room components are
available through packaged layers and compiled scenes. Independent playback
toggles for room components and original viewport framing remain pending.
Costume playback uses the palette and initialization embedded in the package.
Custom palette selection, initialization, anchor overlays, and authored
object animation sequences remain pending. Audio uses the Windows WAV playback
API. The Windows smoke check exercises that API without measuring audio
device output. The Create tab marks the next milestone. The Export tab
points to the available media copy workflow.

## Error reporting

Failed operations display an error banner above the workspace tabs. Open **Error
details** for the operation, error type, and traceback, including when a
Windows or Tcl/Tk exception supplies no message. The banner stays visible
until dismissed. Playback pauses if a frame fails.

The Workbench appends Python errors to `workbench.errors.log` beside the
settings file. Fatal interpreter faults can leave a traceback in
`workbench.crash.log` in the same folder. A recorded fault is flagged at the next launch. Keep these logs private because
diagnostics can include local catalogue paths.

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
