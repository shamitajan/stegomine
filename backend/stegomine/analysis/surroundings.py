"""Ask the picture itself whether an alarm of the pixel tests can be true.

Hidden data replaces bits by bits that do not follow from the picture. So pixels that agree in
everything else must then differ in the suspicious bit, and the more often, the more bits were
replaced. Three checks look for the opposite:

- The higher bits of a pixel decide the suspicious bit everywhere. Pictures with 16-bit color are
  the clearest case: their lowest bits are a copy of the highest ones.
- Pixels with the same surroundings have the same suspicious bit.
- The suspicious bit follows from the place in a small pattern, as after ordered dithering.

The checks only run for an alarm, and can only weaken it. They were chosen with the development
pictures of tools/benchmark and must not be changed without a new test set.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property
from typing import Literal

import cv2
import numpy as np

Reason = Literal["filled", "same", "dithering"]

COMPARE_SURROUNDINGS = False
"""Whether the second check of the list above is used.

It is switched off: one of 4,181 finds with half of the places or more was lost in `validation-4`,
and the limit was none.
"""
MOST_PIXELS = 1_000_000
"""Larger places are read in blocks of rows that are spread evenly."""
BLOCK = 64
GROUP_CAP = 32
"""Measured a second time with large groups counted as so many pixels."""
LEAST_PIXELS, LEAST_GROUPS = 300, 5
ERRORS = 3
ENOUGH = 0.4
"""Differences below this share of what the hidden data must cause contradict an alarm."""
TRIM = 0.1
"""The first and last part of a run of rows, whose ends are not exact."""
FILLED = 0.001
"""Below this, a plane was filled from the others, and something changed a few of its bits."""
FILL_PLANES = 4
FEW_COLORS = 256

PATTERN = 8
REDUCED, PATTERN_SHARE, PATTERN_HELP = 0.01, 0.01, 0.95
BANDS, FILLED_BANDS, BAND_VALUES, VALUE_SHARE = 16, 2, 4, 0.005

_MIX = np.uint32(0x9E3779B1)
_STEPS = np.array(
    [
        0x9E3779B1,
        0xC2B2AE3D,
        0x165667B1,
        0xD6E8FEB9,
        0xA0761D65,
        0xE7037ED1,
        0x8EBC6AF1,
        0x589965CD,
        0x1D8E4E27,
    ],
    np.uint32,
)


@dataclass(frozen=True)
class Spot:
    """One channel and plane that an alarm names."""

    plane: int
    channel: int
    share: float
    """Estimated share of replaced bits, from 0 to 1."""
    rows: tuple[int, int] | None = None
    """The rows of data in order, or None for the whole picture."""


@dataclass(frozen=True)
class _Difference:
    """How often two pixels of one group differ in the suspicious bit."""

    value: float
    error: float
    pixels: float
    groups: int


_NOTHING = _Difference(1.0, 1.0, 0, 0)


def least_difference(share: float) -> float:
    """The smallest difference within groups when this share of the bits is random."""
    return (1 - (1 - share) ** 2) / 2


def _compare(key: np.ndarray, bit: np.ndarray) -> tuple[_Difference, _Difference]:
    """Group pixels by key. The second result counts large groups less."""
    joined = np.sort((key * _MIX) & ~np.uint32(1) | bit)
    if len(joined) < 2:
        return _NOTHING, _NOTHING
    # Most groups often hold a single pixel, so only the others are looked up.
    same = (joined[1:] ^ joined[:-1]) < 2
    starts = np.flatnonzero(np.r_[same[0], same[1:] & ~same[:-1]])
    if not len(starts):
        return _NOTHING, _NOTHING
    ends = np.flatnonzero(np.r_[same[:-1] & ~same[1:], same[-1]]) + 1
    sizes = (ends - starts + 1).astype(float)
    so_far = np.cumsum(joined & 1, dtype=np.uint32)
    ones = so_far[ends] - so_far[starts] + (joined[starts] & 1)
    ones = ones.astype(float)
    differ = 2 * ones * (sizes - ones) / (sizes * (sizes - 1))
    results = []
    for weight in (sizes, np.minimum(sizes, GROUP_CAP)):
        total = weight.sum()
        value = (differ * weight).sum() / total
        error = (((differ - value) * weight) ** 2).sum() ** 0.5 / total
        results.append(_Difference(float(value), float(error), float(total), len(sizes)))
    return results[0], results[1]


def _by_value(histogram: np.ndarray, plane: int) -> tuple[float, int]:
    """The difference among pixels with the same higher bits, and how many such values are common.

    It is exactly 0 when the higher bits decide this bit everywhere.
    """
    pairs = histogram.reshape(128 >> plane, 2, -1).sum(2).astype(float)
    sizes = pairs.sum(1)
    total = sizes.sum()
    if not total:
        return 1.0, 0
    several = sizes > 1
    zeros, ones = pairs[several].T
    differ = (2 * zeros * ones / (sizes[several] - 1)).sum() / total
    return float(differ), int((sizes >= max(8, total * VALUE_SHARE)).sum())


def _histogram(values: np.ndarray) -> np.ndarray:
    return np.bincount(values.ravel(), minlength=256)


def _blocks(start: int, end: int, width: int) -> list[tuple[int, int]]:
    most = max(BLOCK, MOST_PIXELS // width)
    if end - start <= most:
        return [(start, end)]
    starts = np.linspace(start, end - BLOCK, most // BLOCK).astype(int)
    return [(int(first), int(first) + BLOCK) for first in starts]


def _pieces(blocks: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Few rows at a time are faster, because they fit into the cache of the processor."""
    return [
        (first, min(first + BLOCK, end))
        for start, end in blocks
        for first in range(start, end, BLOCK)
    ]


