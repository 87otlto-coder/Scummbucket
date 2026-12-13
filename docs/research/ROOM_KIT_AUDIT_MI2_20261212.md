# Room kit audit, MI2 DOS VGA (12 December 2026)

Generated with `python -m scummbucket room-kit-audit` on the owner's original files after this branch's fixes. Ids only, no game data. Every hit is *suggested* until compared with the original; see [ROOM_COMPILATION_AUDIT_20261212](ROOM_COMPILATION_AUDIT_20261212.md).

## monkey2 / dos-vga

### (a) Passes that do not repeat: resting piece

| Room | Spot (objects) | Rests on | Pass starts on | Returns to start |
| --- | --- | --- | --- | --- |
| 9 | 77, 84 | nothing (all hidden) | 77 | **no** |
| 105 | 1137, 1139, 1142 | 1137, 1139, 1142 | 1139 | **no** |
| 107 | 1147, 1150 | nothing (all hidden) | 1147 | **no** |
| 107 | 1148, 1152 | nothing (all hidden) | 1148 | **no** |

### (b) Transparency outliers per room (counts in the transparency audit)

- Room 9: objects 74, 77, 84 (mixed_strip_transparency, mostly_see_through, transparent_index_heavy)
- Room 14: objects 132, 133, 134, 135 (mostly_see_through, transparent_index_heavy)
- Room 17: objects 180, 181 (mostly_see_through, transparent_index_heavy)
- Room 18: objects 184 (mixed_strip_transparency)
- Room 20: objects 209 (mostly_see_through, transparent_index_heavy)
- Room 21: objects 214 (mostly_see_through, transparent_index_heavy)
- Room 22: objects 240 (mixed_strip_transparency)
- Room 28: objects 269, 271 (mixed_strip_transparency, mostly_see_through, transparent_index_heavy)
- Room 29: objects 281, 282, 284, 285 (mostly_see_through, transparent_index_heavy)
- Room 32: objects 320, 327, 328, 330, 333, 334, 335, 336, 337, 338, 339, 340 … (mixed_strip_transparency, transparent_index_heavy)
- Room 33: objects 355 (mostly_see_through, transparent_index_heavy)
- Room 34: objects 358 (mostly_see_through, transparent_index_heavy)
- Room 38: objects 380, 381, 382, 383, 384 (mostly_see_through, transparent_index_heavy)
- Room 39: objects 397, 416, 417, 418, 419, 420, 421 (mostly_see_through, transparent_index_heavy)
- Room 43: objects 440, 446 (mostly_see_through, transparent_index_heavy)
- Room 44: objects 447, 448, 449, 450, 451, 452, 453, 454, 455, 456, 457, 458 … (mixed_strip_transparency, mostly_see_through, transparent_index_heavy)
- Room 47: objects 485, 486, 487, 490, 491, 492, 493, 500, 501, 502, 503, 504 … (mostly_see_through, transparent_index_heavy)
- Room 48: objects 514, 546 (mostly_see_through, transparent_index_heavy)
- Room 55: objects 615, 616, 619, 620, 621, 622, 625, 626, 629, 632, 635, 638 … (mostly_see_through, transparent_index_heavy)
- Room 60: objects 668, 669, 670, 671, 672, 673, 674, 675, 677, 678, 680, 682 … (mixed_strip_transparency, transparent_index_heavy)
- Room 66: objects 706, 708 (mostly_see_through, transparent_index_heavy)
- Room 69: objects 709, 710, 711, 712, 713, 714, 715 (mostly_see_through, transparent_index_heavy)
- Room 72: objects 731, 732, 733, 734, 735, 736, 737, 738, 739, 740 (mostly_see_through, transparent_index_heavy)
- Room 79: objects 768, 769, 770, 771, 773, 775 (mixed_strip_transparency, transparent_index_heavy)
- Room 85: objects 785 (mostly_see_through, transparent_index_heavy)
- Room 86: objects 808 (mostly_see_through, transparent_index_heavy)
- Room 87: objects 811 (mostly_see_through, transparent_index_heavy)
- Room 88: objects 813, 816, 817 (mixed_strip_transparency, mostly_see_through, transparent_index_heavy)
- Room 90: objects 834 (mixed_strip_transparency)
- Room 91: objects 858 (mostly_see_through, transparent_index_heavy)
- Room 93: objects 872, 873, 875, 876, 877, 878, 879, 880, 881, 882, 883, 884 … (mostly_see_through, transparent_index_heavy)
- Room 95: objects 1037, 1038, 1039, 1040 (transparent_index_heavy)
- Room 97: objects 1048, 1058, 1063, 1064 (mostly_see_through, transparent_index_heavy)
- Room 98: objects 1075, 1076 (mostly_see_through, transparent_index_heavy)
- Room 99: objects 1077, 1078, 1080, 1081, 1082, 1083, 1084 (mostly_see_through, transparent_index_heavy)
- Room 100: objects 1085, 1086, 1087, 1088, 1089, 1090, 1091, 1092, 1093, 1094, 1095, 1096 … (mixed_strip_transparency, mostly_see_through, transparent_index_heavy)
- Room 101: objects 1099, 1100, 1101, 1102, 1103 (mixed_strip_transparency, mostly_see_through, transparent_index_heavy)
- Room 102: objects 1104, 1105, 1106, 1107, 1108, 1109, 1110, 1111, 1112, 1113, 1114, 1115 (mostly_see_through, transparent_index_heavy)
- Room 103: objects 1116, 1117, 1118, 1119, 1120, 1121, 1122, 1123, 1124, 1126, 1127, 1128 … (mixed_strip_transparency, mostly_see_through, transparent_index_heavy)
- Room 104: objects 1134, 1135, 1136 (mostly_see_through, transparent_index_heavy)
- Room 105: objects 1137, 1138, 1139, 1140, 1141, 1142 (mostly_see_through, transparent_index_heavy)
- Room 106: objects 1143, 1144, 1145 (mostly_see_through, transparent_index_heavy)
- Room 107: objects 1146, 1147, 1148, 1149, 1150, 1151, 1152, 1153 (mostly_see_through, transparent_index_heavy)

