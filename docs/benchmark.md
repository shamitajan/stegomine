# Detection benchmark

How often STEGOMINE 1.5.0 finds hidden text and other hidden data, and how often it is wrong, compared with 1.4.0. The
rules were fixed before the test pictures and texts were measured, and each version measured them once.

**In short:**

- **Text and JSON** in a common layout, from the first pixel: with 40 characters, 1.5.0 finds 98% to 100% of
  every tested kind. Version 1.4.0 found 7% of excerpts from JSON files and 8% of JSON messages. Over all kinds and lengths,
  recall rose from 67.3% to 98.1%.
- **False finds of text** did not rise: 1 of 8,124 unchanged pictures, against 3 with 1.4.0.
- **The statistical tests** did not change. On these pictures 0.8% of 5,370 unchanged images raise a false alarm (1.2% on
  the pictures of 1.4.0). Screenshots are worst with 7.1%, then artwork with 4.1%.
- **Later work:** the next version also finds text at other positions, see
  [Text at any position](benchmark-1.6.0-text.md), and data that is stored more than once, see
  [Repeated data](benchmark-1.6.0-repeats.md). It also raises fewer false alarms, see
  [Fewer false alarms](benchmark-1.6.0-alarms.md). This page describes 1.5.0.
- **Not found, as before:** text at a random position, scattered text, and compressed or encrypted data without a known
  file type.
- **The price:** of the texts that 1.4.0 found, 60 are missed now, mostly with 12 characters. 21,172 are newly found. The
  analysis takes about as long as before.

These results hold for the tested kinds of text, layouts and pictures. They say nothing about other methods.

A newer measurement of 1.5.0, with pixel art, palette images and 16-bit color, and with separate classes of hidden data, is in
[Baseline of 1.5.0 for the work on 1.6.0](benchmark-1.6.0-baseline.md).

## Hidden text

### Text reported in unchanged pictures

| Pictures | 1.5.0 | 1.4.0 |
| --- | --- | --- |
| small photographs | 0.0% (0.0% to 0.3%), 0 of 1,350 | 0.0% (0.0% to 0.3%), 0 of 1,350 |
| large photographs | 0.0% (0.0% to 2.4%), 0 of 153 | 0.0% (0.0% to 2.4%), 0 of 153 |
| reduced photographs | 0.0% (0.0% to 2.4%), 0 of 153 | 0.0% (0.0% to 2.4%), 0 of 153 |
| artwork | 0.0% (0.0% to 2.0%), 0 of 193 | 0.0% (0.0% to 2.0%), 0 of 193 |
| lossless photographs | 0.0% (0.0% to 2.3%), 0 of 164 | 0.0% (0.0% to 2.3%), 0 of 164 |
| resized photographs | 0.0% (0.0% to 0.3%), 0 of 1,350 | 0.1% (0.0% to 0.4%), 1 of 1,350 |
| recolored photographs | 0.0% (0.0% to 0.3%), 0 of 1,350 | 0.0% (0.0% to 0.3%), 0 of 1,350 |
| clip art | 0.0% (0.0% to 2.7%), 0 of 141 | 0.0% (0.0% to 2.7%), 0 of 141 |
| screenshots | 0.0% (0.0% to 1.8%), 0 of 210 | 0.0% (0.0% to 1.8%), 0 of 210 |
| small PNG files | 0.0% (0.0% to 0.2%), 1 of 3,060 | 0.1% (0.0% to 0.2%), 2 of 3,060 |
| all | 0.0% (0.0% to 0.1%), 1 of 8,124 | 0.0% (0.0% to 0.1%), 3 of 8,124 |

Brackets hold the 95% confidence interval. The one false find of 1.5.0 is a small icon, and 1.4.0 reported the same one.

### By kind and length

Texts from real files, hidden in the lowest bit of red, green and blue, row by row from the first pixel, with random data
behind them. The figures are the share found by 1.5.0, and in brackets by 1.4.0. Each is based on 200 pictures.

| Text | 12 | 24 | 40 | 80 | 200 | 1,000 |
| --- | --- | --- | --- | --- | --- | --- |
| prose | 99% (95%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) |
| short messages | 92% (96%) | 98% (100%) | 100% (99%) | 100% (100%) | 100% (100%) | 100% (100%) |
| Python | 92% (76%) | 100% (80%) | 100% (82%) | 100% (83%) | 100% (81%) | 100% (80%) |
| JavaScript | 94% (68%) | 100% (75%) | 100% (72%) | 100% (72%) | 100% (68%) | 100% (73%) |
| C | 94% (78%) | 100% (81%) | 100% (84%) | 100% (90%) | 100% (92%) | 100% (92%) |
| Go | 96% (76%) | 100% (79%) | 100% (74%) | 100% (69%) | 100% (70%) | 100% (70%) |
| HTML | 89% (74%) | 100% (74%) | 100% (60%) | 100% (62%) | 100% (55%) | 100% (56%) |
| JSON files | 70% (25%) | 98% (7%) | 98% (7%) | 99% (10%) | 98% (23%) | 99% (30%) |
| JSON messages | 100% (0%) | 100% (0%) | 100% (8%) | 100% (6%) | 100% (4%) | 96% (1%) |
| YAML | 94% (91%) | 100% (80%) | 100% (88%) | 100% (90%) | 100% (92%) | 100% (82%) |
| CSV | 88% (68%) | 96% (70%) | 99% (69%) | 100% (62%) | 100% (54%) | 100% (56%) |
| XML | 78% (72%) | 98% (65%) | 98% (53%) | 99% (60%) | 100% (68%) | 100% (84%) |
| UTF-8 | 91% (0%) | 100% (2%) | 100% (2%) | 100% (4%) | 100% (4%) | 100% (4%) |
| Base64 | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) |
| hexadecimal | 84% (84%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) | 100% (100%) |
| compressed bytes | 0% (0%) | 0% (0%) | 0% (0%) | 0% (0%) | 0% (0%) | 0% (0%) |
| random bytes | 0% (0%) | 0% (0%) | 0% (0%) | 0% (0%) | 0% (0%) | 0% (0%) |

