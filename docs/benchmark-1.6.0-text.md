# Text at any position: the version in work for 1.6.0 against 1.5.0

Version 1.5.0 reads text only from the first pixel of a layout. The next version also looks for it behind every other bit. This
page compares both by the same rule, on the same pictures and texts.

**In short:**

- **Found:** ordinary text of 40 characters or more, in one piece after the first pixel, is found in 99.2% of the tests (7,705 of 7,764).
  Version 1.5.0 finds it in 1 of 7,764. Over all lengths it is 91.3%, because only 65% of texts with 16 characters are found.
- **The place hardly matters:** random byte, random bit, the end of the picture, other channels, planes and bit orders
  all reach 91% to 92%.
- **Wrong finds:** 5 of 6,997 unchanged pictures (0.07%) report a text, against 2 with 1.5.0. No category is above 0.25%.
- **Base64, hexadecimal and other scripts** are looked for only in planes 0 and 1 and the lowest three together. In plane 2 or 5
  alone, Base64 is never found and text in other scripts in about 35%. Elsewhere UTF-8 text of 40 characters or more reaches 85% to 91%.
- **Not found, as intended:** scattered text and text in every 5th value, 0 of 2,113. This search is not one for scattered or
  repeated data.
- **Nothing lost:** the search from the first pixel gave the same result in all 39,735 pictures, and the pixel tests are unchanged.
- **Cost:** the whole analysis takes 0.55 s instead of 0.29 s at 1 megapixel, and 7.5 s instead of 2.2 s at 24. Peak memory grows by at
  most 93 MB.

## How it was measured

- **Pictures and texts** are the set `validation-4`, in 16 categories. The rules were chosen with the seven older sets only, and fixed in a
  commit before this measurement. Nothing was changed after it. The set `test-4` has not been used.
- **The texts repeat:** each kind and length has 20 excerpts, and each position uses the same 20. This is why the positions have almost the same
  rates, and why the intervals are narrower than they would be with new texts everywhere.
- **Found** means that at least half of the text is reported in one piece. Random characters that happen to be readable can stand in front of a
  text, so a strict comparison of the first character would count good results as misses. "Whole" and "exactly the first
  character" are given below.
- **False positives** are unchanged pictures in which any text is reported. False negatives are hidden texts that are not found.
- **Precision and F1** depend on how common such pictures are. They are given for the case that half of all pictures hold a text, and for 1 in 100.
- Unless a table says otherwise, the texts are ordinary ones: prose, short messages, Python, JavaScript, C, HTML, CSV, JSON files and JSON
  messages, of all lengths from 16 to 1,000 characters, in one piece after the first pixel.

## Overall

|  | Recall before | Recall now | False negatives before | Now | False positives before | Now | F1 before, half | Precision, half, now | F1, half, now | Precision, 1%, now | F1, 1%, now |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| after the first pixel | 0.0% | 91.3% (90.7% to 91.8%), 10700 of 11724 | 11,723 | 1,024 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.4% | 92.8% | 92.0% |
| the same, 40 characters or more | 0.0% | 99.2% (99.0% to 99.4%), 7705 of 7764 | 7,763 | 59 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 99.6% | 93.3% | 96.2% |
| the same, UTF-8 and Base64 included | 0.0% | 85.9% (85.3% to 86.4%), 12296 of 14322 | 14,321 | 2,026 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 92.4% | 92.4% | 89.0% |
| from the first pixel | 97.9% | 97.9% (96.9% to 98.6%), 1046 of 1068 | 22 | 22 | 2 of 6,997 | 5 of 6,997 | 98.9% | 99.9% | 98.9% | 93.3% | 95.5% |
| not in one piece | 0.0% | 0.0% (0.0% to 0.2%), 0 of 2113 | 2,113 | 2,113 | 2 of 6,997 | 5 of 6,997 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

## By position

