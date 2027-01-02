# Repeated data: the version in work for 1.6.0

The next version reports bits that are stored more than once. This works for data that nobody can read, such as encrypted
bytes. Version 1.5.0 has no such search. Repeated bits do not prove hidden data.

**In short:**

- **Found:** 88.3% of the repeated blocks of 64 bytes or more, 5,230 of 5,923. Photographs reach 99.4% to 100%, artwork 94.1%,
  screenshots 76.7%, clip art 71.0%, palette images 69.4%, pixel art 65.4% and pictures with web colors only 50.0%.
- **Random and readable blocks** are found equally often, 88.4% and 87.5%. The search does not use what the data holds.
- **Wrong finds:** 0 of 6,760 unchanged pictures, and 0 of 1,296 pictures that repeat by nature.
- **Wrong finds beside other hidden data:** in 11 of 5,904 pictures with data that is stored once, the search says that bits
  repeat. 9 of them have 16-bit color (2.2% of these), and 2 are tiled textures (1.4%).
- **Two targets were missed.** Screenshots stay under the 80% that were planned, and the exact length of a block is right in 97.3%
  of the finds instead of 98%. Nothing was changed after the measurement.
- **Nothing else changed:** 960 full analyses gave the same findings, texts and measurements as before.
- **Cost:** 0.08 s more at 1 megapixel and 2.3 s more at 24. The peak memory of the analysis did not grow in ordinary photographs.

## How it was measured

- **Rules:** every limit was chosen with the older sets and with `tuning-4`, which adds pixel art, palette images and textures. The rules
  were fixed in commit a58659e before this measurement, which ran once. The set `test-4` has not been used.
- **Pictures:** `validation-4` in 16 categories, and the textures of `validation-5`, alone and as tiles. Pictures above half a megapixel
  are cut to that size.
- **Hidden data:** 49 cases with 8 pictures in each category, where the data fits. Random blocks stand for encrypted and compressed data.
  Everything random follows from the SHA-256 of the picture and the name of the case.
- **Found** means the right place, plane and channel. Ranges in brackets are 95% confidence intervals. One picture serves for several
  cases, so the intervals are narrower than they would be with new pictures everywhere.
- **Precision and F1** depend on how common such pictures are. They are given for the case that half of all pictures hold repeated
  data, and for 1 in 100. With no wrong find, precision is 100%, but the true rate of wrong finds can be up to 0.06%.
- **Hidden data that does not repeat** fills 30% of plane 0 once. A find there is wrong, although the picture does hold data.

## Targets

| Target, set before the work | Result | Met |
| --- | --- | --- |
| Photographs: at least 95% found | 99.4% to 100% in six categories | yes |
| Artwork: at least 80% | 94.1% | yes |
| Screenshots: at least 80% | 76.7% (72.0% to 80.8%) | **no** |
| Clip art: at least 65% | 71.0% | yes |
| Wrong finds in unchanged pictures: at most 0.2%, and 1% in any category | 0 of 6,760 | yes |
| Wrong finds in natural repetition: at most 0.5% | 0 of 1,296 | yes |
| Block length right: at least 98% | 97.3% | **no** |
| Bit plane right: at least 98% | 100.0% | yes |
| Start and end within one block: at least 95% | 99.7% | yes |
| Older findings and texts the same | 960 of 960 analyses | yes |
| Added time at 1, 8 and 24 megapixels: at most 0.2, 1.3 and 4.0 s | 0.08, 0.74 and 2.3 s for photographs, 0.20 s for screenshots at 1 | yes |
| Added memory of the search at 24 megapixels: at most 150 MB | 91 MB in the worst case | yes |

**Screenshots:** a place only counts when its higher bits differ from those of the next copy. In the missed cases this is so at 21% of the places
(median), against 49% in the found ones. Screenshots also have few colors, so the same pairs of values return and count less. **Block length:** 122 of 141 errors come from separate copies. The bits between them can be equal by chance or by color, and
then count as part of the block.

## Pictures without repeated data

Every find here is wrong.

| Category | Unchanged | Hidden data that does not repeat | Repeats by nature |
| --- | --- | --- | --- |
| photographs from JPEG files | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 5.1%), 0 of 72 |
| large photographs | 0.0% (0.0% to 3.1%), 0 of 120 | 0.0% (0.0% to 3.1%), 0 of 120 | 0.0% (0.0% to 5.1%), 0 of 72 |
| reduced photographs | 0.0% (0.0% to 3.1%), 0 of 120 | 0.0% (0.0% to 3.1%), 0 of 120 | 0.0% (0.0% to 5.1%), 0 of 72 |
| lossless photographs | 0.0% (0.0% to 2.6%), 0 of 143 | 0.0% (0.0% to 2.6%), 0 of 143 | 0.0% (0.0% to 5.1%), 0 of 72 |
| resized photographs | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 5.1%), 0 of 72 |
| recolored photographs | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 5.1%), 0 of 72 |
| screenshots | 0.0% (0.0% to 0.7%), 0 of 550 | 0.0% (0.0% to 0.8%), 0 of 464 | 0.0% (0.0% to 5.1%), 0 of 72 |
| artwork | 0.0% (0.0% to 1.1%), 0 of 353 | 0.0% (0.0% to 1.1%), 0 of 353 | 0.0% (0.0% to 5.1%), 0 of 72 |
| clip art | 0.0% (0.0% to 1.2%), 0 of 307 | 0.0% (0.0% to 1.2%), 0 of 307 | 0.0% (0.0% to 5.1%), 0 of 72 |
| icons | 0.0% (0.0% to 0.3%), 0 of 1177 | 0.0% (0.0% to 0.8%), 0 of 464 | 0.0% (0.0% to 5.1%), 0 of 72 |
| pixel art | 0.0% (0.0% to 1.0%), 0 of 385 | 0.0% (0.0% to 1.0%), 0 of 385 | 0.0% (0.0% to 5.1%), 0 of 72 |
| palette images, as RGB | 0.0% (0.0% to 0.7%), 0 of 521 | 0.0% (0.0% to 0.8%), 0 of 464 | 0.0% (0.0% to 5.1%), 0 of 72 |
| quantized, 256 colors | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 5.1%), 0 of 72 |
| quantized, 32 colors, dithered | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 5.1%), 0 of 72 |
| quantized, web colors, dithered | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% (0.0% to 5.1%), 0 of 72 |
| 16-bit color | 0.0% (0.0% to 1.0%), 0 of 400 | 2.2% (1.2% to 4.2%), 9 of 400 | 0.0% (0.0% to 5.1%), 0 of 72 |
| textures | 0.0% (0.0% to 2.6%), 0 of 142 | 0.0% (0.0% to 2.6%), 0 of 142 | 0.0% (0.0% to 5.1%), 0 of 72 |
| textures, tiled | 0.0% (0.0% to 2.6%), 0 of 142 | 1.4% (0.4% to 5.0%), 2 of 142 | 0.0% (0.0% to 5.1%), 0 of 72 |
| all | 0.0% (0.0% to 0.1%), 0 of 6760 | 0.2% (0.1% to 0.3%), 11 of 5904 | 0.0% (0.0% to 0.3%), 0 of 1296 |

