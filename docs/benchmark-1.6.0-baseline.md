# Baseline of version 1.5.0 for the work on 1.6.0

What STEGOMINE 1.5.0 finds and where it is wrong, measured on pictures and texts that no rule has seen. It was made before any
change to the detection, so that later changes can be compared with it. The application itself did not change.

**In short:**

- **False alarms:** 122 of 6,476 unchanged pictures (1.9%) raise an alarm in a pixel test. 16-bit color is worst with 9.2%, then
  screenshots with 5.6%, artwork with 2.3%, and icons and pixel art with 1.8%. Quantized pictures raised none in 1,200.
- **Text** is found in 98.0% of the tests when it starts at the first pixel, and in **none of 10,393** tests at any other
  position. Two of 6,476 unchanged pictures wrongly report a text.
- **Scattered data** at random places in the lowest bits: 31% found at 1% filled, 78% at 5%, 86% at 10% and 96% at 25%. Data in 8 separate
  pieces is harder: 51% at 5% and 69% at 10%.
- **Repeated data** raises an alarm in 87% of the tests, but the application never says that it repeats. A repeated block of
  64 bytes is missed in 9 of 15 lossless photographs even when it fills the whole picture.
- **LSB matching** raises an alarm in 36% of the tests: 76% in photographs straight from JPEG files, but at most 5.3% after resizing,
  recoloring or reducing and in lossless photographs. At 100% filled none was found in photographs from JPEG files.
- **Small pictures and flat drawings are weak:** data in order is found in 29% of the icons and 57% of the pixel art, against 99.5% of
  photographs from JPEG files.
- **16-bit color:** the cause of its false alarms is known, and pictures with ordered dithering are much worse, with about 75%.

Success in one class says nothing about the next one, so there is no figure for all classes together.

## Unchanged pictures

| Category | False alarms of the pixel tests | Replaced bits | Data in order | Chi-square | Sample pairs | Impossible colors | Text wrongly reported | Other data wrongly reported |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 0 |
| large photographs | 0.0% (0.0% to 3.1%), 0 of 120 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% (0.0% to 3.1%), 0 of 120 | 0 |
| reduced photographs | 2.5% (0.9% to 7.1%), 3 of 120 | 1.7% | 0.0% | 0.0% | 0.0% | 0.8% | 0.0% (0.0% to 3.1%), 0 of 120 | 0 |
| lossless photographs | 0.7% (0.1% to 3.9%), 1 of 143 | 0.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% (0.0% to 2.6%), 0 of 143 | 0 |
| resized photographs | 0.8% (0.3% to 2.2%), 3 of 400 | 0.5% | 0.0% | 0.0% | 0.0% | 0.2% | 0.0% (0.0% to 1.0%), 0 of 400 | 0 |
| recolored photographs | 1.0% (0.4% to 2.5%), 4 of 400 | 0.8% | 0.0% | 0.0% | 0.2% | 0.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 0 |
| screenshots | 5.6% (4.0% to 7.9%), 31 of 550 | 1.5% | 4.2% | 0.0% | 1.3% | 0.4% | 0.0% (0.0% to 0.7%), 0 of 550 | 0 |
| artwork | 2.3% (1.2% to 4.4%), 8 of 353 | 1.1% | 1.1% | 0.0% | 0.3% | 0.0% | 0.0% (0.0% to 1.1%), 0 of 353 | 0 |
| clip art | 0.7% (0.2% to 2.3%), 2 of 307 | 0.0% | 0.7% | 0.0% | 0.0% | 0.0% | 0.0% (0.0% to 1.2%), 0 of 307 | 0 |
| icons | 1.8% (1.2% to 2.7%), 21 of 1177 | 0.4% | 0.7% | 0.0% | 0.8% | 0.0% | 0.1% (0.0% to 0.5%), 1 of 1177 | 0 |
| pixel art | 1.8% (0.9% to 3.7%), 7 of 385 | 0.8% | 1.0% | 0.0% | 0.3% | 0.3% | 0.0% (0.0% to 1.0%), 0 of 385 | 0 |
| palette images, as RGB | 1.0% (0.4% to 2.2%), 5 of 521 | 0.4% | 0.2% | 0.0% | 0.0% | 0.6% | 0.0% (0.0% to 0.7%), 0 of 521 | 0 |
| quantized, 256 colors | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 0 |
| quantized, 32 colors, dithered | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.2% (0.0% to 1.4%), 1 of 400 | 0 |
| quantized, web colors, dithered | 0.0% (0.0% to 1.0%), 0 of 400 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 0 |
| 16-bit color | 9.2% (6.8% to 12.5%), 37 of 400 | 4.5% | 6.8% | 0.0% | 0.8% | 0.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 0 |
| all | 1.9% (1.6% to 2.2%), 122 of 6476 | 0.7% | 1.1% | 0.0% | 0.4% | 0.1% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0 |

The 6,476 measurements come from 3,956 pictures, because photographs are counted in several versions. Of these, 118 (3.0%) raised an
alarm in any version, and 85 without 16-bit color. Only 23 of the 122 alarms have a second test that agrees. In 54% of the
measurements no test raised an alarm but at least one was mixed.

- **Screenshots:** 12 of the 31 false alarms come from the manual of one program. The rate depends much on the chosen programs.
- **Palette files:** the application gives no result of the pixel tests for a file with a color table. This was true for all 521 files,
  and none raised an alarm. So hidden data in the color numbers of such a file is not found by these tests. The row "palette images, as RGB"
  shows the same pictures after another program has saved them in full color.
- **Text wrongly reported:** one icon, and one photograph with 32 colors.

## Hidden random data

Recall is the share of pictures with hidden data that raise an alarm in any pixel test. It is a mean over the chosen cases, from
1% to 100% filled, so it describes these cases and not hidden data in general. "New" leaves out pictures that raise an alarm
unchanged. "Right plane" is the share of alarms with a named bit plane in which a plane with hidden data is named. "Precision, 1%"
is for a collection in which 1 of 100 pictures holds data. A precision of 100% only means that no false alarm occurred among these
pictures.

### in order

