# Detection benchmark

How often the statistical tests of STEGOMINE 1.2.0 are right and wrong. Version 1.3.0 uses the same
tests with the same results, except that palette images get no result. The rules were fixed before
the test images were measured, and the test images were measured once.

**In short:** of 1,412 different unchanged pictures, 50 (3.5%) raised a false alarm, against 135
(9.6%) in 1.1.0. With 10% of one bit plane filled in all three channels, 91% to 99% of the altered images
were found in planes 0 to 4, whether the data was scattered or in order. Data in a single channel, small
photographs with little data and digital artwork are the weak points. LSB matching is not found.

## False alarms on unchanged images

| Images | Tested | Any test, 1.2.0 | Any test, 1.1.0 |
| --- | --- | --- | --- |
| Small photographs | 900 | 3.4% (2.4 to 4.8%) | 12.8% (10.8 to 15.1%) |
| Large photographs, cut to 0.5 MP | 385 | 2.6% (1.4 to 4.7%) | 5.2% (3.4 to 7.9%) |
| Large photographs, reduced four times | 385 | 3.9% (2.4 to 6.3%) | 1.0% (0.4 to 2.6%) |
| Large photographs, up to 2 MP | 385 | 2.6% (1.4 to 4.7%) | 5.7% (3.8 to 8.5%) |
| Large photographs, up to 8 MP | 385 | 1.8% (0.9 to 3.7%) | 4.7% (3.0 to 7.3%) |
| Artwork | 127 | 7.1% (3.8 to 12.9%) | 0.0% (0.0 to 2.9%) |
| **All of these together** | 2567 | 3.2% (2.6 to 3.9%) | 7.0% (6.1 to 8.0%) |
| Generated images | 40 | 17.5% (8.7 to 31.9%) | 17.5% (8.7 to 31.9%) |

Brackets hold the 95% confidence interval. The same large photographs appear at four sizes, so these
rows are not independent. The generated images are flat colors, ramps, noise, patterns and text, from
16 × 16 to 1600 × 900 pixels. They are left out of the total, because their share is arbitrary.

By test, for all images above except the generated ones:

| Test | Anomaly | Mixed signals | No result |
| --- | --- | --- | --- |
| Replaced bits by plane | 3.0% | 5.0% | 0.0% |
| Data stored in order | 0.1% | 0.0% | 0.0% |
| Chi-square | 0.0% | 27.1% | 0.1% |
| Sample pairs | 0.5% | 34.4% | 0.0% |

## Hidden data that was found

STEGOMINE's own bit writer hid random data without a header. Each figure is the share of images with an
anomaly in any test, over small, large and reduced photographs and artwork, 40 images per group and
case. False alarms are included, so a value near the false alarm rate means that nothing was found.
The percentages at the top are the filled share of the plane, in all three channels.

**Scattered data**

| Plane | 1% | 5% | 10% | 25% | 50% | 10%, in 1.1.0 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 1.2% | 81.2% | 95.6% | 99.4% | 100.0% | 70.6% |
| 1 | 5.6% | 86.9% | 98.8% | 99.4% | 100.0% | 6.9% |
| 2 | 6.9% | 85.0% | 98.8% | 99.4% | 100.0% | 5.0% |
| 3 | 5.0% | 90.0% | 98.8% | 100.0% | 100.0% | 3.1% |
| 4 | 7.5% | 84.4% | 99.4% | 100.0% | 100.0% | 6.9% |
| 5 | 8.8% | 82.5% | 95.0% | 100.0% | 100.0% | 7.5% |

**Data in order from the top left**

| Plane | 1% | 5% | 10% | 25% | 50% | 10%, in 1.1.0 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 17.5% | 90.6% | 93.1% | 98.1% | 98.8% | 67.5% |
| 1 | 8.8% | 95.0% | 98.1% | 100.0% | 99.4% | 3.8% |
| 2 | 5.6% | 97.5% | 97.5% | 100.0% | 100.0% | 5.6% |
| 3 | 5.0% | 97.5% | 99.4% | 100.0% | 100.0% | 7.5% |
| 4 | 6.2% | 97.5% | 97.5% | 100.0% | 100.0% | 3.8% |
| 5 | 7.5% | 83.8% | 91.9% | 95.0% | 100.0% | 3.8% |

**Data in order from a random start**

