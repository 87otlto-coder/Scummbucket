# C8 — Creative Workbench integration

Continued from C7 at `0cea72d2a4213ef5a17977736edc8d7116bee319`.

## Workbench workflow

1. Register the portable MI2 catalogue. In **Import or register…**, choose
   **Open compiled scene ZIP…** and open the C6 Woodtick package.
2. In **Create**, open **Scene components…** to show or hide individual
   object, scenery costume, and cast tracks. The depth mask remains attached
   to the scene. In **Explore**, **Room layers…** also exposes each track.
   **Use in Create** carries preview visibility into the editable document.
3. Select a costume and an animation in the Create asset picker. Set its
   position and use the room depth mask when the placement calls for it.
   Save the `.scummscene` project. The project links to the verified library
   and background package by SHA-256.
4. Select an MI2 room or object in **Explore** and open **Environmental
   evidence…**. The Workbench verifies the source archive against the
   catalogue and runs the native audit for the selected physical room.
   Stored states, palette dependencies, and source geometry remain separate
   from claims about runtime behavior.
5. Select a font and open **Font Studio…**. Enter decimal source codes to
   preview the native glyph run, choose an optional Unicode map, and export
   glyph assets or TTF/OTF. Install the optional `fontstudio` extra for
   installable font export.
6. Select the matching MI2 sound and open **Open hardware auditions…**.
   Select the C7 `hardware.json`. The Workbench verifies native rendition
   hashes against the registered library and validates each WAV hash and
   sample format before showing the playback controls.
7. Reopen the saved project and use **Export** to write a compiled scene ZIP,
   GIF, or PNG sequence. Studio auditions and glyph previews are independent
   asset tools. GIF and scene export cover the visual composition.

## Windows acceptance

A Windows Tk test drove the existing Workbench callbacks with local fixture
paths substituted for file-picker responses. It imported the C6 Woodtick ZIP,
found all nine tracks, hid object 41 and the base Largo track, and added
costume 16 animation 10 facing 180° at `[365, 128]` with the room depth mask.
The replacement animation and hidden tracks survived closing and reopening
the editable project.

The saved and reopened projects and the exported compiled ZIP reproduced all
160 sampled RGBA frames byte for byte. The 784 × 144 preview contained 131
distinct sampled frames. The encoded GIF stored 135 frames and retained the
eight-second duration. These are authored timings. The C6 native replay
results remain the separate source for runtime observations.

The Studio smoke test opened the object 41 evidence view, rendered and
exported Font 4 glyph previews through the dialog, and called all four
Windows playback actions for the source-verified MI2 cue 11 package. The
verification observed successful playback API calls. It did not assess the
audio by listening.

Windows test discovery with both private archives, the private palette
trace, real descumm, Pillow and FontTools ran 354 tests. 353 passed and one
was skipped because the sandbox does not provide symlink creation.

The editable project, compiled ZIP, GIF, PNG and validation hashes are in
`FIXTURE/OUTPUT/C8-Woodtick`. This directory also contains the Font 4 package
exported through the Workbench. Cue 11 media remains in
`FIXTURE/OUTPUT/C7-audition-11`. All generated and original media stays
outside Git.

## C9 handoff

Use this workflow as the acceptance baseline for a broader evidence and
usability audit. Exercise additional verified rooms, alternate configurations,
and imported catalogues. Check that source relocation, wrong editions,
missing media, and changed hashes produce actionable UI and project-reopen
errors. Keep native verification, suggested classifications, and authored
choices separately visible.
