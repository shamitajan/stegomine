"""Compare the analysis of this version with another checkout: speed, memory and results.

    git worktree add ../stegomine-1.4.0 v1.4.0
    python -m tools.compare_versions ../../stegomine-1.4.0/backend speed IMAGE.png [IMAGE.png ...]
    python -m tools.compare_versions ../../stegomine-1.4.0/backend equal FOLDER

`speed` runs the whole analysis of each file in new processes, both versions in turn, and gives the
median time and the median peak memory. `equal` measures every image of the detection benchmark in
FOLDER with both versions and compares each figure and each verdict of the pixel tests.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROUNDS = 7

# The child processes run this with the package of one version. It uses only what both have.
SPEED = """
import json, resource, sys, time
from stegomine.analysis.analyze import analyze
from stegomine.core.image import load_png
image = load_png(open(sys.argv[1], "rb").read())
before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
started = time.perf_counter()
analyze(image)
seconds = time.perf_counter() - started
after = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
print(json.dumps([seconds, after / 1024, (after - before) / 1024]))
"""

EQUAL = """
import hashlib, json, sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from pathlib import Path
import numpy as np
from PIL import Image
from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.statistics import measure

def one(job):
    path, pixels = job
    with Image.open(path) as image:
        rgb = np.asarray(image.convert("RGB"))
    share = min(1, (pixels / (rgb.shape[0] * rgb.shape[1])) ** 0.5)
    rgb = rgb[: round(rgb.shape[0] * share), : round(rgb.shape[1] * share)].copy()
    channels = measure(rgb)
    figures = [asdict(item) for item in channels]
    # Later versions add fields to a finding, so only the verdict and its figures count.
    # From 1.6.0 on, the findings also need the picture itself.
    picture = (rgb,) if statistical_findings.__code__.co_argcount > 2 else ()
    found = statistical_findings(channels, check_colors(rgb), *picture)
    verdicts = [(item.id, item.level, item.measured) for item in found]
    return [hashlib.sha256(json.dumps(part).encode()).hexdigest() for part in (figures, verdicts)]

if __name__ == "__main__":
    paths = sorted(p for p in Path(sys.argv[1], "images").iterdir() if len(p.name) == 64)
    # Every image as a cut of half a megapixel, and every fiftieth in full, up to 24 megapixels.
    jobs = [(p, 500_000) for p in paths] + [(p, 24_000_000) for p in paths[::50]]
    with ProcessPoolExecutor() as pool:
        print(json.dumps(list(pool.map(one, jobs, chunksize=8))))
"""


def _child(code: str, backend: Path, *arguments: object) -> list:
    environment = {**os.environ, "PYTHONPATH": str(backend), "PYTHONSAFEPATH": "1"}
    command = [sys.executable, "-W", "ignore", "-c", code, *map(str, arguments)]
    # Only the code above runs, with paths from the command line.
    done = subprocess.run(  # noqa: S603
        command, env=environment, check=True, capture_output=True, text=True
    )
    return json.loads(done.stdout)


def speed(other: Path, images: list[Path]) -> None:
    print("| Image | Other | This version | Time | Peak memory, other | Peak memory, this |")
    print("| --- | --- | --- | --- | --- | --- |")
    for image in images:
        runs: dict[Path, list] = {other: [], HERE: []}
        for number in range(ROUNDS):
            # The order changes, so that neither version always runs on a warmer machine.
            for backend in sorted(runs, reverse=bool(number % 2)):
                runs[backend].append(_child(SPEED, backend, image))
        middle = [
            [statistics.median(run[column] for run in runs[backend]) for column in range(3)]
            for backend in (other, HERE)
        ]
        (old, old_peak, _), (new, new_peak, _) = middle
        spread = [
            "{:.2f} to {:.2f}".format(*(pick(run[0] for run in runs[item]) for pick in (min, max)))
            for item in (other, HERE)
        ]
        print(
            f"| {image.name} | {old:.2f} s ({spread[0]}) | {new:.2f} s ({spread[1]}) | "
            f"{(new / old - 1) * 100:+.0f}% | {old_peak:.0f} MB | {new_peak:.0f} MB |"
        )


def equal(other: Path, folder: Path) -> None:
    first, second = (_child(EQUAL, backend, folder) for backend in (other, HERE))
    figures = sum(a[0] != b[0] for a, b in zip(first, second, strict=True))
    verdicts = sum(a[1] != b[1] for a, b in zip(first, second, strict=True))
    print(f"{len(first):,} measurements: {figures} differ in a figure, {verdicts} in a verdict")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="python -m tools.compare_versions",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("other", type=Path, help="the backend folder of the other version")
    parser.add_argument("command", choices=("speed", "equal"))
    parser.add_argument("paths", nargs="+", type=Path)
    options = parser.parse_args()
    if options.command == "speed":
        speed(options.other.resolve(), [path.resolve() for path in options.paths])
    else:
        equal(options.other.resolve(), options.paths[0].resolve())


if __name__ == "__main__":
    main()
