import struct
import zlib
from dataclasses import replace

import numpy as np
import pytest
from conftest import PASSWORD, from_jpeg, noise, photo, png_bytes, with_chunks
from PIL import Image

from stegomine.analysis.analyze import analyze
from stegomine.analysis.colors import check_colors
from stegomine.analysis.findings import (
    NOTICE,
    PAIR_MAXIMUM,
    PAIR_MINIMUM,
    pair_threshold,
    statistical_findings,
)
from stegomine.analysis.statistics import measure
from stegomine.analysis.weighted import Stretch
from stegomine.core.image import load_png
from stegomine.stego import container, lsb
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import EmbedSettings, embed


def findings(pixels, png=None):
    result = analyze(load_png(png or png_bytes(pixels)))
    return {item.id: item for item in result.findings}


def random_file(count):
    return Payload(PayloadType.FILE, np.random.default_rng(2).bytes(count), "a")


def test_ordinary_image():
    found = findings(photo())
    assert "stegomine_payload" not in found
    # Smooth scenes have naturally even value pairs. The sample pair estimate disagrees,
    # so the result is reported as mixed instead of worth a closer look.
    assert found.pop("chi_square").level == "mixed"
    # The scene was never a JPEG file.
    assert found.pop("impossible_colors").level == "no_result"
    assert {item.level for item in found.values()} == {"ordinary"}


def test_image_with_uneven_value_pairs():
    assert findings(photo() & 0xFC | 1)["chi_square"].level == "ordinary"


def test_sequential_payload_raises_the_chi_square_indicator():
    stego = embed(photo(), random_file(14_000), EmbedSettings("RGB", 1))
    found = findings(stego)
    assert found["stegomine_payload"].level == "confirmed"
    assert found["chi_square"].level == "anomaly"


def test_scattered_payload_raises_the_sample_pair_indicator():
    found = findings(embed(photo(), random_file(9_000), EmbedSettings("RGB", 1, True)))
    assert found["sample_pairs"].level == "anomaly"


def test_payload_from_another_tool_is_only_an_indicator():
    pixels = photo()
    bits = np.random.default_rng(4).integers(0, 2, pixels.shape, dtype=np.uint8)
    pixels[:140] = pixels[:140] & 0xFE | bits[:140]
    found = findings(pixels)
    assert found["chi_square"].level == "anomaly"
    assert "stegomine_payload" not in found


def test_encrypted_payload_is_described():
    stego = embed(photo(), Payload(PayloadType.TEXT, b"x"), EmbedSettings(), PASSWORD)
    assert findings(stego)["stegomine_payload"].measured == "1 valid payload header, 1 encrypted"


def test_small_image_has_no_chi_square_result():
    assert findings(noise(40, 40))["chi_square"].level == "no_result"


def test_solid_image_has_no_statistical_alarm():
    found = findings(np.full((200, 200, 3), 90, dtype=np.uint8))
    assert found["chi_square"].level == "no_result"
    assert found["sample_pairs"].level in ("no_result", "ordinary")


def test_file_structure():
    png = with_chunks(png_bytes(noise()), (b"stEg", b"12345")) + b"PK\x03\x04"
    found = findings(None, png)
    assert found["trailing_data"].level == "suspected"
    assert found["trailing_data"].measured.startswith("4 bytes, recognized as ZIP")
    assert found["unknown_chunks"].measured == "stEg (5 bytes)"


@pytest.mark.parametrize(
    ("version", "fix_checksum", "title"),
    [
        (9, True, "STEGOMINE payload from another version"),
        (1, False, "Damaged STEGOMINE header"),
    ],
)
def test_unreadable_headers(cover, version, fix_checksum, title):
    header = container.Header(PayloadType.TEXT, 7, 1, False, False, 5)
    raw = bytearray(header.pack())
    raw[4] = version
    raw[60:] = struct.pack(">I", zlib.crc32(raw[:60])) if fix_checksum else b"\0\0\0\0"
    lsb.write(cover.reshape(-1), bytes(raw), 1, lsb.Placement(0, 512, None))
    finding = findings(cover)["stegomine_payload"]
    assert (finding.level, finding.title) == ("suspected", title)


