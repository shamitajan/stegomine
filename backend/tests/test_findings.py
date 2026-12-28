import struct
import zlib

import numpy as np
import pytest
from conftest import PASSWORD, noise, photo, png_bytes, with_chunks

from stegomine.analysis.analyze import analyze
from stegomine.analysis.findings import NOTICE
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
    assert found["stegomine_payload"].level == "identified"
    assert found["chi_square"].level == "notable"


def test_scattered_payload_raises_the_sample_pair_indicator():
    found = findings(embed(photo(), random_file(9_000), EmbedSettings("RGB", 1, True)))
    assert found["sample_pairs"].level == "notable"


def test_payload_from_another_tool_is_only_an_indicator():
    pixels = photo()
    bits = np.random.default_rng(4).integers(0, 2, pixels.shape, dtype=np.uint8)
    pixels[:140] = pixels[:140] & 0xFE | bits[:140]
    found = findings(pixels)
    assert found["chi_square"].level == "notable"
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
    assert found["trailing_data"].level == "notable"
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
    assert (finding.level, finding.title) == ("identified", title)


def test_wording_never_claims_proof():
    images = [photo(), embed(photo(), random_file(14_000), EmbedSettings())]
    for finding in [item for image in images for item in findings(image).values()]:
        assert finding.rule and finding.meaning and finding.innocent_explanation
        if finding.id != "stegomine_payload":
            text = f"{finding.title} {finding.measured} {finding.meaning}".lower()
            assert not any(word in text for word in ("proves", "confirms", "definitely", "clean"))
    assert "not proof" in NOTICE
