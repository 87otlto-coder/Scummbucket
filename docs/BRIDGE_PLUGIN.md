# Workbench plugins and bridge animation layers

Two small, opt-in hooks. With no `plugins` setting and no `bundle_` media, ScummBucket behaves exactly as before.

## The "Other games" window (`bridge_link.py`, `workbench_bridge.py`)

**Import game files… › Other games (SMB3, Mortal Kombat)…** loads ScummBucketBridge and opens SMB3 and Mortal Kombat 1, 2 and 3 from their original files. Editing
`workbench.json` or starting from the bridge's own launcher is no longer needed; both still work.

- **The bridge** stays a separate folder. A `ScummBucketBridge` folder beside this checkout is offered; otherwise browse for it once.
  It loads at once, without a restart, and is remembered as its plugin path in `"plugins"`. A second copy takes effect at the next start.
  "Stop using the bridge" removes that entry and deletes nothing.
- **The games** open from their original files only. "Load SMB3 from ROM…" hands the ROM to the bridge, which runs SpriteMine.
  "Mortal Kombat from game folder…" and "Mortal Kombat from ZIP or program…" hand the game to the bridge's `mk_load`,
  which recognises the game and runs its exporter from mk-dos-archive with Node. Which games can be loaded, their program files and what is still missing come from the bridge's own
  list (`mk_load.GAMES`), so a bridge that learns another game needs no change here. It needs
  Node.js and an mk-dos-archive checkout with `npm install` done; the Workbench asks for that folder only when the bridge does not
  find one with the right exporter, and remembers it.
- **The list** shows the games loaded so far with their original files (`bridge_game_files` in the settings) and when. "Load selected"
  reads those files again. The bridge reuses its earlier result only while the game files and the extractor's code are unchanged (for SMB3
  this needs a bridge of 26 December 2026 or later). A library that did not come from game files is marked "Open from an old export", and its
  name in the game list ends in "(old export)". Folders of exported bundles are not listed and cannot be opened here; for work on an
  extractor the bridge's own launcher takes one (`--bundles`).
- **One library per game**: opening a game here takes the older bridge libraries of that game off the list and deletes what the bridge
  generated for them: their folders under `catalogues` and `roms` in the bridge's output folder. Folders that a remaining library still
  needs, exports anywhere else, and game files are never deleted. The window lists what was deleted. A rebuilt catalogue also replaces
  its earlier copy. The newest export of each game is kept, so loading it again is quick.
  A start tidies the list as well: per game it keeps a library made from game files, else the one used last, or else the newest that
  opens, and takes the others off, including those that no longer open. A start deletes nothing; those files go when that game is next loaded here. A library that an
  open, recent or recoverable scene uses always stays, because a scene opens only with the exact library it was made with. Scenes that
  are no longer among the ten recent ones are not known to the Workbench and are not protected.
- **What it shows**: the bridge's own report (assets, uses, evidence labels as the bridge states them, everything it could not translate),
  whether `classification.json` was missing, and any error in full. Progress is shown and a load can be cancelled.
- **Catalogues** go to `catalogues` in the bridge's output folder, under the names its launcher uses, so a finished one is reused. When
  that output folder does not exist on this PC, `bridge` beside `workbench.json` is used. A rebuild is made beside the old catalogue and
  swapped in only when it is complete; the old one is then deleted.

The Workbench calls `build_catalogue`, `launcher_state` and `load_bundles` in the bridge. It translates
nothing itself. Mortal Kombat from game files needs a bridge copy that has `mk_load`;
with an older one the window says to update it.

Tested: `tests/test_bridge_link.py` (stand-in bridge, synthetic data). Checked by hand on Linux with the real bridge (`a5cb1d0`) and a few
real SMB3 and Kano bundles, and with the owner's `mk1.zip` from start to open library (whole game, 370 assets, 45 seconds). On Windows, 26 December 2026, with the
owner's files: MK1, MK2 and MK3 from their game folders (80, 205 and 101 objects; 93, 298 and 379 seconds), all back after a restart without
errors, and a second load of MK1 from the finished result in 5 seconds. SMB3's ROM build was run in SpriteMine itself (29 minutes); it lacks
the composed and animated level rooms and 32 objects of the owner's combined export. That build also ran through this window (26 minutes, no errors).

## Plugin loader (`workbench_plugins.py`)

`workbench.json` (in `%LOCALAPPDATA%\ScummBucket`) may contain `"plugins": ["C:\\path\\plugin.py"]`. At start each file is
imported and its `register(workbench)` is called. A plugin adds Tools-menu commands with
`workbench.plugin_commands.append((label, callable))`. A missing file, import error or exception in `register` is reported
through the normal error panel with the plugin's path and skipped. Remove the path from the list to remove the plugin; nothing else is left behind.

