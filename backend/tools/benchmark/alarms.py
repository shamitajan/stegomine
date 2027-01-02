"""Compare the alarms of the pixel tests of two versions, unchanged and with hidden data.

A version that raises fewer false alarms must not lose what the older one found. So both versions
analyze the same pictures, and every genuine find of the older one is looked up in the newer one.

A find is genuine when a test names the right plane, channel and rows, and did not name that plane
in the unchanged picture. An alarm that points to another place found nothing.
"""

from __future__ import annotations

import gzip
import io
import json
import re
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from . import catalog, evaluate
from .cases import load, random
from .evaluate import LATTICE, ORDER, PIECES, PLACES, RANDOM_START, Hidden
from .metrics import Rate, f1, precision, rate
from .pixels import pixel_findings
from .report import _percent, _table
from .run import HALF_MEGAPIXEL, View, origin

FFMPEG = {
    "FFmpeg 5-6-5": ("rgb565le", "none"),
    "FFmpeg 5-5-5": ("rgb555le", "none"),
    "FFmpeg 5-6-5, Bayer pattern": ("rgb565le", "bayer"),
    "FFmpeg 5-5-5, Bayer pattern": ("rgb555le", "bayer"),
}
MAGICK = {
    "ImageMagick 5-6-5": "threshold,32,64,32",
    "ImageMagick 4-4-4": "threshold,16,16,16",
    "ImageMagick 5-6-5, 2 by 2 pattern": "o2x2,32,64,32",
    "ImageMagick 5-6-5, 4 by 4 pattern": "o4x4,32,64,32",
    "ImageMagick 5-6-5, 8 by 8 pattern": "o8x8,32,64,32",
    "ImageMagick 4-4-4, 4 by 4 pattern": "o4x4,16,16,16",
    "ImageMagick 5-6-5, checkerboard": "checks,32,64,32",
    "ImageMagick 5-6-5, halftone": "h4x4a,32,64,32",
}
WAYS = (*FFMPEG, *MAGICK)
PLAIN = tuple(way for way in WAYS if "," not in way)
DITHERED = tuple(way for way in WAYS if "," in way)
SIXTEEN, ORDERED = "16-bit color", "ordered dithering"
MIXTURE = {"small": 200, "artwork": 100, "screenshots": 100}
"""Pictures that are reduced, for each of the two categories."""

LIMITS = {
    "photographs from JPEG files": 100,
    "large photographs": 100,
    "reduced photographs": 100,
    "lossless photographs": 100,
    "resized photographs": 100,
    "recolored photographs": 100,
    "quantized, 256 colors": 150,
    "quantized, 32 colors, dithered": 150,
    "quantized, web colors, dithered": 150,
}
"""At most so many pictures of these categories. The others take every picture."""
PER_PICTURE = 5
"""Kinds of hidden data in each picture."""

TEXT_SET = "test-3"
"""Long hidden texts come from this set, which already served its purpose."""


def _hidden(kind: str, placement: str, share: float, **more: Any) -> Hidden:
    return Hidden(kind, placement, share, **more)


CASES = (
    *(_hidden("random", ORDER, share) for share in (0.01, 0.05, 0.10, 0.25, 0.50, 1.0)),
    *(_hidden("random", RANDOM_START, share) for share in (0.01, 0.05, 0.10, 0.25)),
    *(_hidden("random", ORDER, share, planes=(2,)) for share in (0.05, 0.25)),
    *(_hidden("random", ORDER, share, channels="G") for share in (0.05, 0.25)),
    *(_hidden("random", LATTICE, share) for share in (0.01, 0.05, 0.10, 0.25, 0.50)),
    *(_hidden("random", PLACES, share) for share in (0.01, 0.05, 0.10, 0.25, 0.50, 1.0)),
    *(_hidden("random", PLACES, share, planes=(2,)) for share in (0.05, 0.25)),
    _hidden("random", PLACES, 0.10, planes=(1, 0)),
    *(_hidden("random", PIECES, share) for share in (0.05, 0.25)),
    *(_hidden("text", ORDER, share, text=True) for share in (0.01, 0.05, 0.10, 0.25, 0.50, 1.0)),
    *(_hidden("text", RANDOM_START, share, text=True) for share in (0.05, 0.25)),
    *(_hidden("text", PLACES, share, text=True) for share in (0.05, 0.10, 0.25)),
    _hidden("text", ORDER, 0.25, planes=(2,), text=True),
    _hidden("text", ORDER, 0.25, channels="G", text=True),
    *(
        _hidden("repeated", ORDER, share, block=block)
        for block in (64, 500, 5000)
        for share in (0.10, 0.30, 1.0)
    ),
    *(_hidden("repeated", start, 0.30, block=500, text=True) for start in (ORDER, RANDOM_START)),
    _hidden("repeated", ORDER, 0.30, planes=(2,), block=500),
    _hidden("repeated", PLACES, 0.30, block=500),
)