| Repeats by nature | Wrong finds |
| --- | --- |
| tiles | 0.0% (0.0% to 2.6%), 0 of 144 |
| tiles under a gradient | 0.0% (0.0% to 2.6%), 0 of 144 |
| tiles in steps of brightness | 0.0% (0.0% to 2.6%), 0 of 144 |
| tiles with noise | 0.0% (0.0% to 2.6%), 0 of 144 |
| mirrored | 0.0% (0.0% to 2.6%), 0 of 144 |
| copied part | 0.0% (0.0% to 2.6%), 0 of 144 |
| copied part, lighter | 0.0% (0.0% to 2.6%), 0 of 144 |
| enlarged | 0.0% (0.0% to 2.6%), 0 of 144 |
| ordered pattern | 0.0% (0.0% to 2.6%), 0 of 144 |

## Repeated data by category

Blocks of 64 bytes or more that replace bits. A find only counts when it is at the right place, in the right plane and channel. Precision and F1 use the wrong finds in unchanged pictures.

| Category | Recall | False negatives | False positives | Precision, half | F1, half | Precision, 1% | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 99.4% (98.0% to 99.8%), 358 of 360 | 0.6% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.7% | 100.0% | 99.7% |
| large photographs | 99.4% (98.0% to 99.8%), 358 of 360 | 0.6% | 0.0% (0.0% to 3.1%), 0 of 120 | 100.0% | 99.7% | 100.0% | 99.7% |
| reduced photographs | 99.4% (97.9% to 99.8%), 347 of 349 | 0.6% | 0.0% (0.0% to 3.1%), 0 of 120 | 100.0% | 99.7% | 100.0% | 99.7% |
| lossless photographs | 100.0% (98.9% to 100.0%), 356 of 356 | 0.0% | 0.0% (0.0% to 2.6%), 0 of 143 | 100.0% | 100.0% | 100.0% | 100.0% |
| resized photographs | 99.4% (98.0% to 99.8%), 358 of 360 | 0.6% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.7% | 100.0% | 99.7% |
| recolored photographs | 99.7% (98.4% to 100.0%), 359 of 360 | 0.3% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.9% | 100.0% | 99.9% |
| screenshots | 76.7% (72.0% to 80.8%), 273 of 356 | 23.3% | 0.0% (0.0% to 0.7%), 0 of 550 | 100.0% | 86.8% | 100.0% | 86.8% |
| artwork | 94.1% (91.1% to 96.2%), 321 of 341 | 5.9% | 0.0% (0.0% to 1.1%), 0 of 353 | 100.0% | 97.0% | 100.0% | 97.0% |
| clip art | 71.0% (66.0% to 75.6%), 240 of 338 | 29.0% | 0.0% (0.0% to 1.2%), 0 of 307 | 100.0% | 83.0% | 100.0% | 83.0% |
| icons | 88.2% (78.5% to 93.9%), 60 of 68 | 11.8% | 0.0% (0.0% to 0.3%), 0 of 1177 | 100.0% | 93.8% | 100.0% | 93.8% |
| pixel art | 65.4% (59.4% to 70.9%), 168 of 257 | 34.6% | 0.0% (0.0% to 1.0%), 0 of 385 | 100.0% | 79.1% | 100.0% | 79.1% |
| palette images, as RGB | 69.4% (64.2% to 74.2%), 225 of 324 | 30.6% | 0.0% (0.0% to 0.7%), 0 of 521 | 100.0% | 82.0% | 100.0% | 82.0% |
| quantized, 256 colors | 99.4% (98.0% to 99.8%), 358 of 360 | 0.6% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.7% | 100.0% | 99.7% |
| quantized, 32 colors, dithered | 98.3% (96.4% to 99.2%), 354 of 360 | 1.7% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.2% | 100.0% | 99.2% |
| quantized, web colors, dithered | 50.0% (44.9% to 55.1%), 180 of 360 | 50.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 66.7% | 100.0% | 66.7% |
| 16-bit color | 98.6% (96.8% to 99.4%), 355 of 360 | 1.4% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.3% | 100.0% | 99.3% |
| textures | 85.7% (81.3% to 89.3%), 252 of 294 | 14.3% | 0.0% (0.0% to 2.6%), 0 of 142 | 100.0% | 92.3% | 100.0% | 92.3% |
| textures, tiled | 85.6% (81.5% to 88.8%), 308 of 360 | 14.4% | 0.0% (0.0% to 2.6%), 0 of 142 | 100.0% | 92.2% | 100.0% | 92.2% |
| all | 88.3% (87.5% to 89.1%), 5230 of 5923 | 11.7% | 0.0% (0.0% to 0.1%), 0 of 6760 | 100.0% | 93.8% | 100.0% | 93.8% |

Recall for random and for structured blocks, and for blocks under 64 bytes.