| Category | Recall | False negatives | New | Right plane | False positives | Precision, half | F1, half | Precision, 1% | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 99.5% (97.4% to 99.9%), 209 of 210 | 0.5% | 99.5% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.8% | 100.0% | 99.8% |
| large photographs | 99.5% (97.4% to 99.9%), 209 of 210 | 0.5% | 99.5% | 100.0% | 0.0% (0.0% to 3.1%), 0 of 120 | 100.0% | 99.8% | 100.0% | 99.8% |
| reduced photographs | 86.7% (81.4% to 90.6%), 182 of 210 | 13.3% | 86.3% | 100.0% | 2.5% (0.9% to 7.1%), 3 of 120 | 97.2% | 91.6% | 25.9% | 39.9% |
| lossless photographs | 93.8% (89.7% to 96.3%), 197 of 210 | 6.2% | 93.8% | 98.4% | 0.7% (0.1% to 3.9%), 1 of 143 | 99.3% | 96.5% | 57.5% | 71.3% |
| resized photographs | 96.7% (93.3% to 98.4%), 203 of 210 | 3.3% | 96.7% | 100.0% | 0.8% (0.3% to 2.2%), 3 of 400 | 99.2% | 97.9% | 56.6% | 71.4% |
| recolored photographs | 96.7% (93.3% to 98.4%), 203 of 210 | 3.3% | 96.6% | 100.0% | 1.0% (0.4% to 2.5%), 4 of 400 | 99.0% | 97.8% | 49.4% | 65.4% |
| screenshots | 75.7% (69.5% to 81.0%), 159 of 210 | 24.3% | 74.4% | 98.7% | 5.6% (4.0% to 7.9%), 31 of 550 | 93.1% | 83.5% | 11.9% | 20.6% |
| artwork | 83.8% (78.2% to 88.2%), 176 of 210 | 16.2% | 83.5% | 98.8% | 2.3% (1.2% to 4.4%), 8 of 353 | 97.4% | 90.1% | 27.2% | 41.1% |
| clip art | 64.3% (57.6% to 70.5%), 135 of 210 | 35.7% | 63.9% | 97.7% | 0.7% (0.2% to 2.3%), 2 of 307 | 99.0% | 78.0% | 49.9% | 56.2% |
| icons | 29.1% (22.9% to 36.1%), 52 of 179 | 70.9% | 28.0% | 94.3% | 1.8% (1.2% to 2.7%), 21 of 1177 | 94.2% | 44.4% | 14.1% | 19.0% |
| pixel art | 57.1% (50.4% to 63.6%), 120 of 210 | 42.9% | 56.1% | 97.3% | 1.8% (0.9% to 3.7%), 7 of 385 | 96.9% | 71.9% | 24.1% | 33.9% |
| palette images, as RGB | 63.3% (56.6% to 69.6%), 133 of 210 | 36.7% | 62.8% | 86.5% | 1.0% (0.4% to 2.2%), 5 of 521 | 98.5% | 77.1% | 40.0% | 49.0% |
| quantized, 256 colors | 96.2% (92.7% to 98.1%), 202 of 210 | 3.8% | 96.2% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 98.1% | 100.0% | 98.1% |
| quantized, 32 colors, dithered | 81.9% (76.1% to 86.5%), 172 of 210 | 18.1% | 81.9% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 90.1% | 100.0% | 90.1% |
| quantized, web colors, dithered | 82.4% (76.7% to 86.9%), 173 of 210 | 17.6% | 82.4% | 78.2% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 90.3% | 100.0% | 90.3% |
| 16-bit color | 87.6% (82.5% to 91.4%), 184 of 210 | 12.4% | 87.2% | 100.0% | 9.2% (6.8% to 12.5%), 37 of 400 | 90.5% | 89.0% | 8.7% | 15.9% |
| all | 81.4% (80.0% to 82.7%), 2709 of 3329 | 18.6% | 81.1% | 97.4% | 1.9% (1.6% to 2.2%), 122 of 6476 | 97.7% | 88.8% | 30.4% | 44.2% |

### scattered

| Category | Recall | False negatives | New | Right plane | False positives | Precision, half | F1, half | Precision, 1% | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 98.1% (95.9% to 99.1%), 309 of 315 | 1.9% | 98.1% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.0% | 100.0% | 99.0% |
| large photographs | 99.0% (97.2% to 99.7%), 312 of 315 | 1.0% | 99.0% | 100.0% | 0.0% (0.0% to 3.1%), 0 of 120 | 100.0% | 99.5% | 100.0% | 99.5% |
| reduced photographs | 77.1% (72.2% to 81.4%), 243 of 315 | 22.9% | 76.5% | 100.0% | 2.5% (0.9% to 7.1%), 3 of 120 | 96.9% | 85.9% | 23.8% | 36.3% |
| lossless photographs | 83.5% (79.0% to 87.2%), 263 of 315 | 16.5% | 83.4% | 98.4% | 0.7% (0.1% to 3.9%), 1 of 143 | 99.2% | 90.7% | 54.7% | 66.1% |
| resized photographs | 82.9% (78.3% to 86.6%), 261 of 315 | 17.1% | 82.7% | 99.6% | 0.8% (0.3% to 2.2%), 3 of 400 | 99.1% | 90.3% | 52.7% | 64.5% |
| recolored photographs | 82.2% (77.6% to 86.0%), 259 of 315 | 17.8% | 82.1% | 100.0% | 1.0% (0.4% to 2.5%), 4 of 400 | 98.8% | 89.8% | 45.4% | 58.5% |
| screenshots | 74.6% (69.5% to 79.1%), 235 of 315 | 25.4% | 73.1% | 96.0% | 5.6% (4.0% to 7.9%), 31 of 550 | 93.0% | 82.8% | 11.8% | 20.4% |
| artwork | 76.8% (71.9% to 81.1%), 242 of 315 | 23.2% | 76.3% | 98.6% | 2.3% (1.2% to 4.4%), 8 of 353 | 97.1% | 85.8% | 25.5% | 38.3% |
| clip art | 72.4% (67.2% to 77.0%), 228 of 315 | 27.6% | 72.2% | 99.1% | 0.7% (0.2% to 2.3%), 2 of 307 | 99.1% | 83.7% | 52.9% | 61.1% |
| icons | 39.3% (33.6% to 45.2%), 106 of 270 | 60.7% | 37.4% | 96.1% | 1.8% (1.2% to 2.7%), 21 of 1177 | 95.7% | 55.7% | 18.2% | 24.9% |
| pixel art | 56.8% (51.3% to 62.2%), 179 of 315 | 43.2% | 56.2% | 97.5% | 1.8% (0.9% to 3.7%), 7 of 385 | 96.9% | 71.6% | 24.0% | 33.7% |
| palette images, as RGB | 76.2% (71.2% to 80.6%), 240 of 315 | 23.8% | 76.0% | 91.2% | 1.0% (0.4% to 2.2%), 5 of 521 | 98.8% | 86.0% | 44.5% | 56.2% |
| quantized, 256 colors | 84.8% (80.4% to 88.3%), 267 of 315 | 15.2% | 84.8% | 99.2% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 91.8% | 100.0% | 91.8% |
| quantized, 32 colors, dithered | 81.9% (77.3% to 85.8%), 258 of 315 | 18.1% | 81.9% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 90.1% | 100.0% | 90.1% |
| quantized, web colors, dithered | 90.5% (86.7% to 93.2%), 285 of 315 | 9.5% | 90.5% | 91.5% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 95.0% | 100.0% | 95.0% |
| 16-bit color | 75.2% (70.2% to 79.7%), 237 of 315 | 24.8% | 72.4% | 98.7% | 9.2% (6.8% to 12.5%), 37 of 400 | 89.1% | 81.6% | 7.6% | 13.8% |
| all | 78.6% (77.4% to 79.7%), 3924 of 4995 | 21.4% | 78.2% | 98.0% | 1.9% (1.6% to 2.2%), 122 of 6476 | 97.7% | 87.1% | 29.6% | 43.0% |

### repeated

