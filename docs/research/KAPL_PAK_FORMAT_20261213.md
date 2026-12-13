# KAPL pak format and the classic files in the MI2 Special Edition (13 December 2026)

Purpose: let ScummBucket open the classic DOS VGA data that the Steam *Monkey Island 2 Special
Edition* ships inside `monkey2.pak`. The SE's remastered media stays parked
([SPECIAL_EDITION_PARKED](../SPECIAL_EDITION_PARKED.md)).

The reader (`scummbucket/kapl_pak.py`) was written from the observed file only. No engine or
third-party source code was consulted or copied.

## Evidence

| Item | Source | Level |
| --- | --- | --- |
| Owner's directory dump of `monkey2.pak` (`monkey2_pak_contents.json`): magic `KAPL`, version 1.0, 20-byte entries `[data_offset, unknown, size, size_dup, compressed_flag]`, names null-terminated in entry order, data start 193574, 2884 entries (top-level groups rooms, ui, costumes, fonts, save, art, shaders, localization, classic, hints) | Owner, 13 December 2026, `D:\SteamLibrary\steamapps\common\Monkey2\monkey2.pak` (about 482 MB) | ARCHIVE DECODED (owner) |
| `classic/en/monkey2.000`: 11,135 bytes at offset 1,391,288, uncompressed. `classic/en/monkey2.001`: 9,080,329 bytes at offset 1,402,423, uncompressed | same | ARCHIVE DECODED (owner) |
| Both byte ranges, extracted by hand, have the same SHA-256 as the owner's DOS VGA files (`MONKEY2.000` `cde7aa89…9033f1`, `MONKEY2.001` `ad045372…43819e`). The same hashes match the `mi2.zip` copy in the project files (checked in the cloud, 13 December). `inspect` on the extracted pair: monkey2, 110 rooms, 127 cycles in 21 rooms, 158 multi-state OBIM, links 646 linked, 142 unused, 0 failed | Owner, 13 December 2026 | ARCHIVE DECODED, hash-identical |
| Header bytes of the owner's `monkey2.pak` (first 64 bytes, read on the owner's PC, 13 December): `4b 41 50 4c 00 00 80 3f 28 00 00 00 38 2d 00 00 88 0e 01 00 26 f4 02 00 10 2d 00 00 50 e1 00 00 9e e5 01 00 18 89 27 1e`, read as 40, 11576, 69256, 193574, 11536, 57680, 124318, 505907480 | Owner's PC, 13 December 2026 | ARCHIVE DECODED |
| `Monkey1.pak` (1,242,812,968 bytes, 2,599 entries) reads with the same layout and every check passing | Owner's PC, 13 December 2026 | ARCHIVE DECODED |

## Layout as the reader reads it

All integers little-endian.

| Offset | Size | Field |
| --- | --- | --- |
| 0 | 4 | Magic `KAPL` |
| 4 | 4 | Version, float32 (1.0) |
| 8 | 4 | Index start |
| 12 | 4 | Entry table start |
| 16 | 4 | Name table start |
| 20 | 4 | Data start |
| 24 | 4 | Index size |
| 28 | 4 | Entry table size (entries × 20) |
| 32 | 4 | Name table size |
| 36 | 4 | Data size |

Entry (20 bytes): data offset relative to the data start, an unknown field (see below), size, size
again, compressed flag (0 or 1). The index region is not interpreted.

**Status of this layout: confirmed for the header** by the owner's bytes above. The four regions are
contiguous: index 40 + 11,536 = entry table 11,576; + 57,680 (2,884 × 20) = name table 69,256;
+ 124,318 = data start 193,574 (the owner's data_start); + 505,907,480 = 506,101,054 bytes, the pak's
size (about 482 MB). Names are stored one per entry, **in entry order**. The second entry field is **not** a name offset
in monkey2.pak: entry 0 holds 21,507, which lands in the middle of a name, and only 72 of the 2,884
values land on a name start. In monkey1.pak the same field does equal the name's offset. Its meaning
is UNKNOWN, so the reader records it as `unknown` and does not interpret it. (The first version of
the reader assumed it was the name offset and refused monkey2.pak with `PAK_NAME_OFFSET`; a second
attempt looked names up by it, which was also wrong.) Entry order and data offsets relative to the
data start are confirmed by hash: `classic/en/monkey2.000` is entry 2,536 and `monkey2.001` entry
1,695, and data start 193,574 + their data offsets gives 1,391,288 and 1,402,423, whose bytes match
the owner's verified SHA-256 values (owner's PC, 13 December 2026).

