import math

import numpy as np
import pytest
from conftest import noise, photo

from stegomine.analysis import statistics
from stegomine.analysis.statistics import (
    chi_square_p,
    entropy,
    measure,
    measure_channel,
    neighbor_pairs,
    pair_estimate,
    sample_pair_estimate,
)
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import EmbedSettings, embed


def solid(value, width=16, height=8):
    return np.full((height, width, 3), value, dtype=np.uint8)


def test_entropy_of_known_distributions():
    assert entropy(np.array([10, 0, 0])) == 0
    assert entropy(np.array([5, 5])) == 1
    assert entropy(np.full(256, 3)) == 8
    assert entropy(np.array([1, 3])) == pytest.approx(2 - 0.75 * math.log2(3))
    assert entropy(np.zeros(4)) == 0


def test_hand_calculated_channel():
    rgb = np.zeros((2, 8, 3), dtype=np.uint8)
    rgb[0, :, 1] = [0, 1, 2, 3, 0, 1, 2, 3]
    red, green, blue = measure(rgb)
    assert [red.channel, green.channel, blue.channel] == ["R", "G", "B"]
    assert green.histogram[:4] == (10, 2, 2, 2)
    assert sum(green.histogram) == 16
    assert (green.minimum, green.maximum, green.distinct_values) == (0, 3, 4)
    assert green.mean == pytest.approx(12 / 16)
    assert green.deviation == pytest.approx(math.sqrt(28 / 16 - 0.75**2))
    lowest, second = green.planes[0], green.planes[1]
    # The first row is 0 1 0 1 0 1 0 1 in bit 0 and 0 0 1 1 0 0 1 1 in bit 1.
    assert (lowest.ones, second.ones) == (4 / 16, 4 / 16)
    assert lowest.transitions == pytest.approx(7 / 14)
    assert second.transitions == pytest.approx(3 / 14)
    assert lowest.entropy == 1  # One packed byte is 0x55 and the other is 0x00.
    assert (red.entropy, red.planes[0].transitions) == (0, 0)


def test_statistics_match_numpy():
    pixels = photo()
    for index, channel in enumerate(measure(pixels)):
        values = pixels[:, :, index]
        assert channel.histogram == tuple(np.bincount(values.ravel(), minlength=256))
        assert channel.mean == pytest.approx(values.mean())
        assert channel.deviation == pytest.approx(values.std())
        for plane in channel.planes:
            bits = values >> plane.plane & 1
            assert plane.ones == pytest.approx(bits.mean())
            assert plane.transitions == pytest.approx((np.diff(bits.astype(int)) != 0).mean())


def test_tall_images_are_measured_across_block_edges():
    pixels = noise(8, 700)
    channel = measure(pixels)[0]
    bits = pixels[:, :, 0] & 1
    assert channel.planes[0].ones == pytest.approx(bits.mean())
    assert channel.planes[0].entropy == pytest.approx(
        entropy(np.bincount(np.packbits(bits, axis=1).ravel(), minlength=256))
    )


def test_chi_square_formula():
    histogram = np.zeros(256)
    histogram[:40] = np.tile([60, 40], 20)
    # Each pair adds (60 - 50)^2 / 50 = 2, so the statistic is 40 with 19 degrees of freedom.
    assert chi_square_p(histogram) == pytest.approx(0.003272, abs=1e-6)
    histogram[:40] = 50
    assert chi_square_p(histogram) == 1


def test_chi_square_needs_enough_groups():
    histogram = np.zeros(256)
    histogram[:30] = 50
    assert chi_square_p(histogram) is None
    histogram[:] = 1
    assert chi_square_p(histogram) is None


def test_chi_square_follows_sequential_embedding():
    # Raising contrast leaves uneven value pairs, as in most processed photographs.
    clean = np.round((photo().astype(float) - 128) * 1.3 + 128).clip(0, 255).astype(np.uint8)
    before = measure(clean)[0].chi_square
    assert all(point.p_value < 0.01 for point in before if point.p_value is not None)

    half = 320 * 240 * 3 // 8 // 2
    secret = np.random.default_rng(1).bytes(half)
    stego = embed(clean, Payload(PayloadType.FILE, secret, "a"), EmbedSettings("RGB", 1))
    curve = {p.portion: p.p_value for p in measure(stego)[0].chi_square}
    assert curve[0.4] > 0.95
    assert curve[1.0] < 0.05


def test_chi_square_has_no_result_for_small_samples():
    assert all(point.p_value is None for point in measure(noise(64, 64))[0].chi_square)


