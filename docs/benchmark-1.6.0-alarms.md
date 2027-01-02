# Fewer false alarms: the version in work for 1.6.0

Every alarm of the pixel tests is now checked against the picture itself. Bits that follow from the rest of the picture are not hidden
data. [Analysis methods](analysis.md#bits-that-follow-from-the-picture) describes the rules. "Before" is commit 8f9ab52, the same program without them.

There are three checks: **filled planes**, **ordered dithering** and the **comparison of surroundings**. All three were measured. The third one
then lost one large payload, and the plan said that such a check is switched off. So the program uses the first two. This is
the accepted state, see [the decision](#decision).

| Set `validation-6`: 3,758 unchanged pictures, 18,682 with data | Before | All three checks | As the program is now |
| --- | --- | --- | --- |
| False alarms, all pictures | 12.8%, 482 | 1.9%, 70 | 2.5%, 94 |
| Ordered dithering | 63.2% | 2.5% | 2.5% |
| 16-bit color | 40.8% | 4.5% | 4.5% |
| Screenshots | 4.5% | 2.0% | 4.5% |
| Artwork | 7.4% | 6.2% | 7.4% |
| Genuine finds lost | | 44 of 13,038, 0.3% | 13 of 13,038, 0.1% |
| Recall, right plane and channel | 70.9% | 70.7% | 70.9% |
| False-negative rate | 29.1% | 29.3% | 29.1% |
| Precision, data in half of all pictures | 84.7% | 97.4% | 96.6% |
| F1, data in half of all pictures | 77.2% | 81.9% | 81.7% |
| Precision, data in 1 of 100 pictures | 5.3% | 27.7% | 22.2% |
| F1, data in 1 of 100 pictures | 9.8% | 39.8% | 33.9% |

- **Missed targets with all three checks:** 16-bit color has 4.5% false alarms on `validation-6` and 3.8% on `validation-4`, and the limit was 3%. On
  `validation-4`, 1 of 4,181 finds with half of the places or more is lost, and the limit was none.
- **Missed targets as the program is now:** 16-bit color as above, and screenshots, which should have a third fewer false alarms and have as many as before.
- **Nothing else changed:** 960 of 960 full analyses, all searches for text and all searches for repeated bits are equal to before.
- **Cost:** nothing measurable without an alarm, and with one at most 0.7 s more with all three checks, or about 0.2 s as the program is now.

An alarm is still no proof. The rates depend on the collection, and the two kinds of reduced colors make up a fifth of this one. Without them,
false alarms are 2.2% before and now, and 1.4% with all three checks.

## How it was measured

- **Order of the work:** the sources, seeds, kinds of hidden data and limits were committed first (0d1da60), then the rules (d52cf1a). Only
  then the files of `validation-6` were downloaded. 1a2cf8e makes the checks faster with equal results. The set was measured once with
  both versions, and no rule or limit was tuned afterwards. One check was then switched off, as explained below. The set `test-4` has not been used. Its files were only compared by their SHA-256.
- **Pictures:** `validation-6` has 2,508 pictures from 141 packages of Ubuntu that no older set uses, from another part of Open Images and from the
  HDR+ collection. No picture looks like one of the 17,876 older ones. Pictures above half a megapixel are cut to that size.
- **Reduced colors:** FFmpeg and ImageMagick make the pictures with 16-bit color and ordered dithering, in the ways listed below. These
  are programs that people use, not the code that the rules were tried with first.
- **Hidden data:** 56 cases of random data, text and repeated data, 5 for each picture. Random data stands for encrypted and compressed data.
  Everything random follows from the SHA-256 of the picture and the name of the case.
- **A genuine find** names the right plane and channel and at least half of the rows of the data, and the same test does not name this plane in
  the unchanged picture. It is **lost** when 8f9ab52 has it and the new version does not.
- **Precision and F1** depend on how common hidden data is. They are given for the case that half of all pictures hold data.
  Ranges in brackets are 95% confidence intervals. One picture serves for several cases, so the intervals for finds are too narrow.

## Results on new pictures

The set `validation-6` with all three checks, against the limits that were set before.

| Category | False alarms, older | False alarms, newer | Allowed | Result | Genuine finds lost | Allowed | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 472 | 0.5% | met |
| large photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 474 | 0.5% | met |
| reduced photographs | 1.0% (0.2% to 5.4%), 1 of 100 | 1.0% (0.2% to 5.4%), 1 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 469 | 0.5% | met |
| lossless photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 475 | 0.5% | met |
| resized photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 469 | 0.5% | met |
| recolored photographs | 2.0% (0.6% to 7.0%), 2 of 100 | 1.0% (0.2% to 5.4%), 1 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 464 | 0.5% | met |
| screenshots | 4.5% (3.1% to 6.6%), 25 of 554 | 2.0% (1.1% to 3.5%), 11 of 554 | 67% of the older | met | 0.6% (0.4% to 1.1%), 14 of 2158 | 1.0% | met |
| artwork | 7.4% (5.0% to 10.7%), 25 of 339 | 6.2% (4.1% to 9.3%), 21 of 339 | not more | met | 0.5% (0.3% to 1.1%), 7 of 1316 | 1.0% | met |
| clip art | 2.7% (1.3% to 5.4%), 7 of 263 | 1.9% (0.8% to 4.4%), 5 of 263 | not more | met | 0.4% (0.1% to 1.2%), 3 of 727 | 1.0% | met |
| icons | 0.8% (0.2% to 2.9%), 2 of 250 | 0.8% (0.2% to 2.9%), 2 of 250 | not more | met | 0.0% (0.0% to 1.1%), 0 of 350 | 1.0% | met |
| pixel art | 1.0% (0.3% to 2.8%), 3 of 313 | 0.0% (0.0% to 1.2%), 0 of 313 | not more | met | 0.9% (0.4% to 1.8%), 7 of 782 | 2.0% | met |
| palette images, as RGB | 0.5% (0.1% to 2.9%), 1 of 189 | 0.5% (0.1% to 2.9%), 1 of 189 | not more | met | 0.0% (0.0% to 0.7%), 0 of 579 | 1.0% | met |
| quantized, 256 colors | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.5%), 0 of 702 | 1.0% | met |
| quantized, 32 colors, dithered | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.7%), 0 of 575 | 1.0% | met |
| quantized, web colors, dithered | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.8%), 0 of 478 | 1.0% | met |
| 16-bit color | 40.8% (36.0% to 45.6%), 163 of 400 | 4.5% (2.9% to 7.0%), 18 of 400 | 3.0% | MISSED | 0.4% (0.2% to 0.9%), 5 of 1363 | 1.0% | met |
| ordered dithering | 63.2% (58.4% to 67.8%), 253 of 400 | 2.5% (1.4% to 4.5%), 10 of 400 | 12.0% | met | 0.7% (0.3% to 1.3%), 8 of 1185 | 2.0% | met |