|  | Recall before | Recall now | False negatives before | Now | False positives before | Now | F1 before, half | Precision, half, now | F1, half, now | Precision, 1%, now | F1, 1%, now |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first pixel | 97.9% | 97.9% (96.9% to 98.6%), 1046 of 1068 | 22 | 22 | 2 of 6,997 | 5 of 6,997 | 98.9% | 99.9% | 98.9% | 93.3% | 95.5% |
| random byte | 0.0% | 91.1% (89.3% to 92.7%), 975 of 1070 | 1,070 | 95 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.3% | 92.8% | 92.0% |
| random bit | 0.0% | 91.4% (89.5% to 92.9%), 974 of 1066 | 1,066 | 92 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.5% | 92.8% | 92.1% |
| up to the last pixel | 0.0% | 91.1% (89.3% to 92.7%), 975 of 1070 | 1,070 | 95 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.3% | 92.8% | 92.0% |
| plane 2, random byte | 0.0% | 91.5% (89.6% to 93.0%), 976 of 1067 | 1,067 | 91 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.5% | 92.8% | 92.1% |
| red only, random byte | 0.0% | 91.1% (89.2% to 92.7%), 963 of 1057 | 1,057 | 94 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.3% | 92.8% | 91.9% |
| columns, random byte | 0.1% | 91.4% (89.5% to 92.9%), 973 of 1065 | 1,064 | 92 | 2 of 6,997 | 5 of 6,997 | 0.2% | 99.9% | 95.5% | 92.8% | 92.1% |
| every 5th value | 0.0% | 0.0% (0.0% to 0.4%), 0 of 1044 | 1,044 | 1,044 | 2 of 6,997 | 5 of 6,997 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| scattered | 0.0% | 0.0% (0.0% to 0.4%), 0 of 1069 | 1,069 | 1,069 | 2 of 6,997 | 5 of 6,997 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| green only, plane 1, random bit | 0.0% | 91.3% (89.4% to 92.8%), 961 of 1053 | 1,053 | 92 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.4% | 92.8% | 92.0% |
| planes 1 and 0, random bit | 0.0% | 91.4% (89.6% to 92.9%), 978 of 1070 | 1,070 | 92 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.5% | 92.8% | 92.1% |
| plane 5, random bit | 0.0% | 91.3% (89.5% to 92.8%), 976 of 1069 | 1,069 | 93 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.4% | 92.8% | 92.0% |
| blue first, random bit | 0.0% | 91.3% (89.5% to 92.9%), 977 of 1070 | 1,070 | 93 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.4% | 92.8% | 92.1% |
| lowest bit first, random bit | 0.0% | 91.1% (89.2% to 92.7%), 972 of 1067 | 1,067 | 95 | 2 of 6,997 | 5 of 6,997 | 0.0% | 99.9% | 95.3% | 92.8% | 91.9% |

## By picture category

