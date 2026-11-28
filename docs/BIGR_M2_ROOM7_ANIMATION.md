# ScummBucket → BigR M2 — Room 7 animation handoff

**Status:** Draft adapter on \`feature/bigr-m2-animation-export\`, stacked on ScummBucket PR #25 and BigR PR #6. It consumes the previously accepted Room 7 native indexed PNG export; it does not rerun the game or reinterpret SCUMM resources.

## Source gate

The adapter requires the exact accepted \`room7-navigation-native-export/1\` manifest SHA-256:

\`2c9606a85358da9cf254d7de9c35dbedf8f4a509449099a8188a0ba058ee1974\`

It also requires the two accepted Monkey Island 2 DOS VGA archive hashes, Room 7 geometry 320×144, the engine-observed palette source, the SDL presentation timing source, and the explicit no-gap-interpolation policy. Every selected PNG is reopened and checked against its PNG, indexed-pixel and 768-byte palette hashes before conversion to RGBA8. Index zero is treated as a palette entry, not transparency.

## Segment and timing policy

The source route has two continuous exterior segments:

- Segment 1: frames 1–961, engine ticks 1–961.
- Segment 2: frames 962–1149, engine ticks 1113–1300.

The 151-tick interior gap remains separate. A single animation package may contain frames from only one segment.

Each included frame duration is the difference between its SDL presentation timestamp and the next source frame's timestamp. When a selected range ends before the segment ends, the next source timestamp is still available to determine the selected last frame's duration. If the selected range includes the segment's final captured frame, there is no following source timestamp; \`--final-hold-ms\` is mandatory. That value is an operator-selected preview hold, is marked as such in frame metadata/provenance, and is not claimed to be original gameplay timing.

BigR M2 stores GIF delays in 10 ms units using cumulative-boundary rounding and records each original/encoded duration and quantization error. No fixed-FPS conversion, frame deduplication, missing-tick interpolation or invented actor states.

## Windows command

With the ScummBucket M2 adapter checkout, BigR M2 built locally, and the accepted export ZIP already extracted to a directory containing \`animation.json\` and \`frame-0001.png\` etc.:

\`\`\`powershell
$manifest = 'F:\\Dev\\SCUMMBUCKET\\FIXTURE\\OUTPUT\\Room7\\navigation-native-export\\animation.json'
$bigr = 'F:\\Dev\\BigR\\SOURCE\\BigR-P1-Validation\\bin\\bigr-export.mjs'
$out = 'F:\\Dev\\BigR\\OUTPUT\\Room7-Segment1-Frames1-80-4x'

python -m scummbucket.bigr_animation_export $manifest $out \`
  --segment 1 --start-frame 1 --frame-count 80 --scale 4 --bigr-cli $bigr

if ($LASTEXITCODE -ne 0) { throw 'Room 7 BigR animation export failed' }
Invoke-Item "$out\\animation.gif"
\`\`\`

The 80-frame 4× sample has a 1280×576 canvas and 58,982,400 full-canvas frame pixels, within BigR M2's 64,000,000 total-frame-pixel limit. The selected final frame's duration is derived from frame 81's recorded presentation timestamp; no operator hold is needed for this slice.

For a complete segment ending at its last captured frame, supply an explicit hold, for example \`--final-hold-ms 100\`. A complete 961-frame segment is supported at native scale within the current total-frame-pixel limit; the same complete segment at 4× is deliberately rejected. Export the second segment separately with \`--segment 2\`.

## Output and verification

A successful new output directory contains:

- \`animation.gif\` — BigR's native GIF89a/LZW output.
- \`result.json\` — BigR source hash, output hash, dimensions, frame count and per-frame source/encoded timing.
- \`adapter.json\` — ScummBucket source provenance and independent verification summary.
- \`package/\` — exact \`bigr.asset.v1\` animation input, including resolved RGBA payloads and frame metadata.

The adapter independently reopens the GIF with Pillow and checks format, dimensions, loop, frame count, every decoded RGBA pixel against the package payload using a separate nearest-neighbour reference, and every encoded frame delay against BigR's result manifest. The original indexed PNGs and manifest are read-only. The existing native HTML player/export remains available if BigR is absent or fails.

This is a private local workflow. Do not commit the Room 7 PNGs, RGBA payloads, GIFs, ZIPs or capture data to Git.
