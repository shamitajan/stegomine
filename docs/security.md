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
- **Weak passwords:** Argon2id slows guessing but cannot save a guessable password.
- **Other programs on your computer:** any local program can reach the local service.
- **Memory:** passwords, keys and payloads are not written to disk by STEGOMINE, but Python
  cannot reliably erase them from memory, and the operating system may swap memory to disk.

## How sensitive data is handled

- Passwords are sent only in request bodies. They are never stored or logged.
- Validation errors never repeat submitted values.
- Unexpected errors are logged by type and code location only.
- Uploads stay in memory. Images are removed an hour after their last use, or when the service
  stops.
- Recovered payloads are returned once and not kept by the service. STEGOMINE never opens or
  runs them. Recovered filenames are stripped of paths and control characters.
- Damaged metadata cannot stop an image from opening, because only the parts that hold pixels
  reach the image decoder. Compressed metadata is expanded to at most 1 MB.
- Forensic reports escape all text from files, contain no scripts and block outside content.
  They leave out payloads and passwords, but include filenames and image metadata.
