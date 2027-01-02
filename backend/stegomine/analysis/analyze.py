"""The full analysis of one image, shared by the workspace and the reports."""

from __future__ import annotations

from dataclasses import dataclass

from ..core.image import LoadedImage
from ..stego.engine import Detection, detect
from .assessment import Overview, overview, relate
from .colors import ColorCheck, check_colors
from .findings import PALETTE_NOTE, Finding, Summary, interpret, summarize
from .layouts import LayoutHit, search
from .metadata import Metadata, inspect
from .repeats import RepeatHit, search_repeats
from .statistics import ChannelStatistics, measure
from .text_search import TextHit, search_text, stored_payloads
from .transparency import Transparency, measure_transparency


@dataclass(frozen=True)
class Analysis:
    channels: tuple[ChannelStatistics, ...]
    colors: ColorCheck
    metadata: Metadata
    detection: Detection
    findings: tuple[Finding, ...]
    summary: Summary
    overview: Overview
    """The findings as separate lines of evidence, and what stays open."""
    transparency: Transparency | None
    pixel_note: str | None
    """Why the pixel tests give no result, or None when they apply."""
    layouts: tuple[LayoutHit, ...]
    """Readable data at the start of a layout."""
    texts: tuple[TextHit, ...]
    """Readable text that starts anywhere else."""
    repeats: tuple[RepeatHit, ...]
    """Bits that are stored more than once, read by rows."""


def analyze(image: LoadedImage) -> Analysis:
    channels = measure(image.rgb)
    colors = check_colors(image.rgb)
    metadata = inspect(image)
    detection = detect(image.rgb)
    layouts = search(image)
    texts = search_text(image, layouts, stored_payloads(detection))
    repeats = search_repeats(image)
    transparency = measure_transparency(image)
    palette = image.has_palette
    findings = interpret(
        channels,
        colors,
        metadata,
        detection,
        layouts,
        transparency,
        texts,
        repeats,
        palette=palette,
        rgb=image.rgb,
    )
    size = (image.width, image.height)
    findings = relate(findings, size, detection, layouts, texts, repeats)
    return Analysis(
        channels=channels,
        colors=colors,
        metadata=metadata,
        detection=detection,
        findings=findings,
        summary=summarize(findings, palette=palette),
        overview=overview(findings, palette=palette),
        transparency=transparency,
        pixel_note=PALETTE_NOTE if palette else None,
        layouts=layouts,
        texts=texts,
        repeats=repeats,
    )
