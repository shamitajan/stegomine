import io

import numpy as np
import pytest
from conftest import noise
from PIL import Image

from stegomine.core import views
from stegomine.errors import StegomineError


def decode(data):
    return np.asarray(Image.open(io.BytesIO(data)))


def test_png_round_trip_keeps_channel_order():
    pixels = noise()
    assert np.array_equal(decode(views.to_png(pixels)), pixels)
    assert np.array_equal(decode(views.to_png(pixels[:, :, 0])), pixels[:, :, 0])


@pytest.mark.parametrize("plane", range(8))
def test_planes(plane):
    pixels = noise()
    expected = (pixels >> plane & 1) * 255
    assert np.array_equal(views.layer(pixels, "RGB", plane), expected)
    for index, name in enumerate("RGB"):
        assert np.array_equal(views.layer(pixels, name, plane), expected[:, :, index])


def test_channel_without_plane():
    pixels = noise()
    assert np.array_equal(views.layer(pixels, "G", None), pixels[:, :, 1])


@pytest.mark.parametrize(("channel", "plane"), [("X", 0), ("rgb", None), ("RGB", 8), ("R", -1)])
def test_bad_layers(channel, plane):
    with pytest.raises(StegomineError):
        views.layer(noise(), channel, plane)


def test_difference_views():
    first = np.full((4, 5, 3), 100, dtype=np.uint8)
    second = first.copy()
    second[1, 2] = [101, 100, 97]
    marked = views.changed_pixels(first, second)
    assert np.array_equal(marked[1, 2], views.HIGHLIGHT)
    assert (np.delete(marked.reshape(-1, 3), 7, axis=0) == 25).all()

    factor = views.amplification(3)
    amplified = views.amplified_difference(first, second, factor)
    assert factor == 85
    assert amplified[1, 2].tolist() == [85, 0, 255]
    assert np.count_nonzero(amplified) == 2
    assert views.amplification(0) == 1