| Category | Recall | False negatives | New | Right plane | False positives | Precision, half | F1, half | Precision, 1% | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 100.0% (98.2% to 100.0%), 210 of 210 | 0.0% | 100.0% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 100.0% | 100.0% | 100.0% |
| large photographs | 100.0% (98.2% to 100.0%), 210 of 210 | 0.0% | 100.0% | 100.0% | 0.0% (0.0% to 3.1%), 0 of 120 | 100.0% | 100.0% | 100.0% | 100.0% |
| reduced photographs | 93.8% (89.7% to 96.3%), 197 of 210 | 6.2% | 93.7% | 100.0% | 2.5% (0.9% to 7.1%), 3 of 120 | 97.4% | 95.6% | 27.5% | 42.5% |
| lossless photographs | 88.1% (83.0% to 91.8%), 185 of 210 | 11.9% | 88.0% | 98.1% | 0.7% (0.1% to 3.9%), 1 of 143 | 99.2% | 93.3% | 56.0% | 68.5% |
| resized photographs | 100.0% (98.2% to 100.0%), 210 of 210 | 0.0% | 100.0% | 100.0% | 0.8% (0.3% to 2.2%), 3 of 400 | 99.3% | 99.6% | 57.4% | 72.9% |
| recolored photographs | 99.0% (96.6% to 99.7%), 208 of 210 | 1.0% | 99.0% | 100.0% | 1.0% (0.4% to 2.5%), 4 of 400 | 99.0% | 99.0% | 50.0% | 66.5% |
| screenshots | 90.5% (85.7% to 93.8%), 190 of 210 | 9.5% | 90.4% | 96.7% | 5.6% (4.0% to 7.9%), 31 of 550 | 94.1% | 92.3% | 14.0% | 24.2% |
| artwork | 90.0% (85.2% to 93.4%), 189 of 210 | 10.0% | 89.8% | 98.1% | 2.3% (1.2% to 4.4%), 8 of 353 | 97.5% | 93.6% | 28.6% | 43.4% |
| clip art | 74.3% (68.0% to 79.7%), 156 of 210 | 25.7% | 74.2% | 97.9% | 0.7% (0.2% to 2.3%), 2 of 307 | 99.1% | 84.9% | 53.5% | 62.2% |
| icons | 35.2% (29.1% to 41.9%), 74 of 210 | 64.8% | 34.1% | 97.9% | 1.8% (1.2% to 2.7%), 21 of 1177 | 95.2% | 51.4% | 16.6% | 22.6% |
| pixel art | 60.0% (53.3% to 66.4%), 126 of 210 | 40.0% | 59.8% | 99.1% | 1.8% (0.9% to 3.7%), 7 of 385 | 97.1% | 74.2% | 25.0% | 35.3% |
| palette images, as RGB | 78.6% (72.5% to 83.6%), 165 of 210 | 21.4% | 78.3% | 91.4% | 1.0% (0.4% to 2.2%), 5 of 521 | 98.8% | 87.5% | 45.3% | 57.4% |
| quantized, 256 colors | 99.5% (97.4% to 99.9%), 209 of 210 | 0.5% | 99.5% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 99.8% | 100.0% | 99.8% |
| quantized, 32 colors, dithered | 94.8% (90.9% to 97.1%), 199 of 210 | 5.2% | 94.8% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 97.3% | 100.0% | 97.3% |
| quantized, web colors, dithered | 95.2% (91.5% to 97.4%), 200 of 210 | 4.8% | 95.2% | 81.9% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 97.6% | 100.0% | 97.6% |
| 16-bit color | 98.1% (95.2% to 99.3%), 206 of 210 | 1.9% | 97.9% | 99.5% | 9.2% (6.8% to 12.5%), 37 of 400 | 91.4% | 94.6% | 9.7% | 17.6% |
| all | 87.3% (86.2% to 88.4%), 2934 of 3360 | 12.7% | 87.2% | 97.6% | 1.9% (1.6% to 2.2%), 122 of 6476 | 97.9% | 92.3% | 31.9% | 46.7% |

### LSB matching

| Category | Recall | False negatives | New | Right plane | False positives | Precision, half | F1, half | Precision, 1% | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 76.0% (65.2% to 84.2%), 57 of 75 | 24.0% | 76.0% | 100.0% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 86.4% | 100.0% | 86.4% |
| large photographs | 78.7% (68.1% to 86.4%), 59 of 75 | 21.3% | 78.7% | none | 0.0% (0.0% to 3.1%), 0 of 120 | 100.0% | 88.1% | 100.0% | 88.1% |
| reduced photographs | 1.3% (0.2% to 7.2%), 1 of 75 | 98.7% | 0.0% | 0.0% | 2.5% (0.9% to 7.1%), 3 of 120 | 34.8% | 2.6% | 0.5% | 0.8% |
| lossless photographs | 5.3% (2.1% to 12.9%), 4 of 75 | 94.7% | 5.3% | 50.0% | 0.7% (0.1% to 3.9%), 1 of 143 | 88.4% | 10.1% | 7.2% | 6.1% |
| resized photographs | 4.0% (1.4% to 11.1%), 3 of 75 | 96.0% | 2.7% | 0.0% | 0.8% (0.3% to 2.2%), 3 of 400 | 84.2% | 7.6% | 5.1% | 4.5% |
| recolored photographs | 0.0% (0.0% to 4.9%), 0 of 75 | 100.0% | 0.0% | none | 1.0% (0.4% to 2.5%), 4 of 400 | 0.0% | 0.0% | 0.0% | 0.0% |
| screenshots | 28.0% (19.1% to 39.0%), 21 of 75 | 72.0% | 26.0% | 18.8% | 5.6% (4.0% to 7.9%), 31 of 550 | 83.2% | 41.9% | 4.8% | 8.2% |
| artwork | 49.3% (38.3% to 60.4%), 37 of 75 | 50.7% | 48.6% | 25.0% | 2.3% (1.2% to 4.4%), 8 of 353 | 95.6% | 65.1% | 18.0% | 26.4% |
| clip art | 16.0% (9.4% to 25.9%), 12 of 75 | 84.0% | 14.9% | 0.0% | 0.7% (0.2% to 2.3%), 2 of 307 | 96.1% | 27.4% | 19.9% | 17.7% |
| icons | 12.3% (6.4% to 22.5%), 8 of 65 | 87.7% | 12.3% | 0.0% | 1.8% (1.2% to 2.7%), 21 of 1177 | 87.3% | 21.6% | 6.5% | 8.5% |
| pixel art | 37.3% (27.3% to 48.6%), 28 of 75 | 62.7% | 34.7% | 42.1% | 1.8% (0.9% to 3.7%), 7 of 385 | 95.4% | 53.7% | 17.2% | 23.5% |
| palette images, as RGB | 29.3% (20.2% to 40.4%), 22 of 75 | 70.7% | 29.3% | 29.4% | 1.0% (0.4% to 2.2%), 5 of 521 | 96.8% | 45.0% | 23.6% | 26.2% |
| quantized, 256 colors | 24.0% (15.8% to 34.8%), 18 of 75 | 76.0% | 24.0% | 72.2% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 38.7% | 100.0% | 38.7% |
| quantized, 32 colors, dithered | 85.3% (75.6% to 91.6%), 64 of 75 | 14.7% | 85.3% | 62.5% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 92.1% | 100.0% | 92.1% |
| quantized, web colors, dithered | 94.7% (87.1% to 97.9%), 71 of 75 | 5.3% | 94.7% | 64.8% | 0.0% (0.0% to 1.0%), 0 of 400 | 100.0% | 97.3% | 100.0% | 97.3% |
| 16-bit color | 37.3% (27.3% to 48.6%), 28 of 75 | 62.7% | 28.8% | 29.6% | 9.2% (6.8% to 12.5%), 37 of 400 | 80.1% | 50.9% | 3.9% | 7.1% |
| all | 36.4% (33.7% to 39.2%), 433 of 1190 | 63.6% | 35.5% | 49.6% | 1.9% (1.6% to 2.2%), 122 of 6476 | 95.1% | 52.6% | 16.3% | 22.5% |