### (c) Shown all the time, but a later or conditional script turns them on

| Room | Object | Name | Turned on by | Conditional |
| --- | --- | --- | --- | --- |
| 4 | 23 | Fink | room 4 local 200 | no |
| 4 | 24 | Bart | room 4 local 200 | no |
| 4 | 26 | stick | room 4 entry; room 4 object 26 verbs | yes |
| 7 | 57 |  | room 14 local 211; room 7 entry | yes |
| 8 | 66 | monocle | room 8 local 201; room 8 local 205; room 8 local 208 | yes |
| 8 | 69 |  | room 8 local 201 | yes |
| 8 | 70 | hastily scratched message | room 8 local 201 | yes |
| 9 | 74 | spit dripping down wall | global 70 | yes |
| 9 | 88 | advertisement | room 9 entry | yes |
| 12 | 100 | door | global 53; room 13 local 200; room 13 local 213 | yes |
| 13 | 108 | door | global 53; room 13 entry; room 13 local 200; room 13 local 213 | yes |
| 13 | 111 | laundry claim ticket | room 13 entry; room 13 local 213 | yes |
| 13 | 120 | shakey bucket on door jamb | room 13 local 207 | yes |
| 13 | 121 | clean, white, folded shirt | room 13 entry | yes |
| 14 | 124 | bucket | room 14 entry | yes |
| 14 | 133 | stick | room 14 local 215 | yes |
| 14 | 134 | string | room 14 object 133 verbs | yes |
| 17 | 180 |  | global 53; room 17 local 202 | yes |
| 17 | 181 |  | room 17 local 202 | no |
| 19 | 199 |  | global 99; room 19 local 203 | yes |
| 20 | 205 |  | room 20 local 209 | no |
| 20 | 207 |  | room 20 local 209 | no |
| 20 | 208 |  | room 20 local 209 | no |
| 20 | 209 |  | room 20 local 207 | no |
| 22 | 240 |  | room 22 entry | yes |
| 24 | 246 |  | room 24 local 200 | no |
| 27 | 256 | door | global 48 | no |
| 29 | 275 | door | global 48 | no |
| 29 | 276 | cell door | global 48; room 29 entry; room 29 object 276 verbs; room 29 object 281 verbs | yes |
| 29 | 278 | bone | room 29 local 203 | no |
| 29 | 284 | stick | room 29 local 202 | yes |
| 29 | 285 | bone | room 29 local 203 | no |
| 29 | 287 | gorilla envelope | room 29 entry | yes |
| 29 | 289 | vanilla envelope | global 1; global 78 | yes |
| 32 | 326 |  | room 32 local 205 | yes |
| 32 | 328 |  | room 32 local 201 | yes |
| 32 | 329 |  | room 32 local 201 | yes |
| 32 | 330 |  | room 32 local 201 | yes |
| 33 | 351 | wheel | room 33 entry; room 33 local 200; room 33 local 203; room 33 local 204 | yes |
| 38 | 380 |  | global 159 | yes |
| 38 | 381 |  | global 159 | yes |
| 38 | 383 |  | global 159 | no |
| 38 | 384 |  | global 159 | no |
| 39 | 389 | mirror frame | room 39 object 389 verbs | yes |
| 39 | 391 | mug o' grog | room 39 entry; room 39 local 206 | yes |
| 39 | 409 | mug o' grog | room 39 entry; room 39 local 206 | yes |
| 39 | 410 |  | global 159 | yes |
| 39 | 411 |  | global 159 | yes |
| 39 | 412 |  | global 159 | yes |
| 39 | 413 |  | global 159 | yes |
| 39 | 414 |  | global 159 | yes |
| 39 | 415 |  | global 159 | yes |
| 39 | 416 |  | global 159 | yes |
| 39 | 417 |  | global 159 | yes |
| 39 | 418 |  | global 159 | yes |
| 39 | 419 |  | global 159 | yes |
| 39 | 420 |  | global 159 | yes |
| 39 | 421 |  | global 159 | yes |
| 41 | 428 | gate | room 41 entry; room 41 object 428 verbs | yes |
| 43 | 437 | door | global 48; room 42 object 432 verbs | no |
| 44 | 447 |  | global 48; room 44 local 201 | yes |
| 44 | 449 |  | global 48 | yes |
| 44 | 450 |  | global 48 | yes |
| 44 | 451 |  | global 48 | yes |
| 44 | 452 |  | global 48; room 44 entry; room 44 local 201 | yes |
| 44 | 453 |  | global 48; room 44 entry; room 44 local 201 | yes |
| 44 | 454 |  | room 44 local 201 | yes |
| 44 | 457 |  | global 48 | yes |
| 44 | 458 |  | global 48 | yes |
| 44 | 459 |  | global 48; room 44 local 201 | yes |
| 44 | 460 |  | global 48; room 44 local 201 | yes |
| 46 | 483 | cannon | room 46 entry; room 46 local 214 | yes |
| 47 | 490 |  | room 47 local 200 | no |
| 47 | 493 |  | room 47 local 203 | no |
| 47 | 500 |  | room 47 local 200 | no |
| 47 | 502 |  | room 47 local 200 | no |
| 47 | 503 |  | room 47 local 200; room 47 local 205; room 47 local 217 | yes |
| 47 | 504 |  | room 47 local 200 | no |
| 47 | 505 |  | room 47 local 200; room 47 local 205; room 47 local 217 | yes |
| 47 | 506 |  | room 47 local 200 | no |
| 47 | 509 |  | room 47 local 200; room 47 local 212; room 47 local 217 | no |
| 47 | 510 |  | room 47 local 200; room 47 local 212; room 47 local 217 | no |
| 47 | 511 |  | room 47 local 200; room 47 local 212; room 47 local 217 | no |
| 48 | 514 | mirror | room 48 local 202 | yes |
| 48 | 515 | sign | room 48 local 201; room 48 local 202 | yes |
| 55 | 615 | party guests | room 55 local 209 | no |
| 55 | 616 |  | room 55 local 200 | no |
| 55 | 618 |  | room 55 local 200; room 55 local 202; room 55 local 212; room 55 local 213 | yes |
| 55 | 619 |  | room 55 local 200 | no |
| 55 | 621 |  | room 55 local 200; room 55 local 201; room 55 local 212; room 55 local 213 | yes |
| 55 | 622 |  | room 55 local 200 | no |
| 55 | 624 |  | room 55 local 200; room 55 local 203; room 55 local 212; room 55 local 213 | yes |
| 55 | 625 |  | room 55 local 200 | no |
| 55 | 626 |  | room 55 local 200 | no |
| 55 | 627 |  | room 55 local 200; room 55 local 204; room 55 local 212; room 55 local 213 | yes |
| 55 | 628 |  | room 55 local 200; room 55 local 204; room 55 local 212; room 55 local 213 | yes |
| 55 | 629 |  | room 55 local 200 | no |
| 55 | 630 |  | room 55 local 200; room 55 local 205; room 55 local 212; room 55 local 213 | yes |
| 55 | 631 |  | room 55 local 200; room 55 local 205; room 55 local 212; room 55 local 213 | yes |
| 55 | 632 |  | room 55 local 200 | no |
| 55 | 633 |  | room 55 local 200; room 55 local 206; room 55 local 212; room 55 local 213 | yes |
| 55 | 635 |  | room 55 local 200 | no |
| 55 | 636 |  | room 55 local 200; room 55 local 207; room 55 local 212; room 55 local 213 | yes |
| 55 | 637 |  | room 55 local 200; room 55 local 207; room 55 local 212; room 55 local 213 | yes |
| 55 | 638 |  | room 55 local 207; room 55 local 212; room 55 local 213; room 55 local 217 | yes |
| 55 | 647 |  | room 55 local 200 | no |
| 56 | 649 | window | global 139 | no |
| 60 | 669 | hole | global 1; room 60 local 209 | yes |
| 60 | 690 | broken oar | room 60 local 210 | no |
| 61 | 694 | door | room 61 local 200 | no |
| 62 | 701 |  | room 62 local 201 | yes |
| 65 | 703 |  | global 58 | yes |
| 66 | 704 | monkey head | room 66 local 202 | yes |
| 66 | 708 | monkey head | room 66 local 206 | yes |
| 69 | 709 |  | room 69 local 200 | yes |
| 69 | 710 |  | room 69 local 200 | yes |
| 69 | 711 |  | room 69 local 200 | yes |
| 69 | 712 |  | room 69 local 200 | yes |
| 69 | 715 |  | room 69 local 200 | yes |
| 75 | 757 |  | room 75 local 200 | no |
| 75 | 758 |  | room 75 local 200 | no |
| 75 | 759 |  | room 75 local 200 | no |
| 79 | 772 | pan | room 79 entry; room 79 local 211 | yes |
| 79 | 773 | shield | room 79 local 211 | yes |
| 79 | 776 |  | room 79 local 217 | no |
| 81 | 780 |  | room 81 local 206 | no |
| 85 | 789 | barrel | room 85 local 212 | no |
| 86 | 806 |  | global 165; global 83 | no |
| 88 | 816 | lever | room 88 local 202 | yes |
| 88 | 818 |  | room 88 entry; room 88 local 200 | yes |
| 88 | 820 | door | room 88 entry | yes |
| 89 | 822 | door | room 88 object 813 verbs; room 88 object 820 verbs | yes |
| 91 | 858 | coin | room 91 local 202 | no |
| 93 | 872 | door | room 93 local 200 | yes |
| 93 | 873 | door | room 93 local 200 | yes |
| 93 | 874 | door | room 93 local 200 | yes |
| 93 | 875 | hole | room 93 local 200 | yes |
| 93 | 876 | light switch | room 93 local 200 | yes |
| 93 | 878 | floor indicator | room 93 local 200 | yes |
| 93 | 879 |  | room 93 local 200 | yes |
| 93 | 880 |  | room 93 local 200 | yes |
| 93 | 881 |  | room 93 local 200 | yes |
| 93 | 882 |  | room 93 local 200 | yes |
| 93 | 883 |  | room 93 local 200 | yes |
| 93 | 884 |  | room 93 local 200 | yes |
| 93 | 885 |  | room 93 local 200 | yes |
| 93 | 886 |  | room 93 local 200 | yes |
| 93 | 887 |  | room 93 local 200 | yes |
| 93 | 888 |  | room 93 local 200 | yes |
| 93 | 889 | plaque | room 93 local 200 | yes |
| 93 | 890 | call button | room 93 local 200 | yes |
| 93 | 891 | smashed-up treasure chest | room 93 local 200 | yes |
| 93 | 892 | ticket | room 93 local 200 | yes |
| 93 | 893 | arrow | room 93 local 200 | yes |
| 93 | 894 | arrow | room 93 local 200 | yes |
| 97 | 1045 | box | room 97 entry; room 97 local 211; room 97 object 1045 verbs; room 97 object 1046 verbs | yes |
| 97 | 1048 | call box | room 97 entry; room 97 local 202 | yes |
| 97 | 1049 | bag | room 97 entry; room 97 local 208 | yes |
| 97 | 1058 | box | room 97 entry; room 97 local 208 | yes |
| 97 | 1064 |  | room 97 entry | yes |
| 97 | 1067 |  | room 97 entry | yes |
| 98 | 1075 |  | room 98 entry | yes |
| 98 | 1076 |  | room 98 entry | yes |
| 99 | 1077 |  | room 97 entry | yes |
| 99 | 1078 |  | room 97 entry | yes |
| 99 | 1079 |  | room 97 entry; room 98 entry | yes |
| 99 | 1080 |  | room 96 entry; room 97 entry; room 98 entry | yes |
| 99 | 1081 |  | room 96 entry; room 97 entry; room 98 entry | yes |
| 99 | 1082 |  | room 97 entry; room 98 entry | yes |
| 99 | 1083 |  | room 97 entry; room 98 entry | yes |
| 100 | 1087 |  | room 96 entry; room 97 entry | yes |
| 100 | 1090 |  | room 96 entry; room 97 entry | yes |
| 100 | 1091 |  | room 97 entry | yes |
| 100 | 1092 |  | room 97 entry; room 98 entry | yes |
| 100 | 1093 |  | room 98 entry | yes |
| 100 | 1096 |  | room 97 local 202 | no |
| 100 | 1098 |  | room 97 local 202; room 97 local 213 | no |
| 101 | 1099 |  | room 97 entry | yes |
| 101 | 1100 |  | room 96 entry | yes |
| 101 | 1101 |  | room 96 entry | yes |
| 101 | 1102 |  | room 97 entry | yes |
| 101 | 1103 |  | room 97 entry | yes |
| 102 | 1104 |  | room 96 entry; room 97 entry; room 98 entry | yes |
| 102 | 1105 |  | room 97 entry | yes |
| 102 | 1106 |  | room 97 entry | yes |
| 102 | 1107 |  | room 98 entry | yes |
| 102 | 1108 |  | room 97 entry; room 98 entry | yes |
| 102 | 1109 |  | room 97 entry; room 98 entry | yes |
| 102 | 1111 |  | room 97 entry; room 98 entry | yes |
| 102 | 1112 |  | room 97 entry | yes |
| 102 | 1113 |  | room 98 entry | yes |
| 102 | 1114 |  | room 97 entry | yes |
| 102 | 1115 |  | room 97 entry | yes |
| 103 | 1116 |  | global 52 | no |
| 103 | 1117 |  | global 52 | no |
| 103 | 1118 |  | global 52 | no |
| 103 | 1119 |  | global 52 | no |
| 103 | 1120 |  | global 52 | no |
| 103 | 1121 |  | global 52 | no |
| 103 | 1122 |  | global 52 | no |
| 103 | 1123 |  | global 52 | no |
| 103 | 1124 |  | global 52 | no |
| 103 | 1125 |  | global 52 | no |
| 103 | 1126 |  | global 52 | no |
| 103 | 1127 |  | global 52 | no |
| 103 | 1128 |  | global 52 | no |
| 103 | 1129 |  | global 52 | no |
| 103 | 1130 |  | global 52 | no |
| 103 | 1131 |  | global 52 | no |
| 103 | 1132 |  | global 52 | no |
| 103 | 1133 |  | global 52 | no |
| 105 | 1137 |  | room 19 local 205; room 19 local 206 | no |
| 108 | 1156 |  | global 130; global 131 | yes |
| 108 | 1157 |  | global 130; global 131 | yes |

