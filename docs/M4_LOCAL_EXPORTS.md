# M4 private export commands

Run in PowerShell with Python and Pillow installed. Keep the original archive,
ROMs and generated media under FIXTURE or the local tools directory.

```powershell
$root = 'F:\Dev\SCUMMBUCKET'
Set-Location "$root\SOURCE\ScummBucket-M4"
$game = "$root\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA"
$output = "$root\FIXTURE\OUTPUT"
$graphics = "$output\M4-graphics-delivery"
python -B -m scummbucket batch $game --output-dir $graphics
# After interruption, repeat with --resume and the same arguments.
```

The batch writes media under the room, object and font folders. The reported
batch JSON under `reports` contains counts and failures. A successful run
writes `portable/catalogue.json`. Reconcile totals against 110 room layers,
108 room masks, 1,047 object states, 929 object masks and eight fonts, and
distinguish fully transparent room layers from visible backgrounds. Font
exports include atlases, maps and applicable individual glyphs. Inventory
art can refer to an object state in another room. Dedicated inventory
browsing and thumbnail generation still require integration.

## Authored Woodtick panorama

This starter recipe uses archive palette cycles, a stateful Largo track
initialized before later selections, and two independently timed guest
tracks. Placements and timings are creative choices pending owner review.

```powershell
$woodtick = "$output\M4-Woodtick-authored"
New-Item -ItemType Directory -Path $woodtick -ErrorAction Stop | Out-Null
$largoStates = foreach ($pair in @(@(0,1), @(1000,4), @(4000,5))) {
    @{at_ms=$pair[0]; animation=$pair[1]; facing=180; tick_ms=125; position=@(365,128); depth=2; occlusion_mask='ZP01'}
}
$recipe = @{
    room=7; duration_ms=8000; camera=@(0,0); size=@(784,144)
    room_masks=@('ZP01'); palette_cycle=@{tick_ms=25; counter_delta=6}
    actors=@(
        @{id='largo'; costume=16; stateful=$true; states=@($largoStates)}
        @{id='guest-a'; costume=56; states=@(@{at_ms=0; animation=7; facing=180; tick_ms=110; position=@(240,126); loop=$true})}
        @{id='guest-b'; costume=76; states=@(@{at_ms=0; animation=6; facing=0; tick_ms=145; position=@(515,125); loop=$true})}
    )
}
$recipe | ConvertTo-Json -Depth 10 | Set-Content "$woodtick\recipe.json" -Encoding ASCII
python -B -m scummbucket scene compile $game --recipe "$woodtick\recipe.json" --output-dir "$woodtick\compiled"
if ($LASTEXITCODE) { throw 'Scene compilation failed' }
$scene = "$woodtick\compiled\scene.json"
python -B -m scummbucket scene validate $scene
python -B -m scummbucket scene render $scene --output-dir "$woodtick\stills" --fps 1
python -B -m scummbucket scene gif $scene --output "$woodtick\preview.gif" --fps 12 --loop
python -B -m scummbucket scene media-manifest $scene --catalogue "$graphics\portable\catalogue.json" --output-dir "$woodtick\package"
Invoke-Item "$woodtick\preview.gif"
```

Expect a recipe, compiled scene directory, eight 784 × 144 PNGs, a GIF,
and a ZIP with a media manifest. Check the local render for scenery,
occlusion and silhouettes before acceptance. The synthetic regression
exercises full-size compilation and export. Private execution of the
Room 7 starter recipe remains pending.

For more costume selections, inspect the supported animation and facing
pairs. Use an explicit initializing selection before stateful transitions.
Long stateful spans can use on-demand cursor tracks.

## Standalone costume library

The batch writes one transparent playback ZIP per usable direction.
Each ZIP stores the source COST and compact limb cursors. It does not
pre-render the joint animation period. A content-addressed run reuses
identical ZIPs and records empty or failed selections individually.
Choose a room palette explicitly. The preview uses that room's CLUT
and the costume's original color slots. The preview timing is an
authored setting, and the report records the full cursor period.

