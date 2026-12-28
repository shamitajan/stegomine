import math

import numpy as np
import pytest
from conftest import noise

from stegomine.errors import StegomineError
from stegomine.forensics.compare import compare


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