|  | Recall before | Recall now | False negatives before | Now | False positives before | Now | F1 before, half | Precision, half, now | F1, half, now | Precision, 1%, now | F1, 1%, now |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| photographs from JPEG files | 0.0% | 92.8% (90.7% to 94.5%), 684 of 737 | 737 | 53 | 0 of 400 | 0 of 400 | none | 100.0% | 96.3% | 100.0% | 96.3% |
| large photographs | 0.0% | 92.8% (90.7% to 94.5%), 683 of 736 | 736 | 53 | 0 of 120 | 0 of 120 | none | 100.0% | 96.3% | 100.0% | 96.3% |
| reduced photographs | 0.0% | 89.7% (87.4% to 91.7%), 665 of 741 | 741 | 76 | 0 of 120 | 0 of 120 | none | 100.0% | 94.6% | 100.0% | 94.6% |
| lossless photographs | 0.0% | 86.7% (84.1% to 89.0%), 647 of 746 | 746 | 99 | 0 of 143 | 0 of 143 | none | 100.0% | 92.9% | 100.0% | 92.9% |
| resized photographs | 0.0% | 90.5% (88.2% to 92.4%), 675 of 746 | 746 | 71 | 0 of 400 | 0 of 400 | none | 100.0% | 95.0% | 100.0% | 95.0% |
| recolored photographs | 0.0% | 94.8% (92.9% to 96.2%), 707 of 746 | 746 | 39 | 0 of 400 | 0 of 400 | none | 100.0% | 97.3% | 100.0% | 97.3% |
| screenshots | 0.0% | 90.4% (88.1% to 92.3%), 670 of 741 | 741 | 71 | 0 of 550 | 0 of 550 | none | 100.0% | 95.0% | 100.0% | 95.0% |
| artwork | 0.0% | 93.1% (91.0% to 94.7%), 685 of 736 | 736 | 51 | 0 of 353 | 0 of 353 | none | 100.0% | 96.4% | 100.0% | 96.4% |
| clip art | 0.0% | 92.3% (90.1% to 94.0%), 680 of 737 | 737 | 57 | 0 of 307 | 0 of 307 | none | 100.0% | 96.0% | 100.0% | 96.0% |
| icons | 0.2% | 90.6% (87.9% to 92.7%), 529 of 584 | 583 | 55 | 1 of 1,177 | 1 of 1,177 | 0.3% | 99.9% | 95.0% | 91.5% | 91.0% |
| pixel art | 0.0% | 89.6% (87.2% to 91.6%), 665 of 742 | 742 | 77 | 0 of 385 | 0 of 385 | none | 100.0% | 94.5% | 100.0% | 94.5% |
| palette images, as RGB | 0.0% | 86.3% (83.6% to 88.5%), 647 of 750 | 750 | 103 | 0 of 521 | 0 of 521 | none | 100.0% | 92.6% | 100.0% | 92.6% |
| quantized, 256 colors | 0.0% | 90.7% (88.4% to 92.5%), 680 of 750 | 750 | 70 | 0 of 400 | 0 of 400 | none | 100.0% | 95.1% | 100.0% | 95.1% |
| quantized, 32 colors, dithered | 0.0% | 94.9% (93.1% to 96.3%), 712 of 750 | 750 | 38 | 1 of 400 | 1 of 400 | 0.0% | 99.7% | 97.3% | 79.3% | 86.4% |
| quantized, web colors, dithered | 0.0% | 91.7% (89.5% to 93.4%), 682 of 744 | 744 | 62 | 0 of 400 | 1 of 400 | none | 99.7% | 95.5% | 78.7% | 84.7% |
| 16-bit color | 0.0% | 93.4% (91.3% to 94.9%), 689 of 738 | 738 | 49 | 0 of 400 | 1 of 400 | none | 99.7% | 96.4% | 79.0% | 85.6% |

palette files, as stored, unchanged only: 0.0% (0.0% to 0.7%), 0 of 521 before, 0.2% (0.0% to 1.1%), 1 of 521 now.

## By length and by kind

Recall before, and now.

| Ordinary texts | Before | Now |
| --- | --- | --- |
| 16 characters | 0.0% | 64.8% |
| 24 characters | 0.0% | 86.5% |
| 40 characters | 0.0% | 97.1% |
| 80 characters | 0.0% | 99.9% |
| 200 characters | 0.1% | 100.0% |
| 1000 characters | 0.0% | 99.9% |

| Kind | Before | Now | Before, 40 or more | Now, 40 or more |
| --- | --- | --- | --- | --- |
| prose | 0.0% | 98.4% | 0.0% | 100.0% |
| short messages | 0.0% | 99.2% | 0.0% | 100.0% |
| Python | 0.0% | 95.1% | 0.0% | 98.7% |
| JavaScript | 0.0% | 82.3% | 0.0% | 97.4% |
| C | 0.1% | 91.6% | 0.1% | 99.7% |
| HTML | 0.0% | 98.3% | 0.0% | 100.0% |
| CSV | 0.0% | 88.2% | 0.0% | 100.0% |
| JSON files | 0.0% | 88.3% | 0.0% | 98.6% |
| JSON messages | 0.0% | 80.0% | 0.0% | 98.7% |
| UTF-8 | 0.0% | 68.9% | 0.0% | 79.5% |
| Base64 | 0.0% | 53.9% | 0.0% | 81.6% |

## Recall now by position and length, ordinary texts

