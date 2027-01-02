"""Every view must describe the evidence in the same way, and never as more than it is."""

import json
from dataclasses import asdict, replace

import numpy as np
import pytest
from conftest import from_jpeg, noise, photo, png_bytes, with_chunks
from test_api import API, app, client
from test_report import Page, build

from stegomine.analysis import evidence, findings
from stegomine.analysis.analyze import analyze
from stegomine.analysis.evidence import IN_ORDER, KINDS, LEVELS, reference, share, size_range
from stegomine.analysis.rates import RATES
from stegomine.core.image import load_png
from stegomine.forensics import report
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import EmbedSettings, embed
from stegomine.stego.raw import Layout

__all__ = ["app", "client"]
FORBIDDEN = (
    "proves that",
    "definitely",
    "certainly",
    "guarantee",
    "is hidden here",
    "likely to hold",
)
PIXEL_TESTS = ("replaced_bits", "data_in_order", "chi_square", "sample_pairs", "impossible_colors")


def filled(pixels, count, *, scattered=False):
    """Random bits in plane 0, without a header, and how many bytes they are."""
    result = pixels.copy()
    flat = result.reshape(-1)
    chance = np.random.default_rng(8)
    where = chance.permutation(flat.size)[:count] if scattered else slice(count)
    flat[where] = flat[where] & 0xFE | chance.integers(0, 2, count, dtype=np.uint8)
    return result, count / 8


def analyzed(pixels, *chunks, extra=b""):
    return analyze(load_png(with_chunks(png_bytes(pixels), *chunks) + extra))


def by_id(result):
    return {item.id: item for item in result.findings}


def test_kinds_of_evidence():
    kinds = {item.id: item.kind for item in analyzed(photo()).findings}
    assert kinds == {
        "replaced_bits": "estimate",
        "sample_pairs": "estimate",
        "data_in_order": "statistical",
        "chi_square": "statistical",
        "impossible_colors": "statistical",
        "readable_layouts": "observation",
        "text_elsewhere": "observation",
        "repeated_bits": "observation",
        "pixel_section_bytes": "observation",
        "pixel_rows": "observation",
        "trailing_data": "observation",
        "standard_chunks": "observation",
        "unknown_chunks": "observation",
    }


def test_only_checked_data_is_confirmed():
    stego = embed(photo(), Payload(PayloadType.TEXT, b"noon"), EmbedSettings())
    found = by_id(analyzed(stego))
    assert [name for name, item in found.items() if item.kind == "confirmed"] == [
        "stegomine_payload"
    ]
    # A whole file with matching checksums is confirmed content, but still only suspected data.
    small = png_bytes(noise(6, 5))
    result = analyzed(store_bytes(small))
    assert by_id(result)["readable_layouts"].kind == "confirmed"
    assert by_id(result)["readable_layouts"].level == result.summary.level == "suspected"
    assert "checksums match" in result.summary.text
    cut = analyzed(store_bytes(small[:-3]))
    assert by_id(cut)["readable_layouts"].kind == "observation"
    assert "may be harmless" in cut.summary.text


def store_bytes(data):
    from test_raw import store

    return store(noise(90, 80), data, Layout())