@dataclass(frozen=True)
class Criterion:
    """What a category must reach, fixed before the pictures for it were downloaded."""

    lost: float
    """Highest share of genuine finds that may be lost."""
    alarms: float | None = None
    """Highest share of false alarms, or None for a limit that depends on the older version."""
    fewer: float = 0
    """Share of the older false alarms that must be gone."""


CRITERIA = {
    ORDERED: Criterion(0.02, 0.12),
    SIXTEEN: Criterion(0.01, 0.03),
    "screenshots": Criterion(0.01, fewer=1 / 3),
    "artwork": Criterion(0.01),
    "pixel art": Criterion(0.02),
    "clip art": Criterion(0.01),
    "icons": Criterion(0.01),
    "palette images, as RGB": Criterion(0.01),
    "quantized, 256 colors": Criterion(0.01),
    "quantized, 32 colors, dithered": Criterion(0.01),
    "quantized, web colors, dithered": Criterion(0.01),
    "photographs from JPEG files": Criterion(0.005),
    "large photographs": Criterion(0.005),
    "reduced photographs": Criterion(0.005),
    "lossless photographs": Criterion(0.005),
    "resized photographs": Criterion(0.005),
    "recolored photographs": Criterion(0.005),
}
LOST_BY_KIND = {"text": 0.01, "repeated": 0.005}
LOST_FROM_HALF = 0
"""Finds that may be lost where at least half of the places hold data."""
LESS_RECALL = 0.01


def picture(content: bytes, member: str) -> bytes:
    """Develop a raw photograph, which no JPEG program has touched. Other files stay as they are."""
    if not member.endswith(".dng"):
        return content
    # Only needed for the raw photographs of `validation-6`.
    import rawpy

    with rawpy.imread(io.BytesIO(content)) as raw:
        values = raw.postprocess(use_camera_wb=True)
    file = io.BytesIO()
    Image.fromarray(values).save(file, "PNG", compress_level=1)
    return file.getvalue()


def _program(command: list[str], content: bytes) -> bytes:
    return subprocess.run(  # noqa: S603
        command, input=content, capture_output=True, check=True
    ).stdout


def reduced(rgb: np.ndarray, way: str) -> np.ndarray:
    """The picture with fewer bits for each color, made by a program that is widely used."""
    height, width = rgb.shape[:2]
    size = f"{width}x{height}"
    if way in MAGICK:
        command = ["convert", "-size", size, "-depth", "8", "rgb:-"]
        command += ["-ordered-dither", MAGICK[way], "-depth", "8", "rgb:-"]
        result = _program(command, rgb.tobytes())
    else:
        layout, dither = FFMPEG[way]
        raw = ["ffmpeg", "-v", "error", "-f", "rawvideo", "-s", size]
        there = ["-vf", f"scale=sws_dither={dither},format={layout}", "-f", "rawvideo"]
        small = _program(
            [*raw, "-pix_fmt", "rgb24", "-i", "-", "-sws_dither", dither]
            + [*there, "-pix_fmt", layout, "-"],
            rgb.tobytes(),
        )
        back = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        result = _program([*raw, "-pix_fmt", layout, "-i", "-", *back], small)
    return np.frombuffer(result, np.uint8).reshape(rgb.shape).copy()


@lru_cache(1)
def _prose(folder: Path) -> bytes:
    parts = [
        catalog.read(folder, item, "texts")[:20_000]
        for item in sorted(catalog.catalog("texts")[1], key=lambda item: item.sha256)
        if item.set == TEXT_SET and item.group == "prose"
    ]
    return b"\n".join(parts)