| Position | 16 | 24 | 40 | 80 | 200 | 1000 |
| --- | --- | --- | --- | --- | --- | --- |
| first pixel | 92.8% | 96.1% | 98.9% | 100.0% | 100.0% | 100.0% |
| random byte | 65.0% | 85.0% | 97.2% | 100.0% | 100.0% | 100.0% |
| random bit | 64.4% | 87.2% | 97.2% | 100.0% | 100.0% | 100.0% |
| up to the last pixel | 64.4% | 85.6% | 97.2% | 100.0% | 100.0% | 100.0% |
| plane 2, random byte | 65.0% | 87.2% | 97.2% | 100.0% | 100.0% | 100.0% |
| red only, random byte | 65.0% | 85.6% | 97.2% | 100.0% | 100.0% | 100.0% |
| columns, random byte | 65.0% | 86.7% | 97.2% | 100.0% | 100.0% | 100.0% |
| every 5th value | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| scattered | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| green only, plane 1, random bit | 64.4% | 87.2% | 97.2% | 100.0% | 100.0% | 100.0% |
| planes 1 and 0, random bit | 64.4% | 87.2% | 97.2% | 100.0% | 100.0% | 100.0% |
| plane 5, random bit | 65.0% | 86.1% | 97.2% | 100.0% | 100.0% | 100.0% |
| blue first, random bit | 65.0% | 86.1% | 97.2% | 100.0% | 100.0% | 100.0% |
| lowest bit first, random bit | 65.0% | 87.2% | 96.1% | 99.4% | 100.0% | 99.4% |

## Recall now by position and kind, 40 characters or more

| Position | prose | short messages | Python | JavaScript | C | HTML | CSV | JSON files | JSON messages | UTF-8 | Base64 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| first pixel | 100.0% | 100.0% | 100.0% | 97.4% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| random byte | 100.0% | 100.0% | 98.7% | 97.5% | 100.0% | 100.0% | 100.0% | 98.7% | 98.7% | 91.1% | 100.0% |
| random bit | 100.0% | 100.0% | 98.7% | 97.4% | 100.0% | 100.0% | 100.0% | 98.8% | 98.7% | 89.7% | 100.0% |
| up to the last pixel | 100.0% | 100.0% | 98.7% | 97.5% | 100.0% | 100.0% | 100.0% | 98.7% | 98.7% | 89.7% | 98.7% |
| plane 2, random byte | 100.0% | 100.0% | 98.8% | 97.4% | 100.0% | 100.0% | 100.0% | 98.7% | 98.7% | 34.6% | 0.0% |
| red only, random byte | 100.0% | 100.0% | 98.7% | 97.5% | 100.0% | 100.0% | 100.0% | 98.7% | 98.7% | 90.0% | 100.0% |
| columns, random byte | 100.0% | 100.0% | 98.7% | 97.4% | 100.0% | 100.0% | 100.0% | 98.7% | 98.7% | 89.9% | 100.0% |
| every 5th value | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| scattered | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| green only, plane 1, random bit | 100.0% | 100.0% | 98.6% | 97.4% | 100.0% | 100.0% | 100.0% | 98.6% | 98.7% | 89.6% | 100.0% |
| planes 1 and 0, random bit | 100.0% | 100.0% | 98.7% | 97.5% | 100.0% | 100.0% | 100.0% | 98.7% | 98.8% | 84.6% | 100.0% |
| plane 5, random bit | 100.0% | 100.0% | 98.7% | 97.4% | 100.0% | 100.0% | 100.0% | 98.8% | 98.7% | 35.4% | 0.0% |
| blue first, random bit | 100.0% | 100.0% | 98.7% | 97.5% | 100.0% | 100.0% | 100.0% | 98.7% | 98.7% | 89.9% | 100.0% |
| lowest bit first, random bit | 100.0% | 100.0% | 98.7% | 97.4% | 96.2% | 100.0% | 100.0% | 97.5% | 98.7% | 89.7% | 100.0% |

Of the texts found after the first pixel, 94.7% (94.3% to 95.1%), 10137 of 10700 are whole and 78.2% (77.4% to 79.0%), 8370 of 10700 are reported from exactly their first character.

