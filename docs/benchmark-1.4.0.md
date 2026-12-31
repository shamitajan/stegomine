# Detection benchmark of version 1.4.0

How often the statistical tests of STEGOMINE 1.4.0 are right and wrong, compared with 1.3.0. Version 1.5.0 uses
the same tests with the same results, and has its own [benchmark](benchmark.md) with new images. The rules were
fixed before the test images were measured, and the test images were measured once.

**In short:**

- **False alarms** fell from 2.7% to 1.2% of 4,122 unchanged images. Counted by picture, 48 of 1,642
  (2.9%) raised one in any of their sizes or versions, against 98 (6.0%) in 1.3.0. Artwork is still weak: about one in five.
- **LSB matching** is found in 96% to 99% of the photographs that came unchanged from a JPEG file, with 0.1% to 1% of
  the values used, scattered. After resizing, recoloring or reducing it is practically never found. This is not a
  general detector for LSB matching.
- **Small payloads:** data in order that fills 1% of plane 0 is found in 80% to 100% of the photographs, against 10% to
  45%. Scattered data of 1% is found only in photographs from JPEG files.
- **The price:** in clip art and screenshots, some data that 1.3.0 noticed now shows only mixed signals.

## False alarms on unchanged images

| Images | Tested | Any test, 1.4.0 | Any test, 1.3.0 |
| --- | --- | --- | --- |
| Small photographs, JPEG | 1000 | 0.0% (0.0 to 0.4%) | 0.9% (0.5 to 1.7%) |
| Large photographs, JPEG | 160 | 0.0% (0.0 to 2.3%) | 1.2% (0.3 to 4.4%) |
| Photographs, PNG and TIFF | 175 | 1.7% (0.6 to 4.9%) | 4.6% (2.3 to 8.8%) |
| Large photographs, reduced four times | 160 | 3.1% (1.3 to 7.1%) | 3.1% (1.3 to 7.1%) |
| Small photographs, resized | 1000 | 0.5% (0.2 to 1.2%) | 0.7% (0.3 to 1.4%) |
| Small photographs, recolored | 1000 | 1.2% (0.7 to 2.1%) | 2.1% (1.4 to 3.2%) |
| Artwork | 106 | 21.7% (14.9 to 30.5%) | 24.5% (17.3 to 33.5%) |
| Clip art | 100 | 0.0% (0.0 to 3.7%) | 11.0% (6.3 to 18.6%) |
| Screenshots | 101 | 1.0% (0.2 to 5.4%) | 17.8% (11.6 to 26.4%) |
| Large photographs, up to 2 MP | 160 | 0.0% (0.0 to 2.3%) | 1.9% (0.6 to 5.4%) |
| Large photographs, up to 8 MP | 160 | 0.0% (0.0 to 2.3%) | 0.0% (0.0 to 2.3%) |
| **All of these together** | 4122 | 1.2% (0.9 to 1.6%) | 2.7% (2.2 to 3.2%) |
| Generated images | 40 | 10.0% (4.0 to 23.1%) | 17.5% (8.7 to 31.9%) |

Brackets hold the 95% confidence interval. The same photographs appear in several rows, so these rows are not
independent. The generated images are flat colors, ramps, noise, patterns and text. They are left out of the
total, because their share is arbitrary.

By test, for all images above except the generated ones:

| Test | Anomaly, 1.4.0 | Mixed signals | No result | Anomaly, 1.3.0 |
| --- | --- | --- | --- | --- |
| Replaced bits by plane | 1.0% | 4.9% | 0.0% | 2.4% |
| Data stored in order | 0.1% | 0.5% | 0.0% | 0.3% |
| Chi-square | 0.0% | 25.1% | 0.1% | 0.0% |
| Sample pairs | 0.1% | 21.0% | 0.0% | 0.2% |
| Colors that JPEG cannot produce | 0.05% | 10.3% | 51.9% | new |

The two false alarms of the color check were one resized and one recolored photograph.

## Precision and recall

