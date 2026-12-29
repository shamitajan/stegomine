# Analysis methods

Every analysis reads the decoded pixels as RGB, 8 bits per channel. Transparency is ignored.

## Three kinds of result

- **Confirmed:** a valid STEGOMINE header was read. Its signature, checksum and every field match.
- **Suspected hidden data:** the file holds bytes that do not belong to the picture, such as data
  after the image, nonstandard sections or a damaged STEGOMINE header. They may be harmless.
- **Statistical anomaly:** a measurement is unusual. It does not prove hidden data, and its value
  is not the probability that data is hidden.

Finding nothing does not show that an image is free of hidden data.

## Entropy

Shannon entropy, `-Σ p·log2(p)`, of the 256 pixel values in a channel. The maximum is 8 bits.
For each bit plane, eight neighboring bits are packed into a byte and the same formula is used.
Compressed or encrypted data gives a packed entropy near 8, but so does camera noise.

## Bit planes

For each channel and bit, the workspace shows the share of ones and the share of horizontal
neighbors whose bits differ. Random bits differ about half the time.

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
  40% of the size of that part.
- **Mixed signals:** p above 0.95, without agreement from every channel and the estimate.
- **Strength:** data stored in order from the top left.
- **Weakness:** misses small scattered payloads. Smooth scenes can have even pairs naturally.

## Sample pair analysis

The method of Dumitrescu, Wu and Wang (2003), on horizontal and vertical neighbors. It estimates
the share of pixels whose lowest bit was replaced. Small images give less precise estimates, so
the threshold is `50 ÷ √pixels`, kept between 5% and 25%.

- **Anomaly:** the estimate is above the threshold in every channel.
- **Mixed signals:** it is above the threshold in only some channels. Data hidden in one channel
  gives this result, but so does ordinary JPEG compression.
- **Strength:** scattered data.
- **Weakness:** often has no solution when nearly every lowest bit was replaced, and is less
  accurate for data stored in order.

### Estimates for higher bit planes (experimental)