## Other hidden data

Pictures in which a text is reported that is not there, or the hidden text that repeats.

| Hidden data | Wrong text before | Now | Hidden text read before | Now |
| --- | --- | --- | --- | --- |
| in order, random data | 0.0% (0.0% to 0.1%), 0 of 3329 | 0.0% (0.0% to 0.2%), 1 of 3329 |  |  |
| scattered, random data | 0.1% (0.0% to 0.2%), 5 of 4995 | 0.2% (0.1% to 0.4%), 12 of 4995 |  |  |
| repeated, random data | 0.1% (0.0% to 0.3%), 2 of 2880 | 0.4% (0.2% to 0.7%), 12 of 2880 |  |  |
| repeated, a text | 1.0% (0.4% to 2.4%), 5 of 480 | 20.6% (17.2% to 24.5%), 99 of 480 | 48.5% | 96.5% |
| LSB matching, random data | 0.2% (0.0% to 0.6%), 2 of 1190 | 0.3% (0.1% to 0.9%), 4 of 1190 |  |  |

## Changes to what 1.5.0 finds

Texts that were found before and are not found now: 0. Pictures in which the search from the first pixel gives another result: 0 of 39,735.

The new search takes 0.34 s for each megapixel (middle value, with all processors in use).

The pixel tests were repeated for 844 pictures, 430 of them with an alarm. All results are equal to those of 1.5.0.

## Time and memory

The whole analysis of one picture in a new process, 5 pictures and 3 rounds for each line, 4 processors, middle values.

| Pictures | Megapixels | 1.5.0 | Now | Peak memory, 1.5.0 | Now |
| --- | --- | --- | --- | --- | --- |
| large photographs | 0.08 | 0.15 s | 0.19 s | 141 MB | 142 MB |
| large photographs | 0.5 | 0.22 s | 0.34 s | 148 MB | 149 MB |
| large photographs | 1 | 0.29 s | 0.55 s | 165 MB | 167 MB |
| large photographs | 8 | 0.91 s | 2.71 s | 298 MB | 391 MB |
| large photographs | 24 | 2.22 s | 7.52 s | 503 MB | 553 MB |
| screenshots | 0.08 | 0.16 s | 0.19 s | 140 MB | 142 MB |
| screenshots | 0.5 | 0.22 s | 0.35 s | 147 MB | 149 MB |
| screenshots | 1 | 0.31 s | 0.58 s | 164 MB | 166 MB |

## Limits

- **Short texts:** 65% found with 16 characters and 87% with 24, against 93% and 96% from the first pixel. A picture has
  millions of places to start, so a short text needs clearer evidence there.
- **Repeated text:** when one text fills a part of the picture, it is read in 96.5% of the tests (48.5% before). In 21% of these pictures, readable
  remains of it are also listed in other layouts, mostly by columns. Up to 20 results can appear for one cause.
- **Large repeated patterns:** random blocks that repeat give a wrong text in 0.4% of the pictures, against 0.1% before.
- **Transparency:** one palette file reports four wrong texts in plane 4 with its transparency. It is among the 5 wrong finds.
- **Edges:** 95% of the found texts are whole, and 78% start at exactly their first character. The others have a few random
  characters in front or miss a few.
- **Not searched:** the lowest four planes and all eight together, compressed or encrypted data, files without readable text,
  text with gaps and scattered text.
- **Screenshots and artwork** had no wrong text here, in 550 and 353 pictures. That does not prove that there are none.

## Repeat it

From `backend`, with the folder that `fetch` has filled and a copy of version 1.5.0:

```
python -m tools.benchmark --engine V150/backend evaluate FOLDER --set validation-4 --searches --output old.jsonl.gz
python -m tools.benchmark evaluate FOLDER --set validation-4 --searches --output new.jsonl.gz
python -m tools.benchmark compare-searches old.jsonl.gz new.jsonl.gz
```

Version 1.5.0 is commit 6e340ea and the new one is 7d98bfd.