### By case

240 pictures for each case, 15 in each category. Differences of 20 points between two cells mean little. Icons that are too small for 8
hidden bytes are left out.

| Class | Hidden data | All categories | photographs from JPEG files | large photographs | reduced photographs | lossless photographs | resized photographs | recolored photographs | screenshots | artwork | clip art | icons | pixel art | palette images, as RGB | quantized, 256 colors | quantized, 32 colors, dithered | quantized, web colors, dithered | 16-bit color |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| in order | RGB plane 0, in order, 1% | 54.1% (47.7% to 60.4%), 125 of 231 | 100.0% | 100.0% | 40.0% | 60.0% | 80.0% | 80.0% | 40.0% | 66.7% | 6.7% | 33.3% | 6.7% | 13.3% | 80.0% | 66.7% | 40.0% | 40.0% |
| in order | RGB plane 0, in order, 5% | 78.9% (73.3% to 83.6%), 187 of 237 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 66.7% | 86.7% | 40.0% | 16.7% | 66.7% | 53.3% | 93.3% | 80.0% | 73.3% | 80.0% |
| in order | RGB plane 0, in order, 10% | 80.4% (74.9% to 84.9%), 193 of 240 | 100.0% | 100.0% | 80.0% | 93.3% | 100.0% | 100.0% | 73.3% | 86.7% | 46.7% | 13.3% | 80.0% | 53.3% | 100.0% | 93.3% | 73.3% | 93.3% |
| in order | RGB plane 0, in order, 25% | 94.2% (90.4% to 96.5%), 226 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 40.0% | 73.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| in order | RGB plane 0, in order, 50% | 97.5% (94.7% to 98.8%), 234 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 73.3% | 100.0% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% |
| in order | RGB plane 0, in order, 100% | 99.2% (97.0% to 99.8%), 238 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 86.7% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| in order | RGB plane 0, in order, random start, 1% | 69.4% (63.2% to 75.0%), 161 of 232 | 100.0% | 93.3% | 66.7% | 73.3% | 100.0% | 100.0% | 60.0% | 66.7% | 66.7% | 14.3% | 20.0% | 60.0% | 80.0% | 60.0% | 66.7% | 53.3% |
| in order | RGB plane 0, in order, random start, 5% | 80.3% (74.7% to 84.8%), 191 of 238 | 100.0% | 100.0% | 80.0% | 100.0% | 100.0% | 100.0% | 66.7% | 73.3% | 86.7% | 15.4% | 73.3% | 40.0% | 100.0% | 80.0% | 80.0% | 80.0% |
| in order | RGB plane 0, in order, random start, 10% | 84.6% (79.5% to 88.6%), 203 of 240 | 100.0% | 100.0% | 100.0% | 93.3% | 93.3% | 100.0% | 66.7% | 80.0% | 100.0% | 26.7% | 66.7% | 53.3% | 100.0% | 80.0% | 100.0% | 93.3% |
| in order | RGB plane 0, in order, random start, 25% | 90.4% (86.0% to 93.5%), 217 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 100.0% | 93.3% | 93.3% | 26.7% | 80.0% | 80.0% | 100.0% | 86.7% | 93.3% | 100.0% |
| in order | RGB plane 2, in order, 5% | 75.1% (69.2% to 80.2%), 178 of 237 | 100.0% | 100.0% | 86.7% | 100.0% | 100.0% | 100.0% | 66.7% | 80.0% | 20.0% | 8.3% | 33.3% | 46.7% | 100.0% | 60.0% | 86.7% | 100.0% |
| in order | RGB plane 2, in order, 25% | 89.6% (85.1% to 92.8%), 215 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 86.7% | 20.0% | 40.0% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% |
| in order | G plane 0, in order, 5% | 68.4% (62.2% to 74.0%), 160 of 234 | 93.3% | 100.0% | 73.3% | 93.3% | 86.7% | 86.7% | 60.0% | 80.0% | 13.3% | 0.0% | 20.0% | 53.3% | 93.3% | 60.0% | 66.7% | 86.7% |
| in order | G plane 0, in order, 25% | 75.4% (69.6% to 80.4%), 181 of 240 | 100.0% | 100.0% | 86.7% | 100.0% | 100.0% | 93.3% | 66.7% | 66.7% | 46.7% | 6.7% | 40.0% | 46.7% | 100.0% | 80.0% | 73.3% | 100.0% |
| scattered | RGB plane 0, regular scattering, 1% | 34.5% (28.6% to 40.9%), 79 of 229 | 100.0% | 100.0% | 6.7% | 6.7% | 0.0% | 0.0% | 0.0% | 53.3% | 6.7% | 0.0% | 13.3% | 33.3% | 40.0% | 53.3% | 93.3% | 20.0% |
| scattered | RGB plane 0, regular scattering, 5% | 75.3% (69.5% to 80.4%), 180 of 239 | 100.0% | 100.0% | 73.3% | 100.0% | 86.7% | 80.0% | 86.7% | 46.7% | 100.0% | 28.6% | 33.3% | 73.3% | 66.7% | 80.0% | 93.3% | 53.3% |
| scattered | RGB plane 0, regular scattering, 10% | 89.2% (84.6% to 92.5%), 214 of 240 | 100.0% | 100.0% | 86.7% | 100.0% | 93.3% | 100.0% | 93.3% | 100.0% | 93.3% | 40.0% | 60.0% | 86.7% | 100.0% | 93.3% | 93.3% | 86.7% |
| scattered | RGB plane 0, regular scattering, 25% | 96.2% (93.0% to 98.0%), 231 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 53.3% | 100.0% | 93.3% | 100.0% | 93.3% | 100.0% | 100.0% |
| scattered | RGB plane 0, regular scattering, 50% | 97.9% (95.2% to 99.1%), 235 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 73.3% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| scattered | RGB plane 0, random places, 1% | 30.7% (25.1% to 37.0%), 71 of 231 | 100.0% | 100.0% | 0.0% | 13.3% | 0.0% | 6.7% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 20.0% | 13.3% | 73.3% | 73.3% | 40.0% |
| scattered | RGB plane 0, random places, 5% | 77.7% (72.0% to 82.6%), 185 of 238 | 100.0% | 100.0% | 60.0% | 93.3% | 93.3% | 93.3% | 93.3% | 66.7% | 86.7% | 23.1% | 40.0% | 100.0% | 80.0% | 73.3% | 93.3% | 40.0% |
| scattered | RGB plane 0, random places, 10% | 86.2% (81.3% to 90.0%), 207 of 240 | 93.3% | 100.0% | 86.7% | 100.0% | 100.0% | 100.0% | 86.7% | 93.3% | 100.0% | 26.7% | 53.3% | 73.3% | 100.0% | 93.3% | 93.3% | 80.0% |
| scattered | RGB plane 0, random places, 25% | 96.2% (93.0% to 98.0%), 231 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 60.0% | 93.3% | 100.0% | 100.0% | 93.3% | 100.0% | 93.3% |
| scattered | RGB plane 0, random places, 50% | 98.8% (96.4% to 99.6%), 237 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 93.3% | 100.0% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% |
| scattered | RGB plane 0, random places, 100% | 99.6% (97.7% to 99.9%), 239 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| scattered | RGB plane 2, random places, 5% | 81.9% (76.5% to 86.2%), 194 of 237 | 100.0% | 100.0% | 93.3% | 100.0% | 100.0% | 100.0% | 86.7% | 73.3% | 86.7% | 16.7% | 33.3% | 80.0% | 100.0% | 46.7% | 86.7% | 93.3% |
| scattered | RGB plane 2, random places, 10% | 88.8% (84.1% to 92.2%), 213 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 73.3% | 93.3% | 93.3% | 33.3% | 66.7% | 100.0% | 100.0% | 66.7% | 93.3% | 100.0% |
| scattered | RGB plane 2, random places, 25% | 94.2% (90.4% to 96.5%), 226 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 100.0% | 53.3% | 66.7% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% |
| scattered | G plane 0, random places, 5% | 30.4% (24.8% to 36.7%), 70 of 230 | 100.0% | 100.0% | 6.7% | 6.7% | 0.0% | 6.7% | 6.7% | 40.0% | 0.0% | 0.0% | 13.3% | 33.3% | 26.7% | 53.3% | 46.7% | 26.7% |
| scattered | G plane 0, random places, 10% | 80.3% (74.7% to 84.9%), 187 of 233 | 100.0% | 100.0% | 73.3% | 66.7% | 100.0% | 100.0% | 73.3% | 66.7% | 80.0% | 37.5% | 53.3% | 86.7% | 93.3% | 80.0% | 73.3% | 80.0% |
| scattered | G plane 0, random places, 25% | 89.6% (85.1% to 92.8%), 215 of 240 | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 93.3% | 100.0% | 86.7% | 100.0% | 33.3% | 66.7% | 100.0% | 100.0% | 80.0% | 86.7% | 93.3% |
| scattered | RGB plane 0+1, random places, 10% | 92.9% (89.0% to 95.5%), 223 of 240 | 100.0% | 100.0% | 86.7% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 26.7% | 93.3% | 93.3% | 100.0% | 93.3% | 100.0% | 93.3% |
| scattered | RGB plane 0, 8 pieces, 5% | 50.8% (44.5% to 57.1%), 121 of 238 | 66.7% | 80.0% | 60.0% | 80.0% | 66.7% | 46.7% | 53.3% | 20.0% | 6.7% | 0.0% | 6.7% | 46.7% | 66.7% | 86.7% | 86.7% | 33.3% |
| scattered | RGB plane 0, 8 pieces, 10% | 68.8% (62.6% to 74.3%), 165 of 240 | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 100.0% | 26.7% | 60.0% | 26.7% | 6.7% | 46.7% | 33.3% | 93.3% | 73.3% | 86.7% | 53.3% |
| scattered | RGB plane 0, 8 pieces, 25% | 83.8% (78.6% to 87.9%), 201 of 240 | 100.0% | 100.0% | 86.7% | 100.0% | 100.0% | 100.0% | 93.3% | 86.7% | 40.0% | 33.3% | 60.0% | 60.0% | 100.0% | 86.7% | 100.0% | 93.3% |
| repeated | RGB plane 0, in order, block of 64 bytes, 10% | 78.3% (72.7% to 83.1%), 188 of 240 | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 93.3% | 86.7% | 93.3% | 46.7% | 13.3% | 40.0% | 33.3% | 100.0% | 86.7% | 93.3% | 100.0% |
| repeated | RGB plane 0, in order, block of 64 bytes, 30% | 85.4% (80.4% to 89.3%), 205 of 240 | 100.0% | 100.0% | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 86.7% | 53.3% | 40.0% | 73.3% | 86.7% | 100.0% | 100.0% | 100.0% | 93.3% |
| repeated | RGB plane 0, in order, block of 64 bytes, 100% | 92.1% (88.0% to 94.9%), 221 of 240 | 100.0% | 100.0% | 100.0% | 40.0% | 100.0% | 100.0% | 100.0% | 100.0% | 80.0% | 86.7% | 73.3% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% |
| repeated | RGB plane 0, in order, block of 500 bytes, 10% | 83.8% (78.6% to 87.9%), 201 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 80.0% | 80.0% | 73.3% | 0.0% | 66.7% | 86.7% | 93.3% | 86.7% | 93.3% | 86.7% |
| repeated | RGB plane 0, in order, block of 500 bytes, 30% | 91.2% (87.0% to 94.2%), 219 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 93.3% | 86.7% | 40.0% | 66.7% | 93.3% | 100.0% | 93.3% | 93.3% | 100.0% |
| repeated | RGB plane 0, in order, block of 500 bytes, 100% | 97.1% (94.1% to 98.6%), 233 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 60.0% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| repeated | RGB plane 0, in order, block of 5,000 bytes, 10% | 87.5% (82.7% to 91.1%), 210 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 80.0% | 73.3% | 6.7% | 86.7% | 80.0% | 100.0% | 86.7% | 93.3% | 100.0% |
| repeated | RGB plane 0, in order, block of 5,000 bytes, 30% | 87.1% (82.2% to 90.7%), 209 of 240 | 100.0% | 100.0% | 80.0% | 100.0% | 100.0% | 100.0% | 100.0% | 86.7% | 93.3% | 46.7% | 46.7% | 53.3% | 100.0% | 86.7% | 100.0% | 100.0% |
| repeated | RGB plane 0, in order, block of 5,000 bytes, 100% | 99.2% (97.0% to 99.8%), 238 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 93.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| repeated | RGB plane 2, in order, block of 500 bytes, 30% | 87.5% (82.7% to 91.1%), 210 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 73.3% | 100.0% | 80.0% | 26.7% | 46.7% | 80.0% | 100.0% | 100.0% | 93.3% | 100.0% |
| repeated | G plane 0, in order, block of 500 bytes, 30% | 79.6% (74.0% to 84.2%), 191 of 240 | 100.0% | 100.0% | 86.7% | 100.0% | 100.0% | 100.0% | 60.0% | 80.0% | 80.0% | 13.3% | 40.0% | 46.7% | 100.0% | 100.0% | 66.7% | 100.0% |
| repeated | RGB plane 0, in order, random start, block of 500 bytes, 30% | 92.5% (88.5% to 95.2%), 222 of 240 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 93.3% | 100.0% | 46.7% | 53.3% | 100.0% | 100.0% | 86.7% | 100.0% | 100.0% |
| repeated | RGB plane 0, in order, text of 500 bytes, 30% | 82.5% (77.2% to 86.8%), 198 of 240 | 100.0% | 100.0% | 73.3% | 100.0% | 100.0% | 100.0% | 86.7% | 80.0% | 53.3% | 20.0% | 33.3% | 80.0% | 100.0% | 100.0% | 100.0% | 93.3% |
| repeated | RGB plane 0, in order, random start, text of 500 bytes, 30% | 78.8% (73.1% to 83.5%), 189 of 240 | 100.0% | 100.0% | 73.3% | 93.3% | 100.0% | 100.0% | 93.3% | 86.7% | 20.0% | 0.0% | 26.7% | 66.7% | 100.0% | 100.0% | 100.0% | 100.0% |
| LSB matching | RGB plane 0, LSB matching, 1% | 34.6% (28.8% to 40.9%), 81 of 234 | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 13.3% | 60.0% | 0.0% | 0.0% | 20.0% | 33.3% | 26.7% | 80.0% | 93.3% | 13.3% |
| LSB matching | RGB plane 0, LSB matching, 5% | 33.5% (27.8% to 39.7%), 79 of 236 | 100.0% | 100.0% | 6.7% | 6.7% | 0.0% | 0.0% | 6.7% | 46.7% | 0.0% | 9.1% | 6.7% | 20.0% | 13.3% | 100.0% | 93.3% | 20.0% |
| LSB matching | RGB plane 0, LSB matching, 25% | 39.2% (33.2% to 45.5%), 94 of 240 | 93.3% | 100.0% | 0.0% | 13.3% | 6.7% | 0.0% | 6.7% | 60.0% | 20.0% | 0.0% | 53.3% | 20.0% | 33.3% | 80.0% | 100.0% | 40.0% |
| LSB matching | RGB plane 0, LSB matching, 100% | 39.6% (33.6% to 45.9%), 95 of 240 | 0.0% | 0.0% | 0.0% | 6.7% | 13.3% | 0.0% | 80.0% | 20.0% | 46.7% | 40.0% | 80.0% | 60.0% | 20.0% | 86.7% | 100.0% | 80.0% |
| LSB matching | RGB plane 0, LSB matching, in order, 25% | 35.0% (29.2% to 41.2%), 84 of 240 | 86.7% | 93.3% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 60.0% | 13.3% | 6.7% | 26.7% | 13.3% | 26.7% | 80.0% | 86.7% | 33.3% |

