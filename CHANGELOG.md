# Changelog

## Unreleased

### Analyze and Extract
- **Text at any position:** a second search finds readable text that starts after the first pixel, at any bit, by rows or columns, in
  single channels and planes and with either bit order. It shows the pixel where the text starts. Scattered text and text
  with gaps are still not found, and the result does not tell whether data repeats
- **Measured on pictures and texts that made no rule:** ordinary text of 40 characters or more is found in 99.2% of the tests, against
  none with 1.5.0, and text of 16 characters in 65%. 5 of 6,997 unchanged pictures had a wrong find, against 2. See
  [Text at any position](docs/benchmark-1.6.0-text.md)
- Base64, hexadecimal and text in other scripts are looked for only in the lowest planes, as at the first pixel
- **Slower:** the whole analysis takes 0.55 s instead of 0.29 s at 1 megapixel, and 7.5 s instead of 2.2 s at 24
- The search from the first pixel and all pixel tests give the same results as in 1.5.0
- A layout can skip up to 7 bits before its first byte, in Extract and as `skip_bits` in the API. New: `raw/search-text`, and
  `texts` in the analysis and the JSON report

- **Repeated bits:** the analysis and Extract now find data that is stored more than once, also when it is encrypted or compressed. They
  show the channels, the bit plane, the length and number of copies, and the pixels where they start and end. Repeated bits do
  not prove hidden data: watermarks, copied parts and editing programs can leave them too
- **Measured on pictures that made no rule:** 88% of repeated blocks of 64 bytes or more are found, at least 99% in photographs, 77%
  in screenshots and 50% to 71% in clip art, pixel art, palette images and web colors. None of 6,760 unchanged pictures had a wrong find. Data that is stored once,
  scattered data and regular gaps are not found. See [Repeated data](docs/benchmark-1.6.0-repeats.md)
- The analysis takes 0.08 to 0.2 s more at 1 megapixel and 2.3 s more at 24. New in the API: `raw/search-repeats`, and `repeats` in the
  analysis and the JSON report. All other results stay the same

- **Fewer false alarms:** every alarm of the pixel tests is now checked against the picture itself. Bits that follow from the higher bits
  of each pixel or from a dithering pattern are not hidden data. Such an alarm becomes "Mixed signals" and names the reason, or the
  finding says which planes and channels were not counted
- **Measured on new pictures:** false alarms fall from 63% to 2.5% with ordered dithering and from 41% to 4.5% with 16-bit color, where the
  target was 3%. 13 of 13,038 finds of hidden data are lost. Screenshots and artwork keep their false alarms, because the
  check that helped there lost one large payload and is switched off. See [Fewer false alarms](docs/benchmark-1.6.0-alarms.md)
- An analysis with an alarm takes about 0.2 s longer. The searches for text and repeated bits give the same results as before

- **Findings explain themselves:** they are grouped, and an overview shows the separate lines of evidence. The five pixel tests read the
  same pixels and count as one line. Every mixed or missing result names its reason, with plane, channels and rows, and findings that may come
  from the same data are linked. The overview also says what does not fit together, what was not examined, and the known limits of the
  pixel tests: 16-bit color missed its target for false alarms, and screenshots did not improve
- No level, limit, measured value or search result changes because of this, and there is no confidence score
- New in the API and in both reports: `overview`, and `group`, `reasons`, `related`, `measurements`, `false_finds` and `rule_version` of each finding

### Playground
- **Exports use file version 4,** with reasons, related tests, values and limits. Files from 1.1.0 to 1.5.0 still open and repeat. Older versions of
  STEGOMINE cannot open version 4
- **Recorded and recalculated results stay apart:** an opened file shows its own results as they were stored. Results that differ only because
  the rules have changed are listed separately, with the old and the new level
- Mixed and missing results show their reasons, before and after, and results that the original already had are marked

### Benchmark
- **False alarms:** the commands `alarms` and `compare-alarms` measure false alarms and lost finds of two versions in 17 categories,
  with limits for both. `collect` chose the new set `validation-6` by rules that were written before its download
- **Repeated data:** the command `repeats` hides 49 kinds of repeated data and also measures nine kinds of pictures that repeat by nature.
  New sets: `tuning-4` with pixel art, palette images and textures, and `validation-5` with textures
- **Two new sets:** `validation-4` for checking new rules and `test-4`, which stays unmeasured until the next rules are fixed. Pixel
  art and palette images are new groups, and photographs are also measured in 16-bit color and with few colors