| Category | Random blocks | Structured blocks | Under 64 bytes |
| --- | --- | --- | --- |
| photographs from JPEG files | 99.4% (97.7% to 99.8%), 310 of 312 | 100.0% (92.6% to 100.0%), 48 of 48 | 54.7% (42.6% to 66.3%), 35 of 64 |
| large photographs | 99.4% (97.7% to 99.8%), 310 of 312 | 100.0% (92.6% to 100.0%), 48 of 48 | 60.9% (48.7% to 71.9%), 39 of 64 |
| reduced photographs | 99.3% (97.6% to 99.8%), 300 of 302 | 100.0% (92.4% to 100.0%), 47 of 47 | 65.6% (53.4% to 76.1%), 42 of 64 |
| lossless photographs | 100.0% (98.8% to 100.0%), 308 of 308 | 100.0% (92.6% to 100.0%), 48 of 48 | 59.4% (47.1% to 70.5%), 38 of 64 |
| resized photographs | 99.4% (97.7% to 99.8%), 310 of 312 | 100.0% (92.6% to 100.0%), 48 of 48 | 51.6% (39.6% to 63.4%), 33 of 64 |
| recolored photographs | 99.7% (98.2% to 99.9%), 311 of 312 | 100.0% (92.6% to 100.0%), 48 of 48 | 59.4% (47.1% to 70.5%), 38 of 64 |
| screenshots | 78.9% (74.0% to 83.1%), 243 of 308 | 62.5% (48.4% to 74.8%), 30 of 48 | 29.7% (19.9% to 41.8%), 19 of 64 |
| artwork | 93.5% (90.1% to 95.8%), 274 of 293 | 97.9% (89.1% to 99.6%), 47 of 48 | 51.6% (39.6% to 63.4%), 33 of 64 |
| clip art | 69.3% (63.8% to 74.3%), 201 of 290 | 81.2% (68.1% to 89.8%), 39 of 48 | 29.7% (19.9% to 41.8%), 19 of 64 |
| icons | 87.9% (77.1% to 94.0%), 51 of 58 | 90.0% (59.6% to 98.2%), 9 of 10 | 42.3% (29.9% to 55.8%), 22 of 52 |
| pixel art | 64.0% (57.5% to 70.0%), 142 of 222 | 74.3% (57.9% to 85.8%), 26 of 35 | 29.7% (19.9% to 41.8%), 19 of 64 |
| palette images, as RGB | 68.2% (62.5% to 73.4%), 191 of 280 | 77.3% (63.0% to 87.2%), 34 of 44 | 28.1% (18.6% to 40.1%), 18 of 64 |
| quantized, 256 colors | 99.4% (97.7% to 99.8%), 310 of 312 | 100.0% (92.6% to 100.0%), 48 of 48 | 57.8% (45.6% to 69.1%), 37 of 64 |
| quantized, 32 colors, dithered | 98.4% (96.3% to 99.3%), 307 of 312 | 97.9% (89.1% to 99.6%), 47 of 48 | 54.7% (42.6% to 66.3%), 35 of 64 |
| quantized, web colors, dithered | 53.8% (48.3% to 59.3%), 168 of 312 | 25.0% (14.9% to 38.8%), 12 of 48 | 17.2% (9.9% to 28.2%), 11 of 64 |
| 16-bit color | 98.7% (96.8% to 99.5%), 308 of 312 | 97.9% (89.1% to 99.6%), 47 of 48 | 50.0% (38.1% to 61.9%), 32 of 64 |
| textures | 85.8% (81.0% to 89.6%), 218 of 254 | 85.0% (70.9% to 92.9%), 34 of 40 | 31.7% (21.6% to 44.0%), 20 of 63 |
| textures, tiled | 85.9% (81.6% to 89.3%), 268 of 312 | 83.3% (70.4% to 91.3%), 40 of 48 | 39.1% (28.1% to 51.3%), 25 of 64 |
| all | 88.4% (87.5% to 89.3%), 4530 of 5123 | 87.5% (85.0% to 89.6%), 700 of 800 | 45.2% (42.3% to 48.1%), 515 of 1139 |

What a find says about the data, when it is right.

| Category | Block length right | Number of copies right | Bit plane right | Channels right | Start and end right |
| --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 98.9% | 99.7% | 100.0% | 100.0% | 100.0% |
| large photographs | 99.4% | 99.7% | 100.0% | 100.0% | 100.0% |
| reduced photographs | 99.4% | 99.7% | 100.0% | 100.0% | 99.7% |
| lossless photographs | 98.9% | 100.0% | 100.0% | 100.0% | 100.0% |
| resized photographs | 99.4% | 100.0% | 100.0% | 100.0% | 99.7% |
| recolored photographs | 99.2% | 100.0% | 100.0% | 99.7% | 100.0% |
| screenshots | 93.8% | 100.0% | 100.0% | 100.0% | 100.0% |
| artwork | 96.3% | 99.7% | 100.0% | 100.0% | 99.4% |
| clip art | 92.9% | 100.0% | 100.0% | 100.0% | 100.0% |
| icons | 95.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| pixel art | 89.9% | 99.4% | 100.0% | 98.8% | 100.0% |
| palette images, as RGB | 92.9% | 99.6% | 100.0% | 99.6% | 100.0% |
| quantized, 256 colors | 99.4% | 100.0% | 100.0% | 100.0% | 100.0% |
| quantized, 32 colors, dithered | 98.0% | 99.7% | 100.0% | 99.7% | 99.4% |
| quantized, web colors, dithered | 96.7% | 98.9% | 100.0% | 93.9% | 100.0% |
| 16-bit color | 96.9% | 98.9% | 100.0% | 99.7% | 98.9% |
| textures | 97.6% | 100.0% | 100.0% | 99.6% | 100.0% |
| textures, tiled | 96.8% | 99.4% | 100.0% | 98.7% | 98.7% |
| all | 97.3% | 99.7% | 100.0% | 99.6% | 99.7% |

## By block length

| Hidden data | Recall | Block length right | Number of copies right | Bit plane right | Channels right | Start and end right |
| --- | --- | --- | --- | --- | --- | --- |
| 16 bytes, 30% filled, random start, RGB plane 0 | 55.6% (47.4% to 63.5%), 79 of 142 | 59.5% | 100.0% | 100.0% | 98.7% | 100.0% |
| 32 bytes, 30% filled, random start, RGB plane 0 | 90.8% (84.9% to 94.5%), 128 of 141 | 86.7% | 100.0% | 100.0% | 99.2% | 99.2% |
| 64 bytes, 30% filled, random start, RGB plane 0 | 93.5% (88.1% to 96.5%), 129 of 138 | 97.7% | 100.0% | 100.0% | 100.0% | 100.0% |
| 128 bytes, 30% filled, random start, RGB plane 0 | 92.6% (87.0% to 96.0%), 126 of 136 | 99.2% | 100.0% | 100.0% | 97.6% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 0 | 91.9% (86.0% to 95.4%), 124 of 135 | 100.0% | 100.0% | 100.0% | 99.2% | 100.0% |
| 2,000 bytes, 30% filled, random start, RGB plane 0 | 96.1% (91.1% to 98.3%), 122 of 127 | 100.0% | 100.0% | 100.0% | 99.2% | 100.0% |
| 8,000 bytes, 30% filled, random start, RGB plane 0 | 90.7% (83.6% to 94.8%), 97 of 107 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

