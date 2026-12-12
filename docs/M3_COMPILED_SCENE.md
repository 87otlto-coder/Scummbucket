# M3 compiled scene checkpoint

The scene player runs the same versioned JSON format for any compatible compiled asset package. It has no room IDs, actor IDs, or game-specific behavior. The present checkpoint starts with checksummed PNGs or indexed byte planes and timed frame metadata produced upstream. The archive compiler below can decode a bounded subset of classic costume limb streams.

- Set version to 1 and provide background as a path and SHA-256 relative to the scene file. Supply duration_ms and optionally camera and size as integer pairs.
- Under sequences, assign a name to each animation or object state. Each entry needs a provenance value and frames with path, sha256, duration_ms, and optional offset relative to the instance anchor.
- Under entities, give every instance a unique id and a states array. Each state specifies at_ms, sequence, and position. Start at zero and use increasing times. Optional fields are depth, scale_percent, phase_ms, loop, and visible.
- Draw order is explicit depth, then anchor Y, then optional state draw_order, then instance ID. Scaling uses nearest neighbor. Explicit looping repeats a sequence. One-shot playback holds the last frame. Changing state starts the new sequence clock, with phase_ms placing it at the desired offset.
- World coordinates are cropped to the camera rectangle. Foreground imagery can be a transparent layer with higher depth. Optional occlusion_masks map names to checksummed references. The default png-alpha encoding uses a background-sized PNG with binary alpha. The packed-msb encoding uses ceil(background_width / 8) bytes per row, row-major, most significant bit at the left. Set bits occlude and unused right-edge bits are ignored. A state selects a mask with occlusion_mask. Opaque mask pixels suppress that instance in world coordinates, preserving all lower layers. Native SCUMM Z-plane decoding and indexed palette semantics are outside this checkpoint.

```powershell
python -B -m scummbucket scene validate path\to\scene.json
python -B -m scummbucket scene render path\to\scene.json --output-dir path\to\new-output --fps 24
python -B -m unittest discover -s tests -p test_compiled_scene.py
```

The local baseline is fbd5fa1; the equivalent GitHub tree is b339551. The remote visual branch research/p4-room24-event-replay resolves to a267a34 and was absent locally. Its native rendering evidence remains separate from the compiled scene player. Two independently configured synthetic packages exercise the shared player. Archive-to-package compilation and game fidelity checks are still open.

For a background or sequence frame, optional encoding indexed8 selects a tightly packed
row-major byte plane. Provide size as [width, height] and palette as a key in the optional
top-level palettes mapping. Each palette entry references a checksummed 768-byte RGB file.
An optional transparent_index selects a transparent pixel value. Palette choice is explicit
per asset; the compositor converts to RGBA before blending.

## Compile a room from an archive

Pass a recipe with a numeric room ID and an explicit timeline. Object positions are authored world coordinates. Object image states are decoded from OBIM, and their timing comes from the recipe.

```json
{
  "room": 1,
  "duration_ms": 200,
  "room_masks": ["ZP01"],
  "objects": [
    {"id": "prop", "object": 99, "states": [
      {"at_ms": 0, "image": "IM01", "position": [0, 0]},
      {"at_ms": 100, "image": "IM02", "position": [0, 0], "occlusion_mask": "ZP01"}
    ]}
  ]
}
```

The IDs above belong to the synthetic regression fixture. The compiler accepts the archive inputs supported by the inspector. A recipe can also set camera and size. Omit objects and room_masks for a static room package.

```powershell
python -B -m scummbucket scene compile $archive --recipe $recipe --output-dir $package
python -B -m scummbucket scene render (Join-Path $package 'scene.json') --output-dir $frames --fps 24
```

The package records archive fingerprints, room hash, background offsets and decoded object-state metadata. Compilation validates the entire package before moving it into a new destination. Supported room masks are explicit IM00 Z-plane selections. Runtime script timing, palette cycling, and sparse plane layouts beyond the current decoder require additional work.

### Compile compatible actor animations

Add actors to the recipe with an instance id, a linked numeric costume ID, and states.
Each state requires at_ms, animation, facing (0, 90, 180, or 270), tick_ms and position.
Set loop to true to repeat the authored cyclic limb ranges. phase_ms offsets an instance
within its sequence. Multiple instances can share the same compiled frames.
The compiler reuses the classic 16/32-color COST decoder from visual checkpoint a267a34.

Supported poses start from an empty limb state, use direct cel commands, and preserve native
limb offsets and mirroring. One-shot direct-cel ranges hold their final pose and cannot be compiled with loop enabled. Mixed limb sequences play a settling prefix, then repeat only the remaining cycle when loop is enabled. The compiled sequence stores the frame boundary as loop_start_ms. Event opcodes, inherited state, script timing,
actor palette overrides and native scaling tables need more verification. The compiler rejects
unsupported command ranges. Playback timing is recipe-authored. The destination room initial
CLUT is used for colors, so cross-room palette fidelity requires independent verification.

### Inspect a costume before compiling

```powershell
python -B -m scummbucket scene inspect-costume $archive --costume 32
```

This read-only catalog checks each direction and animation slot advertised by the COST header, including cel decoding. Supported rows give the number of ticks and cycle, one-shot, or intro-cycle playback mode. Unsupported rows include the reason, including empty or unused slots. Tick duration and palette overrides still need verification against runtime state.