The reader cannot read a pak wrongly without noticing, because every field is checked against the
others: all four regions must lie inside the file and must not overlap; the entry table size must be
a multiple of 20; the name table must hold exactly one null-terminated name per entry, at the offset
the entry records; every entry must lie inside the data area; uncompressed entries must have equal
sizes; no two entries may overlap or share a name. Any mismatch stops with a named error code
(`PAK_REGION_OUT_OF_BOUNDS`, `PAK_NAMES`, `PAK_ENTRY_OVERLAP` and so on).

## Refusals

- Compressed entries are listed but never extracted (`PAK_COMPRESSED`): the compression is unknown.
  The MI2 classic files are stored uncompressed.
- Names with `..`, `.`, empty components, a leading `/`, a backslash, a colon or a drive letter are
  refused on extraction (`PAK_UNSAFE_NAME`); every target is also checked to resolve inside the
  output folder.
- Extraction writes to a staging folder and renames it to the requested folder only after every file
  was written and re-hashed. An existing output folder is refused (`OUTPUT_EXISTS`).
- More than one classic language and no choice given: refused (`PAK_LANGUAGE_AMBIGUOUS`).
- The pak's size and modification time are compared before and after extraction (`PAK_CHANGED`);
  `pak-extract` also compares the pak's full SHA-256 before and after.

## Import path

`python -m scummbucket inspect` (and every command that takes a game input) and the Workbench's
**Import game files** accept a `.pak` file or a Steam game folder that holds `monkey2.pak` (and no
loose DOS files). The pair `classic/<language>/monkey2.000/.001` (language `en` by default) is copied
once to `%LOCALAPPDATA%\ScummBucket\pak-classic\monkey2-<language>-<first 16 hex of the .001 hash>`
with a `pak-source.json` that records the pak path, size, entry names, offsets, sizes and SHA-256
values, and whether each file matches the verified DOS VGA hashes. Later imports re-hash the cached
files and reuse them; a cached folder that no longer matches is reported and left untouched. From
there the import is the normal DOS folder import. The Workbench receipt and the `inspect` report carry
the same record under `pak_source`.

## Tests (synthetic paks only)

`tests/test_kapl_pak.py` builds small paks in this layout: round trips, every refusal above, cache
reuse and mismatch, the CLI commands, and an import that sends a synthetic pak through the same path
as the loose files (`inspect` output identical; the Workbench import stops at the same step for both).
These tests show the reader is consistent with itself. Only the owner's real pak can show that the
layout matches the Special Edition.

Cloud check (13 December 2026, outside git): the real MI2 DOS files from the project's `mi2.zip`
were packed into a pak written in this layout and imported through it. `pak-list` matched both
verified hashes; `inspect` gave 110 rooms, 127 cycles in 21 rooms, 158 multi-state OBIM, links 646
linked, 142 unused, 0 failed (the owner's figures); the Workbench import gave 1,791 assets, 6,278
media references, 0 decode failures, the same counts as importing the loose folder. This checks the
import path with real classic data, not the Special Edition's header layout.

Owner's PC, 13 December 2026, with the names-by-position reader: `pak-list` on monkey2.pak lists
2,884 entries ((root) 2, art 40, classic 2, costumes 628, fonts 195, hints 2, localization 10,
rooms 1,234, save 96, shaders 33, ui 642), and both classic files match the verified DOS VGA files at
offsets 1,391,288 and 1,402,423. `inspect` on the Steam Monkey2 folder: success, 110 rooms, 127 cycles
in 21 rooms, 158 multi-state OBIM, links 646 linked, 142 unused, 0 failed. Windows suite on that
build: 1,083 passed, 27 skipped.