| Plane | 1% | 5% | 10% | 25% | 50% | 10%, in 1.1.0 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 24.4% | 87.5% | 91.2% | 98.8% | 100.0% | 38.8% |
| 1 | 24.4% | 93.8% | 96.9% | 99.4% | 99.4% | 5.6% |
| 2 | 15.0% | 92.5% | 98.1% | 98.8% | 100.0% | 3.8% |
| 3 | 10.0% | 96.9% | 98.8% | 97.5% | 100.0% | 6.9% |
| 4 | 5.6% | 95.6% | 94.4% | 99.4% | 98.8% | 3.8% |
| 5 | 5.6% | 84.4% | 89.4% | 94.4% | 96.2% | 7.5% |

**Scattered data by group.** 10% of the plane is filled. Brackets hold the result of 1.1.0.

| Plane | Small photographs | Large photographs | Reduced photographs | Artwork |
| --- | --- | --- | --- | --- |
| 0 | 87.5% (32.5%) | 100.0% (100.0%) | 97.5% (57.5%) | 97.5% (92.5%) |
| 1 | 95.0% (25.0%) | 100.0% (2.5%) | 100.0% (0.0%) | 100.0% (0.0%) |
| 2 | 95.0% (17.5%) | 100.0% (2.5%) | 100.0% (0.0%) | 100.0% (0.0%) |
| 3 | 97.5% (7.5%) | 100.0% (5.0%) | 100.0% (0.0%) | 97.5% (0.0%) |
| 4 | 97.5% (20.0%) | 100.0% (7.5%) | 100.0% (0.0%) | 100.0% (0.0%) |
| 5 | 87.5% (20.0%) | 97.5% (7.5%) | 100.0% (2.5%) | 95.0% (0.0%) |

The same with 5% filled:

| Plane | Small photographs | Large photographs | Reduced photographs | Artwork |
| --- | --- | --- | --- | --- |
| 0 | 52.5% | 95.0% | 85.0% | 92.5% |
| 1 | 62.5% | 92.5% | 97.5% | 95.0% |
| 2 | 70.0% | 90.0% | 92.5% | 87.5% |
| 3 | 80.0% | 97.5% | 90.0% | 92.5% |
| 4 | 67.5% | 87.5% | 92.5% | 90.0% |
| 5 | 70.0% | 95.0% | 75.0% | 90.0% |

**Only some channels hold data**

| Channel and plane | 10%, scattered | 25%, scattered | 10%, in order | 25%, in order | 10%, scattered, in 1.1.0 |
| --- | --- | --- | --- | --- | --- |
| Red, plane 0 | 78.8% | 92.5% | 88.8% | 95.0% | 7.5% |
| Red, plane 2 | 91.2% | 98.1% | 90.0% | 94.4% | 3.8% |
| Green, plane 0 | 81.2% | 97.5% | 90.0% | 93.8% | 7.5% |
| Green, plane 2 | 92.5% | 99.4% | 94.4% | 98.1% | 3.1% |
| Blue, plane 0 | 78.8% | 91.2% | 90.0% | 91.2% | 6.2% |
| Blue, plane 2 | 81.9% | 96.9% | 91.2% | 97.5% | 5.6% |
| Red and green, plane 0 | 92.5% | 98.8% | 96.2% | 99.4% | 13.1% |
| Red and green, plane 2 | 100.0% | 100.0% | 99.4% | 100.0% | 3.1% |

**Rows of data stored in order.** The second column counts the detections whose end is less than 5% of
the image height away from the true end.

| Plane | Rows found at 10% | End of the data within 5% of the height |
| --- | --- | --- |
| 0 | 91.2% | 99.3% |
| 1 | 98.1% | 99.4% |
| 2 | 96.2% | 100.0% |
| 3 | 99.4% | 100.0% |
| 4 | 96.9% | 100.0% |
| 5 | 91.2% | 99.3% |

## How exact the estimates are

The middle (median) difference between the estimated and the true share of replaced bits, in percentage
points, for scattered data in photographs:

| Plane | 10% filled | 25% filled | 50% filled | 100% filled |
| --- | --- | --- | --- | --- |
| 0 | 0.7 | 1.2 | 1.7 | 0.7 |
| 1 | 0.7 | 2.3 | 3.1 | 0.5 |
| 2 | 0.6 | 3.4 | 5.7 | 0.4 |
| 3 | 0.8 | 3.3 | 7.6 | 0.4 |
| 4 | 0.7 | 5.2 | 9.9 | 0.4 |
| 5 | 1.0 | 6.0 | 10.0 | 0.4 |

STEGOMINE's scattered placement is a regular pattern, so neighboring pixels are replaced together or
not at all. The correction expects independent pixels. This is why half-filled higher planes are the
least exact. With independently chosen pixels the difference was at most 1.4 points in a separate check
on tuning images.

