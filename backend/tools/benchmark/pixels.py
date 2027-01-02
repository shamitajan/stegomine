"""The findings of the pixel tests, for this version and for older ones."""

from __future__ import annotations

from typing import Any

import numpy as np

from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.statistics import measure


def pixel_findings(rgb: np.ndarray, channels: Any = None, colors: Any = None) -> tuple[Any, ...]:
    """From 1.6.0 on, the findings also need the picture itself."""
    picture = (rgb,) if statistical_findings.__code__.co_argcount > 2 else ()
    channels = measure(rgb) if channels is None else channels
    colors = check_colors(rgb) if colors is None else colors
    return statistical_findings(channels, colors, *picture)
