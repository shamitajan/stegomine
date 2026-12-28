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
- Compare the original and stego images side by side or with a slider, with MSE and PSNR

Not built yet: steganalysis, channel and bit-plane views, difference maps, forensic reports
and the algorithm playground.

## Install and run

You need Python 3.11 or later and Node.js 22.15 or later.

```bash
scripts/setup.sh
scripts/start.sh
```

Then open http://127.0.0.1:8000. Everything runs on your computer.

The scripts are for Linux and macOS. On Windows, use WSL.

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

## Documentation

- [Payload format](docs/payload-format.md)
- [Security](docs/security.md)
