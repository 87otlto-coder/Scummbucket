# Semantic asset classification

The shared library attaches a `semantics` record to a query result. The
underlying catalogue, resource IDs, archive provenance and playback
packages stay intact. The six primary values are `character`,
`creature`, `animated_prop`, `environmental_effect`, `special_purpose_sprite`
and `unclassified`.
The Doom import adds `surface_texture` (walls and floors) and `interface_picture`
(status bar, menus).
Unknown assets have no display name and report `unclassified` with
`unverified` status. A COST header supplies no semantic evidence.

## Editing classifications

Keep a UTF-8 JSON file outside the generated catalogue directory, such
as `F:\Dev\SCUMMBUCKET\FIXTURE\semantic-overlay.json`. Edit it and
create a new `AssetLibrary` to reload it. Each entry overrides the
bundled annotation for the same game, edition and asset key. Include
every field you want to retain when overriding a bundled entry. Entries
remain available across catalogue regeneration and when an edition is
temporarily absent. Duplicate IDs within an overlay are rejected.

```json
{
  "schema": "scummbucket-semantic-overlay/1",
  "assets": [
    {
      "game": "monkey",
      "edition": "dos-vga-floppy",
      "key": "costume:57",
      "classification": "animated_prop",
      "display_name": "Cannon",
      "tags": ["possible-cannon"],
      "description": "Possible cannon asset",
      "verification": "suggested",
      "evidence": ["Visual review of animation 3 facing 180"]
    }
  ]
}
```

Use `suggested` for provisional observations and heuristics. Use
`verified` with a supporting observation or script reference. Use
`unverified` for edits pending review. Display name, descriptions, tags
and evidence may be omitted. Verified entries require evidence. Entries
with possible names, such as Costume 57, retain their suggested status.

```python
from scummbucket.asset_library import AssetLibrary

library = AssetLibrary(
    semantic_overlay=r"F:\Dev\SCUMMBUCKET\FIXTURE\semantic-overlay.json"
)
identity = library.register(
    r"F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT\M5-MI1-portable-delivery\catalogue.json"
)
matches = library.query(
    *identity, kind="costume", classification="animated_prop",
    name="cannon", tags=["possible-cannon"]
)
for asset_id, record in matches:
    print(asset_id, record["semantics"])
```

Name search uses a case-insensitive substring. Tag search is case-
insensitive and requires all supplied tags. Classification uses the exact
value. Query results expose verification status so a consumer can present
suggestions with the appropriate distinction.

## Private contact sheets

From the M5 worktree, run this command against the installed catalogues.
It selects curated entries first, then samples across the other costume
IDs. Each cell shows the game, edition, resource key and sampled animation
and facing. The preview uses the packaged palette and preserves transparency
on the sheet. Add `--overlay PATH` to include local annotations, or repeat
`--asset GAME EDITION KEY` for an explicit selection.

```powershell
$out = 'F:\Dev\SCUMMBUCKET\FIXTURE\OUTPUT'
python -B -m scummbucket.costume_contact_sheet --catalogue "$out\M5-MI1-portable-delivery\catalogue.json" dos-vga-floppy --catalogue "$out\M4-portable-delivery\catalogue.json" dos-vga --output "$out\M5-costume-contact-sheet.png"
```

Use a fresh output name when producing a revised sheet. The exporter
reports how many previews rendered and identifies unreadable media in
the affected cells. Keep all sheets and source media under `FIXTURE`.

## Character identities and representative poses

A character or creature may include an optional `character_group` object
with `id`, `name`, `verification` and `evidence`. Group identity is scoped to
the game and edition. Membership verification is separate from classification
verification; visual resemblance is only suggested evidence. The bundled
Guybrush and Largo variant groupings are provisional. They do not change
resource keys, merge media, or prove original costume identity. Text-like
costumes can use `special_purpose_sprite` without being treated as fonts.

```python
for group_id, members in library.character_groups(*identity).items():
    print(group_id, [asset_id.key for asset_id, record in members])
variants = library.query(*identity, kind="costume", group_id="guybrush")
```

Name searches include group names. The contact sheet samples up to twelve
numerically distributed animation/direction packages and up to five times
per package, choosing the greatest nontransparent pixel count. This bounded
heuristic reduces fragment-only previews but cannot establish that a pose
has all its limbs or is the canonical appearance. Actual previews retain
the original packaged palette. Invalid media remains an explicit preview
failure rather than being silently substituted. No source media is changed.

## Groups for any asset

An asset of any kind and any classification may include an optional
`asset_group` object with the same four fields: `id`, `name`,
`verification` and `evidence`. It says which assets belong together (a
character, its projectile and its sounds, or a room and the people in it) and
nothing about what each asset is, so classification stays independent.

- Group identity is scoped to the game and edition, as for character groups.
- Explore lists a member under its group. A group you typed yourself comes
  first, then `asset_group`, then `character_group`. Existing overlays,
  libraries and projects need no change.
- `library.asset_groups(*identity)` returns the members of every group, of any
  kind. `library.query(*identity, group_id=...)` accepts both sorts of group.
- Older ScummBucket versions refuse overlay fields they do not know. A producer
  can check `"asset_group" in asset_semantics.OVERLAY_FIELDS` first.
