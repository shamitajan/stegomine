"""Measurements of one image. Nothing here decides what a value means."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.stats import chi2

CHANNELS = "RGB"
PREFIXES = (0.01, 0.02, 0.03, 0.05, 0.075, *(round(0.1 + step * 0.05, 2) for step in range(19)))

# Below this many pixels the chi-square test has too little data to reject anything,
# so a high p-value would only reflect the small sample.
MIN_CHI_PIXELS = 10_000
MIN_CHI_GROUPS = 16
MIN_EXPECTED = 5
_ROWS = 256


@dataclass(frozen=True)
class ChiPoint:
    portion: float
    """Share of the image tested, counted from the top left."""
    p_value: float | None


@dataclass(frozen=True)
class PlaneStatistics:
    plane: int
    ones: float
    """Share of pixels whose bit is 1."""
    transitions: float | None
    """Share of horizontal neighbors whose bits differ. Random bits give about 0.5."""
    entropy: float
    """Shannon entropy in bits per byte, after packing neighboring bits into bytes. Maximum 8."""


@dataclass(frozen=True)
class ChannelStatistics:
    channel: str
    histogram: tuple[int, ...]
    minimum: int
    maximum: int
    mean: float
    deviation: float
    distinct_values: int
    entropy: float
    """Shannon entropy of pixel values, in bits. Maximum 8."""
    planes: tuple[PlaneStatistics, ...]
    chi_square: tuple[ChiPoint, ...]
    sample_pair_estimate: float | None
    """Estimated share of pixels carrying replaced LSBs, or None without a usable solution."""


def entropy(counts: np.ndarray) -> float:
    total = counts.sum()
    if total == 0:
        return 0.0
    share = counts[counts > 0] / total
    return max(0.0, float(-(share * np.log2(share)).sum()))


def chi_square_p(histogram: np.ndarray) -> float | None:
    """Westfeld and Pfitzmann's test for equal counts within each pair of values.

    LSB replacement evens out the counts of values 2i and 2i + 1. As published, the
    statistic uses one member of each pair, so evenly mixed pairs give a p-value near 1
    and ordinary images usually give one near 0.
    """
    even, odd = histogram[::2].astype(float), histogram[1::2].astype(float)
    expected = (even + odd) / 2
    used = expected >= MIN_EXPECTED
    groups = int(used.sum())
    if groups < MIN_CHI_GROUPS:
        return None
    statistic = float(((even[used] - expected[used]) ** 2 / expected[used]).sum())
    return float(chi2.sf(statistic, groups - 1))


def _chi_curve(values: np.ndarray) -> tuple[ChiPoint, ...]:
    flat = values.reshape(-1)
    histogram = np.zeros(256, dtype=np.int64)
    points, done = [], 0
    for portion in PREFIXES:
        end = round(flat.size * portion)
        histogram += np.bincount(flat[done:end], minlength=256)
        done = end
        enough = end >= MIN_CHI_PIXELS
        points.append(ChiPoint(portion, chi_square_p(histogram) if enough else None))
    return tuple(points)


def _planes(values: np.ndarray) -> tuple[PlaneStatistics, ...]:
    rows, columns = values.shape
    result = []
    for plane in range(8):
        ones = changes = 0
        packed = np.zeros(256, dtype=np.int64)
        for top in range(0, rows, _ROWS):
            bits = (values[top : top + _ROWS] >> plane) & 1
            ones += int(np.count_nonzero(bits))
            changes += int(np.count_nonzero(bits[:, 1:] != bits[:, :-1]))
            whole = bits[:, : columns // 8 * 8]
            packed += np.bincount(np.packbits(whole, axis=1).reshape(-1), minlength=256)
        neighbors = rows * (columns - 1)
        result.append(
            PlaneStatistics(
                plane=plane,
                ones=ones / values.size,
                transitions=changes / neighbors if neighbors else None,
                entropy=entropy(packed),
            )
        )
    return tuple(result)


def sample_pair_estimate(values: np.ndarray) -> float | None:
    """Dumitrescu, Wu and Wang's sample pair analysis on horizontal and vertical neighbors."""
    x = y = z = w = pairs = 0

    def count(u: np.ndarray, v: np.ndarray) -> None:
        nonlocal x, y, z, w, pairs
        even = (v & 1) == 0
        less, greater = u < v, u > v
        x += int(np.count_nonzero((even & less) | (~even & greater)))
        y += int(np.count_nonzero((even & greater) | (~even & less)))
        z += int(np.count_nonzero(u == v))
        w += int(np.count_nonzero((u ^ v) == 1))
        pairs += u.size

    for top in range(0, values.shape[0], _ROWS):
        block = values[top : top + _ROWS]
        count(block[:, :-1], block[:, 1:])
        # One row of overlap keeps the vertical pairs that cross a block edge.
        block = values[top : top + _ROWS + 1]
        count(block[:-1], block[1:])
    a = (w + z) / 2
    b = 2 * x - pairs
    c = y - x
    if pairs == 0 or a == 0:
        return None
    discriminant = b * b - 4 * a * c
    if discriminant < 0:
        return None
    root = math.sqrt(discriminant)
    estimate = min(((-b + root) / (2 * a), (-b - root) / (2 * a)), key=abs)
    return estimate if -1 <= estimate <= 1 else None


def measure_channel(name: str, values: np.ndarray) -> ChannelStatistics:
    histogram = np.bincount(values.reshape(-1), minlength=256)
    levels = np.arange(256)
    mean = float((histogram * levels).sum() / values.size)
    variance = float((histogram * (levels - mean) ** 2).sum() / values.size)
    present = np.flatnonzero(histogram)
    return ChannelStatistics(
        channel=name,
        histogram=tuple(histogram.tolist()),
        minimum=int(present[0]),
        maximum=int(present[-1]),
        mean=mean,
        deviation=math.sqrt(variance),
        distinct_values=len(present),
        entropy=entropy(histogram),
        planes=_planes(values),
        chi_square=_chi_curve(values),
        sample_pair_estimate=sample_pair_estimate(values),
    )


def measure(rgb: np.ndarray) -> tuple[ChannelStatistics, ...]:
    # A contiguous copy of each channel is much faster to scan than a strided view.
    return tuple(
        measure_channel(name, np.ascontiguousarray(rgb[:, :, index]))
        for index, name in enumerate(CHANNELS)
    )
