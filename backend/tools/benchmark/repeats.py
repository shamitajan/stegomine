"""Measure how repeated data is found, and what pictures that repeat by nature do.

Each question stays separate: how long the block is, how often it is stored, how the copies are
spread, what they hold, and how they are written. Random blocks stand for encrypted or compressed
data. Structured blocks are texts and JSON messages from the lists of the benchmark.

Pictures that repeat by nature are made from the pictures of every category: tiles, tiles under a
gradient, and so on. Nothing is hidden in them, so each find in them is wrong. Everything that is
random follows from the SHA-256 of the picture and the name of the case.
"""

from __future__ import annotations

import gzip
import json
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

try:
    from stegomine.analysis.repeats import search_repeats
except ImportError:
    # Versions before 1.6.0 cannot find repeated data.
    search_repeats = None

from . import catalog, texts
from .cases import random
from .evaluate import CATEGORIES, HIDDEN, _mixed, _places, _tests, hide_data, surroundings
from .run import HALF_MEGAPIXEL, View, origin

VIEWS = (
    *CATEGORIES,
    View("textures", "textures", HALF_MEGAPIXEL),
    View("textures, tiled", "textures", HALF_MEGAPIXEL, change="tiled"),
)
FIRST, START, APART, GROUPS = "from the first pixel", "random start", "separate copies", "two parts"
EVEN = "copies at regular distances"
RANDOM = "random"
TEXT_SETS = {"validation-4": "validation-4", "validation-5": "validation-4"}
"""Every other set only serves for development and takes the texts of `tuning`."""


@dataclass(frozen=True)
class Repeated:
    """One way to store the same block several times."""

    topic: str
    size: int
    """Bytes of the block."""
    copies: int = 0
    share: float = 0.0
    """Part of the chosen bits that the copies fill, when `copies` is 0."""
    spread: str = START
    channels: str = "RGB"
    planes: tuple[int, ...] = (0,)
    payload: str = RANDOM
    way: str = "replaced bits"

    @property
    def name(self) -> str:
        often = f"{self.copies} copies" if self.copies else f"{self.share:.0%} filled"
        planes = "+".join(map(str, sorted(self.planes)))
        what = "" if self.payload == RANDOM else f"{self.payload}, "
        return (
            f"{what}{self.size:,} bytes, {often}, {self.spread}, {self.channels} plane {planes}"
            f"{'' if self.way == 'replaced bits' else ', ' + self.way}"
        )


SIZES = (16, 32, 64, 128, 500, 2000, 8000)
SIZE, COPIES, SPREAD = "block length", "number of copies", "distribution"
PLACE, STRUCTURED, WAY = "channels and bit planes", "structured data", "way of writing"
CASES = (
    *(Repeated(SIZE, size, share=0.30) for size in SIZES),
    *(Repeated(COPIES, size, copies) for copies in (2, 4, 16) for size in SIZES),
    Repeated(SPREAD, 500, share=0.05),
    Repeated(SPREAD, 500, share=0.30, spread=FIRST),
    Repeated(SPREAD, 500, share=1.0, spread=FIRST),
    *(Repeated(SPREAD, 500, copies, spread=APART) for copies in (2, 4, 16)),
    *(Repeated(SPREAD, 128, copies, spread=APART) for copies in (4, 16)),
    Repeated(SPREAD, 500, 12, spread=GROUPS),
    *(Repeated(PLACE, 500, share=0.30, planes=(plane,)) for plane in (1, 2, 3, 4)),
    *(Repeated(PLACE, 500, share=0.30, channels=names) for names in ("R", "G", "B", "RG")),
    Repeated(PLACE, 500, share=0.30, planes=(1, 0)),
    *(
        Repeated(STRUCTURED, size, 8, payload=kind)
        for kind in ("prose", "JSON messages")
        for size in (80, 500)
    ),
    Repeated(STRUCTURED, 500, 8, payload="Base64"),
    Repeated(STRUCTURED, 2000, 8, payload="Python"),
    *(
        Repeated(WAY, 500, share=0.30, way=way)
        for way in ("LSB matching", "columns", "0.1% damaged", "1% damaged", "every second value")
    ),
    Repeated(SPREAD, 500, 16, spread=EVEN),
)
OLDER = tuple(number for number, case in enumerate(HIDDEN) if case.kind == "repeated")
"""The cases of `evaluate`, which were also measured with 1.5.0."""
ONCE = "data that does not repeat"


