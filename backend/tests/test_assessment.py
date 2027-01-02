"""Reasons, links and lines of evidence. None of them may change a result."""

import json
import re
from dataclasses import replace

import numpy as np
import pytest
from conftest import from_jpeg, noise, photo, png_bytes
from PIL import Image
from test_evidence import FORBIDDEN, PIXEL_TESTS, analyzed, by_id
from test_raw import store
from test_surroundings import filled, randomize, scenery

from stegomine.analysis import assessment, evidence, findings
from stegomine.analysis.analyze import analyze
from stegomine.analysis.evidence import Reason
from stegomine.analysis.findings import Finding, Place
from stegomine.analysis.layouts import LayoutHit
from stegomine.analysis.statistics import measure
from stegomine.analysis.text_search import TextHit
from stegomine.core.image import load_png
from stegomine.forensics import report
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import Detection, EmbedSettings, embed
from stegomine.stego.raw import Layout

NOTHING = Detection((), False)
SIZE = (320, 240)
ALL = ("R", "G", "B")


def alarm(*places, name="replaced_bits"):
    return Finding(name, "anomaly", "Alarm", "", "", "", "", places=places, kind="estimate")


def quiet(name):
    return Finding(name, "suspected", name, "", "", "", "")


def hit(layout, offset=0, length=40):
    from stegomine.analysis.content import Content

    return LayoutHit(layout, offset, Content("text", "Readable text", length), "")


def linked(places, **sources):
    found = [alarm(*places), quiet("readable_layouts"), quiet("text_elsewhere")]
    result = assessment.relate(tuple(found), SIZE, NOTHING, **sources)
    return {(link.finding, *link.places) for link in result[0].related}


@pytest.mark.parametrize("order", ["rows", "columns"])
@pytest.mark.parametrize("planes", [(0,), (1, 0), (2,)])
@pytest.mark.parametrize("channels", ["RGB", "BGR", "G"])
def test_shared_bits_are_the_bits_that_the_reader_uses(channels, planes, order):
    """Compared with a picture in which exactly these bits were written."""
    layout = Layout(channels, planes, order)
    pixels = np.zeros((24, 32, 3), np.uint8)
    marked = store(pixels, b"\xff" * 30, layout, skip=5)
    area = assessment._bits(layout, 40, 280, (32, 24))
    for channel in range(3):
        for plane in range(8):
            shown = np.zeros((24, 32), bool)
            for top, bottom, left, right in area.get(("RGB"[channel], plane), []):
                shown[top:bottom, left:right] = True
            assert np.array_equal(shown, marked[:, :, channel] >> plane & 1 == 1)


