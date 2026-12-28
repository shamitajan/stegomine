"""Pixel comparison of two images of the same size."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..errors import StegomineError

_ROWS = 256


@dataclass(frozen=True)
class Comparison:
    mse: float
    psnr: float | None
    """Decibels, or None when the images are identical and PSNR is infinite."""
    identical: bool
    changed_pixels: int
    changed_samples: int
    total_pixels: int
    max_difference: int


def compare(first: np.ndarray, second: np.ndarray) -> Comparison:
    if first.shape != second.shape:
        raise StegomineError(
            "size_mismatch", "The images must have the same width and height.", 422
        )
    squared = changed_samples = changed_pixels = largest = 0
    for top in range(0, first.shape[0], _ROWS):
        difference = np.abs(
            first[top : top + _ROWS].astype(np.int32) - second[top : top + _ROWS].astype(np.int32)
        )
        squared += int((difference * difference).sum(dtype=np.int64))
        changed = difference != 0
        changed_samples += int(changed.sum())
        changed_pixels += int(changed.any(axis=2).sum())
        largest = max(largest, int(difference.max()))
    mse = squared / first.size
    return Comparison(
        mse=mse,
        psnr=10 * math.log10(255**2 / mse) if squared else None,
        identical=squared == 0,
        changed_pixels=changed_pixels,
        changed_samples=changed_samples,
        total_pixels=first.shape[0] * first.shape[1],
        max_difference=largest,
    )