### (c) Objects animated by more than one script

| Room | Object | Scripts | Kit uses |
| --- | --- | --- | --- |
| 28 | 266 | room 28 local 201; room 28 local 203 | room 28 local 201 |
| 43 | 445 | room 43 local 202; room 43 local 203; room 43 local 204 | room 43 local 204 |
| 51 | 589 | room 51 local 202; room 51 local 203 | room 51 local 202 |
| 55 | 617 | room 55 local 202; room 55 local 221 | room 55 local 202 |

### (c) Sequences from different scripts visible together on overlapping areas

| Room | Objects | Scripts | First together at |
| --- | --- | --- | --- |
| 28 | 266, 273 | room 28 local 201; room 28 local 203 | 0 ms |
| 43 | 445, 446 | room 43 local 204; room 43 local 202 | 0 ms |
| 44 | 448, 465 | global 48; room 44 local 201 | 0 ms |
| 44 | 448, 466 | global 48; room 44 local 201 | 1200 ms |
| 44 | 455, 465 | global 48; room 44 local 201 | 0 ms |
| 44 | 455, 466 | global 48; room 44 local 201 | 1200 ms |
| 44 | 456, 465 | global 48; room 44 local 201 | 0 ms |
| 44 | 456, 466 | global 48; room 44 local 201 | 1200 ms |
| 47 | 491, 492 | room 47 local 214; room 47 local 204 | 0 ms |
| 47 | 491, 507 | room 47 local 214; room 47 local 213 | 0 ms |
| 47 | 492, 507 | room 47 local 204; room 47 local 213 | 0 ms |
| 47 | 501, 508 | room 47 local 214; room 47 local 215 | 0 ms |

