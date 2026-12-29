"""What is hidden, where and how much. Everything follows from the image's SHA-256."""

from __future__ import annotations

import io
from dataclasses import dataclass

import numpy as np
from PIL import Image

from stegomine.stego.lsb import Placement, write

SHARES = (0.01, 0.05, 0.10, 0.25, 0.50, 1.0)
PLANE_SETS = ((0,), (1,), (2,), (3,), (4,), (5,), (1, 0), (2, 1, 0))
PLACEMENTS = ("scattered", "in order", "in order, random start")


@dataclass(frozen=True)
class Case:
    channels: str
    planes: tuple[int, ...]
    placement: str
    share: float
    """Share of the capacity of these planes and channels."""

    @property
    def name(self) -> str:
        planes = "+".join(str(plane) for plane in sorted(self.planes))
        return f"{self.channels} plane {planes}, {self.placement}, {self.share:.0%}"


CASES = [
    *(
        Case("RGB", planes, placement, share)
        for planes in PLANE_SETS
        for placement in PLACEMENTS
        # Filling everything is the same image for every placement.
        for share in SHARES
        if share < 1 or placement == "scattered"
    ),
    *(
        Case(channels, (plane,), placement, share)
        for channels in ("R", "G", "B", "RG")
        for plane in (0, 2)
        for placement in PLACEMENTS[:2]
        for share in (0.10, 0.25)
    ),
    *(Case("RGB", (0,), "LSB matching", share) for share in (0.50, 1.0)),
]


def random(sha256: str, purpose: str) -> np.random.Generator:
    return np.random.default_rng([int(sha256[:16], 16), *purpose.encode()])


def load(content: bytes, *, pixels: int, reduce: int = 1) -> np.ndarray:
    """Decode an image and cut out its middle. Cutting keeps the original pixel values.

    The cut starts at a multiple of 16, so that JPEG blocks keep their position.
    """
    with Image.open(io.BytesIO(content)) as image:
        picture = image.convert("RGB")
        if reduce > 1:
            picture = picture.reduce(reduce)
        rgb = np.asarray(picture)
    height, width = rgb.shape[:2]
    scale = min(1.0, (pixels / (height * width)) ** 0.5)
    rows, columns = round(height * scale), round(width * scale)
    top, left = (height - rows) // 2 // 16 * 16, (width - columns) // 2 // 16 * 16
    return rgb[top : top + rows, left : left + columns].copy()


def hide(rgb: np.ndarray, case: Case, sha256: str) -> np.ndarray:
    """Hide random data with STEGOMINE's own bit writer, without a header."""
    chance = random(sha256, case.name)
    result = rgb.copy()
    if case.placement == "LSB matching":
        chosen = chance.random(rgb.shape) < case.share / 2
        step = chance.choice(np.array([-1, 1]), rgb.shape)
        step = np.where(rgb == 0, 1, np.where(rgb == 255, -1, step))
        return np.where(chosen, rgb + step, rgb).astype(np.uint8)
    indexes = ["RGB".index(name) for name in case.channels]
    samples = rgb[:, :, indexes].reshape(-1)
    used = int(samples.size * case.share)
    data = chance.bytes(used * len(case.planes) // 8)
    start, seed = 0, None
    if case.placement == "scattered":
        seed = chance.bytes(8)
    elif case.placement == "in order, random start":
        start = int(chance.integers(0, samples.size - used + 1))
    write(samples, data, case.planes, Placement(start, samples.size - start, seed))
    result[:, :, indexes] = samples.reshape(*rgb.shape[:2], len(indexes))
    return result


def generated() -> dict[str, np.ndarray]:
    """Images that photographs do not cover, at several sizes."""
    from PIL import ImageDraw

    chance = np.random.default_rng(2026)
    images: dict[str, np.ndarray] = {}
    for width, height in ((16, 16), (64, 64), (200, 50), (640, 480), (1600, 900)):
        size = f"{width}x{height}"
        y, x = np.mgrid[0:height, 0:width]
        for value in (0, 128, 255):
            images[f"flat {value} {size}"] = np.full((height, width, 3), value, np.uint8)
        ramp = np.stack([x * 255 // width, y * 255 // height, (x + y) * 255 // (width + height)], 2)
        images[f"gradient {size}"] = ramp.astype(np.uint8)
        images[f"noise {size}"] = chance.integers(0, 256, (height, width, 3), np.uint8)
        soft = chance.normal(128, 12, (height, width, 3))
        images[f"soft noise {size}"] = np.clip(soft, 0, 255).astype(np.uint8)
        checks = ((x // 8 + y // 8) % 2 * 200 + 20).astype(np.uint8)
        images[f"checks {size}"] = np.dstack((checks, checks, checks))
        page = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(page)
        for line in range(4, height, 14):
            draw.text((4, line), "The quick brown fox jumps over the lazy dog. " * 6, fill="black")
        images[f"text {size}"] = np.asarray(page).copy()
    return images
