import struct
import zlib

import numpy as np
import pytest
from conftest import PASSWORD, noise, photo, png_bytes, with_chunks

from stegomine.analysis.analyze import analyze
from stegomine.analysis.findings import (
    NOTICE,
    PAIR_MAXIMUM,
    PAIR_MINIMUM,
    pair_threshold,
    statistical_findings,
)
from stegomine.analysis.statistics import measure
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
    channels = measure(embed(photo(), random_file(14_000), EmbedSettings()))
    found = statistical_findings(channels)
    assert [item.id for item in found] == ["chi_square", "sample_pairs"]
    assert found[0].level == "anomaly"
