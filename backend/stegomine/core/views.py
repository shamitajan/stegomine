"""Render channels, bit planes and differences as images people can inspect."""

from __future__ import annotations

import cv2
import numpy as np

from ..errors import StegomineError

HIGHLIGHT = np.array([255, 170, 40], dtype=np.uint8)


def to_png(pixels: np.ndarray) -> bytes:
    """Encode a view quickly. Views are temporary, so file size matters less than speed."""
    ordered = pixels if pixels.ndim == 2 else cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)
    done, encoded = cv2.imencode(".png", ordered, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    if not done:
        raise RuntimeError("view encoding failed")
    return encoded.tobytes()


def layer(
    rgb: np.ndarray, channel: str, plane: int | None, alpha: np.ndarray | None = None
) -> np.ndarray:
    """One channel, one bit plane, or both.

    A plane shows bit 1 as full brightness and bit 0 as black. With all three channels,
    each color shows its own channel's bit.
    """
    if channel not in ("RGB", "R", "G", "B", "A"):
        raise StegomineError("invalid_channels", "Choose RGB, R, G, B or A.", 422)
    if channel == "A" and alpha is None:
        raise StegomineError("no_transparency", "This image has no transparency channel.", 422)
    if plane is not None and not 0 <= plane <= 7:
        raise StegomineError("invalid_plane", "Choose a bit plane from 0 to 7.", 422)
    if channel == "A":
        selected = alpha
    else:
        selected = rgb if channel == "RGB" else rgb[:, :, "RGB".index(channel)]
    if plane is None:
        return selected
    return ((selected >> plane) & 1) * np.uint8(255)


def changed_pixels(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """Mark every changed pixel on a dimmed gray copy of the first image."""
    gray = cv2.cvtColor(first, cv2.COLOR_RGB2GRAY) // 4
    result = np.dstack((gray, gray, gray))
    result[(first != second).any(axis=2)] = HIGHLIGHT
    return result


def amplification(largest_difference: int) -> int:
    return 255 // largest_difference if largest_difference else 1


def amplified_difference(first: np.ndarray, second: np.ndarray, factor: int) -> np.ndarray:
    """Absolute difference in each channel, multiplied so that small changes are visible."""
    return cv2.multiply(cv2.absdiff(first, second), (factor,) * 4)
