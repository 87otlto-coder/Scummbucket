# Room kit audit, MI1 DOS VGA floppy (12 December 2026)

Generated with `python -m scummbucket room-kit-audit` on the owner's original files after this branch's fixes. Ids only, no game data. Every hit is *suggested* until compared with the original; see [ROOM_COMPILATION_AUDIT_20261212](ROOM_COMPILATION_AUDIT_20261212.md).

## monkey / dos-vga-floppy

### (a) Passes that do not repeat: resting piece

| Room | Spot (objects) | Rests on | Pass starts on | Returns to start |
| --- | --- | --- | --- | --- |
| 11 | 128, 129, 130, 131 | 131 | 128 | **no** |
| 11 | 133, 134, 135, 136, 137 | nothing (all hidden) | 133 | **no** |
| 12 | 145, 146, 147 | 147 | 145 | **no** |
| 12 | 153, 154, 155, 156 | 156 | 153 | **no** |
| 28 | 325, 326, 327 | 325 | 325 | yes |
| 28 | 341, 342, 343 | 341 | 341 | yes |
| 28 | 344, 345, 346 | 344 | 345 | **no** |
| 28 | 347, 348, 349 | 347 | 348 | **no** |
| 28 | 350, 351, 352 | 350 | 351 | **no** |
| 28 | 353, 354, 355 | 353 | 354 | **no** |
| 28 | 356, 357, 358 | 356 | 357 | **no** |
| 28 | 359, 360, 361 | 359 | 360 | **no** |
| 28 | 362, 363, 364 | 362 | 363 | **no** |
| 28 | 365, 366, 367 | 365 | 366 | **no** |
| 51 | 613, 614, 615 | 613 | 613 | yes |
| 76 | 796, 797 | nothing (all hidden) | 796 | **no** |
| 78 | 821, 829 | nothing (all hidden) | 821 | **no** |
| 78 | 822, 830 | nothing (all hidden) | 822 | **no** |
| 78 | 823, 831 | 823 | 823 | yes |
| 78 | 824, 832 | nothing (all hidden) | 824 | **no** |
| 78 | 825, 833 | nothing (all hidden) | 825 | **no** |
| 78 | 826, 834 | nothing (all hidden) | 826 | **no** |
| 78 | 827, 835 | nothing (all hidden) | 827 | **no** |
| 78 | 828, 836 | nothing (all hidden) | 828 | **no** |
| 86 | 873, 874, 875, 876, 877 | 877 | 873 | **no** |
| 86 | 878, 879, 880, 881, 882 | 882 | 878 | **no** |
| 89 | 283, 284, 287 | nothing (all hidden) | 283 | **no** |
| 89 | 285, 286, 288 | 288 | 285 | **no** |

### (b) Transparency outliers per room (counts in the transparency audit)

None.

### (c) Shown all the time, but a later or conditional script turns them on