- **JSON files** are excerpts from the middle of files. **JSON messages** are short, complete objects without spaces.
- **Compressed and random bytes** are here to show that nothing is reported. Random bytes stand for encrypted data.

### By layout, 40 characters

| Pattern | prose | Python | JSON files | JSON messages |
| --- | --- | --- | --- | --- |
| RGB, plane 0 | 100% (100%) | 100% (82%) | 98% (7%) | 100% (8%) |
| lowest bit first | 100% (100%) | 100% (84%) | 98% (8%) | 100% (8%) |
| BGR | 100% (100%) | 100% (84%) | 98% (8%) | 100% (8%) |
| red only | 100% (100%) | 100% (84%) | 98% (8%) | 100% (8%) |
| columns | 100% (100%) | 100% (83%) | 98% (8%) | 100% (8%) |
| plane 1 | 100% (100%) | 100% (84%) | 98% (8%) | 100% (8%) |
| plane 2 | 100% (0%) | 100% (0%) | 98% (0%) | 100% (0%) |
| plane 3 | 100% (0%) | 100% (0%) | 98% (0%) | 100% (0%) |
| plane 5 | 100% (0%) | 100% (0%) | 98% (0%) | 100% (0%) |
| planes 1 and 0 | 100% (100%) | 100% (84%) | 98% (8%) | 100% (8%) |
| size in 4 bytes | 100% (100%) | 100% (84%) | 100% (8%) | 100% (8%) |
| random position | 0% (0%) | 0% (0%) | 0% (0%) | 0% (0%) |
| scattered | 0% (0%) | 0% (0%) | 0% (0%) | 0% (0%) |

With 24 characters, 1.5.0 finds 98% to 100% in the first eleven layouts, and nothing in the last two. Version 1.4.0 searched
planes 2 to 7 for complete files and known file types only.

### Precision, recall and F1

Recall is the share of hidden texts that are found, over the lengths from 12 to 1,000 characters. False negatives are the
rest. False positives are unchanged pictures in which text is reported. Precision and F1 depend on how many pictures hold
data, so both are given for half of them and for 1 of 100.

By picture:

| Pictures | Version | Recall | False negatives | False positives | Precision, half hold data | F1 | Precision, 1% hold data | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| small photographs | 1.5.0 | 97.6% | 2.4% | 0.00% | 100.0% | 98.8% | 100.0% | 98.8% |
|  | 1.4.0 | 65.5% | 34.5% | 0.00% | 100.0% | 79.1% | 100.0% | 79.1% |
| large photographs | 1.5.0 | 98.2% | 1.8% | 0.00% | 100.0% | 99.1% | 100.0% | 99.1% |
|  | 1.4.0 | 66.5% | 33.5% | 0.00% | 100.0% | 79.9% | 100.0% | 79.9% |
| reduced photographs | 1.5.0 | 98.3% | 1.7% | 0.00% | 100.0% | 99.2% | 100.0% | 99.2% |
|  | 1.4.0 | 68.3% | 31.7% | 0.00% | 100.0% | 81.2% | 100.0% | 81.2% |
| artwork | 1.5.0 | 98.2% | 1.8% | 0.00% | 100.0% | 99.1% | 100.0% | 99.1% |
|  | 1.4.0 | 68.3% | 31.7% | 0.00% | 100.0% | 81.2% | 100.0% | 81.2% |
| lossless photographs | 1.5.0 | 98.0% | 2.0% | 0.00% | 100.0% | 99.0% | 100.0% | 99.0% |
|  | 1.4.0 | 67.8% | 32.2% | 0.00% | 100.0% | 80.8% | 100.0% | 80.8% |
| resized photographs | 1.5.0 | 98.2% | 1.8% | 0.00% | 100.0% | 99.1% | 100.0% | 99.1% |
|  | 1.4.0 | 67.9% | 32.1% | 0.07% | 99.9% | 80.9% | 90.3% | 77.5% |
| recolored photographs | 1.5.0 | 98.4% | 1.6% | 0.00% | 100.0% | 99.2% | 100.0% | 99.2% |
|  | 1.4.0 | 67.2% | 32.8% | 0.00% | 100.0% | 80.4% | 100.0% | 80.4% |
| clip art | 1.5.0 | 98.5% | 1.5% | 0.00% | 100.0% | 99.3% | 100.0% | 99.3% |
|  | 1.4.0 | 66.7% | 33.3% | 0.00% | 100.0% | 80.0% | 100.0% | 80.0% |
| screenshots | 1.5.0 | 97.8% | 2.2% | 0.00% | 100.0% | 98.9% | 100.0% | 98.9% |
|  | 1.4.0 | 68.1% | 31.9% | 0.00% | 100.0% | 81.0% | 100.0% | 81.0% |
| all | 1.5.0 | 98.1% | 1.9% | 0.01% | 100.0% | 99.1% | 98.8% | 98.5% |
|  | 1.4.0 | 67.3% | 32.7% | 0.04% | 99.9% | 80.5% | 94.9% | 78.8% |

