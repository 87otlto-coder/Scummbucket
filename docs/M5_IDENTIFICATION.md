# M5 identification and architecture audit

The owner accepted M4 and the Woodtick scene. M5 starts at
`87b6bf3853fc1de3f56cb79fa99827dd0e992e7a`, the matching local and
GitHub head of PR #30. The private Windows baseline ran 261 tests with
three skips and zero failures.

## Initial fixture check

`FIXTURE/mi1.zip` has 330 entries, all under `mk1/`, including
`MK1.EXE`. It contains no Monkey Island resource archive. Its size is
11,398,849 bytes and its SHA-256 is
`eb935813942de099cb946cd893d7597c9e3488fa81690e94dcd9050a40d3976e`.
The owner subsequently supplied `D:\old\monkey.zip`. Its `000.LFL`
fingerprint `15e03ffbfeddb9c2aebc13dcb2a4a8f4` matches the local
ScummVM DOS VGA English detection entry. The ZIP passed its CRC check.
Its SHA-256 is
`8eccc094ed123c0015185bde6e2ba8b3e2d5f76ce711f1b18313c0fb0ab319b7`.

## Shared library registration

The first shared service registers installed game and edition catalogues.
It preserves each game's existing identifiers, resolves portable media
within the catalogue directory, and verifies media hashes on access.
The edition must be supplied when mounting an older catalogue that
lacks that field.

```python
from scummbucket.asset_library import AssetLibrary

library = AssetLibrary()
edition = library.register(
    r"F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\M4-portable-delivery\catalogue.json",
    edition="dos-vga",
)
[(background, record)] = library.query(*edition, kind="room", room=7)
png_path = library.media_path(background, "room_layer")
```

The accepted MI2 catalogue validated through this API with 7,157 media
references and 6,335 unique files. Synthetic inputs exercise collisions
across games and editions. MI1 format support and private media
validation are tracked separately.

## Archive and graphics checkpoint

```powershell
python -B -m scummbucket inspect 'D:\old\monkey.zip' --output 'F:\Dev\SCUMMBUCKET\FIXTURE\REPORTS\M5-MI1-inventory.json'
python -B -m scummbucket.room_delivery 'D:\old\monkey.zip' 'F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\M5-MI1-room-assets'
```

Inventory locates 83 rooms, 170 global scripts, 90 sounds, 120 costumes,
four font files and 939 each of object-code and object-image records.
The first pass located 90 SO sounds. Recognising direct Roland RO chunks
raised the located sound count to 109. The table also records 1,000 global
object entries, 376 local scripts, 83 entry scripts and 83 exit scripts.
The revised inventory records 47 unresolved offsets individually. The room exporter
emitted 81 room backgrounds and 63 masks. Rooms 88 and 94 declare zero
height. The room catalogue can be mounted alongside the existing MI2
catalogue. Inventory and room delivery return an incomplete status
while preserving the usable outputs and diagnostics.

## Shared graphics, animation and composition checkpoint

The shared bitmap model exports four MI1 font atlases and maps plus 400
glyph PNGs. The same exporter produced the existing eight MI2 font
atlases and 736 glyph PNGs in a separate check. The MI1 delivery includes
606 object images and 593 object masks. Five object masks could not be
decoded. Their color layers are usable and their mask errors are recorded.

The native v4 costume header uses a different pointer base. Both formats
now feed the same limb cursor player and portable scene loader. The first
batch exported 1,887 playable directions, reported 2,463 empty slots and
recorded 317 failed selections. The previews use the explicitly selected
Room 7 palette. The cavern scene uses the Room 65 palette with authored
update timing, placement and scale.

```powershell
$root = 'F:\Dev\SCUMMBUCKET'
$archive = 'D:\old\monkey.zip'
$out = "$root\FIXTURE\OUTPUT"
python -B -m scummbucket.costume_batch $archive --output-dir "$out\M5-MI1-costumes" --palette-room 7
$costumes = (Get-ChildItem "$out\M5-MI1-costumes" -Filter 'costume-media-*.json').FullName
python -B -m scummbucket.room_delivery $archive "$out\M5-MI1-library-sound-index" --fonts --objects --costume-media $costumes --sounds
python -B -m scummbucket.scene_delivery $archive recipes/m5-mi1-cavern.json "$out\M5-MI1-library-sound-index\catalogue.json" "$out\M5-MI1-cavern-reproduction"
```

