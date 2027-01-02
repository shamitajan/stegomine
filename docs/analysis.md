# Analysis methods

Every analysis reads the decoded pixels as RGB, 8 bits per channel. Transparency is measured separately.

## Kinds of evidence

Every finding names what it is based on. The workspace, the Playground, the API and both reports use the same words.

| Kind | Findings | What it can say |
| --- | --- | --- |
| Confirmed finding | A valid STEGOMINE header. A whole file in the pixels whose own checksums match | What is stored, not why |
| Direct observation | Bytes outside the picture, sections of the file, readable data, transparency | What the file holds. Its meaning is open |
| Statistical observation | Data in order, chi-square, colors that JPEG cannot produce | That a measurement differs from ordinary images |
| Estimate | Replaced bits by plane, sample pairs, size of hidden data | A value with an error |

Statistical observations and estimates never prove hidden data, however many of them agree.

Beside the measurement, a finding can show:

- **Compared with ordinary images:** how many images without hidden data had the same result in the same test, and in which
  kind of picture it happens most. The rates come from the [benchmark](benchmark.md). They are **not** the chance that
  this image holds hidden data. That also depends on how common hidden data is, which nobody can read from an image.
- **Related tests with an alarm (same pixels, not independent).** Agreement makes an alarm rarer in ordinary images, but the
  tests are not independent witnesses.
- **Reasons** and **related findings**, as described below
- **Wrong finds in ordinary images:** how often the searches for text and repeated bits found something in unchanged images
- **Estimated size:** only beside an alarm for data in order or for replaced bits, and only for the clearer of the two. It
  is a range, and it means nothing when the alarm is false.

**How the size range is made.** For data in order, the rows that stand out are counted, and for scattered data the estimated
share of replaced bits. The lower end takes 0.75 or 0.7 times the channels that stand out in the strongest plane, because the
picture itself can make other planes stand out. The upper end takes 1.5 or 1.6 times all three channels in all of these
planes, because data in a channel can go unnoticed. These factors were chosen with the test images of
version 1.4.0.

## How findings are put together

Nothing in this section changes a result. Levels, kinds, limits and measured values are the same with and without it.

**Groups.** Findings are shown under six headings that follow from their kind and result: confirmed, direct observations, statistical
observations, estimates, inconclusive and nothing found. Mixed pixel tests and checks without a result are inconclusive.

**Lines of evidence.** The overview counts what is separate, not how many tests agree:

| Line | What counts as this one line |
| --- | --- |
| Pixel statistics | All five pixel tests. Replaced bits and data in order read the same estimates, chi-square needs the support of sample pairs and replaced bits, and sample pairs need replaced bits |
| Content read from the pixels | STEGOMINE payloads and readable data at any position |
| Repetition | Repeated bits |
| File structure | Everything found in the file outside the picture |

There is no score, and rates are never multiplied, because that would need independent tests. The overview also names what does
not fit together, what was not examined, and the known limits of the pixel tests.

**Reasons.** Every mixed result and every missing result names at least one reason, with the plane, channels and rows where it is known:

| Reason | Meaning | Examples |
| --- | --- | --- |
| Speaks against it | The picture or another check contradicts an alarm | Areas of one color, few colors, no impossible colors, bits that follow from higher bits, ordered dithering, an estimate that disagrees |
| Incomplete | Only some of the needed signs are there | One channel, some rows, colors that gather in parts of the picture |
| Not counted | A part of an alarm is dropped, and the rest stays | One channel of a plane that follows from higher bits |
| Not suitable | The check cannot say anything here | Color palette, too few pixels, almost gray, resized or recolored, unreadable pixel section |
| No tested limit | Measured, but nobody tested which values are unusual | Transparency |