def test_wording_never_claims_proof():
    images = [photo(), embed(photo(), random_file(14_000), EmbedSettings())]
    for finding in [item for image in images for item in findings(image).values()]:
        assert finding.rule and finding.meaning and finding.innocent_explanation
        if finding.id != "stegomine_payload":
            text = f"{finding.title} {finding.measured} {finding.meaning}".lower()
            assert not any(word in text for word in ("proves", "confirms", "definitely", "clean"))
    assert "not proof" in NOTICE


def test_data_in_one_channel_only_gives_mixed_signals():
    found = findings(embed(photo(), random_file(4_500), EmbedSettings("B", 1, True)))
    assert found["sample_pairs"].level == "mixed"
    assert "blue" in found["sample_pairs"].measured.lower()


def test_small_images_need_a_higher_pair_estimate():
    small, large = measure(photo(100, 100)), measure(photo(1200, 1000))
    assert pair_threshold(small) == PAIR_MAXIMUM
    assert pair_threshold(large) == PAIR_MINIMUM
    assert pair_threshold(measure(photo(400, 400))) == pytest.approx(0.125)


def test_summary_names_the_strongest_evidence():
    def level(pixels, extra=b""):
        return analyze(load_png(png_bytes(pixels) + extra)).summary.level

    plain = photo() & 0xFC | 1
    stego = embed(photo(), random_file(14_000), EmbedSettings())
    bits = np.random.default_rng(4).integers(0, 2, (240, 320, 3), dtype=np.uint8)
    assert level(plain) == "ordinary"
    assert level(photo() & 0xFE | bits) == "anomaly"
    assert level(photo() & 0xFE | bits, b"PK") == "suspected"
    assert level(stego, b"PK") == "confirmed"
    ordinary = analyze(load_png(png_bytes(plain))).summary
    assert "does not rule it out" in ordinary.text


def test_statistical_findings_ignore_the_header():
    stego = embed(photo(), random_file(14_000), EmbedSettings())
    found = statistical_findings(measure(stego), check_colors(stego))
    assert [item.id for item in found] == [
        "replaced_bits",
        "data_in_order",
        "chi_square",
        "sample_pairs",
        "impossible_colors",
    ]
    assert found[2].level == "anomaly"


def replaced(pixels, plane, *, rows=slice(None), channels=(0, 1, 2), share=1.0, seed=5):
    """Overwrite a random part of one plane, without using the application's own writer."""
    chance = np.random.default_rng(seed)
    result = pixels.copy()
    for channel in channels:
        part = result[rows, :, channel]
        data = chance.integers(0, 2, part.shape, np.uint8) << plane
        changed = part & np.uint8(255 - (1 << plane)) | data
        result[rows, :, channel] = np.where(chance.random(part.shape) < share, changed, part)
    return result


def statistical(pixels):
    return {item.id: item for item in statistical_findings(measure(pixels), check_colors(pixels))}


@pytest.mark.parametrize("plane", range(6))
def test_scattered_data_is_found_in_its_plane(plane):
    found = statistical(replaced(photo(640, 480), plane, share=0.15))
    assert found["replaced_bits"].level == "anomaly"
    assert [place.plane for place in found["replaced_bits"].places] == [plane]
    assert found["replaced_bits"].places[0].channels == ("R", "G", "B")
    assert found["replaced_bits"].places[0].start is None
    assert f"lane {plane}: red 1" in found["replaced_bits"].measured
    assert found["data_in_order"].level == "ordinary"


