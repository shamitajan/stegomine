import hashlib
import json
from datetime import UTC, datetime
from html.parser import HTMLParser

import numpy as np
from conftest import photo, png_bytes, with_chunks

from stegomine.analysis.analyze import analyze
from stegomine.core import views
from stegomine.core.image import load_png
from stegomine.forensics import report
from stegomine.forensics.compare import compare
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import EmbedSettings, embed

SECRET = "the vault opens at nine"
HOSTILE = '<img src=x onerror="alert(1)"></style><script>alert(2)</script>'


def build(with_original=True, name="stego.png", extra=()):
    original = load_png(png_bytes(photo()))
    pixels = embed(original.rgb, Payload(PayloadType.TEXT, SECRET.encode()), EmbedSettings("RG", 2))
    suspect = load_png(with_chunks(png_bytes(pixels), *extra))
    comparison = compare(original.rgb, suspect.rgb)
    pair = {"original": ("cover.png", original), "comparison": comparison} if with_original else {}
    now = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    analysis = analyze(suspect)
    data = report.collect(name, suspect, analysis, now=now, **pair)
    return data, suspect, analysis, comparison


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags, self.attributes, self.text = [], [], ""
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes += attrs

    def handle_data(self, data):
        self.text += data


def test_json_holds_the_calculated_results():
    data, suspect, analysis, comparison = build()
    facts = json.loads(report.to_json(data))
    assert facts["created_at"] == "2026-01-02T03:04:05+00:00"
    assert facts["image"]["sha256"] == hashlib.sha256(suspect.data).hexdigest()
    assert facts["image"]["unchanged_since_upload"] is True
    assert facts["comparison"]["mse"] == comparison.mse
    assert facts["comparison"]["changed_pixels"] == comparison.changed_pixels
    assert facts["comparison"]["original"]["filename"] == "cover.png"
    assert facts["channels"][1]["histogram"] == list(analysis.channels[1].histogram)
    assert [item["measured"] for item in facts["findings"]] == [
        item.measured for item in analysis.findings
    ]
    assert facts["payloads"][0]["channels"] == "RG"
    assert "not proof" in facts["notice"]


def test_html_shows_the_same_results():
    data, suspect, analysis, comparison = build()
    page = Page(report.to_html(data).decode())
    for expected in (
        suspect.sha256,
        f"{comparison.psnr:.2f} dB",
        f"{comparison.ssim:.6f}",
        f"{comparison.changed_pixels:,} (",
        f"{analysis.channels[2].entropy:.3f}",
        *(finding.measured for finding in analysis.findings),
        data.facts["notice"],
    ):
        assert expected in page.text
    assert page.tags.count("img") == 3


def test_report_shows_replaced_bits_by_plane_and_row():
    pixels = photo(640, 480)
    data = np.random.default_rng(3).integers(0, 2, (144, 640, 3), np.uint8)
    pixels[96:240] = pixels[96:240] & 0xFB | data << 2
    image = load_png(png_bytes(pixels))
    analysis = analyze(image)
    made = report.collect("x.png", image, analysis)
    facts = json.loads(report.to_json(made))
    for saved, channel in zip(facts["channels"], analysis.channels, strict=True):
        for plane, item in zip(saved["weighted"]["planes"], channel.weighted.planes, strict=True):
            assert plane["estimate"] == item.estimate
            assert plane["bands"] == list(item.bands)
    source = report.to_html(made).decode()
    page = Page(source)
    for channel in analysis.channels:
        assert f"{channel.weighted.planes[2].estimate * 100:.1f}%" in page.text
    assert source.count("Estimated share of replaced bits in plane 2, from the top") == 1
    (place,) = next(item for item in analysis.findings if item.id == "data_in_order").places
    assert f"{place.start * 100:.1f}% to {place.end * 100:.1f}% of the image height" in page.text


def test_report_without_an_original():
    data, *_ = build(with_original=False)
    assert data.facts["comparison"] is None
    page = Page(report.to_html(data).decode())
    assert "Comparison with the original" not in page.text
    assert page.tags.count("img") == 2


def test_hostile_names_and_metadata_stay_text():
    extra = [(b"tEXt", b"Note\0" + HOSTILE.encode()), (b"tEXt", HOSTILE.encode()[:70] + b"\0x")]
    data, *_ = build(name=HOSTILE, extra=extra)
    source = report.to_html(data).decode()
    page = Page(source)
    assert HOSTILE in page.text
    assert "script" not in page.tags
    assert not any(name.startswith("on") for name, _ in page.attributes)
    # Nothing is loaded from outside the file.
    for name, value in page.attributes:
        assert name not in ("src", "href") or value.startswith("data:image/png;base64,")
    assert "default-src &#x27;none&#x27;" in source or "default-src 'none'" in source


def test_payload_contents_are_never_included():
    data, *_ = build()
    assert SECRET not in report.to_json(data).decode()
    assert SECRET not in report.to_html(data).decode()


def test_shrunken_change_map_keeps_single_pixels():
    first = np.zeros((1500, 2100, 3), dtype=np.uint8)
    second = first.copy()
    second[1499, 2099, 0] = 1
    second[701, 333, 2] = 1
    small = report._mark_changes(first, second)
    assert max(small.shape) <= 520
    assert (small == views.HIGHLIGHT).all(axis=2).sum() == 2


def test_bytes_outside_the_picture_are_listed_by_place():
    sections = ((b"gAMA", b"<b>12"), (b"sRGB", b"\0"), (b"sRGB", b"\0"))
    image = load_png(with_chunks(png_bytes(photo()), *sections) + b"%PDF-1.7")
    page = Page(report.to_html(report.collect("x.png", image, analyze(image))).decode())
    for text in (
        "Bytes outside the picture",
        "After the end of the image",
        "gAMA: Wrong size for this section",
        "sRGB: Stored 2 times, but allowed once",
        "PDF document",
    ):
        assert text in page.text
    assert "Bytes outside the picture" not in Page(report.to_html(build()[0]).decode()).text
