# Object transparency audit: monkey2 / dos-vga

- Object states: 1597 (1047 decoded, 0 failed, 550 empty).
- States with at least one transparent-codec strip: 556.
- States with at least one see-through pixel: 556.
- Flags: mixed_strip_transparency 59, mostly_see_through 364, transparent_index_heavy 458.
- Evidence: counts ARCHIVE DECODED; codec transparency ENGINE-SOURCE BACKED; match with the original UNKNOWN.

## Outliers

| Room | Object | State | Size | See-through | Transparent index | Opaque px with index | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 20 | 209 | IM01 | 64x56 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 21 | 214 | IM01 | 72x16 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 29 | 282 | IM01 | 16x16 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 97 | 1064 | IM01 | 48x16 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 98 | 1075 | IM01 | 32x24 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 98 | 1076 | IM01 | 48x16 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM0C | 96x56 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM0B | 96x56 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1145 | IM01 | 56x48 | 100% | 100% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1145 | IM02 | 56x48 | 99% | 99% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM0A | 96x56 | 99% | 99% | 0 | mostly_see_through, transparent_index_heavy |
| 91 | 858 | IM01 | 24x16 | 99% | 99% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1145 | IM03 | 56x48 | 99% | 99% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM09 | 96x56 | 98% | 98% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM01 | 104x72 | 98% | 98% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM02 | 104x72 | 98% | 98% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM03 | 104x72 | 98% | 98% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM04 | 104x72 | 98% | 98% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM08 | 96x56 | 97% | 97% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM07 | 104x72 | 97% | 97% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM08 | 104x72 | 97% | 97% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM09 | 104x72 | 97% | 97% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM0A | 104x72 | 97% | 97% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM07 | 96x56 | 97% | 97% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1145 | IM04 | 56x48 | 96% | 96% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1144 | IM02 | 144x96 | 96% | 96% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM06 | 96x56 | 96% | 96% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1135 | IM01 | 152x136 | 93% | 93% | 0 | mostly_see_through, transparent_index_heavy |
| 17 | 180 | IM01 | 56x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1140 | IM01 | 16x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1140 | IM02 | 16x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1140 | IM03 | 16x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1140 | IM04 | 16x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1140 | IM05 | 16x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1140 | IM06 | 16x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1140 | IM07 | 16x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1140 | IM08 | 16x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 890 | IM01 | 24x24 | 92% | 92% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1145 | IM05 | 56x48 | 91% | 91% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1145 | IM08 | 56x48 | 91% | 91% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1144 | IM03 | 144x96 | 91% | 91% | 0 | mostly_see_through, transparent_index_heavy |
| 43 | 446 | IM01 | 32x24 | 91% | 91% | 0 | mostly_see_through, transparent_index_heavy |
| 28 | 271 | IM01 | 24x8 | 91% | 91% | 0 | mostly_see_through, transparent_index_heavy |
| 38 | 382 | IM01 | 16x16 | 91% | 91% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 876 | IM01 | 24x24 | 90% | 90% | 0 | mostly_see_through, transparent_index_heavy |
| 43 | 446 | IM02 | 32x24 | 90% | 90% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 486 | IM01 | 24x24 | 90% | 90% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1146 | IM01 | 112x56 | 90% | 90% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1153 | IM01 | 32x32 | 90% | 90% | 0 | mostly_see_through, transparent_index_heavy |
| 29 | 285 | IM01 | 24x16 | 90% | 90% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM05 | 96x56 | 90% | 90% | 0 | mostly_see_through, transparent_index_heavy |
| 14 | 134 | IM01 | 40x16 | 89% | 89% | 0 | mostly_see_through, transparent_index_heavy |
| 43 | 446 | IM03 | 32x24 | 89% | 89% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 418 | IM03 | 64x32 | 89% | 89% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1153 | IM03 | 32x32 | 88% | 88% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM05 | 104x72 | 88% | 88% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1148 | IM02 | 152x88 | 88% | 88% | 0 | mostly_see_through, transparent_index_heavy |
| 17 | 180 | IM02 | 56x24 | 88% | 88% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1135 | IM02 | 152x136 | 87% | 87% | 0 | mostly_see_through, transparent_index_heavy |
| 17 | 181 | IM01 | 56x16 | 87% | 87% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 448 | IM01 | 88x64 | 87% | 87% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1152 | IM02 | 152x88 | 87% | 87% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1134 | IM06 | 104x72 | 86% | 86% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1095 | IM01 | 88x72 | 86% | 86% | 0 | mostly_see_through, transparent_index_heavy |
| 9 | 77 | IM01 | 16x24 | 86% | 86% | 0 | mostly_see_through, transparent_index_heavy |
| 9 | 84 | IM01 | 16x24 | 86% | 86% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 448 | IM05 | 88x64 | 86% | 86% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 418 | IM02 | 64x32 | 86% | 86% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 448 | IM02 | 88x64 | 85% | 85% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 448 | IM04 | 88x64 | 85% | 85% | 0 | mostly_see_through, transparent_index_heavy |
| 38 | 381 | IM03 | 136x32 | 85% | 85% | 0 | mostly_see_through, transparent_index_heavy |
| 38 | 381 | IM04 | 136x32 | 85% | 85% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 448 | IM03 | 88x64 | 85% | 85% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 888 | IM01 | 120x40 | 85% | 85% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1153 | IM02 | 32x32 | 85% | 85% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1143 | IM01 | 152x136 | 85% | 85% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1146 | IM02 | 112x56 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 14 | 133 | IM01 | 8x16 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 29 | 281 | IM01 | 16x8 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 882 | IM01 | 40x32 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 38 | 381 | IM02 | 136x32 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 38 | 381 | IM01 | 136x32 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 86 | 808 | IM01 | 224x120 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1087 | IM01 | 112x72 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 88 | 817 | IM01 | 24x16 | 84% | 84% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1135 | IM05 | 152x136 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 418 | IM04 | 64x32 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 487 | IM01 | 16x24 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1145 | IM06 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1135 | IM03 | 152x136 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 885 | IM01 | 72x32 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 881 | IM01 | 48x32 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1143 | IM04 | 152x136 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 33 | 355 | IM01 | 56x16 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 33 | 355 | IM02 | 56x16 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 33 | 355 | IM03 | 56x16 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 33 | 355 | IM04 | 56x16 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 33 | 355 | IM05 | 56x16 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1094 | IM01 | 80x96 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 418 | IM05 | 64x32 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM01 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM02 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM03 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM04 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM05 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM06 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM07 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM08 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM09 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM0A | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM0B | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM0C | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM0D | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM0E | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1139 | IM0F | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1142 | IM01 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1142 | IM02 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1142 | IM03 | 56x48 | 83% | 83% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1143 | IM03 | 152x136 | 82% | 82% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 459 | IM02 | 16x32 | 82% | 82% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1135 | IM04 | 152x136 | 82% | 82% | 0 | mostly_see_through, transparent_index_heavy |
| 38 | 380 | IM01 | 32x16 | 82% | 82% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 485 | IM01 | 16x24 | 82% | 82% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1149 | IM01 | 176x96 | 82% | 82% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1143 | IM06 | 152x136 | 82% | 82% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM04 | 96x56 | 82% | 82% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1143 | IM05 | 152x136 | 81% | 81% | 0 | mostly_see_through, transparent_index_heavy |
| 38 | 384 | IM01 | 88x24 | 81% | 81% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1143 | IM02 | 152x136 | 81% | 81% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1144 | IM04 | 144x96 | 81% | 81% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1147 | IM01 | 176x120 | 81% | 81% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1143 | IM07 | 152x136 | 80% | 80% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 418 | IM01 | 64x32 | 80% | 80% | 0 | mostly_see_through, transparent_index_heavy |
| 14 | 135 | IM01 | 24x8 | 80% | 80% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 397 | IM01 | 40x72 | 80% | 80% | 0 | mostly_see_through, transparent_index_heavy |
| 17 | 181 | IM02 | 56x16 | 78% | 78% | 0 | mostly_see_through, transparent_index_heavy |
| 86 | 808 | IM02 | 224x120 | 78% | 78% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1147 | IM03 | 176x120 | 78% | 78% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 629 | IM01 | 40x32 | 77% | 77% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1137 | IM01 | 56x48 | 77% | 77% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1137 | IM02 | 56x48 | 77% | 77% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1137 | IM03 | 56x48 | 77% | 77% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1137 | IM04 | 56x48 | 77% | 77% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1137 | IM05 | 56x48 | 77% | 77% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 417 | IM05 | 56x24 | 77% | 77% | 0 | mostly_see_through, transparent_index_heavy |
| 29 | 284 | IM01 | 24x8 | 77% | 77% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1148 | IM01 | 152x88 | 76% | 76% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 492 | IM01 | 24x32 | 76% | 76% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 492 | IM02 | 24x32 | 76% | 76% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 492 | IM03 | 24x32 | 76% | 76% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 492 | IM04 | 24x32 | 76% | 76% | 0 | mostly_see_through, transparent_index_heavy |
| 38 | 383 | IM01 | 48x16 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1152 | IM01 | 152x88 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 503 | IM02 | 32x24 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1145 | IM07 | 56x48 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 503 | IM01 | 32x24 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 706 | IM01 | 56x48 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 883 | IM01 | 56x32 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 417 | IM01 | 56x24 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 453 | IM01 | 32x32 | 75% | 75% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 417 | IM04 | 56x24 | 74% | 74% | 0 | mostly_see_through, transparent_index_heavy |
| 101 | 1101 | IM01 | 120x56 | 74% | 74% | 0 | mostly_see_through, transparent_index_heavy |
| 85 | 785 | IM01 | 24x8 | 74% | 74% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 417 | IM03 | 56x24 | 74% | 74% | 0 | mostly_see_through, transparent_index_heavy |
| 14 | 132 | IM01 | 16x8 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 416 | IM05 | 72x16 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1151 | IM01 | 168x104 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 417 | IM02 | 56x24 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 510 | IM01 | 24x16 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 510 | IM02 | 24x16 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 620 | IM01 | 24x24 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 620 | IM02 | 24x24 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 620 | IM03 | 24x24 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 620 | IM04 | 24x24 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 620 | IM05 | 24x24 | 73% | 73% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 453 | IM02 | 32x32 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 891 | IM01 | 88x24 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 416 | IM01 | 72x16 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 884 | IM01 | 64x24 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 416 | IM02 | 72x16 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1144 | IM01 | 144x96 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 466 | IM01 | 72x48 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 416 | IM04 | 72x16 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 69 | 710 | IM01 | 224x136 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 416 | IM03 | 72x16 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 622 | IM01 | 24x16 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 106 | 1144 | IM05 | 144x96 | 72% | 72% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM0D | 96x56 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 419 | IM01 | 48x16 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 69 | 709 | IM01 | 160x120 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 17 | 180 | IM03 | 56x24 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 509 | IM01 | 32x24 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 509 | IM02 | 32x24 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 509 | IM03 | 32x24 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 622 | IM02 | 24x16 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 622 | IM03 | 24x16 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 735 | IM01 | 16x16 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 880 | IM01 | 48x40 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 626 | IM01 | 32x32 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 508 | IM01 | 40x24 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 508 | IM02 | 40x24 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 508 | IM03 | 40x24 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 508 | IM04 | 40x24 | 71% | 71% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 493 | IM01 | 24x24 | 70% | 70% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 493 | IM02 | 24x24 | 70% | 70% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 493 | IM03 | 24x24 | 70% | 70% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 493 | IM04 | 24x24 | 70% | 70% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 493 | IM05 | 24x24 | 70% | 70% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 493 | IM06 | 24x24 | 70% | 70% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1150 | IM01 | 176x120 | 70% | 70% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 458 | IM01 | 80x48 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 511 | IM01 | 32x16 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 511 | IM02 | 32x16 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 511 | IM03 | 32x16 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 101 | 1100 | IM01 | 136x144 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 69 | 711 | IM01 | 264x152 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 460 | IM02 | 8x32 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 456 | IM01 | 104x72 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 107 | 1147 | IM02 | 176x120 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 421 | IM01 | 72x16 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 616 | IM01 | 32x48 | 69% | 69% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 621 | IM01 | 24x24 | 68% | 68% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 621 | IM02 | 24x24 | 68% | 68% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 420 | IM01 | 56x16 | 68% | 68% | 0 | mostly_see_through, transparent_index_heavy |
| 86 | 808 | IM03 | 224x120 | 68% | 68% | 0 | mostly_see_through, transparent_index_heavy |
| 39 | 420 | IM02 | 56x16 | 68% | 68% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 632 | IM01 | 40x40 | 68% | 68% | 0 | mostly_see_through, transparent_index_heavy |
| 97 | 1063 | IM01 | 8x16 | 67% | 67% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM01 | 96x56 | 67% | 67% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM02 | 96x56 | 67% | 67% | 0 | mostly_see_through, transparent_index_heavy |
| 104 | 1136 | IM03 | 96x56 | 67% | 67% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 879 | IM01 | 240x40 | 67% | 67% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 887 | IM01 | 16x24 | 67% | 67% | 0 | mostly_see_through, transparent_index_heavy |
| 17 | 181 | IM03 | 56x16 | 67% | 67% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 457 | IM01 | 80x64 | 66% | 66% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1086 | IM01 | 40x64 | 66% | 66% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 737 | IM01 | 24x24 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 101 | 1103 | IM01 | 184x48 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 732 | IM04 | 48x120 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 490 | IM01 | 24x40 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 619 | IM01 | 40x48 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 873 | IM03 | 56x88 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 501 | IM01 | 24x32 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 501 | IM02 | 24x32 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 501 | IM03 | 24x32 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 501 | IM04 | 24x32 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 501 | IM05 | 24x32 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 501 | IM06 | 24x32 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 501 | IM07 | 24x32 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 507 | IM01 | 24x24 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 507 | IM02 | 24x24 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 507 | IM03 | 24x24 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 507 | IM04 | 24x24 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1141 | IM01 | 72x64 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1141 | IM02 | 72x64 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1141 | IM03 | 72x64 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1141 | IM04 | 72x64 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1141 | IM05 | 72x64 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1141 | IM06 | 72x64 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1141 | IM07 | 72x64 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1141 | IM08 | 72x64 | 65% | 65% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 731 | IM04 | 48x120 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 878 | IM01 | 40x16 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 878 | IM02 | 40x16 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 878 | IM03 | 40x16 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 878 | IM04 | 40x16 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 878 | IM05 | 40x16 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 69 | 712 | IM01 | 280x152 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1089 | IM01 | 128x56 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 48 | 546 | IM01 | 40x32 | 64% | 64% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 505 | IM02 | 24x16 | 62% | 62% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 739 | IM01 | 16x16 | 62% | 62% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 505 | IM01 | 24x16 | 62% | 62% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 738 | IM01 | 16x24 | 62% | 62% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 886 | IM01 | 40x40 | 62% | 62% | 0 | mostly_see_through, transparent_index_heavy |
| 86 | 808 | IM04 | 224x120 | 62% | 62% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 504 | IM01 | 24x40 | 62% | 62% | 0 | mostly_see_through, transparent_index_heavy |
| 97 | 1048 | IM02 | 24x40 | 61% | 61% | 0 | mostly_see_through, transparent_index_heavy |
| 102 | 1112 | IM01 | 80x40 | 61% | 61% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 502 | IM01 | 32x40 | 61% | 61% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1085 | IM01 | 40x56 | 61% | 61% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 732 | IM03 | 48x120 | 61% | 61% | 0 | mostly_see_through, transparent_index_heavy |
| 69 | 713 | IM01 | 296x152 | 61% | 61% | 0 | mostly_see_through, transparent_index_heavy |
| 17 | 180 | IM04 | 56x24 | 60% | 60% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 625 | IM01 | 32x32 | 60% | 60% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 894 | IM01 | 40x32 | 60% | 60% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 456 | IM02 | 104x72 | 60% | 60% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1088 | IM01 | 80x64 | 60% | 60% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 465 | IM01 | 32x40 | 60% | 60% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 731 | IM03 | 48x120 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 450 | IM01 | 112x96 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 102 | 1115 | IM01 | 96x48 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 461 | IM03 | 112x96 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM01 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM02 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM03 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM04 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM05 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM06 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM07 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM08 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM09 | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM0A | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM0B | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM0C | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM0D | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM0E | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 34 | 358 | IM0F | 56x40 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1093 | IM01 | 80x88 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 872 | IM03 | 48x88 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1091 | IM01 | 128x120 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 708 | IM01 | 48x24 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 708 | IM02 | 48x24 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 708 | IM03 | 48x24 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 708 | IM04 | 48x24 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 708 | IM05 | 48x24 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 708 | IM06 | 48x24 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 708 | IM07 | 48x24 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 66 | 708 | IM08 | 48x24 | 59% | 59% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 461 | IM01 | 112x96 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 102 | 1106 | IM01 | 88x80 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 506 | IM01 | 32x32 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 733 | IM02 | 48x40 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 734 | IM02 | 48x40 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 491 | IM01 | 24x24 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 491 | IM02 | 24x24 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 491 | IM03 | 24x24 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 491 | IM04 | 24x24 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 491 | IM05 | 24x24 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 491 | IM06 | 24x24 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 47 | 491 | IM07 | 24x24 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 740 | IM01 | 16x16 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 97 | 1058 | IM01 | 16x16 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 615 | IM01 | 40x56 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 615 | IM02 | 40x56 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 452 | IM01 | 112x80 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1090 | IM01 | 104x40 | 58% | 58% | 0 | mostly_see_through, transparent_index_heavy |
| 101 | 1099 | IM01 | 96x104 | 57% | 57% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 455 | IM02 | 128x80 | 57% | 57% | 0 | mostly_see_through, transparent_index_heavy |
| 69 | 714 | IM01 | 296x152 | 57% | 57% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 461 | IM02 | 112x96 | 57% | 57% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 451 | IM01 | 112x96 | 57% | 57% | 0 | mostly_see_through, transparent_index_heavy |
| 102 | 1113 | IM01 | 56x40 | 56% | 56% | 0 | mostly_see_through, transparent_index_heavy |
| 88 | 813 | IM04 | 96x72 | 56% | 56% | 0 | mostly_see_through, transparent_index_heavy, mixed_strip_transparency |
| 44 | 452 | IM02 | 112x80 | 56% | 56% | 0 | mostly_see_through, transparent_index_heavy |
| 48 | 514 | IM02 | 24x24 | 56% | 56% | 0 | mostly_see_through, transparent_index_heavy |
| 48 | 514 | IM03 | 24x24 | 56% | 56% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 647 | IM01 | 40x56 | 55% | 55% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 449 | IM01 | 104x88 | 54% | 54% | 0 | mostly_see_through, transparent_index_heavy |
| 55 | 635 | IM01 | 32x40 | 54% | 54% | 0 | mostly_see_through, transparent_index_heavy |
| 44 | 455 | IM01 | 128x80 | 54% | 54% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 733 | IM03 | 48x40 | 53% | 53% | 0 | mostly_see_through, transparent_index_heavy |
| 72 | 734 | IM03 | 48x40 | 53% | 53% | 0 | mostly_see_through, transparent_index_heavy |
| 102 | 1109 | IM01 | 64x32 | 53% | 53% | 0 | mostly_see_through, transparent_index_heavy |
| 102 | 1110 | IM01 | 64x32 | 53% | 53% | 0 | mostly_see_through, transparent_index_heavy |
| 103 | 1124 | IM01 | 40x64 | 52% | 52% | 0 | mostly_see_through, transparent_index_heavy |
| 103 | 1124 | IM02 | 40x64 | 52% | 52% | 0 | mostly_see_through, transparent_index_heavy |
| 87 | 811 | IM01 | 40x24 | 52% | 52% | 0 | mostly_see_through, transparent_index_heavy |
| 102 | 1108 | IM01 | 88x48 | 52% | 52% | 0 | mostly_see_through, transparent_index_heavy |
| 97 | 1048 | IM01 | 24x40 | 52% | 52% | 0 | mostly_see_through, transparent_index_heavy |
| 69 | 715 | IM01 | 304x152 | 51% | 51% | 0 | mostly_see_through, transparent_index_heavy |
| 100 | 1092 | IM01 | 88x40 | 50% | 50% | 0 | mostly_see_through, transparent_index_heavy |
| 93 | 893 | IM01 | 32x32 | 50% | 50% | 0 | mostly_see_through, transparent_index_heavy |
| 99 | 1081 | IM01 | 80x40 | 50% | 50% | 0 | mostly_see_through, transparent_index_heavy |
| 105 | 1138 | IM01 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM02 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM03 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM04 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM05 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM06 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM07 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM08 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM09 | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM0A | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM0B | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM0C | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM0D | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 105 | 1138 | IM0E | 80x64 | 48% | 48% | 0 | transparent_index_heavy |
| 99 | 1077 | IM01 | 176x88 | 48% | 48% | 0 | transparent_index_heavy |
| 93 | 873 | IM01 | 56x88 | 46% | 46% | 0 | transparent_index_heavy |
| 102 | 1107 | IM01 | 112x88 | 46% | 46% | 0 | transparent_index_heavy |
| 103 | 1116 | IM01 | 72x104 | 45% | 45% | 0 | transparent_index_heavy |
| 47 | 500 | IM01 | 24x40 | 45% | 45% | 0 | transparent_index_heavy |
| 55 | 638 | IM01 | 8x16 | 45% | 45% | 0 | transparent_index_heavy |
| 93 | 873 | IM02 | 56x88 | 45% | 45% | 0 | transparent_index_heavy |
| 102 | 1114 | IM01 | 80x48 | 45% | 45% | 0 | transparent_index_heavy |
| 103 | 1116 | IM02 | 72x104 | 45% | 45% | 0 | transparent_index_heavy |
| 99 | 1083 | IM01 | 72x56 | 45% | 45% | 0 | transparent_index_heavy |
| 103 | 1118 | IM01 | 120x56 | 44% | 44% | 0 | transparent_index_heavy |
| 99 | 1078 | IM01 | 176x48 | 44% | 44% | 0 | transparent_index_heavy |
| 60 | 674 | IM01 | 24x16 | 44% | 44% | 0 | transparent_index_heavy |
| 99 | 1084 | IM01 | 80x40 | 44% | 44% | 0 | transparent_index_heavy |
| 102 | 1111 | IM01 | 88x32 | 44% | 44% | 0 | transparent_index_heavy |
| 103 | 1118 | IM02 | 120x56 | 43% | 43% | 0 | transparent_index_heavy |
| 44 | 462 | IM01 | 96x72 | 42% | 42% | 0 | transparent_index_heavy |
| 99 | 1082 | IM01 | 72x48 | 42% | 42% | 0 | transparent_index_heavy |
| 44 | 462 | IM02 | 96x72 | 41% | 41% | 0 | transparent_index_heavy |
| 72 | 736 | IM01 | 8x16 | 41% | 41% | 0 | transparent_index_heavy |
| 44 | 462 | IM03 | 96x72 | 40% | 40% | 0 | transparent_index_heavy |
| 72 | 733 | IM01 | 48x40 | 39% | 39% | 0 | transparent_index_heavy |
| 72 | 734 | IM01 | 48x40 | 39% | 39% | 0 | transparent_index_heavy |
| 95 | 1037 | IM01 | 176x96 | 39% | 39% | 0 | transparent_index_heavy |
| 101 | 1102 | IM01 | 120x32 | 39% | 39% | 0 | transparent_index_heavy, mixed_strip_transparency |
| 32 | 320 | IM01 | 128x80 | 38% | 38% | 0 | transparent_index_heavy |
| 32 | 320 | IM02 | 128x80 | 38% | 38% | 0 | transparent_index_heavy |
| 32 | 320 | IM03 | 128x80 | 38% | 38% | 0 | transparent_index_heavy |
| 32 | 320 | IM04 | 128x80 | 38% | 38% | 0 | transparent_index_heavy |
| 43 | 440 | IM01 | 16x16 | 38% | 38% | 0 | transparent_index_heavy |
| 60 | 684 | IM01 | 16x16 | 38% | 38% | 0 | transparent_index_heavy |
| 93 | 875 | IM01 | 80x16 | 38% | 38% | 0 | transparent_index_heavy |
| 93 | 872 | IM01 | 48x88 | 37% | 37% | 0 | transparent_index_heavy |
| 88 | 813 | IM03 | 96x72 | 37% | 37% | 0 | transparent_index_heavy, mixed_strip_transparency |
| 102 | 1104 | IM01 | 128x64 | 37% | 37% | 0 | transparent_index_heavy |
| 99 | 1080 | IM01 | 136x64 | 36% | 36% | 0 | transparent_index_heavy |
| 93 | 872 | IM02 | 48x88 | 36% | 36% | 0 | transparent_index_heavy |
| 103 | 1133 | IM02 | 88x56 | 35% | 35% | 0 | transparent_index_heavy |
| 103 | 1133 | IM01 | 88x56 | 35% | 35% | 0 | transparent_index_heavy |
| 60 | 669 | IM01 | 32x24 | 35% | 35% | 0 | transparent_index_heavy |
| 72 | 732 | IM01 | 48x120 | 34% | 34% | 0 | transparent_index_heavy |
| 93 | 892 | IM01 | 16x16 | 34% | 34% | 0 | transparent_index_heavy |
| 103 | 1123 | IM01 | 72x64 | 34% | 34% | 0 | transparent_index_heavy, mixed_strip_transparency |
| 103 | 1123 | IM02 | 72x64 | 34% | 34% | 0 | transparent_index_heavy, mixed_strip_transparency |
| 95 | 1038 | IM01 | 168x104 | 34% | 34% | 0 | transparent_index_heavy |
| 60 | 673 | IM01 | 24x16 | 34% | 34% | 0 | transparent_index_heavy |
| 60 | 677 | IM01 | 24x16 | 33% | 33% | 0 | transparent_index_heavy |
| 32 | 337 | IM01 | 72x32 | 33% | 33% | 0 | transparent_index_heavy |
| 95 | 1040 | IM01 | 168x96 | 33% | 33% | 0 | transparent_index_heavy |
| 103 | 1127 | IM02 | 56x40 | 33% | 33% | 0 | transparent_index_heavy |
| 103 | 1127 | IM01 | 56x40 | 32% | 32% | 0 | transparent_index_heavy |
| 60 | 672 | IM01 | 24x16 | 32% | 32% | 0 | transparent_index_heavy |
| 72 | 731 | IM01 | 48x120 | 32% | 32% | 0 | transparent_index_heavy |
| 32 | 338 | IM01 | 72x32 | 31% | 31% | 0 | transparent_index_heavy |
| 95 | 1039 | IM01 | 168x96 | 31% | 31% | 0 | transparent_index_heavy |
| 60 | 671 | IM01 | 32x24 | 31% | 31% | 0 | transparent_index_heavy |
| 32 | 341 | IM01 | 72x32 | 31% | 31% | 0 | transparent_index_heavy |
| 32 | 343 | IM01 | 72x32 | 31% | 31% | 0 | transparent_index_heavy |
| 72 | 732 | IM02 | 48x120 | 30% | 30% | 0 | transparent_index_heavy |
| 32 | 340 | IM01 | 72x32 | 30% | 30% | 0 | transparent_index_heavy |
| 32 | 333 | IM01 | 72x32 | 30% | 30% | 0 | transparent_index_heavy |
| 93 | 877 | IM01 | 104x64 | 30% | 30% | 0 | transparent_index_heavy |
| 93 | 877 | IM02 | 104x64 | 30% | 30% | 0 | transparent_index_heavy |
| 93 | 877 | IM03 | 104x64 | 30% | 30% | 0 | transparent_index_heavy |
| 32 | 334 | IM01 | 72x32 | 29% | 29% | 0 | transparent_index_heavy |
| 60 | 680 | IM01 | 32x24 | 29% | 29% | 0 | transparent_index_heavy, mixed_strip_transparency |
| 32 | 342 | IM01 | 72x32 | 29% | 29% | 0 | transparent_index_heavy |
| 32 | 339 | IM01 | 72x32 | 29% | 29% | 0 | transparent_index_heavy |
| 72 | 731 | IM02 | 48x120 | 28% | 28% | 0 | transparent_index_heavy |
| 79 | 775 | IM01 | 40x24 | 28% | 28% | 0 | transparent_index_heavy, mixed_strip_transparency |
| 60 | 683 | IM01 | 32x16 | 28% | 28% | 0 | transparent_index_heavy |
| 100 | 1096 | IM01 | 112x112 | 28% | 28% | 0 | transparent_index_heavy |
| 88 | 816 | IM01 | 24x32 | 28% | 28% | 0 | transparent_index_heavy, mixed_strip_transparency |
| 102 | 1105 | IM01 | 112x72 | 28% | 28% | 0 | transparent_index_heavy |
| 32 | 344 | IM01 | 72x32 | 27% | 27% | 0 | transparent_index_heavy |
| 32 | 336 | IM01 | 72x32 | 27% | 27% | 0 | transparent_index_heavy |
| 32 | 335 | IM01 | 72x32 | 26% | 26% | 0 | transparent_index_heavy |
| 44 | 460 | IM01 | 8x32 | 26% | 26% | 0 | transparent_index_heavy |
| 44 | 459 | IM01 | 16x32 | 25% | 25% | 0 | transparent_index_heavy |
| 60 | 675 | IM01 | 24x8 | 25% | 25% | 0 | transparent_index_heavy |
| 60 | 678 | IM01 | 24x16 | 25% | 25% | 0 | mixed_strip_transparency |
| 88 | 813 | IM02 | 96x72 | 22% | 22% | 0 | mixed_strip_transparency |
| 103 | 1120 | IM01 | 88x64 | 21% | 21% | 0 | mixed_strip_transparency |
| 103 | 1120 | IM02 | 88x64 | 21% | 21% | 0 | mixed_strip_transparency |
| 79 | 770 | IM01 | 40x32 | 19% | 19% | 0 | mixed_strip_transparency |
| 79 | 769 | IM01 | 56x16 | 18% | 18% | 0 | mixed_strip_transparency |
| 103 | 1129 | IM01 | 80x24 | 18% | 18% | 0 | mixed_strip_transparency |
| 103 | 1129 | IM02 | 80x24 | 18% | 18% | 0 | mixed_strip_transparency |
| 60 | 670 | IM01 | 24x16 | 18% | 18% | 0 | mixed_strip_transparency |
| 103 | 1128 | IM01 | 160x40 | 17% | 17% | 0 | mixed_strip_transparency |
| 103 | 1128 | IM02 | 160x40 | 17% | 17% | 0 | mixed_strip_transparency |
| 9 | 74 | IM01 | 24x32 | 17% | 17% | 0 | mixed_strip_transparency |
| 60 | 668 | IM01 | 24x16 | 17% | 17% | 0 | mixed_strip_transparency |
| 103 | 1122 | IM01 | 144x40 | 15% | 15% | 0 | mixed_strip_transparency |
| 103 | 1122 | IM02 | 144x40 | 15% | 15% | 0 | mixed_strip_transparency |
| 79 | 769 | IM04 | 56x16 | 14% | 14% | 0 | mixed_strip_transparency |
| 90 | 834 | IM01 | 64x32 | 13% | 13% | 0 | mixed_strip_transparency |
| 32 | 327 | IM01 | 48x144 | 12% | 12% | 0 | mixed_strip_transparency |
| 60 | 682 | IM01 | 24x24 | 12% | 12% | 0 | mixed_strip_transparency |
| 103 | 1119 | IM01 | 80x72 | 12% | 12% | 0 | mixed_strip_transparency |
| 103 | 1119 | IM02 | 80x72 | 12% | 12% | 0 | mixed_strip_transparency |
| 79 | 769 | IM03 | 56x16 | 11% | 11% | 0 | mixed_strip_transparency |
| 28 | 269 | IM01 | 128x80 | 10% | 10% | 0 | mixed_strip_transparency |
| 79 | 769 | IM02 | 56x16 | 10% | 10% | 0 | mixed_strip_transparency |
| 79 | 775 | IM02 | 40x24 | 10% | 10% | 0 | mixed_strip_transparency |
| 103 | 1121 | IM01 | 88x64 | 9% | 9% | 0 | mixed_strip_transparency |
| 103 | 1121 | IM02 | 88x64 | 9% | 9% | 0 | mixed_strip_transparency |
| 32 | 328 | IM01 | 80x144 | 8% | 8% | 0 | mixed_strip_transparency |
| 44 | 447 | IM01 | 144x104 | 7% | 7% | 0 | mixed_strip_transparency |
| 100 | 1097 | IM01 | 32x40 | 6% | 6% | 0 | mixed_strip_transparency |
| 100 | 1097 | IM02 | 32x40 | 6% | 6% | 0 | mixed_strip_transparency |
| 100 | 1097 | IM03 | 32x40 | 6% | 6% | 0 | mixed_strip_transparency |
| 103 | 1126 | IM02 | 80x72 | 6% | 6% | 0 | mixed_strip_transparency |
| 103 | 1126 | IM01 | 80x72 | 6% | 6% | 0 | mixed_strip_transparency |
| 32 | 330 | IM01 | 24x40 | 4% | 4% | 0 | mixed_strip_transparency |
| 18 | 184 | IM01 | 56x40 | 3% | 3% | 0 | mixed_strip_transparency |
| 103 | 1117 | IM01 | 80x64 | 3% | 3% | 0 | mixed_strip_transparency |
| 103 | 1117 | IM02 | 80x64 | 3% | 3% | 0 | mixed_strip_transparency |
| 79 | 770 | IM02 | 40x32 | 2% | 2% | 0 | mixed_strip_transparency |
| 79 | 770 | IM03 | 40x32 | 2% | 2% | 0 | mixed_strip_transparency |
| 79 | 771 | IM03 | 80x64 | 1% | 1% | 0 | mixed_strip_transparency |
| 44 | 454 | IM01 | 24x16 | 1% | 1% | 0 | mixed_strip_transparency |
| 44 | 454 | IM02 | 24x16 | 1% | 1% | 0 | mixed_strip_transparency |
| 44 | 454 | IM03 | 24x16 | 1% | 1% | 0 | mixed_strip_transparency |
| 79 | 768 | IM01 | 64x40 | 1% | 1% | 0 | mixed_strip_transparency |
| 79 | 768 | IM02 | 64x40 | 1% | 1% | 0 | mixed_strip_transparency |
| 79 | 768 | IM03 | 64x40 | 1% | 1% | 0 | mixed_strip_transparency |
| 79 | 768 | IM04 | 64x40 | 1% | 1% | 0 | mixed_strip_transparency |
| 79 | 773 | IM01 | 32x32 | 1% | 1% | 0 | mixed_strip_transparency |
| 79 | 771 | IM01 | 80x64 | 0% | 0% | 0 | mixed_strip_transparency |
| 22 | 240 | IM01 | 136x112 | 0% | 0% | 0 | mixed_strip_transparency |

