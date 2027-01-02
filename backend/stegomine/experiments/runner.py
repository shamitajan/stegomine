"""Run one embedding configuration and measure everything about the result."""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from ..analysis.colors import check_colors
from ..analysis.findings import Finding, statistical_findings
from ..analysis.statistics import ChannelStatistics, measure
from ..core.image import pixel_hash
from ..forensics.compare import Comparison, compare
from ..stego import engine
from ..stego.container import Payload
from ..stego.engine import EmbedSettings


@dataclass(frozen=True)
class Trial:
    """The figures of one configuration. It holds no pixels and no payload content."""

    settings: EmbedSettings
    seed: bytes | None
    payload_bytes: int
    capacity_bytes: int
    quality: Comparison
    channels: tuple[ChannelStatistics, ...]
    findings: tuple[Finding, ...]
    recovered: bool
    """True when the digest was valid and every recovered byte equals the payload."""
    embed_ms: float
    extract_ms: float
    pixels_sha256: str


def run(rgb: np.ndarray, payload: Payload, settings: EmbedSettings, seed: bytes | None) -> Trial:
    """Embed, extract, compare and measure. The changed pixels are then discarded."""
    started = time.perf_counter()
    stego = engine.embed(rgb, payload, settings, seed=seed)
    embedded = time.perf_counter()
    # The image may already hold another payload, so look for the one that was just stored.
    headers = engine.detect(stego).headers
    ours = [i for i, item in enumerate(headers) if EmbedSettings.from_header(item) == settings]
    searched = time.perf_counter()
    recovered = bool(ours) and engine.extract(stego, index=ours[0])[1] == payload
    extracted = time.perf_counter()

    channels = measure(stego)
    available = engine.capacity(
        rgb.shape[0] * rgb.shape[1], settings, encrypted=False, filename=payload.filename
    )
    return Trial(
        settings=settings,
        seed=seed,
        payload_bytes=len(payload.content),
        capacity_bytes=available.maximum,
        quality=compare(rgb, stego),
        channels=channels,
        findings=statistical_findings(channels, check_colors(stego), stego),
        recovered=recovered,
        embed_ms=(embedded - started) * 1000,
        extract_ms=(extracted - searched) * 1000,
        pixels_sha256=pixel_hash(stego),
    )