**Related findings.** Two findings are linked when both read the same measurement, when one needs the other, or when they **may come from the
same data**: they point to the same plane, channel and pixels. Of data with an unknown size only the start is compared, and of repeated bits the up to 20
listed places. Scattered payloads are compared by plane and channel only. When something was read and an alarm points elsewhere, the overview
says that the alarm is not explained by it. Hidden data in one plane can raise alarms in the planes beside it, and STEGOMINE
does not say which plane is the right one.

**A confirmed header** is not confirmed content: only recovery checks that. **A complete file** has confirmed content, but not a known purpose.

## Results

- **Confirmed:** a valid STEGOMINE header was read. Its signature, checksum and every field match.
- **Suspected hidden data:** the file holds bytes that do not belong to the picture, such as data
  after the image, nonstandard sections, readable data in the pixels or a damaged STEGOMINE header. They may be harmless.
- **Statistical anomaly:** a measurement is unusual. It does not prove hidden data, and its value
  is not the probability that data is hidden.
- **Mixed signals:** only part of the evidence points to a change, or something speaks against it. The summary says "No
  alarm, but some checks are inconclusive" and names them. Many ordinary images give this result.

Finding nothing does not show that an image is free of hidden data.

## Entropy

Shannon entropy, `-Σ p·log2(p)`, of the 256 pixel values in a channel. The maximum is 8 bits.
For each bit plane, eight neighboring bits are packed into a byte and the same formula is used.
Compressed or encrypted data gives a packed entropy near 8, but so does camera noise.

## Bit planes

For each channel and bit, the workspace shows the share of ones and the share of horizontal
neighbors whose bits differ. Random bits differ about half the time.

## Replaced bits by plane

Weighted stego-image analysis of Fridrich and Goljan (2004), with the pixel filter, weights and bias
correction of Ker and Böhme (2008). It covers planes 0 to 5 of each channel.

1. Each pixel is predicted from its eight neighbors: half the sum of the four at its sides, minus a
   quarter of the sum of the four at its corners.
2. A replaced bit pushes the pixel away from its prediction, up when the bit is now 1 and down when it
   is now 0. The signed distance, times 2 and divided by the step of the plane (`2^plane`), is
   averaged over the image.
3. Pixels in smooth areas count more. The weight is `1 / (c + v)`, where `v` is the variance of the
   eight neighbors and `c` is 5, or `0.75 · 4^plane` when that is larger. Variances are sorted into 36
   classes, three for each doubling.
4. Replaced neighbors disturb the prediction, above all in higher planes, where neighbors often have
   the same bit. With a share `p` replaced and an agreement `A` between neighbors, the average is
   `p + p(1 - p)A`. The agreement is measured and `p` is solved from this.

Pixels within two steps of black or white are left out, because they can only move one way.

The published method covers plane 0. The larger constant in the weight and the use in higher planes
are extensions made and measured here.

- **Anomaly:** two channels of a plane are above the limit, or one channel of planes 0 to 4 is above
  twice the limit.
  The limit is 3%, or more for small and noisy images: `√(0.03² + (1.5 · standard error)²)`. The
  estimate must also be above it without the rows that stand out most.
- **Mixed signals:** the plane is above the limit only because of some of its rows, or only one
  channel of plane 5 is above twice the limit.
- **No result:** nearly every pixel is black or white, or the image is so small or noisy that the
  standard error is above 25%.
- **Strength:** scattered data and full planes, also in planes 1 to 5.
- **Weakness:** drawings and repeated patterns can give false alarms. The correction assumes
  that pixels are replaced independently. STEGOMINE's own scattered placement is a regular pattern, so
  estimates in planes 3 and above can be 10 points or more from the truth when a quarter or more of
  the plane is filled.

## Data stored in order

The same estimate for 64 strips of rows. Every run of strips is compared with the rest of the image,
and the run with the largest difference in standard errors is kept. When it has at most 4 strips, is more
than 4 standard errors away and at least 10 points higher than the rest, these strips and one on each side
are measured again in quarters. So data that fills only a part of a strip is noticed too.

