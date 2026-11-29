# M3 compiled scene checkpoint

The scene player runs the same versioned JSON format for any compatible compiled asset package. It has no room IDs, actor IDs, or game-specific behavior. The present checkpoint starts with checksummed PNGs or indexed byte planes and timed frame metadata produced upstream. It does not decode costume streams or nested limbs.

- Set version to 1 and provide background as a path and SHA-256 relative to the scene file. Supply duration_ms and optionally camera and size as integer pairs.
- Under sequences, assign a name to each animation or object state. Each entry needs a provenance value and frames with path, sha256, duration_ms, and optional offset relative to the instance anchor.
- Under entities, give every instance a unique id and a states array. Each state specifies at_ms, sequence, and position. Start at zero and use increasing times. Optional fields are depth, scale_percent, phase_ms, loop, and visible.
- Draw order is explicit depth, then anchor Y, then instance ID. Scaling uses nearest neighbor. Explicit looping repeats a sequence. One-shot playback holds the last frame. Changing state starts the new sequence clock, with phase_ms placing it at the desired offset.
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

The package records archive fingerprints, room hash, background offsets and decoded object-state metadata. Compilation validates the entire package before moving it into a new destination. Supported room masks are explicit IM00 Z-plane selections. Runtime script timing, palette cycling, sparse plane layouts beyond the current decoder, and COST actor animation compilation require additional work.