def hide(rgb: np.ndarray, case: Hidden, sha256: str, folder: Path) -> np.ndarray:
    """A copy of the picture with hidden data. Everything random follows from its SHA-256."""
    if not case.text:
        return evaluate.hide_data(rgb, case, sha256)
    source = _prose(folder)
    chance = random(sha256, f"text for {case.name}")
    start = int(chance.integers(len(source)))
    if case.block:
        block = np.take(
            np.frombuffer(source, np.uint8), range(start, start + case.block), 0, None, "wrap"
        )
        return evaluate.hide_data(rgb, case, sha256, block.tobytes())
    size = case.size(rgb.shape[0] * rgb.shape[1])
    # One long text is a block that does not repeat.
    data = np.resize(np.roll(np.frombuffer(source, np.uint8), -start), size).tobytes()
    whole = Hidden(case.kind, case.placement, case.share, case.channels, case.planes, size, True)
    return evaluate.hide_data(rgb, whole, sha256, data)


def places(rgb: np.ndarray) -> list[list[Any]]:
    """Every alarm as test, plane, channels, first row and last row."""
    found = []
    height = len(rgb)
    for finding in pixel_findings(rgb):
        if finding.level != "anomaly":
            continue
        if not finding.places:
            plane = None if finding.id == "impossible_colors" else 0
            found.append([finding.id, plane, "RGB", 0, height])
        for place in finding.places:
            start = 0 if place.start is None else place.start * height
            end = height if place.end is None else place.end * height
            found.append([finding.id, place.plane, "".join(place.channels), start, end])
    return found


def _rows(before: np.ndarray, after: np.ndarray) -> dict[str, tuple[int, int]]:
    """The rows of each channel between the first and the last changed value."""
    result = {}
    for index, name in enumerate("RGB"):
        changed = np.flatnonzero((before[:, :, index] != after[:, :, index]).any(1))
        if len(changed):
            result[name] = (int(changed[0]), int(changed[-1]) + 1)
    return result


Job = tuple[Path, catalog.Item, View, str | None, tuple[int, ...]]


def prepare(folder: Path, item: catalog.Item, view: View, way: str | None) -> np.ndarray:
    rgb = load(
        picture(catalog.read(folder, item), item.member),
        pixels=view.pixels,
        reduce=view.reduce,
        change=view.change,
        sha256=item.sha256,
    )
    return rgb if way is None else reduced(rgb, way)


def _examine(job: Job) -> list[dict[str, Any]]:
    folder, item, view, way, cases = job
    rgb = prepare(folder, item, view, way)
    pixels = rgb.shape[0] * rgb.shape[1]
    common = {"image": item.sha256, "category": view.name, "way": way, "pixels": pixels}
    rows = [{**common, "case": None, "alarms": places(rgb)}]
    for number in cases:
        size = CASES[number].size(pixels)
        if size < evaluate.SMALLEST:
            continue
        changed = hide(rgb, CASES[number], item.sha256, folder)
        row = {**common, "case": number, "bytes": size, "rows": _rows(rgb, changed)}
        rows.append({**row, "alarms": places(changed)})
    return rows


def jobs(folder: Path, sets: list[str]) -> list[Job]:
    items = [item for item in catalog.catalog()[1] if item.set in sets]
    plan: list[tuple[catalog.Item, View, str | None]] = []

    def order(group: str, view: View) -> list[catalog.Item]:
        return evaluate._mixed([item for item in items if item.group == group], view)

    for view in evaluate.CATEGORIES:
        if view.name != SIXTEEN:
            plan += [(i, view, None) for i in order(view.group, view)[: LIMITS.get(view.name)]]
    for name, ways in ((SIXTEEN, PLAIN), (ORDERED, DITHERED)):
        mixed = []
        for group, count in MIXTURE.items():
            view = View(name, group, HALF_MEGAPIXEL)
            mixed += [(item, view) for item in order(group, view)[:count]]
        plan += [(*entry, ways[number % len(ways)]) for number, entry in enumerate(mixed)]
    # Every case comes up equally often in every category.
    used: dict[str, int] = defaultdict(int)
    result = []
    for item, view, way in plan:
        first = used[view.name]
        used[view.name] += PER_PICTURE
        cases = tuple((first + step) * 17 % len(CASES) for step in range(PER_PICTURE))
        result.append((folder, item, view, way, cases))
    return result


def _version(command: list[str]) -> str:
    return _program(command, b"").decode().splitlines()[0]


def run(folder: Path, sets: list[str], output: Path, workers: int | None) -> None:
    todo = jobs(folder, sets)
    started = time.monotonic()
    header = {"kind": "alarms", "sets": sets, **origin(), **evaluate.surroundings()}
    header["programs"] = [_version(["convert", "-version"]), _version(["ffmpeg", "-version"])]
    with (
        gzip.open(output, "wt", encoding="utf-8") as file,
        ProcessPoolExecutor(workers) as pool,
    ):
        file.write(json.dumps(header) + "\n")
        for done, rows in enumerate(pool.map(_examine, todo, chunksize=4), 1):
            file.writelines(json.dumps(row) + "\n" for row in rows)
            if done % 500 == 0:
                minutes = (time.monotonic() - started) / 60
                print(f"{done} of {len(todo)} pictures, {minutes:.1f} minutes", flush=True)


