# STEGOMINE

**Hide in Plain Sight. Discover What Lies Beneath.**

STEGOMINE is a steganography, encryption and digital forensics workstation that runs on your own
computer. It hides messages and files inside PNG images, recovers them byte for byte, and
investigates images for signs of hidden data, all in one workspace.

![The workspace after hiding an encrypted message](docs/images/hide.webp)

## What it does

**Hide**
- Hides a message or any file in the lowest bits of a PNG image. The original is never changed.
- Lets you choose color channels, 1 to 4 bits per channel, and sequential or scattered placement.
- Shows the exact capacity before you start.
- Encrypts with AES-256-GCM, using a key derived from your password with Argon2id.

**Extract**
- Finds STEGOMINE payloads automatically, whatever settings were used to hide them.
- Verifies, decrypts and recovers the payload. Damage and wrong passwords are reported.

![A recovered payload](docs/images/extract.webp)

- Reads raw bits for data from other programs: any channels, bit planes, direction and bit order, with a
  preview. One search tries the common layouts, another finds text that starts anywhere. Nothing that is
  recovered is ever opened or run.

**Analyze**
- Estimates how many bits were replaced in planes 0 to 5 of each color channel, and marks the rows
  where data was stored in order.
- Finds changed values, also from LSB matching, in pictures that were opened from a JPEG file and not
  resized or recolored since.
- Shows RGB histograms, entropy, bit-plane statistics, chi-square and sample pair analysis.
- Reads PNG metadata, and finds bytes that viewers do not show: behind the compressed pixels, below the
  last row, after the end of the image, and in standard or nonstandard sections.
- Displays any color channel, the transparency channel or any bit plane, with exact pixel values.
- Compares two images side by side, with a slider or as a difference map, with MSE, PSNR and SSIM.
- Groups the findings into separate lines of evidence, names the reason for every unclear result, and links findings that may come from the
  same data. There is no confidence score.
- Saves forensic reports as HTML or JSON.

![Difference map, and the rows where data was stored in order](docs/images/difference.webp)

![A bit plane with the estimated share of replaced bits](docs/images/bit-planes.webp)

**Playground**
- Hides one payload with up to 12 configurations and compares them with each other and with the
  original: capacity, PSNR, SSIM, five statistical tests, recovery and time.
- Uses any 1 to 4 bit planes, repeatable test data or your own payload, and a seed that repeats a run.
- Shows results as a table, a chart and histograms, and opens any result as a stego image.
- Exports to HTML or JSON. The JSON file can be opened again to repeat and check the experiment.
- Shows what each test finds before and after, for each bit plane.

The [Playground guide](docs/playground.md) explains the settings, the results and their limits.

![Six configurations compared in the Playground](docs/images/playground.webp)

## Read findings with care

Each finding says what it is based on: a **confirmed finding**, a **direct observation**, a **statistical observation** or
an **estimate**. Only data whose own checksums match is confirmed. The results are:

| Result | Meaning |
| --- | --- |
| **Confirmed** | A valid STEGOMINE header was read from the pixels |
| **Suspected hidden data** | The file holds bytes that do not belong to the picture. They may be harmless |
| **Statistical anomaly** | A measurement is unusual. This is not proof, and not a probability |
| **Mixed signals** | Only part of the evidence points to a change. Many ordinary images give this |

In a test with 5,370 ordinary images, 0.8% showed a statistical anomaly although nothing was hidden. It was 7% of the
screenshots and 4% of the artwork, and one in five in an earlier collection of artwork. LSB matching is found in most
photographs that came unchanged from a JPEG file, and practically never after resizing or recoloring.
Small scattered payloads are usually missed elsewhere.

Unencrypted text, code and JSON of 24 characters or more was found in 96% to 100% of the tests, when it starts at the
first pixel in one of the searched layouts. At any other position, text of 40 characters or more was found in 99%, which
versions up to 1.5.0 cannot do. Scattered text is not found. Data that is stored several times is found even when it is encrypted: in
99% of the photographs, but only in 77% of the screenshots and less in pictures with few colors. Such repetition does not
prove hidden data, and encrypted data that is stored once is not recognized.
An ordinary result never means that hidden data cannot be found. See the
[full results](docs/benchmark.md), [text at any position](docs/benchmark-1.6.0-text.md), [repeated data](docs/benchmark-1.6.0-repeats.md) and
[false alarms](docs/benchmark-1.6.0-alarms.md).

