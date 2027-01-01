"""Why pictures with 16-bit color raise alarms. Measures only, the detection is not changed.

python -m tools.benchmark.color16 DATA --set validation-4
"""

from __future__ import annotations

import argparse
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.statistics import measure

from . import catalog
from .cases import Case, hide, load

SEED = 20270103
PIXELS = 512_000
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16

# The bits kept in red, green and blue, and how the missing low bits are filled.
VARIANTS = {
    "unchanged originals": None,
    "5-6-5, rounding": ((5, 6, 5), "rounding"),
    "5-6-5, copies of the high bits": ((5, 6, 5), "copies"),
    "5-6-5, zeros": ((5, 6, 5), "zeros"),
    "5-6-5, ordered dithering": ((5, 6, 5), "dithering"),
    "5-5-5, rounding": ((5, 5, 5), "rounding"),
    "6-6-6, rounding": ((6, 6, 6), "rounding"),
    "4-4-4, rounding": ((4, 4, 4), "rounding"),
}
GROUPS = (
    ("small", None, 400),
    ("small", "resized", 100),
    ("lossless", None, 100),
    ("screenshots", None, 100),
    ("artwork", None, 100),
)
HIDDEN = (
    Case("RGB", (0,), "scattered", 0.01),
    Case("RGB", (0,), "scattered", 0.1),
    Case("RGB", (0,), "in order", 0.01),
    Case("RGB", (0,), "in order", 0.1),
    Case("RGB", (2,), "scattered", 0.1),
    Case("G", (0,), "scattered", 0.1),
)


def reduce(pixels: np.ndarray, bits: tuple[int, int, int], way: str) -> np.ndarray:
    """Keep the given bits of each channel, and stretch them to 8 bits again."""
    result = np.empty_like(pixels)
    height, width = pixels.shape[:2]
    for channel, kept in enumerate(bits):
        values, top = pixels[:, :, channel].astype(np.int32), (1 << kept) - 1
        if way == "dithering":
            steps = np.tile(BAYER, (height // 4 + 1, width // 4 + 1))[:height, :width]
            levels = np.minimum(np.floor(values * top / 255 + steps), top).astype(np.int32)
        else:
            levels = values >> (8 - kept)
        if way == "copies":
            filled = levels << (8 - kept) | levels >> (2 * kept - 8)
        elif way == "zeros":
            filled = levels << (8 - kept)
        else:
            filled = (levels * 255 + top // 2) // top
        result[:, :, channel] = filled
    return result


def fitting(pixels: np.ndarray) -> float:
    """The share of pixels that fit one way to fill 5, 6 and 5 bits, for the best way."""
    ways = ("rounding", "copies", "zeros")
    return max(float((reduce(pixels, (5, 6, 5), w) == pixels).all(2).mean()) for w in ways)


def _alarms(pixels: np.ndarray) -> tuple[bool, list[int]]:
    """Whether a pixel test reports an anomaly, and the planes that it names."""
    found = statistical_findings(measure(pixels), check_colors(pixels))
    found = [finding for finding in found if finding.level == "anomaly"]
    return bool(found), sorted({place.plane for finding in found for place in finding.places})


def _measure(job: tuple) -> tuple[dict, tuple]:
    folder, image, change = job
    content = catalog.read(folder, image)
    pixels = load(content, pixels=PIXELS, change=change, sha256=image.sha256)
    results = {}
    for name, how in VARIANTS.items():
        version = pixels if how is None else reduce(pixels, *how)
        results[name] = (*_alarms(version), fitting(version))
    case = HIDDEN[int(image.sha256[-6:], 16) % len(HIDDEN)]
    changed = hide(reduce(pixels, (5, 6, 5), "rounding"), case, image.sha256)
    return results, (_alarms(changed)[0], fitting(changed))


def study(folder: Path, sets: list[str], workers: int | None = None) -> str:
    items = [item for item in catalog.catalog()[1] if item.set in sets]
    draw = random.Random(SEED)  # noqa: S311
    jobs = []
    for group, change, count in GROUPS:
        choice = [item for item in items if item.group == group]
        drawn = draw.sample(choice, min(len(choice), count))
        jobs += [(folder, item, change) for item in drawn]
    with ProcessPoolExecutor(workers) as pool:
        rows = list(pool.map(_measure, jobs, chunksize=2))

    lines = [
        f"{len(rows)} pictures of {', '.join(sets)}, seed {SEED}.",
        "",
        "| Version | False alarms | New alarms | Of these, only in planes 0 to 2 | "
        "Least share of fitting pixels |",
        "|" + " --- |" * 5,
    ]
    for name in VARIANTS:
        found = [row[name] for row, _ in rows]
        alarms = sum(alarm for alarm, _, _ in found)
        new = [
            planes
            for (alarm, planes, _), (row, _) in zip(found, rows, strict=True)
            if alarm and not row["unchanged originals"][0]
        ]
        low = sum(bool(planes) and planes[-1] <= 2 for planes in new)
        lines.append(
            f"| {name} | {alarms / len(rows):.1%}, {alarms} of {len(rows)} | {len(new)} | {low} "
            f"| {min(share for _, _, share in found):.1%} |"
        )
    fits = sum(row["unchanged originals"][2] == 1 for row, _ in rows)
    lines += [
        "",
        f"Unchanged originals in which every pixel fits 5, 6 and 5 bits: {fits}.",
        f"With data hidden after the reduction: {sum(alarm for _, (alarm, _) in rows)} of "
        f"{len(rows)} raise an alarm, and at most {max(share for _, (_, share) in rows):.1%} of "
        "the pixels fit.",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="python -m tools.benchmark.color16")
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--set", choices=catalog.SETS, action="append", help="default: validation-4"
    )
    parser.add_argument("--workers", type=int)
    options = parser.parse_args()
    print(study(options.folder, options.set or ["validation-4"], options.workers))