| Room | Object | Name | Turned on by | Conditional |
| --- | --- | --- | --- | --- |
| 1 | 19 |  | room 1 entry | yes |
| 1 | 20 |  | room 1 entry | yes |
| 1 | 293 | bottle | room 1 entry | yes |
| 1 | 296 | note | room 1 entry | yes |
| 4 | 59 | dry river bed | global 44 | no |
| 5 | 43 |  | room 5 entry | yes |
| 5 | 68 | dry river bed | global 44 | no |
| 5 | 69 | pond | global 44 | no |
| 10 | 113 |  | global 149 | no |
| 11 | 952 |  | room 11 local 207 | yes |
| 12 | 148 |  | room 12 local 204; room 12 local 205 | no |
| 12 | 149 | nose | room 12 entry; room 12 local 204 | yes |
| 15 | 189 |  | global 44 | no |
| 15 | 193 | gunpowder | room 15 object 191 verbs; room 15 object 192 verbs | yes |
| 16 | 291 | note | room 16 local 202 | no |
| 19 | 261 | door | room 7 object 90 verbs | no |
| 19 | 263 |  | room 19 entry | yes |
| 25 | 303 | door | room 25 local 205 | no |
| 25 | 309 | bananas | room 25 object 309 verbs | no |
| 27 | 314 | door | global 102; room 25 local 205 | no |
| 27 | 316 | loose board | room 27 object 316 verbs | yes |
| 27 | 321 | banana picker | global 143 | yes |
| 30 | 404 | handle | room 30 local 203 | yes |
| 31 | 415 | cell | global 67 | yes |
| 31 | 420 |  | global 67 | yes |
| 31 | 421 |  | global 67 | yes |
| 31 | 422 |  | global 67 | yes |
| 31 | 423 |  | global 67 | yes |
| 37 | 478 |  | room 37 local 201 | no |
| 37 | 479 |  | room 37 local 201 | no |
| 37 | 480 |  | room 37 local 201 | no |
| 37 | 481 |  | room 37 local 201; room 37 local 204 | no |
| 37 | 487 | big wooden door | room 37 local 200 | yes |
| 39 | 501 |  | room 39 local 200; room 39 local 201 | yes |
| 39 | 503 |  | room 39 local 201 | yes |
| 39 | 504 |  | room 39 local 200 | yes |
| 39 | 505 |  | room 39 local 201 | yes |
| 39 | 506 |  | room 39 local 201 | yes |
| 39 | 507 | cave | room 39 local 200 | yes |
| 39 | 508 | cave | room 39 local 201 | yes |
| 39 | 509 | cave | room 39 local 200 | yes |
| 39 | 510 | cave | room 39 local 201 | yes |
| 39 | 511 |  | room 39 local 200; room 39 local 201 | yes |
| 39 | 513 |  | room 39 local 200 | yes |
| 39 | 514 |  | room 39 local 201 | yes |
| 39 | 515 |  | room 39 local 200 | yes |
| 39 | 516 |  | room 39 local 201 | yes |
| 39 | 517 |  | room 39 local 200 | yes |
| 39 | 518 |  | room 39 local 201 | yes |
| 39 | 519 |  | room 39 local 200 | yes |
| 39 | 520 |  | room 39 local 201 | yes |
| 39 | 521 |  | room 39 local 200; room 39 local 201 | yes |
| 39 | 523 |  | room 39 local 200 | yes |
| 39 | 524 |  | room 39 local 201 | yes |
| 39 | 525 |  | room 39 local 201 | yes |
| 39 | 526 | brain | room 39 local 200 | yes |
| 39 | 528 | heart | room 39 local 200 | yes |
| 39 | 529 | heart | room 39 local 201 | yes |
| 39 | 530 | eyes | room 39 local 200 | yes |
| 39 | 531 | eyes | room 39 local 201 | yes |
| 39 | 532 | face | room 39 local 201 | yes |
| 39 | 534 | eyeball | room 39 local 200 | yes |
| 39 | 536 | heads | room 39 local 200 | yes |
| 39 | 537 | heads | room 39 local 201 | yes |
| 39 | 539 | cluster of eyeballs | room 39 local 200 | yes |
| 39 | 541 | bloody hands | room 39 local 200; room 39 local 201 | yes |
| 39 | 543 | big nose | room 39 local 200 | yes |
| 39 | 544 | big nose | room 39 local 201 | yes |
| 39 | 545 | mushroom | room 39 local 200 | yes |
| 39 | 546 | mushroom | room 39 local 201 | yes |
| 39 | 547 |  | room 39 local 201 | yes |
| 39 | 549 |  | room 39 local 200 | yes |
| 39 | 551 |  | room 39 local 200; room 39 local 201 | yes |
| 39 | 553 |  | room 39 local 200; room 39 local 201 | yes |
| 39 | 555 |  | room 39 local 200 | yes |
| 39 | 556 |  | room 39 local 201 | yes |
| 39 | 557 |  | room 39 local 200 | yes |
| 39 | 558 |  | room 39 local 201 | yes |
| 39 | 559 |  | room 39 local 200 | yes |
| 39 | 560 |  | room 39 local 201 | yes |
| 39 | 561 |  | room 39 local 200 | yes |
| 39 | 562 |  | room 39 local 201 | yes |
| 39 | 563 |  | room 39 local 200 | yes |
| 39 | 565 |  | room 39 local 200 | yes |
| 39 | 566 |  | room 39 local 201 | yes |
| 40 | 567 |  | global 44 | no |
| 40 | 568 |  | global 44 | no |
| 40 | 569 |  | global 44 | no |
| 40 | 570 |  | global 44 | no |
| 40 | 571 |  | global 44 | no |
| 40 | 572 | hanging corpse | global 44 | no |
| 40 | 573 |  | global 44 | no |
| 40 | 574 |  | global 44 | no |
| 40 | 584 | unhealthy-looking man | global 44 | no |
| 41 | 902 |  | room 41 local 202 | yes |
| 42 | 950 | sword | room 42 entry; room 42 local 203 | yes |
| 43 | 592 | door | global 57 | yes |
| 45 | 967 |  | room 45 local 200 | yes |
| 50 | 612 |  | room 50 local 200 | no |
| 53 | 885 |  | global 1; room 53 local 203; room 53 local 210 | yes |
| 53 | 887 | broken window | room 53 local 215 | no |
| 53 | 996 |  | room 53 local 203 | no |
| 58 | 654 |  | room 58 entry | yes |
| 59 | 675 | boat | room 59 entry | yes |
| 59 | 682 | door | room 59 local 201 | yes |
| 59 | 907 | root beer | global 130 | no |
| 59 | 926 | pieces of eight | global 130 | no |
| 59 | 927 | pieces of eight | global 130 | no |
| 64 | 728 |  | room 64 local 200 | no |
| 64 | 730 |  | room 64 local 200 | no |
| 70 | 746 | ghost ship | room 70 entry | yes |
| 70 | 747 | ghost ship | room 70 entry | yes |
| 70 | 748 | ghost ship | room 70 entry | yes |
| 71 | 750 | door | room 77 object 803 verbs | yes |
| 73 | 762 | jug o'grog | room 73 local 200 | yes |
| 78 | 973 |  | room 78 entry | yes |
| 78 | 974 |  | room 78 entry | yes |
| 80 | 846 | cannon ball | room 80 local 200 | no |
| 80 | 848 | gunpowder | room 80 local 200 | no |
| 82 | 853 |  | global 90 | yes |
| 83 | 966 |  | room 83 local 204 | no |
| 86 | 883 |  | global 137; room 86 local 200 | no |

