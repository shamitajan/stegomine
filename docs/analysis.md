# Analysis methods

Every analysis reads the decoded pixels as RGB, 8 bits per channel. Transparency is ignored.
Results are indicators. None of them proves that an image does or does not hold hidden data.
The one exception is a valid STEGOMINE header, which identifies a STEGOMINE payload directly.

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

- **Closer look:** p above 0.95 for any part.
- **Mixed signals:** the same, but the sample pair estimate is under 40% of the size of that part.
- **Strength:** data stored in order from the top left.
- **Weakness:** misses small scattered payloads. Smooth scenes can have even pairs naturally.

## Sample pair analysis

The method of Dumitrescu, Wu and Wang (2003), on horizontal neighbors. It estimates the share of
pixels whose lowest bit was replaced.

- **Closer look:** an estimate above 10% in any channel.
- **Strength:** scattered data.
- **Weakness:** often has no solution when nearly every lowest bit was replaced, and is less
  accurate for data stored in order.

## How often the indicators are wrong

Both thresholds were chosen with 26 ordinary sample images, mostly public test photographs, and
the same images with random data added to the lowest bits of all three channels. The table counts
images with at least one "closer look" from these two tests.

| Lowest bits replaced | Images flagged, of 26 |
| --- | --- |
| None | 6 (false alarms) |
| 5%, scattered | 10 |
| 10%, scattered | 25 |
| 25%, scattered | 26 |
| 5%, in order | 19 |
| 10%, in order | 25 |
| 50%, in order | 26 |

The thresholds were tuned on these same images, so other images will probably give worse results.
Only lowest-bit replacement was tested. Other hiding methods were not.

## Comparison

- **MSE:** mean squared difference over all RGB values.
- **PSNR:** `10·log10(255² / MSE)` in decibels. Infinite for identical pixels.
- **SSIM:** Wang and others (2004), with an 11 × 11 Gaussian window, σ = 1.5, averaged over the
  three channels without the 5-pixel border. There is no result when a side is under 11 pixels.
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