def test_links_are_exactly_the_shared_bits():
    """800 pairs of random parts, compared bit by bit with what the reader numbers."""
    chance = np.random.default_rng(12)
    size, counts = (12, 9), {True: 0, False: 0}
    planes = ((0,), (1, 0), (2,), (0, 2))

    def part():
        layout = Layout(
            str(chance.choice(["RGB", "BGR", "R", "GB"])),
            planes[chance.integers(len(planes))],
            str(chance.choice(["rows", "columns"])),
        )
        bits = 12 * 9 * len(layout.channels) * len(layout.planes)
        first = int(chance.integers(bits))
        stop = min(bits, first + int(chance.integers(1, 1 + bits // 4)))
        used = set()
        for number in range(first, stop):
            sample, plane = divmod(number, len(layout.planes))
            pixel, channel = divmod(sample, len(layout.channels))
            place = divmod(pixel, 12) if layout.order == "rows" else divmod(pixel, 9)[::-1]
            used.add((*place, layout.channels[channel], layout.planes[plane]))
        return assessment._bits(layout, first, stop, size), used

    for _ in range(800):
        (first, bits), (second, others) = part(), part()
        shared = {(plane, channel) for _, _, channel, plane in bits & others}
        found = assessment._common(first, second)
        assert {(place.plane, name) for place in found for name in place.channels} == shared
        counts[bool(shared)] += 1
    assert min(counts.values()) > 100


def test_an_alarm_is_linked_to_data_in_the_same_bits():
    rows = Place(0, ALL, 0.0, 0.5)
    for layout in (Layout(), Layout("BGR"), Layout("G"), Layout("RGB", (1, 0)), Layout("B")):
        found = linked([rows], layouts=(hit(layout),))
        names = tuple(name for name in "RGB" if name in layout.channels)
        assert found == {("readable_layouts", Place(0, names))}
    columns = Layout("RGB", (0,), "columns")
    assert linked([rows], layouts=(hit(columns),))


def test_other_planes_channels_and_rows_are_not_linked():
    lower = Place(0, ALL, 0.5, 1.0)
    for place, layout in (
        (Place(1, ALL), Layout()),
        (Place(0, ("R",)), Layout("G")),
        (lower, Layout()),
        (Place(0, ALL), Layout("RGBA"[3:])),
    ):
        assert not linked([place], layouts=(hit(layout),))
    text = TextHit(Layout(), 20_000, hit(Layout()).content, "", 0, 0)
    assert not linked([Place(0, ALL, 0.0, 0.1)], texts=(text,))
    assert linked([Place(0, ALL, 0.6, 0.8)], texts=(text,))


def test_only_the_start_of_data_of_unknown_length_is_used():
    unknown = (hit(Layout(), length=None),)
    assert linked([Place(0, ALL, 0.0, 0.1)], layouts=unknown)
    assert not linked([Place(0, ALL, 0.1, 1.0)], layouts=unknown)


@pytest.mark.parametrize("scattered", [False, True])
def test_payloads_are_linked_to_the_alarms_they_cause(scattered):
    content = np.random.default_rng(3).bytes(60_000)
    settings = EmbedSettings(planes=(1,), scattered=scattered)
    stego = embed(photo(640, 480), Payload(PayloadType.FILE, content, "a"), settings)
    found = by_id(analyzed(stego))
    links = [link for link in found["stegomine_payload"].related if link.kind == "same_data"]
    assert links
    for link in links:
        assert {place.plane for place in link.places} == {1}
        assert ("scattered" in link.text) == scattered
        back = [other.finding for other in found[link.finding].related]
        assert "stegomine_payload" in back
    # Scattered data has no rows, so it is never compared with the rows of an alarm.
    assert not scattered or "data_in_order" not in {link.finding for link in links}


def test_alarms_elsewhere_are_named_as_not_explained():
    found = (alarm(Place(0, ALL), Place(2, ("R", "G"))), quiet("readable_layouts"))
    result = assessment.relate(found, SIZE, NOTHING, layouts=(hit(Layout()),))
    texts = assessment.overview(result).disagreements
    assert any("the alarm for plane 2 in red and green is not explained" in text for text in texts)
    alone = assessment.overview((alarm(Place(2, ALL)),)).disagreements
    assert not any("not explained" in text for text in alone)


def pictures():
    small = Image.fromarray(photo()).quantize(64)
    values = photo(640, 480)
    random = np.random.default_rng(5).integers(0, 2, values.shape, np.uint8)
    yield "photograph", values
    yield "filled", values & 0xFE | random
    yield "channel", np.dstack((values[:, :, 0] & 0xFE | random[:, :, 0], values[:, :, 1:]))
    yield "JPEG", from_jpeg(values)
    yield "high color", filled(values)
    yield "few colors", np.asarray(small.convert("RGB")).copy()
    yield "few pixels", noise(5, 4)
    yield "gray", np.repeat(values[:, :, :1], 3, axis=2)
    yield "one color", np.full((60, 80, 3), 90, np.uint8)


@pytest.mark.parametrize(("name", "pixels"), pictures(), ids=lambda item: str(item)[:12])
def test_every_unclear_result_names_its_reason(name, pixels):
    result = analyzed(pixels)
    for item in result.findings:
        if item.level in ("mixed", "no_result"):
            assert item.reasons, item.id
            assert not [reason for reason in item.reasons if reason.kind == "not_counted"]
        against = {reason.source for reason in item.reasons if reason.kind == "against"}
        assert set(item.contradicted_by) <= against
        if item.level == "ordinary":
            assert not item.reasons
        assert item.group == evidence.group(item.level, item.kind)


def test_palette_damage_and_transparency_have_reasons():
    import io

    output = io.BytesIO()
    Image.fromarray(photo()).quantize(32).save(output, "PNG")
    palette = by_id(analyze(load_png(output.getvalue())))
    for name in (*PIXEL_TESTS, "repeated_bits"):
        assert [(r.kind, r.source) for r in palette[name].reasons] == [
            ("unsuitable", "Color palette")
        ]
    clear = np.dstack((photo(), np.full((240, 320), 200, np.uint8)))
    assert by_id(analyzed(clear))["transparency"].reasons[0].kind == "no_limit"


def weakened(*places, channels=(0, 1)):
    """An alarm in a 16-bit picture that holds data in plane 0 of two channels."""
    pixels = randomize(filled(scenery()), 0, channels=channels)
    return findings._against_the_picture([alarm(*places)], measure(pixels), pixels)[0]


def test_removed_parts_of_an_alarm_are_named():
    found = weakened(Place(0, ALL), Place(1, ("R", "G")))
    assert found.level == "anomaly"
    assert found.measured.count("plane") == 2
    assert [(item.kind, item.plane, item.channels) for item in found.reasons] == [
        ("not_counted", 0, ("B",)),
        ("not_counted", 1, ("R", "G")),
    ]
    assert {item.source for item in found.reasons} == {findings.HIGHER_BITS}
    assert found.reasons[0].where == "plane 0 in blue"


def test_an_alarm_without_any_place_left_is_contradicted():
    found = weakened(Place(0, ("R", "G")), Place(1, ("B",)))
    assert [(item.source, item.plane) for item in found.reasons] == [(findings.HIGHER_BITS, 1)]
    whole = weakened(Place(1, ("R", "B")), Place(2, ("B",)))
    assert whole.level == "mixed"
    assert {item.kind for item in whole.reasons} == {"against"}
    assert {(item.plane, item.channels) for item in whole.reasons} == {
        (1, ("R", "B")),
        (2, ("B",)),
    }


def test_reasons_say_where_they_hold():
    assert Reason("against", "", "", 2, ("G", "B"), 0.1, 0.25).where == (
        "plane 2 in green and blue, rows from 10.0% to 25.0%"
    )
    assert Reason("unsuitable", "", "").where == ""


def test_five_tests_are_one_line_of_evidence():
    values = photo(640, 480)
    random = np.random.default_rng(5).integers(0, 2, values.shape, np.uint8)
    result = analyzed(values & 0xFE | random)
    alarms = [item for item in result.findings if item.level == "anomaly"]
    assert len(alarms) >= 3
    lines = {line.id: line for line in result.overview.lines}
    assert list(lines) == ["pixels", "content", "repetition", "file"]
    assert set(lines["pixels"].findings) == set(PIXEL_TESTS)
    assert "one line of evidence" in lines["pixels"].text
    everything = [name for line in lines.values() for name in line.findings]
    assert sorted(everything) == sorted(item.id for item in result.findings)
    by = by_id(result)
    assert {link.finding for link in by["chi_square"].related} >= {"sample_pairs", "replaced_bits"}
    assert all(link.finding in by for item in result.findings for link in item.related)


def test_accepted_limits_are_always_shown():
    limits = " ".join(analyzed(photo()).overview.limits)
    for part in ("4.5% and 3.8%", "target of 3%", "Screenshots", "dithering", "switched off"):
        assert part in limits


def test_rates_match_the_published_tables():
    from pathlib import Path

    docs = Path(__file__).parents[2] / "docs"
    text = (docs / "benchmark-1.6.0-text.md").read_text("utf-8")
    repeats = (docs / "benchmark-1.6.0-repeats.md").read_text("utf-8")
    alarms = (docs / "benchmark-1.6.0-alarms.md").read_text("utf-8")
    found = evidence.false_finds("text_elsewhere")
    assert f"{found.reached} of {found.tested:,}" in text
    assert f"{found.reached} of {found.tested:,}" in found.text
    assert found.highest == 1 / 400
    found = evidence.false_finds("repeated_bits")
    assert f"{found.reached} of {found.tested:,}" in repeats
    assert "up to 0.06%" in repeats
    assert "0.06%" in found.text
    for value in ("18 of 400", "15 of 400", "25 of 554", "30 of 550"):
        assert value in alarms
    assert [round(100 * a / b, 1) for a, b in ((18, 400), (25, 554), (30, 550))] == [4.5, 4.5, 5.5]
    assert evidence.false_finds("trailing_data") is None


def test_wording_has_no_score_and_no_claim():
    values = photo(640, 480)
    random = np.random.default_rng(5).integers(0, 2, values.shape, np.uint8)
    image = load_png(png_bytes(values & 0xFE | random) + b"PK")
    data = report.collect("a.png", image, analyze(image))
    for text in (report.to_json(data).decode(), report.to_html(data).decode()):
        assert not [word for word in FORBIDDEN if word in text.lower()]
        assert not re.search(r"confidence (score|level|of)|probability that|% (sure|certain)", text)
    shown = json.loads(report.to_json(data))["overview"]
    page = report.to_html(data).decode()
    for name in ("disagreements", "notes", "not_examined", "limits"):
        assert all(text.replace("'", "&#x27;") in page for text in shown[name])


def test_results_that_the_original_had_are_marked():
    before = tuple(replace(quiet(name), level="mixed") for name in PIXEL_TESTS)
    after = (replace(before[0], level="anomaly"), before[1], replace(before[2], level="ordinary"))
    assert assessment.in_original(before, after) == ("data_in_order",)
