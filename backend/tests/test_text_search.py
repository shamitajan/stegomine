"""Text that starts anywhere must be read exactly, and nothing else may look like text."""

from dataclasses import replace

import numpy as np
import pytest
from conftest import noise, photo, png_bytes
from test_api import app, client, upload  # noqa: F401
from test_raw import opened, store

from stegomine.analysis import text_search
from stegomine.analysis.analyze import analyze
from stegomine.analysis.layouts import describe_layout, layouts, search
from stegomine.analysis.text_search import PLANES, pack, search_text
from stegomine.stego.container import Payload, PayloadType
from stegomine.stego.engine import EmbedSettings, embed
from stegomine.stego.raw import Layout, RawReader

TEXT = b"Meet at the north gate at nine, and bring the old map."
OTHERS = {
    "Russian": "Встреча в девять часов вечера у ворот".encode(),
    "Polish": "Zażółć gęślą jaźń, spotkanie o dziewiątej przy bramie".encode(),
    "Chinese": "明天九点在北门见面请带上旧地图".encode(),
    "JSON": b'{"to":"anna","at":9,"place":"north gate"}',
    "code": b"for item in items:\n    print(item.name, item.size)\n",
    "Base64": b"TWVldCBhdCBub29uIGF0IHRoZSBub3J0aCBnYXRlLCBicmluZyB0aGUgbWFw",
    "hexadecimal": b"9f3c07e1d8a25b46c0ff31ab7e5d2290c4186bfa73de",
}


def hide(pixels, data, layout, bits):
    """Write the data behind this many bits, which are random up to the last byte.

    A readable character in front of a text can belong to it, so a zero keeps them apart.
    """
    order = "big" if layout.first_bit == "highest" else "little"
    lead = np.random.default_rng(bits).integers(0, 2, bits, dtype=np.uint8)
    lead[-8:] = 0
    stream = np.concatenate((lead, np.unpackbits(np.frombuffer(data, np.uint8), bitorder=order)))
    # The last byte is filled up with zeros, which are not readable.
    return store(pixels, np.packbits(stream, bitorder=order).tobytes() + b"\0", layout)


def read(image, hit):
    return RawReader(image, hit.layout).read(hit.offset, hit.content.length)


SEARCHED = [
    item
    for item in layouts(True)
    if item.planes in PLANES
    and not item.end_marker
    and (len(item.planes) == 1 or "A" not in item.channels)
]


# One picture can hold a text in each single plane.
TOGETHER = {}
for item in SEARCHED:
    single = item.planes[0] // 4 if len(item.planes) == 1 else item.planes
    TOGETHER.setdefault((item.channels, item.order, item.first_bit, single), []).append(item)


@pytest.mark.parametrize("group", TOGETHER.values(), ids=lambda group: describe_layout(group[0]))
def test_text_is_found_in_every_layout(group):
    pixels = noise(67, 101, 4)
    for layout in group:
        pixels = hide(pixels, TEXT + b" %d" % layout.planes[0], layout, 1003)
    image = opened(pixels)
    hits = {read(image, hit): hit for hit in search_text(image)}
    assert set(hits) == {TEXT + b" %d" % layout.planes[0] for layout in group}
    for layout in group:
        hit = hits[TEXT + b" %d" % layout.planes[0]]
        # Some layouts are two names for the same order of bits.
        if len(layout.channels) > 1:
            assert hit.layout == replace(layout, skip_bits=3)
            pixel = 1003 // len(layout.planes) // len(layout.channels)
            place = divmod(pixel, 67 if layout.order == "rows" else 101)
            assert (hit.row, hit.column) == (place if layout.order == "rows" else place[::-1])