## Native audio and portable delivery checkpoint

The rebuilt optional renderer uses native ScummVM synthesis for v4 and
retains the existing v5 render job. The issued batch checklist contains
197 hardware renditions. It produced 189 verified WAVs, including 79
complete tracks and 110 bounded previews. AdLib is 89/89, MT-32 is
19/19 and PC Speaker is 81/89. The eight silent PC Speaker captures
reference one byte-identical WA payload. No decoded WAV is published for
those jobs. One separately located SO wrapper has an invalid child
length and was excluded from the capture checklist.

The portable catalogue contains 1,268 records and validates 4,143 links
to 3,604 unique files. It includes 81 room thumbnails and 40 objects with
static inventory pickup evidence from 194 disassembled scripts. It also
includes the six-second, 960 x 144 cavern scene. Its archive-independent
ZIP and compiled directory agree at the six exported still times. Actor
placement, scale and palette update timing are authored. The independent
Room 39 animation and a phrase rendered from native font glyphs were
exported separately. The headless library reads both editions with the
same asset IDs, capability queries, media verification and export methods.

The private Windows suite ran 265 tests with three skips and no failures.
Held-out exports cover Room 82 and its masks, object 853, costume 57
animation 3 facing 180, sound 117's available hardware WAVs and a sample
phrase with font 4. Room 39 exercised animated scenery separately. The
shared compiler reproduced 80 frames from the accepted MI2 Woodtick
recipe byte-for-byte, and the updated audio renderer verified MI2 AdLib
sound 1. M5 delivery is ready for owner review. Structural gaps are listed
in the inventory and per-resource reports. Native renders, original
archives, ROMs and all game-derived media remain private.

```powershell
$base = "$out\M5-MI1-library-sound-index"
$game = "$root\FIXTURE\GAMES\MonkeyIsland_DOS_VGA"
$renderer = "$root\TOOLS\ScummVM-MI2-Audio\scummvm-monkey-dos-audio-m5-v4.exe"
$rom = "$root\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA"
python -B tools/build_mi2_audio_renderer.py "$root\TOOLS\ScummVM-MI2-iMUSE-Trace-20261128" $renderer --compiler-dir 'C:\msys64\ucrt64\bin'
python -B -m scummbucket.audio_batch $game $renderer "$base\catalogue.json" "$base\audio-checklist.json" "$out\M5-MI1-native-audio-final" --existing $out --default-seconds 12 --workers 8 --runtime-bin 'C:\msys64\ucrt64\bin' --rom-dir $rom --source-archive $archive
python -B -m scummbucket.inventory_v4 $archive "$root\TOOLS\scummmmmm\descumm.exe" "$base\catalogue.json" "$out\M5-MI1-inventory-art"
$thumbs = (Get-ChildItem "$out\M5-MI1-thumbnails" -Filter 'previews-*.json').FullName
python -B -m scummbucket.asset_media pack "$base\catalogue.json" $thumbs "$out\M5-MI1-inventory-art\media.json" "$out\M5-MI1-cavern-delivery\media.json" "$out\M5-MI1-native-audio-final\media.json" --include-existing --output "$out\M5-MI1-portable-delivery"
python -B -m scummbucket.asset_media inventory "$out\M5-MI1-portable-delivery\catalogue.json"
```

The native renderer reads the supported archive members from a loose
directory. Place the supplied 000.LFL, 901.LFL through 904.LFL and
DISK01.LEC through DISK04.LEC together there. The renderer checks those
files against the original ZIP before recording its portable provenance.
The audio batch retains successful jobs and returns a nonzero status
when any of the selected captures fail.

## Native reference checks

The independent ScummVM Room 39 reference matched all 46,080 viewport
indices, all 5,760 packed mask bytes and the initial 768 CLUT bytes.
The active 16-color cycle range matched over four updates. This reference
uses an explicit 320 x 144 viewport and compares the active cycle range
against an authored timeline. The original engine can retain shadow
palette entries outside that range from the preceding room.