- **Anomaly:** in two channels, more than 50% of the bits look replaced inside the run and less than
  50% outside, the difference is above 5 standard errors, and the two runs share more than half of
  their rows. One channel alone needs 70% inside, under 30% outside and 12 standard errors.
- **No result:** too few rows can be compared.
- **Strength:** data that fills rows one after the other, from any starting row. The end of the run
  shows about how much was stored.
- **Weakness:** pictures put together from different sources.

The **In order** tab draws the estimate from the top of the image to the bottom and marks these rows.

## Chi-square test

The pairs-of-values test of Westfeld and Pfitzmann (1999). Overwriting lowest bits evens out the
counts of values `2i` and `2i + 1`. With `n` the count of value `2i` and `e` the mean of the pair:

```
χ² = Σ (n - e)² / e        degrees of freedom = pairs used - 1
```

Pairs with a mean under 5 are skipped, and at least 16 pairs are required. The p-value is
calculated for 24 growing parts of the image, starting at the top left. There is no result for
parts under 10,000 pixels, where the test cannot reject anything.

- **Anomaly:** p above 0.95 for some part in every channel, and a sample pair estimate of at least
  40% of the size of that part. The estimate of replaced bits in plane 0 must be above its limit too.
- **Mixed signals:** p above 0.95, without all of this agreement.
- **Strength:** data stored in order from the top left.
- **Weakness:** misses small scattered payloads. Smooth scenes can have even pairs naturally.

## Sample pair analysis

The method of Dumitrescu, Wu and Wang (2003), on horizontal and vertical neighbors. It estimates
the share of pixels whose lowest bit was replaced. Small images give less precise estimates, so
the threshold is `50 ÷ √pixels`, kept between 5% and 25%.

- **Anomaly:** the estimate is above the threshold in every channel, and the estimate of replaced bits
  in plane 0 is above its limit or has no result.
- **Mixed signals:** only part of this is true. Ordinary JPEG compression often gives this result.
- **Strength:** scattered data.
- **Weakness:** often has no solution when nearly every lowest bit was replaced, and is less
  accurate for data stored in order.

## Colors that JPEG cannot produce

JPEG files store brightness and two color differences as whole numbers. Converting them to red, green and
blue gives only about a quarter of all 16.8 million colors. So a picture that was opened from a JPEG file
and saved as PNG holds none of the other colors, called impossible here. A program that changes single
values creates them at once, whether it replaces bits or adds and subtracts 1 (LSB matching), and in any
bit plane.

The table of possible colors follows ITU-T T.871 and allows an error of 0.02 before rounding, because
decoders calculate with slightly different constants. Pixels with a value of 0 or 255 are left out.
The check looks at how the impossible colors are distributed:

- **Ordinary:** there are fewer than 8.
- **Anomaly, scattered:** at most 45% of the pixels that are not gray have such colors, and their share is
  about the same in all parts of the picture.
- **Anomaly, in order:** nearly all of them lie in one run of pixels in reading order, which ends within a
  row, or whose tint is less regular than that of the rows nearby. A strip that was blurred or
  brightened ends at the side of the picture and keeps a regular tint.
- **Mixed signals:** they lie in parts of the picture, as after editing.
- **No result:** more than 45% have such colors, so the picture did not come unchanged from a JPEG file. Also
  when it is almost gray, because every gray is possible, or has under 5,000 pixels to check.
- **Strength:** very small amounts of changed values, and the only test for LSB matching and for planes 6
  and 7.
- **Weakness:** works only for pictures that kept their exact pixels since they were opened from a color JPEG
  file. After resizing, recoloring or sharpening, and for photographs that never were JPEG files, there is
  usually no result. It also misses LSB matching that uses half of the pixels or more, and programs that
  choose only possible colors. A few decoders calculate less exactly: pictures opened with FFmpeg, Go or
  jpeg-js usually give no result or mixed signals.

The check shows that values were changed after the picture was opened from JPEG. It does not show why. Drawing
or retouching single pixels has the same effect.

