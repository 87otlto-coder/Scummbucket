# MI1 Special Edition `monkey1.pak`: what classic data does it hold? (13 December 2026)

Report only. No MI1 import from a pak is built until this report shows the classic files are the
owner's release. The SE's remastered media stays parked.

## Status

**Waiting for the owner's listing of `monkey1.pak`.** The pak is on the owner's machine only, and
its folder is not yet known. The answers below fill in from `python -m scummbucket pak-list` run on
that pak (or its Steam folder) with `--output` set to a new JSON file under
`F:\Dev\SCUMMBUCKET\FIXTURE\REPORTS`. The exact command, with the real path, goes to the owner in
the project thread once the folder is found. `pak-list` reads the pak only. For every classic file it prints the
name, size, offset, whether it is compressed, its language folder, its SHA-256, whether it matches
the owner's MI1 floppy file of the same name, and which XOR key and block layout make the first
blocks parse (v4: little-endian size then a 2-byte tag; v5: a 4-byte tag then a big-endian size).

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

## Questions this report answers (pending)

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

Effort estimate and options are written once the listing shows what the pak holds.