@pytest.mark.parametrize("share", [0.1, 0.25, 0.5])
def test_sample_pairs_estimate_scattered_replacement(share):
    clean = photo(640, 480)
    assert abs(sample_pair_estimate(clean[:, :, 0])) < 0.05
    random = np.random.default_rng(5)
    replaced = random.random(clean.shape[:2]) < share
    bits = random.integers(0, 2, clean.shape[:2], dtype=np.uint8)
    stego = np.where(replaced, clean[:, :, 0] & 0xFE | bits, clean[:, :, 0])
    assert sample_pair_estimate(stego) == pytest.approx(share, abs=0.06)


@pytest.mark.parametrize("shape", [(1, 1), (1, 9), (9, 1), (3, 7)])
def test_tiny_images(shape):
    for channel in measure(np.zeros((*shape, 3), dtype=np.uint8)):
        assert channel.sample_pair_estimate is None or channel.sample_pair_estimate == 0
        assert len(channel.chi_square) == len(statistics.PREFIXES)
        assert (channel.planes[0].transitions is None) == (shape[1] == 1)


def test_solid_images():
    channel = measure(solid(255))[0]
    assert (channel.entropy, channel.deviation, channel.distinct_values) == (0, 0, 1)
    assert all(plane.ones == 1 for plane in channel.planes)


def direct_pair_estimate(values, plane):
    """The published rules applied pair by pair, without the table of pairs."""
    values = values.astype(int) >> plane
    pairs = [(values[:, :-1], values[:, 1:]), (values[:-1], values[1:])]
    u = np.concatenate([a.reshape(-1) for a, _ in pairs])
    v = np.concatenate([b.reshape(-1) for _, b in pairs])
    x = np.sum(((v % 2 == 0) & (u < v)) | ((v % 2 == 1) & (u > v)))
    y = np.sum(((v % 2 == 0) & (u > v)) | ((v % 2 == 1) & (u < v)))
    a = (np.sum((u // 2 == v // 2) & (u != v)) + np.sum(u == v)) / 2
    roots = np.roots([a, 2 * x - u.size, y - x])
    return min(roots.real, key=abs) if np.isreal(roots).all() else None


@pytest.mark.parametrize("plane", range(8))
def test_pair_estimates_match_a_direct_calculation(plane):
    # Taller than one block of rows, so that pairs across a block edge are included.
    values = photo(90, 600)[:, :, 0]
    expected = direct_pair_estimate(values, plane)
    found = pair_estimate(neighbor_pairs(values), plane)
    if expected is None or abs(expected) > 1:
        assert found is None
    else:
        assert found == pytest.approx(expected, abs=1e-9)


@pytest.mark.parametrize("plane", range(4))
@pytest.mark.parametrize("share", [0.2, 0.5])
def test_plane_estimates_find_replaced_bits_only_in_their_plane(plane, share):
    scene = photo(800, 600)[:, :, 0]
    random = np.random.default_rng(5)
    chosen = random.random(scene.shape) < share
    bits = random.integers(0, 2, scene.shape, dtype=np.uint8) << plane
    changed = np.where(chosen, scene & ~np.uint8(1 << plane) | bits, scene)
    before = measure_channel("R", scene).plane_pair_estimates
    after = measure_channel("R", changed).plane_pair_estimates
    assert after[plane] - before[plane] == pytest.approx(share, abs=0.12)
    for higher in range(plane + 1, 8):
        assert after[higher] == before[higher]


@pytest.mark.parametrize("pixels", [photo(200, 150), noise(97, 61), np.zeros((40, 2, 3), np.uint8)])
def test_threads_do_not_change_any_figure(monkeypatch, pixels):
    monkeypatch.setattr(statistics, "PARALLEL_PIXELS", 10**9)
    alone = measure(pixels)
    monkeypatch.setattr(statistics, "PARALLEL_PIXELS", 0)
    assert measure(pixels) == alone
    assert [item.channel for item in alone] == ["R", "G", "B"]


def test_a_failure_in_a_thread_is_not_hidden(monkeypatch):
    def fail(*_):
        raise MemoryError

    monkeypatch.setattr(statistics, "PARALLEL_PIXELS", 0)
    monkeypatch.setattr(statistics, "weighted", fail)
    with pytest.raises(MemoryError):
        measure(noise())


def test_values_are_counted_in_steps():
    values = noise(3, 1000)[:, :, 0]
    assert np.array_equal(
        statistics.count_values(values), np.bincount(values.reshape(-1), minlength=256)
    )
