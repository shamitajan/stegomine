"""Measure every image, unchanged and with hidden data, and save the results."""

from __future__ import annotations

import gzip
import json
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

import stegomine
from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.statistics import measure

from . import catalog
from .cases import CASES, FOCUS, generated, hide, load

HALF_MEGAPIXEL = 512_000


@dataclass(frozen=True)
class View:
    """How the images of one group are prepared."""

    name: str
    group: str
    pixels: int
    reduce: int = 1
    per_case: bool = True
    change: str | None = None
    since: int = 1
    """The first generation of image sets that uses this view, see `catalog.SETS`."""


VIEWS = (
    View("small photographs", "small", HALF_MEGAPIXEL),
    View("large photographs", "large", HALF_MEGAPIXEL),
    View("reduced photographs", "large", HALF_MEGAPIXEL, reduce=4),
    View("artwork", "artwork", HALF_MEGAPIXEL),
    View("large photographs, 2 MP", "large", 2_000_000, per_case=False),
    View("large photographs, 8 MP", "large", 8_000_000, per_case=False),
    View("lossless photographs", "lossless", HALF_MEGAPIXEL, since=2),
    View("resized photographs", "small", HALF_MEGAPIXEL, change="resized", since=2),
    View("recolored photographs", "small", HALF_MEGAPIXEL, change="recolored", since=2),
    View("clip art", "clip art", HALF_MEGAPIXEL, since=2),
    View("screenshots", "screenshots", HALF_MEGAPIXEL, since=2),
    View("small PNG files", "icons", HALF_MEGAPIXEL, per_case=False, since=3),
    View("pixel art", "pixel art", HALF_MEGAPIXEL, since=4),
    View("palette images", "palette", HALF_MEGAPIXEL, since=4),
)


def origin() -> dict[str, Any]:
    """Which code is measured. `changed` means that files differ from the commit."""
    folder = Path(stegomine.__file__).parent
    answers = []
    for command in (["rev-parse", "HEAD"], ["status", "--porcelain", "--", "."]):
        try:
            done = subprocess.run(  # noqa: S603
                ["git", *command],  # noqa: S607
                cwd=folder,
                capture_output=True,
                text=True,
                check=True,
            )
            answers.append(done.stdout.strip())
        except (OSError, subprocess.CalledProcessError):
            return {"version": stegomine.__version__, "commit": None, "changed": None}
    return {
        "version": stegomine.__version__,
        "commit": answers[0],
        "changed": bool(answers[1]),
    }


def figures(rgb: np.ndarray) -> dict[str, Any]:
    """The verdict of each test, and the measurements that rules are made from."""
    started = time.perf_counter()
    channels = measure(rgb)
    colors = check_colors(rgb)
    findings = statistical_findings(channels, colors)
    seconds = time.perf_counter() - started
    # Versions before 1.5.0 show no size.
    sizes = [size for finding in findings if (size := getattr(finding, "size", None))]
    saved = []
    for channel in channels:
        values = asdict(channel)
        # The rules only need the number of pixels from these.
        values["histogram"] = [sum(channel.histogram)]
        values["planes"] = []
        for plane in values["weighted"]["planes"]:
            plane["bands"] = []
        saved.append(values)
    return {
        "pixels": rgb.shape[0] * rgb.shape[1],
        "seconds": seconds,
        "levels": {finding.id: finding.level for finding in findings},
        "channels": saved,
        "colors": asdict(colors),
        "size": [sizes[0].low_bytes, sizes[0].high_bytes] if sizes else None,
    }


def _examine(job: tuple[Path, catalog.Item, View, list[int]]) -> list[dict[str, Any]]:
    folder, item, view, numbers = job
    try:
        rgb = load(
            catalog.read(folder, item),
            pixels=view.pixels,
            reduce=view.reduce,
            change=view.change,
            sha256=item.sha256,
        )
    except OSError as error:
        raise RuntimeError(f"{item.sha256} could not be read") from error
    common = {"image": item.sha256, "group": view.name}
    rows = [{**common, "case": None, **figures(rgb)}]
    for number in numbers:
        case = CASES[number]
        rows.append({**common, "case": case.name, **figures(hide(rgb, case, item.sha256))})
    return rows


def jobs(folder: Path, chosen: str, per_case: int) -> list[tuple[Path, catalog.Item, View, list]]:
    """Every image is measured unchanged. Each case uses a different part of the images."""
    _, items = catalog.catalog()
    result = []
    _, _, number = chosen.partition("-")
    generation = int(number or 1)
    for view in VIEWS:
        if view.since > generation:
            continue
        members = [item for item in items if item.set == chosen and item.group == view.group]
        numbers: list[list[int]] = [[] for _ in members]
        if view.per_case:
            for number, case in enumerate(CASES):
                count = per_case * 4 if generation >= 2 and case in FOCUS else per_case
                for step in range(min(count, len(members))):
                    numbers[(number * 7 + step) % len(members)].append(number)
        result += [(folder, item, view, mine) for item, mine in zip(members, numbers, strict=True)]
    # Long jobs first keeps every processor busy until the end.
    return sorted(result, key=lambda job: (-len(job[3]), -job[2].pixels))


def run(folder: Path, chosen: str, per_case: int, output: Path, workers: int | None) -> None:
    todo = jobs(folder, chosen, per_case)
    started = time.monotonic()
    with gzip.open(output, "wt", encoding="utf-8") as file:
        header = {"set": chosen, "per_case": per_case, **origin()}
        file.write(json.dumps(header) + "\n")
        for name, rgb in generated().items():
            row = {"image": name, "group": "generated", "case": None, **figures(rgb)}
            file.write(json.dumps(row) + "\n")
        with ProcessPoolExecutor(workers) as pool:
            for done, rows in enumerate(pool.map(_examine, todo, chunksize=1), 1):
                file.writelines(json.dumps(row) + "\n" for row in rows)
                if done % 200 == 0:
                    minutes = (time.monotonic() - started) / 60
                    print(f"{done} of {len(todo)} images, {minutes:.1f} minutes", flush=True)


def read(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    with gzip.open(path, "rt", encoding="utf-8") as file:
        header = json.loads(next(file))
        return header, [json.loads(line) for line in file]


def cost() -> list[tuple[int, float, float]]:
    """Megapixels, seconds and peak extra megabytes. Memory is traced in a separate pass."""
    import tracemalloc

    result = []
    for width, height in ((1000, 1000), (4000, 3000), (6000, 4000)):
        y, x = np.mgrid[0:height, 0:width]
        scene = (128 + 60 * np.sin(x / 41) + 40 * np.cos(y / 23)).astype(np.int16)
        chance = np.random.default_rng(1)
        rgb = np.empty((height, width, 3), np.uint8)
        for index in range(3):
            grain = chance.integers(-4, 5, scene.shape, np.int16)
            rgb[:, :, index] = np.clip(scene + grain, 0, 255)
        del x, y, scene
        times = []
        for _ in range(3):
            started = time.perf_counter()
            measure(rgb)
            check_colors(rgb)
            times.append(time.perf_counter() - started)
        tracemalloc.start()
        measure(rgb)
        check_colors(rgb)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        result.append((width * height // 1_000_000, sorted(times)[1], peak / 1e6))
    return result