def _overlap(first: tuple[float, float], second: tuple[float, float]) -> float:
    shared = min(first[1], second[1]) - max(first[0], second[0])
    return shared / max(1, min(first[1] - first[0], second[1] - second[0]))


def genuine(row: dict[str, Any], clean: list[list[Any]]) -> set[tuple[str, int, str]]:
    """Test, plane and channel of every alarm of this row that points to the hidden data."""
    case = CASES[row["case"]]
    before = {(test, plane) for test, plane, *_ in clean}
    return {
        (test, plane, name)
        for test, plane, channels, start, end in row["alarms"]
        if plane in case.planes and (test, plane) not in before
        for name in channels
        if name in case.channels
        and name in row["rows"]
        and _overlap((start, end), row["rows"][name]) >= 0.5
    }


def right_plane(row: dict[str, Any], clean: list[list[Any]]) -> bool:
    """Whether an alarm names a plane and channel with data, in any rows.

    It does not count when the same test named this plane in the unchanged picture, too.
    """
    case = CASES[row["case"]]
    before = {(test, plane) for test, plane, *_ in clean}
    return any(
        plane in case.planes and (test, plane) not in before and set(channels) & set(row["rows"])
        for test, plane, channels, *_ in row["alarms"]
    )


Pair = tuple[dict[str, Any], dict[str, Any], bool, bool]
"""The row of both versions, and whether the older and the newer one have a genuine find."""