## Install and run

You need [Python](https://www.python.org/downloads/) 3.11 or later and
[Node.js](https://nodejs.org/) 22.15 or later. Get the code first:

```bash
git clone https://github.com/shamitajan/stegomine.git
cd stegomine
```

**Windows**, in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

**Linux and macOS** (macOS 15 or later):

```bash
scripts/setup.sh
scripts/start.sh
```

Open http://127.0.0.1:8000. Press Ctrl+C in the terminal to stop. To use another port, add
`--port 8001` to the start command. Run the setup script again after an update.

If something goes wrong, see [Troubleshooting](docs/troubleshooting.md).

### Platform status

| Platform | Status |
| --- | --- |
| Linux | Tested on Ubuntu 24.04 with Python 3.13, Node.js 22 and Chromium |
| Windows | Setup, start and use confirmed on one Windows computer with Python 3.14 and Node.js 26. Versions 1.4.0 and 1.5.0 were also tested by hand on Windows. All tests run on Windows Server 2025 with Python 3.13, Node.js 22 and Chromium |
| macOS | Not tested |
| Firefox and Safari | Not tested |

## How it works

A local Python service does all image work. The interface in your browser talks only to it, and
the service accepts connections only from your own computer.

A payload is packed into a container with a 64-byte header and a SHA-256 digest, optionally
encrypted, and written into the lowest bits, or other chosen bit planes, of the color channels. Changing the lowest bit
changes a color value by at most 1 of 255, which the eye cannot see.

**Steganography and encryption are different.** Steganography conceals that a payload exists.
Encryption makes it unreadable. Anyone with STEGOMINE can read an unencrypted payload, and can
see that an encrypted one is present.

## Limits

| Item | Limit |
| --- | --- |
| Images | PNG, 8 bits per channel, not animated, 50 MB, 24 megapixels |
| Payload | 10 MB, or the capacity of the image if that is lower |
| Text message | 1,000,000 bytes |
| Session | 20 images or 512 MB in memory, removed an hour after last use |
| Playground | 12 configurations per run, without encryption |

- Converting, resizing or recompressing a stego image destroys its payload.
- Data from other steganography tools can be read only when it is not encrypted and is stored in a regular
  layout. Password-based placement of other tools is not supported.
- LSB matching, which adds or subtracts 1, and data in planes 6 and 7 are found only in pictures that kept
  their exact pixels since they were opened from a color JPEG file. In other pictures they are missed, and
  so are most payloads that fill about 1% of a plane.
- Artwork, repeated patterns and pictures of noise can give false alarms.
- The transparency channel is shown and measured, but nothing in it raises an alarm except readable data.
- Pixel tests give no result for palette images, because they raised too many false alarms there.
- STEGOMINE 1.0.0 finds nothing in images that use other bit planes than the lowest ones.
- STEGOMINE cannot hide the fact that its own header is present.

## Test

```bash
npm exec --prefix frontend -- playwright install chromium   # first time only
scripts/test.sh
```

On Windows:

```powershell
npm.cmd exec --prefix frontend -- playwright install chromium   # first time only
powershell -ExecutionPolicy Bypass -File scripts\test.ps1
```

This runs the linter, the engine and API tests, the interface build and the browser tests.

## Documentation

- [Architecture](docs/architecture.md)
- [Algorithm Playground](docs/playground.md)
- [Hiding and recovering data](docs/steganography.md)
- [Analysis methods](docs/analysis.md)
- [Detection benchmark](docs/benchmark.md)
- [False alarms in the version in work](docs/benchmark-1.6.0-alarms.md)
- [Baseline of 1.5.0 on newer pictures and texts](docs/benchmark-1.6.0-baseline.md)
- [Payload format](docs/payload-format.md)
- [Security](docs/security.md)
- [Local API](docs/api.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Changelog](CHANGELOG.md)

## License

[MIT](LICENSE). The libraries and fonts that STEGOMINE installs have their own licenses. The
interface fonts, Inter and IBM Plex Mono, use the SIL Open Font License 1.1.

The coffee photograph in the screenshots is by Rachel Michetti, released under CC0 and distributed
with scikit-image.
