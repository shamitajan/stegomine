"""Weighted stego-image analysis: how many bits of a plane look replaced, and in which rows.

The method of Fridrich and Goljan, with the pixel filter, weights and bias correction of Ker and
Boehme (2008). Each pixel is predicted from its eight neighbors. Replacing a bit pushes a pixel
away from its prediction in a direction that the bit itself reveals: a replaced bit that is now 1
made the pixel too high, and one that is now 0 made it too low. Pixels in smooth areas count more.

The published method covers the lowest bit. Two things change in higher planes:

- Neighboring pixels often have the same bit, and their replaced bits move the prediction. The
  result is too high without the bias correction, which measures how often neighbors agree.
- A replaced bit raises the variance around it, so the weights would favor areas without data. The
  constant in the weight therefore grows with the size of a step in the plane.

An image is reduced to tables of whole numbers in one scan, so every computer gives the same
figures.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

WEIGHTED_METHOD = (
    "Weighted stego-image analysis of bit planes 0 to 5 (Fridrich and Goljan, 2004; Ker and "
    "Boehme, 2008), for the whole image and for 64 strips of rows. Short runs of strips that stand "
    "out are measured again in quarters of a strip."
)
PLANES = 6
BANDS = 64
# A short run of strips is examined again in finer steps when it stands out by so many standard
# errors and so large a share. Data that fills only a part of a strip is too weak otherwise.
FINER, LOOK_STRIPS, LOOK_STRENGTH, LOOK_SHARE = 4, 4, 4.0, 0.1
# Flat tiles contradict an estimate when they show less than this part of the expected changes.
TILE, FLAT_TILES, FLAT_SHARE = 4, 40, 0.125
# From this estimate on, a plane may hold data together with others.
FILLED = 0.03
_SETS = 1 << PLANES

# Pixels are sorted into classes by the variance of their neighbors, three for each doubling of
# variance + 5. All pixels of a class have the weight of its middle.
_CLASSES = 36
_LIMITS = [math.ceil(320 * 2 ** (number / 3)) - 320 for number in range(1, _CLASSES)]
CLASS_VARIANCE = np.array([5 * 2 ** ((number + 0.5) / 3) - 5 for number in range(_CLASSES)])
# 64 times the variance of eight values from 0 to 255 is at most 1,040,400.
_CLASS_OF = np.searchsorted(_LIMITS, np.arange(1_040_401), side="right").astype(np.int32)

# Near black and white a pixel can only move one way, which would look like a change. Plane b uses
# the values from 2 steps up to 2 steps below 256. This is the number of planes a value is good for.
_USABLE_PLANES = np.array(
    [
        sum(2 << plane <= value < 256 - (2 << plane) for plane in range(PLANES))
        for value in range(256)
    ],
    np.int32,
)


# These figures support a verdict. Files with experiments keep the fields that they always had.
NOT_EXPORTED = {"exported": False}


def weight_constant(plane: int) -> float:
    """The published constant is 5. Random bits in a plane add a variance of 4^plane / 4."""
    return max(5.0, 0.75 * 4**plane)


@dataclass(frozen=True)
class Stretch:
    """The run of rows whose estimate stands out most from the rest of the image."""

    start: float
    end: float
    """Position from the top, as a share of the image height."""
    inside: float
    outside: float
    """Estimated share of replaced bits within the run and in all other rows."""
    strength: float
    """Difference between the two, in standard errors."""
    untouched: float = field(default=0.0, metadata=NOT_EXPORTED)
    """Share of the run whose flat tiles show no change of this plane."""


@dataclass(frozen=True)
class WeightedPlane:
    plane: int
    estimate: float | None
    """Estimated share of replaced bits. None when no pixel can be used."""
    error: float | None
    """Standard error of the estimate from random variation alone."""
    bands: tuple[float | None, ...]
    """The estimate for equal strips of the image, from top to bottom."""
    stretch: Stretch | None
    flat: int = field(default=0, metadata=NOT_EXPORTED)
    flat_changed: int = field(default=0, metadata=NOT_EXPORTED)
    """Tiles of 4 by 4 pixels with one value, and those that differ in this plane and in no plane
    that looks ordinary. Replaced bits turn the first kind into the second."""


@dataclass(frozen=True)
class Weighted:
    residual: float | None
    """Mean squared distance between pixels and their prediction. Drawings are near 0."""
    planes: tuple[WeightedPlane, ...]


@dataclass(frozen=True)
class _Tables:
    """What is known about each strip of rows. Every plane can be read from these."""

    values: np.ndarray
    """Strip, figure, class, pixel value. Figures: pixels, sum of 4 times the distance from the
    prediction, and sum of its square."""
    pairs: np.ndarray
    """Strip, class, planes the pixel is good for, bits that differ from the neighbor. Neighbors at
    a side count 2 and those at a corner count -1, as in the prediction."""


def _scan(values: np.ndarray, edges: np.ndarray) -> _Tables:
    strips = len(edges) - 1
    counts = np.zeros((strips, 3, _CLASSES, 256))
    pairs = np.zeros((strips, _CLASSES, PLANES + 1, 1 << PLANES))
    pair_bins = pairs[0].size
    for strip, (top, bottom) in enumerate(zip(edges[:-1], edges[1:], strict=True)):
        rows = values[top : bottom + 2]
        middle = rows[1:-1, 1:-1]
        block = rows.astype(np.int32)
        # The published filter is the second difference along rows and then along columns.
        across = block[:, :-2] - 2 * block[:, 1:-1] + block[:, 2:]
        distance = (across[:-2] - 2 * across[1:-1] + across[2:]).reshape(-1)
        # 64 times the variance of the eight neighbors. The pixel itself must stay out: a changed
        # pixel would raise the variance, lose weight and pull every estimate down.
        total = block[:, :-2] + block[:, 1:-1] + block[:, 2:]
        total = total[:-2] + total[1:-1] + total[2:] - block[1:-1, 1:-1]
        np.square(block, out=block)
        spread = block[:, :-2] + block[:, 1:-1] + block[:, 2:]
        spread = spread[:-2] + spread[1:-1] + spread[2:] - block[1:-1, 1:-1]
        kind = _CLASS_OF[8 * spread - total * total]

        place = (kind * 256 + middle).reshape(-1).astype(np.intp)
        size = _CLASSES * 256
        counts[strip, 0] = np.bincount(place, minlength=size).reshape(_CLASSES, 256)
        counts[strip, 1] = np.bincount(place, distance, size).reshape(_CLASSES, 256)
        counts[strip, 2] = np.bincount(place, distance * distance, size).reshape(_CLASSES, 256)

        place = (kind * (PLANES + 1) + _USABLE_PLANES[middle]) << PLANES
        height, width = rows.shape
        for down in (0, 1, 2):
            for right in (0, 1, 2):
                if down == right == 1:
                    continue
                near = rows[down : height - 2 + down, right : width - 2 + right]
                differ = (middle ^ near) & ((1 << PLANES) - 1)
                found = np.bincount((place + differ).reshape(-1), minlength=pair_bins)
                pairs[strip] += found.reshape(pairs[0].shape) * (
                    2 if down == 1 or right == 1 else -1
                )
    return _Tables(counts, pairs)


def _plane_sums(tables: _Tables, plane: int) -> np.ndarray:
    """For each strip: sums of signed distance, weight, squared distance, agreement between
    neighbors, and squared weight."""
    step = 1 << plane
    usable = (_USABLE_PLANES > plane).astype(np.float64)
    signs = np.where(np.arange(256) & step, usable, -usable)
    same = np.where(np.arange(1 << PLANES) & step, -1.0, 1.0)
    # Whole numbers up to here, so these sums are exact on every computer.
    pixels = tables.values[:, 0] @ usable
    distance = tables.values[:, 1] @ signs
    squared = tables.values[:, 2] @ usable
    agreement = tables.pairs[:, :, plane + 1 :].sum(axis=2) @ same
    weight = 1 / (weight_constant(plane) + CLASS_VARIANCE)
    return np.stack(
        [
            (distance * weight).sum(axis=1) / (2 * step),
            (pixels * weight).sum(axis=1),
            (squared * weight**2).sum(axis=1) / (2 * step) ** 2,
            (agreement * weight).sum(axis=1) / 4,
            (pixels * weight**2).sum(axis=1),
        ]
    )


def _share(sums: np.ndarray) -> float | None:
    """The share of replaced bits, without the part that replaced neighbors add.

    With a share p replaced at random, the signed distance gives p + p(1 - p)A and neighbors agree
    by (1 - p)^2 A, where A is their agreement before. Removing A leaves a quadratic equation.
    This assumes that pixels are replaced independently. Placement in a regular pattern can replace
    neighbors together or never, and then the share is less exact in planes 2 and above.
    """
    signed, weight, _, agreement, squared_weight = sums
    if weight <= 0:
        return None
    found, agree = signed / weight, agreement / weight
    # Agreement that random bits would also show says nothing, and near a share of 1 it would be
    # magnified. Its variance for random bits is 4 / 4 + 4 / 16.
    if abs(agree) <= 2 * math.sqrt(1.25 * squared_weight) / weight:
        agree = 0.0
    half = (1 + agree + found) / 2
    return float(half - math.sqrt(max(half * half - found, 0.0)))


@dataclass(frozen=True)
class _Rows:
    """The run of strips that differs most from the rest of the image."""

    first: int
    last: int
    """Edges of the run, as positions in the list of edges."""
    strength: float


def _strongest(sums: np.ndarray, whole: np.ndarray) -> _Rows | None:
    """Compare every run of strips with the rest of the image."""
    total = np.concatenate((np.zeros((5, 1)), np.cumsum(sums, axis=1)), axis=1)
    first, last = np.triu_indices(total.shape[1], 1)
    signed, weight, squared = (total[:, last] - total[:, first])[:3]
    outside = whole[1] - weight
    usable = (weight > 0) & (outside > whole[1] * 0.02)
    if not usable.any():
        return None
    first, last = first[usable], last[usable]
    signed, weight, squared, outside = (a[usable] for a in (signed, weight, squared, outside))
    inside_share = signed / weight
    outside_share = (whole[0] - signed) / outside
    error = np.sqrt(squared / weight**2 + np.maximum(whole[2] - squared, 0) / outside**2)
    strength = np.where(
        error > 0, (inside_share - outside_share) / np.where(error > 0, error, 1), 0
    )
    # Rounded, so that equal runs give the same choice on every computer.
    best = int(strength.round(9).argmax())
    return _Rows(int(first[best]), int(last[best]), float(strength[best]))


def flat_tiles(values: np.ndarray) -> np.ndarray:
    """Tiles for each row of tiles and each set of planes 0 to 5 whose bits differ within the tile.
    The set is a number with one bit for each plane, and 0 stands for tiles with a single value.
    Tiles that differ in higher planes are left out."""
    rows, columns = (size // TILE for size in values.shape)
    lines = values[: rows * TILE, : columns * TILE].reshape(rows, TILE, columns * TILE)
    either = np.bitwise_or.reduce(lines, axis=1).reshape(rows, columns, TILE)
    both = np.bitwise_and.reduce(lines, axis=1).reshape(rows, columns, TILE)
    differ = np.bitwise_or.reduce(either, axis=2) ^ np.bitwise_and.reduce(both, axis=2)
    place = np.arange(rows)[:, None] * _SETS + differ
    return np.bincount(place[differ < _SETS], minlength=rows * _SETS).reshape(rows, _SETS)


def _changed(tiles: np.ndarray, plane: int, others: int) -> np.ndarray:
    """For each row, tiles with one value, and tiles that differ in this plane and at most in the
    given other planes. Data that fills several planes changes them together."""
    sets = np.arange(_SETS)
    mine = (sets >> plane & 1 == 1) & (sets & ~(others | 1 << plane) == 0)
    return np.stack((tiles[:, 0], tiles[:, mine].sum(axis=1)), axis=1)


def _untouched(rows: np.ndarray, share: float) -> float:
    """Share of eight parts of these rows of tiles whose flat tiles lack the expected changes."""
    if not len(rows):
        return 0.0
    parts = np.unique(np.linspace(0, len(rows), 9).round().astype(int))
    total = np.concatenate((np.zeros((1, 2), np.int64), np.cumsum(rows, axis=0)))
    found = np.diff(total[parts], axis=0).tolist()
    return sum(contradicts(flat, changed, share, 8) for flat, changed in found) / len(found)


def contradicts(flat: int, changed: int, share: float, parts: int = 1) -> bool:
    """Whether far fewer flat tiles hold changes than this share of replaced bits causes.

    Half of the replaced bits differ. Less than an eighth of the expected tiles must be changed,
    also when chance hid some. `parts` lowers the number of tiles that is needed.
    """
    tiles = flat + changed
    expected = 1 - (1 - min(1.0, max(0.0, share)) / 2) ** TILE**2
    limit = FLAT_SHARE * expected * tiles
    return tiles >= FLAT_TILES / parts and changed + 2 * math.sqrt(changed + 1) < limit


def _stretch(
    sums: np.ndarray,
    whole: np.ndarray,
    edges: np.ndarray,
    run: _Rows,
    rows: int,
) -> tuple[Stretch, float] | None:
    """Describe a run of strips.

    Also returns the share for the whole image, from both parts. Data stored in order fills one
    part and leaves the other alone, so the two need their own bias correction.
    """
    chosen = core = sums[:, run.first : run.last].sum(axis=1)
    # The first and last strip can be partly filled, which would lower the share inside.
    if run.last - run.first > 2:
        inner = sums[:, run.first + 1 : run.last - 1].sum(axis=1)
        core = inner if inner[1] > 0 else chosen
    inside, others = _share(core), _share(whole - chosen)
    if inside is None or others is None:
        return None
    top, bottom = int(edges[run.first]), int(edges[run.last])
    portion = (bottom - top) / (rows - 2)
    stretch = Stretch(
        # The first and last row of the image have no result of their own.
        start=(top + 1) / rows if top else 0.0,
        end=(bottom + 1) / rows if bottom < rows - 2 else 1.0,
        inside=inside,
        outside=others,
        strength=run.strength,
    )
    return stretch, inside * portion + others * (1 - portion)


def _finer(edges: np.ndarray, run: _Rows) -> np.ndarray:
    """The run and one strip on each side of it, each strip divided into parts."""
    around = edges[max(0, run.first - 1) : run.last + 2]
    steps = np.arange(len(around) * FINER - FINER + 1) / FINER
    return np.unique(np.interp(steps, np.arange(len(around)), around).round().astype(int))


def _with_tiles(values: np.ndarray, planes: list[WeightedPlane]) -> tuple[WeightedPlane, ...]:
    """Add what the flat tiles say about each plane."""
    tiles = flat_tiles(values)
    others = sum(
        1 << item.plane
        for item in planes
        if (item.estimate or 0) > FILLED or (item.stretch and item.stretch.inside > 0.5)
    )
    result = []
    for item in planes:
        rows = _changed(tiles, item.plane, others)
        flat, changed = rows.sum(axis=0).tolist()
        stretch = item.stretch
        if stretch:
            top, bottom = (int(edge * len(values)) // TILE for edge in (stretch.start, stretch.end))
            share = _untouched(rows[top : bottom + 1], stretch.inside)
            stretch = replace(stretch, untouched=share)
        result.append(replace(item, flat=flat, flat_changed=changed, stretch=stretch))
    return tuple(result)


def weighted(values: np.ndarray) -> Weighted:
    """Examine planes 0 to 5 of one channel."""
    rows, columns = values.shape
    if rows < 3 or columns < 3:
        empty = tuple(WeightedPlane(plane, None, None, (), None) for plane in range(PLANES))
        return Weighted(None, empty)
    edges = np.unique(np.linspace(0, rows - 2, BANDS + 1).round().astype(int))
    tables = _scan(values, edges)
    # Planes with the same suspicious rows share one scan.
    looks: dict[bytes, _Tables] = {}
    planes = []
    for plane in range(PLANES):
        sums = _plane_sums(tables, plane)
        whole = sums.sum(axis=1)
        estimate = _share(whole)
        if estimate is None:
            planes.append(WeightedPlane(plane, None, None, (), None))
            continue
        found = None
        if run := _strongest(sums, whole):
            found = _stretch(sums, whole, edges, run, rows)
            if (
                run.last - run.first <= LOOK_STRIPS
                and run.strength > LOOK_STRENGTH
                and found
                and found[0].inside - found[0].outside > LOOK_SHARE
            ):
                place = _finer(edges, run)
                key = place.tobytes()
                if key not in looks:
                    looks[key] = _scan(values, place)
                part = _plane_sums(looks[key], plane)
                run = _strongest(part, whole)
                finer = _stretch(part, whole, place, run, rows) if run else None
                # Rows without data can hide in the finer run too. The clearer of the two counts.
                if finer and finer[0].inside > found[0].inside:
                    found = finer
        planes.append(
            WeightedPlane(
                plane=plane,
                estimate=found[1] if found else estimate,
                error=math.sqrt(whole[2]) / float(whole[1]),
                bands=tuple(_share(sums[:, strip]) for strip in range(sums.shape[1])),
                stretch=found[0] if found else None,
            )
        )
    weight = 1 / (weight_constant(0) + CLASS_VARIANCE)
    pixels, _, squared = tables.values.sum(axis=(0, 3))
    residual = float((squared * weight).sum() / (pixels * weight).sum() / 16)
    return Weighted(residual, _with_tiles(values, planes))