## When the picture speaks against an alarm

Texture, drawing programs and noise can raise the estimates above without hidden data. Several checks compare
an alarm of these four tests with the picture itself. An alarm that they contradict becomes **Mixed signals**,
and the finding names the reason.

- **Areas of one color:** replaced bits are visible at once where a tile of 4 by 4 pixels had a single value.
  With a share `p` of replaced bits, `1 - (1 - p/2)^16` of these tiles then hold a second value that differs only
  in this plane. The alarm is withdrawn when less than an eighth of that is found, with an allowance for
  chance, among at least 40 tiles. For data in order, this must hold in 80% of the rows of the run.
- **Colors of a JPEG file:** when the picture was opened from a JPEG file and has none of the impossible colors
  described above, no value was changed. At least half of the pixels must be free of the values 0 and 255.
- **At most 256 colors:** coarse steps between few colors look like replaced bits. Real data creates pairs of
  colors that differ in one bit. The alarm is withdrawn when less than 30% of the colors have such a twin.

The price: data is reported only as mixed signals when a program avoided the areas of one color, or chose only
colors that JPEG can produce. A few pictures with small payloads also change from an alarm to mixed signals.

### Bits that follow from the picture

Hidden data replaces bits by others that do not follow from the picture. So pixels that agree in everything else must
then often differ in the suspicious bit: in half of all pairs when every bit was replaced, and less often for less data.
STEGOMINE checks this for each plane and channel that an alarm names (`surroundings.py`). It only looks at pictures with
an alarm, and can only weaken it.

1. **A filled plane:** the higher bits of a pixel decide the suspicious bit everywhere, without one exception. This is so
   in pictures that were stored with 16-bit color, where the lowest bits are a copy of the highest ones. No data is there.
   When data in order is reported in such rows, but the plane has exceptions in other rows, the alarm stays.
2. **A filled plane with exceptions:** in one of the other three low planes fewer than 0.1% of the pairs differ. Something
   changed bits after the plane was filled, or data lies next to a filled plane, so the alarm stays as it is.
3. **The comparison of surroundings, switched off:** pixels are grouped by their own higher bits, by those of the 8 pixels around them, and by both
   and the place in a 4 by 4 pattern. An alarm is contradicted when the pixels of a group differ in less than 40% of the
   pairs that the estimated amount of data requires. It is not used when 256 or fewer colors remain without the
   suspicious planes. STEGOMINE does not use this step at present, because it lost one large payload in a test. See
   [Fewer false alarms](benchmark-1.6.0-alarms.md).
4. **Ordered dithering:** the lowest plane that holds the picture looks random after such a reduction of colors, but the
   place in a pattern of 8 by 8 pixels decides part of it.

An alarm stays when the rest of its planes and channels still meets the rule of its test. The finding then names what was
not counted. Otherwise it becomes mixed signals. The chi-square test and the sample pair analysis still need two channels,
but one is enough when the planes of all others are filled and so cannot hold data.

**Limits.** Data in the lowest stored plane of a picture with ordered dithering cannot be told apart from the dithering.
Large places are read in blocks of rows, about 1 megapixel in all. The checks do not touch the searches for readable
text and repeated bits, and not the test for colors that JPEG cannot produce.

### Estimates for higher bit planes (experimental)

For bits 1 to 7, STEGOMINE ignores the bits below the examined one and applies the same calculation.
The API and JSON reports give these values as `plane_pair_estimates`. They have no threshold and never
cause a finding. The findings above use the more exact estimate of replaced bits.

## Evaluation

In a test with 5,370 ordinary images made from 2,211 pictures, 0.8% showed a statistical anomaly although
nothing was hidden. Screenshots had 7.1% and artwork 4.1%. With other pictures, the same rules gave 1.2%, and 21.7% in
artwork, so the rate depends much on the collection. LSB matching with 1% of the values was found in 98% to 100% of the
photographs that came unchanged from a JPEG file, and in none of those that were resized, recolored or reduced. The rules
were fixed before these pictures were measured. The new checks against the picture change nothing in this test, which has no pictures with reduced colors.