By kind of text, with the false positives of all pictures:

| Text | Version | Recall | False negatives | False positives | Precision, half hold data | F1 | Precision, 1% hold data | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| prose | 1.5.0 | 99.8% | 0.2% | 0.01% | 100.0% | 99.9% | 98.8% | 99.3% |
|  | 1.4.0 | 99.2% | 0.8% | 0.04% | 100.0% | 99.6% | 96.4% | 97.8% |
| short messages | 1.5.0 | 98.4% | 1.6% | 0.01% | 100.0% | 99.2% | 98.8% | 98.6% |
|  | 1.4.0 | 99.1% | 0.9% | 0.04% | 100.0% | 99.5% | 96.4% | 97.7% |
| Python | 1.5.0 | 98.4% | 1.6% | 0.01% | 100.0% | 99.2% | 98.8% | 98.6% |
|  | 1.4.0 | 80.3% | 19.7% | 0.04% | 100.0% | 89.1% | 95.6% | 87.3% |
| JavaScript | 1.5.0 | 98.8% | 1.2% | 0.01% | 100.0% | 99.4% | 98.8% | 98.8% |
|  | 1.4.0 | 71.5% | 28.5% | 0.04% | 99.9% | 83.4% | 95.1% | 81.6% |
| C | 1.5.0 | 98.9% | 1.1% | 0.01% | 100.0% | 99.4% | 98.8% | 98.8% |
|  | 1.4.0 | 86.2% | 13.8% | 0.04% | 100.0% | 92.6% | 95.9% | 90.8% |
| Go | 1.5.0 | 99.4% | 0.6% | 0.01% | 100.0% | 99.7% | 98.8% | 99.1% |
|  | 1.4.0 | 73.3% | 26.7% | 0.04% | 99.9% | 84.6% | 95.3% | 82.9% |
| HTML | 1.5.0 | 98.2% | 1.8% | 0.01% | 100.0% | 99.1% | 98.8% | 98.5% |
|  | 1.4.0 | 63.4% | 36.6% | 0.04% | 99.9% | 77.6% | 94.5% | 75.9% |
| JSON files | 1.5.0 | 93.8% | 6.2% | 0.01% | 100.0% | 96.8% | 98.7% | 96.2% |
|  | 1.4.0 | 16.9% | 83.1% | 0.04% | 99.8% | 28.9% | 82.2% | 28.1% |
| JSON messages | 1.5.0 | 99.3% | 0.7% | 0.01% | 100.0% | 99.7% | 98.8% | 99.1% |
|  | 1.4.0 | 3.2% | 96.8% | 0.04% | 98.9% | 6.3% | 47.1% | 6.1% |
| YAML | 1.5.0 | 98.9% | 1.1% | 0.01% | 100.0% | 99.4% | 98.8% | 98.8% |
|  | 1.4.0 | 87.2% | 12.7% | 0.04% | 100.0% | 93.2% | 96.0% | 91.4% |
| CSV | 1.5.0 | 97.1% | 2.9% | 0.01% | 100.0% | 98.5% | 98.8% | 97.9% |
|  | 1.4.0 | 62.9% | 37.1% | 0.04% | 99.9% | 77.2% | 94.5% | 75.5% |
| XML | 1.5.0 | 95.3% | 4.7% | 0.01% | 100.0% | 97.6% | 98.7% | 97.0% |
|  | 1.4.0 | 67.2% | 32.8% | 0.04% | 99.9% | 80.3% | 94.8% | 78.6% |
| UTF-8 | 1.5.0 | 98.5% | 1.5% | 0.01% | 100.0% | 99.2% | 98.8% | 98.6% |
|  | 1.4.0 | 2.4% | 97.6% | 0.04% | 98.5% | 4.7% | 39.8% | 4.6% |
| Base64 | 1.5.0 | 100.0% | 0.0% | 0.01% | 100.0% | 100.0% | 98.8% | 99.4% |
|  | 1.4.0 | 99.9% | 0.1% | 0.04% | 100.0% | 99.9% | 96.5% | 98.2% |
| hexadecimal | 1.5.0 | 97.2% | 2.7% | 0.01% | 100.0% | 98.6% | 98.8% | 98.0% |
|  | 1.4.0 | 97.3% | 2.7% | 0.04% | 100.0% | 98.6% | 96.4% | 96.9% |

A precision of 100% only means that no false find occurred among these pictures. It is not a promise.

### What got worse