Recall is the share of images with hidden data that raise an anomaly in any test. False negatives are the rest,
and false positives are the false alarms from above. Precision assumes that half of all images hold data. All
cases count equally, including many that cannot be found, such as 0.1% in a resized photograph.

**Replaced bits, 180 cases**

| Images | Recall | False negatives | False positives | Precision | Recall, 1.3.0 | False negatives, 1.3.0 | False positives, 1.3.0 | Precision, 1.3.0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Small photographs, JPEG | 99.0% | 1.0% | 0.0% | 100.0% | 68.3% | 31.7% | 0.9% | 98.7% |
| Large photographs, JPEG | 99.4% | 0.6% | 0.0% | 100.0% | 69.4% | 30.6% | 1.2% | 98.2% |
| Photographs, PNG and TIFF | 84.4% | 15.6% | 1.7% | 98.0% | 66.4% | 33.6% | 4.6% | 93.6% |
| Large photographs, reduced four times | 77.0% | 23.0% | 3.1% | 96.1% | 68.9% | 31.1% | 3.1% | 95.7% |
| Small photographs, resized | 77.6% | 22.4% | 0.5% | 99.4% | 67.9% | 32.1% | 0.7% | 99.0% |
| Small photographs, recolored | 77.3% | 22.7% | 1.2% | 98.5% | 68.2% | 31.8% | 2.1% | 97.0% |
| Artwork | 78.8% | 21.2% | 21.7% | 78.4% | 71.8% | 28.2% | 24.5% | 74.5% |
| Clip art | 52.0% | 48.0% | 0.0% | 100.0% | 56.1% | 43.9% | 11.0% | 83.6% |
| Screenshots | 66.0% | 34.0% | 1.0% | 98.5% | 67.4% | 32.6% | 17.8% | 79.1% |

**LSB matching, 18 cases**

| Images | Recall | False negatives | False positives | Precision | Recall, 1.3.0 | False negatives, 1.3.0 | False positives, 1.3.0 | Precision, 1.3.0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Small photographs, JPEG | 84.6% | 15.4% | 0.0% | 100.0% | 0.8% | 99.2% | 0.9% | 48.1% |
| Large photographs, JPEG | 87.3% | 12.7% | 0.0% | 100.0% | 1.1% | 98.9% | 1.2% | 47.1% |
| Photographs, PNG and TIFF | 42.8% | 57.2% | 1.7% | 96.1% | 5.6% | 94.4% | 4.6% | 54.9% |
| Large photographs, reduced four times | 3.9% | 96.1% | 3.1% | 55.4% | 3.1% | 96.9% | 3.1% | 49.4% |
| Small photographs, resized | 1.0% | 99.0% | 0.5% | 67.6% | 1.7% | 98.3% | 0.7% | 70.4% |
| Small photographs, recolored | 1.7% | 98.3% | 1.2% | 59.1% | 2.0% | 98.0% | 2.1% | 49.0% |
| Artwork | 30.1% | 69.9% | 21.7% | 58.1% | 21.9% | 78.1% | 24.5% | 47.2% |
| Clip art | 7.8% | 92.2% | 0.0% | 100.0% | 18.2% | 81.8% | 11.0% | 62.3% |
| Screenshots | 9.9% | 90.1% | 1.0% | 90.9% | 24.0% | 76.0% | 17.8% | 57.4% |

Where recall is close to the false positives, nothing was found: these are the same false alarms. This is the case
for LSB matching in reduced, resized and recolored photographs, and mostly in artwork.

All nine groups together, each case with the same number of images from each group:

| Rules and kind of data | Recall | False negatives | False positives | Precision, half hold data | F1 | Precision, 1% hold data |
| --- | --- | --- | --- | --- | --- | --- |
| Any test, 1.4.0, replaced bits | 79.1% | 20.9% | 1.3% | 98.4% | 87.7% | 38.3% |
| Any test, 1.4.0, LSB matching | 29.9% | 70.1% | 1.3% | 95.9% | 45.6% | 19.0% |
| Any test, 1.3.0, replaced bits | 67.1% | 32.9% | 2.8% | 96.0% | 79.0% | 19.4% |
| Any test, 1.3.0, LSB matching | 8.7% | 91.3% | 2.8% | 75.6% | 15.6% | 3.0% |

