# Algorithm Playground

The Playground hides one payload in copies of your image with several configurations. It then
compares the copies with each other and with the original. Use it to see how settings affect
capacity, image quality and the results of five statistical tests.

It works on the original image that is open in the workspace. That image is never changed.

## Algorithm and settings

There is one hiding algorithm, bit replacement: payload bits replace chosen bits of the color values.
These settings vary it:

| Setting | Choices |
| --- | --- |
| Color channels | Any combination of red, green and blue |
| Bit planes | Any 1 to 4 of the 8 planes. Plane 0 is the lowest bit, and plane 7 changes a value by 128 |
| Placement | Sequential, from the top left, or scattered across the image |
| Seed | 16 hexadecimal digits. Decides the scattered positions and the test data |

**Add a set** adds ready-made configurations:

| Set | Configurations |
| --- | --- |
| Placement | Sequential and scattered, both in the lowest bit |
| Bit depth | The lowest 1, 2, 3 and 4 bits |
| Channels | All channels, then red, green and blue alone |
| Single bit planes | Each of the 8 planes alone |

A run holds up to 12 configurations. Two equal ones are not accepted.

## Payload

- **Test data:** random-looking bytes made from the seed. The same size and seed always give the same
  bytes, so other people can repeat your run without receiving a file from you.
- **Message or file:** your own content, up to the same limits as in Hide.

Experiments do not encrypt, because encryption uses new random values each time and no result could
be repeated. Do not share an opened result that holds private content. Use **Hide** with a password
for that.

## What happens during a run

1. The original is measured once. This is the first row of the results.
2. Each configuration runs on its own, one after the other. STEGOMINE hides the payload, reads it back,
   compares every byte, and measures the new image.
3. The new image is discarded. Only its figures and a hash of its pixels are kept in memory.

A configuration that is too small for the payload is marked and skipped. **Stop** ends the run and
keeps the finished rows. The results disappear when you close the image, start another run or stop
STEGOMINE, so export what you want to keep.

Time depends mostly on the number of pixels. Twelve configurations took 2 seconds on a 0.24
megapixel image and about 75 seconds on a 24 megapixel image, on a Linux system with 4 processor cores.
Other computers will differ.

## Reading the results

| Column | Meaning |
| --- | --- |
| Used | Share of the capacity that the payload fills |
| PSNR, SSIM | How close the image is to the original. Higher is closer |
| Replaced bits, In order, Chi-square, Sample pairs, JPEG colors | Result of each [statistical test](analysis.md) |
| Recovered | "Verified" means that every byte came back and the digest was valid |

Choose a row to see its details beside the figures of the original. **Chart** compares image quality
with the highest estimate of replaced bits in planes 0 to 5, and **Histograms** shows the selected
result over the original.

**Open as stego image** makes the selected image again, checks that its pixels are the measured ones,
and opens it in the workspace. You can then compare, analyze, extract or download it. Opening another
result replaces it.

Below **Before and after**, each test that is not ordinary shows its [kind of evidence](analysis.md#kinds-of-evidence), the
[reasons](analysis.md#how-findings-are-put-together) for a mixed or missing result, related tests, and how many ordinary images had the same
result. A note marks results that the original already had. The five tests read the same pixels and count as one line of evidence. The clearest alarm also shows a rough size range, which you can compare
with the payload you hid.

### What the results do not tell you

- **Files, readable content and repeated bits are not searched here.** Open a result as a stego image and analyze it for that.
- **An ordinary result does not mean that hidden data cannot be found.** The tests are indicators, and
  other methods exist. The Playground never calls a configuration safe or undetectable.
- **Only the check of JPEG colors can notice data in planes 6 and 7,** and it needs a picture that came from
  a JPEG file. Chi-square and sample pairs read only plane 0. The results say which configurations are affected.
- **Estimates are not exact.** Drawings and some small photographs give high values without hidden data.
  Compare before with after instead of judging one number. See
  [the measurements](benchmark.md).
- **An unusual original stays unusual.** If the first row already shows an anomaly, the same result in
  another row says little.
- **Times are from one run.** They vary with other programs and the first use.

## Export and repeat

**Export** saves the finished rows:

| Format | Use |
| --- | --- |
| HTML | For reading and printing. One file without scripts or outside content |
| JSON | For other programs, and for repeating the experiment |

Both contain the image name and hash, settings, seeds and figures. They never contain an image, the
payload or the name of a payload file. With your own message or file, hashes of the payload and of the
results are left out unless you choose **Include fingerprints**, because they let others check a guess.
Someone who also has the original image could still test guesses of a short message against the figures.

To repeat an experiment, choose the JSON file under **Repeat an experiment**, open the same original
image and press **Run**. With your own payload, enter the same message or choose the same file first.
STEGOMINE then says "Same result" or lists each figure that differs. Times are not compared.

**Files from older versions.** Files from 1.1.0 to 1.5.0 open and repeat too, and are compared by the figures they hold:

- **Recorded results in this file** shows the results exactly as the older version stored them, with its version and date.
- **Recorded and recalculated** shows both side by side for the selected configuration after a run.
- A result whose level or place differs only because the rules of a test have changed is listed separately, and not as a different figure. Version 1.6.0
  judges [filled planes and ordered dithering](analysis.md#bits-that-follow-from-the-picture) differently from 1.5.0.
- Your file is only read, never changed. An export after the repetition holds the new results only, so keep the old file.

Version 1.6.0 writes file version 4, which also holds the reasons, related tests, values with their limits, and the known limits of the tests. Older
versions of STEGOMINE cannot open it.

**File size.** Sizes are counted in MiB (1 MiB = 1,048,576 bytes), not in MB (1,000,000 bytes).

| | Size |
| --- | --- |
| Largest file that STEGOMINE opens | 2 MiB (2,097,152 bytes) |
| Acceptance limit for an export with all 12 configurations, checked by a test | less than 1 MiB (1,048,576 bytes) |
| Measured export with 12 configurations, file version 4 | 1,013,287 bytes, which is 0.97 MiB or 1.01 MB |

The measured size belongs to one test picture. Other pictures give slightly different sizes, because the texts and numbers differ.

## Compatibility with STEGOMINE 1.0.0

| Image | In 1.0.0 |
| --- | --- |
| Data in the lowest 1, 2, 3 or 4 bits | Opens and extracts normally |
| Data in any other planes, such as plane 3 alone | Reports that there is no payload. Use 1.1.0 or later |

Later versions read all images made with 1.0.0. See [Payload format](payload-format.md).
