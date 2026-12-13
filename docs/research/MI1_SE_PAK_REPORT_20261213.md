# MI1 Special Edition `monkey1.pak`: what classic data does it hold? (13 December 2026)

Report only. No MI1 import from a pak is built until this report shows the classic files are the
owner's release. The SE's remastered media stays parked.

## Answer

**The classic data in `Monkey1.pak` is a different release from the owner's.** It is a SCUMM
v5-layout pair, not the v4 floppy files. The MI1 pak import stays unbuilt, as instructed.

Source: `python -m scummbucket pak-list --json` on the owner's PC, 13 December 2026, run on
`D:\SteamLibrary\steamapps\common\The Secret of Monkey Island Special Edition\Monkey1.pak`
(1,242,812,968 bytes). Read-only; nothing was extracted. ARCHIVE DECODED.

| Question | Finding |
| --- | --- |
| Entries | 2,599: (root) 2, art 2,482, classic 2, fonts 85, hints 1, shaders 26, ui 1 |
| Languages | en only |
| `classic/en/monkey1.000` | 8,955 bytes at offset 825,256,232 (data offset 825,063,372), stored uncompressed, SHA-256 `8f40364323a755b1b69fa026a4bb4f351cd3bf330cc005d91fa5d77f55cadefe` |
| `classic/en/monkey1.001` | 4,779,713 bytes at offset 1,024,718,069 (data offset 1,024,525,209), stored uncompressed, SHA-256 `d9c4098404e73fde279f4a4d3d819ccfa2c7a149c436dc7fce553018084db661` |
| XOR key and first blocks | Both XOR 0x69 with 4-byte tags and big-endian sizes (v5 layout). `.000`: RNAM 839, MAXS 26, DROO 510, DSCR 1005, DSOU 760, DCOS 760, DCHR 45, DOBJ 5010. `.001`: one LECF block of 4,779,713 bytes (the whole file) |
| Same as the owner's files? | No. Different names (2 files instead of 9), different sizes (index 8,955 vs 8,357 bytes; one 4.8 MB resource file vs four disk files of 4.4 MB in total), different layout (v5 4-byte tags vs v4 size + 2-byte tags), and no hash matches any of the owner's files |

The exact retail identity of this v5 release (for example which CD or later edition it matches) is
UNKNOWN: nothing here establishes it. Note the 4,779,713-byte `.001` holds no CD audio tracks; how
the SE plays classic-mode music is not examined here (SE audio is parked).

## What differs, and what the current MI1 pipeline would need

Everything that is MI1-specific is tied to the v4 floppy release (table below). The v5 readers that
MI2 uses would parse this file layout (the probe shows the same block types as MONKEY2.000/.001),
but they expect `MONKEY2.*` names and carry MI2 assumptions, and none of MI1's evidence would carry
over without remapping or re-deriving it.

## Options

**Owner decision, 13 December 2026: option 1, stay on the floppy release.** Nothing is built for the
MI1 SE classic data; the pak stays listable and is refused for import with a clear message.

1. **Stay on the floppy release** (recommended for now). No work. The SE MI1 pak is listed by
   `pak-list` and refused for import with a message naming its classic files.
2. **Add MI1 SE classic as a separate, new edition.** Generalise the v5 reader to accept
   `monkey1.000/.001` as MI1 (detection by name and structure), then re-derive per release:
   inventory, rooms, objects, costumes, script evidence (descumm `-5`), sounds. Estimate: about one
   session for reading and inspecting, two to four for the Workbench import to reach today's MI1
   level without owner reviews, plus owner time to redo or confirm curated names, room corrections
   and music loop points (each pinned to v4 numbers or rendition hashes). Risk: resource numbering
   may differ from the floppy, so evidence cannot be copied across without a verified mapping.
3. **Use it for comparison only.** Inspect the SE classic data as a second witness (for example to
   cross-check room or object counts against the floppy), with no import. About half a session.

