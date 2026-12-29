# Payload format, versions 1 and 2

A payload is a 64-byte header, a body and a 32-byte SHA-256 digest of the header and body.
Integers are big-endian.

Version 1 stores data in the lowest 1 to 4 bits. Version 2 stores it in any other 1 to 4 of the 8
bit planes. Everything else is the same. STEGOMINE writes version 2 only when the chosen planes are
not simply the lowest ones, so all other images also open in STEGOMINE 1.0.0. That version does not
find version 2 payloads and reports that the image has none.

## Header

| Offset | Bytes | Field | Value |
| --- | --- | --- | --- |
| 0 | 4 | Magic | `SGMN` |
| 4 | 1 | Version | 1 or 2 |
| 5 | 1 | Flags | Bit 0: encrypted. Bit 1: scattered. Others must be 0 |
| 6 | 1 | Payload type | 1: text. 2: file |
| 7 | 1 | Channel mask | Bit 0: red. Bit 1: green. Bit 2: blue |
| 8 | 1 | Bits per channel | 1 to 4. In version 2, the number of planes |
| 9 | 1 | Key derivation | 0: none. 1: Argon2id |
| 10 | 1 | Plane mask | Version 1: 0. Version 2: bit `p` is set when plane `p` is used |
| 11 | 1 | Reserved | 0 |
| 12 | 4 | Body length | In bytes, with the 16-byte GCM tag when encrypted |
| 16 | 8 | Scatter seed | Random, or 0 when sequential |
| 24 | 4 | Argon2id memory | In KiB, or 0 |
| 28 | 1 | Argon2id passes | Or 0 |
| 29 | 1 | Argon2id lanes | Or 0 |
| 30 | 2 | Reserved | 0 |
| 32 | 16 | Salt | Random for each operation, or 0 |
| 48 | 12 | Nonce | Random for each operation, or 0 |
| 60 | 4 | CRC-32 | Of bytes 0 to 59 |

## Body

The body is an envelope: a 2-byte filename length, the UTF-8 filename, then the payload bytes.
Text payloads have an empty filename. When encrypted, the body is the ciphertext of the whole
envelope followed by the 16-byte tag, so the filename is hidden too.

## Encryption

1. Normalize the password to Unicode NFC and encode it as UTF-8.
2. Derive a 32-byte key with Argon2id: 64 MiB, 3 passes and 4 lanes.
3. Encrypt the envelope with AES-256-GCM. The 64-byte header is the associated data.
4. Calculate the digest over the header and ciphertext.

A reader refuses key settings above 256 MiB, 10 passes or 8 lanes before deriving a key.

## Placement in the image

Samples are the values of the selected channels, taken pixel by pixel from the top left, in
red, green, blue order. Each sample holds the chosen number of bits, in its lowest positions or in
the planes of the mask. Plane 0 is the lowest bit. Data is split most significant bit first, the
first bit of each group goes to the highest plane used, and the last sample is padded with zero bits.

The header fills the first `H = ceil(512 / bits)` samples in order. The body and digest go in
the remaining `N` samples. Sequential placement uses them in order. Scattered placement puts
group `i` at position `(a * i + b) mod N`, where:

- `d` = SHA-256 of `stegomine-scatter-v1` followed by the 8-byte seed
- `a` = `max(1, N // 4) + int(d[0:8]) mod max(1, N // 2)`, increased until it shares no factor with `N`
- `b` = `int(d[8:16]) mod N`

The seed is random unless one is chosen to repeat a result. It is stored in the header, so
scattering adds no secrecy. The salt and nonce never depend on it.

## Capacity

`floor(N * bits / 8) - 32 - 2 - filename bytes`, less 16 when encrypted.

## Reading

A reader tries all 1,134 combinations of 7 channel choices and 162 sets of planes. It accepts a header only when the
magic, CRC, version, every field and the length are valid, and the header's own settings match
the combination being read.

| Result | Meaning |
| --- | --- |
| `no_payload_found` | No header anywhere |
| `payload_corrupted` | A header is present, but it or the digest is not valid |
| `unsupported_version` | A valid header from another version |
| `wrong_password_or_tampered` | The digest is valid, but the GCM tag is not |

The digest detects accidental damage. It is not a signature: anyone can recalculate it. Only
encrypted payloads are protected against deliberate changes.