### Over all categories

| Measure | Value | Allowed | Result |
| --- | --- | --- | --- |
| text, lost | 0.3% (0.2% to 0.6%), 9 of 2748 | 1.0% | met |
| repeated, lost | 0.1% (0.0% to 0.3%), 4 of 3451 | 0.5% | met |
| at least half of the places, lost | 0.0% (0.0% to 0.1%), 0 of 3162 | 0 | met |

### Recall: the right plane and channel, in any rows

| Category | Older | Newer | At most 1 point lower |
| --- | --- | --- | --- |
| photographs from JPEG files | 94.4% (92.0% to 96.1%), 472 of 500 | 94.4% (92.0% to 96.1%), 472 of 500 | met |
| large photographs | 94.8% (92.5% to 96.4%), 474 of 500 | 94.8% (92.5% to 96.4%), 474 of 500 | met |
| reduced photographs | 93.8% (91.3% to 95.6%), 469 of 500 | 93.8% (91.3% to 95.6%), 469 of 500 | met |
| lossless photographs | 95.0% (92.7% to 96.6%), 475 of 500 | 95.0% (92.7% to 96.6%), 475 of 500 | met |
| resized photographs | 93.8% (91.3% to 95.6%), 469 of 500 | 93.8% (91.3% to 95.6%), 469 of 500 | met |
| recolored photographs | 92.8% (90.2% to 94.8%), 464 of 500 | 92.8% (90.2% to 94.8%), 464 of 500 | met |
| screenshots | 78.1% (76.5% to 79.6%), 2162 of 2770 | 77.4% (75.8% to 79.0%), 2145 of 2770 | met |
| artwork | 77.7% (75.7% to 79.6%), 1317 of 1695 | 77.3% (75.2% to 79.2%), 1310 of 1695 | met |
| clip art | 55.7% (53.0% to 58.4%), 733 of 1315 | 55.5% (52.8% to 58.2%), 730 of 1315 | met |
| icons | 30.6% (28.0% to 33.4%), 350 of 1142 | 30.6% (28.0% to 33.4%), 350 of 1142 | met |
| pixel art | 50.5% (48.0% to 53.0%), 790 of 1565 | 50.0% (47.6% to 52.5%), 783 of 1565 | met |
| palette images, as RGB | 61.9% (58.8% to 64.9%), 585 of 945 | 61.9% (58.8% to 64.9%), 585 of 945 | met |
| quantized, 256 colors | 93.7% (91.8% to 95.3%), 703 of 750 | 93.7% (91.8% to 95.3%), 703 of 750 | met |
| quantized, 32 colors, dithered | 84.0% (81.2% to 86.4%), 630 of 750 | 84.0% (81.2% to 86.4%), 630 of 750 | met |
| quantized, web colors, dithered | 78.0% (74.9% to 80.8%), 585 of 750 | 78.0% (74.9% to 80.8%), 585 of 750 | met |
| 16-bit color | 68.5% (66.4% to 70.4%), 1369 of 2000 | 68.2% (66.1% to 70.2%), 1364 of 2000 | met |
| ordered dithering | 60.2% (58.0% to 62.3%), 1204 of 2000 | 59.8% (57.6% to 61.9%), 1196 of 2000 | met |

