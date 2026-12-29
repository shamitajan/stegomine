"""Pixel comparison of two images of the same size."""

from __future__ import annotations

import math
from dataclasses import dataclass

import cv2
import numpy as np

from ..errors import StegomineError

_ROWS = 256
_WINDOW = 11
_EDGE = _WINDOW // 2


@dataclass(frozen=True)
class Region:
    """Smallest rectangle that holds every change, in pixels."""

    left: int
    top: int
    width: int
    height: int


@dataclass(frozen=True)
class ChannelQuality:
    """MSE, PSNR and SSIM of one color channel, with None as in `Comparison`."""

    mse: float
    psnr: float | None
    ssim: float | None


@dataclass(frozen=True)
class Comparison:
    mse: float
    psnr: float | None
    """Decibels, or None when the images are identical and PSNR is infinite."""
    ssim: float | None
    """Mean structural similarity, or None when an image side is under 11 pixels."""
    identical: bool
    changed_pixels: int
    changed_samples: int
    total_pixels: int
    max_difference: int
    changed_region: Region | None
    changed_bits: dict[str, tuple[int, ...]]
    """For each channel, how many pixels differ in bits 0 to 7."""
    channels: dict[str, ChannelQuality]


def check_same_size(first: np.ndarray, second: np.ndarray) -> None:
    if first.shape != second.shape:
        raise StegomineError(
            "size_mismatch", "The images must have the same width and height.", 422
        )


def compare(first: np.ndarray, second: np.ndarray) -> Comparison:
    check_same_size(first, second)
    height, width = first.shape[:2]
    changed_samples = changed_pixels = largest = 0
    squared_by_channel = [0, 0, 0]
    squares = np.arange(256, dtype=np.int64) ** 2
    bits = np.zeros((3, 8), dtype=np.int64)
    changed_rows = np.zeros(height, dtype=bool)
    changed_columns = np.zeros(width, dtype=bool)
    for top in range(0, height, _ROWS):
        a, b = first[top : top + _ROWS], second[top : top + _ROWS]
        flipped = a ^ b
        if not flipped.any():
            continue
        difference = cv2.absdiff(a, b)
        # Counting each difference value first avoids large intermediate arrays.
        for channel in range(3):
            values = np.bincount(difference[:, :, channel].reshape(-1), minlength=256)
            squared_by_channel[channel] += int((values * squares).sum())
            changed_samples += int(values[1:].sum())
            largest = max(largest, int(np.flatnonzero(values)[-1]))
            patterns = np.bincount(flipped[:, :, channel].reshape(-1), minlength=256)
            for bit in range(8):
                bits[channel, bit] += patterns[(np.arange(256) >> bit & 1) == 1].sum()
        changed = flipped.any(axis=2)
        changed_pixels += int(np.count_nonzero(changed))
        changed_rows[top : top + _ROWS] = changed.any(axis=1)
        changed_columns |= changed.any(axis=0)

    region = None
    if changed_pixels:
        rows, columns = np.flatnonzero(changed_rows), np.flatnonzero(changed_columns)
        region = Region(
            int(columns[0]),
            int(rows[0]),
            int(columns[-1] - columns[0] + 1),
            int(rows[-1] - rows[0] + 1),
        )
    squared = sum(squared_by_channel)
    if squared:
        ssim, channel_ssim = _similarity(first, second)
    else:
        ssim = _identical_ssim(height, width)
        channel_ssim = (ssim,) * 3
    return Comparison(
        mse=squared / first.size,
        psnr=_psnr(squared / first.size),
        ssim=ssim,
        identical=squared == 0,
        changed_pixels=changed_pixels,
        changed_samples=changed_samples,
        total_pixels=height * width,
        max_difference=largest,
        changed_region=region,
        changed_bits={name: tuple(bits[i].tolist()) for i, name in enumerate("RGB")},
        channels={
            name: ChannelQuality(
                mse=squared_by_channel[i] / (height * width),
                psnr=_psnr(squared_by_channel[i] / (height * width)),
                ssim=channel_ssim[i],
            )
            for i, name in enumerate("RGB")
        },
    )


def _psnr(mse: float) -> float | None:
    return 10 * math.log10(255**2 / mse) if mse else None


def _identical_ssim(height: int, width: int) -> float | None:
    return 1.0 if min(height, width) >= _WINDOW else None


def _similarity(
    first: np.ndarray, second: np.ndarray
) -> tuple[float | None, tuple[float | None, ...]]:
    """Mean SSIM over the three channels, and of each, as defined by Wang and others in 2004.

    Uses an 11 by 11 Gaussian window with a standard deviation of 1.5 and skips the
    5-pixel border, where the window would leave the image.
    """
    height, width = first.shape[:2]
    if min(height, width) < _WINDOW:
        return None, (None,) * 3
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2

    def blur(values: np.ndarray) -> np.ndarray:
        return cv2.GaussianBlur(values, (_WINDOW, _WINDOW), 1.5)[_EDGE:-_EDGE, _EDGE:-_EDGE]

    total, by_channel = 0.0, np.zeros(3)
    last = height - _EDGE
    for top in range(_EDGE, last, _ROWS):
        bottom = min(top + _ROWS, last)
        strip = slice(top - _EDGE, bottom + _EDGE)
        a, b = first[strip].astype(np.float32), second[strip].astype(np.float32)
        mean_a, mean_b = blur(a), blur(b)
        variance_a = blur(a * a) - mean_a**2
        variance_b = blur(b * b) - mean_b**2
        covariance = blur(a * b) - mean_a * mean_b
        score = ((2 * mean_a * mean_b + c1) * (2 * covariance + c2)) / (
            (mean_a**2 + mean_b**2 + c1) * (variance_a + variance_b + c2)
        )
        total += float(score.sum())
        by_channel += score.sum(axis=(0, 1), dtype=np.float64)
    places = (height - 2 * _EDGE) * (width - 2 * _EDGE)
    return total / (places * 3), tuple((by_channel / places).tolist())