Version 1.5.0 finds 21,172 texts more and misses 60 that 1.4.0 found. Of these, 51 have 12 characters, 8 have 24 and
1 has 40. The largest group is XML with 19, then short messages with 14 and CSV with 12. During development, long runs of letters without
words, such as DNA and protein sequences, were missed more often too.

## Statistical tests

These tests judge whether the pixel values look changed. They do not read the data. Their rules are those of 1.4.0, and
both versions gave the same result in all 36,550 measurements, so the figures below hold for both.

### False alarms on unchanged images

| Pictures | 1.5.0 | 1.4.0 |
| --- | --- | --- |
| small photographs | 0.0% (0.0% to 0.3%), 0 of 1,350 | 0.0% (0.0% to 0.3%), 0 of 1,350 |
| large photographs | 0.0% (0.0% to 2.4%), 0 of 153 | 0.0% (0.0% to 2.4%), 0 of 153 |
| reduced photographs | 2.0% (0.7% to 5.6%), 3 of 153 | 2.0% (0.7% to 5.6%), 3 of 153 |
| artwork | 4.1% (2.1% to 8.0%), 8 of 193 | 4.1% (2.1% to 8.0%), 8 of 193 |
| lossless photographs | 0.0% (0.0% to 2.3%), 0 of 164 | 0.0% (0.0% to 2.3%), 0 of 164 |
| resized photographs | 0.2% (0.1% to 0.7%), 3 of 1,350 | 0.2% (0.1% to 0.7%), 3 of 1,350 |
| recolored photographs | 1.0% (0.6% to 1.6%), 13 of 1,350 | 1.0% (0.6% to 1.6%), 13 of 1,350 |
| clip art | 2.1% (0.7% to 6.1%), 3 of 141 | 2.1% (0.7% to 6.1%), 3 of 141 |
| screenshots | 7.1% (4.4% to 11.4%), 15 of 210 | 7.1% (4.4% to 11.4%), 15 of 210 |
| generated | 10.0% (4.0% to 23.1%), 4 of 40 | 10.0% (4.0% to 23.1%), 4 of 40 |
| large photographs, 8 MP | 0.0% (0.0% to 2.4%), 0 of 153 | 0.0% (0.0% to 2.4%), 0 of 153 |
| large photographs, 2 MP | 0.0% (0.0% to 2.4%), 0 of 153 | 0.0% (0.0% to 2.4%), 0 of 153 |
| small PNG files | 1.0% (0.7% to 1.4%), 30 of 3,060 | 1.0% (0.7% to 1.4%), 30 of 3,060 |
| **all without small files and generated** | 0.8% (0.6% to 1.1%), 45 of 5,370 | 0.8% (0.6% to 1.1%), 45 of 5,370 |

By test, over all of these except small PNG files and generated images:

| Test | Anomaly | Mixed | No result |
| --- | --- | --- | --- |
| Replaced bits by plane | 0.4% | 6.5% | 0.6% |
| Data stored in order | 0.4% | 0.7% | 0.6% |
| Chi-square | 0.0% | 21.8% | 0.6% |
| Sample pairs | 0.1% | 17.9% | 0.0% |
| Colors that JPEG cannot produce | 0.0% | 11.3% | 51.8% |

The 5,370 images were made from 2,211 pictures, of which 45 (2.0%) raised an alarm in one of their versions. Two tests agreed in
only 5 unchanged images. No alarm, but mixed signals in at least one test, was the result for 47.0% of the unchanged images.
Version 1.5.0 now says so in its summary, where 1.4.0 said "Nothing unusual found".

The table counts the same photographs in several rows, so its rows are not independent. Small PNG files and generated images
are left out of the total, because their share is arbitrary.

### Precision, recall and F1

A picture counts as found when any test raises an alarm. All cases count equally, including many that cannot be found,
such as 0.1% in a resized photograph. "All" gives each kind of picture the same weight.

**Replaced bits**

| Pictures | Version | Recall | False negatives | False positives | Precision, half hold data | F1 | Precision, 1% hold data | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| small photographs | 1.5.0 | 99.1% | 0.9% | 0.0% | 100.0% | 99.6% | 100.0% | 99.6% |
|  | 1.4.0 | 99.1% | 0.9% | 0.0% | 100.0% | 99.6% | 100.0% | 99.6% |
| large photographs | 1.5.0 | 99.6% | 0.4% | 0.0% | 100.0% | 99.8% | 100.0% | 99.8% |
|  | 1.4.0 | 99.6% | 0.4% | 0.0% | 100.0% | 99.8% | 100.0% | 99.8% |
| reduced photographs | 1.5.0 | 68.5% | 31.5% | 2.0% | 97.2% | 80.4% | 26.1% | 37.8% |
|  | 1.4.0 | 68.5% | 31.5% | 2.0% | 97.2% | 80.4% | 26.1% | 37.8% |
| artwork | 1.5.0 | 65.3% | 34.7% | 4.1% | 94.0% | 77.1% | 13.7% | 22.7% |
|  | 1.4.0 | 65.3% | 34.7% | 4.1% | 94.0% | 77.1% | 13.7% | 22.7% |
| lossless photographs | 1.5.0 | 95.9% | 4.1% | 0.0% | 100.0% | 97.9% | 100.0% | 97.9% |
|  | 1.4.0 | 95.9% | 4.1% | 0.0% | 100.0% | 97.9% | 100.0% | 97.9% |
| resized photographs | 1.5.0 | 76.4% | 23.6% | 0.2% | 99.7% | 86.5% | 77.6% | 77.0% |
|  | 1.4.0 | 76.4% | 23.6% | 0.2% | 99.7% | 86.5% | 77.6% | 77.0% |
| recolored photographs | 1.5.0 | 74.2% | 25.8% | 1.0% | 98.7% | 84.7% | 43.8% | 55.0% |
|  | 1.4.0 | 74.2% | 25.8% | 1.0% | 98.7% | 84.7% | 43.8% | 55.0% |
| clip art | 1.5.0 | 42.5% | 57.5% | 2.1% | 95.2% | 58.8% | 16.8% | 24.1% |
|  | 1.4.0 | 42.5% | 57.5% | 2.1% | 95.2% | 58.8% | 16.8% | 24.1% |
| screenshots | 1.5.0 | 64.5% | 35.5% | 7.1% | 90.0% | 75.2% | 8.4% | 14.8% |
|  | 1.4.0 | 64.5% | 35.5% | 7.1% | 90.0% | 75.2% | 8.4% | 14.8% |
| all | 1.5.0 | 76.2% | 23.8% | 0.9% | 98.8% | 86.1% | 46.4% | 57.7% |
|  | 1.4.0 | 76.2% | 23.8% | 0.9% | 98.8% | 86.1% | 46.4% | 57.7% |