@dataclass(frozen=True)
class _Pixels:
    """The pixels of a place, without those at the edge of the picture."""

    value: np.ndarray
    """The higher bits of the pixel."""
    around: np.ndarray
    """One number for the higher bits of the pixel and its 8 neighbors."""
    uneven: np.ndarray
    """Whether any neighbor differs in them."""
    small: np.ndarray
    large: np.ndarray
    """The place in a pattern of 4 by 4 and of 8 by 8 pixels."""
    bit: np.ndarray


def _position(rows: np.ndarray, columns: np.ndarray, side: int) -> np.ndarray:
    down, across = (rows % side * side).astype(np.uint32), (columns % side).astype(np.uint32)
    step = np.uint32(0xD1342545)
    return ((down * step)[:, None] + across * step).ravel()


def _pixels(values: np.ndarray, plane: int, start: int, end: int) -> _Pixels:
    height, width = values.shape
    parts = []
    for first, last in _pieces(_blocks(max(1, start), min(height - 1, end), width)):
        higher = (values[first - 1 : last + 1] >> (plane + 1)).astype(np.uint32)
        middle = higher[1:-1, 1:-1]
        around = np.zeros(middle.shape, np.uint32)
        uneven = np.zeros(middle.shape, bool)
        for number, step in enumerate(_STEPS):
            row, column = divmod(number, 3)
            neighbor = higher[row : row + last - first, column : column + width - 2]
            around += neighbor * step
            uneven |= neighbor != middle
        rows, columns = np.arange(first, last), np.arange(1, width - 1)
        bit = (values[first:last, 1:-1] >> plane & 1).astype(np.uint32)
        parts.append(
            (
                middle.ravel(),
                around.ravel(),
                uneven.ravel(),
                _position(rows, columns, PATTERN // 2),
                _position(rows, columns, PATTERN),
                bit.ravel(),
            )
        )
    return _Pixels(*(np.concatenate(part) for part in zip(*parts, strict=True)))


def _pattern_share(values: np.ndarray, levels: np.ndarray) -> float:
    """How much of the local variation follows from the place in the 8 by 8 pattern.

    `levels` numbers the values that the channel uses. Dithering changes a pixel by one such
    number, so larger steps belong to the picture and are left out.
    """
    height, width = values.shape
    counts, sums = np.zeros(PATTERN**2), np.zeros(PATTERN**2)
    squares = 0.0
    if height <= 2 * PATTERN or width <= 2 * PATTERN:
        return 0.0
    for first, last in _blocks(PATTERN, height - PATTERN, width):
        part = levels[values[first - PATTERN : last + PATTERN]]
        part = part - cv2.blur(part, (PATTERN, PATTERN))
        part = part[PATTERN:-PATTERN, PATTERN:-PATTERN]
        rows, columns = np.arange(first, last), np.arange(PATTERN, width - PATTERN)
        place = (rows % PATTERN)[:, None] * PATTERN + columns % PATTERN
        near = np.abs(part) < 2
        part, place = part[near], place[near]
        counts += np.bincount(place, minlength=PATTERN**2)
        sums += np.bincount(place, part, PATTERN**2)
        squares += float((part.astype(float) ** 2).sum())
    total = counts.sum()
    if total < 4 * PATTERN**2:
        return 0.0
    mean = sums.sum() / total
    variation = squares - total * mean**2
    explained = ((sums / np.maximum(counts, 1) - mean) ** 2 * counts).sum()
    # Chance alone explains a little, too.
    return float(explained / max(variation, 1e-9) - (PATTERN**2 - 1) / total)


class Picture:
    """A picture with an alarm. Everything is measured when it is first needed, and only once."""

    def __init__(self, rgb: np.ndarray, spots: Iterable[Spot]) -> None:
        self._rgb = rgb
        self._planes = {spot.plane for spot in spots}
        self._histograms: dict[int, list[np.ndarray]] = {}
        self._compared: dict[tuple[int, ...], tuple[_Difference, _Difference]] = {}
        # Only the last place, because its pixels take much memory.
        self._place: tuple[tuple[int, ...], _Pixels] | None = None

    def _bands(self, channel: int) -> list[np.ndarray]:
        if channel not in self._histograms:
            parts = np.array_split(self._rgb[:, :, channel], BANDS)
            self._histograms[channel] = [_histogram(part) for part in parts]
        return self._histograms[channel]

    def _pixels(self, channel: int, plane: int, start: int, end: int) -> _Pixels:
        key = channel, plane, start, end
        if self._place is None or self._place[0] != key:
            self._place = None
            self._place = key, _pixels(self._rgb[:, :, channel], plane, start, end)
        return self._place[1]

    @cached_property
    def _patterned(self) -> bool:
        """Whether the place in a small pattern matters in most channels."""
        shares = []
        for channel in range(3):
            used = sum(self._bands(channel)) > 0
            levels = (np.cumsum(used) - 1).astype(np.float32)
            shares.append(_pattern_share(self._rgb[:, :, channel], levels))
        return sorted(shares)[1] > PATTERN_SHARE

    @cached_property
    def _few_colors(self) -> bool:
        """Whether hardly any colors remain without the suspicious planes."""
        mask = np.uint8(255 - sum(1 << plane for plane in self._planes))
        seen = np.zeros(1 << 24, bool)
        for part in np.array_split(self._rgb, max(1, self._rgb.size // (3 * MOST_PIXELS))):
            red, green, blue = ((part[:, :, index] & mask).ravel() for index in range(3))
            seen[red.astype(np.uint32) << 16 | green.astype(np.uint32) << 8 | blue] = True
        return int(np.count_nonzero(seen)) <= FEW_COLORS

    def _differences(self, channel: int) -> list[float]:
        whole = sum(self._bands(channel))
        return [_by_value(whole, plane)[0] for plane in range(8)]

    def reason(self, spot: Spot) -> Reason | None:
        """What speaks against hidden data here, or None."""
        height, width, _ = self._rgb.shape
        if height < 3 or width < 3:
            return None
        start, end = spot.rows or (0, height)
        planes = self._differences(spot.channel)
        if spot.rows is None:
            own, pixels = planes[spot.plane], height * width
        else:
            part = self._rgb[start:end, :, spot.channel]
            own, pixels = _by_value(_histogram(part), spot.plane)[0], part.size
        if own == 0 and pixels >= LEAST_PIXELS:
            # Exceptions in other rows are data, too, and only the rows of the alarm are wrong.
            return "filled" if planes[spot.plane] == 0 else None
        others = [planes[plane] for plane in range(FILL_PLANES) if plane != spot.plane]
        # Something changed a plane that the others decide, which speaks for the alarm.
        comparable = COMPARE_SURROUNDINGS and min(others) >= FILLED and not self._few_colors
        if comparable and self._alike(spot, start, end):
            return "same"
        return "dithering" if self._dithered(spot, planes, start, end) else None

    def _alike(self, spot: Spot, start: int, end: int) -> bool:
        trim = int((end - start) * TRIM) if spot.rows else 0
        limit = ENOUGH * least_difference(spot.share)
        if max(1, start + trim) >= min(len(self._rgb) - 1, end - trim):
            return False
        # Quick keys come first, and one clear contradiction is enough.
        return any(
            result.pixels >= LEAST_PIXELS
            and result.groups >= LEAST_GROUPS
            and result.value + ERRORS * result.error < limit
            for number in range(4)
            for result in self._compare(spot.channel, spot.plane, start + trim, end - trim, number)
        )

    def _compare(
        self, channel: int, plane: int, start: int, end: int, number: int
    ) -> tuple[_Difference, _Difference]:
        """One of four ways to group the pixels. Several tests often name the same place."""
        key = channel, plane, start, end, number
        if key not in self._compared:
            pixels, bit = self._pixels(channel, plane, start, end), None
            if number == 0:
                group = pixels.value + np.uint32(1)
            elif number == 1:
                group = pixels.around
            elif number == 2:
                group, bit = pixels.around[pixels.uneven], pixels.bit[pixels.uneven]
            else:
                group = pixels.around + pixels.small
            self._compared[key] = _compare(group, pixels.bit if bit is None else bit)
        return self._compared[key]

    def _dithered(self, spot: Spot, planes: list[float], start: int, end: int) -> bool:
        """Whether the plane is the lowest one that holds a picture made by ordered dithering."""
        if not spot.plane or min(planes[: spot.plane]) >= REDUCED or not self._patterned:
            return False
        filled = 0
        for band in self._bands(spot.channel):
            differ, values = _by_value(band, spot.plane)
            filled += differ < FILLED and values >= BAND_VALUES
        # Data hidden in a filled plane leaves other parts of it untouched.
        if filled >= FILLED_BANDS or max(1, start) >= min(len(self._rgb) - 1, end):
            return False
        pixels = self._pixels(spot.channel, spot.plane, start, end)
        without = self._compare(spot.channel, spot.plane, start, end, 1)[0]
        known = _compare(pixels.around + pixels.large, pixels.bit)[0]
        return known.value < PATTERN_HELP * without.value
