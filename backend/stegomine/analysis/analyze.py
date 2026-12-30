"""The full analysis of one image, shared by the workspace and the reports."""

from __future__ import annotations

from dataclasses import dataclass

from ..core.image import LoadedImage
from ..stego.engine import Detection, detect
from .findings import PALETTE_NOTE, Finding, Summary, interpret, summarize
from .layouts import LayoutHit, search
from .metadata import Metadata, inspect
from .statistics import ChannelStatistics, measure
from .transparency import Transparency, measure_transparency


@dataclass(frozen=True)
class Analysis:
    channels: tuple[ChannelStatistics, ...]
    metadata: Metadata
    detection: Detection
    findings: tuple[Finding, ...]
    summary: Summary
    transparency: Transparency | None
    pixel_note: str | None
    """Why the pixel tests give no result, or None when they apply."""
    layouts: tuple[LayoutHit, ...]


def analyze(image: LoadedImage) -> Analysis:
    channels = measure(image.rgb)
    metadata = inspect(image)
    detection = detect(image.rgb)
    layouts = search(image)
    transparency = measure_transparency(image)
    palette = image.has_palette
    findings = interpret(channels, metadata, detection, layouts, transparency, palette=palette)
    return Analysis(
        channels=channels,
        metadata=metadata,
        detection=detection,
        findings=findings,
        summary=summarize(findings, palette=palette),
        transparency=transparency,
        pixel_note=PALETTE_NOTE if palette else None,
        layouts=layouts,
    )
