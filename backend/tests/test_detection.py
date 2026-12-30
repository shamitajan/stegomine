"""Fixed images that must keep their result. The real rates come from tools/benchmark."""

import numpy as np
import pytest
from conftest import photo

from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.statistics import measure
from tools.benchmark.cases import Case, generated, hide

PATTERNS = {
    name: rgb
    for name, rgb in generated().items()
    if name.startswith(("flat", "gradient", "checks"))
}
SIZE = 480, 360
KEYS = [f"{number:x}" * 16 for number in (1, 2, 3)]


def levels(rgb):
    return {item.id: item for item in statistical_findings(measure(rgb), check_colors(rgb))}


@pytest.fixture(scope="module", params=range(3))
def scene(request):
    return photo(*SIZE, seed=request.param), KEYS[request.param]


def test_unchanged_scenes_raise_no_alarm(scene):
    assert "anomaly" not in {item.level for item in levels(scene[0]).values()}


@pytest.mark.parametrize("plane", range(5))
def test_scattered_data_is_found_in_its_plane(scene, plane):
    found = levels(hide(scene[0], Case("RGB", (plane,), "scattered", 0.10), scene[1]))
    assert found["replaced_bits"].level == "anomaly"
    assert [place.plane for place in found["replaced_bits"].places] == [plane]
    assert found["data_in_order"].level == "ordinary"


@pytest.mark.parametrize("plane", range(5))
def test_data_in_order_is_found_with_its_end(scene, plane):
    found = levels(hide(scene[0], Case("RGB", (plane,), "in order", 0.25), scene[1]))
    (place,) = found["data_in_order"].places
    assert (place.plane, place.channels) == (plane, ("R", "G", "B"))
    assert place.start < 0.05
    assert abs(place.end - 0.25) < 0.05


@pytest.mark.parametrize("plane", [0, 2, 4])
def test_one_percent_in_order_is_found(plane):
    changed = hide(photo(1000, 1000), Case("RGB", (plane,), "in order", 0.01), KEYS[0])
    (place,) = levels(changed)["data_in_order"].places
    assert (place.plane, place.start) == (plane, 0)
    assert place.end < 0.025


@pytest.mark.parametrize("channel", "RGB")
def test_one_channel_is_named(scene, channel):
    found = levels(hide(scene[0], Case(channel, (1,), "scattered", 0.25), scene[1]))
    (place,) = found["replaced_bits"].places
    assert (place.plane, place.channels) == (1, (channel,))


@pytest.mark.parametrize("name", list(PATTERNS))
def test_flat_images_ramps_and_patterns_raise_no_alarm(name):
    assert "anomaly" not in {item.level for item in levels(PATTERNS[name]).values()}


def test_gray_images_are_measured_like_any_other():
    gray = np.repeat(photo(*SIZE)[:, :, :1], 3, axis=2)
    assert levels(gray)["replaced_bits"].level == "ordinary"
    found = levels(hide(gray, Case("RGB", (2,), "scattered", 0.25), KEYS[0]))
    assert [place.plane for place in found["replaced_bits"].places] == [2]