```powershell
$costumes = "$output\M4-costume-delivery"
python -B -m scummbucket.costume_batch $game --output-dir $costumes --palette-room 7
# To test a single costume before the full batch:
python -B -m scummbucket.costume_batch $game --output-dir "$output\M4-costume-16" --palette-room 7 --costume 16
```

Open the `costume-batch-*.json` report named by the command to find
playable ZIP paths and failure reasons. ZIPs run through `scene validate`,
`scene render` and `scene gif`. Add the corresponding
`costume-media-*.json` manifest to the portable catalogue pack command.
The command exits with status 2 when any selection fails while retaining
successful packages and their catalogue links.

If an animation depends on inherited limbs, pass an initializer file
using `--initializers`. The file is an array of selection overrides.
For example, this starts Largo's facing-180 animation 4 after selecting
animation 1 and advancing four ticks. Treat example timing as a preview
choice and check the actual rendered silhouette.

```json
[
  {"costume": 16, "animation": 4, "facing": 180,
   "steps": [{"animation": 1, "ticks": 4}]}
]
```

The 3,205 identified drawable selections are a reconciliation target.
The batch does not infer initializers for every animation or repair the
accepted Costume 129 truncated-cel exception.

```powershell
python -B -m scummbucket scene inspect-costume $game --costume 16
```

## Native audio budget queue

The following uses the 100 established capture budgets. Keep accepted
captures in their existing folders. Put the required MT-32 ROM pair in
the game folder or add the renderer's `--rom-dir` option.

```powershell
$renderer = "$root\TOOLS\ScummVM-MI2-Audio\scummvm-mi2-audio-hardware-v3.exe"
$runtime = 'C:\msys64\ucrt64\bin'
$jobs = Get-Content "$root\FIXTURE\REPORTS\M4-audio-control-flow-captures-20261202.json" -Raw | ConvertFrom-Json
$audioOut = "$output\M4-native-audio-delivery"
New-Item -ItemType Directory -Path $audioOut -Force | Out-Null
foreach ($job in $jobs.pending | Where-Object capture_budget) {
    $dest = Join-Path $audioOut ('{0:D3}-{1}' -f [int]$job.sound, $job.hardware)
    if (Test-Path $dest) { Write-Host "Verify existing job: $dest"; continue }
    python -B -m scummbucket.mi2_audio_render $game $renderer $dest --sound $job.sound --hardware $job.hardware --seconds $job.capture_budget.seconds --runtime-bin $runtime
    if ($LASTEXITCODE) { Write-Warning "Audio job failed: $dest" }
}
```

Successful jobs contain WAVs and manifests. Check the recorded rendition
and playback boundaries. Bounded previews, observed loops, and natural
endings are distinct. The eight Sound Blaster PCM assets are separate from
sequenced playback. Context-dependent cues can require a suitable save.

## Catalogue links and synthetic verification

```powershell
$graphicsManifest = Get-ChildItem $graphics -Filter 'graphics-media-*.json' | Sort-Object LastWriteTime | Select-Object -Last 1 -ExpandProperty FullName
python -B -m scummbucket.asset_media pack "$graphics\portable\catalogue.json" $graphicsManifest "$woodtick\package\media.json" --output "$output\M4-portable-delivery"
python -B -m scummbucket.asset_media validate "$output\M4-portable-delivery\catalogue.json"
python -B -m scummbucket.asset_media inventory "$output\M4-portable-delivery\catalogue.json"
python -B -m unittest discover -s tests -p test_m4_scene_acceptance.py -v
python -B -m unittest discover -s tests -p test_asset_media.py -v
```

Pass additional verified media manifests to the pack command as they become
available. The output catalogue includes links from manifests supplied to
that invocation. Synthetic pass counts, private output counts and owner
acceptance are separate evidence.