## By number of copies

| Hidden data | Recall | Block length right | Number of copies right | Bit plane right | Channels right | Start and end right |
| --- | --- | --- | --- | --- | --- | --- |
| 16 bytes, 2 copies, random start, RGB plane 0 | 0.0% (0.0% to 2.6%), 0 of 144 | none | none | none | none | none |
| 32 bytes, 2 copies, random start, RGB plane 0 | 26.4% (19.9% to 34.1%), 38 of 144 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 64 bytes, 2 copies, random start, RGB plane 0 | 64.1% (55.9% to 71.5%), 91 of 142 | 100.0% | 98.9% | 100.0% | 100.0% | 98.9% |
| 128 bytes, 2 copies, random start, RGB plane 0 | 70.2% (62.2% to 77.1%), 99 of 141 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 2 copies, random start, RGB plane 0 | 77.9% (70.3% to 83.9%), 109 of 140 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 2,000 bytes, 2 copies, random start, RGB plane 0 | 86.5% (79.6% to 91.3%), 115 of 133 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 8,000 bytes, 2 copies, random start, RGB plane 0 | 93.3% (87.3% to 96.6%), 111 of 119 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 16 bytes, 4 copies, random start, RGB plane 0 | 18.8% (13.2% to 25.9%), 27 of 144 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 32 bytes, 4 copies, random start, RGB plane 0 | 56.6% (48.5% to 64.5%), 81 of 143 | 100.0% | 98.8% | 100.0% | 100.0% | 98.8% |
| 64 bytes, 4 copies, random start, RGB plane 0 | 80.3% (73.0% to 86.0%), 114 of 142 | 100.0% | 98.2% | 100.0% | 100.0% | 98.2% |
| 128 bytes, 4 copies, random start, RGB plane 0 | 79.7% (72.2% to 85.6%), 110 of 138 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 4 copies, random start, RGB plane 0 | 88.3% (81.9% to 92.7%), 121 of 137 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 2,000 bytes, 4 copies, random start, RGB plane 0 | 92.1% (86.1% to 95.7%), 117 of 127 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 8,000 bytes, 4 copies, random start, RGB plane 0 | 97.3% (92.5% to 99.1%), 110 of 113 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 16 bytes, 16 copies, random start, RGB plane 0 | 38.3% (30.7% to 46.5%), 54 of 141 | 59.3% | 57.4% | 100.0% | 98.1% | 100.0% |
| 32 bytes, 16 copies, random start, RGB plane 0 | 77.1% (69.5% to 83.3%), 108 of 140 | 90.7% | 89.8% | 100.0% | 99.1% | 99.1% |
| 64 bytes, 16 copies, random start, RGB plane 0 | 80.6% (73.2% to 86.3%), 112 of 139 | 100.0% | 98.2% | 100.0% | 98.2% | 100.0% |
| 128 bytes, 16 copies, random start, RGB plane 0 | 84.1% (77.0% to 89.2%), 116 of 138 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 16 copies, random start, RGB plane 0 | 91.9% (86.1% to 95.4%), 125 of 136 | 99.2% | 98.4% | 100.0% | 99.2% | 100.0% |
| 2,000 bytes, 16 copies, random start, RGB plane 0 | 93.8% (87.7% to 96.9%), 105 of 112 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 8,000 bytes, 16 copies, random start, RGB plane 0 | 100.0% (95.9% to 100.0%), 90 of 90 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

## By distribution

| Hidden data | Recall | Block length right | Number of copies right | Bit plane right | Channels right | Start and end right |
| --- | --- | --- | --- | --- | --- | --- |
| 500 bytes, 5% filled, random start, RGB plane 0 | 86.7% (79.8% to 91.5%), 111 of 128 | 100.0% | 100.0% | 100.0% | 99.1% | 100.0% |
| 500 bytes, 30% filled, from the first pixel, RGB plane 0 | 93.3% (87.8% to 96.5%), 126 of 135 | 99.2% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 100% filled, from the first pixel, RGB plane 0 | 96.3% (91.6% to 98.4%), 130 of 135 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 2 copies, separate copies, RGB plane 0 | 83.8% (76.7% to 89.1%), 114 of 136 | 90.4% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 4 copies, separate copies, RGB plane 0 | 84.4% (77.4% to 89.6%), 114 of 135 | 90.4% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 16 copies, separate copies, RGB plane 0 | 96.9% (92.4% to 98.8%), 126 of 130 | 67.5% | 98.4% | 100.0% | 100.0% | 99.2% |
| 128 bytes, 4 copies, separate copies, RGB plane 0 | 78.6% (71.1% to 84.6%), 110 of 140 | 91.8% | 99.1% | 100.0% | 99.1% | 99.1% |
| 128 bytes, 16 copies, separate copies, RGB plane 0 | 82.6% (75.4% to 88.0%), 114 of 138 | 82.5% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 12 copies, two parts, RGB plane 0 | 92.5% (86.8% to 95.9%), 124 of 134 | 99.2% | 99.2% | 100.0% | 99.2% | 100.0% |
| 500 bytes, 16 copies, copies at regular distances, RGB plane 0 | 80.6% (73.0% to 86.5%), 104 of 129 | 71.2% | 100.0% | 100.0% | 99.0% | 100.0% |

## By channels and bit planes

| Hidden data | Recall | Block length right | Number of copies right | Bit plane right | Channels right | Start and end right |
| --- | --- | --- | --- | --- | --- | --- |
| 500 bytes, 30% filled, random start, RGB plane 1 | 94.0% (88.7% to 96.9%), 126 of 134 | 100.0% | 100.0% | 100.0% | 99.2% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 2 | 96.2% (91.5% to 98.4%), 128 of 133 | 100.0% | 100.0% | 100.0% | 100.0% | 99.2% |
| 500 bytes, 30% filled, random start, RGB plane 3 | 93.3% (87.7% to 96.4%), 125 of 134 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 4 | 92.3% (86.4% to 95.8%), 120 of 130 | 99.2% | 100.0% | 100.0% | 99.2% | 99.2% |
| 500 bytes, 30% filled, random start, R plane 0 | 94.7% (89.4% to 97.4%), 124 of 131 | 100.0% | 100.0% | 100.0% | 100.0% | 98.4% |
| 500 bytes, 30% filled, random start, G plane 0 | 92.4% (86.6% to 95.8%), 122 of 132 | 100.0% | 100.0% | 100.0% | 100.0% | 99.2% |
| 500 bytes, 30% filled, random start, B plane 0 | 91.0% (84.9% to 94.8%), 121 of 133 | 100.0% | 100.0% | 100.0% | 100.0% | 99.2% |
| 500 bytes, 30% filled, random start, RG plane 0 | 90.8% (84.7% to 94.7%), 119 of 131 | 93.3% | 100.0% | 100.0% | 93.3% | 99.2% |
| 500 bytes, 30% filled, random start, RGB plane 0+1 | 95.6% (90.6% to 97.9%), 129 of 135 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

