# Room 9 piano performance evidence

Read-only inspection of the original DOS VGA archive pair. The resource archive SHA-256 is ad045372e0d49626503bb50fca29a687ec8e01ef75d9b8bca702a366d143819e. Offsets below refer to decoded MONKEY2.001. No game assets are included.

| Evidence | Decoded observation |
| --- | --- |
| Room 9 OBCD names | Object 86 is named piano, object 89 is named Jojo. Their corresponding OBIM headers both declare zero image states. |
| Room 9 entry code at 690981 | A call to local script 217 occurs in a conditional path. |
| LSCR 217 from 702366 | Actor 10 receives immediate direction command 251, selecting old direction 3 (facing 0). Actor ops reset defaults, select COST 76, and ignore walk boxes. |
| LSCR 217 at 702376 | Actor 10 is put in room 9, then placed at (103, 118). |
| LSCR 217 at 702390 | Direct StartSound operand 162. |
| LSCR 217 at 702422 | Actor 10 starts animation 6. Animation 9 is also present at 702428, but the jump immediately after animation 6 skips it on that path. |
| DCOS 76 | Linked in room 9 at 754247, length 7038 bytes. Animation 6 facing 0 decodes as a 22-tick direct-cel cycle. Facing 180 decodes as 46 ticks. Animation 9 is a single pose in both directions. |
| Room 9 background | Room bitmap decodes to 320 x 144. ZP01 and ZP02 decode to 46080 binary samples each. |

The actor direction is decoded from the command operand. Its effective runtime direction after initialization remains to be verified. The archive evidence identifies the likely performance animation and anchor. It does not establish the elapsed time per animation tick, the cue-to-frame phase, or the palette and clipping state on the original performance path. The source also contains six object 87 image states. No relationship between those states and the piano performance is established.

Recheck the costume without exporting images:

```powershell
$archive = 'F:\Dev\SCUMMBUCKET\FIXTURE\GAMES\MonkeyIsland2_DOS_VGA'
python -B -m scummbucket scene inspect-costume $archive --costume 76
```

The runtime comparison should sample actor 10's effective facing, animation number, timing, palette overrides and clipping while sound 162 is active. Use those observations to distinguish authored scene timing from original script timing.

## Compare a captured limb trace

```powershell
python -B -m scummbucket scene verify-actor-trace $archive --trace $trace
```

The input JSON accepts costume, animation, facing and samples. Each sample contains a strictly increasing tick, nondecreasing time_ms and sixteen raw limb_positions. Tick zero is the first pose after the animation starts, before its first advancement. Count ticks independently at the animation advance call. The observed values are only comparison inputs. A mismatch returns exit code 2. The report also states how many unique predicted poses were sampled and whether any sample followed the first loop boundary. A zero-mismatch partial trace establishes agreement only at the sampled ticks.

This is a cursor comparison. It does not establish wall-clock cadence, audio phase, palette or pixel fidelity. A matched gameplay capture and timings remain necessary for those checks.

### Capture directly from an instrumented ScummVM build

Generate a new copy of actor.cpp from the prepared SCUMM v5 tree with tools/instrument_actor_trace.py. Its --room and --actor arguments select the capture target. Build ScummVM with the generated replacement translation unit. The probe emits SB-COST rows on animation start and after each animation advance. Use a capture that starts before the animation is triggered so tick zero is present.

```powershell
python -B -m scummbucket scene verify-actor-trace $archive --scummvm-log $log --room 9 --actor 10 --animation 6
```

With the same binary, the verifier can select any animation of the captured actor. For a different actor or room, regenerate the probe with that target. The log is compared directly. The sampled clock is recorded but is not used to predict limb positions.

### Headless actor comparison

The local diagnostic fixture loaded the existing Room 7 save, used ScummVM's debugger-style room entry to Room 9, and ran LSCR 217 if animation 6 had not started. This exercised original script and costume execution with a forced entry path. It did not reproduce the original gameplay trigger.

Generate the fixture translation unit from the prepared iMUSE source tree:

```powershell
python -B tools/instrument_actor_trace.py $scummSource $fixtureSource --room 9 --actor 10 --entry-room 7 --script 217 --animation 6
```

Link it alongside the instrumented actor translation unit and headless SDL surface object. Capture the console with tools/run_mi2_imuse.py using the Room 7 save, AdLib, and a nine-second deadline. Run the actor verifier against that console log.

The console SHA-256 for the verified local run is fe5c714243fe44c66f8e1bf07a1201bba4e4e29b7428e503337835474c9900e3. The verifier matched 76 samples, all 22 poses and the loop boundary, with zero limb-position mismatches. Effective facing was 0. The 75 advancement intervals ranged from 98 to 102 ms with a 100 ms median. The log records sound 162 starting on the same fixture path, without a shared sample clock for measuring audio phase. Palette, clipping, screen pixels, and the original gameplay trigger remain separate validation targets.

## Cross-room actor verification

Room 12 uses actor 8, COST 41, facing 180, and animation 6. Archive LSCR 203 assigns the costume and starts the animation, and the fixture confirmed those values. The same instrumentation generator and archive verifier used for Room 9 matched all 67 sampled ticks, all four poses, and repeated wraps with zero limb-position mismatches. The 66 observed tick intervals ranged from 98 to 101 ms with a 100 ms median.

Use the existing Room 7 save and generate probe source with --room 12 --actor 8. Generate the fixture trigger with --room 12 --actor 8 --entry-room 7 --script 203 --animation 6. For this run, the prepared SDL surface object failed to start with the dummy driver. Rebuilding the surface translation unit with an early return in internUpdateScreen resolved the startup failure. Actor instrumentation, fixture generator, costume decoding and the verifier needed no changes.

