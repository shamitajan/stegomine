"""Try the layouts that common programs use, and keep those that hold something readable."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import product

from .. import config
from ..core.image import LoadedImage
from ..stego.raw import Layout, RawReader
from .content import (
    Content,
    identify,
    readable_start,
    recognize_strictly,
    sized_text,
    text_length,
)

SAMPLE_BYTES = 512
PREVIEW_BYTES = 64
MAX_HITS = 20

CHANNELS = ("RGB", "BGR", "R", "G", "B")
CHANNELS_WITH_ALPHA = ("RGBA", "ABGR", "A")
PLANES = (
    *((plane,) for plane in range(8)),
    (1, 0),
    (0, 1),
    (2, 1, 0),
    (3, 2, 1, 0),
    (7, 6, 5, 4, 3, 2, 1, 0),
)
# All planes together are the plain color values. There, dark or even areas of a picture often read
# like text, so only signatures count.
TEXT_PLANES = PLANES[:-1]
# Base64 and hexadecimal text looks random, and in higher planes pictures often look the same.
ENCODED_PLANES = ((0,), (1,), (1, 0), (0, 1), (2, 1, 0))
# Some programs store the size in front of the data.
OFFSETS = (0, 4, 8)
PREFIX_BYTES = 4
PREFIXED_TEXT_MINIMUM = 8


@dataclass(frozen=True)
class LayoutHit:
    layout: Layout
    offset: int
    """Bytes in front of the content."""
    content: Content
    preview: str
    """The start as text. Other bytes are shown as dots."""


def layouts(has_alpha: bool) -> Iterator[Layout]:
    channels = (*CHANNELS, *CHANNELS_WITH_ALPHA) if has_alpha else CHANNELS
    for order, names, planes, first in product(
        ("rows", "columns"), channels, PLANES, ("highest", "lowest")
    ):
        yield Layout(names, planes, order, first)
    # The layout of the program stepic: a ninth bit after each byte marks the end.
    yield Layout(end_marker=True)


def describe_layout(layout: Layout) -> str:
    """The layout in words, for findings and reports."""
    planes = ", ".join(map(str, layout.planes))
    noun = "plane" if len(layout.planes) == 1 else "planes"
    parts = [f"{layout.channels}, {noun} {planes}, {layout.order}", f"{layout.first_bit} bit first"]
    if layout.end_marker:
        parts.append("every ninth bit marks the end")
    if layout.skip_bits:
        parts.append(f"{layout.skip_bits} bit{'s' if layout.skip_bits > 1 else ''} skipped")
    if layout.seed is not None:
        parts.append(f"scattered with seed {layout.seed.hex()}")
    return ", ".join(parts)


def describe_content(content: Content) -> str:
    size = f", {content.length:,} bytes" if content.length else ""
    return {
        "complete": f"complete {content.name}{size}, its checksums match",
        "signature": f"recognized start, {content.name}",
        "text": f"{'JSON data' if content.name == 'JSON data' else 'readable text'}{size}",
        "unknown": "nothing recognized",
    }[content.kind]


def printable(data: bytes) -> str:
    return "".join(chr(byte) if 32 <= byte < 127 else "." for byte in data)


def preview(data: bytes, content: Content) -> str:
    """The start as text. Text in other scripts is shown as such."""
    if content.kind != "text":
        return printable(data)
    text = readable_start(data)
    shown = "".join(char if char.isprintable() else "." for char in text)
    # A character can be cut off at the end of the sample.
    rest = len(data) - len(text.encode())
    return shown + (printable(data[-rest:]) if rest else "")


def _prefixed_text(start: bytes, capacity: int, encoded: bool) -> int:
    """The size that the first four bytes announce, when exactly that much text follows."""
    rest = start[PREFIX_BYTES:]
    for order in ("big", "little"):
        size = int.from_bytes(start[:PREFIX_BYTES], order)
        if PREFIXED_TEXT_MINIMUM <= size <= capacity - PREFIX_BYTES:
            if sized_text(rest[:size], encoded, size > len(rest)):
                return size
    return 0


def _look(start: bytes, layout: Layout, capacity: int) -> tuple[int, int] | None:
    """Offset and known size of something recognizable. A size of 0 means unknown."""
    for offset in OFFSETS:
        if recognize_strictly(start[offset:]):
            return offset, 0
    if layout.planes in TEXT_PLANES:
        encoded = layout.planes in ENCODED_PLANES
        if text_length(start, encoded):
            return 0, 0
        size = _prefixed_text(start, capacity, encoded)
        if size:
            return PREFIX_BYTES, size
    return None


def search(image: LoadedImage) -> tuple[LayoutHit, ...]:
    """Read the first bytes of every layout. Only layouts with a match are read further."""
    hits: list[LayoutHit] = []
    seen: set[bytes] = set()
    for layout in layouts(image.alpha is not None):
        reader = RawReader(image, layout)
        if reader.capacity < PREFIXED_TEXT_MINIMUM:
            continue
        start = reader.read(0, SAMPLE_BYTES)
        found = _look(start, layout, reader.capacity)
        # A gray picture gives the same bytes for every channel.
        if found is None or start in seen:
            continue
        seen.add(start)
        offset, size = found
        if size:
            content = Content("text", "Readable text", size)
        else:
            content = identify(reader.read(offset, config.MAX_RAW_BYTES))
        hits.append(
            LayoutHit(layout, offset, content, preview(start[offset:][:PREVIEW_BYTES], content))
        )
        if len(hits) == MAX_HITS:
            break
    return tuple(hits)
