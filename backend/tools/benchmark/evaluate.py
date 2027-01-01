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

from stegomine import config
from stegomine.analysis.analyze import analyze
from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.layouts import describe_layout, search
from stegomine.analysis.statistics import measure
from stegomine.core.image import LoadedImage, load_png
from stegomine.stego.raw import RawReader

try:
    from stegomine.analysis.text_search import search_text
except ImportError:
    # Version 1.5.0 searches from the first pixel only.
    search_text = None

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
    "green only, plane 1, random bit",
    "planes 1 and 0, random bit",
    "plane 5, random bit",
    "blue first, random bit",
    "lowest bit first, random bit",
)
"""A random byte begins at a multiple of 8 bits after the first pixel. A random bit does not.

Texts are in plane 0 of all three channels when the name does not say otherwise.
"""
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


CHANNELS = {"red": "R", "green": "G", "blue": "BGR"}
PLANES = {"planes 1 and 0": (1, 0), "plane 1": (1,), "plane 2": (2,), "plane 5": (5,)}


def hide_text(
    rgb: np.ndarray, data: bytes, position: str, chance: np.random.Generator
) -> np.ndarray | None:
    """A copy of the picture with a text in it, or None when it does not fit."""
    order = "little" if position.startswith("lowest bit first") else "big"
    bits = np.unpackbits(np.frombuffer(data, np.uint8), bitorder=order)
    channels = CHANNELS.get(position.split()[0], "RGB")
    places = _places(rgb.shape, channels, columns=position.startswith("columns"))
    planes = next((planes for name, planes in PLANES.items() if name in position), (0,))
    # The bits of this layout in their order. Every value holds one bit for each plane.
    numbers = np.arange(len(places) * len(planes))
    free = len(numbers) - len(bits)
    if free < 64 or (position == "every 5th value" and len(bits) * 5 > len(numbers)):
        return None
    if position == "every 5th value":
        numbers = numbers[::5]
    elif position == "scattered":
        numbers = chance.choice(numbers, len(bits), replace=False)
    elif position == "up to the last pixel":
        numbers = numbers[free:]
    elif position.endswith("random bit"):
        numbers = numbers[int(chance.integers(0, free // 8)) * 8 + int(chance.integers(1, 8)) :]
    elif position.endswith("random byte"):
        numbers = numbers[int(chance.integers(1, free // 8 + 1)) * 8 :]
    numbers = numbers[: len(bits)]
    result = rgb.copy()
    for number, plane in enumerate(planes):
        mine = numbers % len(planes) == number
        where = places[numbers[mine] // len(planes)]
        _put(result.reshape(-1), where, (plane,), bits[mine])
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


PIECE = 8
"""A reported text that shares no piece of this many bytes with the hidden one is wrong."""


def _holds(text: bytes, data: bytes, size: int) -> bool:
    """Whether a text contains any piece of the hidden data with this size."""
    return any(data[start : start + size] in text for start in range(len(data) - size + 1))


def _search(image: LoadedImage, data: bytes = b"") -> dict[str, Any]:
    """What the searches for readable data report, and whether it is the hidden text.

    The same rule applies to every version. Random readable characters can stand in front of a
    hidden text, so a text counts as found when at least half of it is reported in one piece.
    """
    started = time.perf_counter()
    hits = search(image)
    seconds = time.perf_counter() - started
    started = time.perf_counter()
    elsewhere = search_text(image, hits) if search_text else ()
    row = {
        "reported": [hit.content.kind for hit in (*hits, *elsewhere)],
        "elsewhere": len(elsewhere),
        "wrong": [],
        "found": False,
        "whole": False,
        "exact": False,
        "search_seconds": seconds,
        "elsewhere_seconds": time.perf_counter() - started,
    }
    for hit in (*hits, *elsewhere):
        if hit.content.kind != "text":
            continue
        length = min(hit.content.length or config.MAX_RAW_BYTES, config.MAX_RAW_BYTES)
        text = RawReader(image, hit.layout).read(hit.offset, max(length, len(data)))
        row["found"] |= bool(data) and _holds(text, data, (len(data) + 1) // 2)
        row["whole"] |= bool(data) and data in text
        row["exact"] |= bool(data) and text.startswith(data[:64])
        if not data or not _holds(text, data, PIECE):
            row["wrong"].append(describe_layout(hit.layout))
    return row


Job = tuple[Path, str, catalog.Item, View, list[int], list[tuple[int, int]], bool]
"""Pictures, set, picture, category, numbers of the cases, texts, and whether pixel tests run."""


def _prepare(folder: Path, item: catalog.Item, view: View) -> np.ndarray:
    return load(
        catalog.read(folder, item),
        pixels=view.pixels,
        reduce=view.reduce,
        change=view.change,
        sha256=item.sha256,
    )


def _examine(job: Job) -> list[dict[str, Any]]:
    folder, chosen, item, view, cases, written, tested = job

    def tests(picture: np.ndarray) -> dict[str, Any]:
        return _tests(picture) if tested else {}

    common = {"image": item.sha256, "category": view.name}
    if view.name == PALETTE_FILES:
        image = load_png(catalog.read(folder, item))
        if not tested:
            row = {**common, "case": None, "pixels": int(image.rgb.size // 3)}
            return [{**row, **_search(image)}]
        found = analyze(image)
        kinds = [hit.content.kind for hit in found.layouts]
        kinds += [hit.content.kind for hit in getattr(found, "texts", ())]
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
    rows = [{**common, "case": None, "pixels": pixels, **tests(rgb), **_search(as_image(rgb))}]
    clean = "anomaly" in rows[0].get("levels", {}).values()
    for number in cases:
        case = HIDDEN[number]
        if case.size(pixels) < SMALLEST:
            continue
        block = texts.excerpt(folder, chosen, "prose", case.block, number) if case.text else b""
        changed = hide_data(rgb, case, item.sha256, block)
        row = {**common, "case": number, "pixels": pixels, "before": clean, **tests(changed)}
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
            row |= tests(changed)
        rows.append(row)
    return rows


as_image = texts.as_image


def _mixed(items: list[catalog.Item], view: View) -> list[catalog.Item]:
    """A fixed order that does not follow the sources."""
    return sorted(
        items, key=lambda item: hashlib.sha256(f"{view.name} {item.sha256}".encode()).digest()
    )


def jobs(folder: Path, chosen: str, per_case: int, per_text: int, tested: bool = True) -> list[Job]:
    """Each case takes `per_case` pictures of every category, and each text `per_text` in all."""
    items = [item for item in catalog.catalog()[1] if item.set == chosen]
    plan: list[Job] = []
    groups: list[list[Job]] = []
    for view in CATEGORIES:
        members = [
            (folder, chosen, item, view, [], [], tested)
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
    plan += [
        (folder, chosen, item, view, [], [], tested) for item in items if item.group == "palette"
    ]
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
    folder: Path,
    chosen: str,
    per_case: int,
    per_text: int,
    output: Path,
    workers: int | None,
    tested: bool = True,
) -> None:
    todo = jobs(folder, chosen, per_case, per_text, tested)
    started = time.monotonic()
    with gzip.open(output, "wt", encoding="utf-8") as file:
        header = {"set": chosen, "per_case": per_case, "per_text": per_text, "kind": "evaluate"}
        header["pixel_tests"] = tested
        file.write(json.dumps({**header, **origin(), **surroundings()}) + "\n")
        with ProcessPoolExecutor(workers) as pool:
            for done, rows in enumerate(pool.map(_examine, todo, chunksize=2), 1):
                file.writelines(json.dumps(row) + "\n" for row in rows)
                if done % 500 == 0:
                    minutes = (time.monotonic() - started) / 60
                    print(f"{done} of {len(todo)} pictures, {minutes:.1f} minutes", flush=True)
