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
| Moving sprites | Named animations (Stand, Walk, Attack, Death…) per view, also usable as Create layers | With the game program beside the WAD: ARCHIVE DECODED, order and speed too. Without it: frames ARCHIVE DECODED, **order and speed AUTHORED** |
| Moving floors and walls, such as nukage | One looping animation on each of their pictures (needs the game program) | ARCHIVE DECODED |
| `DS…` sounds | WAV at the stored sample rate | ARCHIVE DECODED |
| `D_…` music (MUS, or MIDI as in Freedoom) | MIDI with a piano roll and soundfonts | Notes and timing ARCHIVE DECODED; instruments are not the game's |
| Letter and digit sets (`STCFN`, `STTNUM`, `STYSNUM`, `STGNUM`, `AMMNUM`, `WINUM`) | One font per set, which Create can write text with | Characters ARCHIVE DECODED; which character a picture shows is suggested; spacing ENGINE-SOURCE BACKED, except the spaces of the digit sets and the map mark digits (AUTHORED) |
| `GENMIDI`, the game's 175 AdLib instruments | "AdLib · the game's own instruments" for each song | Instruments ARCHIVE DECODED; sound SYNTHETIC (own chip model) |

Not read, and listed as unsupported: levels, PC speaker sounds (`DP…`), the Gravis UltraSound list
(`DMXGUS`, which only names sound files that are not in the WAD), demos, the exit text screen, and any entry of an unknown kind.

## Behaviour worth knowing

- **Animation is in the game program, not in the WAD.** Keep `DOOM2.EXE` (or `DOOM.EXE`) in the same folder or ZIP as
  the WAD when you import. ScummBucket reads its table of animation states (35 steps a second), the objects and weapons that
  use them, and the list of moving floors and walls. The tables are found by their shape and read each time from the owner's
  file; none is copied into this project, and the program is never run. A picture that stays for good, such as a corpse, is
  held for 1 s (AUTHORED). A pause before a walking cycle is left out. Sequences that only the program's code starts are listed
  as "Other sequence". The import message and Coverage say which source was used.
- **Without the program** the previews play the frames in letter order, 114 ms each. "First four frames" is usually a
  monster's walk, but that is a guess for any given sprite.
- **Switching.** Explore shows two boxes above the picture, Animation and View. A new animation keeps the view and starts
  playing. Create has the same two boxes in the waypoint row.
- **Names, types and groups** come from ScummBucket's own list of what the codes show (`doom_names`). They are suggestions; the
  code stays in the name. An unknown code gets no invented name. Two types were added for this: `surface_texture` and
  `interface_picture`.
- **Fonts** (`doom_fonts`). A WAD has no font format, every character is a picture. A set of at least ten becomes one font, and its
  pictures leave the object list. **Use in Create** adds a text layer in the font's own colours. Lower-case text uses the capitals, as
  in the game. The package is kept in `font-packages` in the settings folder, so scenes still find it after the game is imported again.
- **Windows fonts.** **Tools › Font Studio…** opens a Doom font, and **This font as .ttf…** or **All game fonts as .ttf…** writes
  fonts that Windows 11 can install. They have one colour. Doom's letters have a dark edge that would fill the gaps between them, so
  colours darker than a third of full brightness are left out (AUTHORED). The digit sets hold only digits and a few signs.
- **General MIDI preview.** The Windows MIDI player does not find files whose path is longer than 127 characters, so a long one is
  played from a copy in the temporary folder.
- **AdLib music** (`doom_opl`). The instrument registers come from the WAD. The chip (YM3812) is our own model, and the way the
  game's sound library shares nine voices and turns volume and pitch into registers is ENGINE-SOURCE BACKED (read in
  Chocolate Doom, written in our own way). A song takes up to about a minute the first time and is then kept beside the Workbench
  settings (`adlib-renders`). It is mono at the chip's 49,716 Hz.
