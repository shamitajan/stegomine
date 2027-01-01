"""Read the bits of chosen channels and planes as plain bytes, whatever program wrote them.

Nothing here decides whether the bytes mean anything. The STEGOMINE format is read by `engine`.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Literal

import numpy as np

from ..core.image import LoadedImage
from ..errors import StegomineError
from .container import HEADER_BYTES, SEED_BYTES
from .lsb import Placement, samples_needed

CHANNELS = "RGBA"
# Bytes read in one step, which bounds the memory for expanded bits.
STEP = 256 * 1024


@dataclass(frozen=True)
class Layout:
    """How bits are arranged. The bits of one sample are read first, then the next channel."""

    channels: str = "RGB"
    """Reading order within a pixel, such as RGB or BGR."""
    planes: tuple[int, ...] = (0,)
    """Reading order within a sample. Plane 0 is the lowest bit."""
    order: Literal["rows", "columns"] = "rows"
    first_bit: Literal["highest", "lowest"] = "highest"
    """Which bit of a byte is stored first."""
    end_marker: bool = False
    """Every ninth bit says whether the byte before it was the last one."""
    seed: bytes | None = None
    """Read in the scattered order of STEGOMINE, behind the place of its header."""
    skip_bits: int = 0
    """Bits in front of the first byte, for data that does not start at a whole byte."""

    def __post_init__(self) -> None:
        if (
            not self.channels
            or len(set(self.channels)) != len(self.channels)
            or not set(self.channels) <= set(CHANNELS)
        ):
            raise StegomineError(
                "invalid_channels", "Choose each of the R, G, B and A channels at most once.", 422
            )
        if (
            not self.planes
            or len(set(self.planes)) != len(self.planes)
            or not all(0 <= plane <= 7 for plane in self.planes)
        ):
            raise StegomineError(
                "invalid_planes", "Choose 1 to 8 different bit planes from 0 to 7.", 422
            )
        if self.seed is not None and len(self.seed) != SEED_BYTES:
            raise StegomineError("invalid_seed", "A seed has 8 bytes.", 422)
        if not 0 <= self.skip_bits <= 7:
            raise StegomineError("invalid_skip", "Choose 0 to 7 bits to skip.", 422)

    @property
    def bits_per_byte(self) -> int:
        return 9 if self.end_marker else 8


class RawReader:
    """The bytes of one layout. Only the parts that are asked for are read."""

    def __init__(self, image: LoadedImage, layout: Layout) -> None:
        if "A" in layout.channels and image.alpha is None:
            raise StegomineError("no_transparency", "This image has no transparency channel.", 422)
        self.layout = layout
        self._sources = [
            image.alpha if name == "A" else image.rgb[:, :, "RGB".index(name)]
            for name in layout.channels
        ]
        self._shape = (image.height, image.width)
        samples = image.width * image.height * len(layout.channels)
        planes = len(layout.planes)
        self._placement = None
        if layout.seed is not None:
            start = samples_needed(HEADER_BYTES, planes)
            samples = max(0, samples - start)
            self._placement = Placement(start, samples, layout.seed)
        self.capacity = max(0, samples * planes - layout.skip_bits) // layout.bits_per_byte
        """How many whole bytes this layout holds."""

    def _samples(self, first: int, count: int) -> np.ndarray:
        """`count` samples of the reading order, starting at `first`."""
        width = len(self._sources)
        if self._placement is None:
            start, stop = first // width, -(-(first + count) // width)
            pixels = np.arange(start, stop, dtype=np.int64)
            rows, columns = self._position(pixels)
            values = np.stack([source[rows, columns] for source in self._sources], axis=1)
            return values.reshape(-1)[first - start * width :][:count]
        order = self._placement.select(first, count)
        if isinstance(order, slice):
            order = np.arange(order.start, order.stop, dtype=np.int64)
        rows, columns = self._position(order // width)
        channel = order % width
        values = np.empty(count, dtype=np.uint8)
        for index, source in enumerate(self._sources):
            chosen = channel == index
            values[chosen] = source[rows[chosen], columns[chosen]]
        return values

    def _position(self, pixels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        height, width = self._shape
        if self.layout.order == "rows":
            return np.divmod(pixels, width)
        columns, rows = np.divmod(pixels, height)
        return rows, columns

    def _bits(self, first: int, count: int) -> np.ndarray:
        planes = self.layout.planes
        start, stop = first // len(planes), -(-(first + count) // len(planes))
        values = self._samples(start, stop - start)
        bits = np.empty((len(values), len(planes)), dtype=np.uint8)
        for column, plane in enumerate(planes):
            bits[:, column] = (values >> plane) & 1
        return bits.reshape(-1)[first - start * len(planes) :][:count]

    def _parts(self, offset: int, length: int) -> Iterator[bytes]:
        size = self.layout.bits_per_byte
        bitorder = "big" if self.layout.first_bit == "highest" else "little"
        for start in range(offset, offset + length, STEP):
            count = min(STEP, offset + length - start)
            first = start * size + self.layout.skip_bits
            bits = self._bits(first, count * size).reshape(count, size)
            last = np.flatnonzero(bits[:, 8]) if self.layout.end_marker else ()
            if len(last):
                bits = bits[: last[0] + 1]
            yield np.packbits(bits[:, :8], axis=1, bitorder=bitorder).tobytes()
            if len(last):
                return

    def read(self, offset: int, length: int) -> bytes:
        """At most `length` bytes. Fewer at the end of the image or behind an end marker."""
        if offset < 0 or length < 0:
            raise ValueError("offset and length must not be negative")
        if offset >= self.capacity:
            raise StegomineError(
                "outside_layout",
                "That position is behind the last byte of this layout.",
                422,
                capacity_bytes=self.capacity,
            )
        return b"".join(self._parts(offset, min(length, self.capacity - offset)))