### (c) Objects animated by more than one script

| Room | Object | Scripts | Kit uses |
| --- | --- | --- | --- |
| 12 | 145 | room 12 local 202; room 12 local 203 | room 12 local 203 |
| 12 | 146 | room 12 local 202; room 12 local 203 | room 12 local 203 |
| 12 | 151 | global 91; room 12 local 200; room 12 local 201 | global 91 |
| 12 | 152 | global 91; room 12 local 200; room 12 local 201 | global 91 |
| 12 | 153 | global 91; room 12 local 200; room 12 local 201 | global 91 |
| 12 | 154 | global 91; room 12 local 200; room 12 local 201 | global 91 |
| 12 | 155 | global 91; room 12 local 200; room 12 local 201 | global 91 |
| 12 | 156 | global 91; room 12 local 200 | global 91 |
| 28 | 341 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 342 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 343 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 344 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 345 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 346 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 347 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 348 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 349 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 350 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 351 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 352 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 353 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 354 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 355 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 356 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 357 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 358 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 359 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 360 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 361 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 362 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 363 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 364 | room 28 local 208; room 28 local 209 | room 28 local 208 |
| 28 | 365 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 366 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 28 | 367 | room 28 local 208; room 28 local 209 | room 28 local 209 |
| 37 | 483 | room 37 local 201; room 37 local 205 | room 37 local 201 |
| 61 | 722 | global 113; global 136; global 58; global 61 | global 58 |

### (c) Sequences from different scripts visible together on overlapping areas

| Room | Objects | Scripts | First together at |
| --- | --- | --- | --- |
| 12 | 150, 155 | room 12 local 201; global 91 | 200 ms |
| 12 | 150, 156 | room 12 local 201; global 91 | 300 ms |
| 76 | 793, 796 | room 76 local 200; global 57 | 300 ms |
| 76 | 793, 797 | room 76 local 200; global 57 | 1100 ms |
| 76 | 794, 796 | room 76 local 200; global 57 | 0 ms |
| 76 | 794, 797 | room 76 local 200; global 57 | 3400 ms |
| 76 | 795, 796 | room 76 local 200; global 57 | 100 ms |
| 76 | 795, 797 | room 76 local 200; global 57 | 3500 ms |

### (d) Pieces of one spot visible at the same time