## Precision and F1

Precision depends on how many images hold data at all, so it is shown for two assumptions. All cases on
this page count equally, including the many that cannot be found.

| Test | Found (recall) | False alarms | Precision, half hold data | F1 | Precision, 1% hold data | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| Any test, 1.2.0 | 82.6% | 3.6% | 95.8% | 88.7% | 18.7% | 30.5% |
| Replaced bits by plane | 36.9% | 3.4% | 91.6% | 52.6% | 9.9% | 15.6% |
| Data stored in order | 49.3% | 0.1% | 99.8% | 66.0% | 81.7% | 61.5% |
| Chi-square | 6.4% | 0.0% | 100.0% | 12.0% | 100.0% | 12.0% |
| Sample pairs | 14.5% | 0.2% | 98.5% | 25.2% | 39.6% | 21.2% |
| Any test, 1.1.0 | 21.2% | 7.7% | 73.2% | 32.8% | 2.7% | 4.8% |

A precision of 100% only means that no false alarm occurred among these images. It is not a promise.

## What is not found

- **LSB matching**, which adds or subtracts 1 instead of replacing a bit. A few images are
  noticed, too few to rely on:

| Share of values that carry data | 1.2.0 | 1.1.0 |
| --- | --- | --- |
| 50% | 11.9% | 12.5% |
| 100% | 11.9% | 9.4% |

- **Very small payloads.** Most payloads that fill about 1% of a plane stay unnoticed.
- **Planes 6 and 7.** No test reads them. Changes there are often visible.
- **Compressed-domain methods**, such as data in JPEG coefficients. STEGOMINE reads PNG files.

## Weak groups

- **Artwork.** 7.1% false alarms, against none of the same 127 images in 1.1.0. Smooth gradients, flat
  areas and repeated patterns do not follow the model of the prediction. The plan was to give these
  images no result. On the tuning images such a rule removed few false alarms and hid much of the data
  that is found now, so it was not used.
- **Strongly reduced photographs.** 3.9% false alarms, against 1.0% in 1.1.0.
- **Small photographs.** With 5% of plane 0 filled, only about half are found.
- **Pictures reduced to 256 colors,** such as palette PNG files. In a separate check on tuning and
  validation images, cut to 0.25 megapixels, 95 of 400 small and 19 of 132 large photographs raised a
  false alarm after the reduction, against 16 and 1 before it. Since 1.3.0 palette files get no result, but
  pictures that were reduced and then saved as RGB are not recognized.
- **Generated images,** above all noise and text: 7 of 40 raise a false alarm, as in 1.1.0.

Not tested: photographs that were never compressed, screenshots as a separate group, and payloads
written by other programs. Results for those may differ.

## Method

- **Images:** 3,423 public images in three separate sets. 1,375 were used to develop the
  rules (tuning), 636 to choose between them (validation) and 1,412 for the results on this page (test).
  No picture is in two sets. The images are not part of STEGOMINE. The list holds the address and the
  SHA-256 of each one.
- **Small photographs:** TensorFlow flower collection, about 0.08 megapixels, all JPEG.
- **Large photographs and artwork:** wallpapers from Ubuntu packages. Photographs were cut to their
  middle, or reduced four times, which removes most traces of JPEG compression.
- **Cases:** every image is measured unchanged. Each of the 162 kinds of hidden data uses
  40 images of each group. All positions and data follow from the SHA-256 of the image, so two runs
  give the same rates.
- **Comparison:** 1.1.0 was measured with its own rules on the same images with the same hidden data.

### Targets

They were set before the work began.

| Target | Result |
| --- | --- |
| At most 5% false alarms from all tests together | 3.2% |
| At most 7% in any group of photographs | 3.9% in the highest group |
| Plane 0, scattered, 10%: at least 80%, and no group worse than in 1.1.0 | 95.6%, no group worse |
| Planes 1 to 4, scattered, 10%: at least 80% | 98.8% or more in each plane |
| Small photographs: at least 90% with a result | 100% |
| Planes 0 to 4, in order, 10%: at least 80% found as data in order | 91.2% or more in each plane |
| The end of this data within 5% of the image height: at least 75% | 99.3% or more in each plane |
| Median error of the estimates at most 3 points, on validation photographs | 2.2 points |

Artwork is not a group of photographs. Its rate of 7.1% would miss the second target.

### Time and memory

