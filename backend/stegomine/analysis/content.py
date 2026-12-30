"""Describe bytes that do not belong to a picture. They are never opened or run."""

from __future__ import annotations

import io
import zipfile
import zlib
from dataclasses import dataclass
from typing import Literal

from ..core.png import parse_structure
from ..errors import StegomineError

PREVIEW_BYTES = 32

SIGNATURES = (
    (b"PK\x03\x04", "ZIP archive or Office document"),
    (b"\x89PNG\r\n\x1a\n", "PNG image"),
    (b"\xff\xd8\xff", "JPEG image"),
    (b"GIF87a", "GIF image"),
    (b"GIF89a", "GIF image"),
    (b"%PDF-", "PDF document"),
    (b"Rar!\x1a\x07", "RAR archive"),
    (b"7z\xbc\xaf\x27\x1c", "7-Zip archive"),
    (b"\x1f\x8b", "gzip data"),
    (b"MZ", "Windows program"),
    (b"\x7fELF", "Linux program"),
)

# Names and table sizes that the first section of a JPEG file has.
JPEG_NAMES = (b"JFIF", b"Exif", b"http", b"Adob", b"ICC_")
JPEG_TABLES = (b"\x00\x43", b"\x00\x84")

# Limits for checking whether a recognized file is complete.
MAX_EXPANDED = 64 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 1_000
MAX_ENDINGS = 20

# When the start of some bytes counts as text. Chosen with development images: the tuning and
# validation images of tools/benchmark, and half of the PNG files on a Linux system. Flat areas
# repeat a few characters, so variety is required and no character may be too common.
TEXT_MINIMUM, TEXT_VARIETY, TEXT_LETTERS, TEXT_COMMON = 12, 8, 0.75, 0.3
LINE_BREAKS = b"\t\n\r"


@dataclass(frozen=True)
class Extra:
    """Bytes found outside the picture."""

    length: int
    recognized_as: str | None
    preview_hex: str
    complete: bool = True
    """False when reading stopped at a limit, so there are more bytes than `length`."""


def recognize(data: bytes) -> str | None:
    return next((name for magic, name in SIGNATURES if data.startswith(magic)), None)


def describe(start: bytes, length: int, complete: bool = True) -> Extra:
    """`start` holds at least the first bytes, `length` counts all of them."""
    return Extra(length, recognize(start), start[:PREVIEW_BYTES].hex(" "), complete)


# complete: the bytes are a whole file, and its own checksums match.
# signature: the bytes start like a known file type. The rest was not or could not be confirmed.
# text: the bytes start with readable text.
Kind = Literal["complete", "signature", "text", "unknown"]


@dataclass(frozen=True)
class Content:
    kind: Kind
    name: str | None = None
    length: int | None = None
    """Exact size of a complete file, or how far text stays readable."""


def recognize_strictly(data: bytes) -> str | None:
    """Like `recognize`, but short signatures need more proof, as any place could match them."""
    name = recognize(data)
    if data.startswith(b"MZ"):
        header = int.from_bytes(data[60:64], "little")
        return name if header >= 64 and data[header : header + 4] == b"PE\0\0" else None
    if data.startswith(b"\x1f\x8b"):
        return name if data[2:3] == b"\x08" and len(data) > 3 and data[3] < 32 else None
    if data.startswith(b"\xff\xd8\xff"):
        # Three bytes appear by chance. The first section of a real file has a known form.
        known = data[6:10] in JPEG_NAMES or (data[3:4] == b"\xdb" and data[4:6] in JPEG_TABLES)
        return name if known else None
    return name


def looks_written(text: bytes) -> bool:
    """Whether printable bytes look like words instead of a pattern from a flat area."""
    letters = sum(bytes([byte]).isalnum() or byte == 32 for byte in text)
    common = max(text.count(byte) for byte in set(text))
    return letters >= TEXT_LETTERS * len(text) and common <= TEXT_COMMON * len(text)


def text_length(data: bytes) -> int:
    """How many bytes from the start are printable ASCII, or 0 when they do not look like text."""
    length = next(
        (i for i, byte in enumerate(data) if not (32 <= byte < 127 or byte in LINE_BREAKS)),
        len(data),
    )
    start = data[: min(length, 512)]
    if len(start) < TEXT_MINIMUM or len(set(start)) < TEXT_VARIETY:
        return 0
    return length if looks_written(start) else 0


def _complete_png(data: bytes) -> int | None:
    try:
        return len(data) - parse_structure(data).trailing_bytes
    except StegomineError:
        return None


def _complete_gzip(data: bytes) -> int | None:
    stream = zlib.decompressobj(wbits=31)
    try:
        pending, expanded = data, 0
        while not stream.eof:
            part = stream.decompress(pending, 1024 * 1024)
            pending = stream.unconsumed_tail
            expanded += len(part)
            if expanded > MAX_EXPANDED or not (part or pending):
                return None
    except zlib.error:
        return None
    return len(data) - len(stream.unused_data)


def _complete_zip(data: bytes) -> int | None:
    position = 0
    for _ in range(MAX_ENDINGS):
        position = data.find(b"PK\x05\x06", position)
        if position < 0 or position + 22 > len(data):
            return None
        end = position + 22 + int.from_bytes(data[position + 20 : position + 22], "little")
        if end <= len(data) and _zip_matches(data[:end]):
            return end
        position += 4
    return None


def _zip_matches(data: bytes) -> bool:
    """Whether every file in the archive has the right checksum. Files are read, not saved."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            return (
                0 < len(entries) <= MAX_ARCHIVE_ENTRIES
                and sum(entry.file_size for entry in entries) <= MAX_EXPANDED
                # Other methods can ask for a large amount of memory.
                and all(
                    entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and not entry.flag_bits & 1
                    for entry in entries
                )
                and archive.testzip() is None
            )
    except (zipfile.BadZipFile, zlib.error, ValueError, OSError, EOFError, NotImplementedError):
        return False


COMPLETE_CHECKS = (
    (b"\x89PNG", _complete_png),
    (b"\x1f\x8b", _complete_gzip),
    (b"PK\x03\x04", _complete_zip),
)


def identify(data: bytes) -> Content:
    """The strongest statement that can be made about these bytes."""
    name = recognize_strictly(data)
    if name:
        check = next((check for magic, check in COMPLETE_CHECKS if data.startswith(magic)), None)
        length = check(data) if check else None
        return Content("complete" if length else "signature", name, length)
    length = text_length(data)
    return Content("text", "Readable text", length) if length else Content("unknown")