def _tiled(rgb: np.ndarray, height: int, width: int) -> np.ndarray:
    lines, columns = -(-height // rgb.shape[0]), -(-width // rgb.shape[1])
    return np.tile(rgb, (lines, columns, 1))[:height, :width]


def _lighter(rgb: np.ndarray, step: np.ndarray | int) -> np.ndarray:
    return np.clip(rgb.astype(np.int16) + step, 0, 255).astype(np.uint8)


def natural(rgb: np.ndarray, kind: str, sha256: str) -> np.ndarray:
    """A picture that repeats, without hidden data."""
    chance = random(sha256, kind)
    height, width = min(600, rgb.shape[0]), min(800, rgb.shape[1])
    if kind == "mirrored":
        half = rgb[:, : max(1, rgb.shape[1] // 2)]
        return np.concatenate((half, half[:, ::-1]), 1)
    if kind == "enlarged":
        return rgb[: -(-height // 2), : -(-width // 2)].repeat(2, 0).repeat(2, 1)
    if kind.startswith("copied part"):
        result = rgb.copy()
        lines, columns = max(1, rgb.shape[0] // 3), max(1, rgb.shape[1] // 2)
        part = rgb[:lines, :columns]
        left = int(chance.integers(0, rgb.shape[1] - columns + 1))
        result[-lines:, left : left + columns] = _lighter(part, 8 if "lighter" in kind else 0)
        return result
    if kind == "ordered pattern":
        four = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) * 2
        pattern = np.tile(four, (height // 4 + 1, width // 4 + 1))[:height, :width, None]
        return _lighter((rgb[:height, :width] + pattern) // 32 * 36, 0)
    side = int(chance.integers(24, 97))
    top, left = (max(0, size - side) // 3 for size in rgb.shape[:2])
    tiles = _tiled(rgb[top : top + side, left : left + side], height, width)
    if kind == "tiles under a gradient":
        return _lighter(tiles, (np.arange(width) * 40 // width)[None, :, None])
    if kind == "tiles in steps of brightness":
        return _lighter(tiles, (np.arange(height) // side * 4 % 64)[:, None, None])
    if kind == "tiles with noise":
        return _lighter(tiles, np.rint(chance.normal(0, 1.0, tiles.shape)).astype(np.int16))
    return tiles


NATURAL = (
    "tiles",
    "tiles under a gradient",
    "tiles in steps of brightness",
    "tiles with noise",
    "mirrored",
    "copied part",
    "copied part, lighter",
    "enlarged",
    "ordered pattern",
)


def block_of(case: Repeated, folder: Path, chosen: str, sha256: str) -> bytes:
    if case.payload == RANDOM:
        return random(sha256, case.name).bytes(case.size)
    number = int(sha256[:8], 16) % 1000
    return texts.excerpt(folder, TEXT_SETS.get(chosen, "tuning"), case.payload, case.size, number)


def hide_repeated(
    rgb: np.ndarray, case: Repeated, sha256: str, block: bytes
) -> tuple[np.ndarray, list[tuple[int, int]]] | None:
    """The changed picture, and the first and last pixel of each part. None when it does not fit."""
    columns = case.way == "columns"
    picture = rgb.transpose(1, 0, 2).copy() if columns else rgb.copy()
    chance = random(sha256, f"{case.name} places")
    places = _places(picture.shape, case.channels)
    step = 2 if case.way == "every second value" else 1
    places = places[::step]
    per_value = len(case.planes)
    bits = np.unpackbits(np.frombuffer(block, np.uint8))
    used = case.copies * len(bits) if case.copies else int(len(places) * per_value * case.share)
    length = -(-used // per_value)
    if length > len(places) or used < 2 * len(bits):
        return None
    parts = {APART: case.copies, EVEN: case.copies, GROUPS: 2}.get(case.spread, 1)
    size = length // parts
    free = len(places) - size * parts
    if parts > 1 and free < parts:
        return None
    if case.spread == FIRST:
        starts = [0]
    elif case.spread == EVEN:
        starts = [number * (len(places) // parts) for number in range(parts)]
    else:
        gaps = np.sort(chance.integers(0, free + 1, parts))
        starts = [int(gap) + number * size for number, gap in enumerate(gaps)]
    flat = picture.reshape(-1)
    for start in starts:
        data = np.resize(bits, size * per_value)
        if case.way.endswith("damaged"):
            data = data ^ (chance.random(len(data)) < float(case.way.split("%")[0]) / 100)
        where = places[start : start + size]
        for number, plane in enumerate(case.planes):
            mine = data[number::per_value]
            if case.way == "LSB matching":
                values = flat[where].astype(np.int16)
                move = np.where(values == 0, 1, np.where(values == 255, -1, 0))
                move = np.where(move == 0, chance.integers(0, 2, size) * 2 - 1, move)
                flat[where] = values + np.where(values & 1 != mine, move, 0)
            else:
                flat[where] = flat[where] & np.uint8(255 & ~(1 << plane)) | mine << plane
    spans = [(int(places[s]) // 3, int(places[s + size - 1]) // 3) for s in starts]
    return (picture.transpose(1, 0, 2).copy() if columns else picture), spans


def _finds(rgb: np.ndarray, limit: float | None, columns: bool = False) -> dict[str, Any]:
    if search_repeats is None:
        return {"finds": [], "seconds": 0.0}
    image = texts.as_image(rgb)
    started = time.perf_counter()
    # The analysis reads rows. Columns are only searched when the user asks for it.
    orders = ("rows", "columns") if columns else ("rows",)
    found = search_repeats(image, orders, **({} if limit is None else {"limit": limit}))
    seconds = time.perf_counter() - started
    rows = []
    for item in found:
        down = item.layout.order == "columns"
        line = image.height if down else image.width

        def pixel(column: int, row: int, line: int = line, down: bool = down) -> int:
            return column * line + row if down else row * line + column

        rows.append(
            {
                "channels": item.layout.channels,
                "planes": sorted(item.layout.planes),
                "order": item.layout.order,
                "bits": item.block_bits,
                "copies": item.copies,
                "parts": item.part_count,
                "spans": [
                    [pixel(part.column, part.row), pixel(part.end_column, part.end_row)]
                    for part in item.parts
                ],
                "evidence": item.evidence,
                "content": item.content.kind,
            }
        )
    return {"finds": rows, "seconds": seconds}


Job = tuple[Path, str, catalog.Item, View, list[int], list[int], list[int], bool, float | None]


def _examine(job: Job) -> list[dict[str, Any]]:
    from .evaluate import _prepare

    folder, chosen, item, view, cases, older, kinds, tested, limit = job
    rgb = _prepare(folder, item, view)
    pixels = rgb.shape[0] * rgb.shape[1]
    common = {"image": item.sha256, "set": chosen, "category": view.name, "pixels": pixels}

    def row(picture: np.ndarray, tests: bool = tested, **more: Any) -> dict[str, Any]:
        down = more["kind"] == "hidden" and CASES[more["case"]].way == "columns"
        marks = _tests(picture) if tests else {}
        return {**common, **more, **marks, **_finds(picture, limit, down)}

    rows = [row(rgb, kind="clean")]
    for number in kinds:
        kind = NATURAL[number]
        rows.append(row(natural(rgb, kind, item.sha256), False, kind="natural", natural=kind))
    if cases:
        bits = random(item.sha256, ONCE).integers(0, 2, rgb.size * 3 // 10, np.uint8)
        once = rgb.copy()
        once.reshape(-1)[: len(bits)] = once.reshape(-1)[: len(bits)] & 254 | bits
        rows.append(row(once, False, kind="once"))
    for number in cases:
        case = CASES[number]
        block = block_of(case, folder, chosen, item.sha256)
        changed = hide_repeated(rgb, case, item.sha256, block)
        if changed:
            truth = {"case": number, "bits": len(block) * 8, "spans": changed[1]}
            rows.append(row(changed[0], False, kind="hidden", **truth))
    for number in older:
        case = HIDDEN[number]
        if case.size(pixels) < 2 * case.block:
            continue
        block = b""
        if case.text:
            block = texts.excerpt(
                folder, TEXT_SETS.get(chosen, "tuning"), "prose", case.block, number
            )
        rows.append(row(hide_data(rgb, case, item.sha256, block), kind="older", case=number))
    return rows


def jobs(
    folder: Path, sets: list[str], per_case: int, clean: int, tested: bool, limit: float | None
) -> list[Job]:
    """`per_case` pictures of each category for every case, and `clean` unchanged ones."""
    items = [item for item in catalog.catalog()[1] if item.set in sets]
    plan: list[Job] = []
    for view in VIEWS:
        members = _mixed([item for item in items if item.group == view.group], view)
        mine = [
            (folder, item.set, item, view, [], [], [], tested, limit)
            for item in members[: clean or None]
        ]
        if not mine:
            continue
        place = 0
        for slot, numbers in ((4, range(len(CASES))), (5, OLDER), (6, range(len(NATURAL)))):
            for number in numbers:
                for _ in range(min(per_case, len(mine))):
                    mine[place % len(mine)][slot].append(number)
                    place += 1
        plan += mine
    return sorted(plan, key=lambda job: -len(job[4]) - 4 * len(job[5]) - len(job[6]))


def run(
    folder: Path,
    sets: list[str],
    per_case: int,
    clean: int,
    output: Path,
    workers: int | None,
    tested: bool = True,
    limit: float | None = None,
) -> None:
    todo = jobs(folder, sets, per_case, clean, tested, limit)
    started = time.monotonic()
    with gzip.open(output, "wt", encoding="utf-8") as file:
        header = {"set": ", ".join(sets), "per_case": per_case, "clean": clean, "kind": "repeats"}
        header |= {"pixel_tests": tested, "limit": limit, "searched": search_repeats is not None}
        file.write(json.dumps({**header, **origin(), **surroundings()}) + "\n")
        with ProcessPoolExecutor(workers) as pool:
            for rows in pool.map(_examine, todo, chunksize=2):
                file.writelines(json.dumps(row) + "\n" for row in rows)
    print(f"{len(todo):,} pictures, {(time.monotonic() - started) / 60:.1f} minutes")