**LSB matching,** which adds or subtracts 1 instead of replacing a bit:

| Pictures | Version | Recall | False negatives | False positives | Precision, half hold data | F1 | Precision, 1% hold data | F1, 1% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| small photographs | 1.5.0 | 87.9% | 12.1% | 0.0% | 100.0% | 93.6% | 100.0% | 93.6% |
|  | 1.4.0 | 87.9% | 12.1% | 0.0% | 100.0% | 93.6% | 100.0% | 93.6% |
| large photographs | 1.5.0 | 87.9% | 12.1% | 0.0% | 100.0% | 93.6% | 100.0% | 93.6% |
|  | 1.4.0 | 87.9% | 12.1% | 0.0% | 100.0% | 93.6% | 100.0% | 93.6% |
| reduced photographs | 1.5.0 | 1.2% | 98.8% | 2.0% | 38.9% | 2.4% | 0.6% | 0.8% |
|  | 1.4.0 | 1.2% | 98.8% | 2.0% | 38.9% | 2.4% | 0.6% | 0.8% |
| artwork | 1.5.0 | 16.7% | 83.3% | 4.1% | 80.1% | 27.6% | 3.9% | 6.3% |
|  | 1.4.0 | 16.7% | 83.3% | 4.1% | 80.1% | 27.6% | 3.9% | 6.3% |
| lossless photographs | 1.5.0 | 84.0% | 16.0% | 0.0% | 100.0% | 91.3% | 100.0% | 91.3% |
|  | 1.4.0 | 84.0% | 16.0% | 0.0% | 100.0% | 91.3% | 100.0% | 91.3% |
| resized photographs | 1.5.0 | 0.6% | 99.4% | 0.2% | 71.4% | 1.1% | 2.5% | 0.9% |
|  | 1.4.0 | 0.6% | 99.4% | 0.2% | 71.4% | 1.1% | 2.5% | 0.9% |
| recolored photographs | 1.5.0 | 0.4% | 99.6% | 1.0% | 30.2% | 0.8% | 0.4% | 0.4% |
|  | 1.4.0 | 0.4% | 99.6% | 1.0% | 30.2% | 0.8% | 0.4% | 0.4% |
| clip art | 1.5.0 | 11.9% | 88.1% | 2.1% | 84.9% | 20.9% | 5.4% | 7.4% |
|  | 1.4.0 | 11.9% | 88.1% | 2.1% | 84.9% | 20.9% | 5.4% | 7.4% |
| screenshots | 1.5.0 | 15.0% | 85.0% | 7.1% | 67.7% | 24.6% | 2.1% | 3.6% |
|  | 1.4.0 | 15.0% | 85.0% | 7.1% | 67.7% | 24.6% | 2.1% | 3.6% |
| all | 1.5.0 | 34.0% | 66.0% | 0.9% | 97.5% | 50.4% | 27.9% | 30.6% |
|  | 1.4.0 | 34.0% | 66.0% | 0.9% | 97.5% | 50.4% | 27.9% | 30.6% |

Where recall is close to the false positives, nothing was found. This is the case for LSB matching in reduced, resized and
recolored photographs. If only 1 of 100 images holds data, most alarms are false in artwork and screenshots.

### By amount

Share of images with an alarm in any test. Each figure is based on 10 to 40 images, so differences
of 10 points mean little.

