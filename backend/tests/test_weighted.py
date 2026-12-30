import math

import numpy as np
import pytest
from conftest import noise, photo

from stegomine.analysis import weighted as module
from stegomine.analysis.weighted import (
    BANDS,
    CLASS_VARIANCE,
    PLANES,
    _share,
    contradicts,
    weight_constant,
    weighted,
)
from stegomine.stego.lsb import Placement, write


def pixel_weight(variance, plane):
    """Weights come in steps: three classes for each doubling of variance + 5."""
    number = math.floor(3 * math.log2((variance + 5) / 5) + 1e-9)
    middle = 5 * 2 ** ((number + 0.5) / 3) - 5
    assert middle == pytest.approx(CLASS_VARIANCE[number])
    return 1 / ({0: 5, 1: 5, 2: 12, 3: 48, 4: 192, 5: 768}[plane] + middle)


def direct(values, plane):
    """The published formulas, one pixel at a time, for each row."""
    values = values.astype(float)
    bits = np.where(values.astype(int) >> plane & 1, 1, -1)
    rows = np.zeros((values.shape[0] - 2, 5))
    energy = everything = 0.0
    step = 2**plane

    def predict(grid, y, x):
        sides = grid[y - 1, x] + grid[y + 1, x] + grid[y, x - 1] + grid[y, x + 1]
        corners = grid[y - 1, x - 1] + grid[y - 1, x + 1] + grid[y + 1, x - 1] + grid[y + 1, x + 1]
        return sides / 2 - corners / 4

    for y in range(1, values.shape[0] - 1):
        for x in range(1, values.shape[1] - 1):
            variance = np.delete(values[y - 1 : y + 2, x - 1 : x + 2].reshape(-1), 4).var()
            distance = values[y, x] - predict(values, y, x)
            energy += pixel_weight(variance, 0) * distance**2
            everything += pixel_weight(variance, 0)
            if not 2 * step <= values[y, x] < 256 - 2 * step:
                continue
            weight = pixel_weight(variance, plane)
            rows[y - 1] += (
                weight * distance * bits[y, x] * 2 / step,
                weight,
                (weight * distance * 2 / step) ** 2,
                weight * bits[y, x] * predict(bits, y, x),
                weight**2,
            )
    return rows, energy / everything


def direct_share(sums):
    signed, weight, _, agreement, squared_weight = sums
    found, agree = signed / weight, agreement / weight
    if abs(agree) <= 2 * math.sqrt(1.25 * squared_weight) / weight:
        return min(found, 1)
    roots = np.roots([1, -(1 + agree + found), found])
    return min(roots.real)