### Recall, precision, F1 and missed data for any alarm

Here every alarm counts where data is hidden, also one in the wrong plane or rows, or one that the unchanged picture raises as well. By
this reading, six categories lose more than 1 point of recall. Most of it is the same false alarm that is now gone: the older
version raises an alarm for 63% of the pictures with ordered dithering whether or not they hold data. The limit in the plan is meant for alarms
that name the right place, as in the table above. It was first written down in the code for every alarm, and the
table above was added before the rules were fixed. Both are shown for this reason.

| Category | Recall, older | Precision, older | F1, older | Missed, older | Recall, newer | Precision, newer | F1, newer | Missed, newer | Recall at most 1 point lower |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 99.2% | 100.0% | 99.6% | 0.8% | 99.2% | 100.0% | 99.6% | 0.8% | met |
| large photographs | 99.4% | 100.0% | 99.7% | 0.6% | 99.4% | 100.0% | 99.7% | 0.6% | met |
| reduced photographs | 94.4% | 99.0% | 96.6% | 5.6% | 94.4% | 99.0% | 96.6% | 5.6% | met |
| lossless photographs | 95.0% | 100.0% | 97.4% | 5.0% | 95.0% | 100.0% | 97.4% | 5.0% | met |
| resized photographs | 93.8% | 100.0% | 96.8% | 6.2% | 93.8% | 100.0% | 96.8% | 6.2% | met |
| recolored photographs | 93.4% | 97.9% | 95.6% | 6.6% | 93.2% | 98.9% | 96.0% | 6.8% | met |
| screenshots | 80.0% | 94.7% | 86.7% | 20.0% | 78.4% | 97.5% | 86.9% | 21.6% | MISSED |
| artwork | 86.9% | 92.2% | 89.5% | 13.1% | 86.0% | 93.3% | 89.5% | 14.0% | met |
| clip art | 58.7% | 95.7% | 72.8% | 41.3% | 57.5% | 96.8% | 72.1% | 42.5% | MISSED |
| icons | 31.3% | 97.5% | 47.3% | 68.7% | 30.9% | 97.5% | 46.9% | 69.1% | met |
| pixel art | 52.7% | 98.2% | 68.6% | 47.3% | 51.3% | 100.0% | 67.8% | 48.7% | MISSED |
| palette images, as RGB | 63.8% | 99.2% | 77.7% | 36.2% | 63.2% | 99.2% | 77.2% | 36.8% | met |
| quantized, 256 colors | 93.7% | 100.0% | 96.8% | 6.3% | 93.7% | 100.0% | 96.8% | 6.3% | met |
| quantized, 32 colors, dithered | 85.2% | 100.0% | 92.0% | 14.8% | 85.1% | 100.0% | 91.9% | 14.9% | met |
| quantized, web colors, dithered | 89.7% | 100.0% | 94.6% | 10.3% | 80.4% | 100.0% | 89.1% | 19.6% | MISSED |
| 16-bit color | 85.5% | 67.7% | 75.6% | 14.5% | 80.8% | 94.7% | 87.2% | 19.2% | MISSED |
| ordered dithering | 89.4% | 58.6% | 70.8% | 10.6% | 81.8% | 97.0% | 88.8% | 18.1% | MISSED |

### False alarms by program