| Room | Spot (objects) | Visible together | At |
| --- | --- | --- | --- |
| 12 | 148, 149 | 148, 149 | 0 ms |
| 12 | 150, 151, 152 | 150, 152 | 200 ms |
| 37 | 484, 485 | 484, 485 | 0 ms |
| 39 | 501, 504, 505, 506, 562, 563, 565, 566 | 501, 504, 505, 506, 562, 563, 565, 566 | 0 ms |
| 39 | 503, 555, 556, 557, 558, 559, 560, 561 | 503, 555, 556, 557, 558, 559, 560, 561 | 0 ms |
| 39 | 507, 508 | 507, 508 | 0 ms |
| 39 | 509, 510, 523, 524, 525, 526, 528, 529, 530, 531, 532 | 509, 510, 523, 524, 525, 526, 528, 529, 530, 531, 532 | 0 ms |
| 39 | 511, 513, 514, 515, 516, 517, 518, 519, 520, 521 | 511, 513, 514, 515, 516, 517, 518, 519, 520, 521 | 0 ms |
| 39 | 534, 536, 537, 539, 541, 543, 544, 545, 546 | 534, 536, 537, 539, 541, 543, 544, 545, 546 | 0 ms |
| 39 | 551, 553 | 551, 553 | 0 ms |
| 58 | 638, 640, 642, 644, 646, 648, 650, 652, 654, 664 | 638, 640, 642, 644, 646, 648, 650, 652, 654, 664 | 0 ms |
| 58 | 639, 641, 645, 647, 649, 651, 653, 655 | 639, 641, 645, 647, 649, 651, 653, 655 | 0 ms |
| 58 | 656, 657, 658, 659, 660, 663 | 656, 657, 658, 659, 660, 663 | 0 ms |
| 58 | 666, 667 | 666, 667 | 0 ms |
| 89 | 283, 284, 287 | 283, 287 | 0 ms |

### (e) Draw order: static pieces the number order draws over script-drawn pieces

Only static pieces whose box lies *inside* a script-drawn piece's box move (the mug in the patron's box). Default now draws the static piece *below* these script-drawn pieces. Setting `draw_order="number"` restores the old order. Rooms not listed are unchanged.

| Room | Static piece | Name | Box | Now below |
| --- | --- | --- | --- | --- |
| 11 | 952 |  | [232, 32] [24, 16] | 132 |

### (e) Overlap that is not contained: order UNKNOWN, left as it was

A static piece drawn over a script-drawn piece it only partly covers (or that is smaller than it the other way round) may be deliberate foreground. Evidence does not settle it; the number order is kept.

| Room | Static piece | Name | Box | Drawn over |
| --- | --- | --- | --- | --- |
| 11 | 952 |  | [232, 32] [24, 16] | 133, 134, 135, 136, 137 |
| 31 | 421 |  | [56, 96] [8, 24] | 419 |
| 37 | 487 | big wooden door | [328, 16] [96, 104] | 484, 485, 486 |
| 50 | 612 |  | [104, 56] [80, 96] | 607, 608, 609, 610, 611 |
| 78 | 974 |  | [192, 88] [72, 32] | 827, 828, 835, 836 |
| 86 | 883 |  | [112, 64] [104, 80] | 873, 874, 875, 876, 877, 878, 879, 880, 881, 882 |

### (f) Objects the scripts hand away or pick up (hidden at the start)

Rule in `room_kit_ownership`. Before the rule these showed as permanent scenery whenever they had an image ("had image"); they now start hidden and a Workbench checkbox shows them.

| Room | Object | Name | Set by | Operation | Owner | Had image |
| --- | --- | --- | --- | --- | --- | --- |
| 28 | 373 | mug | global 119 | setOwnerOf | 0 | yes |
| 28 | 374 | mug | global 119 | setOwnerOf | 0 | yes |
| 28 | 375 | mug | global 119 | setOwnerOf | 0 | yes |
| 28 | 376 | mug | global 119 | setOwnerOf | 0 | yes |
| 28 | 377 | mug | global 119 | setOwnerOf | 0 | yes |
| 30 | 402 | sword | global 119 | setOwnerOf | 0 | yes |
| 30 | 410 | shovel | global 119 | setOwnerOf | 0 | yes |
| 41 | 331 | hunk of meat | global 119 | setOwnerOf | 0 | yes |
| 42 | 586 | fabulous idol | global 119 | setOwnerOf | 0 | yes |
| 53 | 630 | vase | global 119 | setOwnerOf | 0 | yes |

