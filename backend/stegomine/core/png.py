"""PNG structure checks that run before any pixel is decoded."""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass, field

from ..errors import StegomineError

SIGNATURE = b"\x89PNG\r\n\x1a\n"
COLOR_TYPES = {0: "grayscale", 2: "RGB", 3: "palette", 4: "grayscale with alpha", 6: "RGBA"}

# A real file has at most a few thousand chunks. The cap bounds memory for crafted files.
MAX_CHUNKS = 50_000

# The only chunks that decide pixel values.
PICTURE_CHUNKS = ("IHDR", "PLTE", "tRNS", "IDAT", "IEND")

# A decoder would follow a second header, which could announce a far larger image than the
# one that was checked against the limits.
SINGLE_CHUNKS = (b"IHDR", b"PLTE", b"tRNS")

# Chunks that change how colors are displayed. They are copied to generated images so
# that the output looks the same as the original. Other metadata is not copied.
DISPLAY_CHUNKS = (b"cHRM", b"gAMA", b"iCCP", b"sRGB", b"pHYs")


@dataclass(frozen=True)
class Chunk:
    kind: str
    offset: int
    """Position of the chunk's data in the file."""
    length: int


@dataclass(frozen=True)
class PngStructure:
    width: int
    height: int
    bit_depth: int
    color_type: int
    interlaced: bool
    chunks: tuple[Chunk, ...] = field(repr=False)
    trailing_bytes: int
    display_chunks: tuple[bytes, ...] = field(repr=False, default=())

    @property
    def chunk_types(self) -> tuple[str, ...]:
        return tuple(chunk.kind for chunk in self.chunks)


def _invalid(message: str) -> StegomineError:
    return StegomineError("invalid_png", message, 422)


def parse_structure(data: bytes) -> PngStructure:
    """Walk every chunk, checking bounds and checksums."""
    if not data.startswith(SIGNATURE):
        raise StegomineError("unsupported_format", "Only PNG images are supported.", 415)

    view = memoryview(data)
    position = len(SIGNATURE)
    header: tuple[int, ...] | None = None
    chunks: list[Chunk] = []
    display: list[bytes] = []
    has_pixels = False
    seen: set[bytes] = set()

    while True:
        if position + 12 > len(data):
            raise _invalid("The PNG file is truncated.")
        length = struct.unpack_from(">I", data, position)[0]
        kind = bytes(view[position + 4 : position + 8])
        end = position + 12 + length
        if end > len(data):
            raise _invalid("The PNG file is truncated.")
        expected = struct.unpack_from(">I", data, end - 4)[0]
        if zlib.crc32(view[position + 4 : end - 4]) != expected:
            raise _invalid("The PNG file is damaged: a chunk checksum does not match.")

        if header is None:
            if kind != b"IHDR" or length != 13:
                raise _invalid("The PNG header is missing.")
            header = struct.unpack_from(">IIBBBBB", data, position + 8)
        elif kind in SINGLE_CHUNKS and kind in seen:
            raise _invalid("The PNG file repeats a section that may appear only once.")
        elif kind == b"acTL":
            raise StegomineError("unsupported_png", "Animated PNG images are not supported.", 415)
        elif kind == b"IDAT":
            has_pixels = True

        seen.add(kind)
        chunks.append(Chunk(kind.decode("latin-1"), position + 8, length))
        if len(chunks) > MAX_CHUNKS:
            raise _invalid("The PNG file has too many chunks.")
        if kind in DISPLAY_CHUNKS:
            display.append(bytes(view[position:end]))
        position = end
        if kind == b"IEND":
            break

    width, height, bit_depth, color_type = header[:4]
    if width == 0 or height == 0 or not has_pixels:
        raise _invalid("The PNG file contains no image data.")
    if color_type not in COLOR_TYPES:
        raise _invalid("The PNG color type is not valid.")
    return PngStructure(
        width=width,
        height=height,
        bit_depth=bit_depth,
        color_type=color_type,
        interlaced=header[6] == 1,
        chunks=tuple(chunks),
        trailing_bytes=len(data) - position,
        display_chunks=tuple(display),
    )