| Made by | Older | Newer |
| --- | --- | --- |
| FFmpeg 5-6-5 | 75.0% (65.7% to 82.5%), 75 of 100 | 4.0% (1.6% to 9.8%), 4 of 100 |
| FFmpeg 5-5-5 | 74.0% (64.6% to 81.6%), 74 of 100 | 10.0% (5.5% to 17.4%), 10 of 100 |
| ImageMagick 5-6-5 | 9.0% (4.8% to 16.2%), 9 of 100 | 3.0% (1.0% to 8.5%), 3 of 100 |
| ImageMagick 4-4-4 | 5.0% (2.2% to 11.2%), 5 of 100 | 1.0% (0.2% to 5.4%), 1 of 100 |
| FFmpeg 5-6-5, Bayer pattern | 64.0% (50.1% to 75.9%), 32 of 50 | 6.0% (2.1% to 16.2%), 3 of 50 |
| FFmpeg 5-5-5, Bayer pattern | 60.0% (46.2% to 72.4%), 30 of 50 | 2.0% (0.4% to 10.5%), 1 of 50 |
| ImageMagick 5-6-5, 2 by 2 pattern | 64.0% (50.1% to 75.9%), 32 of 50 | 2.0% (0.4% to 10.5%), 1 of 50 |
| ImageMagick 5-6-5, 4 by 4 pattern | 72.0% (58.3% to 82.5%), 36 of 50 | 4.0% (1.1% to 13.5%), 2 of 50 |
| ImageMagick 5-6-5, 8 by 8 pattern | 78.0% (64.8% to 87.2%), 39 of 50 | 4.0% (1.1% to 13.5%), 2 of 50 |
| ImageMagick 4-4-4, 4 by 4 pattern | 64.0% (50.1% to 75.9%), 32 of 50 | 0.0% (0.0% to 7.1%), 0 of 50 |
| ImageMagick 5-6-5, checkerboard | 66.0% (52.2% to 77.6%), 33 of 50 | 2.0% (0.4% to 10.5%), 1 of 50 |
| ImageMagick 5-6-5, halftone | 38.0% (25.9% to 51.8%), 19 of 50 | 0.0% (0.0% to 7.1%), 0 of 50 |

## Which finds are lost

### By kind of data

| Kind of data | Lost |
| --- | --- |
| random | 0.5% (0.3% to 0.6%), 31 of 6839 |
| text | 0.3% (0.2% to 0.6%), 9 of 2748 |
| repeated block of 64 bytes | 0.1% (0.0% to 0.8%), 1 of 726 |
| repeated block of 500 bytes | 0.2% (0.1% to 0.6%), 3 of 1421 |
| repeated text of 500 bytes | 0.0% (0.0% to 0.8%), 0 of 475 |
| repeated block of 5,000 bytes | 0.0% (0.0% to 0.5%), 0 of 829 |

### By hidden bytes

| Hidden bytes | Lost |
| --- | --- |
| 8 to 255 | 0.6% (0.1% to 3.2%), 1 of 173 |
| 256 to 1,023 | 0.9% (0.3% to 2.3%), 4 of 452 |
| 1 to 4 KB | 0.4% (0.2% to 0.8%), 5 of 1392 |
| 4 to 16 KB | 0.7% (0.5% to 1.1%), 25 of 3410 |
| 16 to 64 KB | 0.2% (0.1% to 0.3%), 9 of 5669 |
| over 64 KB | 0.0% (0.0% to 0.2%), 0 of 1942 |

### By pattern

| Pattern | Lost |
| --- | --- |
| in order | 0.2% (0.1% to 0.3%), 14 of 6771 |
| regular scattering | 0.4% (0.1% to 0.9%), 4 of 1125 |
| in order, random start | 0.1% (0.0% to 0.4%), 1 of 1427 |
| random places | 0.7% (0.5% to 1.1%), 24 of 3347 |
| 8 pieces | 0.3% (0.0% to 1.5%), 1 of 368 |

### By share of the places

| Share of the places | Lost |
| --- | --- |
| 1% | 1.1% (0.5% to 2.5%), 5 of 458 |
| 5% | 0.7% (0.5% to 1.2%), 15 of 2017 |
| 10% | 0.3% (0.2% to 0.7%), 8 of 2300 |
| 25% | 0.4% (0.2% to 0.6%), 12 of 3238 |
| 30% | 0.2% (0.1% to 0.6%), 4 of 1863 |
| 50% | 0.0% (0.0% to 0.3%), 0 of 1240 |
| 100% | 0.0% (0.0% to 0.2%), 0 of 1922 |

### By planes

| Planes | Lost |
| --- | --- |
| 0 | 0.2% (0.1% to 0.3%), 19 of 11265 |
| 1 and 0 | 2.7% (1.4% to 5.2%), 8 of 297 |
| 2 | 1.2% (0.7% to 1.8%), 17 of 1476 |

## Results on validation-4

Older pictures, measured once after `validation-6`, with all three checks. They were used for the baseline and for the searches for text and repeated
bits, so they are not new, but they made no rule here. False alarms fall from 9.0% (465 of 5,143) to 1.4% (72), and 62 of 15,898 genuine finds are lost.
Recall is 63.8% (64.0% before), the false-negative rate 36.2% (36.0%), and with data in half of all pictures precision is 97.9% (87.6%) and F1 77.2% (74.0%).