@pytest.mark.parametrize("scattered", [False, True])
def test_an_alarm_shows_a_size_range_that_holds_the_true_size(scattered):
    pixels, size = filled(photo(640, 480), 640 * 480 * 3 // 4, scattered=scattered)
    found = by_id(analyzed(pixels))
    shown = [item for item in found.values() if item.size]
    assert [item.id for item in shown] == ["replaced_bits" if scattered else "data_in_order"]
    assert shown[0].size.low_bytes <= size <= shown[0].size.high_bytes
    assert "if this alarm is right" in shown[0].size.text


def test_no_size_without_an_alarm():
    for pixels in (photo(), filled(photo(640, 480), 640 * 480 * 3 // 100, scattered=True)[0]):
        assert not any(item.size for item in analyzed(pixels).findings)


def test_size_range_counts_channels_that_do_not_stand_out():
    one = size_range([(1, 80_000)], IN_ORDER, "in order")
    three = size_range([(3, 80_000)], IN_ORDER, "in order")
    assert (one.low_bytes, one.high_bytes) == (7_500, 45_000)
    assert (three.low_bytes, three.high_bytes) == (22_000, 45_000)
    # Data can lie in one of several planes that stand out, or in all of them.
    several = size_range([(3, 80_000), (2, 80_000)], IN_ORDER, "in order")
    assert (several.low_bytes, several.high_bytes) == (22_000, 90_000)


def test_agreement_and_disagreement_are_named():
    pixels, _ = filled(photo(640, 480), 640 * 480 * 3)
    result = analyzed(pixels)
    alarms = [item for item in result.findings if item.level == "anomaly"]
    assert len(alarms) >= 2
    for item in alarms:
        assert set(item.supported_by) == {other.title for other in alarms} - {item.title}
        assert not item.contradicted_by
    assert result.summary.text.startswith(f"{len(alarms)} pixel tests")
    # The same bits in a picture from a JPEG file, and a check that finds none of their traces.
    pretended = replace(
        result,
        findings=findings.statistical_findings(
            result.channels, analyze(load_png(png_bytes(from_jpeg(photo(640, 480))))).colors
        ),
    )
    mixed = [item for item in pretended.findings if item.level == "mixed"]
    assert mixed
    assert all(findings.COLORS_TITLE in item.contradicted_by for item in mixed)
    assert not any(item.size or item.supported_by for item in mixed)


def test_summary_does_not_hide_mixed_signals():
    result = analyzed(photo())
    ordinary = [replace(item, level="ordinary") for item in result.findings]
    assert findings.summarize(tuple(ordinary)).title == "Nothing unusual found"
    ordinary[2] = replace(ordinary[2], level="mixed")
    summary = findings.summarize(tuple(ordinary))
    assert (summary.level, summary.title) == (
        "mixed",
        "No alarm, but some checks are inconclusive",
    )
    assert ordinary[2].title in summary.text
    assert "neither shows nor rules out" in summary.text
    assert "color palette" in findings.summarize(tuple(ordinary), palette=True).text
    ordinary[3] = replace(ordinary[3], level="anomaly")
    assert findings.summarize(tuple(ordinary)).level == "anomaly"


def test_rates_belong_together():
    images = sum(RATES["groups"].values())
    assert sum(RATES["alarms"]) == images
    assert sum(RATES["any"].values()) == evidence.agreement(1) == images - RATES["alarms"][0]
    assert set(RATES["tests"]) == set(PIXEL_TESTS)
    for test, levels in RATES["tests"].items():
        for level, counts in levels.items():
            assert set(counts) == set(RATES["groups"])
            assert all(counts[name] <= size for name, size in RATES["groups"].items())
            assert reference(test, level).reached == sum(counts.values())
    assert reference("replaced_bits", "ordinary") is None
    assert reference("trailing_data", "suspected") is None
    assert "not the chance" in reference("replaced_bits", "anomaly").text


def test_shares_are_not_rounded_to_zero():
    assert [share(0, 9), share(1, 9_000), share(1, 80), share(9, 9)] == [
        "none",
        "under 0.1%",
        "1.2%",
        "100.0%",
    ]


def test_every_view_shows_the_same_evidence(client):
    pixels, _ = filled(photo(640, 480), 640 * 480 * 3 // 4)
    image = load_png(png_bytes(pixels))
    result = analyze(image)
    expected = json.loads(json.dumps([asdict(item) for item in result.findings]))

    files = {"file": ("a.png", image.data, "image/png")}
    uploaded = client.post(f"{API}/images", files=files).json()["id"]
    answer = client.post(f"{API}/images/{uploaded}/analyze").json()
    data = report.collect("a.png", image, result)
    written = json.loads(report.to_json(data))
    assert answer["findings"] == written["findings"] == expected
    assert answer["summary"] == written["summary"]
    assert answer["vocabulary"] == written["vocabulary"]
    assert written["format_version"] == report.FORMAT_VERSION
    assert {k: v["label"] for k, v in answer["vocabulary"]["levels"].items()} == {
        name: term.label for name, term in LEVELS.items()
    }

    page = Page(report.to_html(data).decode()).text
    for item in result.findings:
        assert KINDS[item.kind].label in page
        assert LEVELS[item.level].label in page
        for text in (item.size, item.reference):
            assert text is None or text.text in page
    assert all(term.meaning in page for term in [*KINDS.values(), *LEVELS.values()])


def test_wording_never_claims_more_than_was_measured():
    data, _, analysis, _ = build()
    noisy = analyzed(filled(photo(640, 480), 640 * 480)[0], extra=b"PK")
    texts = [report.to_json(data).decode(), findings.NOTICE]
    for result in (analysis, noisy):
        texts += [json.dumps(asdict(item)) for item in (*result.findings, result.summary)]
    for text in texts:
        assert not [word for word in FORBIDDEN if word in text.lower()]
    for kind in ("statistical", "estimate"):
        assert "never proves" in KINDS[kind].meaning