## By structured data

| Hidden data | Recall | Block length right | Number of copies right | Bit plane right | Channels right | Start and end right |
| --- | --- | --- | --- | --- | --- | --- |
| prose, 80 bytes, 8 copies, random start, RGB plane 0 | 80.1% (72.8% to 85.9%), 113 of 141 | 99.1% | 99.1% | 100.0% | 100.0% | 99.1% |
| prose, 500 bytes, 8 copies, random start, RGB plane 0 | 87.9% (81.2% to 92.4%), 116 of 132 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| JSON messages, 80 bytes, 8 copies, random start, RGB plane 0 | 83.9% (76.9% to 89.1%), 115 of 137 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| JSON messages, 500 bytes, 8 copies, random start, RGB plane 0 | 94.0% (88.7% to 96.9%), 126 of 134 | 100.0% | 99.2% | 100.0% | 100.0% | 99.2% |
| Base64, 500 bytes, 8 copies, random start, RGB plane 0 | 90.9% (84.8% to 94.7%), 120 of 132 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| Python, 2,000 bytes, 8 copies, random start, RGB plane 0 | 88.7% (81.9% to 93.2%), 110 of 124 | 98.2% | 98.2% | 100.0% | 100.0% | 100.0% |

## By way of writing

| Hidden data | Recall | Block length right | Number of copies right | Bit plane right | Channels right | Start and end right |
| --- | --- | --- | --- | --- | --- | --- |
| 500 bytes, 30% filled, random start, RGB plane 0, LSB matching | 94.9% (89.8% to 97.5%), 130 of 137 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 0, columns | 48.1% (39.9% to 56.5%), 65 of 135 | 98.5% | 100.0% | 100.0% | 98.5% | 98.5% |
| 500 bytes, 30% filled, random start, RGB plane 0, 0.1% damaged | 86.7% (79.9% to 91.4%), 117 of 135 | 93.2% | 100.0% | 100.0% | 94.9% | 96.6% |
| 500 bytes, 30% filled, random start, RGB plane 0, 1% damaged | 73.3% (65.3% to 80.1%), 99 of 135 | 90.9% | 100.0% | 100.0% | 99.0% | 94.9% |
| 500 bytes, 30% filled, random start, RGB plane 0, every second value | 0.0% (0.0% to 2.8%), 0 of 131 | none | none | none | none | none |

## By category and case

Recall in each category.