| Category | False alarms, older | False alarms, newer | Allowed | Result | Genuine finds lost | Allowed | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 468 | 0.5% | met |
| large photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 477 | 0.5% | met |
| reduced photographs | 2.0% (0.6% to 7.0%), 2 of 100 | 2.0% (0.6% to 7.0%), 2 of 100 | not more | met | 0.0% (0.0% to 0.9%), 0 of 402 | 0.5% | met |
| lossless photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 1.0%), 0 of 396 | 0.5% | met |
| resized photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 467 | 0.5% | met |
| recolored photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 459 | 0.5% | met |
| screenshots | 5.6% (4.0% to 7.9%), 31 of 550 | 3.1% (1.9% to 4.9%), 17 of 550 | 67% of the older | met | 1.0% (0.6% to 1.5%), 21 of 2198 | 1.0% | met |
| artwork | 2.3% (1.2% to 4.4%), 8 of 353 | 1.7% (0.8% to 3.7%), 6 of 353 | not more | met | 0.4% (0.2% to 0.9%), 5 of 1297 | 1.0% | met |
| clip art | 0.7% (0.2% to 2.3%), 2 of 307 | 0.3% (0.1% to 1.8%), 1 of 307 | not more | met | 0.1% (0.0% to 0.6%), 1 of 982 | 1.0% | met |
| icons | 1.8% (1.2% to 2.7%), 21 of 1177 | 1.0% (0.6% to 1.8%), 12 of 1177 | not more | met | 0.4% (0.2% to 0.8%), 6 of 1626 | 1.0% | met |
| pixel art | 1.8% (0.9% to 3.7%), 7 of 385 | 1.3% (0.6% to 3.0%), 5 of 385 | not more | met | 0.6% (0.3% to 1.2%), 6 of 1077 | 2.0% | met |
| palette images, as RGB | 1.0% (0.4% to 2.2%), 5 of 521 | 1.0% (0.4% to 2.2%), 5 of 521 | not more | met | 0.5% (0.2% to 0.9%), 8 of 1710 | 1.0% | met |
| quantized, 256 colors | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.6%), 0 of 683 | 1.0% | met |
| quantized, 32 colors, dithered | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.7%), 0 of 576 | 1.0% | met |
| quantized, web colors, dithered | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.8%), 0 of 489 | 1.0% | met |
| 16-bit color | 38.8% (34.1% to 43.6%), 155 of 400 | 3.8% (2.3% to 6.1%), 15 of 400 | 3.0% | MISSED | 0.2% (0.1% to 0.6%), 3 of 1387 | 1.0% | met |
| ordered dithering | 58.5% (53.6% to 63.2%), 234 of 400 | 2.2% (1.2% to 4.2%), 9 of 400 | 12.0% | met | 1.0% (0.6% to 1.7%), 12 of 1204 | 2.0% | met |

| Measure | Value | Allowed | Result |
| --- | --- | --- | --- |
| text, lost | 0.8% (0.5% to 1.1%), 24 of 3180 | 1.0% | met |
| repeated, lost | 0.0% (0.0% to 0.1%), 1 of 4302 | 0.5% | met |
| at least half of the places, lost | 0.0% (0.0% to 0.1%), 1 of 4181 | 0 | MISSED |