@pytest.mark.parametrize("plane", range(6))
def test_rows_that_hold_data_are_marked(plane):
    found = statistical(replaced(photo(640, 480), plane, rows=slice(96, 240)))
    assert found["data_in_order"].level == "anomaly"
    (place,) = found["data_in_order"].places
    assert (place.plane, place.channels) == (plane, ("R", "G", "B"))
    assert place.start == pytest.approx(0.2, abs=0.02)
    assert place.end == pytest.approx(0.5, abs=0.02)
    # The rest of the image is untouched, so the plane as a whole is not blamed.
    assert found["replaced_bits"].level == "mixed"
    assert "only in some rows" in found["replaced_bits"].measured


@pytest.mark.parametrize("channel", range(3))
def test_one_channel_alone_can_be_unusual(channel):
    name = "RGB"[channel]
    scattered = statistical(replaced(photo(640, 480), 0, channels=(channel,), share=0.3))
    assert scattered["replaced_bits"].places[0].channels == (name,)
    ordered = statistical(replaced(photo(640, 480), 1, channels=(channel,), rows=slice(0, 120)))
    assert ordered["data_in_order"].places[0].channels == (name,)
    assert ordered["data_in_order"].places[0].end == pytest.approx(0.25, abs=0.02)


def test_one_channel_of_plane_5_is_only_mixed():
    found = statistical(replaced(photo(640, 480), 5, channels=(1,), share=0.3))["replaced_bits"]
    assert (found.level, found.places) == ("mixed", ())
    assert "plane 5" in found.measured.lower() and "only in one channel" in found.measured


def test_images_without_usable_pixels_have_no_result():
    for value in (0, 255):
        found = statistical(np.full((200, 200, 3), value, np.uint8))
        assert found["replaced_bits"].level == "no_result"
        assert found["data_in_order"].level == "no_result"
    assert statistical(noise(5, 5))["replaced_bits"].level == "no_result"