"Regular scattering" is the method of STEGOMINE. The random places of other programs are found about as often, within 4
points at every amount.

A repeated text that starts at the first pixel is read in 235 of 240 pictures, and with a random start in none.

## Text at different positions

12 kinds of text with 16 to 1,000 characters. Compressed text is left out of this table, and was never recognized. "Whole" means that every
character was read.

| Position | Recall | False negatives | Whole | False positives | Precision, half | F1, half | Precision, 1% | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first pixel | 98.0% (97.1% to 98.6%), 1281 of 1307 | 2.0% | 98.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 100.0% | 99.0% | 97.0% | 97.5% |
| random byte | 0.0% (0.0% to 0.3%), 0 of 1307 | 100.0% | 0.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0.0% | 0.0% | 0.0% | 0.0% |
| random bit | 0.0% (0.0% to 0.3%), 0 of 1304 | 100.0% | 0.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0.0% | 0.0% | 0.0% | 0.0% |
| up to the last pixel | 0.0% (0.0% to 0.3%), 0 of 1305 | 100.0% | 0.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0.0% | 0.0% | 0.0% | 0.0% |
| plane 2, random byte | 0.0% (0.0% to 0.3%), 0 of 1304 | 100.0% | 0.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0.0% | 0.0% | 0.0% | 0.0% |
| red only, random byte | 0.0% (0.0% to 0.3%), 0 of 1291 | 100.0% | 0.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0.0% | 0.0% | 0.0% | 0.0% |
| columns, random byte | 0.0% (0.0% to 0.3%), 0 of 1303 | 100.0% | 0.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0.0% | 0.0% | 0.0% | 0.0% |
| every 5th value | 0.0% (0.0% to 0.3%), 0 of 1273 | 100.0% | 0.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0.0% | 0.0% | 0.0% | 0.0% |
| scattered | 0.0% (0.0% to 0.3%), 0 of 1306 | 100.0% | 0.0% | 0.0% (0.0% to 0.1%), 2 of 6476 | 0.0% | 0.0% | 0.0% | 0.0% |

