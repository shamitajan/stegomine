"""Describe bytes that do not belong to a picture, without opening or running them."""

from __future__ import annotations

from dataclasses import dataclass

PREVIEW_BYTES = 32

SIGNATURES = (
    (b"PK\x03\x04", "ZIP archive or Office document"),
    (b"\x89PNG\r\n\x1a\n", "PNG image"),
    (b"\xff\xd8\xff", "JPEG image"),
    (b"%PDF-", "PDF document"),
    (b"Rar!\x1a\x07", "RAR archive"),
    (b"7z\xbc\xaf\x27\x1c", "7-Zip archive"),
    (b"\x1f\x8b", "gzip data"),
    (b"MZ", "Windows program"),
    (b"\x7fELF", "Linux program"),
)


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
