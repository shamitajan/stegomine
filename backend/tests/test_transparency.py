"""Transparency is measured and shown, and images with a palette are not judged by their pixels."""

import io
from dataclasses import replace

import numpy as np
import pytest
from conftest import chunk, noise, photo, png_bytes, with_chunks
from PIL import Image

from stegomine.analysis.analyze import analyze
from stegomine.analysis.transparency import measure_transparency
from stegomine.core import views
from stegomine.core.image import load_png
from stegomine.errors import StegomineError
from stegomine.forensics import report

PIXEL_TESTS = {"replaced_bits", "data_in_order", "chi_square", "sample_pairs"}


def with_alpha(rgb, alpha):
    return load_png(png_bytes(np.dstack((rgb, alpha))))


def palette(rgb, colors=256, **options):
    output = io.BytesIO()
    Image.fromarray(rgb).quantize(colors).save(output, format="PNG", **options)
    return output.getvalue()


def levels(image):
    return {item.id: item.level for item in analyze(image).findings}


def test_measurements_match_the_pixels():
    alpha = noise(64, 48, 1)[:, :, 0].copy()
    alpha[:12] = 0
    alpha[12:24] = 255
    rgb = noise()
    found = measure_transparency(with_alpha(rgb, alpha))
    assert found.histogram == tuple(np.bincount(alpha.reshape(-1), minlength=256))
    assert found.clear == (alpha == 0).mean()
    assert found.opaque == (alpha == 255).mean()
    assert found.opaque + found.partial + found.clear == pytest.approx(1)
    assert found.clear_colors == len(np.unique(rgb[alpha == 0], axis=0))
    assert (found.minimum, found.maximum) == (0, 255)
    assert found.distinct_values == len(np.unique(alpha))
    for item in found.planes:
        bits = alpha >> item.plane & 1
        assert item.ones == bits.mean()
        assert item.transitions == (bits[:, 1:] != bits[:, :-1]).mean()


def test_images_without_transparency():
    image = load_png(png_bytes(noise()))
    assert measure_transparency(image) is None
    result = analyze(image)
    assert result.transparency is None
    assert "transparency" not in levels(image)
    with pytest.raises(StegomineError):
        views.layer(image.rgb, "A", None, image.alpha)


@pytest.mark.parametrize("kind", ["random", "opaque", "clear", "two values"])
def test_transparency_never_raises_an_alarm(kind):
    rgb = photo()
    alpha = {
        "random": noise(320, 240, 1)[:, :, 0],
        "opaque": np.full(rgb.shape[:2], 255, dtype=np.uint8),
        "clear": np.zeros(rgb.shape[:2], dtype=np.uint8),
        "two values": noise(320, 240, 1)[:, :, 0] | 254,
    }[kind]
    result = analyze(with_alpha(rgb, alpha))
    plain = analyze(load_png(png_bytes(rgb)))
    found = {item.id: item for item in result.findings}
    assert found.pop("transparency").level == "no_result"
    assert {k: v.level for k, v in found.items()} == {f.id: f.level for f in plain.findings}
    assert result.summary == plain.summary


@pytest.mark.parametrize("plane", [None, *range(8)])
def test_transparency_view(plane):
    alpha = noise(64, 48, 1)[:, :, 0]
    image = with_alpha(noise(), alpha)
    expected = alpha if plane is None else (alpha >> plane & 1) * 255
    assert np.array_equal(views.layer(image.rgb, "A", plane, image.alpha), expected)


def test_palette_images_get_an_explanation_instead_of_a_verdict():
    rgb = photo()
    result = analyze(load_png(palette(rgb)))
    found = {item.id: item for item in result.findings}
    for name in PIXEL_TESTS:
        assert found[name].level == "no_result"
        assert found[name].measured == "Not used for images with a color palette"
    assert result.summary.level == "no_result"
    assert result.summary.title == "Pixels not examined"
    assert "palette" in result.pixel_note
    # The same pixels in an RGB file are still judged.
    same = analyze(load_png(png_bytes(load_png(palette(rgb)).rgb)))
    assert same.pixel_note is None
    assert {f.level for f in same.findings if f.id in PIXEL_TESTS} != {"no_result"}
    assert same.channels == result.channels


@pytest.mark.parametrize(
    ("change", "name"),
    [
        (lambda d: d + b"PK\x03\x04", "trailing_data"),
        (lambda d: with_chunks(d, (b"stEg", b"123")), "unknown_chunks"),
        (lambda d: with_chunks(d, (b"tIME", b"123")), "standard_chunks"),
        (lambda d: d[:-12] + chunk(b"IDAT", b"extra") + d[-12:], "pixel_section_bytes"),
    ],
)
def test_file_checks_still_apply_to_palette_images(change, name):
    result = analyze(load_png(change(palette(photo(64, 48)))))
    assert next(f for f in result.findings if f.id == name).level == "suspected"
    assert result.summary.level == "suspected"


@pytest.mark.parametrize("bits", [1, 2, 4, 8])
def test_palettes_of_every_depth(bits):
    image = load_png(palette(photo(64, 48), 2**bits, bits=bits))
    assert image.structure.bit_depth == bits
    assert {levels(image)[name] for name in PIXEL_TESTS} == {"no_result"}


def test_palette_with_transparency_is_measured():
    image = load_png(palette(photo(64, 48), 16, transparency=3))
    found = measure_transparency(image)
    assert 0 < found.clear < 1
    assert found.clear_colors == 1


def html(image):
    return report.to_html(report.collect("x.png", image, analyze(image))).decode()


def test_reports():
    plain = html(load_png(png_bytes(photo())))
    assert "Transparency channel" not in plain
    assert "Replaced bits by plane</h2>" in plain
    clear = html(with_alpha(photo(), noise(320, 240, 1)[:, :, 0]))
    assert "<h2>Transparency channel</h2>" in clear
    assert "Lowest bit of the transparency channel" in clear
    reduced = html(load_png(palette(photo())))
    assert "<h2>Pixel tests</h2>" in reduced
    assert "Replaced bits by plane</h2>" not in reduced


def test_large_clear_areas_do_not_change_other_measurements():
    image = with_alpha(photo(), np.zeros((240, 320), dtype=np.uint8))
    assert analyze(image).channels == analyze(replace(image, alpha=None)).channels