| Category | Older | Newer | At most 1 point lower |
| --- | --- | --- | --- |
| photographs from JPEG files | 93.6% (91.1% to 95.4%), 468 of 500 | 93.6% (91.1% to 95.4%), 468 of 500 | met |
| large photographs | 95.4% (93.2% to 96.9%), 477 of 500 | 95.4% (93.2% to 96.9%), 477 of 500 | met |
| reduced photographs | 80.4% (76.7% to 83.6%), 402 of 500 | 80.4% (76.7% to 83.6%), 402 of 500 | met |
| lossless photographs | 79.2% (75.4% to 82.5%), 396 of 500 | 79.2% (75.4% to 82.5%), 396 of 500 | met |
| resized photographs | 93.4% (90.9% to 95.3%), 467 of 500 | 93.4% (90.9% to 95.3%), 467 of 500 | met |
| recolored photographs | 91.8% (89.1% to 93.9%), 459 of 500 | 91.8% (89.1% to 93.9%), 459 of 500 | met |
| screenshots | 80.0% (78.5% to 81.5%), 2200 of 2750 | 79.2% (77.7% to 80.7%), 2179 of 2750 | met |
| artwork | 73.5% (71.4% to 75.5%), 1297 of 1765 | 73.2% (71.1% to 75.2%), 1292 of 1765 | met |
| clip art | 64.0% (61.5% to 66.3%), 982 of 1535 | 63.9% (61.5% to 66.3%), 981 of 1535 | met |
| icons | 30.7% (29.5% to 31.9%), 1626 of 5298 | 30.6% (29.4% to 31.8%), 1620 of 5298 | met |
| pixel art | 56.5% (54.3% to 58.7%), 1088 of 1925 | 56.2% (54.0% to 58.4%), 1082 of 1925 | met |
| palette images, as RGB | 66.3% (64.5% to 68.1%), 1728 of 2605 | 66.0% (64.2% to 67.8%), 1720 of 2605 | met |
| quantized, 256 colors | 91.1% (88.8% to 92.9%), 683 of 750 | 91.1% (88.8% to 92.9%), 683 of 750 | met |
| quantized, 32 colors, dithered | 86.3% (83.6% to 88.5%), 647 of 750 | 86.3% (83.6% to 88.5%), 647 of 750 | met |
| quantized, web colors, dithered | 74.7% (71.4% to 77.6%), 560 of 750 | 74.7% (71.4% to 77.6%), 560 of 750 | met |
| 16-bit color | 69.7% (67.6% to 71.7%), 1394 of 2000 | 69.5% (67.5% to 71.5%), 1391 of 2000 | met |
| ordered dithering | 61.0% (58.8% to 63.1%), 1220 of 2000 | 60.4% (58.2% to 62.5%), 1208 of 2000 | met |

## After switching one check off

The one large find is a text of 96,043 bytes that fills half of plane 0 of a screenshot. Only the sample pair analysis had raised an alarm. The
comparison of surroundings turned it into mixed signals. The program as a whole still says "Suspected hidden data" for this picture, because the
search for readable text finds all of it.

The plan said before the measurement that a check which misses a limit for genuine finds is switched off (commit d627cbb). Nothing was tuned. The pictures
where the checks had changed an alarm, 905 of `validation-6` and 951 of `validation-4`, were then measured again in this state. All others cannot differ.

| | All three checks | Without the comparison of surroundings |
| --- | --- | --- |
| `validation-6`: false alarms, before 482 | 70 | 94 |
| `validation-6`: genuine finds lost of 13,038 | 44 | 13 |
| `validation-4`: false alarms, before 465 | 72 | 99 |
| `validation-4`: genuine finds lost of 15,898 | 62 | 26 |
| Screenshots: false alarms in both sets, before 56 of 1,104 | 28 | 55 |
| Large finds lost in both sets, of 7,343 | 1 | 0 |

So the comparison removes 51 false alarms in these two sets, mostly in screenshots, icons and artwork, and loses 67 genuine finds, all but one with data in less than half of the places.

### validation-6, as the program is now

| Category | False alarms, older | False alarms, newer | Allowed | Result | Genuine finds lost | Allowed | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 472 | 0.5% | met |
| large photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 474 | 0.5% | met |
| reduced photographs | 1.0% (0.2% to 5.4%), 1 of 100 | 1.0% (0.2% to 5.4%), 1 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 469 | 0.5% | met |
| lossless photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 475 | 0.5% | met |
| resized photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 469 | 0.5% | met |
| recolored photographs | 2.0% (0.6% to 7.0%), 2 of 100 | 2.0% (0.6% to 7.0%), 2 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 464 | 0.5% | met |
| screenshots | 4.5% (3.1% to 6.6%), 25 of 554 | 4.5% (3.1% to 6.6%), 25 of 554 | 67% of the older | MISSED | 0.0% (0.0% to 0.3%), 1 of 2158 | 1.0% | met |
| artwork | 7.4% (5.0% to 10.7%), 25 of 339 | 7.4% (5.0% to 10.7%), 25 of 339 | not more | met | 0.0% (0.0% to 0.3%), 0 of 1316 | 1.0% | met |
| clip art | 2.7% (1.3% to 5.4%), 7 of 263 | 2.7% (1.3% to 5.4%), 7 of 263 | not more | met | 0.0% (0.0% to 0.5%), 0 of 727 | 1.0% | met |
| icons | 0.8% (0.2% to 2.9%), 2 of 250 | 0.8% (0.2% to 2.9%), 2 of 250 | not more | met | 0.0% (0.0% to 1.1%), 0 of 350 | 1.0% | met |
| pixel art | 1.0% (0.3% to 2.8%), 3 of 313 | 1.0% (0.3% to 2.8%), 3 of 313 | not more | met | 0.0% (0.0% to 0.5%), 0 of 782 | 2.0% | met |
| palette images, as RGB | 0.5% (0.1% to 2.9%), 1 of 189 | 0.5% (0.1% to 2.9%), 1 of 189 | not more | met | 0.0% (0.0% to 0.7%), 0 of 579 | 1.0% | met |
| quantized, 256 colors | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.5%), 0 of 702 | 1.0% | met |
| quantized, 32 colors, dithered | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.7%), 0 of 575 | 1.0% | met |
| quantized, web colors, dithered | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.8%), 0 of 478 | 1.0% | met |
| 16-bit color | 40.8% (36.0% to 45.6%), 163 of 400 | 4.5% (2.9% to 7.0%), 18 of 400 | 3.0% | MISSED | 0.4% (0.2% to 0.9%), 5 of 1363 | 1.0% | met |
| ordered dithering | 63.2% (58.4% to 67.8%), 253 of 400 | 2.5% (1.4% to 4.5%), 10 of 400 | 12.0% | met | 0.6% (0.3% to 1.2%), 7 of 1185 | 2.0% | met |