### (d) Pieces of one spot visible at the same time

| Room | Spot (objects) | Visible together | At |
| --- | --- | --- | --- |
| 9 | 77, 84 | 77, 84 | 0 ms |
| 88 | 813, 818 | 813, 818 | 0 ms |
| 105 | 1137, 1139, 1142 | 1137, 1139 | 0 ms |
| 107 | 1147, 1150 | 1147, 1150 | 0 ms |
| 107 | 1148, 1152 | 1148, 1152 | 0 ms |

### (e) Draw order: static pieces the number order draws over script-drawn pieces

Only static pieces whose box lies *inside* a script-drawn piece's box move (the mug in the patron's box). Default now draws the static piece *below* these script-drawn pieces. Setting `draw_order="number"` restores the old order. Rooms not listed are unchanged.

| Room | Static piece | Name | Box | Now below |
| --- | --- | --- | --- | --- |
| 14 | 133 | stick | [120, 112] [8, 16] | 131 |
| 44 | 454 |  | [120, 64] [24, 16] | 448 |
| 44 | 457 |  | [88, 64] [80, 64] | 455 |
| 44 | 459 |  | [112, 80] [16, 32] | 448, 455, 456 |
| 44 | 460 |  | [168, 72] [8, 32] | 455, 456 |
| 44 | 463 |  | [120, 72] [16, 32] | 448, 455, 456 |
| 44 | 464 |  | [176, 80] [8, 16] | 455, 456 |
| 88 | 818 |  | [104, 48] [96, 72] | 813 |
| 88 | 820 | door | [128, 56] [48, 64] | 813 |
| 100 | 1098 |  | [0, 0] [32, 24] | 1097 |