@pytest.mark.parametrize("bits", [1, 7, 8, 12, 64, 65, 4096, 12345, 80 * 60 * 3 - 55 * 8])
def test_text_is_found_at_every_kind_of_start(bits):
    image = opened(hide(noise(80, 60), TEXT, Layout(), bits))
    (hit,) = search_text(image)
    assert (hit.offset, hit.layout.skip_bits) == (bits // 8, bits % 8)
    assert (read(image, hit), hit.content.kind) == (TEXT, "text")
    assert hit.preview == TEXT.decode()
    assert search(image) == ()


def test_text_can_end_with_the_last_bit():
    bits = np.unpackbits(np.frombuffer(TEXT, np.uint8))
    for layout in (Layout(), Layout("RGB", (2, 1, 0))):
        pixels = noise(80, 60)
        free = pixels.size * len(layout.planes) - len(bits)
        lead = np.random.default_rng(1).integers(0, 2, free, dtype=np.uint8)
        lead[-8:] = 0
        data = np.packbits(np.concatenate((lead, bits))).tobytes()
        (hit,) = search_text(opened(store(pixels, data, layout)))
        assert hit.content.length == len(TEXT)


@pytest.mark.parametrize("bits", [800, 801, 5005])
@pytest.mark.parametrize("planes", [(0,), (1, 0)])
@pytest.mark.parametrize("name", OTHERS)
def test_other_kinds_of_text(name, planes, bits):
    image = opened(hide(noise(120, 90), OTHERS[name], Layout("RGB", planes), bits))
    (hit,) = search_text(image)
    assert read(image, hit) == OTHERS[name]
    assert (hit.content.name == "JSON data") == (name == "JSON")


def test_long_text_is_read_to_its_end():
    text = ("Die Brücke über den Fluß ist gesperrt. " * 3 + "Zug fährt später. " * 300).encode()
    image = opened(hide(noise(300, 200), text, Layout(), 77))
    (hit,) = search_text(image)
    assert read(image, hit) == text


def test_several_texts_are_listed_apart():
    first = hide(noise(200, 100), TEXT, Layout(), 333)
    both = hide(first, OTHERS["code"], Layout("G", (1,), "columns"), 2222)
    image = opened(both)
    assert {read(image, hit) for hit in search_text(image)} == {TEXT, OTHERS["code"]}


def test_text_at_the_first_pixel_is_not_repeated():
    image = opened(store(noise(80, 60), TEXT + b"\0", Layout()))
    hits = search(image)
    assert len(hits) == 1
    assert search_text(image, hits) == ()
    # Without the earlier result it is the same text.
    assert read(image, search_text(image)[0]) == TEXT


def test_text_of_a_stegomine_payload_is_not_repeated():
    for settings in (EmbedSettings(), EmbedSettings(bits=2), EmbedSettings(scattered=True)):
        pixels = embed(noise(80, 60), Payload(PayloadType.TEXT, TEXT), settings)
        assert analyze(opened(pixels)).texts == ()


def test_gray_pictures_give_one_hit():
    gray = np.repeat(hide(noise(80, 60), TEXT, Layout("R"), 99)[:, :, :1], 3, axis=2)
    assert len(search_text(opened(gray))) == 1


@pytest.mark.parametrize("channels", [3, 4])
def test_pictures_without_text(channels):
    flat = np.full((60, 60, channels), 0x55, dtype=np.uint8)
    # A slow change of color gives long runs of bits in the higher planes.
    steps = np.repeat(np.arange(200 * 300, dtype=np.uint32).reshape(200, 300, 1) >> 6, channels, 2)
    pictures = [noise(400, 300, channels), flat, steps.astype(np.uint8), noise(1, 1, channels)]
    if channels == 3:
        pictures.append(photo())
    for pixels in pictures:
        assert search_text(opened(pixels)) == ()


def test_repeated_blocks_and_scattered_text_are_not_text():
    """One unbroken text is found. Repeated random bytes, and text with gaps, are something else."""
    chance = np.random.default_rng(5)
    for size in (16, 64, 500):
        block = np.resize(np.frombuffer(chance.bytes(size), np.uint8), 8000).tobytes()
        assert search_text(opened(hide(noise(200, 150), block, Layout(), 50))) == ()
    pixels = noise(200, 150)
    bits = np.unpackbits(np.frombuffer(TEXT, np.uint8))
    for places in (
        np.sort(chance.choice(pixels.size, len(bits), replace=False)),
        1000 + 5 * np.arange(len(bits)),
    ):
        changed = pixels.copy().reshape(-1)
        changed[places] = changed[places] & 254 | bits
        assert search_text(opened(changed.reshape(pixels.shape))) == ()


def test_limits_rise_with_the_size(monkeypatch):
    extra = []
    monkeypatch.setattr(text_search, "scan", lambda packed, **options: extra.append(options) or [])
    search_text(opened(noise(100, 100)))
    search_text(opened(np.zeros((2000, 2000, 3), np.uint8)))
    assert extra[0]["extra"] == 0
    assert extra[-1]["extra"] == 2


@pytest.mark.parametrize("planes", PLANES)
def test_bits_are_packed_in_reading_order(planes):
    values = noise(37, 11).reshape(-1)
    bits = np.stack([values >> plane & 1 for plane in planes], axis=1).reshape(-1)
    packed = pack(values, planes)
    assert len(bits) // 8 - 2 <= len(packed) <= len(bits) // 8 + 1
    assert np.array_equal(np.packbits(bits)[: len(packed)], packed)


def test_finding_report_and_api(client):  # noqa: F811
    pixels = hide(noise(80, 60), b"<img src=x onerror=alert(1)> " + TEXT, Layout(), 1003)
    result = analyze(opened(pixels))
    finding = next(item for item in result.findings if item.id == "text_elsewhere")
    assert (finding.level, finding.kind, result.summary.level) == (
        "suspected",
        "observation",
        "suspected",
    )
    assert finding.measured == (
        "RGB, plane 0, rows, highest bit first, 3 bits skipped, from column 14 and row 4: "
        "readable text, 83 bytes"
    )
    levels = {item.id: item.level for item in result.findings}
    assert levels["readable_layouts"] == "ordinary"
    clean = {item.id: item.level for item in analyze(opened(noise(80, 60))).findings}
    assert clean["text_elsewhere"] == "ordinary"

    image = upload(client, png_bytes(pixels)).json()["id"]
    assert client.post(f"/api/v1/images/{image}/raw/search").json() == []
    (hit,) = client.post(f"/api/v1/images/{image}/raw/search-text").json()
    assert (hit["offset"], hit["layout"]["skip_bits"], hit["column"], hit["row"]) == (125, 3, 14, 4)
    assert client.post(f"/api/v1/images/{image}/analyze").json()["texts"] == [hit]
    options = {"layout": hit["layout"], "offset": hit["offset"], "length": 83}
    saved = client.post(f"/api/v1/images/{image}/raw/file", json=options)
    assert saved.content.endswith(TEXT)
    for bad in (-1, 8):
        layout = {**hit["layout"], "skip_bits": bad}
        answer = client.post(f"/api/v1/images/{image}/raw/preview", json={"layout": layout})
        assert answer.status_code == 422
    report = client.post("/api/v1/reports", json={"image_id": image, "format": "html"}).text
    assert "Readable text at other positions" in report
    assert "<img src=x" not in report and "&lt;img src=x" in report
    figures = client.post("/api/v1/reports", json={"image_id": image, "format": "json"}).json()
    assert figures["texts"][0]["result"] == "readable text, 83 bytes"
