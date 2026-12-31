# Security

## What STEGOMINE protects

- **Content:** encrypted payloads and their filenames are unreadable without the password, and
  any change to them is detected.
- **Your computer:** uploaded files are treated as untrusted. PNG structure, checksums, bit
  depth and dimensions are checked before pixels are decoded.
- **The local service:** it listens on 127.0.0.1 only. Requests for other hosts, and writes from
  other sites, are refused.

## What it does not protect

- **Secrecy of the payload's existence:** the header is recognizable by design.
- **Unencrypted payloads:** anyone with STEGOMINE can read or replace them.
- **Payload size:** the size of an encrypted payload can be read from its header.
- **Weak passwords:** Argon2id slows guessing but cannot save a guessable password.
- **Other programs on your computer:** any local program can reach the local service.
- **Memory:** passwords, keys and payloads are not written to disk by STEGOMINE, but Python
  cannot reliably erase them from memory, and the operating system may swap memory to disk.

## How sensitive data is handled

- Passwords are sent only in request bodies. They are never stored or logged.
- Validation errors never repeat submitted values.
- Unexpected errors are logged by type and code location only.
- Uploads stay in memory. Images are removed about an hour after their last use, or when the
  service stops. The browser is told not to store them in its cache.
- Recovered payloads are returned once and not kept by the service. STEGOMINE never opens or
  runs them. Recovered filenames are stripped of paths and control characters.
- Raw data from an image can be harmful. It is shown as hexadecimal and plain text, saved only as a
  `.bin` file of at most 10 MB, and never opened or run. To confirm that a ZIP or gzip file is complete,
  its content is expanded in memory to at most 64 MB and thrown away.
- Damaged metadata cannot stop an image from opening, because only the parts that hold pixels
  reach the image decoder. Compressed metadata is expanded to at most 1 MB. Pixel data is expanded in
  small steps, and reading stops 16 MB behind the picture.
- Forensic reports escape all text from files, contain no scripts and block outside content.
  They leave out payloads and passwords, but include filenames and image metadata.

- Experiments keep only figures, never pixels or payload content. The browser sends a message or file
  again for each configuration, and the service checks it with a hash held in memory.
- Exported experiments leave out the payload and its name. Hashes of private payloads and of the images
  that contain them are left out unless requested. The figures alone could still confirm a guess of a
  short message for someone who also has the original image.
- Opened experiment files are treated as untrusted: up to 2 MB, exact fields, checked ranges.

## Encryption

| Item | Choice |
| --- | --- |
| Cipher | AES-256-GCM with the full 16-byte tag |
| Key | Argon2id, 64 MiB, 3 passes, 4 lanes: the second recommended option of RFC 9106 |
| Salt | 16 random bytes for every payload, so every payload has its own key |
| Nonce | 12 random bytes for every payload. Nonce reuse would need the same key as well |
| Associated data | The complete 64-byte header, so its settings cannot be altered unnoticed |

Settings read from an image are checked before use, so a crafted image cannot demand more than
256 MiB or 10 passes. A wrong password and an altered payload give the same error. The code uses the
`cryptography` library, and tests compare it with published RFC and NIST vectors.

## Review for version 1.5.0

An internal review of the new parts, not an independent audit. No open finding is known to be reachable.

- **Found and fixed before the release:** the first version of the new text search needed about 1.1 GB of memory for
  10 MB of readable bytes, or of JSON. The search for readable characters no longer goes back, and only the first
  million characters are parsed as JSON. A test limits the memory.
- Text from an image is never run. The preview and the reports show it as plain text, and characters that change the
  direction of writing are replaced.
- Deeply nested, very long and invalid JSON is refused without an error. The new and the first version gave the same
  answer for 106,120 random, damaged and real texts.
- The new fields of exported experiments have fixed types and lengths, as all others.
- `npm audit` reported nothing, and `bandit` nothing in the service. `pip-audit` reported only
  CVE-2026-137940 in Pillow, explained below. On 2026-12-31 it still had no fixed release.

## Review for version 1.4.0

An internal review of the new parts, not an independent audit. No open finding is known to be reachable.

- The new tests read only pixels that were already decoded and checked. They add no file format, no route
  and no network access. Tests cover very small, gray and single-color pictures.
- The table of colors takes 25 MB while it is built, once per start. The peak memory at 24 megapixels is the same as
  in 1.3.0, and up to 42 MB higher for smaller pictures.
- `npm audit` reported nothing, and `bandit` nothing in the service. `pip-audit` reported only
  CVE-2026-137940 in Pillow, explained below. On 2026-12-30 it still had no fixed release.

## Review for version 1.3.0

An internal review of the new parts, not an independent audit. No open finding is known to be reachable.

- The new checks read every section of a PNG, so they were tried with 4,524 randomly built and damaged
  files. 2,381 of them could be opened and were analyzed, and none gave an unexpected error.
- Tests confirm the limits for expanded pixel data, compressed text, color profiles, ZIP and gzip files,
  the size of raw data and its preview, and that offsets outside the image are refused.
- Text from images is escaped in reports and shown as plain text in the workspace.
- Three color channels are measured at the same time. The peak memory at 24 megapixels is the same as in
  1.2.0, and 52 MB higher at 4 megapixels.
- `npm audit` reported nothing, and `bandit` nothing in the service. `pip-audit` reported only
  CVE-2026-137940 in Pillow, explained below. On 2026-12-30 PyPI still had no fixed release.

## Review for version 1.2.0

An internal review of the new parts, not an independent audit. No open finding is known to be reachable.

- The new measurement reads only decoded pixels. A 24-megapixel image needs no more memory at the peak
  than in 1.1.0.
- Exported experiments are larger now, so the limit for opening them is 2 MB instead of 1 MB. Each
  format version accepts only its own fields.
- `npm audit` reported nothing, and `bandit` nothing in the service. `pip-audit` reported only
  CVE-2026-137940 in Pillow, explained below. On 2026-12-29 it still had no fixed release.
- The benchmark is a separate tool. It downloads from fixed addresses, checks the SHA-256 of every
  file and never runs with the service.

## Review for version 1.1.0

An internal review of the new parts, not an independent audit. No open finding is known to be reachable.

- Randomly damaged version 2 images and experiment files gave no unexpected error. Both tests are part
  of the test suite.
- Tests confirm that experiment records, exports, responses and logs hold no payload content.
- `npm audit` and `bandit` reported nothing. `pip-audit` reported only CVE-2026-137940 in Pillow, which
  is explained below and still has no fixed release.

## Review for version 1.0.0

| Severity | Finding | Status |
| --- | --- | --- |
| High | A 1 MB PNG with a second header bypassed the pixel limit and used about 1.2 GB of memory | Fixed. Repeated headers are refused before decoding |
| Medium | The browser could store bit-plane and difference views of private images on disk | Fixed. All responses forbid caching |
| Low | Expired images stayed in memory until the next request | Fixed. Removed every minute |
| Low | The page policy allowed inline styles | Fixed. Now refused |
| Low | Installed package versions could change between setups | Fixed. Versions are pinned |
| Information | CVE-2026-137940 affects ImageMath in Pillow 13.0.0, and had no fixed release | Not reachable. STEGOMINE does not use ImageMath and opens only PNG files |

Checks made: about 690,000 randomly damaged PNG files without an unexpected error, decryption of a
STEGOMINE payload with two unrelated libraries, `pip-audit`, `npm audit` and `bandit`. This was an
internal review, not an independent audit.