If only 1 of 100 images holds data, most alarms are false, even at 1.3% false positives. A precision of 100% only
means that no false alarm occurred among these images. It is not a promise.

## LSB matching

LSB matching adds or subtracts 1 instead of replacing a bit. The figures are the share of images with an anomaly in any test
of 1.4.0. The percentages at the left are the share of all values that carry data.

**Scattered**

| Filled | Small, JPEG | Large, JPEG | PNG, TIFF | Reduced | Resized | Recolored | Artwork | Clip art | Screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.1% | 98% | 99% | 41% | 4% | 1% | 1% | 30% | 0% | 4% |
| 0.5% | 98% | 99% | 41% | 4% | 1% | 2% | 30% | 0% | 2% |
| 1% | 96% | 99% | 41% | 2% | 1% | 2% | 28% | 4% | 5% |
| 5% | 95% | 98% | 46% | 2% | 1% | 2% | 30% | 2% | 6% |
| 10% | 96% | 98% | 50% | 2% | 1% | 2% | 29% | 5% | 8% |
| 25% | 95% | 98% | 48% | 5% | 4% | 1% | 28% | 14% | 10% |
| 50% | 1% | 2% | 4% | 9% | 1% | 2% | 20% | 24% | 19% |
| 100% | 1% | 5% | 9% | 6% | 2% | 6% | 28% | 57% | 62% |

**In order from the top left**

| Filled | Small, JPEG | Large, JPEG | PNG, TIFF | Reduced | Resized | Recolored | Artwork | Clip art | Screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.1% | 96% | 99% | 44% | 2% | 1% | 1% | 34% | 0% | 4% |
| 0.5% | 94% | 96% | 49% | 4% | 1% | 1% | 35% | 0% | 5% |
| 1% | 94% | 98% | 51% | 4% | 1% | 1% | 38% | 0% | 6% |
| 5% | 89% | 98% | 54% | 2% | 1% | 1% | 34% | 1% | 5% |
| 10% | 90% | 96% | 46% | 2% | 0% | 0% | 30% | 8% | 8% |
| 25% | 91% | 96% | 50% | 5% | 0% | 0% | 28% | 12% | 9% |
| 50% | 91% | 98% | 51% | 4% | 0% | 1% | 22% | 10% | 16% |

- **It works** when the pixels are exactly those that a color JPEG file gave when it was opened. The amount
  hardly matters up to 25%, since a few changed values are enough.
- **It stops working** when half or more of the values are used in all channels, scattered. The picture then looks
  like one that never was a JPEG file, and the check gives no result.
- **PNG and TIFF photographs:** most of those that are found were probably JPEG files before.
- **Clip art and screenshots** with 100% are noticed by the tests for replaced bits, not by the color check.

## Payloads from 0.1% to 25%

Replaced bits in all three channels. Brackets hold the result of 1.3.0. Low figures there for artwork, clip art and
screenshots are mostly false alarms, not found data.

**Plane 0, scattered**

| Filled | Small, JPEG | Large, JPEG | PNG, TIFF | Reduced | Resized | Recolored | Artwork | Clip art | Screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.1% | 98% (0%) | 95% (2%) | 44% (2%) | 4% (4%) | 0% (1%) | 1% (2%) | 30% (19%) | 0% (11%) | 1% (19%) |
| 0.5% | 99% (0%) | 98% (2%) | 44% (2%) | 4% (4%) | 0% (0%) | 2% (2%) | 28% (18%) | 0% (10%) | 4% (21%) |
| 1% | 99% (1%) | 99% (2%) | 50% (5%) | 5% (5%) | 1% (2%) | 4% (6%) | 31% (24%) | 4% (12%) | 4% (16%) |
| 5% | 100% (85%) | 100% (91%) | 84% (61%) | 76% (76%) | 90% (91%) | 85% (86%) | 70% (68%) | 69% (71%) | 81% (81%) |
| 10% | 100% (99%) | 100% (99%) | 100% (92%) | 98% (98%) | 99% (100%) | 98% (99%) | 90% (90%) | 99% (99%) | 96% (98%) |
| 25% | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) |