The successful capture is under FIXTURE/CAPTURES/MI2-Room12-ActorTrace-de5c4007fb4348e68aeb39d4a284c02f. The console SHA-256 is d2b9c3936996371d8df5f1111617876129e6d808b28a1909d987b1f5fcb5671f.

```powershell
python -B -m scummbucket scene verify-actor-trace $archive --scummvm-log $log --room 12 --actor 8 --animation 6
```

This extends the runtime cursor comparison to a different room and costume. The room's 320 x 144 background also decoded independently in memory. This run did not check compiled scene pixels, palettes, clipping, or a room with multiple actors.

## Three-actor staging recipe

The local review recipe is recipes/m3-room9-preview.json. It uses four complete
2.2-second performance cycles. Guest positions, phases and the COST 20 tick
interval are authored. COST 41's 100 ms tick is supported by the Room 12 trace.
The room background and ZP01 mask decode successfully. The selected guest cels
use 10 and 12 palette indices respectively, with identical RGB values in the
initial Room 9 and Room 12 CLUTs. Pose envelopes are within the 320 x 144 viewport
and have no actor-to-actor intersection. A read-only opaque pixel preflight
measured ZP01 clipping at approximately 1–5% for COST 41 and 18–20% for COST 20.
Effective gameplay palettes and overall composition still need visual review.

From the ScummBucket-M3 worktree:

```powershell
Set-Location 'F:\Dev\SCUMMBUCKET\SOURCE\ScummBucket-M3'
$root = 'F:\Dev\SCUMMBUCKET\FIXTURE'
$archive = Join-Path $root 'GAMES\MonkeyIsland2_DOS_VGA'
$out = Join-Path $root "OUTPUT\M3-Room9-$([guid]::NewGuid())"
python -B -m scummbucket scene compile $archive --recipe recipes/m3-room9-preview.json --output-dir $out
if ($LASTEXITCODE) { throw 'Room 9 compile failed' }
$scene = Join-Path $out 'scene.json'
python -B -m scummbucket scene gif $scene --output (Join-Path $out 'review.gif') --fps 10
```

Review Jojo's piano alignment, the two guest silhouettes and palettes, and
their relationship to the room's foreground. The staging recipe is silent and
uses the initial archive background. The milestone version still needs the
expanded cast, any visible object states required by the composition, and
the final local review.

### Audit placement across the timeline

```powershell
python -B -m scummbucket scene audit $scene --fps 20
```

This command uses the same draw order, scale and masks as the renderer. It
reports the maximum percentage of each entity's nontransparent pixels lost
to camera clipping, foreground masks and later opaque layers across the
sampled times. The percentages use the scaled sprite before clipping as
their denominator. They can peak at different times. Partially transparent
layers are excluded from the layer-loss metric. Sampling can miss short
poses, so increase the sample rate for faster animation.

In the three-actor preview, 176 samples at 20 fps showed no camera clipping
or loss to later layers. Peak foreground mask loss was 4.61% for COST 41 and
19.93% for COST 20. Every entity retained visible pixels in every sample.
These measurements support placement review. Checking readability, palette
and floor contact still requires visual inspection.

## Six-actor crowd preview

The 33-second recipes/m3-room9-crowd.json keeps the approved three actor
placements and adds three independently paced guest animations. The shot
uses the initial room background and is silent.

| Added COST | Directory room | Sequence and facing | Cycle ticks | Used palette indices with identical initial RGB |
| --- | --- | --- | --- | --- |
| 18 | 53 | 7 / 180 | 21 | 13 |
| 24 | 50 | 5 / 180 | 12 | 11 |
| 48 | 13 | 13 / 180 | 6 | 14 |

Directory room identifies archive storage. Guest timing, positions, phases
and cross-room casting are authored. The sequence numbers identify decoded
cycles. Their gameplay action semantics and effective runtime palettes
remain unverified.

The guest states for COST 18, 24 and 48 set base_animation to 1, 1 and 5
respectively to seed static limbs. A sequence updates the limbs named by
its mask and retains the other seeded limbs. An explicit clear still removes
its limb. Base selections are authored from compatible archive poses. COST 48 animation 8 explicitly clears the head limb. Animation 13 retains the head from base animation 5 across all six poses.

An in-memory occupancy check at 10 ms intervals found no viewport loss or
fully hidden frames. Peak background mask loss was 19.93% for COST 20.
COST 41 lost up to 27.44% to a later actor layer, and that layer ordering
also allows up to 0.80% of Jojo to be obscured. Review movement, floor contact,
palette and overlaps in the local GIF. The preview makes no seamless-loop claim.

```powershell
Set-Location 'F:\Dev\SCUMMBUCKET\SOURCE\ScummBucket-M3'
$root = 'F:\Dev\SCUMMBUCKET\FIXTURE'
$archive = Join-Path $root 'GAMES\MonkeyIsland2_DOS_VGA'
$out = Join-Path $root "OUTPUT\M3-Room9-Crowd-$([guid]::NewGuid())"
python -B -m scummbucket scene compile $archive --recipe recipes/m3-room9-crowd.json --output-dir $out
if ($LASTEXITCODE) { throw 'Crowd compile failed' }
$scene = Join-Path $out 'scene.json'
$gif = Join-Path $out 'review.gif'
python -B -m scummbucket scene gif $scene --output $gif --fps 15
if ($LASTEXITCODE) { throw 'Crowd preview failed' }
Write-Output $gif
Invoke-Item $gif
```
