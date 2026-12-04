# M5 identification and architecture audit

The owner accepted M4 and the Woodtick scene. M5 starts at
`87b6bf3853fc1de3f56cb79fa99827dd0e992e7a`, the matching local and
GitHub head of PR #30. The private Windows baseline ran 261 tests with
three skips and zero failures.

## Fixture status

`FIXTURE/mi1.zip` has 330 entries, all under `mk1/`, including
`MK1.EXE`. It contains no Monkey Island resource archive. Its size is
11,398,849 bytes and its SHA-256 is
`eb935813942de099cb946cd893d7597c9e3488fa81690e94dcd9050a40d3976e`.
A locally supplied Monkey Island DOS VGA floppy archive is required
before implementing and verifying the target format.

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
validation require the target archive.
