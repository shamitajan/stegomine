"""Colors that JPEG cannot produce, in pictures whose history is known."""

import numpy as np
import pytest
from conftest import from_jpeg, noise, photo, png_bytes
from PIL import Image, ImageFilter

from stegomine.analysis.analyze import analyze
from stegomine.analysis.colors import check_colors, possible_colors
from stegomine.analysis.findings import statistical_findings
from stegomine.analysis.statistics import measure
from stegomine.core.image import load_png
from tools.benchmark.cases import PLACEMENTS, Case, hide

SHA = "5a" * 32


def finding(pixels, palette=False):
    found = statistical_findings(measure(pixels), check_colors(pixels), palette=palette)
    return next(item for item in found if item.id == "impossible_colors")


@pytest.fixture(scope="module", params=[(90, 2), (75, 2), (95, 0)], ids=str)
def picture(request):
    return from_jpeg(photo(640, 480), *request.param)


def is_possible(color):
    """Search all brightness values and color differences, with exact decimals of the standard."""
    red, _, blue = color
    for cb in range(-128, 128):
        for cr in range(-128, 128):
            offsets = 1.402 * cr, -0.344136286 * cb - 0.714136286 * cr, 1.772 * cb
            if abs((red - offsets[0]) - (blue - offsets[2])) > 1.1:
                continue
            for y in range(max(0, int(red - offsets[0]) - 1), min(255, int(red - offsets[0]) + 2)):
                distances = np.abs(y + np.array(offsets) - color)
                if distances.max() <= 0.5 + 0.02:
                    return True
    return False


def test_table_agrees_with_a_search():
    table = possible_colors()
    assert table.mean() == pytest.approx(0.265, abs=0.001)
    chance = np.random.default_rng(1)
    for color in chance.integers(1, 255, (60, 3)).tolist():
        red, green, blue = color
        assert table[red << 16 | green << 8 | blue] == is_possible(color), color
    gray = np.arange(256)
    assert table[gray << 16 | gray << 8 | gray].all()


@pytest.mark.parametrize("quality", [50, 80, 100])
@pytest.mark.parametrize("subsampling", [0, 1, 2])
def test_opened_jpeg_has_no_impossible_color(quality, subsampling):
    pixels = from_jpeg(photo(320, 240), quality, subsampling)
    result = check_colors(pixels)
    assert (result.impossible, result.pixels, result.run) == (0, 320 * 240, None)
    assert finding(pixels).level == "ordinary"
    assert finding(np.rot90(pixels)[:, ::-1]).level == "ordinary"


@pytest.mark.parametrize("share", [0.001, 0.005, 0.01, 0.1, 0.25])
def test_scattered_matching_is_found(picture, share):
    found = finding(hide(picture, Case("RGB", (0,), "LSB matching", share), SHA))
    assert found.level == "anomaly"
    assert "spread evenly" in found.measured


@pytest.mark.parametrize("share", [0.005, 0.01, 0.1, 0.5])
def test_matching_in_order_is_found_with_its_rows(picture, share):
    changed = hide(picture, Case("RGB", (0,), "LSB matching, in order", share), SHA)
    found = finding(changed)
    assert found.level == "anomaly"
    assert "nearly all in rows from 0.0%" in found.measured
    assert check_colors(changed).run.end == pytest.approx(share, abs=0.005)


@pytest.mark.parametrize("plane", range(8))
@pytest.mark.parametrize("placement", PLACEMENTS)
def test_replaced_bits_are_found_in_every_plane(picture, plane, placement):
    assert finding(hide(picture, Case("RGB", (plane,), placement, 0.01), SHA)).level == "anomaly"


def test_position_of_a_run_is_exact():
    pixels = from_jpeg(photo(320, 240))
    flat = pixels.reshape(-1, 3)
    flat[10_000:20_000] ^= np.random.default_rng(1).integers(0, 2, (10_000, 3), np.uint8)
    run = check_colors(pixels).run
    assert run.start == pytest.approx(10_000 / 76_800, abs=1e-3)
    assert run.end == pytest.approx(20_000 / 76_800, abs=1e-3)
    assert run.outside == 0
    assert (run.before, run.after) == (pytest.approx(80, abs=9), pytest.approx(160, abs=9))


