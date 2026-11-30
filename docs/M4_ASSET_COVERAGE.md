# M4 coverage — first checkpoint

Stacked on M3 at f843aef. No original assets are committed.

The strict opaque room decoder remains unchanged by default; opt-in
`allow_transparency=True` returns original indices plus a binary alpha plane,
applied only on transparency-aware strips using the room TRNS index.
Transparent layers require composition context. The five fully transparent
8-pixel-wide resources are not ordinary wallpapers.

The CHAR decoder preserves glyph dimensions, signed bearings, advances and
packed color-slot pixels without guessing runtime colors. Source layout reference:
https://sources.debian.org/src/scummvm/2.9.0%2Bdfsg-1/engines/scumm/charset.cpp
The direct COST playback path allows timed blank 0x7b cels but does not implement
persistent stop/resume/counter state. Reference:
https://sources.debian.org/src/scummvm/2.9.0%2Bdfsg-1/engines/scumm/costume.cpp

Private chat adapter probe: 110/110 room layers decoded, five fully transparent;
8/8 CHAR resources with 736 nonzero glyph references. Revised costume probe:
2636 direct visual entries versus 2404 on the same 2048-tick ceiling,
161/162 costumes with at least one pose, 154/162 with a multi-tick sequence.
3719 unused directional slots, 184 empty poses, 18 hidden-only entries,
636 remaining unsupported/failed entries. All 199 SOUN containers bounded
structurally: 194 ADL, 142 ROL, 65 SPK, 8 SBL renditions.
These are adapter findings, not results from executing this native code.
Windows private scan and reference comparisons remain outstanding. No audio
render sweep, script disassembly, Largo fix or M1 palette integration claimed.

Run synthetic tests: `python -B -m unittest discover -s tests -p test_m4_coverage.py`.

## Native coverage command

Run from the repository root against the private DOS archive. The report
separates unsupported or empty animation slots from drawable entries and
does not count raw scripts or sound chunks as decoded assets. Optional
PNG output preserves room layer alpha, not a guessed scene composition.
The standalone scanner is a first-pass audit; native execution still required.

```powershell
$root = 'F:\Dev\SCUMMBUCKET\FIXTURE'
$game = Join-Path $root 'GAMES\MonkeyIsland2_DOS_VGA'
$stamp = [guid]::NewGuid().ToString('N')
python -B -m scummbucket.asset_coverage $game --output (Join-Path $root "REPORTS\M4-$stamp.json") --room-images (Join-Path $root "OUTPUT\M4-RoomLayers-$stamp")
```

The original game data and generated outputs remain outside Git.