- **Separate classes:** `python -m tools.benchmark evaluate` measures data in order, scattered data, repeated data, LSB
  matching and text at 14 positions, each by category with precision, recall and F1
- `evaluate --searches` and `compare-searches` compare the searches of two versions by one rule
- `audit` checks all sets for wrong files, similar pictures and shared texts. `performance` measures time and memory, and
  `color16` studies pictures with 16-bit color
- Results of 1.5.0 and the cause of its false alarms on 16-bit color pictures:
  [Baseline of 1.5.0](docs/benchmark-1.6.0-baseline.md)

## 1.5.0 (2026-12-31)

### Analyze and Extract
- **Short text, code and data:** the search for readable data now judges which characters follow each other. It finds
  most prose, source code, JSON, YAML, tables and markup from about 24 characters on, and text in other scripts
- **More layouts:** such text now counts in every single plane. Version 1.4.0 looked for it only in planes 0 and 1 and in
  the lowest three together
- Whole JSON is named "JSON data", and the preview shows text in any script
- Not found: text that starts anywhere else in the image, scattered text, and encrypted or compressed data without a
  known file type
- **Measured on new pictures and texts:** with 40 characters, excerpts of JSON files are found in 98% of the tests instead of
  7%, compact JSON in 100% instead of 8% and source code in 100% instead of 72% to 84%. 1 of 8,124 unchanged pictures had
  a false find, against 3. Of the texts that 1.4.0 found, 60 are missed now, mostly with 12 characters. See
  [Detection benchmark](docs/benchmark.md)

### Evidence, in every view
- **Four kinds of evidence:** each finding says whether it is a confirmed finding, a direct observation, a statistical
  observation or an estimate. The workspace, the Playground, the API and both reports use the same words
- **Compared with ordinary images:** alarms and mixed signals show how many images without hidden data had the same result,
  and in which kind of picture. This is not the chance that an image holds hidden data, and each sentence says so
- **Agreement:** a finding names the other tests that raise an alarm, and what speaks against it
- **Size range:** the clearest alarm for data in order or replaced bits shows roughly how much data would explain it
- **Honest summary:** mixed signals no longer hide behind "Nothing unusual found". The summary names them and says that
  they are inconclusive
- JSON reports now have a format version, and all their older fields are unchanged. Playground exports have format
  version 3. Exports of versions 1 and 2 still open, but older versions of STEGOMINE cannot open the new ones

### Benchmark
- **7,166 new files in two new sets:** `validation-3` for development and `test-3` for one final result, with
  photographs, artwork, clip art, screenshots and 4,161 small PNG files. None of them looks like a picture of
  an older set
- **Real texts:** `python -m tools.benchmark texts` hides prose, messages, source code, JSON, tables, text in other
  scripts, encoded text and random bytes, in 12 to 5,000 characters and 13 patterns. Texts from one project
  stay in one set
- Results name the commit that was measured, and `--engine` measures another version with the same cases
- The download works again. The archive of Ubuntu had started to refuse Python's default name

## 1.4.0 (2026-12-31)

### Analyze
- **Colors that JPEG cannot produce:** a new test finds changed values in pictures that were opened from a
  JPEG file, in all bit planes. It is the first test here that finds LSB matching, and it gives no result
  for pictures that were resized, recolored or never stored as JPEG
- **Small payloads in order:** rows that stand out are measured again in finer steps, so data that fills
  about 1% of a plane is noticed in most photographs
- **Fewer false alarms:** an alarm becomes mixed signals when the picture itself speaks against it, because
  areas of one color are untouched, the exact colors of a JPEG file are kept, or there are only a few colors.
  The finding names the reason

### Playground
- The new test is part of every run and of the exports. Older exports still open. Repeating one from 1.2.0 or
  1.3.0 can name "Replaced bits" as different, because short runs of rows are now measured in finer steps

### Benchmark
- **Results on 1,642 new pictures, measured once:** false alarms fell from 2.7% to 1.2% of 4,122 images. LSB matching
  with 1% of the values is found in 97.5% of the photographs that came unchanged from a JPEG file. In clip art and
  screenshots, a little less hidden data is reported. See [Detection benchmark](docs/benchmark-1.4.0.md)
- 2,488 new images in two new sets, cases for LSB matching in order, and views for resized and recolored
  pictures

## 1.3.0 (2026-12-30)

### Analyze
- **Bytes inside the PNG file:** the analysis now finds bytes behind the compressed pixels and pixel data
  below the last row. Version 1.2.0 called such files ordinary
- **Standard sections:** text, color profiles, Exif and other standard sections are checked for bytes that
  do not fit them. Sections above 64 KB and repeated sections give mixed signals