**Plane 0, in order**

| Filled | Small, JPEG | Large, JPEG | PNG, TIFF | Reduced | Resized | Recolored | Artwork | Clip art | Screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.1% | 96% (0%) | 98% (2%) | 44% (2%) | 4% (4%) | 0% (0%) | 1% (2%) | 30% (24%) | 0% (9%) | 4% (19%) |
| 0.5% | 94% (1%) | 99% (2%) | 55% (4%) | 36% (4%) | 81% (1%) | 71% (4%) | 45% (24%) | 9% (11%) | 8% (19%) |
| 1% | 96% (44%) | 100% (45%) | 80% (10%) | 81% (34%) | 89% (29%) | 86% (36%) | 71% (32%) | 21% (12%) | 50% (21%) |
| 5% | 99% (95%) | 100% (100%) | 98% (84%) | 96% (94%) | 99% (95%) | 96% (94%) | 92% (90%) | 32% (36%) | 84% (85%) |
| 10% | 100% (100%) | 100% (100%) | 100% (91%) | 99% (96%) | 100% (99%) | 95% (95%) | 96% (94%) | 57% (59%) | 92% (90%) |
| 25% | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 95% (95%) | 95% (95%) |

**Plane 2, scattered**

| Filled | Small, JPEG | Large, JPEG | PNG, TIFF | Reduced | Resized | Recolored | Artwork | Clip art | Screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.1% | 98% (1%) | 95% (2%) | 38% (4%) | 5% (5%) | 0% (1%) | 1% (2%) | 35% (26%) | 0% (9%) | 4% (18%) |
| 0.5% | 99% (1%) | 98% (2%) | 34% (2%) | 4% (4%) | 0% (1%) | 0% (1%) | 38% (26%) | 1% (11%) | 5% (18%) |
| 1% | 99% (0%) | 99% (0%) | 35% (4%) | 4% (2%) | 0% (1%) | 1% (1%) | 35% (25%) | 1% (11%) | 6% (18%) |
| 5% | 99% (91%) | 100% (98%) | 92% (90%) | 92% (92%) | 95% (95%) | 94% (94%) | 79% (79%) | 68% (72%) | 91% (90%) |
| 10% | 100% (100%) | 100% (100%) | 100% (100%) | 99% (99%) | 99% (99%) | 100% (100%) | 98% (98%) | 94% (95%) | 96% (98%) |
| 25% | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) |

**Plane 2, in order**

| Filled | Small, JPEG | Large, JPEG | PNG, TIFF | Reduced | Resized | Recolored | Artwork | Clip art | Screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0.1% | 98% (1%) | 98% (0%) | 38% (5%) | 2% (2%) | 0% (1%) | 0% (1%) | 39% (30%) | 0% (11%) | 2% (15%) |
| 0.5% | 99% (1%) | 100% (0%) | 54% (5%) | 56% (2%) | 81% (1%) | 84% (1%) | 49% (26%) | 1% (11%) | 4% (18%) |
| 1% | 96% (8%) | 100% (9%) | 91% (6%) | 92% (10%) | 94% (9%) | 96% (9%) | 75% (25%) | 14% (9%) | 45% (19%) |
| 5% | 98% (98%) | 100% (100%) | 100% (100%) | 100% (100%) | 98% (99%) | 99% (99%) | 91% (89%) | 28% (34%) | 75% (81%) |
| 10% | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 99% (100%) | 99% (99%) | 91% (91%) | 46% (50%) | 84% (82%) |
| 25% | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 85% (80%) | 85% (90%) |

**All planes,** over the six groups of photographs:

