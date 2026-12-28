"""Read everything a PNG file stores besides its pixels."""

from __future__ import annotations

import struct
import zlib
from collections import OrderedDict
from dataclasses import dataclass

from PIL import ExifTags, Image

from ..core.image import LoadedImage

MAX_TEXT = 4_000
MAX_ENTRIES = 100
MAX_INFLATED = 1024 * 1024
PREVIEW_BYTES = 32

KNOWN_CHUNKS = {
    "IHDR": "Image header",
    "PLTE": "Color palette",
    "IDAT": "Pixel data",
    "IEND": "End of image",
    "tRNS": "Transparency",
    "cHRM": "Color space",
    "gAMA": "Gamma",
    "iCCP": "Color profile",
    "sBIT": "Significant bits",
    "sRGB": "Standard color space",
    "cICP": "Color space",
    "mDCV": "Display color volume",
    "cLLI": "Light level",
    "bKGD": "Background color",
    "hIST": "Palette histogram",
    "pHYs": "Pixel density",
    "sPLT": "Suggested palette",
    "tIME": "Last modified",
    "tEXt": "Text",
    "zTXt": "Compressed text",
    "iTXt": "International text",
    "eXIf": "Exif data",
}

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
class ChunkSummary:
    kind: str
    description: str | None
    """None when the chunk type is not in the PNG standard."""
    count: int
    total_bytes: int


@dataclass(frozen=True)
class Entry:
    source: str
    name: str
    value: str
    truncated: bool = False


@dataclass(frozen=True)
class Trailing:
    length: int
    recognized_as: str | None
    preview_hex: str


@dataclass(frozen=True)
class Metadata:
    chunks: tuple[ChunkSummary, ...]
    entries: tuple[Entry, ...]
    entries_omitted: int
    trailing: Trailing | None

    @property
    def unknown_chunks(self) -> tuple[ChunkSummary, ...]:
        return tuple(chunk for chunk in self.chunks if chunk.description is None)


def _entry(source: str, name: str, value: str) -> Entry:
    clean = "".join(char if char.isprintable() or char in "\n\t" else "\ufffd" for char in value)
    label = "".join(char if char.isprintable() else "\ufffd" for char in name)[:200]
    return Entry(source, label, clean[:MAX_TEXT], len(clean) > MAX_TEXT)


def _inflate(data: bytes) -> bytes:
    return zlib.decompressobj().decompress(data, MAX_INFLATED)


def _read_text(kind: str, data: bytes) -> Entry:
    keyword, _, rest = data.partition(b"\0")
    name = keyword.decode("latin-1")
    if kind == "tEXt":
        return _entry(kind, name, rest.decode("latin-1"))
    if kind == "zTXt":
        return _entry(kind, name, _inflate(rest[1:]).decode("latin-1"))
    compressed = rest[:1] == b"\1"
    _, _, text = rest[2:].split(b"\0", 2)
    return _entry(kind, name, (_inflate(text) if compressed else text).decode("utf-8", "replace"))


def _read_exif(data: bytes) -> list[Entry]:
    exif = Image.Exif()
    exif.load(data)
    entries = []
    groups = [(ExifTags.TAGS, exif)]
    groups.append((ExifTags.TAGS, exif.get_ifd(ExifTags.IFD.Exif)))
    groups.append((ExifTags.GPSTAGS, exif.get_ifd(ExifTags.IFD.GPSInfo)))
    pointers = {int(ExifTags.IFD.Exif), int(ExifTags.IFD.GPSInfo)}
    for names, group in groups:
        for tag, value in group.items():
            if tag in pointers:
                continue
            shown = f"{len(value)} bytes" if isinstance(value, bytes) else str(value)
            entries.append(_entry("eXIf", names.get(tag, f"Tag {tag}"), shown))
    return entries


def _read_simple(kind: str, data: bytes) -> list[Entry]:
    if kind == "tIME":
        year, month, day, hour, minute, second = struct.unpack(">HBBBBB", data)
        moment = f"{year:04}-{month:02}-{day:02} {hour:02}:{minute:02}:{second:02} UTC"
        return [_entry(kind, "Last modified", moment)]
    if kind == "gAMA":
        return [_entry(kind, "Gamma", f"{struct.unpack('>I', data)[0] / 100_000:g}")]
    if kind == "iCCP":
        return [_entry(kind, "Color profile", data.partition(b"\0")[0].decode("latin-1"))]
    if kind == "pHYs":
        across, down, unit = struct.unpack(">IIB", data)
        density = f"{across} × {down} pixels per {'meter' if unit == 1 else 'unit'}"
        return [_entry(kind, "Pixel density", density)]
    return []


def inspect(image: LoadedImage) -> Metadata:
    totals: OrderedDict[str, list[int]] = OrderedDict()
    entries: list[Entry] = []
    omitted = 0
    for chunk in image.structure.chunks:
        total = totals.setdefault(chunk.kind, [0, 0])
        total[0] += 1
        total[1] += chunk.length
        if chunk.kind not in ("tEXt", "zTXt", "iTXt", "eXIf", "tIME", "gAMA", "iCCP", "pHYs"):
            continue
        if len(entries) >= MAX_ENTRIES:
            omitted += 1
            continue
        data = image.data[chunk.offset : chunk.offset + chunk.length]
        try:
            if chunk.kind in ("tEXt", "zTXt", "iTXt"):
                entries.append(_read_text(chunk.kind, data))
            elif chunk.kind == "eXIf":
                entries.extend(_read_exif(data))
            else:
                entries.extend(_read_simple(chunk.kind, data))
        except (ValueError, struct.error, zlib.error, OSError, SyntaxError, KeyError, TypeError):
            entries.append(_entry(chunk.kind, "Unreadable", f"{chunk.length} bytes"))

    trailing = None
    if image.structure.trailing_bytes:
        extra = image.data[-image.structure.trailing_bytes :]
        name = next((name for magic, name in SIGNATURES if extra.startswith(magic)), None)
        trailing = Trailing(len(extra), name, extra[:PREVIEW_BYTES].hex(" "))
    return Metadata(
        chunks=tuple(
            ChunkSummary(kind, KNOWN_CHUNKS.get(kind), count, size)
            for kind, (count, size) in totals.items()
        ),
        entries=tuple(entries[:MAX_ENTRIES]),
        entries_omitted=omitted + max(0, len(entries) - MAX_ENTRIES),
        trailing=trailing,
    )