| Hidden data | small photographs | large photographs | reduced photographs | artwork | lossless photographs | resized photographs | recolored photographs | clip art | screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| RGB plane 0, scattered, 0.1% | 95% | 98% | 8% | 0% | 95% | 0% | 0% | 5% | 8% |
| RGB plane 0, scattered, 0.5% | 100% | 100% | 8% | 2% | 98% | 0% | 0% | 5% | 10% |
| RGB plane 0, scattered, 1% | 100% | 100% | 0% | 28% | 68% | 0% | 0% | 2% | 15% |
| RGB plane 0, scattered, 5% | 100% | 100% | 48% | 45% | 88% | 98% | 88% | 42% | 82% |
| RGB plane 0, scattered, 10% | 100% | 100% | 92% | 60% | 100% | 98% | 100% | 70% | 92% |
| RGB plane 0, scattered, 25% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| RGB plane 0, scattered, 50% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| RGB plane 0, scattered, 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| RGB plane 0, in order, 0.1% | 100% | 100% | 8% | 5% | 100% | 0% | 0% | 2% | 12% |
| RGB plane 0, in order, 0.5% | 98% | 100% | 10% | 12% | 98% | 38% | 0% | 0% | 20% |
| RGB plane 0, in order, 1% | 95% | 100% | 38% | 18% | 100% | 95% | 92% | 0% | 55% |
| RGB plane 0, in order, 5% | 98% | 100% | 92% | 45% | 100% | 95% | 100% | 15% | 82% |
| RGB plane 0, in order, 10% | 98% | 100% | 92% | 62% | 100% | 98% | 100% | 28% | 88% |
| RGB plane 0, in order, 25% | 90% | 100% | 100% | 100% | 100% | 100% | 100% | 70% | 100% |
| RGB plane 0, in order, 50% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| RGB plane 2, scattered, 0.1% | 92% | 90% | 0% | 5% | 68% | 0% | 0% | 0% | 12% |
| RGB plane 2, scattered, 0.5% | 98% | 100% | 0% | 5% | 65% | 0% | 2% | 0% | 18% |
| RGB plane 2, scattered, 1% | 100% | 100% | 0% | 2% | 98% | 0% | 0% | 5% | 12% |
| RGB plane 2, scattered, 5% | 100% | 98% | 85% | 68% | 100% | 95% | 90% | 60% | 85% |
| RGB plane 2, scattered, 10% | 100% | 100% | 98% | 98% | 100% | 100% | 100% | 78% | 92% |
| RGB plane 2, scattered, 25% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 70% | 100% |
| RGB plane 2, scattered, 50% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| RGB plane 2, scattered, 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 100% |
| RGB plane 2, in order, 0.1% | 95% | 100% | 0% | 12% | 70% | 0% | 2% | 0% | 15% |
| RGB plane 2, in order, 0.5% | 100% | 100% | 2% | 40% | 78% | 18% | 2% | 0% | 12% |
| RGB plane 2, in order, 1% | 100% | 100% | 57% | 28% | 100% | 100% | 98% | 5% | 60% |
| RGB plane 2, in order, 5% | 100% | 100% | 95% | 68% | 100% | 100% | 98% | 18% | 80% |
| RGB plane 2, in order, 10% | 100% | 100% | 95% | 80% | 100% | 100% | 98% | 28% | 80% |
| RGB plane 2, in order, 25% | 100% | 100% | 90% | 100% | 100% | 100% | 100% | 60% | 100% |
| RGB plane 2, in order, 50% | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 70% | 100% |
| RGB plane 0, LSB matching, 1% | 100% | 100% | 0% | 48% | 70% | 0% | 0% | 2% | 2% |
| RGB plane 0, LSB matching, 10% | 98% | 100% | 0% | 18% | 100% | 2% | 0% | 2% | 8% |
| RGB plane 0, LSB matching, 25% | 98% | 100% | 0% | 15% | 100% | 2% | 2% | 40% | 18% |
| RGB plane 0, LSB matching, 50% | 0% | 2% | 5% | 18% | 10% | 0% | 0% | 38% | 20% |
| RGB plane 0, LSB matching, in order, 1% | 100% | 98% | 0% | 5% | 100% | 0% | 0% | 0% | 8% |
| RGB plane 0, LSB matching, in order, 10% | 100% | 95% | 0% | 5% | 98% | 0% | 0% | 5% | 12% |
| RGB plane 0, LSB matching, in order, 25% | 98% | 92% | 0% | 5% | 98% | 0% | 0% | 12% | 42% |
| RGB plane 0, LSB matching, in order, 50% | 90% | 92% | 0% | 5% | 100% | 0% | 2% | 25% | 42% |

The [benchmark of version 1.4.0](benchmark-1.4.0.md) measured the same rules with more images per case, and lists all planes
and single channels.

### Text and tests together

Hidden text of 40 to 5,000 characters, in 40 pictures per cell. The figures are the share in which the text search or any
test raises a finding, in brackets for 1.4.0, and for the statistical tests alone. Most of the alarms of the tests come
from photographs that were opened from a JPEG file.