[Detection benchmark](benchmark.md) has the full results, the method and the weak groups.

## Comparison

- **MSE:** mean squared difference over all RGB values.
- **PSNR:** `10·log10(255² / MSE)` in decibels. Infinite for identical pixels.
- **SSIM:** Wang and others (2004), with an 11 × 11 Gaussian window, σ = 1.5, averaged over the
  three channels without the 5-pixel border. There is no result when a side is under 11 pixels.
- **By channel:** MSE, PSNR and SSIM of red, green and blue on their own.
- **Changed pixels view:** marks every pixel that differs, however small the change.
- **Amplified view:** the absolute difference in each channel, multiplied by the largest whole
  number that keeps every value within 255.

## Images with a color palette

A palette image stores up to 256 colors and one number per pixel. Neighboring colors then differ in large
steps, which looks like replaced bits. In a check with ordinary photographs, reducing them to 256 colors
raised the false alarms from 4.0% to 23.8% for small photographs, from 0.8% to 14.4% for large ones and from
18.2% to 26.3% for artwork.

So the five pixel tests give **No result** for palette images and say why. Histograms, bit planes, the search
for readable data and all file checks still apply. If they find nothing, the summary says "Pixels not
examined" instead of "Nothing unusual found". A picture that was reduced to 256 colors and then saved as RGB
is still examined, but its few colors can withdraw an alarm, as described above.

## Transparency

For images with transparency the analysis gives a histogram, the shares of opaque, partly transparent and
fully transparent pixels, the entropy, and the figures of each bit plane. It also counts the colors that
fully transparent pixels store, because these are never shown.

The finding always says **No result**. Ordinary images use this channel in very different ways, and no limit
has been tested. One ordinary artwork uses only the values 254 and 255, which would look like data in the
lowest bit. Look at the channel in the viewer to judge it. Readable data in the channel is still found by the
search below.

## Readable data in a common layout

Many programs store data without encryption, in order from the first pixel. The search reads the first 512
bytes in 261 layouts, or 417 when the image has transparency:

- by rows and by columns
- channels RGB, BGR, R, G and B, and with transparency also RGBA, ABGR and A
- each single plane, planes 1 and 0 in both orders, the lowest three, the lowest four and all eight
- the highest or the lowest bit of a byte first
- RGB in plane 0 with a ninth bit after each byte that marks the end, which stepic uses

A layout counts when a known file signature starts at byte 0, 4 or 8, or when it starts with readable
text. Short signatures need more proof, such as the second header of a Windows program. Text is recognized in
one of these ways:

- **Pairs of characters:** some characters follow each other often in language, code and data, but rarely in the
  bits of a picture. Each pair adds or subtracts points from a fixed table of 98 by 98 characters, and counts
  once. The table was made from texts and pictures that are in no test set. Text needs 20 points, which takes
  about 10 to 20 characters.
- **Other scripts:** letters such as é, Ж or 中 are read as UTF-8 and add points when they belong to one script. Such
  text needs 25 points.
- **Whole JSON:** an object or list of at least 8 characters that can be parsed, reported as "JSON data"
- **Base64 and hexadecimal:** at least 12 characters, 8 of them different, and none that makes up more than 30%. Such
  text looks random, so it counts only in planes 0 and 1 and in the lowest three together.
- **Size in front:** 8 characters or more, when their exact size is stored before them

Text counts in every layout except all eight planes together, which are the plain color values. Encrypted and
compressed data have no such pairs and are not recognized.

The result has three strengths, and the wording keeps them apart:

- **Complete file:** the whole ZIP, PNG or gzip file is there and its own checksums match
- **Recognized start:** only the first bytes match a known type
- **Readable text:** the start reads like text, which can happen by chance