- **View angles.** Frame names end in an angle: 1 is the front, 3 faces left, 5 is the back, 7 faces right,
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
- [OP2 bank format](https://moddingwiki.shikadi.net/wiki/OP2_Bank_Format), ModdingWiki
- [Chocolate Doom source](https://github.com/chocolate-doom/chocolate-doom) (behaviour only)
- [Released Doom source](https://github.com/id-Software/DOOM) (behaviour only)

## Checks (29 December 2026, Linux cloud session)

Freedoom 0.13.0 stood in for the original games in this first round.

| Check | Result |
| --- | --- |
| Whole-file decode and import | Freedoom 1: 2,890 assets; Freedoom 2: 2,872 assets; no failed entry in either |
| Independent decoder (omgifol) | Pixels and offsets equal: 417 and 333 pictures, 853 and 1,350 sprites, 1,047 and 1,052 patches, 239 of 240 flats in each. The other flat (`DUMMY2`) uses palette entry 247, which omgifol treats as transparent |
| Running game (Chocolate Doom 3.0.0, Freedoom 2, 320 × 200) | Palette equal. Flat `GRNROCK` 2,560 of 2,560 visible pixels. Pistol sprite 971 of 971 through light table 1. `TITLEPIC` equal except 20 pixels in the bottom row, where the game's developer mode draws its own dots (inferred) |
| MUS conversion against WildMidi | 12 Freedoom songs, encoded as MUS by a test script: every note, volume and channel stream equal. Timing equal apart from one constant factor: WildMidi's file runs 1.7 % faster, ours is exactly 140 ticks a second |
| Workbench on Linux (virtual display) | Sprite animation, sound, music, texture, flat and title shown in Explore. A Monkey Island 2 room with Doom layers was saved, reopened in a new run with equal frames, and exported as ZIP (equal when read back), GIF and PNG sequence |

PIXEL VERIFIED therefore covers only the palette, that flat and that sprite.

## Checks (30 December 2026, Linux cloud session, the owner's own Doom II 1.9)

| Check | Result |
| --- | --- |
| Import of `DOOM2.WAD` with `DOOM2.EXE` 1.9 | 1,617 assets, no failed entry, no animation left out. 0 objects unclassified |
| Names | The pictures of all sprites, wall textures and interface pictures (except the small letters) were looked at beside their names. View angles 3 and 7 were labelled the wrong way round before; fixed |
| Single AdLib notes against Chocolate Doom 3.0.0 | All 128 instruments and 47 drums: 147 of 175 within 1 dB; the others at most 5 dB, most of them almost silent notes. The overtones of four compared instruments fit. Not compared sample by sample |
| Song `D_RUNNIN` against Chocolate Doom | Level within 0.3 dB in each of seven octaves; mean spectral correlation 0.86 |
| Workbench (virtual display) | Animations switched with both boxes, a moving floor, an AdLib song, and a Cyberdemon with an AdLib track added to a Create scene. An older Doom library was built again by itself |

The owner tried the first version on Windows and liked it.

Not checked: Doom (1) and its program, other versions of `DOOM2.EXE`, the animations beside a running game, wall textures against a
running game, and this round's sound by ear.

## Checks (30 December 2026, second round, Linux cloud session)

| Check | Result |
| --- | --- |
| Import of the same `DOOM2.WAD` and `DOOM2.EXE` | 1,504 assets, six of them fonts (119 characters). 0 objects unclassified |
| Workbench (virtual display) | The fonts shown in Explore; text in the small red letters over the title screen in Create; a FluidR3 soundfont version made in 8 seconds |
| **Not checked** | General MIDI sound on Windows by ear |

## Deferred

- **Light levels in the Workbench.** The tables are decoded, and one of them is confirmed against the running
  game. Showing them needs a brightness control for pictures that are already in colour, which is a design choice.
- **Levels, PWADs, PC speaker.** Not agreed yet.