| Measure | Value | Allowed | Result |
| --- | --- | --- | --- |
| text, lost | 0.2% (0.1% to 0.5%), 6 of 2748 | 1.0% | met |
| repeated, lost | 0.0% (0.0% to 0.2%), 1 of 3451 | 0.5% | met |
| at least half of the places, lost | 0.0% (0.0% to 0.1%), 0 of 3162 | 0 | met |

### validation-4, as the program is now

| Category | False alarms, older | False alarms, newer | Allowed | Result | Genuine finds lost | Allowed | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 468 | 0.5% | met |
| large photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 477 | 0.5% | met |
| reduced photographs | 2.0% (0.6% to 7.0%), 2 of 100 | 2.0% (0.6% to 7.0%), 2 of 100 | not more | met | 0.0% (0.0% to 0.9%), 0 of 402 | 0.5% | met |
| lossless photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 1.0%), 0 of 396 | 0.5% | met |
| resized photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 467 | 0.5% | met |
| recolored photographs | 0.0% (0.0% to 3.7%), 0 of 100 | 0.0% (0.0% to 3.7%), 0 of 100 | not more | met | 0.0% (0.0% to 0.8%), 0 of 459 | 0.5% | met |
| screenshots | 5.6% (4.0% to 7.9%), 31 of 550 | 5.5% (3.8% to 7.7%), 30 of 550 | 67% of the older | MISSED | 0.0% (0.0% to 0.3%), 1 of 2198 | 1.0% | met |
| artwork | 2.3% (1.2% to 4.4%), 8 of 353 | 2.3% (1.2% to 4.4%), 8 of 353 | not more | met | 0.0% (0.0% to 0.3%), 0 of 1297 | 1.0% | met |
| clip art | 0.7% (0.2% to 2.3%), 2 of 307 | 0.7% (0.2% to 2.3%), 2 of 307 | not more | met | 0.1% (0.0% to 0.6%), 1 of 982 | 1.0% | met |
| icons | 1.8% (1.2% to 2.7%), 21 of 1177 | 1.8% (1.2% to 2.7%), 21 of 1177 | not more | met | 0.0% (0.0% to 0.2%), 0 of 1626 | 1.0% | met |
| pixel art | 1.8% (0.9% to 3.7%), 7 of 385 | 1.8% (0.9% to 3.7%), 7 of 385 | not more | met | 0.3% (0.1% to 0.8%), 3 of 1077 | 2.0% | met |
| palette images, as RGB | 1.0% (0.4% to 2.2%), 5 of 521 | 1.0% (0.4% to 2.2%), 5 of 521 | not more | met | 0.4% (0.2% to 0.8%), 6 of 1710 | 1.0% | met |
| quantized, 256 colors | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.6%), 0 of 683 | 1.0% | met |
| quantized, 32 colors, dithered | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.7%), 0 of 576 | 1.0% | met |
| quantized, web colors, dithered | 0.0% (0.0% to 2.5%), 0 of 150 | 0.0% (0.0% to 2.5%), 0 of 150 | not more | met | 0.0% (0.0% to 0.8%), 0 of 489 | 1.0% | met |
| 16-bit color | 38.8% (34.1% to 43.6%), 155 of 400 | 3.8% (2.3% to 6.1%), 15 of 400 | 3.0% | MISSED | 0.2% (0.1% to 0.6%), 3 of 1387 | 1.0% | met |
| ordered dithering | 58.5% (53.6% to 63.2%), 234 of 400 | 2.2% (1.2% to 4.2%), 9 of 400 | 12.0% | met | 1.0% (0.6% to 1.7%), 12 of 1204 | 2.0% | met |