| Plane | 1%, scattered | 10%, scattered | 1%, in order | 10%, in order |
| --- | --- | --- | --- | --- |
| 0 | 43% (4%) | 99% (98%) | 89% (33%) | 99% (97%) |
| 1 | 42% (2%) | 100% (100%) | 97% (19%) | 100% (99%) |
| 2 | 40% (1%) | 100% (100%) | 95% (8%) | 100% (100%) |
| 3 | 40% (7%) | 100% (100%) | 96% (5%) | 99% (99%) |
| 4 | 37% (0%) | 100% (100%) | 92% (9%) | 100% (99%) |
| 5 | 44% (6%) | 100% (99%) | 88% (2%) | 99% (97%) |
| 6 | 41% (2%) | 63% (45%) | 45% (5%) | 48% (17%) |
| 7 | 42% (5%) | 65% (46%) | 53% (3%) | 62% (40%) |

**Only some channels hold data,** over the six groups of photographs:

| Channel, plane 0 | scattered, 10% | scattered, 25% | in order, 10% | in order, 25% | LSB matching, 1% |
| --- | --- | --- | --- | --- | --- |
| Red | 91% (86%) | 99% (98%) | 92% (92%) | 98% (98%) | 42% (2%) |
| Green | 92% (90%) | 97% (97%) | 98% (98%) | 98% (98%) | 42% (2%) |
| Blue | 89% (85%) | 99% (99%) | 90% (88%) | 97% (97%) | 41% (2%) |
| Red and green | 98% (97%) | 100% (100%) | 100% (94%) | 100% (97%) | not tested |

## What got worse

In the pictures without a false alarm in 1.3.0, version 1.4.0 finds hidden data in 9,074 more cases and misses it in 246 of the
26,130 that 1.3.0 found. Of these, 218 are in clip art and screenshots, above all LSB matching with 25% or more
and data in order. Over all cases of replaced bits, detection fell from 56.1% to 52.0% in clip art and from 67.4% to 66.0% in
screenshots. An affected picture shows mixed signals with the reason.

## What is not found

- **LSB matching** outside of unchanged pictures from JPEG files, or in more than about a quarter of the values.
- **Scattered payloads around 1%** outside of these pictures.
- **Planes 6 and 7** are read only by the color check. Changes there are often visible.
- **Small payloads in clip art and screenshots.** Data in order that fills 1% of plane 0 is found in 21% and 50%.
- **Compressed-domain methods**, such as data in JPEG coefficients. STEGOMINE reads PNG files.

## Weak groups

- **Artwork.** 21.7% false alarms. Smooth gradients, texture and paint strokes do not follow the model of the
  prediction. An alarm in artwork says little.
- **Strongly reduced photographs.** 3.1% false alarms, the same as in 1.3.0.
- **Generated images,** all of them noise: 4 of 40 raise a false alarm, against 7.

Not tested: payloads written by other programs, and enough photographs that were never compressed for a rate of their own.
Results for those may differ.

## Targets

They were set before the test images were measured.

| Target | Result | Met |
| --- | --- | --- |
| LSB matching in photographs from JPEG files, 1%: at least 95% | 97.5% scattered, 95.6% in order | Yes |
| The same with 0.1%: at least 90% | 98.1% scattered, 97.5% in order | Yes |
| The color check: at most 0.5% false alarms | 0.05% (2 of 4,122) | Yes |
| All tests together: at most 2% false alarms, and no group worse than in 1.3.0 | 1.2%, no group worse | Yes |
| 1% in order, planes 0 and 2: at least 80% in large and in reduced photographs | 100% and 100%, 81.2% and 92.5% | Yes |
| The analysis takes at most 10% longer | 3% to 8% longer when repeated, up to 34% for the first image | Partly |

Two results are close to their limit. Small photographs alone reach 93.8% for LSB matching with 1% in order. With 80 images, the
interval for 81.2% goes from 71% to 88%.

## Time and memory