The published method covers only the lowest bit, and so do both findings above. For bits 1 to 7,
STEGOMINE ignores the bits below the examined one and applies the same calculation. The API and
JSON reports give these values as `plane_pair_estimates`, and the Playground shows them before and
after. They have no threshold and never cause a finding. See [the measurement](#bit-plane-estimates).

## Evaluation

The rules were set with one part of an image collection and measured on another part that was not
used before. The measured part has 408 images:

- 300 small photographs (about 0.08 megapixels) from the TensorFlow flower collection, all JPEG
- 108 wallpapers from Ubuntu packages, mostly JPEG and usually several megapixels. Images above 4
  megapixels were cropped

STEGOMINE hid random data in the lowest bit of all three channels. The table counts images with an
anomaly in either test. The first row is false alarms. The others are correct detections.

| Lowest bits used | Small photographs | Wallpapers | Together |
| --- | --- | --- | --- |
| None | 41 of 300 (14%) | 7 of 108 (6%) | 48 of 408 (12%) |
| 1%, scattered | 43 (14%) | 9 (8%) | 52 (13%) |
| 5%, scattered | 51 (17%) | 57 (53%) | 108 (26%) |
| 10%, scattered | 95 (32%) | 105 (97%) | 200 (49%) |
| 25%, scattered | 290 (97%) | 108 (100%) | 398 (98%) |
| 50%, scattered | 300 (100%) | 108 (100%) | 408 (100%) |
| 100%, scattered | 299 (100%) | 108 (100%) | 407 (100%) |
| 1%, in order | 43 (14%) | 47 (44%) | 90 (22%) |
| 5%, in order | 77 (26%) | 78 (72%) | 155 (38%) |
| 10%, in order | 157 (52%) | 98 (91%) | 255 (62%) |
| 25%, in order | 285 (95%) | 108 (100%) | 393 (96%) |
| 50%, in order | 299 (100%) | 108 (100%) | 407 (100%) |
| 100%, in order | 300 (100%) | 108 (100%) | 408 (100%) |
| 10% of blue only, in order | 42 (14%) | 7 (6%) | 49 (12%) |
| 10%, scattered, 2 bits | 82 (27%) | 90 (83%) | 172 (42%) |

What this means:

- An anomaly on its own says little. About one ordinary image in eight has one.
- Payloads under about 10% of capacity are usually missed in small images.
- Data in a single channel is not reported as an anomaly more often than an unchanged image. It
  can only appear as mixed signals.
- The STEGOMINE header was found in every image that had a payload, and in none that did not.

A generated set of 40 images with flat colors, gradients, noise, patterns and text, from 16 × 16 to
1600 × 900 pixels, gave 7 false alarms (18%). Artificial images break the assumptions of both tests.

Not covered: photographs that were never compressed, other hiding methods, and payloads from other
tools. Results for those may differ. Repeat the measurement with your own images:

```bash
cd backend
.venv/bin/python tools/evaluate_detection.py photos=/path/to/images
```

On Windows, use `.venv\Scripts\python.exe`.

### Bit plane estimates

The experimental estimates were measured on 447 images: 300 of the small flower photographs and 147
wallpapers from 13 Ubuntu packages. Nothing was adjusted to these images. Scattered data filled part
of one plane in all three channels. Each value is the middle one of the three channels.

| Plane | Photographs: unchanged, 95% are below | 25% filled, typical | 25% filled, above the 95% mark | Wallpapers: unchanged, 95% are below | 25% filled, typical | 25% filled, above the 95% mark |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 54.4% | 28.9% | 23 of 300 | 8.7% | 28.3% | 145 of 147 |
| 1 | 37.0% | 27.6% | 50 of 300 | 5.0% | 28.6% | 146 of 147 |
| 2 | 24.5% | 27.4% | 217 of 300 | 5.0% | 28.9% | 147 of 147 |
| 3 | 14.6% | 26.8% | 300 of 300 | 4.9% | 29.2% | 147 of 147 |
| 4 | 11.4% | 26.1% | 300 of 300 | 3.9% | 29.3% | 147 of 147 |
| 5 | 10.0% | 26.2% | 300 of 300 | 4.8% | 29.3% | 147 of 147 |
| 6 | 10.4% | 26.4% | 299 of 300 | 5.2% | 29.6% | 147 of 147 |
| 7 | 13.0% | 26.9% | 300 of 300 | 3.6% | 29.5% | 147 of 147 |

- The estimate follows the hidden amount, but is usually a little too high.
- In the lowest planes of small photographs, some unchanged images give very high values. Compare with
  the original instead of judging one value.
- The 40 generated images were less reliable. Some unchanged ones gave more than 90% in plane 7, and up
  to 10 of 40 gave no result.

Repeat the measurement by adding `--planes` to the command above.

## Comparison

- **MSE:** mean squared difference over all RGB values.
- **PSNR:** `10·log10(255² / MSE)` in decibels. Infinite for identical pixels.
- **SSIM:** Wang and others (2004), with an 11 × 11 Gaussian window, σ = 1.5, averaged over the
  three channels without the 5-pixel border. There is no result when a side is under 11 pixels.
- **By channel:** MSE, PSNR and SSIM of red, green and blue on their own.
- **Changed pixels view:** marks every pixel that differs, however small the change.
- **Amplified view:** the absolute difference in each channel, multiplied by the largest whole
  number that keeps every value within 255.

## File contents

The PNG structure is listed section by section. Text, Exif, time, gamma, color profile name and
pixel density are read. Compressed text is expanded to at most 1 MB and shown up to 4,000
characters. Bytes after the end marker are measured, compared with common file signatures and
previewed in hexadecimal. They are never opened.

## Reports

Reports use the same results that the workspace shows. HTML reports are single files that load
nothing from outside and run no scripts. JSON reports hold every figure, including the full
histograms. Neither includes payload contents or passwords. Reports do include filenames and
image metadata, which can hold personal details such as a location.