## Room 28: every object state

| Object | State | Size | Codecs (strips) | Transparent strips | Index | Px with index | See-through | Flags |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 266 | IM01 | 80x72 | 68×10 | 0/10 | 5 | 0 | 0% |  |
| 266 | IM02 | 80x72 | 68×10 | 0/10 | 5 | 0 | 0% |  |
| 266 | IM03 | 80x72 | 68×10 | 0/10 | 5 | 0 | 0% |  |
| 266 | IM04 | 80x72 | 68×10 | 0/10 | 5 | 0 | 0% |  |
| 266 | IM05 | 80x72 | 68×10 | 0/10 | 5 | 0 | 0% |  |
| 267 |  | | | | | | | empty: no IMxx states |
| 268 |  | | | | | | | empty: no IMxx states |
| 269 | IM01 | 128x80 | 28×1, 48×3, 68×4, 88×8 | 11/16 | 5 | 1056 | 10% | mixed_strip_transparency |
| 270 |  | | | | | | | empty: no IMxx states |
| 271 | IM01 | 24x8 | 38×1, 88×2 | 3/3 | 5 | 174 | 91% | mostly_see_through, transparent_index_heavy |
| 272 | IM01 | 40x16 | 18×1, 28×3, 68×1 | 0/5 | 5 | 0 | 0% |  |
| 272 | IM02 | 40x16 | 18×1, 28×2, 68×2 | 0/5 | 5 | 0 | 0% |  |
| 272 | IM03 | 40x16 | 18×1, 28×2, 68×2 | 0/5 | 5 | 0 | 0% |  |
| 272 | IM04 | 40x16 | 18×1, 28×2, 68×2 | 0/5 | 5 | 0 | 0% |  |
| 273 | IM01 | 96x72 | 68×12 | 0/12 | 5 | 0 | 0% |  |

