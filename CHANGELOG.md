# Changelog

## 1.1.0 (unreleased)

Images from this version that use other bit planes than the lowest ones cannot be read by 1.0.0,
which reports no payload in them. All other images work in both versions.

- Payloads can be stored in any 1 to 4 bit planes through the local API, with payload format version
  2. All earlier settings still produce version 1, and images from 1.0.0 still open
- A chosen seed repeats the same scattered positions. Salt and nonce stay random
- Algorithm Playground: a fourth operation that tries one payload with up to 12 configurations and
  compares them with each other and with the original image, as a table, a chart and histograms
- Any result can be opened as a stego image, with exactly the pixels that were measured
- Experiments are exported as HTML or JSON. A JSON file can be opened again to repeat the experiment
  and compare every figure except time. Hashes of private payloads are left out unless requested
- Experiments in the local API: one payload, up to 12 configurations, and quality, statistics, time
  and recovery for each
- The API and reports give MSE, PSNR and SSIM for each color channel
- Experimental sample pair estimates for every bit plane, in the Playground, the API and JSON
  reports, measured on 447 images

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