| Hidden data | photographs from JPEG files | large photographs | reduced photographs | lossless photographs | resized photographs | recolored photographs | screenshots | artwork | clip art | icons | pixel art | palette images, as RGB | quantized, 256 colors | quantized, 32 colors, dithered | quantized, web colors, dithered | 16-bit color | textures | textures, tiled |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 16 bytes, 30% filled, random start, RGB plane 0 | 62.5% | 87.5% | 75.0% | 62.5% | 50.0% | 62.5% | 25.0% | 75.0% | 50.0% | 33.3% | 62.5% | 50.0% | 62.5% | 75.0% | 25.0% | 50.0% | 37.5% | 50.0% |
| 32 bytes, 30% filled, random start, RGB plane 0 | 87.5% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 87.5% | 100.0% | 87.5% | 80.0% | 75.0% | 87.5% | 100.0% | 100.0% | 75.0% | 100.0% | 75.0% | 87.5% |
| 64 bytes, 30% filled, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 75.0% | 66.7% | 75.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 85.7% | 87.5% |
| 128 bytes, 30% filled, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% | 100.0% | 62.5% | 87.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% |
| 500 bytes, 30% filled, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none | 62.5% | 62.5% | 100.0% | 100.0% | 75.0% | 100.0% | 71.4% | 87.5% |
| 2,000 bytes, 30% filled, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | none | 100.0% | 62.5% | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | 100.0% |
| 8,000 bytes, 30% filled, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 66.7% | none | none | 100.0% | 100.0% | 100.0% | 37.5% | 100.0% | 100.0% | 87.5% |
| 16 bytes, 2 copies, random start, RGB plane 0 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 32 bytes, 2 copies, random start, RGB plane 0 | 50.0% | 37.5% | 50.0% | 62.5% | 37.5% | 50.0% | 0.0% | 0.0% | 0.0% | 12.5% | 0.0% | 12.5% | 50.0% | 37.5% | 0.0% | 25.0% | 0.0% | 50.0% |
| 64 bytes, 2 copies, random start, RGB plane 0 | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | 87.5% | 37.5% | 50.0% | 37.5% | 71.4% | 37.5% | 25.0% | 87.5% | 75.0% | 0.0% | 50.0% | 57.1% | 50.0% |
| 128 bytes, 2 copies, random start, RGB plane 0 | 87.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 12.5% | 62.5% | 25.0% | 100.0% | 12.5% | 62.5% | 87.5% | 87.5% | 12.5% | 100.0% | 75.0% | 50.0% |
| 500 bytes, 2 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 37.5% | 87.5% | 62.5% | 100.0% | 37.5% | 50.0% | 100.0% | 100.0% | 25.0% | 100.0% | 75.0% | 37.5% |
| 2,000 bytes, 2 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 87.5% | 87.5% | 75.0% | 100.0% | 60.0% | 75.0% | 100.0% | 100.0% | 12.5% | 100.0% | 100.0% | 75.0% |
| 8,000 bytes, 2 copies, random start, RGB plane 0 | 100.0% | 87.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none | 0.0% | 75.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% |
| 16 bytes, 4 copies, random start, RGB plane 0 | 25.0% | 62.5% | 25.0% | 37.5% | 12.5% | 37.5% | 0.0% | 25.0% | 0.0% | 12.5% | 0.0% | 0.0% | 50.0% | 12.5% | 0.0% | 25.0% | 0.0% | 12.5% |
| 32 bytes, 4 copies, random start, RGB plane 0 | 75.0% | 50.0% | 87.5% | 75.0% | 87.5% | 87.5% | 25.0% | 62.5% | 25.0% | 87.5% | 37.5% | 25.0% | 87.5% | 62.5% | 0.0% | 50.0% | 71.4% | 25.0% |
| 64 bytes, 4 copies, random start, RGB plane 0 | 87.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% | 50.0% | 62.5% | 100.0% | 62.5% | 50.0% | 100.0% | 100.0% | 12.5% | 100.0% | 62.5% | 100.0% |
| 128 bytes, 4 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 25.0% | 75.0% | 37.5% | 50.0% | 62.5% | 12.5% | 100.0% | 100.0% | 75.0% | 100.0% | 87.5% | 100.0% |
| 500 bytes, 4 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 75.0% | 100.0% | 71.4% | 50.0% | 100.0% | 87.5% | 50.0% | 100.0% | 100.0% | 87.5% |
| 2,000 bytes, 4 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 87.5% | 87.5% | 100.0% | 100.0% | 60.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% |
| 8,000 bytes, 4 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 80.0% | none | none | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 83.3% | 100.0% |
| 16 bytes, 16 copies, random start, RGB plane 0 | 50.0% | 50.0% | 100.0% | 50.0% | 37.5% | 50.0% | 25.0% | 50.0% | 12.5% | 80.0% | 12.5% | 0.0% | 25.0% | 50.0% | 0.0% | 50.0% | 25.0% | 37.5% |
| 32 bytes, 16 copies, random start, RGB plane 0 | 87.5% | 100.0% | 87.5% | 87.5% | 100.0% | 87.5% | 75.0% | 100.0% | 62.5% | 75.0% | 50.0% | 50.0% | 87.5% | 100.0% | 37.5% | 100.0% | 50.0% | 50.0% |
| 64 bytes, 16 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 87.5% | 37.5% | 33.3% | 37.5% | 37.5% | 100.0% | 100.0% | 37.5% | 100.0% | 87.5% | 75.0% |
| 128 bytes, 16 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 50.0% | 100.0% | 50.0% | 50.0% | 100.0% | 100.0% | 37.5% | 100.0% | 87.5% | 75.0% |
| 500 bytes, 16 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | none | 100.0% | 87.5% | 100.0% | 100.0% | 12.5% | 100.0% | 100.0% | 87.5% |
| 2,000 bytes, 16 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none | 100.0% | 40.0% | 100.0% | 100.0% | 75.0% | 100.0% | 75.0% | 87.5% |
| 8,000 bytes, 16 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | none | none | none | none | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 5% filled, random start, RGB plane 0 | 100.0% | 87.5% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 50.0% | none | 75.0% | 57.1% | 100.0% | 100.0% | 50.0% | 100.0% | 83.3% | 87.5% |
| 500 bytes, 30% filled, from the first pixel, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 87.5% | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | 62.5% | 100.0% | 85.7% | 75.0% |
| 500 bytes, 100% filled, from the first pixel, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | none | 62.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 85.7% | 100.0% |
| 500 bytes, 2 copies, separate copies, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% | 100.0% | 75.0% | none | 37.5% | 62.5% | 100.0% | 100.0% | 12.5% | 100.0% | 75.0% | 100.0% |
| 500 bytes, 4 copies, separate copies, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 50.0% | 100.0% | 62.5% | 50.0% | 100.0% | 100.0% | 37.5% | 100.0% | 83.3% | 100.0% |
| 500 bytes, 16 copies, separate copies, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | none | 100.0% | 87.5% | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | 87.5% |
| 128 bytes, 4 copies, separate copies, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 25.0% | 100.0% | 50.0% | 100.0% | 37.5% | 37.5% | 100.0% | 100.0% | 0.0% | 100.0% | 75.0% | 100.0% |
| 128 bytes, 16 copies, separate copies, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% | 100.0% | 37.5% | 75.0% | 85.7% | 37.5% | 100.0% | 100.0% | 25.0% | 100.0% | 71.4% | 87.5% |
| 500 bytes, 12 copies, two parts, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 87.5% | none | 83.3% | 87.5% | 100.0% | 100.0% | 37.5% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 87.5% | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | 50.0% | 100.0% | 85.7% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 2 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 40.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 85.7% | 87.5% |
| 500 bytes, 30% filled, random start, RGB plane 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 66.7% | 87.5% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 75.0% |
| 500 bytes, 30% filled, random start, RGB plane 4 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | 62.5% | 100.0% | 83.3% | 75.0% |
| 500 bytes, 30% filled, random start, R plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 83.3% | 83.3% | 100.0% | 100.0% | 75.0% | 100.0% | 100.0% | 87.5% |
| 500 bytes, 30% filled, random start, G plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 60.0% | 83.3% | 100.0% | 100.0% | 62.5% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 30% filled, random start, B plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 80.0% | 87.5% | 100.0% | 87.5% | 50.0% | 100.0% | 85.7% | 75.0% |
| 500 bytes, 30% filled, random start, RG plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 62.5% | none | 40.0% | 87.5% | 100.0% | 100.0% | 75.0% | 100.0% | 66.7% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 0+1 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 87.5% | 75.0% | 100.0% | 100.0% | 100.0% | 100.0% | 83.3% | 100.0% |
| prose, 80 bytes, 8 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 37.5% | 100.0% | 62.5% | 80.0% | 62.5% | 50.0% | 100.0% | 100.0% | 12.5% | 87.5% | 87.5% | 62.5% |
| prose, 500 bytes, 8 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% | 87.5% | 62.5% | none | 100.0% | 87.5% | 100.0% | 100.0% | 50.0% | 100.0% | 85.7% | 62.5% |
| JSON messages, 80 bytes, 8 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 87.5% | 100.0% | 37.5% | 75.0% | 100.0% | 87.5% | 12.5% | 100.0% | 71.4% | 100.0% |
| JSON messages, 500 bytes, 8 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 87.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 25.0% | 100.0% | 100.0% | 100.0% |
| Base64, 500 bytes, 8 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 62.5% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 100.0% | 37.5% | 100.0% | 83.3% | 87.5% |
| Python, 2,000 bytes, 8 copies, random start, RGB plane 0 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 75.0% | 100.0% | 87.5% | 100.0% | 75.0% | 75.0% | 100.0% | 100.0% | 12.5% | 100.0% | 75.0% | 87.5% |
| 500 bytes, 30% filled, random start, RGB plane 0, LSB matching | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 50.0% | 62.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 0, columns | 0.0% | 0.0% | 75.0% | 12.5% | 12.5% | 25.0% | 100.0% | 87.5% | 75.0% | 100.0% | 100.0% | 75.0% | 12.5% | 0.0% | 87.5% | 12.5% | 57.1% | 87.5% |
| 500 bytes, 30% filled, random start, RGB plane 0, 0.1% damaged | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 87.5% | 100.0% | 87.5% | none | 42.9% | 50.0% | 100.0% | 100.0% | 25.0% | 100.0% | 75.0% | 100.0% |
| 500 bytes, 30% filled, random start, RGB plane 0, 1% damaged | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 50.0% | 62.5% | 25.0% | 100.0% | 28.6% | 25.0% | 100.0% | 100.0% | 0.0% | 100.0% | 50.0% | 87.5% |
| 500 bytes, 30% filled, random start, RGB plane 0, every second value | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| 500 bytes, 16 copies, copies at regular distances, RGB plane 0 | 100.0% | 100.0% | 87.5% | 100.0% | 100.0% | 100.0% | 62.5% | 87.5% | 37.5% | none | 50.0% | 50.0% | 100.0% | 100.0% | 37.5% | 100.0% | 80.0% | 62.5% |