| First pixel, by length | 16 | 24 | 40 | 80 | 200 | 1,000 |
| --- | --- | --- | --- | --- | --- | --- |
| found | 92.7% | 96.4% | 99.1% | 100.0% | 100.0% | 100.0% |

| First pixel, by kind | prose | short messages | Python | JavaScript | C | HTML | CSV | JSON files | JSON messages | UTF-8 | Base64 | compressed bytes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| found | 100.0% | 99.2% | 98.3% | 89.0% | 97.5% | 100.0% | 99.2% | 98.3% | 100.0% | 96.7% | 100.0% | 0.0% |

Most of the missed texts are JavaScript (13 of 26) and have 16 or 24 characters (24 of 26). The pixel tests, which cannot read, raise a new alarm for
40.9% of the texts with 1,000 characters, mostly in photographs from JPEG files.

### By category, from the first pixel

| Category | Recall | False positives |
| --- | --- | --- |
| large photographs | 98.8% (93.6% to 99.8%), 83 of 84 | 0.0% (0.0% to 3.1%), 0 of 120 |
| reduced photographs | 97.6% (91.7% to 99.3%), 82 of 84 | 0.0% (0.0% to 3.1%), 0 of 120 |
| lossless photographs | 97.6% (91.7% to 99.3%), 82 of 84 | 0.0% (0.0% to 2.6%), 0 of 143 |
| resized photographs | 95.2% (88.3% to 98.1%), 79 of 83 | 0.0% (0.0% to 1.0%), 0 of 400 |
| recolored photographs | 97.6% (91.5% to 99.3%), 80 of 82 | 0.0% (0.0% to 1.0%), 0 of 400 |
| artwork | 97.6% (91.5% to 99.3%), 80 of 82 | 0.0% (0.0% to 1.1%), 0 of 353 |
| clip art | 100.0% (95.5% to 100.0%), 82 of 82 | 0.0% (0.0% to 1.2%), 0 of 307 |
| pixel art | 96.3% (89.8% to 98.7%), 79 of 82 | 0.0% (0.0% to 1.0%), 0 of 385 |
| photographs from JPEG files | 98.8% (93.5% to 99.8%), 82 of 83 | 0.0% (0.0% to 1.0%), 0 of 400 |
| quantized, 256 colors | 98.8% (93.4% to 99.8%), 81 of 82 | 0.0% (0.0% to 1.0%), 0 of 400 |
| quantized, 32 colors, dithered | 98.8% (93.4% to 99.8%), 81 of 82 | 0.2% (0.0% to 1.4%), 1 of 400 |
| quantized, web colors, dithered | 100.0% (95.5% to 100.0%), 82 of 82 | 0.0% (0.0% to 1.0%), 0 of 400 |
| 16-bit color | 100.0% (95.5% to 100.0%), 82 of 82 | 0.0% (0.0% to 1.0%), 0 of 400 |
| palette images, as RGB | 95.1% (88.1% to 98.1%), 78 of 82 | 0.0% (0.0% to 0.7%), 0 of 521 |
| screenshots | 97.6% (91.5% to 99.3%), 80 of 82 | 0.0% (0.0% to 0.7%), 0 of 550 |
| icons | 98.6% (92.2% to 99.7%), 68 of 69 | 0.1% (0.0% to 0.5%), 1 of 1177 |

## Time and memory

The whole analysis of a PNG file in a new process, 5 pictures and 3 rounds for each line, with nothing else running. Pictures below 24 megapixels are cut
from larger ones, and smaller originals are filled up with their mirror image.