def test_edited_parts_are_no_alarm(picture):
    whole = Image.fromarray(picture)
    strip = picture.copy()
    strip[:60] = np.asarray(whole.filter(ImageFilter.GaussianBlur(3)))[:60]
    darker = picture.copy()
    darker[:100] = (picture[:100] * 0.8 + 20).astype(np.uint8)
    patch = picture.copy()
    patch[100:200, 100:300] = noise(200, 100)
    for edited in (strip, darker, patch):
        assert finding(edited).level == "mixed"


def test_other_histories_give_no_alarm(picture):
    whole = Image.fromarray(picture)
    for changed in (
        np.asarray(whole.resize((500, 400))),
        np.asarray(whole.rotate(3, Image.Resampling.BICUBIC)),
        (picture * 1.05).clip(0, 255).astype(np.uint8),
        photo(640, 480),
        noise(200, 150),
    ):
        assert finding(changed).level in ("no_result", "mixed")
    assert finding(photo(640, 480)).level == "no_result"


def test_when_nothing_can_be_said():
    small = finding(from_jpeg(photo(60, 60)))
    assert (small.level, small.measured) == ("no_result", "Too few pixels can be checked")
    gray = np.repeat(photo(320, 240)[:, :, :1], 3, axis=2)
    assert "every gray is possible" in finding(gray).measured
    for value in (0, 255):
        assert finding(np.full((200, 200, 3), value, np.uint8)).level == "no_result"
    # Half of all values changed: the picture then looks like a resized one.
    full = hide(from_jpeg(photo(320, 240)), Case("RGB", (0,), "LSB matching", 1.0), SHA)
    assert finding(full).level == "no_result"
    assert finding(from_jpeg(photo()), palette=True).level == "no_result"


def test_blocks_of_rows_do_not_matter():
    pixels = hide(from_jpeg(photo(64, 900)), Case("RGB", (0,), "LSB matching", 0.1), SHA)
    table = possible_colors()
    red, green, blue = (pixels[:, :, index].astype(int) for index in range(3))
    usable = ((pixels > 0) & (pixels < 255)).all(axis=2)
    bad = usable & ~table[red << 16 | green << 8 | blue]
    result = check_colors(pixels)
    assert (result.checked, result.impossible) == (usable.sum(), bad.sum())


@pytest.mark.parametrize("size", [(1, 1), (1, 40), (40, 1), (3, 2), (7, 9), (5, 3000)])
def test_tiny_and_narrow_pictures(size):
    assert finding(noise(*size)).level == "no_result"


def test_analysis_reports_the_figures():
    result = analyze(load_png(png_bytes(from_jpeg(photo()))))
    assert result.colors.impossible == 0
    assert result.colors.checked == 320 * 240
    assert "impossible_colors" in {item.id for item in result.findings}


def test_few_colors_are_counted_with_their_twins():
    assert check_colors(photo()).distinct is None
    pixels = np.full((40, 60, 3), (100, 100, 100), np.uint8)
    pixels[:10] = (108, 100, 100)
    pixels[10:15] = (180, 7, 31)
    found = check_colors(pixels)
    assert found.distinct == 3
    # Only the first two differ in a single bit, bit 3 of red.
    assert found.twins == pytest.approx((0, 0, 0, 2 / 3, 0, 0))


@pytest.mark.parametrize("count", [256, 257])
def test_the_limit_for_few_colors(count):
    pixels = np.zeros((600, 60, 3), np.uint8)
    pixels[:, :, 1] = 9
    pixels.reshape(-1, 3)[-count:, 0] = np.arange(count) % 256
    pixels[-1, -1] = (7, 7, 7) if count == 257 else (255, 9, 0)
    assert check_colors(pixels).distinct == (256 if count == 256 else None)
