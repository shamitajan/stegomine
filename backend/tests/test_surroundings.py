"""The checks that compare an alarm with the picture itself."""

from dataclasses import replace

import numpy as np
import pytest
from conftest import photo, png_bytes

from stegomine.analysis import findings as rules
from stegomine.analysis import surroundings
from stegomine.analysis.analyze import analyze
from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import Finding, Place, statistical_findings
from stegomine.analysis.statistics import measure
from stegomine.analysis.surroundings import MOST_PIXELS, Picture, Spot, _blocks, least_difference
from stegomine.core.image import load_png


@pytest.fixture(autouse=True)
def every_check(monkeypatch):
    """The comparison of surroundings is switched off in the application, and still tested."""
    monkeypatch.setattr(surroundings, "COMPARE_SURROUNDINGS", True)


BAYER = np.array([[0]])
for _ in range(3):
    BAYER = np.block([[4 * BAYER, 4 * BAYER + 2], [4 * BAYER + 3, 4 * BAYER + 1]])


def filled(pixels, bits=5):
    """As a program stores 16-bit color: the low bits are a copy of the high ones."""
    high = pixels >> (8 - bits)
    return (high << (8 - bits) | high >> (2 * bits - 8)).astype(np.uint8)


def dithered(pixels, levels=32):
    """Ordered dithering with an 8 by 8 pattern."""
    height, width, _ = pixels.shape
    pattern = np.tile(BAYER, (height // 8 + 1, width // 8 + 1))[:height, :width, None]
    steps = pixels.astype(float) * (levels - 1) / 255 + (pattern + 0.5) / 64
    value = np.minimum(steps.astype(np.uint8), levels - 1)
    return (value << 3 | value >> 2).astype(np.uint8)


def scenery(height=400, width=480):
    """Smooth, with enough colors."""
    rows, columns = np.mgrid[:height, :width]
    parts = [
        120 + 70 * np.sin(rows / (31 + 9 * n)) + 50 * np.cos(columns / (47 - 8 * n))
        for n in range(3)
    ]
    return np.stack(parts, 2).astype(np.uint8)


def randomize(pixels, plane, share=1.0, rows=None, channels=(0, 1, 2), seed=5):
    """Replace this share of the bits of a plane by random ones."""
    generator, result = np.random.default_rng(seed), pixels.copy()
    start, end = rows or (0, len(pixels))
    part = result[start:end][:, :, list(channels)]
    chosen = generator.random(part.shape) < share
    bits = generator.integers(0, 2, part.shape, np.uint8) << plane
    result[start:end][:, :, list(channels)] = np.where(
        chosen, part & np.uint8(255 - (1 << plane)) | bits, part
    )
    return result


def reason(pixels, plane, share=0.5, rows=None, channel=0):
    spot = Spot(plane, channel, share, rows)
    return Picture(pixels, [spot]).reason(spot)


def test_random_bits_differ_as_often_as_their_share_demands():
    assert least_difference(1) == 0.5
    assert least_difference(0) == 0
    assert least_difference(0.5) == pytest.approx(0.375)


@pytest.mark.parametrize("plane", [0, 1, 2])
def test_bits_copied_from_higher_ones_hold_no_data(plane):
    assert reason(filled(photo()), plane) == "filled"


@pytest.mark.parametrize("share", [0.001, 0.02, 0.5, 1])
def test_data_in_a_filled_plane_is_kept(share):
    """A wrong, high estimate must not matter there: the first version of the rule lost these."""
    assert reason(randomize(filled(scenery()), 0, share), 0, share=0.9) is None


def test_data_in_another_filled_plane_is_kept_too():
    changed = randomize(filled(scenery()), 0, 0.002)
    assert reason(changed, 1, share=0.9) == "filled"  # not one bit of plane 1 was changed
    assert reason(randomize(changed, 1, 0.002), 1, share=0.9) is None


@pytest.mark.parametrize("share", [0.1, 0.3, 1])
@pytest.mark.parametrize("plane", [0, 2, 4])
def test_random_bits_in_a_smooth_picture_are_kept(plane, share):
    assert reason(randomize(scenery(), plane, share), plane, share) is None


def test_an_untouched_smooth_picture_contradicts_an_alarm():
    assert reason(scenery(), 3, share=0.5) == "same"


def test_the_comparison_of_surroundings_is_switched_off(monkeypatch):
    monkeypatch.undo()
    assert not surroundings.COMPARE_SURROUNDINGS
    assert reason(scenery(), 3, share=0.5) is None
    assert reason(filled(scenery()), 0) == "filled"
    assert reason(dithered(photo(height=480, width=640)), 0) == "filled"


def test_rows_are_looked_at_alone():
    changed = randomize(scenery(), 0, rows=(100, 200))
    assert reason(changed, 0, 1, rows=(100, 200)) is None
    assert reason(changed, 3, 1, rows=(210, 390)) == "same"


def test_data_in_order_is_kept_in_a_filled_picture():
    changed = randomize(filled(scenery()), 0, rows=(100, 140))
    assert reason(changed, 0, 1, rows=(100, 140)) is None
    # An alarm in the wrong rows still shows that something changed the plane.
    assert reason(changed, 0, 1, rows=(200, 300)) is None
    assert reason(changed, 1, 1, rows=(200, 300)) == "filled"


def test_few_colors_are_not_compared():
    """Groups of pixels say little when nearly every pixel looks like its neighbors."""
    flat = np.full((100, 100, 3), 80, np.uint8)
    flat[50:] = 160
    changed = randomize(flat, 1, 0.01)
    assert reason(changed, 1, share=0.9) is None


def test_ordered_dithering_is_recognized_in_its_lowest_plane():
    pixels = dithered(photo(height=480, width=640))
    assert reason(pixels, 3) in ("dithering", "same")
    # A plane below the stored ones is a copy.
    assert reason(pixels, 0) == "filled"


def test_only_the_pattern_gives_the_reason_dithering():
    grain = randomize(filled(scenery()), 3)
    assert reason(grain, 3, share=1) is None


@pytest.mark.parametrize("shape", [(1, 1), (1, 500), (2, 2), (3, 3), (500, 1), (3, 200)])
def test_any_size_works(shape):
    pixels = np.random.default_rng(1).integers(0, 256, (*shape, 3), np.uint8)
    for plane in range(8):
        for rows in (None, (0, 1), (0, shape[0])):
            reason(pixels, plane, rows=rows)


def test_large_places_are_read_in_blocks_spread_over_them():
    blocks = _blocks(10, 6010, 4000)
    assert blocks[0][0] == 10
    assert blocks[-1][1] == 6010
    assert all(end - start == 64 for start, end in blocks)
    assert sum(end - start for start, end in blocks) * 4000 <= MOST_PIXELS
    assert all(first[1] <= second[0] for first, second in zip(blocks, blocks[1:], strict=False))


def test_very_wide_pictures_keep_one_block():
    assert _blocks(0, 300, 2_000_000) == [(0, 64)]


def found(pixels, *picture):
    return {
        item.id: item
        for item in statistical_findings(measure(pixels), check_colors(pixels), *picture)
    }


def alarms(pixels):
    return {key for key, item in found(pixels, pixels).items() if item.level == "anomaly"}


def test_hidden_data_still_raises_every_alarm():
    full = randomize(scenery(), 0)
    assert found(full, full) == found(full)
    assert "replaced_bits" in alarms(full)


def test_an_alarm_of_16_bit_color_becomes_mixed():
    """The alarm is given, so that the test does not depend on which pictures raise one."""
    pixels = filled(scenery())
    channels = measure(pixels)
    alarm = Finding(
        "replaced_bits", "anomaly", "Replaced bits", "measured", "rule", "means", "other",
        places=(Place(0, ("R", "G", "B")), Place(1, ("R", "G"))),
    )  # fmt: skip
    (after,) = rules._against_the_picture([alarm], channels, pixels)
    assert after.level == "mixed"
    assert after.places == ()
    assert after.contradicted_by == (rules.HIGHER_BITS,)
    assert "higher bits of each pixel decide" in after.measured


def test_only_the_contradicted_place_is_dropped():
    pixels = randomize(filled(scenery()), 0, channels=(0, 1))
    channels = measure(pixels)
    alarm = Finding(
        "replaced_bits", "anomaly", "Replaced bits", "measured", "rule", "means", "other",
        places=(Place(0, ("R", "G", "B")), Place(1, ("R", "G"))),
    )  # fmt: skip
    (after,) = rules._against_the_picture([alarm], channels, pixels)
    assert after.level == "anomaly"
    assert after.places == (Place(0, ("R", "G")),)
    assert "Not counted: plane 0 in the blue channel only; plane 1" in after.measured


@pytest.mark.parametrize("name", ["chi_square", "sample_pairs"])
def test_the_older_tests_need_two_channels(name):
    """One is enough when the others cannot hold data at all."""
    channels, alarm = measure(scenery()), Finding(name, "anomaly", *"abcde")
    assert rules._enough(alarm, 0, ["R", "G"], channels, filled=False)
    assert not rules._enough(alarm, 0, ["R"], channels, filled=False)
    assert rules._enough(alarm, 0, ["R"], channels, filled=True)
    assert not rules._enough(alarm, 0, [], channels, filled=True)


def test_data_in_one_channel_of_a_16_bit_picture_keeps_the_older_alarm():
    pixels = randomize(filled(scenery()), 0, rows=(0, 100), channels=(1,))
    alarm = Finding("sample_pairs", "anomaly", *"abcde", places=(Place(0, ("R", "G", "B")),))
    (after,) = rules._against_the_picture([alarm], measure(pixels), pixels)
    assert after.level == "anomaly"
    assert after.places == (Place(0, ("G",)),)


def test_one_channel_left_must_meet_the_rule_for_one_channel():
    channels = measure(randomize(scenery(), 0, channels=(0,)))
    alarm = Finding("replaced_bits", "anomaly", *"abcde")
    assert rules._enough(alarm, 0, ["R"], channels, filled=False)
    assert not rules._enough(alarm, 0, ["G"], channels, filled=False)
    assert not rules._enough(alarm, 5, ["R"], channels, filled=False)


def test_other_findings_are_never_changed():
    pixels = filled(scenery())
    others = [
        Finding("impossible_colors", "anomaly", *"abcde"),
        Finding("replaced_bits", "ordinary", *"abcde"),
        Finding("data_in_order", "mixed", *"abcde", contradicted_by=("x",)),
    ]
    assert rules._against_the_picture(others, measure(pixels), pixels) == others


def test_the_picture_is_not_read_without_an_alarm(monkeypatch):
    monkeypatch.setattr(rules, "Picture", None)
    pixels = scenery()
    plain = [replace(item, level="ordinary") for item in found(pixels).values()]
    assert rules._against_the_picture(plain, measure(pixels), pixels) == plain


def test_the_whole_analysis_uses_the_picture():
    pixels = randomize(scenery(), 0)
    result = {item.id: item for item in analyze(load_png(png_bytes(pixels))).findings}
    assert result["replaced_bits"].level == "anomaly"
    assert result["replaced_bits"].places == found(pixels, pixels)["replaced_bits"].places