**Results.** Texts from real files were hidden in the lowest bit of red, green and blue, from the first pixel and with
random data behind them. Neither the texts nor the pictures were used to make the rules, and they were measured once.

| Text, 40 characters | 1.4.0 | 1.5.0 |
| --- | --- | --- |
| Prose, short messages | 100%, 99% | 100%, 100% |
| Python, JavaScript, C, Go | 82%, 72%, 84%, 74% | 100% each |
| JSON files, JSON messages | 7%, 8% | 98%, 100% |
| HTML, XML, YAML, CSV | 60%, 53%, 88%, 69% | 100%, 98%, 100%, 99% |
| Text in other scripts | 2% | 100% |
| Base64, hexadecimal | 100%, 100% | 100%, 100% |
| Compressed or random bytes | 0% | 0% |

Without hidden data, 1 of 8,124 pictures had a false find, a small icon. With 1.4.0 there were 3. The results hold for
these kinds of text and layouts. The [benchmark](benchmark.md) lists them by length, layout and kind of picture.

**What is missed.** Texts of 12 characters are found less often, above all JSON files and XML with 70% and 78%. Long runs
of letters without words, such as DNA and protein sequences, are missed more often than by 1.4.0. Encrypted data,
compressed data without a signature, and scattered data are not found. Text that starts
further into the image is the task of the next search. Any layout can still be read by hand in Extract.

## Readable text at another position

Text can also start anywhere else: behind other data, in the middle of the picture or at a bit that no byte boundary
explains. This search takes every bit of a layout as a possible start. It runs after the search above and never
changes its results. A text that is already listed there, or that belongs to a STEGOMINE payload, is not listed again.

- **Layouts:** by rows and by columns, channels RGB, BGR, R, G and B, each single plane, planes 1 and 0 in both orders and
  the lowest three, with the highest or the lowest bit of a byte first. Transparency is searched in single planes.
- **Ordinary text, code and data:** the same table of character pairs as above. A picture has millions of possible starts, so
  chance has more tries. Such text therefore needs 30 points instead of 20, which takes about 15 to 40 characters.
- **Other scripts:** at least four letters of two bytes or three letters of three bytes in a row mark a place to look at. Letters such
  as é and Ж need 35 points. Letters such as 中 need 55, because the patterns of pictures with few colors can look like them.
- **Base64 and hexadecimal:** at least 40 characters in a row with hardly any repeated pair
- **Large pictures:** each doubling above 1 megapixel adds one point to the limits.

Other scripts, Base64 and hexadecimal are looked for only in planes 0 and 1 and in the lowest three together.

The result names the layout, the pixel and the length, with the strength "Readable text". It raises the finding "Readable
text at another position", which is only an observation: text can get into a picture without any intent to hide it.

**One piece only.** This search finds text whose characters follow each other without a gap. It is no search for scattered or
repeated data, and the result says nothing about either. The next search looks for repeated data. If a text is repeated, the finding can show one long text,
and remains of it in other layouts. Scattered
text, text with regular gaps and random data that repeats are not found.

**Results.** On pictures and texts that made no rule, ordinary text in one piece was found in 99.2% of the tests with 40 characters or more,
in 87% with 24 and in 65% with 16. The position, channel and plane made no difference. Of 6,997 unchanged pictures, 5 reported
a text. See [Text at any position](benchmark-1.6.0-text.md).

**What is missed.** Short texts under 40 characters are found less often. Random characters that happen to be readable
directly before or after a text are shown as part of it. All eight planes together and the lowest four are not searched,
and neither are compressed and encrypted data, files and long runs of letters without words.

## Repeated bits

Some programs write their data again and again, to fill the picture or to survive damage. Equal copies can be found without
knowing what they hold, so this also works for encrypted and compressed data. Encryption does not hide that the same bytes
were stored twice.

- **Layouts:** planes 0 to 4, each in all three channels together, in red, green and blue alone, and in every combination that
  shows the same distance. The analysis reads by rows. **Search common layouts** in Extract also reads by columns.
