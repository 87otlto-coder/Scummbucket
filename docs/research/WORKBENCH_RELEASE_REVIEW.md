# First-release Workbench review

The desktop review used the original DOS fixture catalogues for Monkey
Island and Monkey Island 2. The Woodtick project opened through the native
file picker. The panorama, selected Largo track, timeline, and depth-mask
setting were visible. The Room 58 logical 202 project opened in a separate
tab with the MI1 asset library and its nine component controls.

## Findings and fixes

- The C8 Woodtick acceptance project displays a large opaque magenta area
  when Object 42 is visible at its authored placement. Turning that track
  off removed the rectangle, and Undo restored the original composition.
  Frame zero changes by 1,792 pixels. The dominant replaced color is
  RGBA (171, 0, 171, 255). This review leaves the decoded state and its
  provenance intact and disables the track in a separate showcase project.
  Original runtime placement remains unverified.
- The Scene components dialog showed a light window behind the dark labels.
  The dialog now uses the themed panel across its full area, and disabled
  checkboxes use the dark panel colors. The corrected components dialog
  was opened in the live desktop app and verified visually.
- The corrected Woodtick project opened in the live desktop app and the
  playhead advanced during playback. Its compiled ZIP reproduced all 160
  sampled frames after reopening. The GIF has 135 encoded frames and
  retains the eight-second duration at 784 × 144.

The editable showcase, preview, GIF, compiled ZIP, and validation manifest
are under `FIXTURE/OUTPUT/Release-Review-Woodtick`. The C8 test project and
C9 source acceptance artifacts remain unchanged.

## Proposed scope for the first private Windows preview

Include local DOS archive and portable catalogue registration, asset
browsing, evidence inspection, room components, and authored scene
composition with editable projects and PNG, GIF and scene ZIP export.
Use the curated Woodtick showcase and the verified MI1 alternate layouts
as the initial examples.

Include Font Studio glyph previews and bitmap exports. Offer TTF/OTF
through the optional dependency with explicit Unicode mapping and
monochrome outline labeling. Include hardware audition playback for
verified local WAVs and document the optional renderer requirements.
Auditions and font previews remain separate from the exported scene.

Keep original game archives, derived media, ROMs and private evidence
outside the software package. A clean-machine installation check,
owner usability review, and first-release distribution decision remain
open. No release tag or publication was performed as part of this review.
