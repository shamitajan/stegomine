"""Find bytes that a PNG file stores where viewers do not look.

Every check here is exact: it compares the file with what the PNG standard allows. Nothing is
estimated. A match still does not show that somebody hid the bytes on purpose.
"""

from __future__ import annotations

import zlib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

from ..core.image import LoadedImage
from ..core.png import PngStructure
from .content import PREVIEW_BYTES, Extra, describe

STEP = 64 * 1024
# Pixel data that expands further than this behind the picture is not read to its end.
MAX_EXTRA_ROWS = 16 * 1024 * 1024
MAX_INFLATED = 1024 * 1024

# Cameras and editors that also write JPEG files keep each of these below 64 KB, which is the
# most that one JPEG section can hold.
LARGE_BYTES = 64 * 1024
MAX_NOTES = 50

# Control characters do not belong in text. A few can come from damaged or badly converted text.
CONTROL_MINIMUM, CONTROL_SHARE = 4, 0.05

SAMPLES = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
# Start and step of the seven passes of an interlaced image: x, y, step in x, step in y.
PASSES = (
    (0, 0, 8, 8),
    (4, 0, 8, 8),
    (0, 4, 4, 8),
    (2, 0, 4, 4),
    (0, 2, 2, 4),
    (1, 0, 2, 2),
    (0, 1, 1, 2),
)

FIXED_LENGTHS = {
    "IEND": 0,
    "sRGB": 1,
    "gAMA": 4,
    "cICP": 4,
    "tIME": 7,
    "cLLI": 8,
    "pHYs": 9,
    "mDCV": 24,
    "cHRM": 32,
}
BACKGROUND_LENGTHS = {0: 2, 2: 6, 3: 1, 4: 2, 6: 6}
SIGNIFICANT_LENGTHS = {0: 1, 2: 3, 3: 3, 4: 2, 6: 4}
TRANSPARENCY_LENGTHS = {0: 2, 2: 6}
TEXT = ("tEXt", "zTXt", "iTXt")
SIZE_CHECKED = (*TEXT, "iCCP", "eXIf", "sPLT", "hIST")
# The standard allows each of these once.
ONCE = (*FIXED_LENGTHS, "bKGD", "sBIT", "hIST", "iCCP", "eXIf")


@dataclass(frozen=True)
class PixelData:
    """What the pixel sections hold besides the picture."""

    after_stream: Extra | None
    """Bytes behind the compressed pixels. No viewer reads them."""
    after_rows: Extra | None
    """Bytes that are compressed with the pixels but lie below the last row."""
    extra_rows: float
    """How many rows the second kind would fill."""
    problem: str | None = None
    """Why the pixel data could not be checked to its end."""


@dataclass(frozen=True)
class SectionNote:
    """Something unusual about a section that the PNG standard defines."""

    kind: str
    issue: Literal["foreign", "repeated", "large"]
    """foreign: bytes that the section should not hold. The others are valid, but unusual."""
    text: str
    extra: Extra | None = None