@pytest.mark.parametrize(
    "pixels",
    [
        np.full((200, 300, 3), 90, np.uint8),
        np.dstack([np.tile(np.arange(300) // 3 + 60, (200, 1)).astype(np.uint8)] * 3),
        photo(500, 400),
        photo(200, 150, seed=8),
    ],
)
def test_plain_pictures_raise_no_new_alarm(pixels):
    found = statistical(pixels)
    assert found["replaced_bits"].level == "ordinary"
    assert found["data_in_order"].level == "ordinary"
    assert found["replaced_bits"].places == found["data_in_order"].places == ()


def test_older_tests_need_support_from_the_new_estimate():
    """Without it their result stays visible as mixed signals."""
    pixels = replaced(photo(), 0)
    channels, colors = measure(pixels), check_colors(pixels)
    levels = {item.id: item.level for item in statistical_findings(channels, colors)}
    assert (levels["chi_square"], levels["sample_pairs"]) == ("anomaly", "anomaly")

    def untouched(channel):
        plane = replace(channel.weighted.planes[0], estimate=0.0)
        planes = (plane, *channel.weighted.planes[1:])
        return replace(channel, weighted=replace(channel.weighted, planes=planes))

    changed = tuple(map(untouched, channels))
    found = {item.id: item for item in statistical_findings(changed, colors)}
    for name in ("chi_square", "sample_pairs"):
        assert found[name].level == "mixed"
        assert "estimate of replaced bits does not agree" in found[name].measured

    def missing(channel):
        plane = replace(channel.weighted.planes[0], estimate=None, error=None, stretch=None)
        planes = (plane, *channel.weighted.planes[1:])
        return replace(channel, weighted=replace(channel.weighted, planes=planes))

    changed = tuple(map(missing, channels))
    found = {item.id: item for item in statistical_findings(changed, colors)}
    assert found["sample_pairs"].level == "anomaly"


def test_least_significant_bit_matching_is_not_claimed_without_a_jpeg_origin():
    """Adding or subtracting 1 leaves none of the traces that the tests of bits look for."""
    pixels = photo(640, 480)
    change = np.random.default_rng(3).integers(-1, 2, pixels.shape)
    found = statistical(np.clip(pixels + change, 0, 255).astype(np.uint8))
    assert found["replaced_bits"].level == "ordinary"


def drawing(width=480, height=360):
    """Areas of one color with diagonal lines, below a textured area with many colors."""
    y, x = np.mgrid[0:height, 0:width]
    pixels = np.full((height, width, 3), (236, 233, 216), np.uint8)
    pixels[(x // 60 + y // 45) % 2 == 0] = (120, 150, 190)
    pixels[(x + y) % 24 == 0] = (20, 40, 90)
    pixels[: height // 6] = np.random.default_rng(5).integers(90, 110, (height // 6, width, 3))
    return pixels


def with_estimate(channels, share, plane=0):
    """The same picture as if texture had raised the estimate of one plane."""

    def one(channel):
        planes = list(channel.weighted.planes)
        planes[plane] = replace(planes[plane], estimate=share, error=0.001, stretch=None)
        return replace(channel, weighted=replace(channel.weighted, planes=tuple(planes)))

    return tuple(map(one, channels))


def test_flat_places_withdraw_an_alarm_but_not_real_data():
    pixels = drawing()
    channels, colors = with_estimate(measure(pixels), 0.2), check_colors(pixels)
    found = {item.id: item for item in statistical_findings(channels, colors)}["replaced_bits"]
    assert (found.level, found.places) == ("mixed", ())
    assert "areas of one color do not hold the changes this would cause" in found.measured

    for plane in (0, 3):
        assert statistical(replaced(pixels, plane, share=0.1))["replaced_bits"].places
        order = statistical(replaced(pixels, plane, rows=slice(180, 234)))["data_in_order"]
        assert plane in [place.plane for place in order.places]


def test_data_in_order_needs_changes_in_flat_places():
    channels, colors = measure(drawing()), check_colors(drawing())

    def one(channel, untouched):
        run = Stretch(0.2, 0.4, 0.9, 0.0, 50.0, untouched)
        planes = (replace(channel.weighted.planes[0], stretch=run), *channel.weighted.planes[1:])
        return replace(channel, weighted=replace(channel.weighted, planes=planes))

    for untouched, level in ((0.0, "anomaly"), (0.75, "anomaly"), (0.875, "mixed"), (1.0, "mixed")):
        changed = tuple(one(channel, untouched) for channel in channels)
        found = {item.id: item for item in statistical_findings(changed, colors)}["data_in_order"]
        assert (found.level, bool(found.places)) == (level, level == "anomaly")


def test_a_jpeg_picture_without_impossible_colors_withdraws_an_alarm():
    pixels = from_jpeg(photo(480, 360))
    channels, colors = with_estimate(measure(pixels), 0.2), check_colors(pixels)
    found = {item.id: item for item in statistical_findings(channels, colors)}["replaced_bits"]
    assert found.level == "mixed"
    assert "no colors that such changes would create in a JPEG picture" in found.measured
    changed = replaced(pixels, 0, share=0.1)
    assert statistical(changed)["replaced_bits"].level == "anomaly"
    # When most pixels are black or white, the colors of the others prove too little.
    colors = replace(colors, checked=int(colors.pixels * 0.4))
    found = {item.id: item for item in statistical_findings(channels, colors)}["replaced_bits"]
    assert found.level == "anomaly"


@pytest.mark.parametrize("colors", [16, 64, 256])
@pytest.mark.parametrize("dither", [0, 3])
def test_pictures_with_few_colors_raise_no_alarm(colors, dither):
    picture = Image.fromarray(photo(480, 360))
    palette = picture.quantize(colors, method=Image.Quantize.MEDIANCUT)
    pixels = np.asarray(picture.quantize(colors, palette=palette, dither=dither).convert("RGB"))
    found = statistical(pixels)
    assert "anomaly" not in {item.level for item in found.values()}
    assert check_colors(pixels).distinct <= colors
    changed = statistical(replaced(pixels, 0, share=0.25))
    assert changed["replaced_bits"].level == "anomaly"