- **Readable data in a common layout:** a new finding for text and known file types that other programs
  stored without encryption
- **Transparency:** the viewer shows the transparency channel and its bit planes, and a new tab shows its
  figures. They raise no alarm, because no limit for them has been tested
- **Palette images:** the pixel tests give "No result" with an explanation instead of frequent false alarms.
  File checks and the search for readable data still apply
- The findings, the workspace, both reports and the API name each place separately
- **Faster for large images:** 46% less time for 24 megapixels, 38% less for 8 and 23% less for 4, with
  the same figures. An image of 1 megapixel takes 9% longer because of the new checks

### Extract
- **Raw data:** reads the bits of any channels and planes as bytes, by rows or columns, with either bit
  first. A preview shows them in hexadecimal and as plain text, and a button saves them as a .bin file
- **Search common layouts:** tries 261 layouts, or 417 with transparency, and shows those with readable
  data. ZIP, PNG and gzip files are confirmed by their own checksums and saved with their exact size

## 1.2.0 (2026-12-30)

Finds replaced bits in planes 0 to 5 instead of only the lowest bit, with fewer false alarms.

### Analyze
- **Replaced bits by plane:** weighted stego-image analysis estimates the share of replaced bits for
  each channel in planes 0 to 5. A table in the Bit planes tab shows it, and a cell opens that plane
- **Data stored in order:** finds the rows that hold data, from any starting row. The new tab "In order"
  marks them
- Chi-square and sample pairs raise an anomaly only when the new estimate agrees. Otherwise they give
  mixed signals
- Reports, the Playground and the API show the same new figures

### Detection benchmark
- `tools/benchmark` measures false alarms and found data on 3,423 public images, split into tuning,
  validation and test sets. It replaces `tools/evaluate_detection.py`
- On 1,412 test pictures, 3.5% raise a false alarm instead of 9.6%. With 10% of one bit plane filled,
  at least 91% are found in planes 0 to 4. Digital artwork gives more false alarms than before (7.1%)
- LSB matching, planes 6 and 7 and very small payloads are still missed
- Palette images and other pictures reduced to 256 colors raise many false alarms

### Compatibility
- Exported experiments use format version 2. Files from 1.1.0 still open and repeat, but 1.1.0 cannot
  read version 2
- API fields were added, and none were changed or removed
- Images and payloads are unchanged. Everything made with 1.0.0 or 1.1.0 still opens

## 1.1.0 (2026-12-29)

Adds the Algorithm Playground. Images made with 1.0.0 still open. Images that use other bit planes
than the lowest ones cannot be read by 1.0.0, which reports no payload in them.

### Algorithm Playground
- Tries one payload with up to 12 configurations and compares them with each other and with the
  original image, as a table, a chart and histograms
- Any 1 to 4 bit planes, repeatable test data, and a seed that repeats a run exactly
- Any result can be opened as a stego image, with exactly the pixels that were measured
- Export to HTML or JSON. A JSON file can be opened again to repeat the experiment and compare every
  figure except time. Hashes of private payloads are left out unless requested

### Analysis and API
- MSE, PSNR and SSIM for each color channel, in the Playground, the API and reports
- Experimental sample pair estimates for every bit plane, measured on 447 images. They have no alarm
  level and never cause a finding
- The local API runs experiments, and accepts bit planes and a placement seed

### Compatibility
- Payload format version 2 stores data in other bit planes than the lowest ones. All earlier settings
  still produce version 1

## 1.0.0 (2026-12-28)

First complete version.

### Hide and extract
- Messages and files in PNG images, with channel, bit depth and placement settings
- AES-256-GCM encryption with Argon2id keys
- Automatic detection, integrity checks and byte-for-byte recovery

### Analyze
- Histograms, entropy, lowest-bit statistics, chi-square and sample pair analysis
- Metadata, nonstandard sections and data after the end of the image
- Channel and bit-plane views, difference maps and exact pixel values
- MSE, PSNR, SSIM and changes by bit
- HTML and JSON forensic reports

### Fixed before release
- A PNG with a second header could bypass the pixel limit and use over 1 GB of memory
- The browser could keep bit-plane views of private images in its disk cache
- Expired images stayed in memory until the next request
- Statistical findings raised false alarms on most small photographs. They now need all color
  channels to agree, and small images need stronger evidence
- A damaged STEGOMINE header was reported as identified. It is now reported as suspected
- Dropping a file beside an image slot replaced the application with that file
- Recovered payloads stayed out of sight on small screens
- A busy port ended in a technical error
