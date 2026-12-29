import math

import numpy as np
import pytest
from conftest import noise, photo

from stegomine.errors import StegomineError
from stegomine.forensics.compare import Region, compare


def test_identical():
    result = compare(noise(), noise())
    assert result.identical
    assert result.mse == 0
    assert result.psnr is None
    assert result.changed_pixels == 0


def test_hand_calculated_values():
    first = np.zeros((2, 2, 3), dtype=np.uint8)
    second = first.copy()
    second[0, 0] = [3, 4, 0]
    second[1, 1] = [0, 0, 5]
    result = compare(first, second)
    assert result.mse == pytest.approx(50 / 12)
    assert result.psnr == pytest.approx(10 * math.log10(65025 / (50 / 12)))
    assert (result.changed_pixels, result.changed_samples, result.max_difference) == (2, 3, 5)


def test_extremes_do_not_overflow():
    result = compare(np.zeros((600, 9, 3), np.uint8), np.full((600, 9, 3), 255, np.uint8))
    assert result.mse == 65025
    assert result.psnr == 0


def test_matches_float_calculation():
    first, second = noise(300, 700, seed=1), noise(300, 700, seed=2)
    expected = ((first.astype(float) - second) ** 2).mean()
    assert compare(first, second).mse == pytest.approx(expected)


def test_size_mismatch():
    with pytest.raises(StegomineError) as error:
        compare(noise(4, 4), noise(4, 5))
    assert error.value.code == "size_mismatch"


def test_changed_bits_and_region():
    first = np.zeros((300, 20, 3), dtype=np.uint8)
    second = first.copy()
    second[10, 4] = [1, 0, 0b1000_0010]
    second[290, 7] = [1, 0, 0]
    result = compare(first, second)
    assert result.changed_bits["R"] == (2, 0, 0, 0, 0, 0, 0, 0)
    assert result.changed_bits["G"] == (0,) * 8
    assert result.changed_bits["B"] == (0, 1, 0, 0, 0, 0, 0, 1)
    assert result.changed_region == Region(left=4, top=10, width=4, height=281)
    assert compare(first, first).changed_region is None


def reference_ssim(first, second):
    """The published definition, calculated window by window."""
    offsets = np.arange(11) - 5
    line = np.exp(-(offsets**2) / (2 * 1.5**2))
    weights = np.outer(line, line) / line.sum() ** 2
    c1, c2 = 2.55**2, 7.65**2
    scores = []
    for channel in range(3):
        for y in range(first.shape[0] - 10):
            for x in range(first.shape[1] - 10):
                a = first[y : y + 11, x : x + 11, channel].astype(float)
                b = second[y : y + 11, x : x + 11, channel].astype(float)
                ma, mb = (weights * a).sum(), (weights * b).sum()
                va, vb = (weights * (a - ma) ** 2).sum(), (weights * (b - mb) ** 2).sum()
                cov = (weights * (a - ma) * (b - mb)).sum()
                scores.append(
                    ((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma**2 + mb**2 + c1) * (va + vb + c2))
                )
    return np.mean(scores)


def test_ssim_matches_the_published_definition(monkeypatch):
    first = photo(40, 30)
    second = np.clip(first.astype(int) + noise(40, 30) % 9 - 4, 0, 255).astype(np.uint8)
    expected = reference_ssim(first, second)
    assert compare(first, second).ssim == pytest.approx(expected, abs=1e-5)
    # Small blocks must give the same answer as one large block.
    monkeypatch.setattr("stegomine.forensics.compare._ROWS", 7)
    assert compare(first, second).ssim == pytest.approx(expected, abs=1e-5)


def test_ssim_limits():
    assert compare(photo(), photo()).ssim == 1
    assert compare(noise(10, 40), noise(10, 40, seed=8)).ssim is None


def test_quality_by_channel():
    first = np.zeros((20, 20, 3), dtype=np.uint8)
    second = first.copy()
    second[0, 0] = [3, 4, 0]
    second[1, 1] = [0, 3, 0]
    channels = compare(first, second).channels
    assert [channels[name].mse for name in "RGB"] == [9 / 400, 25 / 400, 0]
    assert channels["G"].psnr == pytest.approx(10 * math.log10(65025 / (25 / 400)))
    assert channels["B"].psnr is None
    assert channels["B"].ssim == 1


def test_channels_agree_with_the_overall_figures():
    first = photo(320, 600)
    second = first ^ (noise(320, 600) & np.uint8([1, 3, 7]))
    result = compare(first, second)
    values = result.channels.values()
    assert result.mse == pytest.approx(sum(item.mse for item in values) / 3)
    assert result.ssim == pytest.approx(sum(item.ssim for item in values) / 3, abs=1e-6)
    assert result.channels["R"].ssim > result.channels["G"].ssim > result.channels["B"].ssim


def test_channel_quality_limits():
    same = compare(photo(), photo()).channels["R"]
    assert (same.mse, same.psnr, same.ssim) == (0, None, 1)
    assert compare(noise(10, 40), noise(10, 40, seed=8)).channels["R"].ssim is None