- **How copies are found:** a short pattern marks about one place in 64, and the 64 bits behind each mark are compared. Equal ones
  give the distance between two copies. Then the unbroken row of equal bits with this distance is measured.
- **How pictures that repeat are left out:** in tiles, textures and copied parts, the whole colors repeat. So a place only counts
  when the higher bits of both values differ while the bits of the plane are the same. Each pair of values counts only a few
  times. Differences that are always the same, as in a part that was made lighter, count little, and so do bits that follow
  from the higher ones. A find needs 100 points, about one for each bit.
- **Images with a color palette** give no result. The same few colors return all over the picture, and their bits with them.
- **Result:** the channels, the plane, the length and number of copies, and the first and last pixel of up to 20 places. The start
  can be a few pixels early, because the bits in front of the data can be equal by chance.

The finding "Repeated bits" is only an observation. **Repeated bits do not prove hidden data.** Watermarks, overlaid or copied
parts and editing programs can leave them too. Pictures that a formula draws, such as `x * y` or `x + 3 * y` with values that start
again at 0, can also raise this finding, because their low bits repeat sooner than their colors. No picture of the
development sets did.

**What is not found:** data that is stored once, scattered data, copies with a regular gap between the bits, such as every second
value, and data in the transparency channel or in planes 5 to 7. Blocks under 64 bytes, two copies of a short block, pictures with few
colors and areas of one color are found less often. Damaged copies are found as long as rows of more than 64 bits are left
unchanged.

**Results.** On pictures that made no rule, 88.3% of repeated blocks of 64 bytes or more were found: at least 99.4% in photographs, 94.1% in
artwork, 76.7% in screenshots, 71.0% in clip art and 50.0% in dithered pictures with web colors. None of 6,760 unchanged pictures had a wrong find. In
pictures with 16-bit color that hold data stored once, 2.2% wrongly showed repetition. See [Repeated data](benchmark-1.6.0-repeats.md).

## File contents

The PNG structure is listed section by section. Text, Exif, time, gamma, color profile name and
pixel density are read. Compressed text is expanded to at most 1 MB and shown up to 4,000
characters.

Five checks look for bytes that viewers do not show. They compare the file with the PNG standard, so they
are exact and use no estimates. Bytes that are found are measured, compared with common file signatures
and previewed in hexadecimal. They are never opened.

| Finding | What it covers | Level |
| --- | --- | --- |
| Bytes behind the compressed pixels | Bytes in the `IDAT` sections after the compressed data has ended | Suspected |
| Pixel data below the last row | More expanded bytes than the width and height need, also in interlaced images | Suspected |
| Data after the end of the image | Bytes after the `IEND` section | Suspected |
| Content of standard PNG sections | Unreadable text, bytes behind compressed text or a color profile, sections with a wrong size | Suspected |
| | Valid sections above 64 KB in total, or repeated although allowed once | Mixed signals |
| Nonstandard PNG sections | Sections outside the PNG standard | Suspected |

- **Limits:** reading stops 16 MB behind the picture, and the finding then says "more than". When the
  compressed data has no proper end, the first two checks give no result.
- **Weakness:** readable text is not questioned, so Base64 text in a small text section looks ordinary.
  Unused palette entries are not checked.
- **False alarms:** measured on 8,968 different PNG files, 139 of them from the benchmark and the others
  from program icons and pictures on a Linux system. None raised the first three findings, and none had
  unsuitable bytes in a standard section. Two wallpapers store Exif data twice (mixed signals), and seven
  have a small nonstandard section. Repeat it with `python -m tools.check_files FOLDER` from `backend`.
  Those two files are the reason why repeated sections give only mixed signals.

## Reports

Reports use the same results that the workspace shows. HTML reports are single files that load
nothing from outside and run no scripts. JSON reports hold every figure, including the full
histograms. Neither includes payload contents or passwords. Reports do include filenames and
image metadata, which can hold personal details such as a location.
