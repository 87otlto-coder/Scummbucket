# C7 — DOS Audio and Font Studio

## Font Studio

`scummbucket font-studio` uses the original MI1 v4 and MI2 v5 archive adapters.
It exports a native-resolution slot atlas, individual glyph PNGs, a source-code
and metrics map, an optional glyph-run PNG, and optional TTF and CFF OTF.
The manifest includes archive member and font resource fingerprints and hashes
all deliverables. Each requested export is built in temporary storage and
published as a new directory.

OpenType outlines follow the union of opaque pixel cells, with integer
coordinates and the native glyph offsets and advance. The font's declared
height sets an authored baseline for desktop layout. The installable outline
fonts are monochrome. The atlas and glyph PNGs preserve individual color slots.

Unmapped codes default to Unicode private-use addresses U+E000 through U+E0FF,
so every code remains reversible. Supply a JSON object to assign Unicode
characters explicitly. The sample below maps four identified Latin glyphs.
Other character identities remain unassigned.

```powershell
python -m pip install -e '.[fontstudio]'
$fixture = 'F:\Dev\SCUMMBUCKET\FIXTURE'
'{"83":"S","99":"c","117":"u","109":"m"}' | Set-Content "$fixture\REPORTS\sample-map.json"
python -B -m scummbucket font-studio "$fixture\mi2.zip" --font 4 --format ttf --format otf --mapping "$fixture\REPORTS\sample-map.json" --preview-codes 83 99 117 109 109 --output-dir "$fixture\OUTPUT\font-studio-next"
```

### Windows verification

- Exported and reopened both formats for all four MI1 fonts and all eight MI2
  fonts. FreeType, through Pillow, compared 2,272 glyph bitmaps and advances
  at the native font heights with zero mismatches. This used the default
  reversible map to cover every glyph, including nontext and blank slots.
- Generated mapped Font 4 delivery packages from both games under
  `FIXTURE/OUTPUT/C7-MI1-Font4-verified` and
  `FIXTURE/OUTPUT/C7-MI2-Font4-verified`. Both TTF and OTF in each package
  loaded through Windows GDI's process-private memory API.
- The sandbox's GDI file loader rejected copies of both exported fonts and
  the system Arial control outside the OS font directory. System-wide
  installation and desktop-application compatibility remain untested.
- Full Windows suite with both fixtures, the private palette trace, real
  descumm, Pillow and FontTools ran 352 tests. 351 passed. The sandbox
  skipped the symlink-creation case.
- Per-font results are in `FIXTURE/REPORTS/C7-font-raster-validation.json`.

## Audio Studio

The existing original DOS renderer exports selectable AdLib, Roland MT-32
and PC Speaker auditions. The existing resource decoder supplies Sound Blaster
PCM where the sound includes an SBL rendition. The hardware audition manifest
now records each native rendition fingerprint, the playable WAV fingerprint,
PCM sample shape, and the disposition of absent or failed variants. Renderer,
ROM, and saved-state evidence remain in the per-capture manifests.

```powershell
$root = 'F:\Dev\SCUMMBUCKET'
$game = "$root\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA"
$renderer = "$root\TOOLS\ScummVM-MI2-Audio\scummvm-mi2-audio-hardware-v3.exe"
python -B -m scummbucket.mi2_audio_render $game $renderer "$root\FIXTURE\OUTPUT\audition-next" --sound 11 --seconds 3 --all-hardware --rom-dir $game --runtime-bin 'C:\msys64\ucrt64\bin'
```

- MI2 cue 7 produced three reproducible three-second stereo 48 kHz previews
  and an explicit absent Sound Blaster rendition. Cue 11 produced the same
  three preview formats plus a native 924-frame, 11,025 Hz, unsigned 8-bit
  mono Sound Blaster sample. Outputs are under `FIXTURE/OUTPUT/C7-audition-7`
  and `FIXTURE/OUTPUT/C7-audition-11`.
- The exported durations describe standalone auditions. Original cue loops,
  complete track boundaries, saved-room triggers, and gameplay transitions
  retain their separate Milestone 2 evidence. This checkpoint did not repeat
  the hardware research or re-render the complete catalogue.

## C8 continuation

Use the Font Studio package and audio rendition evidence to add browse,
preview and export entry points to the Creative Workbench. Preserve existing
catalogue and scene identifiers, and keep the archive palette, authored
preview colors, character mappings and hardware selection explicit. Keep all
original and derived media outside Git.