| Pictures | Megapixels | Opening | Analysis | Slowest analysis | Peak memory | Of which the analysis adds |
| --- | --- | --- | --- | --- | --- | --- |
| large photographs from JPEG files | 0.08 | 0.01 s | 0.15 s | 0.16 s | 141 MB | 18 MB |
| large photographs from JPEG files | 0.5 | 0.02 s | 0.22 s | 0.24 s | 148 MB | 23 MB |
| large photographs from JPEG files | 1 | 0.04 s | 0.29 s | 0.31 s | 165 MB | 31 MB |
| large photographs from JPEG files | 8 | 0.25 s | 0.91 s | 0.92 s | 298 MB | 52 MB |
| large photographs from JPEG files | 24 | 0.75 s | 2.22 s | 2.29 s | 503 MB | 0 MB |
| screenshots and figures of a manual | 0.08 | 0.01 s | 0.16 s | 0.18 s | 140 MB | 18 MB |
| screenshots and figures of a manual | 0.5 | 0.02 s | 0.22 s | 0.24 s | 147 MB | 23 MB |
| screenshots and figures of a manual | 1 | 0.03 s | 0.31 s | 0.32 s | 164 MB | 31 MB |

Opening means reading the PNG file. At 24 megapixels reading the file needs more memory than the
analysis, so the analysis adds none to the peak. In the large run above, with one thread for each of 4 processes, the search for readable data took
7% of the time of the pixel tests.

## Why 16-bit color pictures raise alarms

The roadmap reported false alarms in 6.0% of 150 pictures with 16-bit color. On the new pictures 1.5.0 raises 9.2% false alarms, 37 of 400 photographs reduced with rounding. This
was examined on 800 older pictures and repeated on 800 pictures of `validation-4`. Nothing in the detection was changed.

Share of unchanged pictures with an alarm, 400 photographs from JPEG files and 100 each of resized photographs, lossless
photographs, screenshots and artwork:

| Made from the same pictures | Older pictures | `validation-4` |
| --- | --- | --- |
| unchanged originals | 2.0%, 16 of 800 | 1.0%, 8 of 800 |
| 5, 6 and 5 bits, stretched by rounding | 12.5%, 100 | 10.6%, 85 |
| 5, 6 and 5 bits, low bits are copies of the high bits | 10.6%, 85 | 10.1%, 81 |
| 5, 6 and 5 bits, **low bits are zero** | **2.2%, 18** | **1.8%, 14** |
| 5 bits for each channel, rounding | 11.9%, 95 | 9.6%, 77 |
| 6 bits for each channel, rounding | 12.8%, 102 | 10.4%, 83 |
| 4 bits for each channel, rounding | 6.4%, 51 | 7.0%, 56 |
| 5, 6 and 5 bits **with ordered dithering** | **73.4%, 587** | **76.8%, 614** |

**The cause.** A picture with 5 or 6 bits for each color has no information in its lowest 2 or 3 bit planes. Programs fill them from
the high bits, so that white stays white. The tests for replaced bits and for data in order ask whether the lowest bits follow
from the neighboring pixels. Here they do not. They follow from the high bits of the same pixel, and in fine detail that looks like
replaced data.

- The same pictures with zeros in the low bits hold the same information, and the extra alarms are almost gone: of the 80 pictures
  of `validation-4` with a new alarm, 8 keep one.
- 70 of these 80 name only the filled planes: 0 to 2 in red and blue, 0 and 1 in green. The table of the command
  `color16` shows 71, because it counts planes 0 to 2 in every channel.
- Detail matters. In the quarter of the photographs with the most detail 46 of 150 raise an alarm, in the calmest quarter 2 of 150.
- The effect is not special to 16-bit color. Pictures with 6, 5 or 4 bits for each channel do the same.

**Ordered dithering is a larger problem,** and was not known before. It adds a fixed pattern of 4 by 4 pixels before the bits are cut
off. More than half of these alarms (340 of 606) also name a plane that holds real picture data, so the filled bits explain only a part.
Pictures reduced to 32 or 216 colors with error diffusion raised no alarm in the baseline, 0 of 800.

**A possible correction, for a later milestone.** All values of such a picture belong to one of a few fixed patterns. That was true for
all pictures made here, for 3 of 1,600 originals, all of them screenshots, and for none of 1,600 pictures in which data was hidden after the
reduction, where at most 99.2% of the pixels fit. So the filled planes could be recognized without losing data that was hidden later. Data
hidden *before* the picture was stretched would keep the pattern, so the result must be "no result" and not "ordinary". Dithered
pictures need their own study. Neither was built or tested as a rule.

These pictures were made for the test. Real files from 16-bit screens, games and cameras may be filled or dithered in other ways.

## The data

`validation-4` and `test-4` were collected on 2027-01-01 and had no part in any rule of 1.5.0. `test-4` has **not been
measured**. Only its files and hashes were checked. It stays closed until the rules of the next version are fixed in a commit,
and then gives one result for 1.5.0 and one for the new version.

| Role | Sets | May be used for |
| --- | --- | --- |
| Development and tuning | `tuning`, `validation`, `test`, `validation-2`, `test-2`, `validation-3`, `test-3` | Everything. All of them have been seen |
| Validation | `validation-4` | This baseline, then checking rules that were made on the development sets |
| Final evaluation | `test-4` | One measurement at the end |

### Pictures

| Group | tuning | validation | test | validation-2 | test-2 | validation-3 | test-3 | validation-4 | test-4 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| artwork | 100 | 60 | 127 | 58 | 106 | 120 | 193 | 353 | 388 |
| large | 275 | 176 | 385 | 92 | 160 | 72 | 153 | 120 | 194 |
| small | 1,000 | 400 | 900 | 500 | 1,000 | 400 | 1,350 | 400 | 1,000 |
| clip art | 0 | 0 | 0 | 50 | 100 | 54 | 141 | 307 | 322 |
| lossless | 0 | 0 | 0 | 86 | 175 | 54 | 164 | 143 | 275 |
| screenshots | 0 | 0 | 0 | 60 | 101 | 94 | 210 | 550 | 565 |
| icons | 0 | 0 | 0 | 0 | 0 | 1,101 | 3,060 | 1,177 | 3,660 |
| palette | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 521 | 434 |
| pixel art | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 385 | 334 |
| all | 1,375 | 636 | 1,412 | 846 | 1,642 | 1,895 | 5,271 | 3,956 | 7,172 |

### Texts

| Group | tuning | validation-3 | test-3 | validation-4 | test-4 |
| --- | --- | --- | --- | --- | --- |
| C | 120 | 120 | 64 | 50 | 86 |
| CSV | 222 | 23 | 46 | 27 | 79 |
| Go | 120 | 17 | 60 | 89 | 60 |
| HTML | 86 | 59 | 75 | 13 | 74 |
| JSON | 85 | 113 | 119 | 120 | 97 |
| JavaScript | 120 | 120 | 101 | 52 | 81 |
| Python | 120 | 99 | 120 | 101 | 120 |
| UTF-8 | 9 | 9 | 9 | 18 | 21 |
| XML | 120 | 120 | 22 | 31 | 19 |
| YAML | 120 | 104 | 120 | 120 | 120 |
| prose | 17 | 59 | 119 | 120 | 120 |
| short messages | 2 | 2 | 2 | 2 | 2 |
| all | 1,141 | 845 | 857 | 743 | 879 |

