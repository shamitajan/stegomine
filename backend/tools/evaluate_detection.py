"""Measure how often the statistical indicators are right and wrong.

    python tools/evaluate_detection.py photos=PATH drawings=PATH --limit 200

Each argument names a group and a folder of images. A generated group with flat colors,
gradients, noise, text and very small images is always added. Every image is tested as it is,
and again after STEGOMINE hides random data in it at several sizes. Images are only read.
"""

from __future__ import annotations

import argparse
import hashlib
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from stegomine.analysis.findings import interpret
from stegomine.analysis.metadata import Metadata
from stegomine.analysis.statistics import measure
from stegomine.config import MAX_PAYLOAD_BYTES
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import EmbedSettings, capacity, detect, embed

SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
MAX_PIXELS = 4_000_000
SHARES = (0.01, 0.05, 0.10, 0.25, 0.50, 1.0)
CASES = [
    ("unchanged", None, 0.0),
    *((f"{s:.0%} in order", EmbedSettings("RGB", 1), s) for s in SHARES),
    *((f"{s:.0%} scattered", EmbedSettings("RGB", 1, True), s) for s in SHARES),
    ("10% in order, blue only", EmbedSettings("B", 1), 0.10),
    ("10% scattered, 2 bits", EmbedSettings("RGB", 2, True), 0.10),
]


def generated() -> dict[str, np.ndarray]:
    """Images that ordinary photographs do not cover, at several sizes."""
    random_source = np.random.default_rng(2026)
    images: dict[str, np.ndarray] = {}
    for width, height in ((16, 16), (64, 64), (200, 50), (640, 480), (1600, 900)):
        size = f"{width}x{height}"
        y, x = np.mgrid[0:height, 0:width]
        for value in (0, 128, 255):
            images[f"flat {value} {size}"] = np.full((height, width, 3), value, np.uint8)
        ramp = np.stack([x * 255 // width, y * 255 // height, (x + y) * 255 // (width + height)], 2)
        images[f"gradient {size}"] = ramp.astype(np.uint8)
        images[f"noise {size}"] = random_source.integers(0, 256, (height, width, 3), np.uint8)
        images[f"soft noise {size}"] = np.clip(
            random_source.normal(128, 12, (height, width, 3)), 0, 255
        ).astype(np.uint8)
        checks = ((x // 8 + y // 8) % 2 * 200 + 20).astype(np.uint8)
        images[f"checks {size}"] = np.dstack((checks, checks, checks))
        page = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(page)
        for line in range(4, height, 14):
            draw.text((4, line), "The quick brown fox jumps over the lazy dog. " * 6, fill="black")
        images[f"text {size}"] = np.asarray(page).copy()
    return images


def load(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGB"))
    height, width = pixels.shape[:2]
    if height * width > MAX_PIXELS:
        # Cropping keeps the original pixel statistics. Resizing would not.
        side = int(MAX_PIXELS**0.5)
        pixels = pixels[: min(height, side), : min(width, MAX_PIXELS // min(height, side))]
    return pixels.copy()


def judge(pixels: np.ndarray) -> tuple[str, str, bool]:
    detection = detect(pixels)
    findings = interpret(measure(pixels), Metadata((), (), 0, None), detection)
    levels = {finding.id: finding.level for finding in findings}
    return levels["chi_square"], levels["sample_pairs"], bool(detection.headers)


def examine(job: tuple[str, str, Path | np.ndarray]) -> tuple[str, str, list]:
    group, name, source = job
    pixels = load(source) if isinstance(source, Path) else source
    results = []
    for _, settings, share in CASES:
        if settings is None:
            results.append(judge(pixels))
            continue
        room = capacity(
            pixels.shape[0] * pixels.shape[1], settings, encrypted=False, filename="data"
        ).maximum
        size = min(int(room * share), MAX_PAYLOAD_BYTES)
        if size < 1:
            results.append(None)
            continue
        data = np.random.default_rng(len(name) + size).bytes(size)
        seeded = np.random.default_rng(size).bytes
        stego = embed(
            pixels, Payload(PayloadType.FILE, data, "data"), settings, random_bytes=seeded
        )
        results.append(judge(stego))
    return group, name, results


def share_text(part: int, whole: int) -> str:
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "none tested"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folders", nargs="*", metavar="name=folder")
    parser.add_argument("--limit", type=int, default=200, help="images per group")
    parser.add_argument("--workers", type=int, default=None)
    options = parser.parse_args()

    jobs: list = [("generated", name, pixels) for name, pixels in generated().items()]
    for item in options.folders:
        group, _, folder = item.partition("=")
        files = sorted(p for p in Path(folder).rglob("*") if p.suffix.lower() in SUFFIXES)
        # Some collections hold the same file under several names.
        paths = list({hashlib.sha256(p.read_bytes()).digest(): p for p in files}.values())
        random.Random(2026).shuffle(paths)  # noqa: S311
        jobs += [(group, str(path), path) for path in paths[: options.limit]]

    with ProcessPoolExecutor(options.workers) as pool:
        rows = list(pool.map(examine, jobs))

    for group in dict.fromkeys(row[0] for row in rows):
        members = [row[2] for row in rows if row[0] == group]
        print(f"\n### {group}: {len(members)} images\n")
        print("| Case | Chi-square | Sample pairs | Either | STEGOMINE header found |")
        print("| --- | --- | --- | --- | --- |")
        for index, (label, _, _) in enumerate(CASES):
            tested = [results[index] for results in members if results[index]]
            flags = [(chi == "anomaly", pair == "anomaly", header) for chi, pair, header in tested]
            cells = [
                sum(chi for chi, _, _ in flags),
                sum(pair for _, pair, _ in flags),
                sum(chi or pair for chi, pair, _ in flags),
                sum(header for _, _, header in flags),
            ]
            print(f"| {label} | " + " | ".join(share_text(c, len(flags)) for c in cells) + " |")


if __name__ == "__main__":
    main()