| Image | Analysis, 1.2.0 | Analysis, 1.1.0 |
| --- | --- | --- |
| 1 megapixel | 0.24 s | 0.05 s |
| 12 megapixels | 2.3 s | 0.75 s |
| 24 megapixels | 5.8 s | 1.6 s |

Middle of several runs on a Linux server with 4 processor cores. Single runs at 24 megapixels took
4.2 to 6.2 seconds. The limit was 5 seconds more than in 1.1.0. The memory peak at 24 megapixels is
216 MB in both versions.

Version 1.3.0 measures the three color channels at the same time from 3 megapixels up. In smaller images
threads would take longer, so the channels follow one another. The whole analysis of a photograph, which in
1.3.0 also includes the checks of the file, the search for readable data and the transparency:

| Photograph | 1.2.0 | 1.3.0 | Change | Peak memory, 1.2.0 | Peak memory, 1.3.0 |
| --- | --- | --- | --- | --- | --- |
| 1 megapixel | 0.31 s | 0.34 s | +9% | 141 MB | 141 MB |
| 4 megapixels | 0.95 s | 0.73 s | -23% | 179 MB | 231 MB |
| 8 megapixels | 1.74 s | 1.08 s | -38% | 238 MB | 256 MB |
| 24 megapixels | 6.88 s | 3.75 s | -46% | 463 MB | 463 MB |

Each figure is the middle of seven runs, both versions in turn on the same Linux server with 4 processor
cores, each run in a new process. The memory is that of the whole process with the open image. The target of
35% less time is met from 8 megapixels up and missed below. Computers with fewer cores gain less.

**The results are the same.** Both versions measured every benchmark image, cut to half a megapixel, and 69
of them in full. No figure and no verdict differed in 3,492 measurements, so the rates on this page also hold
for the pixel tests of 1.3.0. The one difference is intended: palette images now get no result.

## New images for version 1.4.0

The 1,412 test images above are used up. Version 1.4.0 therefore has 2,488 new ones in two sets. Rules
are made with the validation set and the older tuning and validation images. The test set stays unmeasured until the
rules are fixed.

| Group | Source | Validation | Test |
| --- | --- | --- | --- |
| Small photographs from JPEG files | Open Images, up to 1,024 pixels wide or high | 500 | 1,000 |
| Large photographs from JPEG files | Camera files from two public test collections, wallpapers | 92 | 160 |
| Photographs from PNG and TIFF files | Kodak, McMaster, BSD100, Urban100 and Set14 collections, wallpapers | 86 | 175 |
| Artwork | Wallpapers, paintings and scenes from three games | 58 | 106 |
| Clip art | Open Clip Art Library | 50 | 100 |
| Screenshots | Manual of GIMP | 60 | 101 |

- **Resized and recolored photographs** are made from the small photographs. Their size, brightness, contrast,
  saturation and gamma follow from the SHA-256. They are measured as groups of their own.
- **No picture is in two sets.** Pictures that look like an older one, or like another new one, were removed
  by comparing the outlines and colors of small copies. Series of the same scene stay in one set.
- **PNG and TIFF photographs were not all free of compression.** The Kodak and McMaster pictures were
  scanned from film. Most of the others were JPEG files before they became PNG.
- **Cases:** 198 kinds of hidden data. New are 0.1% and 0.5% of planes 0 and 2, planes 6 and 7, and LSB matching
  from 0.1% to 100%, scattered, in order and in one channel. LSB matching and payloads up to 10% in
  planes 0 and 2 use four times as many images as the other cases.

The tool calls these sets `validation-2` and `test-2`.

## Repeat it

The benchmark downloads about 5 GB and needs up to an hour per set on 4 processor cores. Opening the image
packages needs Python 3.14 or, on Linux, `dpkg-deb`. On Windows, use `.venv\Scripts\python.exe`.

```bash
cd backend
.venv/bin/python -m tools.benchmark fetch /path/to/folder
.venv/bin/python -m tools.benchmark run /path/to/folder --set test --output results.jsonl.gz
.venv/bin/python -m tools.benchmark report results.jsonl.gz
```

To compare the speed, memory and results of two versions:

```bash
git worktree add ../stegomine-1.2.0 v1.2.0
cd backend
.venv/bin/python -m tools.compare_versions ../../stegomine-1.2.0/backend speed photo.png
.venv/bin/python -m tools.compare_versions ../../stegomine-1.2.0/backend equal /path/to/folder
```

The memory figures of `speed` need Linux.

If a rule changes, these test images are used up, and new ones are needed for a fair result.
