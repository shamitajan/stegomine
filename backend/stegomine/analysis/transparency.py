"""Measurements of the transparency channel. They never lead to an alarm.

Ordinary pictures use this channel in very different ways, and no limit between usual and unusual
values has been tested. One ordinary artwork, for example, uses only the values 254 and 255.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..core.image import LoadedImage
from .statistics import PlaneStatistics, entropy, plane_statistics


@dataclass(frozen=True)
class Transparency:
    histogram: tuple[int, ...]
    minimum: int
    maximum: int
    distinct_values: int
    entropy: float
    opaque: float
    """Share of pixels with the value 255."""
    partial: float
    """Share of pixels with values from 1 to 254."""
    clear: float
    """Share of pixels with the value 0. Their color is stored but never shown."""
    clear_colors: int
    """How many different colors the pixels with the value 0 store."""
    planes: tuple[PlaneStatistics, ...]


def _colors(rgb: np.ndarray) -> int:
    seen = np.zeros(1 << 24, dtype=bool)
    seen[(rgb @ np.array([1 << 16, 1 << 8, 1], dtype=np.uint32))] = True
    return int(np.count_nonzero(seen))


def measure_transparency(image: LoadedImage) -> Transparency | None:
    alpha = image.alpha
    if alpha is None:
        return None
    histogram = np.bincount(alpha.reshape(-1), minlength=256)
    present = np.flatnonzero(histogram)
    clear, opaque = int(histogram[0]), int(histogram[255])
    return Transparency(
        histogram=tuple(histogram.tolist()),
        minimum=int(present[0]),
        maximum=int(present[-1]),
        distinct_values=len(present),
        entropy=entropy(histogram),
        opaque=opaque / alpha.size,
        partial=(alpha.size - opaque - clear) / alpha.size,
        clear=clear / alpha.size,
        clear_colors=_colors(image.rgb[alpha == 0]) if clear else 0,
        planes=plane_statistics(alpha),
    )
