"""The full analysis of one image, shared by the workspace and the reports."""

from __future__ import annotations

from dataclasses import dataclass

from ..core.image import LoadedImage
from ..stego.engine import Detection, detect
from .findings import Finding, interpret
from .metadata import Metadata, inspect
from .statistics import ChannelStatistics, measure


@dataclass(frozen=True)
class Analysis:
    channels: tuple[ChannelStatistics, ...]
    metadata: Metadata
    detection: Detection
    findings: tuple[Finding, ...]


def analyze(image: LoadedImage) -> Analysis:
    channels = measure(image.rgb)
    metadata = inspect(image)
    detection = detect(image.rgb)
    return Analysis(channels, metadata, detection, interpret(channels, metadata, detection))