## The cases of `evaluate`

These were also measured with 1.5.0. Any alarm means the older pixel tests.

| Hidden data | Says that data repeats | Any alarm of the pixel tests | Either |
| --- | --- | --- | --- |
| RGB plane 0, in order, block of 64 bytes, 10% | 83.6% (76.6% to 88.8%), 117 of 140 | 76.4% (68.8% to 82.7%), 107 of 140 | 89.3% (83.1% to 93.4%), 125 of 140 |
| RGB plane 0, in order, block of 64 bytes, 30% | 90.1% (84.0% to 94.0%), 127 of 141 | 86.5% (79.9% to 91.2%), 122 of 141 | 98.6% (95.0% to 99.6%), 139 of 141 |
| RGB plane 0, in order, block of 64 bytes, 100% | 97.9% (94.1% to 99.3%), 141 of 144 | 88.2% (81.9% to 92.5%), 127 of 144 | 99.3% (96.2% to 99.9%), 143 of 144 |
| RGB plane 0, in order, block of 500 bytes, 10% | 83.7% (76.4% to 89.1%), 108 of 129 | 89.9% (83.5% to 94.0%), 116 of 129 | 93.8% (88.2% to 96.8%), 121 of 129 |
| RGB plane 0, in order, block of 500 bytes, 30% | 93.2% (87.6% to 96.4%), 124 of 133 | 97.7% (93.6% to 99.2%), 130 of 133 | 99.2% (95.9% to 99.9%), 132 of 133 |
| RGB plane 0, in order, block of 500 bytes, 100% | 93.3% (87.8% to 96.5%), 126 of 135 | 98.5% (94.8% to 99.6%), 133 of 135 | 98.5% (94.8% to 99.6%), 133 of 135 |
| RGB plane 0, in order, block of 5,000 bytes, 10% | 88.5% (80.1% to 93.6%), 77 of 87 | 89.7% (81.5% to 94.5%), 78 of 87 | 94.3% (87.2% to 97.5%), 82 of 87 |
| RGB plane 0, in order, block of 5,000 bytes, 30% | 96.3% (90.9% to 98.6%), 105 of 109 | 96.3% (90.9% to 98.6%), 105 of 109 | 100.0% (96.6% to 100.0%), 109 of 109 |
| RGB plane 0, in order, block of 5,000 bytes, 100% | 96.8% (92.1% to 98.7%), 121 of 125 | 99.2% (95.6% to 99.9%), 124 of 125 | 99.2% (95.6% to 99.9%), 124 of 125 |
| RGB plane 2, in order, block of 500 bytes, 30% | 96.2% (91.5% to 98.4%), 128 of 133 | 94.0% (88.6% to 96.9%), 125 of 133 | 97.7% (93.6% to 99.2%), 130 of 133 |
| G plane 0, in order, block of 500 bytes, 30% | 88.9% (82.2% to 93.3%), 112 of 126 | 89.7% (83.1% to 93.9%), 113 of 126 | 96.0% (91.0% to 98.3%), 121 of 126 |
| RGB plane 0, in order, random start, block of 500 bytes, 30% | 92.5% (86.7% to 95.9%), 123 of 133 | 94.7% (89.5% to 97.4%), 126 of 133 | 97.7% (93.6% to 99.2%), 130 of 133 |
| RGB plane 0, in order, text of 500 bytes, 30% | 97.0% (92.6% to 98.8%), 130 of 134 | 89.6% (83.2% to 93.7%), 120 of 134 | 100.0% (97.2% to 100.0%), 134 of 134 |
| RGB plane 0, in order, random start, text of 500 bytes, 30% | 91.8% (85.9% to 95.4%), 123 of 134 | 89.6% (83.2% to 93.7%), 120 of 134 | 98.5% (94.7% to 99.6%), 132 of 134 |
| photographs from JPEG files | 100.0% (96.7% to 100.0%), 112 of 112 | 100.0% (96.7% to 100.0%), 112 of 112 | 100.0% (96.7% to 100.0%), 112 of 112 |
| large photographs | 99.1% (95.1% to 99.8%), 111 of 112 | 100.0% (96.7% to 100.0%), 112 of 112 | 100.0% (96.7% to 100.0%), 112 of 112 |
| reduced photographs | 100.0% (96.5% to 100.0%), 105 of 105 | 95.2% (89.3% to 97.9%), 100 of 105 | 100.0% (96.5% to 100.0%), 105 of 105 |
| lossless photographs | 100.0% (96.6% to 100.0%), 108 of 108 | 85.2% (77.3% to 90.7%), 92 of 108 | 100.0% (96.6% to 100.0%), 108 of 108 |
| resized photographs | 100.0% (96.7% to 100.0%), 111 of 111 | 100.0% (96.7% to 100.0%), 111 of 111 | 100.0% (96.7% to 100.0%), 111 of 111 |
| recolored photographs | 100.0% (96.7% to 100.0%), 112 of 112 | 98.2% (93.7% to 99.5%), 110 of 112 | 100.0% (96.7% to 100.0%), 112 of 112 |
| screenshots | 92.6% (86.1% to 96.2%), 100 of 108 | 92.6% (86.1% to 96.2%), 100 of 108 | 98.1% (93.5% to 99.5%), 106 of 108 |
| artwork | 98.0% (92.9% to 99.4%), 97 of 99 | 90.9% (83.6% to 95.1%), 90 of 99 | 99.0% (94.5% to 99.8%), 98 of 99 |
| clip art | 76.5% (67.2% to 83.8%), 75 of 98 | 68.4% (58.6% to 76.7%), 67 of 98 | 88.8% (81.0% to 93.6%), 87 of 98 |
| icons | 78.3% (58.1% to 90.3%), 18 of 23 | 39.1% (22.2% to 59.2%), 9 of 23 | 78.3% (58.1% to 90.3%), 18 of 23 |
| pixel art | 66.2% (54.6% to 76.1%), 47 of 71 | 81.7% (71.2% to 89.0%), 58 of 71 | 85.9% (76.0% to 92.2%), 61 of 71 |
| palette images, as RGB | 75.0% (65.5% to 82.6%), 72 of 96 | 82.3% (73.5% to 88.6%), 79 of 96 | 91.7% (84.4% to 95.7%), 88 of 96 |
| quantized, 256 colors | 100.0% (96.7% to 100.0%), 112 of 112 | 99.1% (95.1% to 99.8%), 111 of 112 | 100.0% (96.7% to 100.0%), 112 of 112 |
| quantized, 32 colors, dithered | 99.1% (95.1% to 99.8%), 111 of 112 | 94.6% (88.8% to 97.5%), 106 of 112 | 100.0% (96.7% to 100.0%), 112 of 112 |
| quantized, web colors, dithered | 67.0% (57.8% to 75.0%), 75 of 112 | 93.8% (87.7% to 96.9%), 105 of 112 | 95.5% (90.0% to 98.1%), 107 of 112 |
| 16-bit color | 100.0% (96.7% to 100.0%), 112 of 112 | 96.4% (91.2% to 98.6%), 108 of 112 | 100.0% (96.7% to 100.0%), 112 of 112 |
| textures | 92.0% (84.5% to 96.1%), 81 of 88 | 80.7% (71.2% to 87.6%), 71 of 88 | 96.6% (90.5% to 98.8%), 85 of 88 |
| textures, tiled | 92.0% (85.4% to 95.7%), 103 of 112 | 93.8% (87.7% to 96.9%), 105 of 112 | 97.3% (92.4% to 99.1%), 109 of 112 |
| all | 92.2% (90.8% to 93.3%), 1662 of 1803 | 91.3% (89.9% to 92.5%), 1646 of 1803 | 97.3% (96.5% to 98.0%), 1755 of 1803 |

