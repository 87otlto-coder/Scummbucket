# Doom WAD importer

A small importer for original Doom WAD files. It shows that the library, Explore and Create work for a
format that is not SCUMM. It does not displace Monkey Island work, and it is not a Doom engine: levels
are not read.

## Use

- **Workbench**: Import game files… › Game file, ZIP, SE .pak or Doom .wad…, and choose the `.wad`. A
  folder or ZIP that holds exactly one `.wad` also works. The WAD is only read, never written.
- **Command line**: `python -m scummbucket wad <DOOM2.WAD> [--json] [--output <new report.json>]` gives
  every entry a status: decoded, structure, unsupported or failed. The exit code is 2 when an entry failed.

Doom, Doom II and both Freedoom games are accepted. The edition comes from the whole file's MD5; an
unknown file is imported as `unrecognised-<hash>`. Add-on WADs (PWADs) and WADs of other games
(Heretic, Hexen, Strife) are refused with a reason.

## What is read

| Data | In the Workbench | Evidence |
| --- | --- | --- |
| `PLAYPAL` | Every picture uses the first of the 14 palettes | ARCHIVE DECODED |
| `COLORMAP` (light levels) | Not shown (deferred, see below) | ARCHIVE DECODED |
| Flats (between `F_START` and `F_END`) | Objects, 64 × 64 | ARCHIVE DECODED |
| Sprites (`S_START`) | One object per four-letter name, with every frame and view angle | ARCHIVE DECODED |
| Wall patches (`P_START`) and other pictures | Objects | ARCHIVE DECODED |
| Opaque 320 × 200 pictures, such as the title | Rooms, so they can be a scene's background | ARCHIVE DECODED; they are pictures, not places in the game |
| Wall textures (`PNAMES`, `TEXTURE1`, `TEXTURE2`) | Objects, assembled from their patches | Recipes ARCHIVE DECODED; drawing rules ENGINE-SOURCE BACKED |
| Moving sprites | Animation previews, also usable as Create layers | Frames and positions ARCHIVE DECODED; **order and speed AUTHORED** |
| `DS…` sounds | WAV at the stored sample rate | ARCHIVE DECODED |
| `D_…` music (MUS, or MIDI as in Freedoom) | MIDI with a piano roll and soundfonts | Notes and timing ARCHIVE DECODED; instruments are not the game's |

Not read, and listed as unsupported: levels, PC speaker sounds (`DP…`), the instrument banks (`GENMIDI`,
`DMXGUS`), demos, the exit text screen, and any entry of an unknown kind.

## Behaviour worth knowing

- **Animation is not in the WAD.** The order and length of walking, attacking and dying frames are in the
  game program. The previews play the frames in letter order, 114 ms each (about 4 of the game's 35 steps a
  second). "First four frames" is usually a monster's walk, but that is a guess for any given sprite.
- **View angles.** Frame names end in an angle: 1 is the front, 3 faces right, 5 is the back, 7 faces left,
  0 is one picture for all angles. A name can carry a second frame and angle; that view is the same picture
  mirrored. Doom draws the mirrored view in the same rectangle, with the same offset (ENGINE-SOURCE BACKED,
  `r_things.c`), and so do the previews.
- **Placement in Create.** Animations are placed by the sprite's own origin, usually at its feet. Still
  frames are placed by their top left corner, like every other still picture.
- **Wall textures** (ENGINE-SOURCE BACKED, `r_data.c`). Later patches cover earlier ones. A run of pixels
  that starts above the texture's top is drawn from the top row and loses its end, not its start. Where one
  patch alone covers a column, Doom ignores the patch's vertical position; ScummBucket uses the position, and
  marks such textures with `single_patch_moved_down` in the source record. Columns that no patch covers stay
  transparent and are counted.
- **MUS** runs at 140 ticks a second. Its channel 15 is percussion and becomes MIDI channel 10. A channel's
  volume before its first note with a volume is AUTHORED (127), because the format gives none.

## Licence decision

The reader is our own, written from the format descriptions below. No Doom source code or table is copied,
and that includes the sprite state table and the animated-floor list. The released source is under GPL
version 2. It was read to settle the drawing questions above, which are written here in our own words. WADs
and anything extracted from them, Freedoom included, stay out of Git, CI logs, caches and artifacts. The
automated tests build their own tiny WADs.

References:

- [Unofficial Doom Specs 1.666](https://ruinworld.sourceforge.net/notes/dmsp1666.html) (all rights reserved: linked, not copied)
- [Picture format](https://doomwiki.org/wiki/Picture_format) and [DOOM2.WAD versions](https://doomwiki.org/wiki/DOOM2.WAD), Doom Wiki
- [MUS format](https://moddingwiki.shikadi.net/wiki/MUS_Format), ModdingWiki
- [Released Doom source](https://github.com/id-Software/DOOM) (behaviour only)

## Checks (29 December 2026, Linux cloud session)

Freedoom 0.13.0 stood in for the original games. **No original Doom or Doom II WAD has been read yet.**

| Check | Result |
| --- | --- |
| Whole-file decode and import | Freedoom 1: 2,890 assets; Freedoom 2: 2,872 assets; no failed entry in either |
| Independent decoder (omgifol) | Pixels and offsets equal: 417 and 333 pictures, 853 and 1,350 sprites, 1,047 and 1,052 patches, 239 of 240 flats in each. The other flat (`DUMMY2`) uses palette entry 247, which omgifol treats as transparent |
| Running game (Chocolate Doom 3.0.0, Freedoom 2, 320 × 200) | Palette equal. Flat `GRNROCK` 2,560 of 2,560 visible pixels. Pistol sprite 971 of 971 through light table 1. `TITLEPIC` equal except 20 pixels in the bottom row, where the game's developer mode draws its own dots (inferred) |
| MUS conversion against WildMidi | 12 Freedoom songs, encoded as MUS by a test script: every note, volume and channel stream equal. Timing equal apart from one constant factor: WildMidi's file runs 1.7 % faster, ours is exactly 140 ticks a second |
| Workbench on Linux (virtual display) | Sprite animation, sound, music, texture, flat and title shown in Explore. A Monkey Island 2 room with Doom layers was saved, reopened in a new run with equal frames, and exported as ZIP (equal when read back), GIF and PNG sequence |

PIXEL VERIFIED therefore covers only the palette, that flat and that sprite.

Not checked: original Doom and Doom II files, MUS files made by id, wall textures against a running game,
Windows, and sound by ear.

## Deferred

- **Light levels in the Workbench.** The tables are decoded, and one of them is confirmed against the running
  game. Showing them needs a brightness control for pictures that are already in colour, which is a design choice.
- **The game's own animation order and timing.** They could be read from the owner's own `DOOM2.EXE`. That is
  separate work and needs that file.
- **Levels, PWADs, PC speaker, GENMIDI instruments.** Not agreed yet.