### (e) Overlap that is not contained: order UNKNOWN, left as it was

A static piece drawn over a script-drawn piece it only partly covers (or that is smaller than it the other way round) may be deliberate foreground. Evidence does not settle it; the number order is kept.

| Room | Static piece | Name | Box | Drawn over |
| --- | --- | --- | --- | --- |
| 14 | 133 | stick | [120, 112] [8, 16] | 132 |
| 14 | 134 | string | [120, 112] [40, 16] | 131, 132 |
| 28 | 269 | fishing pole | [168, 48] [128, 80] | 266 |
| 29 | 284 | stick | [192, 120] [24, 8] | 281 |
| 44 | 449 |  | [96, 48] [104, 88] | 448 |
| 44 | 450 |  | [88, 40] [112, 96] | 448 |
| 44 | 451 |  | [88, 48] [112, 96] | 448 |
| 44 | 452 |  | [88, 48] [112, 80] | 448 |
| 44 | 453 |  | [96, 112] [32, 32] | 448 |
| 44 | 457 |  | [88, 64] [80, 64] | 448, 456 |
| 44 | 458 |  | [80, 88] [80, 48] | 448, 455, 456 |
| 44 | 462 |  | [104, 56] [96, 72] | 448, 455, 456 |
| 47 | 490 |  | [368, 72] [24, 40] | 487 |
| 47 | 493 |  | [376, 80] [24, 24] | 492 |
| 47 | 506 |  | [344, 80] [32, 32] | 487, 492 |
| 47 | 509 |  | [296, 72] [32, 24] | 508 |
| 47 | 511 |  | [344, 80] [32, 16] | 492, 507 |
| 55 | 618 |  | [48, 88] [24, 24] | 617 |
| 55 | 621 |  | [96, 64] [24, 24] | 620 |
| 55 | 624 |  | [16, 96] [24, 24] | 623 |
| 55 | 625 |  | [8, 104] [32, 32] | 623 |
| 55 | 635 |  | [256, 88] [32, 40] | 634 |
| 55 | 636 |  | [248, 64] [40, 32] | 634 |
| 55 | 637 |  | [248, 72] [16, 32] | 634 |
| 69 | 715 |  | [0, 16] [304, 152] | 713, 714 |
| 87 | 811 | treasure chest | [184, 72] [40, 24] | 810 |
| 88 | 816 | lever | [96, 80] [24, 32] | 813 |
| 93 | 878 | floor indicator | [136, 40] [40, 16] | 877 |
| 93 | 879 |  | [40, 72] [240, 40] | 877 |
| 93 | 886 |  | [80, 80] [40, 40] | 877 |
| 93 | 888 |  | [112, 80] [120, 40] | 877 |
| 93 | 889 | plaque | [200, 64] [16, 8] | 877 |
| 93 | 890 | call button | [96, 64] [24, 24] | 877 |
| 93 | 891 | smashed-up treasure chest | [64, 104] [88, 24] | 877 |
| 93 | 892 | ticket | [96, 104] [16, 16] | 877 |