Result of the check, in which all nine sets were compared:

- 24,205 of 24,205 pictures were read, 0 do not match their hash.
- Pairs of pictures in different sets that look alike: 0.
- 4,465 texts were read, 0 do not match their hash.
- Texts that share more than 2% of their lines with another set: 0.

The hash of a set is taken over the sorted SHA-256 values of its files, one on each line. Every single file is listed
with its own SHA-256 in `images.json` and `texts.json`, and each download is checked against it.

| Files | Number | SHA-256 |
| --- | --- | --- |
| `images.json` | | `37bd396ffb8567f6e7a197f7a228ae50df1482aa09061b4339d1ecc232f279f9` |
| `texts.json` | | `3d6dd12fa53535e331f6b88e2542bbb921b927396aa2476f6f8ace3d29cb0826` |
| `validation-4`, pictures | 3,956 | `1ec05f5d00f43d498d35cb28c7c1b0adb42ca08ea80fd75aab2b5e25728c4f62` |
| `test-4`, pictures | 7,172 | `df5db1e3fedbb6e95ee9efa3fbe65dce4c0f51f52f25ec1a187adce3acf01e0e` |
| `validation-4`, texts | 743 | `ee18c4ba99634c4af0b4a8d4d5d55d3b98c9a62692803e7c57fce285bb3bffb8` |
| `test-4`, texts | 879 | `8ceb330d1d989b0475df9bd4ae630f7f652b25b582d8bf924b701f4240703c42` |

### How the files were chosen

1. Archives came from Ubuntu's package archive, GitHub, PyPI, npm, the Go module proxy, the NLTK collections and Open
   Images. Every source that was used by an earlier set was left out, except Open Images and the collection of translations
   `udhr2`, which hold a new picture or language for each entry. Some sources are relatives of earlier ones, such as the wallpapers of
   another Ubuntu release or another flight of OpenDroneMap. Only step 4 protects against similar pictures there.
2. Each source was given to one of the two sets before anything was measured. One source serves both: the codec corpus of
   imazen, which packs independent collections. `validation-4` has its folders kadid10k, gb82 and clic2025/final-test,
   `test-4` has CID22 and clic2025/training.
3. From each source a limited number of files was drawn at random, with the seed 20270101 for pictures, 20270102 for texts, 161
   for the small photographs of `validation-4` and 162 for those of `test-4`. Limits for each folder keep series of similar files small.
4. A picture was left out when it looked like one of 13,077 older pictures or one that was already chosen: its 64 brightness
   steps differ in at most 10 places and its 8 by 8 small copy by at most 14 levels, or in at most 4 places and 40 levels.
   For icons the limits are 3 places and 5 levels. About 3,400 candidates were left out.
5. All chosen large and lossless photographs, screenshots, drawings, pixel art and palette images were looked at in small copies.
   Pictures of the wrong kind were removed, 45 by hand, and some sources were moved to the group that fits them. No result was known at that time.
6. A text was left out when it shares more than 2% of its longer lines with a text of another set.

The 16-bit color and quantized pictures are made from the small photographs with Pillow, by fixed rules in
`backend/tools/benchmark/cases.py`. They are no independent pictures.

## How it was measured

- **Pictures** are cut to their middle 0.5 megapixels, which keeps the pixel values. Small ones are used whole. Each one is
  measured unchanged, and a picture counts as a false alarm when any of the five pixel tests reports an anomaly.
- **Hidden data** uses 15 pictures of each category for each of 54 cases, so 240 pictures for each case. The places and the
  data follow from the SHA-256 of the picture and the name of the case.
- **In order** and **regular scattering** use STEGOMINE's own bit writer. STEGOMINE scatters over a regular lattice, which is not
  the same as random places, so random places and separate pieces are cases of their own.
- **Repeated data** is a random block of 64, 500 or 5,000 bytes or a text of 500 characters, written again and again. 1.5.0 has
  no test for repetition. What is found here is found by the general tests.
- **Texts** come from files of other projects, 20 for each of 12 kinds, 6 lengths and 9 positions.
- **Precision and F1** depend on how many pictures hold data, so they are given for half of them and for 1 of 100.

## Repeat it

Measured with commit `4843ee2` of `main`. Its folder `backend/stegomine` is the same as in version 1.5.0, `6e340ea`. Linux x86-64 on 4
processors (Intel Xeon, 2.3 GHz), 16 GB of memory, Python 3.13.18, NumPy 2.6.0, SciPy 1.18.1, Pillow 13.0.0 and OpenCV 5.1.0.95. The
tables were written with a later version of the report command, which changes no figure.

```bash
git clone https://github.com/shamitajan/stegomine.git && cd stegomine/backend
# The commit that added this document. Commit 4843ee2, which was measured, has the same application and cases.
git checkout $(git log --diff-filter=A --format=%h -- ../docs/benchmark-1.6.0-baseline.md)
python -m venv .venv && .venv/bin/pip install -c constraints.txt -e ".[dev]"
export OMP_NUM_THREADS=1                       # one thread for each worker process
source .venv/bin/activate

python -m tools.benchmark fetch DATA --set validation-4 --set test-4
python -m tools.benchmark audit DATA
python -m tools.benchmark evaluate DATA --set validation-4 --output baseline.jsonl.gz
python -m tools.benchmark report baseline.jsonl.gz
python -m tools.benchmark.color16 DATA --set validation-4         # the study of 16-bit color
env -u OMP_NUM_THREADS python -m tools.benchmark performance DATA --set validation-4     # Linux only
```

`fetch` needs `dpkg-deb` or Python 3.14 to open Ubuntu packages. `audit` compares with the older sets when they are in `DATA` too: run
`fetch DATA` without `--set` first, about 15 GB. `evaluate` takes about 35 minutes on 4 processor cores. `color16` takes 6 minutes. Its results for the older pictures come from
the same command with `--set` for each of the seven older sets. To measure another version with the same
pictures, add `--engine FOLDER` with its backend folder. The same versions give the same results, apart from the times. Other versions of
Pillow may decode JPEG files or choose color tables slightly differently.

## Limits

- **Validation is now seen.** These figures may guide the next rules only through the development sets. `validation-4` checks them, and
  `test-4` gives the final result.
- **Few cameras.** Of the 120 large photographs of `validation-4`, 50 come from two drone flights and 16 show the same bananas. Their
  false alarm rate of 0% has an upper limit of 3.1%.
- **Made, not found.** 16-bit color and quantized pictures are made from photographs by one program. No source with real 16-bit files was
  used. Screenshots and drawings in 16-bit color are only in the separate study above.
- **Pixel art** includes sprites of games, and some of them were drawn or rendered in full color.
- **Sources repeat.** The programs, games and icon themes decide the rates of their groups, and the confidence ranges do not include this.
- **Small cells.** 15 pictures for each case and category show large differences only.
- **Only the tested methods.** Hidden data comes from STEGOMINE's own writer and the rules above, not from other programs. Text that is
  compressed or encrypted counts as random data. Transparency and JPEG files were not tested.
- **Hidden sizes** are shares of the chosen planes and channels, so 10% of a large picture is more data than 10% of a small one.
