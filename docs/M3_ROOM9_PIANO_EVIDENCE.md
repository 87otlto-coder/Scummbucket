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