| Photograph | First image, 1.3.0 | First image, 1.4.0 | Later images, 1.3.0 | Later images, 1.4.0 | Peak memory, 1.3.0 | Peak memory, 1.4.0 |
| --- | --- | --- | --- | --- | --- | --- |
| 0.08 megapixels | 0.10 s | 0.13 s (+34%) | 0.093 s | 0.095 s (+3%) | 133 MB | 133 MB |
| 1 megapixel | 0.21 s | 0.26 s (+25%) | 0.206 s | 0.224 s (+8%) | 141 MB | 157 MB |
| 8 megapixels | 0.63 s | 0.71 s (+13%) | 0.626 s | 0.670 s (+7%) | 260 MB | 291 MB |
| 24 megapixels | 1.74 s | 1.91 s (+9%) | 1.770 s | 1.874 s (+6%) | 507 MB | 507 MB |

The whole analysis on a Linux server with 4 processor cores. The first image after the start includes about 0.04 seconds to
build the table of colors. First images are the middle of seven runs in new processes, later ones the middle of nine
in one process. The memory is that of the whole process with the open image.

## Method

- **Images:** the 1,642 test images were collected for this version and measured once, after the rules were
  fixed in commit `5bef17e`. The rules were made with 846 other new images and the older tuning and validation
  images. The 1,412 test images of version 1.2.0 were used up and not measured again for this page.
- **No picture is in two sets.** Pictures that look like an older one, or like another new one, were removed
  by comparing the outlines and colors of small copies. Series of the same scene stay in one set, and
  so do all versions made from one picture. The images are not part of STEGOMINE. The list holds the
  address and the SHA-256 of each one.

| Group | Source | For the rules | Test |
| --- | --- | --- | --- |
| Small photographs from JPEG files | Open Images, up to 1,024 pixels wide or high | 500 | 1,000 |
| Large photographs from JPEG files | Camera files from two public test collections, wallpapers | 92 | 160 |
| Photographs from PNG and TIFF files | Kodak, McMaster, BSD100, Urban100 and Set14 collections, wallpapers | 86 | 175 |
| Artwork | Wallpapers, paintings and scenes from three games | 58 | 106 |
| Clip art | Open Clip Art Library | 50 | 100 |
| Screenshots | Manual of GIMP | 60 | 101 |

- **Resized and recolored photographs** are made from the small photographs. Their size, brightness, contrast,
  saturation and gamma follow from the SHA-256. **Reduced photographs** are the large ones, four times
  smaller. Large photographs are cut to 0.5 megapixels unless a table says otherwise.
- **Most PNG and TIFF photographs had some compression before.** The Kodak and McMaster pictures were scanned
  from film. Most of the others were JPEG files before they became PNG.
- **Cases:** 198 kinds of hidden data, written by STEGOMINE's own bit writer as random data without a header.
  LSB matching and payloads up to 10% in planes 0 and 2 use up to 80 images of each group, the other cases 20.
  All positions and data follow from the SHA-256 of the image, so two runs give the same rates.
- **Comparison:** 1.3.0 was measured with its own rules on the same images with the same hidden data.
- **Intervals:** brackets hold the 95% confidence interval by Wilson.

The tool calls the two sets `validation-2` and `test-2`. The results of the older sets are in
[Detection benchmark of version 1.2.0](benchmark-1.2.0.md).

## Repeat it

The benchmark downloads about 5 GB. A set needs one to two hours on 4 processor cores. Opening the image
packages needs Python 3.14 or, on Linux, `dpkg-deb`. On Windows, use `.venv\Scripts\python.exe`.

```bash
cd backend
.venv/bin/python -m tools.benchmark fetch /path/to/folder
.venv/bin/python -m tools.benchmark run /path/to/folder --set test-2 --per-case 20 --output results.jsonl.gz
.venv/bin/python -m tools.benchmark report results.jsonl.gz
```

To compare the speed, memory and results of two versions:

```bash
git worktree add ../stegomine-1.3.0 v1.3.0
cd backend
.venv/bin/python -m tools.compare_versions ../../stegomine-1.3.0/backend speed photo.png
.venv/bin/python -m tools.compare_versions ../../stegomine-1.3.0/backend equal /path/to/folder
```

The memory figures of `speed` need Linux.

If a rule changes, these test images are used up, and new ones are needed for a fair result.
