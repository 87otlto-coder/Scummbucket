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
The table also records 1,000 global object entries, 376 local scripts,
83 entry scripts and 83 exit scripts. 66 populated directory entries
remain unresolved and are recorded individually. The room exporter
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
