# Hiding and recovering data

## Lowest-bit replacement

Each pixel has a red, green and blue value from 0 to 255. STEGOMINE replaces the lowest 1 to 4
bits of the chosen channels with payload bits. One bit changes a value by at most 1, and four bits
by at most 15, so more bits hold more data but become visible sooner.

The [Playground](playground.md) and the API can also use any 1 to 4 bit planes. Plane 0 is the lowest bit. Replacing
plane 3 alone changes a value by 8, and plane 7 by 128, which is clearly visible.

**Capacity** in bytes, before overhead, is `width × height × channels × bits ÷ 8`. The overhead is
98 bytes without encryption and 114 bytes with it, plus the filename.

## Placement

- **Sequential** fills the image from the top left. The changed area has a visible edge in the
  bit-plane and difference views.
- **Scattered** visits positions `(a · i + b) mod N`, with `a` and `b` taken from a random seed in
  the header. It spreads the changes evenly. The seed is readable, so this is not a security
  feature.

The 64-byte header is always stored in order at the start, so that it can be found.

## Detection and recovery

STEGOMINE tries all 1,134 combinations of channels and bit planes and looks for a valid header.
It then reads the body, compares its SHA-256 digest, decrypts it if needed and returns the
original bytes. The digest detects accidental damage. For encrypted payloads, AES-GCM also detects
deliberate changes. An unencrypted payload can be replaced by anyone.

## What destroys a payload

Any change to the pixels it uses: saving as JPEG, resizing, cropping, color correction, or sending
through apps that compress images. Copying the PNG file is safe.

See [Payload format](payload-format.md) for the exact bytes.
