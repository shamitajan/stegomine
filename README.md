# STEGOMINE

**Hide in Plain Sight. Discover What Lies Beneath.**

STEGOMINE is a local steganography, encryption and digital forensics workstation.
It brings hiding, recovering and investigating data in PNG images into one workspace.

## Status

Working now:

- Hide text messages or any file in a PNG image
- Choose color channels, 1 to 4 bits per channel, and sequential or scattered placement
- See the exact capacity before hiding
- Encrypt payloads with AES-256-GCM and an Argon2id key
- Detect, verify, decrypt and recover STEGOMINE payloads byte for byte
- Compare the original and stego images side by side, with a slider or as a difference map,
  with MSE, PSNR and SSIM
- View any color channel or bit plane, and read exact pixel values
- Analyze histograms, entropy, lowest-bit statistics, chi-square and sample pair indicators,
  PNG metadata and data after the end of the image
- Save forensic reports as HTML or JSON

Not built yet: the algorithm playground.

Analysis results are indicators, not proof. Ordinary images can trigger them, and hidden data can
avoid them. See [how often they are wrong](docs/analysis.md#how-often-the-indicators-are-wrong).

## Install and run

You need Python 3.11 or later and Node.js 22.15 or later.

On Linux and macOS:

```bash
scripts/setup.sh
scripts/start.sh
```

On Windows, in PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

Then open http://127.0.0.1:8000. Everything runs on your computer. Press Ctrl+C to stop.

Run the setup script again after updating to a new version.

## Encryption and steganography are different

Steganography conceals that a payload exists. Encryption makes the payload unreadable
without the password. An unencrypted payload can be read by anyone who has STEGOMINE.
The STEGOMINE header is recognizable, so encryption does not hide that a payload is present.

## Limits

| Item | Limit |
| --- | --- |
| Images | PNG, 8 bits per channel, not animated, 50 MB, 24 megapixels |
| Payload | 10 MB, or the capacity of the image if that is lower |
| Text message | 1,000,000 bytes |
| Session | 20 images or 512 MB in memory, removed an hour after last use |

Converting, resizing or recompressing a stego image destroys its payload.

## Test

```bash
npx --prefix frontend playwright install chromium   # first time only
scripts/test.sh
```

On Windows:

```powershell
npm.cmd exec --prefix frontend -- playwright install chromium   # first time only
powershell -ExecutionPolicy Bypass -File scripts\test.ps1
```

## Documentation

- [Analysis methods and their limits](docs/analysis.md)
- [Payload format](docs/payload-format.md)
- [Local API](docs/api.md)
- [Security](docs/security.md)