def replaced(values, plane, share, *, start=0, seed=None):
    """Overwrite part of a plane with random bits, using the application's own writer."""
    samples = values.reshape(-1).copy()
    data = np.random.default_rng(9).bytes(int(samples.size * share) // 8)
    write(samples, data, (plane,), Placement(start, samples.size - start, seed))
    return samples.reshape(values.shape)


@pytest.mark.parametrize("plane", range(PLANES))
@pytest.mark.parametrize("share", [0, 0.4])
def test_figures_match_a_direct_calculation(plane, share):
    # One strip for each row, so that a run of strips can be compared too.
    values = replaced(photo(90, BANDS + 2)[:, :, 0], plane, share, seed=b"12345678")
    rows, energy = direct(values, plane)
    result = weighted(values)
    found = result.planes[plane]
    whole = rows.sum(axis=0)
    assert found.plane == plane
    assert found.error == pytest.approx(math.sqrt(whole[2]) / whole[1], abs=1e-9)
    assert result.residual == pytest.approx(energy, abs=1e-9)
    assert found.bands == pytest.approx([direct_share(row) for row in rows], abs=1e-9)

    best = None
    for first in range(BANDS):
        for last in range(first + 1, BANDS + 1):
            inside = rows[first:last].sum(axis=0)
            outside = whole - inside
            if not outside[1] > whole[1] * 0.02:
                continue
            difference = inside[0] / inside[1] - outside[0] / outside[1]
            error = math.sqrt(inside[2] / inside[1] ** 2 + outside[2] / outside[1] ** 2)
            if best is None or difference / error > best[0]:
                best = difference / error, first, last, inside, outside
    strength, first, last, inside, outside = best
    assert found.stretch.strength == pytest.approx(strength, abs=1e-9)
    core = rows[first + 1 : last - 1].sum(axis=0) if last - first > 2 else inside
    assert found.stretch.inside == pytest.approx(direct_share(core), abs=1e-9)
    assert found.stretch.outside == pytest.approx(direct_share(outside), abs=1e-9)
    portion = (last - first) / BANDS
    estimate = direct_share(core) * portion + direct_share(outside) * (1 - portion)
    assert found.estimate == pytest.approx(estimate, abs=1e-9)


@pytest.mark.parametrize("agreement", [-0.3, 0.05, 0.6])
@pytest.mark.parametrize("share", [0, 0.1, 0.5, 0.9])
def test_the_bias_correction_reverses_the_effect_of_replaced_neighbors(agreement, share):
    found = share + share * (1 - share) * agreement
    sums = np.array([found, 1, 0, (1 - share) ** 2 * agreement, 0])
    assert _share(sums) == pytest.approx(share, abs=1e-9)


@pytest.mark.parametrize("plane", range(PLANES))
def test_weight_constant(plane):
    assert weight_constant(plane) == [5, 5, 12, 48, 192, 768][plane]


@pytest.mark.parametrize("plane", range(PLANES))
@pytest.mark.parametrize("share", [0.1, 0.25, 0.5, 1])
def test_estimate_follows_independently_replaced_bits(plane, share):
    values = photo(640, 480)[:, :, 0]
    chance = np.random.default_rng(4)
    data = chance.integers(0, 2, values.shape, np.uint8) << plane
    cleared = values & np.uint8(255 - (1 << plane))
    changed = np.where(chance.random(values.shape) < share, cleared | data, values)
    assert abs(weighted(values).planes[plane].estimate) < 0.03
    assert weighted(changed).planes[plane].estimate == pytest.approx(share, abs=0.04)


@pytest.mark.parametrize("plane", range(PLANES))
def test_estimate_rises_with_the_scattered_placement_of_the_application(plane):
    # Its regular pattern makes the bias correction less exact, see _share.
    values = photo(640, 480)[:, :, 0]
    shares = [0, 0.1, 0.25, 0.5, 1]
    found = [
        weighted(replaced(values, plane, share, seed=b"12345678")).planes[plane].estimate
        for share in shares
    ]
    assert found == sorted(found)
    # Accuracy is promised for planes 0 to 4. Few pixels can be used in plane 5.
    exact = plane < 5
    assert found[1] == pytest.approx(0.1, abs=0.05 if exact else 0.06)
    assert found[-1] == pytest.approx(1, abs=0.04 if exact else 0.1)


@pytest.mark.parametrize("plane", range(PLANES))
def test_other_planes_are_not_blamed(plane):
    values = photo(640, 480)[:, :, 0]
    changed = weighted(replaced(values, plane, 0.25, seed=b"12345678")).planes
    for other in changed:
        if other.plane != plane:
            assert abs(other.estimate) < 0.05


@pytest.mark.parametrize("plane", [0, 2, 4])
@pytest.mark.parametrize(("first", "share"), [(0.0, 0.2), (0.4, 0.3)])
def test_rows_that_hold_data_are_found(plane, first, share):
    values = photo(320, 480)[:, :, 0]
    start = int(values.size * first)
    found = weighted(replaced(values, plane, share, start=start)).planes[plane]
    assert found.stretch.start == pytest.approx(first, abs=0.03)
    assert found.stretch.end == pytest.approx(first + share, abs=0.03)
    assert found.stretch.inside == pytest.approx(1, abs=0.1)
    assert abs(found.stretch.outside) < 0.05
    assert found.stretch.strength > 10
    assert len(found.bands) == BANDS
    middle = found.bands[int((first + share / 2) * BANDS)]
    assert middle == pytest.approx(1, abs=0.3)


@pytest.mark.parametrize("shape", [(1, 1), (2, 9), (9, 2), (3, 3), (4, 3), (3, 500), (66, 5)])
def test_tiny_images(shape):
    result = weighted(np.full(shape, 90, np.uint8))
    assert len(result.planes) == PLANES
    for item in result.planes:
        if min(shape) < 3:
            assert (item.estimate, item.error, item.stretch, item.bands) == (None, None, None, ())
        else:
            assert (item.estimate, item.error) == (0, 0)
            assert len(item.bands) <= shape[0] - 2


@pytest.mark.parametrize("value", [0, 1, 254, 255])
def test_black_and_white_give_no_estimate(value):
    result = weighted(np.full((30, 30), value, np.uint8))
    assert result.residual == 0
    assert all(item.estimate is None and item.stretch is None for item in result.planes)


def test_every_figure_is_finite():
    for values in (noise(33, 200)[:, :, 0], photo(90, 70)[:, :, 1], np.eye(80, dtype=np.uint8)):
        result = weighted(values)
        for item in result.planes:
            figures = [item.estimate, item.error, *item.bands]
            if item.stretch:
                figures += [item.stretch.inside, item.stretch.outside, item.stretch.strength]
                assert 0 <= item.stretch.start < item.stretch.end <= 1
            assert all(math.isfinite(value) for value in figures if value is not None)


def test_the_image_is_not_changed():
    values = photo(60, 50)[:, :, 0].copy()
    values.setflags(write=False)
    weighted(values)


@pytest.mark.parametrize("plane", [0, 2, 4])
@pytest.mark.parametrize("start", [0, 0.6])
def test_data_that_fills_a_part_of_a_strip_is_measured_in_finer_steps(plane, start):
    values = photo(1280, 1280)[:, :, 0]
    first = int(values.size * start)
    # One strip has 20 rows, and the data fills about 10.
    changed = replaced(values, plane, 0.008, start=first)
    found = weighted(changed).planes[plane].stretch
    assert found.inside > 0.7 and found.outside < 0.1
    assert found.start == pytest.approx(start, abs=0.008)
    assert found.end == pytest.approx(start + 0.008, abs=0.008)


def test_ordinary_rows_are_scanned_once(monkeypatch):
    scans = []
    scan = module._scan
    monkeypatch.setattr(module, "_scan", lambda *a: scans.append(1) or scan(*a))
    values = photo(640, 480)[:, :, 0]
    weighted(values)
    assert len(scans) == 1
    weighted(replaced(values, 0, 0.01))
    assert len(scans) == 3


@pytest.mark.parametrize("plane", [0, 1, 5])
def test_flat_tiles_are_counted_with_their_changes(plane):
    y, x = np.mgrid[0:70, 0:90]
    values = np.where((x // 15 + y // 14) % 2, 90, 130).astype(np.uint8)
    values = replaced(values, plane, 0.05, seed=b"12345678")
    flat = changed = 0
    for row in range(0, 68, 4):
        for column in range(0, 88, 4):
            tile = set(values[row : row + 4, column : column + 4].reshape(-1).tolist())
            flat += len(tile) == 1
            changed += len(tile) == 2 and min(tile) ^ max(tile) == 1 << plane
    found = weighted(values).planes
    assert (found[plane].flat, found[plane].flat_changed) == (flat, changed)
    assert changed > 10
    assert [item.flat_changed for item in found if item.plane != plane] == [0] * (PLANES - 1)


@pytest.mark.parametrize(
    "flat, changed, share, parts, expected",
    [
        (39, 0, 0.9, 1, False),
        (40, 0, 0.9, 1, True),
        (17, 0, 0.9, 8, True),
        (4, 0, 0.9, 8, False),
        # With 10% of the bits replaced, 56% of the tiles change, and an eighth of that is 70.
        (950, 50, 0.1, 1, True),
        (935, 65, 0.1, 1, False),
        (440, 560, 0.1, 1, False),
    ],
)
def test_flat_tiles_need_enough_evidence(flat, changed, share, parts, expected):
    assert contradicts(flat, changed, share, parts) == expected


@pytest.mark.parametrize("share", [0.03, 0.1, 0.25, 0.5, 1])
@pytest.mark.parametrize("planes", [(0,), (3,), (0, 1, 2)])
@pytest.mark.parametrize("seed", [b"12345678", b"abcdefgh", b"stegomin"])
def test_scattered_data_always_shows_in_flat_tiles(share, planes, seed):
    """The application scatters data in a regular pattern, which must not hide the changes."""
    y, x = np.mgrid[0:480, 0:640]
    pixels = np.where((x // 40 + y // 30) % 2, 100, 141).astype(np.uint8)
    pixels = np.dstack([pixels] * 3)
    samples = pixels.reshape(-1)
    size = int(samples.size * share)
    data = np.random.default_rng(9).bytes(size * len(planes) // 8)
    write(samples, data, planes, Placement(0, samples.size, seed))
    found = weighted(pixels[:, :, 1]).planes
    for plane in planes:
        # One color alone can hide the data from the estimate, and then nothing is reported.
        if found[plane].estimate > 0.03:
            assert not contradicts(found[plane].flat, found[plane].flat_changed, share)
        # A plane without data next to them is contradicted when its estimate is as high.
    if share < 0.5:
        assert contradicts(found[5].flat, found[5].flat_changed, 0.5)


@pytest.mark.parametrize("height", [3, 4, 5, 22, 67, 130])
@pytest.mark.parametrize("width", [3, 5, 40])
def test_rows_below_the_last_whole_tile_are_allowed(height, width):
    values = np.full((height, width), 90, np.uint8)
    values[-3:] = np.random.default_rng(1).integers(80, 100, (3, width))
    assert len(weighted(values).planes) == PLANES