Time of the search for a picture of half a megapixel: 0.034 s in the middle, 0.586 s at most.

## Time and memory

The whole analysis of one picture in a new process, 5 pictures and 3 rounds for each line, 4 processors, middle values, both versions on the same
computer. "Before" is commit c8bbb04, with text at any position.

| Pictures | Megapixels | Before | Now | Peak memory before | Now |
| --- | --- | --- | --- | --- | --- |
| large photographs | 0.08 | 0.25 s | 0.27 s | 142 MB | 142 MB |
| large photographs | 0.5 | 0.46 s | 0.52 s | 149 MB | 149 MB |
| large photographs | 1 | 0.72 s | 0.80 s | 167 MB | 167 MB |
| large photographs | 4 | 1.94 s | 2.28 s | 295 MB | 295 MB |
| large photographs | 8 | 3.50 s | 4.24 s | 389 MB | 389 MB |
| large photographs | 24 | 9.76 s | 12.08 s | 555 MB | 554 MB |
| screenshots | 0.08 | 0.26 s | 0.28 s | 142 MB | 143 MB |
| screenshots | 0.5 | 0.49 s | 0.57 s | 149 MB | 149 MB |
| screenshots | 1 | 0.74 s | 0.94 s | 165 MB | 166 MB |

**Worst cases.** These pictures were made to be hard for the search: very many short copies at irregular places in five planes, and tiles in
many brightnesses. Time and memory are those of the search alone, by rows.

| Picture | 1 MP | 4 MP | 8 MP | 24 MP |
| --- | --- | --- | --- | --- |
| nothing repeats | 0.07 s, 1 MB | 0.30 s, 1 MB | 0.62 s, 19 MB | 1.9 s, 23 MB |
| very many short copies | 1.3 s, 1 MB | 2.0 s, 6 MB | 2.9 s, 31 MB | 7.4 s, 52 MB |
| tiles in many brightnesses | 1.2 s, 13 MB | 2.7 s, 21 MB | 3.2 s, 61 MB | 5.3 s, 83 MB |

The highest value at 24 megapixels was 91 MB, with one block of 64 bytes all over the picture. By rows and by columns, as in Extract, the slowest
picture took 12.6 s. Extract adds 80 MB at most. Six searches in a row kept the same 54 MB, which Python holds for later use and which
does not grow.

## Limits

- **Few colors and even areas:** web colors 50.0%, pixel art 65.4%, palette images read as RGB 69.4%, clip art 71.0% and screenshots 76.7%.
- **Small and rare copies:** two copies of 16 bytes are never found, and two of 32 bytes in 26%. Two copies of 64 bytes reach 64%.
- **Not found at all:** data that is stored once, scattered data, and every second value, 0 of 131. Planes 5 to 7 and transparency are not searched.
- **Columns:** the analysis reads by rows. By columns, as in Extract, 48.1% are found with the right place and length. In another 49%
  the search says that bits repeat, but by rows and with a wrong length, because such copies also line up in rows.
- **Damaged copies:** 86.7% with 0.1% wrong bits and 73.3% with 1%.
- **16-bit color:** the low bits follow from the high ones, so data that is stored once can look repeated in plane 1.
- **Formula pictures:** pictures that a formula draws, such as `x * y` with values that start again at 0, can give a wrong find. None of the
  measured pictures is of this kind. Files with a color palette give no result for a similar reason.

## Repeat it

From `backend`, with the folder that `fetch` has filled:

```
python -m tools.benchmark repeats FOLDER --set validation-4 --set validation-5 --per-case 8 --clean 0 --output results.jsonl.gz
python -m tools.benchmark report results.jsonl.gz
python -m tools.benchmark performance FOLDER --set validation-4
```