### (f) Ownership operations NOT applied (UNKNOWN: later in the story, boot warp table or player verbs)

| Room | Object | Name | Scripts |
| --- | --- | --- | --- |
| 7 | 80 | dusty book | global:global 1 pickupObject; verb:room 14 object 179 verbs setOwnerOf; verb:room 7 object 89 verbs pickupObject |
| 7 | 81 | feather pen | global:global 104 setOwnerOf; verb:room 14 object 179 verbs setOwnerOf |
| 7 | 87 | chest | verb:room 7 object 87 verbs setOwnerOf |
| 7 | 88 | ink | global:global 1 pickupObject |
| 7 | 91 | piece of paper | global:global 1 pickupObject; global:global 104 setOwnerOf; verb:room 14 object 179 verbs setOwnerOf; verb:room 7 object 83 verbs pickupObject |
| 7 | 92 | bookmark | global:global 104 setOwnerOf; verb:room 14 object 179 verbs setOwnerOf; verb:room 7 object 80 verbs pickupObject |
| 7 | 904 | cinnamon sticks | global:global 1 pickupObject; global:global 104 setOwnerOf; verb:room 7 object 83 verbs pickupObject |
| 8 | 95 | giant piece of rope | global:global 1 pickupObject; global:global 104 setOwnerOf; verb:room 19 object 260 verbs setOwnerOf |
| 8 | 108 | fine wine | global:global 1 pickupObject; global:global 104 setOwnerOf; verb:room 8 object 96 verbs pickupObject |
| 14 | 175 | small key | global:global 1 pickupObject; global:global 104 setOwnerOf; verb:room 14 object 182 verbs pickupObject; verb:room 14 object 182 verbs setOwnerOf |
| 14 | 182 | cereal | global:global 1 pickupObject; global:global 104 setOwnerOf |
| 14 | 183 | pot | global:global 1 pickupObject; global:global 104 setOwnerOf |
| 14 | 951 | flaming mass | global:global 1 pickupObject; global:global 104 setOwnerOf; verb:room 14 object 179 verbs pickupObject; verb:room 14 object 179 verbs setOwnerOf |
| 15 | 163 | rock on top of note | global:global 164 pickupObject |
| 18 | 253 | oars | global:global 1 pickupObject; local:room 20 local 200 setOwnerOf; verb:room 18 object 253 verbs pickupObject |
| 20 | 273 | banana | global:global 1 pickupObject; verb:room 20 object 273 verbs pickupObject; verb:room 20 object 278 verbs pickupObject |
| 27 | 317 | skull | verb:room 27 object 317 verbs pickupObject |
| 27 | 321 | banana picker | global:global 93 setOwnerOf; local:room 27 local 200 setOwnerOf |
| 29 | 391 | chicken | global:global 1 pickupObject; verb:room 14 object 176 verbs setOwnerOf |
| 40 | 582 | rope | global:global 1 pickupObject; verb:room 40 object 582 verbs pickupObject |
| 41 | 333 | pot | global:global 1 pickupObject; local:room 51 local 203 setOwnerOf; verb:room 41 object 333 verbs pickupObject |
| 41 | 378 | fish | global:global 1 pickupObject; local:room 41 local 213 setOwnerOf; local:room 41 local 214 setOwnerOf; local:room 57 local 204 setOwnerOf |
| 59 | 800 | magnetic compass | global:global 1 pickupObject; global:global 56 pickupObject |
| 59 | 907 | root beer | verb:room 59 object 907 verbs pickupObject |
| 69 | 738 | wimpy little idol | global:global 1 pickupObject; local:room 25 local 205 setOwnerOf |
| 72 | 759 | key | local:room 72 local 202 pickupObject |
| 75 | 780 | ghost feather | local:room 75 local 204 pickupObject |
| 75 | 783 | voodoo root | global:global 1 pickupObject; global:global 130 setOwnerOf; verb:room 75 object 781 verbs pickupObject |
| 80 | 842 | rope | global:global 1 pickupObject; verb:room 80 object 842 verbs pickupObject |
| 80 | 843 | spyglass | global:global 1 pickupObject; verb:room 80 object 843 verbs pickupObject |

