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
        return f"{self.channels} plane {planes}, {self.placement}, {self.share * 100:g}%"

    def size(self, pixels: int) -> float:
        """How many bytes are hidden in an image of so many pixels."""
        return pixels * len(self.channels) * len(self.planes) * self.share / 8

    @property
    def matching(self) -> bool:
        """LSB matching adds or subtracts 1. Everything else here replaces bits."""
        return self.placement.startswith("LSB matching")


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
    # Since version 1.4.0. The order of the cases above decides which images they use.
    *(Case("RGB", (0,), "LSB matching", share) for share in (0.001, 0.005, 0.01, 0.05, 0.1, 0.25)),
    *(
        Case("RGB", (0,), "LSB matching, in order", share)
        for share in (0.001, 0.005, 0.01, 0.05, 0.1, 0.25, 0.5)
    ),
    *(Case(channel, (0,), "LSB matching", 0.01) for channel in "RGB"),
    *(
        Case("RGB", (plane,), placement, share)
        for plane in (0, 2)
        for placement in PLACEMENTS
        for share in (0.001, 0.005)
    ),
    *(
        Case("RGB", (plane,), placement, share)
        for plane in (6, 7)
        for placement in PLACEMENTS[:2]
        for share in (0.01, 0.10)
    ),
]


def _in_focus(case: Case) -> bool:
    return case.matching or (
        case.channels == "RGB"
        and case.planes in ((0,), (2,))
        and case.placement in PLACEMENTS[:2]
        and case.share <= 0.10
    )


FOCUS = frozenset(case for case in CASES if _in_focus(case))
"""LSB matching and small payloads, the subject of version 1.4.0. They use four times the images."""


def random(sha256: str, purpose: str) -> np.random.Generator:
    return np.random.default_rng([int(sha256[:16], 16), *purpose.encode()])


def resized(picture: Image.Image, chance: np.random.Generator) -> Image.Image:
    """Any size from half to one and a half times the original, but never almost the same."""
    factor = chance.choice([chance.uniform(0.5, 0.9), chance.uniform(1.1, 1.5)])
    ways = (Image.Resampling.BILINEAR, Image.Resampling.BICUBIC, Image.Resampling.LANCZOS)
    size = [max(1, round(side * factor)) for side in picture.size]
    return picture.resize(size, ways[chance.integers(len(ways))])


def recolored(picture: Image.Image, chance: np.random.Generator) -> Image.Image:
    """Other brightness, contrast, saturation and gamma, as with the sliders of a photo editor."""
    values = np.asarray(picture).astype(np.float32) / 255
    light, contrast, saturation = chance.uniform(0.8, 1.25, 3)
    gray = values @ np.array([0.299, 0.587, 0.114], np.float32)
    values = gray[:, :, None] + (values - gray[:, :, None]) * np.float32(saturation)
    values = ((values - 0.5) * np.float32(contrast) + 0.5) * np.float32(light)
    values = np.clip(values, 0, 1) ** np.float32(chance.uniform(0.8, 1.25))
    return Image.fromarray(np.rint(values * 255).astype(np.uint8))


def reduced_colors(picture: Image.Image, colors: int, *, dithered: bool) -> Image.Image:
    """The colors that fit the picture best, as when a program saves it with a color table."""
    table = picture.quantize(colors, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    if dithered:
        table = picture.quantize(colors, palette=table, dither=Image.Dither.FLOYDSTEINBERG)
    return table.convert("RGB")


def sixteen_bits(picture: Image.Image) -> Image.Image:
    """Keep 5, 6 and 5 bits of red, green and blue, and stretch them to 0 to 255 by rounding."""
    values = np.asarray(picture).astype(np.uint16)
    result = np.empty(values.shape, np.uint8)
    for channel, bits in enumerate((5, 6, 5)):
        highest = (1 << bits) - 1
        result[:, :, channel] = (
            (values[:, :, channel] >> 8 - bits) * 255 + highest // 2
        ) // highest
    return Image.fromarray(result)


def tiled(picture: Image.Image) -> Image.Image:
    """A small texture next to itself until it fills a picture, as a background does."""
    values = np.asarray(picture)
    rows, columns = (-(-size // side) for size, side in zip((600, 800), values.shape, strict=False))
    return Image.fromarray(np.tile(values, (rows, columns, 1))[:600, :800])


CHANGES = {
    "resized": resized,
    "recolored": recolored,
    "256 colors": lambda picture, _: reduced_colors(picture, 256, dithered=False),
    "32 colors, dithered": lambda picture, _: reduced_colors(picture, 32, dithered=True),
    "web colors": lambda picture, _: picture.convert("P", palette=Image.Palette.WEB).convert("RGB"),
    "16-bit color": lambda picture, _: sixteen_bits(picture),
    "tiled": lambda picture, _: tiled(picture),
}


def load(
    content: bytes, *, pixels: int, reduce: int = 1, change: str | None = None, sha256: str = ""
) -> np.ndarray:
    """Decode an image and cut out its middle. Cutting keeps the original pixel values.

    The cut starts at a multiple of 16, so that JPEG blocks keep their position. A change comes
    before the cut and follows from the image's SHA-256.
    """
    with Image.open(io.BytesIO(content)) as image:
        picture = image.convert("RGB")
        if reduce > 1:
            picture = picture.reduce(reduce)
        if change is not None:
            picture = CHANGES[change](picture, random(sha256, change))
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
    if case.matching:
        if case.placement == "LSB matching":
            chosen = chance.random(rgb.shape) < case.share / 2
        else:
            chosen = np.zeros(rgb.size, bool)
            used = int(rgb.size * case.share)
            chosen[:used] = chance.random(used) < 0.5
            chosen = chosen.reshape(rgb.shape)
        chosen &= [name in case.channels for name in "RGB"]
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