## `bundle_<name>` roles

An object asset may carry a media role starting `bundle_` that points at a standalone one-entity compiled scene ZIP. It then:

- appears as a layer option ("Bridge animation · name") and previews as a scene;
- loads through `SourceLibrary.selection` as the scene's frame `Sequence`, keeping per-frame timing, offsets and the loop
  point (before this, every non-costume role became a single still);
- carries the scene's provenance in the layer's origin; a package with no provenance, a costume sequence or more than one entity is refused.

The first user is the separate ScummBucketBridge repo (SpriteMine animation bundles), but nothing here names SpriteMine.

### Facing: one stored animation, two sides

`metadata.bundle_facings` may state the side each animation was drawn facing:
`{"bundle_walk": {"facing": 90, "origin": "pixel"}}` (90 right, 270 left). `origin` is optional: `pixel` when the origin is a pixel that
keeps its column when mirrored, otherwise it is the edge between two pixels.
List an animation only when its mirror image is a correct picture of the other side. ScummBucket then offers the other side as
the role `bundle_walk@270` (`role_facing.py`):

- The role has no file. The same frames are mirrored around the animation's own origin when shown, so timing, loop point and
  position are the drawn animation's. The layer's origin records `drawn_role` and `mirrored`.
- `bundle_walk` always means the frames as drawn. Catalogues without the field, and projects saved before it existed, behave as before.
- Create shows one animation with a Facing box. R, "Face travel direction", Previous/Next animation all keep
  to the side chosen. Turning does not restart the animation.
- Facing, travel (the waypoints), origin (frame offsets) and "Flipped left/right" (a layer setting) stay independent.
- In Explore, "Export media" is off for a mirrored view because it has no file of its own. Create exports it as shown.

### Recommended next animation

`metadata.bundle_next` may name the animation that usually follows: `{"bundle_jump": "bundle_land"}`. Create's **Add
follow-up** puts it at the moment the current animation has played once, facing the same way. It is a suggestion for authoring;
nothing plays by itself. `metadata.bundle_turns` may list the animations that end facing the other way, such as a turn around
(`["bundle_turn"]`); their follow-up then faces the other side.
`metadata.bundle_shift` may say how far an animation moves its own origin when it has played once, as drawn (`{"bundle_turn": [12, 0]}`).
The follow-up starts from there, so the character does not jump.

### Order of the animations

`metadata.bundle_order` may list the animation roles in the producer's order. The animation lists follow it and the first one is shown first.
Without it they are sorted by name.

`metadata.list_order` (a whole number) does the same for assets in Explore and in Create's asset list.

### Phases, cycles and short names in Create

- `metadata.bundle_groups`: `[{"name": "Punches", "roles": ["bundle_high", …]}, …]`. With two or more headings, Create shows a phase box before
  the animation box. Previous and Next animation stay within the phase. The names are free text.
- `metadata.bundle_titles`: `{"bundle_walk": "Walk"}`, the short name in the animation box.
- `metadata.bundle_loops`: `["bundle_walk"]`, animations that are cycles. They carry the mark ↻ and repeat until the next waypoint.
- `metadata.bundle_actions`: `{"Walking": "bundle_walk", "Idle": "bundle_stance"}`, used by the Walking and Idle buttons.

An animation picked in Create starts at the playhead and plays once while the scene is paused (a cycle twice). The playhead then returns.

### Where a sound comes from

A cue sheet beside a WAV (`<name>.wav.cues.json`) may hold `provenance`. Exports with sound repeat it for each track in the cue sheet of the mix.

## Tested

`tests/test_role_facing.py` (synthetic only): labels, mirroring, shared timing and origin, automatic turning, follow-ups.
`tests/test_bridge_plugin.py` (synthetic only): role listing, timing and loop wrap, two-entity refusal, loader no-op, good and
failing plugins, non-list setting. Not tested: the Tk Tools menu entry and the Create editor with a bridge layer; both need a manual check on the PC.

## Plugin overlays

A plugin may append `provider(catalogue_document, edition)` to `workbench.plugin_overlays`. While a library is prepared, each
provider may return a `scummbucket-semantic-overlay/1` document (or `None` for catalogues it does not own). The overlay uses the
existing semantic mechanism, so it can give display names, a classification and tags. It runs on the worker thread, so it must not
touch the UI; an exception in it fails that library's registration and is reported.