| Measure | Value | Allowed | Result |
| --- | --- | --- | --- |
| text, lost | 0.4% (0.3% to 0.7%), 14 of 3180 | 1.0% | met |
| repeated, lost | 0.0% (0.0% to 0.1%), 0 of 4302 | 0.5% | met |
| at least half of the places, lost | 0.0% (0.0% to 0.1%), 0 of 4181 | 0 | met |

## Nothing else changed

| Check against 8f9ab52 | Result |
| --- | --- |
| Full analyses of 192 pictures in 5 versions: texts, layouts, repeated bits, measurements, metadata and transparency | 960 of 960 equal |
| The same, pictures without an alarm: every finding | 412 of 412 equal |
| Alarms that are new in a pixel test | 0 |
| Searches for text on `validation-4` | 39,735 of 39,735 results equal: 99.2% of texts from 40 characters, 5 of 6,997 wrong finds |
| Search for repeated bits on `validation-4` and `validation-5` | 23,498 of 23,498 results equal: 88.3% found, 0 of 6,760 wrong finds |

## Time and memory

The whole analysis in a new process, on the same computer. Times are the fastest of two or three runs. Only pictures with an alarm need the checks.

| Picture | 1 MP | 4 MP | 8 MP | 24 MP |
| --- | --- | --- | --- | --- |
| photograph without an alarm, 8f9ab52 | 0.75 s, 167 MB | 2.25 s, 293 MB | 4.47 s, 386 MB | 12.8 s, 701 MB |
| the same, all three checks | 0.80 s, 180 MB | 2.16 s, 307 MB | 4.42 s, 402 MB | 12.3 s, 716 MB |
| data in all channels of planes 0 to 2, 8f9ab52 | 0.76 s, 163 MB | 2.30 s, 296 MB | 4.31 s, 391 MB | 14.2 s, 566 MB |
| the same, all three checks | 1.43 s, 200 MB | 2.88 s, 310 MB | 4.78 s, 405 MB | 13.4 s, 592 MB |
| the same, as the program is now | 0.88 s, 177 MB | 2.60 s, 310 MB | 4.74 s, 405 MB | not measured |

Single differences without a cause reach 0.2 s at 4 megapixels and 0.8 s at 8 and 24, so smaller ones are chance. In this table
the version before differs a little from run to run for the same reason. About 14 MB of the difference is OpenCV, which the
application loads anyway.

## Decision

On 2 January 2027 the comparison of surroundings was decided to stay switched off, and this state was accepted with its documented limits.

- **Reason:** fewer false alarms on screenshots, 28 instead of 55 of 1,104, do not justify losing 106 instead of 39 of 28,936 genuine finds,
  particularly because one of the additional lost finds is large.
- **Accepted although missed:** 16-bit color has 4.5% false alarms on `validation-6` and 3.8% on `validation-4`, and the target was 3%.
- **Accepted although missed:** screenshots do not improve. They have 4.5% false alarms on `validation-6` before and now, and the target was a third fewer.

## Limits

- **16-bit color:** 4.5% of the unchanged pictures still raise a false alarm, and the limit was 3%. 10 of the 18 come from FFmpeg
  with 5-5-5 bits. In 14 of them the alarm is about planes 2 to 5, the lowest ones that hold the picture, and 3 come from the test for
  colors that JPEG cannot produce, which the new checks do not cover.
- **Screenshots** have as many false alarms as before because the comparison of surroundings stays switched off.
- **Data that is lost:** with all three checks, mostly small, scattered data, data in planes 0 and 1 together (2.7%) and data in plane 2 (1.2%).
- **Ordered dithering:** random data in the lowest stored plane looks like the dithering and is not told apart from it.
- **Artwork:** 7.4% still raise a false alarm. Texture and noise by hand or by a program look like replaced bits, and nothing in the picture speaks
  against it.
- **Error diffusion**, as in most quantized pictures, raised no false alarm in 300 pictures and is not recognized.
- **Large pictures** are checked in blocks of rows with about 1 megapixel in all. All pictures were cut to half a megapixel for these figures,
  so this was only tested for time, memory and the choice of rows.
- An alarm that becomes mixed signals stays visible with its reason. It is not proof that the picture holds no data.

## Repeat it

From `backend`, with FFmpeg, ImageMagick and the folder that `fetch` has filled. The package `rawpy` is needed for the lossless photographs.

```
git worktree add ../../OLD 8f9ab52
python -m tools.benchmark --engine ../../OLD/backend alarms FOLDER --set validation-6 --output old.jsonl.gz
python -m tools.benchmark alarms FOLDER --set validation-6 --output new.jsonl.gz
python -m tools.benchmark compare-alarms old.jsonl.gz new.jsonl.gz
```
