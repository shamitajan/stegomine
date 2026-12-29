"""Bit replacement in chosen bit planes of a flat array of color samples."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterator, Sequence

import numpy as np

# A multiple of 3 so that every chunk ends on a sample boundary at 1 to 4 bits.
_CHUNK_BYTES = 3 * 256 * 1024


def lowest(bits: int) -> tuple[int, ...]:
    """The planes of the lowest `bits` bits, highest first."""
    return tuple(range(bits - 1, -1, -1))


def _planes(bits: int | Sequence[int]) -> tuple[int, ...]:
    return lowest(bits) if isinstance(bits, int) else tuple(bits)


def samples_needed(byte_count: int, bits: int) -> int:
    return -(-byte_count * 8 // bits)


def _to_groups(data: bytes, bits: int) -> np.ndarray:
    """Split bytes into values of `bits` bits, most significant first, padded with zeros."""
    stream = np.unpackbits(np.frombuffer(data, dtype=np.uint8))
    padding = -len(stream) % bits
    if padding:
        stream = np.concatenate((stream, np.zeros(padding, dtype=np.uint8)))
    groups = np.zeros(len(stream) // bits, dtype=np.uint8)
    for column in range(bits):
        groups = (groups << 1) | stream[column::bits]
    return groups


def _from_groups(groups: np.ndarray, bits: int, byte_count: int) -> bytes:
    stream = np.empty(len(groups) * bits, dtype=np.uint8)
    for column in range(bits):
        stream[column::bits] = (groups >> (bits - 1 - column)) & 1
    return np.packbits(stream[: byte_count * 8]).tobytes()


def _spread(groups: np.ndarray, planes: tuple[int, ...]) -> np.ndarray:
    """Move the bits of each group to their planes. The first plane takes the highest bit."""
    if planes == lowest(len(planes)):
        return groups
    result = np.zeros_like(groups)
    for position, plane in enumerate(reversed(planes)):
        result |= ((groups >> position) & 1) << plane
    return result


def _gather(values: np.ndarray, planes: tuple[int, ...]) -> np.ndarray:
    """The reverse of `_spread`. Bits in other planes are ignored."""
    if planes == lowest(len(planes)):
        return values & np.uint8((1 << len(planes)) - 1)
    result = np.zeros_like(values)
    for position, plane in enumerate(reversed(planes)):
        result |= ((values >> plane) & 1) << position
    return result


class Placement:
    """Maps payload order to sample order within a region of the image.

    Scattered order is position = (a * i + b) mod size, with a and b taken from
    SHA-256 of the seed. It visits every sample exactly once. The formula is part of
    the file format, so it does not depend on any library's random generator.
    """

    def __init__(self, start: int, size: int, seed: bytes | None) -> None:
        self.start = start
        self.size = size
        self.scattered = seed is not None
        self.step, self.offset = 1, 0
        if seed is not None and size > 1:
            material = hashlib.sha256(b"stegomine-scatter-v1" + seed).digest()
            step = max(1, size // 4) + int.from_bytes(material[:8], "big") % max(1, size // 2)
            while math.gcd(step, size) != 1:
                step += 1
            self.step = step
            self.offset = int.from_bytes(material[8:16], "big") % size

    def select(self, first: int, count: int) -> slice | np.ndarray:
        if not self.scattered:
            return slice(self.start + first, self.start + first + count)
        order = np.arange(first, first + count, dtype=np.uint64)
        order = (order * np.uint64(self.step) + np.uint64(self.offset)) % np.uint64(self.size)
        return order.astype(np.int64) + self.start


def _chunks(byte_count: int, bits: int) -> Iterator[tuple[int, int, int]]:
    """Yield (byte offset, byte count, first sample) for each chunk."""
    for offset in range(0, byte_count, _CHUNK_BYTES):
        yield offset, min(_CHUNK_BYTES, byte_count - offset), offset * 8 // bits


def write(
    samples: np.ndarray, data: bytes, bits: int | Sequence[int], placement: Placement
) -> None:
    """Store data in the lowest `bits` bits, or in the listed planes, highest first."""
    planes = _planes(bits)
    bits = len(planes)
    if samples_needed(len(data), bits) > placement.size:
        raise ValueError("data does not fit in the region")
    keep = np.uint8(0xFF & ~sum(1 << plane for plane in planes))
    for offset, count, first in _chunks(len(data), bits):
        groups = _to_groups(data[offset : offset + count], bits)
        where = placement.select(first, len(groups))
        samples[where] = (samples[where] & keep) | _spread(groups, planes)


def read(
    samples: np.ndarray, byte_count: int, bits: int | Sequence[int], placement: Placement
) -> bytes:
    planes = _planes(bits)
    bits = len(planes)
    if samples_needed(byte_count, bits) > placement.size:
        raise ValueError("data does not fit in the region")
    parts = []
    for _, count, first in _chunks(byte_count, bits):
        where = placement.select(first, samples_needed(count, bits))
        parts.append(_from_groups(_gather(samples[where], planes), bits, count))
    return b"".join(parts)