## The owner's release, for comparison

The supported MI1 release is the English DOS VGA floppy, SCUMM v4. `archive_v4.V4Archive` accepts it
only when `000.LFL` is 8,357 bytes with MD5 `15e03ffbfeddb9c2aebc13dcb2a4a8f4`. The owner's files
(copy in the project files, hashed 13 December 2026; also in `pak_source.KNOWN_MI1_FLOPPY`):

| File | Bytes | SHA-256 | XOR | First blocks |
| --- | --- | --- | --- | --- |
| 000.LFL | 8,357 | `a31b3955c1c8be2ee36efffd97d7641441cd8717db58539ee88566c5b50e442c` | none | v4: RN, 0R, 0S, 0N, 0C, 0O |
| 901.LFL | 2,264 | `0d341d1dfec0399083ef2c274cbb3464e1f1fba16090450f48f9551aabe3a023` | none | |
| 902.LFL | 3,335 | `2b76090dc87fcae88fa1a850adac84e3314713fda193f6c6312822593e285608` | none | |
| 903.LFL | 2,019 | `6b5426627b7e7704779ecf40116c66a6563f036776611d4bc5cd033e985c221c` | none | |
| 904.LFL | 4,368 | `9c90c965b6f110a057cc7524e044984123b3940dcba81c6487abe7388b29a415` | none | |
| DISK01.LEC | 1,099,338 | `bfa0d618af787a251dc19ef657795adc54a15dd08599082df16c9052a6711b06` | 0x69 | v4: LE |
| DISK02.LEC | 1,114,187 | `311f4c3c149a667afaaf11797f7a7eff88019690a8d1d0746043ea45ea455515` | 0x69 | |
| DISK03.LEC | 1,181,719 | `200cdd63c19fbbc967c0fffa3d5838127ae38f12fe479adc778c7ae6703b583f` | 0x69 | |
| DISK04.LEC | 1,046,757 | `05be108877a3702a7775ece78d46f4fbd8447b383f77d5599179aa2e1b9d67cb` | 0x69 | |

## Questions this report answers

1. Which classic files `monkey1.pak` contains (names, sizes, offsets, compressed or not, languages).
2. Whether they are this floppy v4 release or another one. A v5-style pair (`MONKEY.000` / `.001`,
   XOR 0x69, 4-byte tags `RNAM` / `LECF`) would mean a different release, not the owner's.
3. If identical (every hash matches): extend the pak import to MI1 the same way as MI2.
4. If different: list what differs and stop here.

## What the current MI1 pipeline depends on (for the "different release" case)

| Area | Depends on the floppy release? | Where |
| --- | --- | --- |
| Opening the game | Yes: v4 file layout (`000.LFL` + `DISKnn.LEC`, 2-byte tags) and an MD5 pin on `000.LFL` | `archive_v4.py`, `inventory_v4.py` |
| Rooms, objects, costumes, fonts, sounds decoding | Yes: v4 block formats; a v5 release would go through the MI2 (v5) readers, which assume `MONKEY2` names and MI2 specifics | `classic_*`, `room_delivery.py`, `costume_batch.py`, `inspector.py` |
| Script evidence (object-states, loops, room phases) | Yes: v4 opcodes through descumm `-4`; script numbers and offsets are release-specific | `object_states.py`, `script_loops.py` |
| Room corrections and overrides | Yes: keyed by room and object/script numbers of this release | `workbench_room_overrides.py`, `workbench_room_evidence.py` (names `DISK0n.LEC` members) |
| Music loop points | Yes: each entry is pinned to the rendition's SHA-256 | `mi1_music_loops.py` |
| Curated names and owner reviews | Yes: keyed by resource numbers of this release | `curated_semantics.json` (MI1 entries) |
| Sound classification and native renders | Yes: per sound number and rendition hash | `mi1_music.py`, `docs/research/MI1_SOUND_CLASSIFICATION_20261211.md` |