### (f) Objects the scripts hand away or pick up (hidden at the start)

Rule in `room_kit_ownership`. Before the rule these showed as permanent scenery whenever they had an image ("had image"); they now start hidden and a Workbench checkbox shows them.

| Room | Object | Name | Set by | Operation | Owner | Had image |
| --- | --- | --- | --- | --- | --- | --- |

### (f) Ownership operations NOT applied (UNKNOWN: later in the story, boot warp table or player verbs)

| Room | Object | Name | Scripts |
| --- | --- | --- | --- |
| 7 | 45 | shovel | global:global 1 pickupObject; verb:room 7 object 46 verbs pickupObject |
| 8 | 66 | monocle | global:global 1 pickupObject; local:room 8 local 204 setOwnerOf; verb:room 22 object 239 verbs setOwnerOf |
| 9 | 74 | spit dripping down wall | global:global 1 pickupObject |
| 9 | 77 | green drink | global:global 1 pickupObject |
| 9 | 84 | empty drinking mug | global:global 1 pickupObject; local:room 9 local 202 setOwnerOf; local:room 9 local 219 setOwnerOf; verb:room 9 object 84 verbs pickupObject |
| 11 | 99 | knife | global:global 1 pickupObject; verb:room 11 object 99 verbs pickupObject |
| 13 | 111 | laundry claim ticket | global:global 1 pickupObject; global:global 1 setOwnerOf; local:room 14 local 203 setOwnerOf |
| 13 | 112 | toupee | global:global 1 pickupObject; global:global 1 setOwnerOf; local:room 21 local 205 setOwnerOf; verb:room 13 object 113 verbs setOwnerOf |
| 14 | 124 | bucket | global:global 1 pickupObject; global:global 1 setOwnerOf; local:room 13 local 207 setOwnerOf; local:room 13 local 209 setOwnerOf |
| 14 | 132 | Cheese Squigglies | global:global 1 setOwnerOf; local:room 14 local 216 setOwnerOf; local:room 14 local 217 setOwnerOf; verb:room 12 object 106 verbs setOwnerOf |
| 14 | 133 | stick | global:global 1 pickupObject; local:room 14 local 215 setOwnerOf |
| 14 | 134 | string | global:global 1 pickupObject; verb:room 14 object 133 verbs setOwnerOf |
| 14 | 135 | trapped, cowering rat | global:global 1 pickupObject; global:global 1 setOwnerOf; verb:room 11 object 96 verbs setOwnerOf |
| 15 | 140 | hammer | global:global 1 pickupObject; local:room 15 local 205 setOwnerOf |
| 24 | 245 | parrot chow | global:global 1 pickupObject; local:room 48 local 201 setOwnerOf |
| 28 | 269 | fishing pole | global:global 1 pickupObject; local:room 28 local 204 pickupObject |
| 29 | 279 | stick | global:global 1 pickupObject; local:room 29 local 202 setOwnerOf; local:room 29 local 210 pickupObject |
| 29 | 281 | small key | global:global 1 pickupObject |
| 29 | 282 | bottle o' near-grog | global:global 1 pickupObject; global:global 79 pickupObject |
| 29 | 285 | bone | local:room 29 local 201 setOwnerOf |
| 30 | 295 | model lighthouse lens | global:global 1 pickupObject; local:room 8 local 204 setOwnerOf; verb:room 30 object 295 verbs pickupObject |
| 39 | 391 | mug o' grog | exit:room 39 exit setOwnerOf; local:room 39 local 206 setOwnerOf; local:room 39 local 213 setOwnerOf; local:room 39 local 214 setOwnerOf |
| 40 | 424 | map piece | global:global 1 pickupObject; global:global 61 pickupObject; local:room 40 local 201 pickupObject; local:room 8 local 205 setOwnerOf |
| 47 | 485 | flag | local:room 47 local 206 setOwnerOf |
| 47 | 486 | flag | local:room 47 local 206 setOwnerOf |
| 47 | 487 | flag | local:room 47 local 206 setOwnerOf |
| 48 | 514 | mirror | global:global 1 pickupObject; local:room 39 local 210 pickupObject; verb:room 39 object 389 verbs setOwnerOf |
| 48 | 515 | sign | global:global 1 pickupObject |
| 48 | 519 | map piece | global:global 1 pickupObject; global:global 61 pickupObject; local:room 48 local 207 pickupObject; local:room 48 local 211 pickupObject |
| 48 | 540 | well-polished old saw | global:global 1 pickupObject |
| 49 | 554 | dress | global:global 1 pickupObject; local:room 51 local 201 setOwnerOf |
| 50 | 579 | crypt key | global:global 1 pickupObject |
| 55 | 613 | map | global:global 1 pickupObject; global:global 47 setOwnerOf |
| 60 | 690 | broken oar | global:global 1 pickupObject; local:room 15 local 201 setOwnerOf |
| 61 | 696 | telescope | global:global 1 pickupObject |
| 66 | 704 | monkey head | global:global 1 pickupObject; local:room 48 local 207 setOwnerOf; local:room 66 local 202 pickupObject; local:room 66 local 202 setOwnerOf |
| 85 | 785 | crowbar | global:global 84 setOwnerOf |
| 85 | 791 | martini glass | global:global 1 pickupObject; verb:room 85 object 791 verbs pickupObject |
| 85 | 795 | bottle | global:global 1 pickupObject; verb:room 85 object 795 verbs pickupObject |
| 92 | 866 | skull | verb:room 92 object 866 verbs pickupObject |
| 97 | 1058 | box | global:global 1 pickupObject |
| 104 | 1134 |  | global:global 99 setOwnerOf |
| 104 | 1135 |  | global:global 99 setOwnerOf |
| 104 | 1136 |  | global:global 99 setOwnerOf |
| 105 | 1138 |  | local:room 19 local 203 setOwnerOf |
| 105 | 1139 |  | local:room 19 local 203 setOwnerOf |
| 105 | 1140 |  | local:room 19 local 203 setOwnerOf |
| 105 | 1141 |  | local:room 19 local 203 setOwnerOf |
| 105 | 1142 |  | local:room 19 local 203 setOwnerOf |
| 106 | 1143 |  | global:global 99 setOwnerOf |
| 106 | 1144 |  | global:global 99 setOwnerOf |
| 106 | 1145 |  | global:global 99 setOwnerOf |
| 107 | 1146 |  | local:room 19 local 204 setOwnerOf |
| 107 | 1147 |  | local:room 19 local 204 setOwnerOf |
| 107 | 1148 |  | local:room 19 local 204 setOwnerOf |
| 107 | 1149 |  | local:room 19 local 204 setOwnerOf |
| 107 | 1150 |  | local:room 19 local 204 setOwnerOf |
| 107 | 1151 |  | local:room 19 local 204 setOwnerOf |
| 107 | 1152 |  | local:room 19 local 204 setOwnerOf |
| 107 | 1153 |  | local:room 19 local 204 setOwnerOf |