| Text | 40 | 200 | 1,000 | 5,000 |
| --- | --- | --- | --- | --- |
| prose | 100% (100%), tests alone 32% | 100% (100%), tests alone 30% | 100% (100%), tests alone 57% | 100% (100%), tests alone 72% |
| short messages | 100% (98%), tests alone 38% | 100% (100%), tests alone 35% | 100% (100%), tests alone 60% | 100% (100%), tests alone 65% |
| Python | 100% (90%), tests alone 40% | 100% (95%), tests alone 40% | 100% (95%), tests alone 62% | 100% (98%), tests alone 80% |
| JavaScript | 100% (72%), tests alone 38% | 100% (72%), tests alone 32% | 100% (88%), tests alone 62% | 100% (88%), tests alone 72% |
| C | 100% (98%), tests alone 35% | 100% (98%), tests alone 35% | 100% (100%), tests alone 62% | 100% (100%), tests alone 80% |
| Go | 100% (92%), tests alone 35% | 100% (78%), tests alone 35% | 100% (92%), tests alone 55% | 100% (92%), tests alone 75% |
| HTML | 100% (82%), tests alone 35% | 100% (75%), tests alone 40% | 100% (82%), tests alone 72% | 100% (95%), tests alone 80% |
| JSON files | 98% (40%), tests alone 32% | 98% (55%), tests alone 35% | 100% (70%), tests alone 52% | 100% (78%), tests alone 65% |
| JSON messages | 100% (40%), tests alone 35% | 100% (40%), tests alone 35% | 100% (62%), tests alone 62% | none |
| YAML | 100% (90%), tests alone 35% | 100% (100%), tests alone 48% | 100% (90%), tests alone 75% | 100% (88%), tests alone 80% |
| CSV | 100% (78%), tests alone 48% | 100% (72%), tests alone 45% | 100% (82%), tests alone 52% | 100% (95%), tests alone 70% |
| XML | 100% (78%), tests alone 30% | 100% (88%), tests alone 30% | 100% (95%), tests alone 52% | 100% (100%), tests alone 65% |
| UTF-8 | 100% (35%), tests alone 35% | 100% (50%), tests alone 45% | 100% (65%), tests alone 65% | 100% (80%), tests alone 80% |
| Base64 | 100% (100%), tests alone 38% | 100% (100%), tests alone 38% | 100% (100%), tests alone 68% | 100% (100%), tests alone 85% |
| hexadecimal | 100% (100%), tests alone 40% | 100% (100%), tests alone 35% | 100% (100%), tests alone 70% | 100% (100%), tests alone 82% |
| compressed bytes | 35% (35%), tests alone 35% | 42% (42%), tests alone 42% | 65% (65%), tests alone 65% | 85% (85%), tests alone 85% |
| random bytes | 38% (38%), tests alone 38% | 40% (40%), tests alone 40% | 85% (85%), tests alone 85% | 88% (88%), tests alone 88% |

### Size ranges

The clearest alarm shows a rough size range. This is how often the true size was inside:

| Replaced bits | True size in the range | True size is larger | Upper to lower end |
| --- | --- | --- | --- |
| 5% filled or more | 93.8% (93% to 94%), 12294 of 13113 | 3.4% | 2.4 |
| under 5% filled | 74.6% (72% to 77%), 1242 of 1665 | 3.8% | 2.1 |
| small photographs, 5% filled or more | 98.1% (97% to 99%), 1556 of 1586 | 1.1% | 2.3 |
| large photographs, 5% filled or more | 97.7% (97% to 98%), 1564 of 1601 | 0.9% | 2.3 |
| reduced photographs, 5% filled or more | 95.8% (95% to 97%), 1444 of 1507 | 1.9% | 2.3 |
| artwork, 5% filled or more | 90.7% (89% to 92%), 1257 of 1386 | 4.9% | 3.0 |
| lossless photographs, 5% filled or more | 97.7% (97% to 98%), 1515 of 1550 | 1.4% | 2.3 |
| resized photographs, 5% filled or more | 98.0% (97% to 99%), 1555 of 1587 | 1.2% | 2.3 |
| recolored photographs, 5% filled or more | 97.9% (97% to 98%), 1524 of 1557 | 1.3% | 2.3 |
| clip art, 5% filled or more | 83.7% (81% to 86%), 803 of 959 | 7.9% | 3.0 |
| screenshots, 5% filled or more | 78.0% (76% to 80%), 1076 of 1380 | 12.9% | 2.9 |

## Weak groups and limits

- **Screenshots and artwork** raise most false alarms, 7.1% and 4.1%. The set of 1.4.0 had 21.7% in artwork and 1.0% in
  screenshots with the same rules, so these rates depend much on the collection.
- **Small groups:** large photographs, artwork, clip art and photographs from PNG and TIFF files have only 141 to 193
  pictures each. Few photographs were never compressed.
- **Few sources of text:** each kind of text comes from one to five projects. Other scripts come from nine translations of
  one document and short messages from two files, so these figures can be too good for other texts.
- **Layouts:** text that starts anywhere else in the picture or is scattered is not found at all. Text written by other
  programs was not collected; the layouts follow what such programs are known to do.
- **Encrypted or compressed data** is not recognized as such. The statistical tests may notice it when there is enough.
- **Small payloads in clip art and screenshots** and LSB matching outside of pictures from JPEG files are usually missed.
- **Size ranges** are weaker in screenshots and clip art, with 78.0% and 83.7%. They mean nothing when the alarm is false.

## Targets

They were set before the test pictures were measured.