def expected_bytes(structure: PngStructure) -> tuple[int, int]:
    """Size of the uncompressed pixel data, and of one full row."""
    bits = SAMPLES[structure.color_type] * structure.bit_depth

    def rows(width: int, height: int) -> int:
        return height * (1 + (width * bits + 7) // 8) if width and height else 0

    width, height = structure.width, structure.height
    row = rows(width, 1)
    if not structure.interlaced:
        return rows(width, height), row
    total = 0
    for x, y, across, down in PASSES:
        total += rows(-((x - width) // across), -((y - height) // down))
    return total, row


def _pixel_bytes(image: LoadedImage) -> Iterator[memoryview]:
    view = memoryview(image.data)
    for chunk in image.structure.chunks:
        if chunk.kind == "IDAT":
            for start in range(chunk.offset, chunk.offset + chunk.length, STEP):
                yield view[start : min(start + STEP, chunk.offset + chunk.length)]


def inspect_pixels(image: LoadedImage) -> PixelData:
    """Expand the pixel data in small steps and count what lies behind the picture."""
    expected, row = expected_bytes(image.structure)
    limit = expected + MAX_EXTRA_ROWS
    stream = zlib.decompressobj()
    total = behind = 0
    rows_start, stream_start = bytearray(), bytearray()
    problem = None
    try:
        for part in _pixel_bytes(image):
            if stream.eof:
                behind += len(part)
                stream_start += part[: PREVIEW_BYTES - len(stream_start)]
                continue
            pending: bytes | memoryview = part
            while pending and not stream.eof and total <= limit:
                expanded = stream.decompress(pending, STEP)
                pending = stream.unconsumed_tail
                skip = max(0, expected - total)
                total += len(expanded)
                rows_start += expanded[skip : skip + PREVIEW_BYTES - len(rows_start)]
            if total > limit:
                problem = "The pixel data expands far beyond the picture and was not read further"
                break
            if stream.eof:
                behind += len(stream.unused_data)
                stream_start += stream.unused_data[:PREVIEW_BYTES]
        # Output can remain when the input ended exactly at a step.
        while problem is None and not stream.eof and total <= limit:
            expanded = stream.decompress(b"", STEP)
            if not expanded:
                break
            skip = max(0, expected - total)
            total += len(expanded)
            rows_start += expanded[skip : skip + PREVIEW_BYTES - len(rows_start)]
        if problem is None and not stream.eof:
            problem = "The compressed pixel data has no proper end"
    except zlib.error:
        problem = "The compressed pixel data is damaged behind the picture"

    surplus = max(0, total - expected)
    return PixelData(
        after_stream=describe(bytes(stream_start), behind) if behind else None,
        after_rows=describe(bytes(rows_start), surplus, problem is None) if surplus else None,
        extra_rows=surplus / row,
        problem=problem,
    )


def _inflate(data: bytes) -> tuple[bytes, bytes, bool]:
    """Expanded data, bytes behind the compressed data, and whether everything was read."""
    stream = zlib.decompressobj()
    expanded = stream.decompress(data, MAX_INFLATED)
    return expanded, stream.unused_data, stream.eof


def _looks_binary(value: bytes) -> bool:
    try:
        text = value.decode("utf-8")
        controls = sum(char < " " and char not in "\t\n\r" or char == "\x7f" for char in text)
    except UnicodeDecodeError:
        controls = sum(byte < 32 and byte not in b"\t\n\r" or 127 <= byte < 160 for byte in value)
    return controls >= CONTROL_MINIMUM and controls > CONTROL_SHARE * len(value)


def _check_text(kind: str, data: bytes) -> Iterator[SectionNote]:
    rest = data.partition(b"\0")[2]
    if kind == "tEXt":
        compressed, value = False, rest
    elif kind == "zTXt":
        compressed, value = True, rest[1:]
    else:
        parts = rest[2:].split(b"\0", 2)
        if len(parts) < 3:
            yield SectionNote(
                kind, "foreign", "Not built as the standard requires", describe(data, len(data))
            )
            return
        compressed, value = rest[:1] == b"\1", parts[2]
    if compressed:
        try:
            expanded, behind, complete = _inflate(value)
        except zlib.error:
            yield SectionNote(
                kind,
                "foreign",
                "Marked as compressed text, but it is not",
                describe(value, len(value)),
            )
            return
        if behind:
            yield SectionNote(
                kind, "foreign", "Bytes behind the compressed text", describe(behind, len(behind))
            )
        if not complete and len(expanded) >= MAX_INFLATED:
            yield SectionNote(kind, "large", "Text that expands to more than 1 MB")
        value = expanded
    if _looks_binary(value):
        yield SectionNote(kind, "foreign", "Text that is not readable", describe(value, len(value)))


def _check_profile(data: bytes) -> Iterator[SectionNote]:
    packed = data.partition(b"\0")[2][1:]
    try:
        profile, behind, complete = _inflate(packed)
    except zlib.error:
        yield SectionNote(
            "iCCP",
            "foreign",
            "The color profile is not compressed as required",
            describe(packed, len(packed)),
        )
        return
    if behind:
        yield SectionNote(
            "iCCP", "foreign", "Bytes behind the color profile", describe(behind, len(behind))
        )
    if profile[36:40] != b"acsp":
        yield SectionNote(
            "iCCP", "foreign", "Not a color profile", describe(profile, len(profile), complete)
        )
        return
    # A profile starts with its own size.
    size = int.from_bytes(profile[:4], "big")
    if complete and len(profile) > size:
        yield SectionNote(
            "iCCP",
            "foreign",
            "Bytes behind the end of the color profile",
            describe(profile[size:], len(profile) - size),
        )


def _wrong_length(kind: str, data: bytes, structure: PngStructure, colors: int) -> bool:
    length, color = len(data), structure.color_type
    if kind in FIXED_LENGTHS:
        return length != FIXED_LENGTHS[kind]
    if kind == "bKGD":
        return length != BACKGROUND_LENGTHS[color]
    if kind == "sBIT":
        return length != SIGNIFICANT_LENGTHS[color]
    if kind == "tRNS":
        return length != TRANSPARENCY_LENGTHS[color] if color in (0, 2) else length > colors
    if kind == "PLTE":
        return length % 3 != 0 or length > 3 * (2**structure.bit_depth if color == 3 else 256)
    if kind == "hIST":
        return length != 2 * colors
    if kind == "sPLT":
        rest = data.partition(b"\0")[2]
        return (
            rest[:1] not in (b"\x08", b"\x10")
            or (len(rest) - 1) % (6 if rest[:1] == b"\x08" else 10) != 0
        )
    return False


def inspect_sections(image: LoadedImage) -> tuple[SectionNote, ...]:
    """Check the content of every section that the PNG standard defines, except the pixels."""
    structure = image.structure
    colors = next((chunk.length // 3 for chunk in structure.chunks if chunk.kind == "PLTE"), 0)
    counts = Counter(structure.chunk_types)
    totals: Counter[str] = Counter()
    notes: list[SectionNote] = []
    checked = {*ONCE, *SIZE_CHECKED, "PLTE", "tRNS"}
    for chunk in structure.chunks:
        kind = chunk.kind
        if kind not in checked:
            continue
        totals[kind] += chunk.length
        if len(notes) >= MAX_NOTES:
            continue
        data = image.data[chunk.offset : chunk.offset + chunk.length]
        if _wrong_length(kind, data, structure, colors):
            notes.append(
                SectionNote(
                    kind, "foreign", "Wrong size for this section", describe(data, len(data))
                )
            )
        elif kind in TEXT:
            notes.extend(_check_text(kind, data))
        elif kind == "iCCP":
            notes.extend(_check_profile(data))
        elif kind == "eXIf" and not data.startswith((b"II", b"MM", b"Exif\0\0")):
            notes.append(SectionNote(kind, "foreign", "Not Exif data", describe(data, len(data))))
    notes += [
        SectionNote(kind, "repeated", f"Stored {counts[kind]:,} times, but allowed once")
        for kind in ONCE
        if counts[kind] > 1
    ]
    notes += [
        SectionNote(kind, "large", f"{totals[kind]:,} bytes in total")
        for kind in SIZE_CHECKED
        if totals[kind] > LARGE_BYTES
    ]
    return tuple(notes)