def pairs(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> list[Pair]:
    result = []
    clean: list[list[Any]] = []
    for first, second in zip(old, new, strict=True):
        keys = ("image", "category", "way", "case")
        if any(first[key] != second[key] for key in keys):
            raise ValueError("the two results are not about the same pictures")
        if first["case"] is None:
            clean = first["alarms"]
            result.append((first, second, False, False))
            continue
        found = genuine(first, clean)
        named = {(t, p, name) for t, p, channels, *_ in second["alarms"] for name in channels}
        result.append((first, second, bool(found), bool(found & named)))
    return result


def located(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> dict[str, list[list[bool]]]:
    """For each category and picture with data, whether each version names the right place.

    Both versions are compared with the alarms of the older one in the unchanged picture.
    """
    result: dict[str, list[list[bool]]] = defaultdict(list)
    clean: list[list[Any]] = []
    for first, second in zip(old, new, strict=True):
        if first["case"] is None:
            clean = first["alarms"]
        else:
            result[first["category"]].append([right_plane(row, clean) for row in (first, second)])
    return result


def _size(row: dict[str, Any]) -> str:
    limits = ((256, "8 to 255"), (1024, "256 to 1,023"), (4096, "1 to 4 KB"))
    limits += ((16_384, "4 to 16 KB"), (65_536, "16 to 64 KB"))
    return next((name for limit, name in limits if row["bytes"] < limit), "over 64 KB")


def _kind(row: dict[str, Any]) -> str:
    case = CASES[row["case"]]
    if not case.block:
        return case.kind
    return f"repeated {'text' if case.text else 'block'} of {case.block:,} bytes"


def _lost(entries: list[Pair]) -> Rate:
    return rate([entry for entry in entries if entry[2]], lambda entry: not entry[3])


def _word(passed: bool) -> str:
    return "met" if passed else "MISSED"


def compare(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> str:
    """The criteria, and then everything that they do not show."""
    entries = pairs(old, new)
    by: dict[str, list[Pair]] = defaultdict(list)
    for entry in entries:
        by[entry[0]["category"]].append(entry)
    main, scores = [], []
    for name, mine in by.items():
        clean = [entry for entry in mine if entry[0]["case"] is None]
        data = [entry for entry in mine if entry[0]["case"] is not None]
        wrong = [rate(clean, lambda entry, n=n: bool(entry[n]["alarms"])) for n in (0, 1)]
        found = [rate(data, lambda entry, n=n: bool(entry[n]["alarms"])) for n in (0, 1)]
        lost = _lost(data)
        wanted = CRITERIA[name]
        fewest = wanted.alarms
        enough = (
            wrong[1].value <= fewest
            if fewest is not None
            else wrong[1].count <= wrong[0].count * (1 - wanted.fewer) + 1e-9
        )
        if fewest is not None:
            text = _percent(fewest)
        else:
            text = f"{1 - wanted.fewer:.0%} of the older" if wanted.fewer else "not more"
        kept = (lost.value or 0) <= wanted.lost
        main.append(
            [name, str(wrong[0]), str(wrong[1]), text, _word(enough)]
            + [str(lost), _percent(wanted.lost), _word(kept)]
        )
        line = [name]
        for alarms, right in zip(wrong, found, strict=True):
            share = precision(right.value, alarms.value, 0.5)
            line += [_percent(right.value), _percent(share), _percent(f1(share, right.value))]
            line.append(_percent(1 - right.value))
        line.append(_word(found[1].value >= found[0].value - LESS_RECALL))
        scores.append(line)
    lines = ["## Criteria for each category", ""]
    head = ["Category", "False alarms, older", "False alarms, newer", "Allowed", "Result"]
    lines += _table([*head, "Genuine finds lost", "Allowed", "Result"], main)
    data = [entry for entry in entries if entry[0]["case"] is not None]
    checks = []
    for kind, limit in LOST_BY_KIND.items():
        lost = _lost([e for e in data if CASES[e[0]["case"]].kind == kind])
        checks.append([f"{kind}, lost", str(lost), _percent(limit)])
        checks[-1].append(_word((lost.value or 0) <= limit))
    lost = _lost([entry for entry in data if CASES[entry[0]["case"]].share >= 0.5])
    checks.append(["at least half of the places, lost", str(lost), str(LOST_FROM_HALF)])
    checks[-1].append(_word(lost.count <= LOST_FROM_HALF))
    lines += ["## Criteria over all categories", ""]
    lines += _table(["Measure", "Value", "Allowed", "Result"], checks)
    lines += ["## Any alarm where data is hidden, in right or wrong places", ""]
    head = ["Category"]
    for version in ("older", "newer"):
        head += [f"Recall, {version}", f"Precision, {version}", f"F1, {version}"]
        head.append(f"Missed, {version}")
    lines += _table([*head, "Recall at most 1 point lower"], scores)
    lines += ["## Recall: an alarm that names the right plane and channel, in any rows", ""]
    body = []
    for name, found in located(old, new).items():
        parts = [rate(found, lambda entry, n=n: entry[n]) for n in (0, 1)]
        passed = parts[1].value >= parts[0].value - LESS_RECALL
        body.append([name, *map(str, parts), _word(passed)])
    lines += _table(["Category", "Older", "Newer", "At most 1 point lower"], body)
    groups = {
        "Kind of data": _kind,
        "Hidden bytes": _size,
        "Pattern": lambda row: CASES[row["case"]].placement,
        "Share of the places": lambda row: f"{CASES[row['case']].share:.0%}",
        "Planes": lambda row: " and ".join(map(str, CASES[row["case"]].planes)),
        "Made by": lambda row: row["way"],
    }
    for title, key in groups.items():
        parts: dict[str, list[Pair]] = defaultdict(list)
        for entry in data:
            parts[key(entry[0])].append(entry)
        body = [[name, str(_lost(mine))] for name, mine in parts.items() if name]
        body.sort(key=lambda line: [int(n) for n in re.findall(r"\d+", line[0].replace(",", ""))])
        lines += [f"## Genuine finds lost: {title.lower()}", ""]
        lines += _table([title, "Lost"], body)
    made: dict[str, list[Pair]] = defaultdict(list)
    for entry in entries:
        if entry[0]["way"] and entry[0]["case"] is None:
            made[entry[0]["way"]].append(entry)
    lines += ["## False alarms by program", ""]
    body = [
        [name, *(str(rate(mine, lambda e, n=n: bool(e[n]["alarms"]))) for n in (0, 1))]
        for name, mine in made.items()
    ]
    lines += _table(["Made by", "Older", "Newer"], body)
    lines += ["## Every lost find", ""]
    body = [
        [e[0]["category"], e[0]["way"] or "", _kind(e[0]), CASES[e[0]["case"]].name]
        + [f"{e[0]['bytes']:,}", "yes" if e[1]["alarms"] else "no", e[0]["image"][:8]]
        for e in data
        if e[2] and not e[3]
    ]
    head = ["Category", "Made by", "Data", "Placement", "Bytes", "Another alarm left", "Picture"]
    lines += _table(head, body)
    return "\n".join(lines)