| Target | Result | Met |
| --- | --- | --- |
| Prose with 40 characters: at least 95% | 100% | Yes |
| Excerpts of JSON files with 40 characters: at least 95% | 98% | Yes |
| Compact JSON messages with 40 characters: at least 75% | 100% | Yes |
| Source code with 40 characters: at least 90% | 100% in each of 4 languages | Yes |
| Other scripts with 40 characters: at least 85% | 100% | Yes |
| False finds of text: at most 0.1%, and not more than 1.4.0 | 0.01% (1 of 8,124), 1.4.0 had 3 | Yes |
| The size range holds the true size in at least 90% of alarms from 5% filled | 93.8% | Yes |

## Time and memory

The whole analysis of one photograph, in seven new processes for each version in turn, on a Linux server with 4 processor
cores. The range is in brackets.

| Photograph | 1.4.0 | 1.5.0 | Difference | Peak memory, 1.4.0 | Peak memory, 1.5.0 |
| --- | --- | --- | --- | --- | --- |
| 0.08 megapixels | 0.21 s (0.19 to 0.23) | 0.22 s (0.19 to 0.23) | +9% | 134 MB | 135 MB |
| 1 megapixel | 0.41 s (0.38 to 0.62) | 0.40 s (0.38 to 0.42) | -1% | 156 MB | 156 MB |
| 8 megapixels | 1.36 s (1.25 to 1.43) | 1.29 s (1.27 to 1.37) | -5% | 302 MB | 302 MB |
| 24 megapixels, enlarged | 3.37 s (3.29 to 3.46) | 3.34 s (3.28 to 3.46) | -1% | 501 MB | 501 MB |

These differences are within the variation of the server. The search for readable data alone takes 8 to 14 milliseconds in
the middle, and up to 2 milliseconds longer than in 1.4.0, depending on the kind of picture.

## Method

- **Rules first:** the rules were fixed in commit `bf5405c`, and that commit was measured. Later commits limit the memory
  needed for long texts and update the rates shown beside findings. The final code gave the same results as the
  measured commit for all cases of `validation-3`.
- **Three separate sets:** the table of character pairs was made with the older sets and texts of the set `tuning`. The set
  `validation-3` was used while the rules were made. `test-3` was measured once, at the end.
- **No picture is in two sets.** Pictures that look like an older or another new one were removed by comparing the outlines
  and colors of small copies. Resized, recolored and reduced versions stay in the set of their original. Texts from
  one project stay in one set, except for the declaration of human rights and web messages, where the languages and
  files differ.
- **Comparison:** both versions searched the same pictures with the same hidden data.

| Pictures | Source | `validation-3` | `test-3` |
| --- | --- | --- | --- |
| Small photographs from JPEG files | Open Images, up to 1,024 pixels wide or high, and scenes from a game | 400 | 1,350 |
| Large photographs from JPEG files | Camera files from public test collections, wallpapers, pages for the web | 72 | 153 |
| Photographs from PNG and TIFF files | Public collections for image research | 54 | 164 |
| Artwork | Backgrounds and scenes from games | 120 | 193 |
| Clip art | Symbols and drawings for children, at large size | 54 | 141 |
| Screenshots | Manuals and documentation | 94 | 210 |
| Small PNG files | Icons, emoji and parts of games | 1,101 | 3,060 |

| Texts | `validation-3` | `test-3` |
| --- | --- | --- |
| Files | 845 | 857 |
| Sources | Speeches, web messages and 15 software and data projects | Film reviews, speeches, web messages and 24 software and data projects |

- **Statistical tests:** 198 kinds of hidden data, random bits written by STEGOMINE's own bit writer without a header. Up
  to 10 images of each group per case. All positions and data follow from the SHA-256 of the image.
- **Intervals:** brackets hold the 95% confidence interval by Wilson.

The results of older sets are in the benchmarks of [version 1.4.0](benchmark-1.4.0.md) and
[version 1.2.0](benchmark-1.2.0.md).

## Repeat it

The benchmark downloads about 10 GB. The texts need about 10 minutes and the statistical tests one to two hours for each
version on 4 processor cores. Opening the image packages needs Python 3.14 or, on Linux, `dpkg-deb`. On
Windows, use `.venv\Scripts\python.exe`.

```bash
cd backend
.venv/bin/python -m tools.benchmark fetch /path/to/folder --set test-3
.venv/bin/python -m tools.benchmark texts /path/to/folder --set test-3 --per-case 200 --per-analysis 40 --output texts.jsonl.gz
.venv/bin/python -m tools.benchmark run /path/to/folder --set test-3 --per-case 10 --output tests.jsonl.gz
.venv/bin/python -m tools.benchmark report texts.jsonl.gz
.venv/bin/python -m tools.benchmark report tests.jsonl.gz
```

To measure another version with the same tool, and to compare speed, memory and results:

```bash
git worktree add ../stegomine-1.4.0 v1.4.0
cd backend
.venv/bin/python -m tools.benchmark --engine ../../stegomine-1.4.0/backend texts /path/to/folder --set test-3 --per-case 200 --output old.jsonl.gz
.venv/bin/python -m tools.benchmark compare-texts old.jsonl.gz texts.jsonl.gz
.venv/bin/python -m tools.compare_versions ../../stegomine-1.4.0/backend speed photo.png
.venv/bin/python -m tools.compare_versions ../../stegomine-1.4.0/backend equal /path/to/folder
```

The memory figures of `speed` need Linux.

If a rule changes, these test pictures and texts are used up, and new ones are needed for a fair result.