An actor may set palette_overrides, for example {"2": 7}, to map a nonzero local costume
slot to a destination room palette index. The value 255 retains the costume's default,
matching the classic DOS actor override sentinel. Slot zero remains transparent.
Overrides apply to that instance's poses and do not recolor the background or other
actors. The manifest records the effective costume palette. This is an explicit recipe
input; original runtime actor palette overrides are not automatically recovered.

## Verify rendered pixels

```powershell
python -B -m scummbucket scene verify-pixels $scene --references $references
```

The reference manifest has version 1 and a nonempty frames list. Each entry
specifies time_ms, a relative PNG path, and its SHA-256. Times must strictly
increase. The command compares RGBA pixels at the requested scene times,
reports the mismatched pixel count and half-open bounding rectangle, and
returns exit 2 if any pixel differs. Reference files must come from an
independent capture or authored expectation.

The synthetic integration fixture checks expected pixels for two independently
animated actors, a palette override and a depth-masked object. A changed
reference pixel produces one bounded mismatch. Separately, a read-only check
of the existing Room 23 frame-reference-v8 capture compared the archive
background indices with all 87 original engine back buffers. All 4,008,960
indices matched. That comparison covers the background only. It does not
establish native multi-actor pixel fidelity.

The optional private Room 23 check exercises the current compositor on 87
masked and 87 unmasked reference frames. It uses captured pose and palette
inputs, archive-decoded background, costume and depth mask, and the existing
walk cursor correction. It emits summary counts only.

```powershell
python -B -m tools.verify_compiled_room23 F:\Dev\SCUMMBUCKET\FIXTURE
```

Both native runs matched every RGBA pixel. Removing the depth mask from the
masked run produced 2036 differing pixels. This is a native one-actor fixture.

For actors or props sharing depth and foot Y, draw_order sets a stable tie-break
independent of instance names. Larger values draw later. The authored value can vary
across the timeline. The default is zero. This makes observed or authored ordering
expressible in a recipe; the compiler does not recover the engine's sort order.

## Native multi-actor comparison

The existing cross-room P4 capture has draw_actor rows separate from the
single-actor navigation draw field. Run the numeric comparison with:

```powershell
python -B -m tools.verify_compiled_multi_actor $archive $crossRoomCapture
```

It decodes COST cels from the archives and replays captured draw order, limb
cursors, placements and uniform native scales, palettes and foreground masks against captured
front buffers. It uses captured back buffers and does not export images.
The capture folder is Room7/cross-room-e4deddf716114bc9907d5d99e1b85232.

| Room | Multi-actor frames | Exact | RGBA mismatches | Exact frames that fail when draw order is reversed |
| --- | ---: | ---: | ---: | ---: |
| 7 | 97 | 97 | 0 | 0 |
| 12 | 244 | 244 | 0 | 55 |

The verifier applies stopped-limb bits least-significant first and reuses the
classic DOS scaler from the P5 cross-room branch for uniform native scales.
It carries the last draw of a still-visible actor forward while the capture
stays contiguous in the same room and viewport. Retained draws are placed
beneath this tick's ordered redraws. The capture exercised that behavior on
12 compared frames. Running with --no-retention produces 6176 differing
pixels; reversing the draw order with retention enabled produces 1128.

This verification starts with capture-supplied actor state, back buffers,
palettes and masks. Automatic recovery of those inputs and authoring the
local Bloody Lip acceptance scene remain separate from this comparison.

Actor states may specify native_scale in 1..255. This selects classic DOS
uniform costume scaling, with 255 representing native size. Use native_scale
or scale_percent on a given state. For reduced native scales, the compiler
bakes pixels at the state's position and camera viewport to preserve the
scaler's edge behavior; recompile after changing those inputs. The manifest
records native_scale. Live walks and automatic scale selection from walkboxes
are outside this recipe path.

## Export a review GIF

```powershell
python -B -m scummbucket scene gif $scene --output $gif --fps 8
```

GIF samples the same time-based compositor as PNG export and rounds absolute
frame boundaries to 10 ms. The preview uses native viewport dimensions and a
black matte behind transparent pixels. GIF color quantization can change
pixel values. PNG frames remain the lossless reference. Repetition is opt-in
with --loop and does not imply the scene endpoints match. For longer or wider
scenes, reduce the GIF sample rate to stay within the 24-million-pixel budget.

## Format version 5 (12 December 2026)

Version 5 is written by the Create Export tab's "Compiled scene ZIP…". Versions 1 to 4 still load.
It adds, all optional:

- `"mirror": "horizontal"` on a costume-cursor sequence: the pose is rendered and then flipped around
  the entity's x position (the Create Flip). Frame sequences are stored already mirrored.
- `"scale_motion": {entity: {"times": [ms...], "percent": [n...]}}`: the entity's size in percent,
  in straight lines between times (the Create scale keys). Times start at 0 and stay inside
  `duration_ms`.
- `"window_ms": [start, end]`: the scene plays only that part of the source; `duration_ms` stays the
  full source length and every lookup is shifted by `start` (exact, nothing resampled).
- A `scene-provenance.json` member beside `scene.json`, which players ignore.
