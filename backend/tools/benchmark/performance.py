"""Time and memory of the whole analysis at several sizes, each in a new process. Linux only."""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import stegomine

from . import catalog
from .run import origin

SIZES = (80_000, 500_000, 1_000_000, 4_000_000, 8_000_000, 24_000_000)
PICTURES = 5
ROUNDS = 3
CHILD = """
import json, re, sys, time
from stegomine.analysis.analyze import analyze
from stegomine.core.image import load_png
def peak():
    return int(re.search(r"VmHWM:\\s+(\\d+)", open("/proc/self/status").read())[1]) / 1024
content = open(sys.argv[1], "rb").read()
started = time.perf_counter()
image = load_png(content)
opened = time.perf_counter()
before = peak()
analyze(image)
ended = time.perf_counter()
print(json.dumps([opened - started, ended - opened, before, peak()]))
"""


def _sized(content: Path, pixels: int) -> Image.Image:
    """The middle of a picture, or the picture with its mirror images when it is too small."""
    with Image.open(content) as picture:
        rgb = np.asarray(picture.convert("RGB"))
    height, width = rgb.shape[:2]
    scale = (pixels / (height * width)) ** 0.5
    # Rounded down, because the largest size is also the limit of the application.
    rows, columns = int(height * scale), int(width * scale)
    if scale > 1:
        rgb = np.pad(rgb, ((0, rows - height), (0, columns - width), (0, 0)), "symmetric")
        return Image.fromarray(rgb)
    top, left = (height - rows) // 2, (width - columns) // 2
    return Image.fromarray(rgb[top : top + rows, left : left + columns])


def performance(folder: Path, chosen: str) -> str:
    """The largest pictures of two groups: the median of all rounds, and the slowest one."""
    engine = Path(stegomine.__file__).resolve().parents[1]
    environment = {**os.environ, "PYTHONPATH": str(engine), "PYTHONSAFEPATH": "1"}
    code = origin()
    lines = [
        f"STEGOMINE {code['version']}, commit {code['commit']}, {chosen} set, {PICTURES} pictures "
        f"and {ROUNDS} rounds for each line, {os.cpu_count()} processors.",
        "",
        "| Pictures | Megapixels | Opening | Analysis | Slowest analysis | Peak memory | "
        "Of which the analysis adds |",
        "|" + " --- |" * 7,
    ]
    items = [item for item in catalog.catalog()[1] if item.set == chosen]
    for group, sizes in (("large", SIZES), ("screenshots", SIZES[:3])):
        paths = [folder / "images" / item.sha256 for item in items if item.group == group]
        # The size of the file is a quick and lasting order.
        paths = sorted(paths, key=lambda path: (-path.stat().st_size, path.name))[:PICTURES]
        for pixels in sizes:
            runs = []
            with tempfile.TemporaryDirectory() as place:
                for path in paths:
                    file = Path(place, f"{path.name}.png")
                    _sized(path, pixels).save(file, compress_level=1)
                    for _ in range(ROUNDS):
                        command = [sys.executable, "-W", "ignore", "-c", CHILD, str(file)]
                        done = subprocess.run(  # noqa: S603
                            command, env=environment, check=True, capture_output=True, text=True
                        )
                        runs.append(json.loads(done.stdout))
            opening, analysis, before, peak = zip(*runs, strict=True)
            added = statistics.median(b - a for a, b in zip(before, peak, strict=True))
            lines.append(
                f"| {catalog.GROUPS[group]} | {pixels / 1e6:g} "
                f"| {statistics.median(opening):.2f} s | {statistics.median(analysis):.2f} s "
                f"| {max(analysis):.2f} s "
                f"| {statistics.median(peak):.0f} MB | {added:.0f} MB |"
            )
    return "\n".join(lines)
