"""Measure separate kinds of hidden data in separate kinds of pictures.

`run` and `texts` keep the cases of earlier versions. This module asks wider questions, and answers
each on its own, because success with one kind of hidden data says nothing about another:

- data in order: one piece, from the first pixel or from a random one
- scattered data: the regular scattering of STEGOMINE, truly random places, and separate pieces
- repeated data: one random block or one text, written again and again
- LSB matching: values move by 1, no bit is replaced
- text: short texts at different positions

Every picture is also measured unchanged, as it was downloaded or prepared. Everything that is
random follows from the SHA-256 of the picture and the name of the case.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import platform
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np

from stegomine.analysis.analyze import analyze
from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.layouts import search
from stegomine.analysis.statistics import measure
from stegomine.core.image import LoadedImage, load_png
from stegomine.stego.raw import RawReader

from . import catalog, texts
from .cases import Case, hide, load, random
from .run import HALF_MEGAPIXEL, View, origin

CATEGORIES = (
    View("photographs from JPEG files", "small", HALF_MEGAPIXEL),
    View("large photographs", "large", HALF_MEGAPIXEL),
    View("reduced photographs", "large", HALF_MEGAPIXEL, reduce=4),
    View("lossless photographs", "lossless", HALF_MEGAPIXEL),
    View("resized photographs", "small", HALF_MEGAPIXEL, change="resized"),
    View("recolored photographs", "small", HALF_MEGAPIXEL, change="recolored"),
    View("screenshots", "screenshots", HALF_MEGAPIXEL),
    View("artwork", "artwork", HALF_MEGAPIXEL),
    View("clip art", "clip art", HALF_MEGAPIXEL),
    View("icons", "icons", HALF_MEGAPIXEL),
    View("pixel art", "pixel art", HALF_MEGAPIXEL),
    View("palette images, as RGB", "palette", HALF_MEGAPIXEL),
    View("quantized, 256 colors", "small", HALF_MEGAPIXEL, change="256 colors"),
    View("quantized, 32 colors, dithered", "small", HALF_MEGAPIXEL, change="32 colors, dithered"),
    View("quantized, web colors, dithered", "small", HALF_MEGAPIXEL, change="web colors"),
    View("16-bit color", "small", HALF_MEGAPIXEL, change="16-bit color"),
)
PALETTE_FILES = "palette files, as stored"
"""The unchanged files with their color table, through the whole analysis of the application."""
SMALLEST = 8
"""Fewer hidden bytes than this are not tested."""


@dataclass(frozen=True)
class Hidden:
    """One way to hide random data."""

    kind: str
    placement: str
    share: float
    channels: str = "RGB"
    planes: tuple[int, ...] = (0,)
    block: int = 0
    """Length in bytes of the block that repeats, or 0."""
    text: bool = False
    """The block is a text and not random."""

    @property
    def name(self) -> str:
        planes = "+".join(str(plane) for plane in sorted(self.planes))
        what = f", {'text' if self.text else 'block'} of {self.block:,} bytes" if self.block else ""
        return f"{self.channels} plane {planes}, {self.placement}{what}, {self.share * 100:g}%"

    def size(self, pixels: int) -> int:
        return int(pixels * len(self.channels) * self.share) * len(self.planes) // 8


ORDER, RANDOM_START = "in order", "in order, random start"
LATTICE, PLACES, PIECES = "regular scattering", "random places", "8 pieces"
HIDDEN = (
    *(Hidden("in order", ORDER, share) for share in (0.01, 0.05, 0.10, 0.25, 0.50, 1.0)),
    *(Hidden("in order", RANDOM_START, share) for share in (0.01, 0.05, 0.10, 0.25)),
    *(Hidden("in order", ORDER, share, planes=(2,)) for share in (0.05, 0.25)),
    *(Hidden("in order", ORDER, share, "G") for share in (0.05, 0.25)),
    *(Hidden("scattered", LATTICE, share) for share in (0.01, 0.05, 0.10, 0.25, 0.50)),
    *(Hidden("scattered", PLACES, share) for share in (0.01, 0.05, 0.10, 0.25, 0.50, 1.0)),
    *(Hidden("scattered", PLACES, share, planes=(2,)) for share in (0.05, 0.10, 0.25)),
    *(Hidden("scattered", PLACES, share, "G") for share in (0.05, 0.10, 0.25)),
    Hidden("scattered", PLACES, 0.10, planes=(1, 0)),
    *(Hidden("scattered", PIECES, share) for share in (0.05, 0.10, 0.25)),
    *(
        Hidden("repeated", ORDER, share, block=block)
        for block in (64, 500, 5000)
        for share in (0.10, 0.30, 1.0)
    ),
    Hidden("repeated", ORDER, 0.30, planes=(2,), block=500),
    Hidden("repeated", ORDER, 0.30, "G", block=500),
    Hidden("repeated", RANDOM_START, 0.30, block=500),
    *(Hidden("repeated", start, 0.30, block=500, text=True) for start in (ORDER, RANDOM_START)),
    *(Hidden("LSB matching", "LSB matching", share) for share in (0.01, 0.05, 0.25, 1.0)),
    Hidden("LSB matching", "LSB matching, in order", 0.25),
)
CLASSES = tuple(dict.fromkeys(case.kind for case in HIDDEN))

POSITIONS = (
    "first pixel",
    "random byte",
    "random bit",
    "up to the last pixel",
    "plane 2, random byte",
    "red only, random byte",
    "columns, random byte",
    "every 5th value",
    "scattered",
)
"""A random byte begins at a multiple of 8 bits after the first pixel. A random bit does not."""
TEXT_KINDS = (
    "prose",
    "short messages",
    "Python",
    "JavaScript",
    "C",
    "HTML",
    "CSV",
    "JSON files",
    "JSON messages",
    "UTF-8",
    "Base64",
    "compressed bytes",
)
TEXT_LENGTHS = (16, 24, 40, 80, 200, 1000)
TEXTS = tuple(
    (kind, length, position)
    for position in POSITIONS
    for kind in TEXT_KINDS
    for length in TEXT_LENGTHS
)


def _places(shape: tuple[int, ...], channels: str, *, columns: bool = False) -> np.ndarray:
    """The place of every value of these channels in the flat picture, in reading order."""
    height, width, _ = shape
    places = np.arange(height * width * 3).reshape(height, width, 3)
    if columns:
        places = places.transpose(1, 0, 2)
    return places[:, :, ["RGB".index(name) for name in channels]].reshape(-1)


def _put(flat: np.ndarray, places: np.ndarray, planes: tuple[int, ...], bits: np.ndarray) -> None:
    """All planes of one value are filled before the next value."""
    for number, plane in enumerate(planes):
        mine = bits[number :: len(planes)]
        where = places[: len(mine)]
        flat[where] = flat[where] & ~np.uint8(1 << plane) | mine << plane


def hide_data(rgb: np.ndarray, case: Hidden, sha256: str, block: bytes = b"") -> np.ndarray:
    """A copy of the picture with hidden data. `block` is the text that repeats."""
    if not case.block and case.placement in (ORDER, RANDOM_START, LATTICE):
        # These use the bit writer of STEGOMINE, as the cases of `run` do.
        placement = "scattered" if case.placement == LATTICE else case.placement
        return hide(rgb, Case(case.channels, case.planes, placement, case.share), sha256)
    if case.kind == "LSB matching":
        return hide(rgb, Case(case.channels, case.planes, case.placement, case.share), sha256)
    chance = random(sha256, case.name)
    result = rgb.copy()
    places = _places(rgb.shape, case.channels)
    size = case.size(rgb.shape[0] * rgb.shape[1])
    used = -(-size * 8 // len(case.planes))
    if case.block:
        block = block or chance.bytes(case.block)
        data = np.resize(np.frombuffer(block, np.uint8), size)
    else:
        data = np.frombuffer(chance.bytes(size), np.uint8)
    if case.placement == PLACES:
        places = chance.permutation(places)[:used]
    elif case.placement == PIECES:
        # The pieces have the same length, and the gaps between them have random lengths.
        piece = used // 8
        gaps = np.sort(chance.integers(0, len(places) - piece * 8 + 1, 8))
        places = np.concatenate(
            [places[gap + number * piece :][:piece] for number, gap in enumerate(gaps)]
        )
    elif case.placement == RANDOM_START:
        start = int(chance.integers(0, len(places) - used + 1))
        places = places[start : start + used]
    bits = np.unpackbits(data)[: len(places) * len(case.planes)]
    _put(result.reshape(-1), places, case.planes, bits)
    return result


def hide_text(
    rgb: np.ndarray, data: bytes, position: str, chance: np.random.Generator
) -> np.ndarray | None:
    """A copy of the picture with a text in it, or None when it does not fit."""
    bits = np.unpackbits(np.frombuffer(data, np.uint8))
    places = _places(
        rgb.shape,
        "R" if position.startswith("red") else "RGB",
        columns=position.startswith("columns"),
    )
    free = len(places) - len(bits)
    if free < 64 or (position == "every 5th value" and len(bits) * 5 > len(places)):
        return None
    if position == "every 5th value":
        places = places[::5]
    elif position == "scattered":
        places = chance.choice(places, len(bits), replace=False)
    elif position == "up to the last pixel":
        places = places[free:]
    elif position == "random bit":
        places = places[int(chance.integers(0, free // 8)) * 8 + int(chance.integers(1, 8)) :]
    elif position.endswith("random byte"):
        places = places[int(chance.integers(1, free // 8 + 1)) * 8 :]
    result = rgb.copy()
    _put(result.reshape(-1), places, (2,) if position.startswith("plane 2") else (0,), bits)
    return result


def _marks(findings: tuple) -> dict[str, Any]:
    return {
        "levels": {finding.id: finding.level for finding in findings},
        "places": [
            [finding.id, place.plane, "".join(place.channels)]
            for finding in findings
            if finding.level == "anomaly"
            for place in finding.places
        ],
    }


def _tests(rgb: np.ndarray) -> dict[str, Any]:
    started = time.perf_counter()
    findings = statistical_findings(measure(rgb), check_colors(rgb))
    return {**_marks(findings), "seconds": time.perf_counter() - started}


def _search(image: LoadedImage, data: bytes = b"") -> dict[str, Any]:
    """What the search for readable data reports, and whether it is the hidden text."""
    started = time.perf_counter()
    hits = search(image)
    seconds = time.perf_counter() - started
    found = whole = False
    for hit in hits:
        if data and hit.content.kind == "text":
            read = RawReader(image, hit.layout).read(hit.offset, len(data))
            found |= read[:64] == data[:64]
            whole |= read == data
    return {
        "reported": [hit.content.kind for hit in hits],
        "found": found,
        "whole": whole,
        "search_seconds": seconds,
    }


Job = tuple[Path, str, catalog.Item, View, list[int], list[tuple[int, int]]]


def _prepare(folder: Path, item: catalog.Item, view: View) -> np.ndarray:
    return load(
        catalog.read(folder, item),
        pixels=view.pixels,
        reduce=view.reduce,
        change=view.change,
        sha256=item.sha256,
    )


def _examine(job: Job) -> list[dict[str, Any]]:
    folder, chosen, item, view, cases, written = job
    common = {"image": item.sha256, "category": view.name}
    if view.name == PALETTE_FILES:
        image = load_png(catalog.read(folder, item))
        found = analyze(image)
        kinds = [hit.content.kind for hit in found.layouts]
        return [
            {
                **common,
                "case": None,
                "pixels": int(image.rgb.size // 3),
                "pixel_tests": found.pixel_note is None,
                "reported": kinds,
                **_marks(found.findings),
            }
        ]
    rgb = _prepare(folder, item, view)
    pixels = rgb.shape[0] * rgb.shape[1]
    rows = [{**common, "case": None, "pixels": pixels, **_tests(rgb), **_search(as_image(rgb))}]
    clean = "anomaly" in rows[0]["levels"].values()
    for number in cases:
        case = HIDDEN[number]
        if case.size(pixels) < SMALLEST:
            continue
        block = texts.excerpt(folder, chosen, "prose", case.block, number) if case.text else b""
        changed = hide_data(rgb, case, item.sha256, block)
        row = {**common, "case": number, "pixels": pixels, "before": clean, **_tests(changed)}
        rows.append({**row, **_search(as_image(changed), block)})
    for number, sample in written:
        kind, length, position = TEXTS[number]
        data = texts.excerpt(folder, chosen, kind, length, sample)
        chance = random(item.sha256, f"{kind} {length} {position}")
        changed = hide_text(rgb, data, position, chance)
        if changed is None:
            continue
        row = {**common, "text": number, "pixels": pixels, "before": clean}
        row |= _search(as_image(changed), data)
        if length == TEXT_LENGTHS[-1]:
            row |= _tests(changed)
        rows.append(row)
    return rows


as_image = texts.as_image


def _mixed(items: list[catalog.Item], view: View) -> list[catalog.Item]:
    """A fixed order that does not follow the sources."""
    return sorted(
        items, key=lambda item: hashlib.sha256(f"{view.name} {item.sha256}".encode()).digest()
    )


def jobs(folder: Path, chosen: str, per_case: int, per_text: int) -> list[Job]:
    """Each case takes `per_case` pictures of every category, and each text `per_text` in all."""
    items = [item for item in catalog.catalog()[1] if item.set == chosen]
    plan: list[Job] = []
    groups: list[list[Job]] = []
    for view in CATEGORIES:
        members = [
            (folder, chosen, item, view, [], [])
            for item in _mixed([item for item in items if item.group == view.group], view)
        ]
        if members:
            groups.append(members)
            plan += members
            for number in range(len(HIDDEN)):
                for step in range(min(per_case, len(members))):
                    members[(number * per_case + step) % len(members)][4].append(number)
    for number in range(len(TEXTS)):
        for step in range(per_text if groups else 0):
            members = groups[(number + step) % len(groups)]
            place = (number * per_text + step) // len(groups)
            members[place % len(members)][5].append((number, step))
    view = View(PALETTE_FILES, "palette", 0)
    plan += [(folder, chosen, item, view, [], []) for item in items if item.group == "palette"]
    # Long jobs first keep every processor busy until the end.
    return sorted(plan, key=lambda job: -len(job[4]) * 2 - len(job[5]))


def surroundings() -> dict[str, Any]:
    """Everything beside the code that the figures depend on."""
    return {
        "python": platform.python_version(),
        "system": platform.platform(),
        "packages": {
            name: version(name) for name in ("numpy", "scipy", "pillow", "opencv-python-headless")
        },
        "images.json": hashlib.sha256(catalog.LIST.read_bytes()).hexdigest(),
        "texts.json": hashlib.sha256(catalog.TEXTS.read_bytes()).hexdigest(),
    }


def run(
    folder: Path, chosen: str, per_case: int, per_text: int, output: Path, workers: int | None
) -> None:
    todo = jobs(folder, chosen, per_case, per_text)
    started = time.monotonic()
    with gzip.open(output, "wt", encoding="utf-8") as file:
        header = {"set": chosen, "per_case": per_case, "per_text": per_text, "kind": "evaluate"}
        file.write(json.dumps({**header, **origin(), **surroundings()}) + "\n")
        with ProcessPoolExecutor(workers) as pool:
            for done, rows in enumerate(pool.map(_examine, todo, chunksize=2), 1):
                file.writelines(json.dumps(row) + "\n" for row in rows)
                if done % 500 == 0:
                    minutes = (time.monotonic() - started) / 60
                    print(f"{done} of {len(todo)} pictures, {minutes:.1f} minutes", flush=True)