For costume 1, facing 180, the native animator and the shared player
agreed on all 16 limb cursors after the initializing selection. The
native renderer changed 524 pixels at scale 246 with depth plane 1
active. The shared compositor reproduced every pixel in the captured
320 x 144 viewport.

The native font 4 phrase check matched the shared bitmap renderer's
130-pixel advance, 1,124 painted pixels and full-plane FNV checksum
`f3708862`. The original archive SHA-256 remained unchanged.

Aggregate evidence is in `FIXTURE/REPORTS/M5-MI1-native-room39-comparison-final.json`,
`M5-MI1-native-actor-comparison.json` and `M5-MI1-native-font-comparison.json`.
The capture and build inputs are local under `FIXTURE/CAPTURES` and
`TOOLS/ScummVM-MI2-Audio`. The Windows suite and the
[GitHub regression at 2c54776](https://github.com/87otlto-coder/Scummbucket/actions/runs/47410258035)
passed. PR [#31](https://github.com/87otlto-coder/Scummbucket/pull/31)
contains the stacked M5 delivery. PR #30 remains the accepted M4 base.

## Semantic catalogue overlay

The [semantic classification guide](M5_ASSET_CLASSIFICATION.md) records
the persistent overlay format, shared search API and local contact-sheet
workflow. The seeded annotations preserve the distinction between a known
actor, a creature and a suggested animated prop. The shared contact-sheet
check rendered 24 costume previews across both games. The private
Windows regression suite ran 268 tests with three skips and no failures.

## Opening credits audio — bounded prefix recovery

The owner's boot and opening-credit script disassembly identifies Var[87]
as the opening cue: sound 110 for the non-card-4 branch and sound 160 for
card 4. The original ZIP fingerprint above was independently matched in
chat. Sound 110's SO at DISK01.LEC offset 69070 contains complete leading
WA (11565 bytes) and AD (21474 bytes) children. After a complete nested SO,
a further SO at 102318 declares 256 bytes with only 53 left in the parent.
Sound 160 is a complete direct RO chunk in DISK04.LEC.

Strict inventory still reports the malformed wrapper. An explicit
`--allow-bounded-prefix` on one MI1 sound/hardware capture permits only
consecutive, structurally valid direct hardware children before nested or
invalid data, recording the original diagnostic and parent bounds in the
render manifest. It never changes the archive or extends its declared
boundary. The existing native renderer must still report the requested
hardware tag and valid nonsilent PCM. Successful native playback of these
recovered renditions remains subject to the private acceptance test.

## Owner acceptance and finalization

The owner accepted an additional composed scene with four costumes. Its
compiled sequence inspection showed one unique pose for costume 2,
six each for costumes 9 and 75, and seven for costume 101. Costume 101
changed at 0 through 660 ms at 110 ms intervals, then held its final pose.
This supports one-shot behavior in the authored sequence, not verified
original gameplay timing. The owner also accepted opening music in the
three native captures and Scumm Bar in AdLib and MT-32; a playable PC
Speaker arrangement for the bar was not established.

An independent read-only scan of the supplied archive reproduced the 47
unresolved directory pointers: 26 scripts, 15 sounds and six costumes.
All point into other resource chunks (37 room, five costume, four script,
one sound). No unlinked top-level headers were found in successfully
parsed room prefixes. Room 10's sequential scan stops at malformed data
after the SO wrapper. Do not infer that the unresolved IDs are all unused
or invent replacements. Keep the original diagnostics.

The `scummbucket.mi1_finalize` command accepts the original archive, the
existing portable catalogue, its matching costume batch report, a fresh
output directory, and both recovered Sound 110 capture directories
(`--capture` repeated). It audits exact failure reasons, checks provenance,
exports the recovered audio evidence, and repacks all inherited media
without modifying the prior package. Recovery metadata is preserved and
must match the native capture manifest. Output `library/catalogue.json`
and `report.json` become the candidate M5 delivery and review evidence.
The existing Sound 160 media is retained. No claim of completed
finalization is made until the private run succeeds.
