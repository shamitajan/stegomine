"""Data that is stored more than once is found where it is, and pictures that repeat are not."""

import gc
import io
import tracemalloc
from dataclasses import replace

import numpy as np
import pytest
from conftest import noise, photo, png_bytes
from PIL import Image
from test_api import app, client, upload  # noqa: F401
from test_raw import opened

from stegomine.analysis import repeats
from stegomine.analysis.analyze import analyze
from stegomine.analysis.repeats import PLANES, search_repeats
from stegomine.core.image import load_png
from stegomine.stego.raw import RawReader

HEIGHT, WIDTH = 240, 320


def picture(height=HEIGHT, width=WIDTH, seed=1):
    return photo(width, height, seed).copy()


def secret(size, seed=5):
    """Random bytes, like encrypted data, as bits."""
    return np.unpackbits(np.frombuffer(np.random.default_rng(seed).bytes(size), np.uint8))


def put(pixels, bits, start, channels="RGB", plane=0, order="rows"):
    """Write the bits into one plane from this value on."""
    turned = pixels if order == "rows" else pixels.transpose(1, 0, 2)
    chosen = turned[:, :, ["RGB".index(name) for name in channels]]
    values = chosen.reshape(-1)
    part = values[start : start + len(bits)]
    values[start : start + len(bits)] = part & np.uint8(255 & ~(1 << plane)) | bits << plane
    turned[:, :, ["RGB".index(name) for name in channels]] = values.reshape(chosen.shape)
    return pixels


def read(image, hit):
    return RawReader(image, hit.layout).read(hit.offset, hit.block_bits // 8)


def same_ring(first, second):
    """Equal copies can be cut at any bit, so a block may start inside of the data."""
    return "".join(map(str, first)) in "".join(map(str, second)) * 2


@pytest.mark.parametrize("plane", PLANES)
@pytest.mark.parametrize("channels", ["RGB", "R", "G", "B", "RG", "GB"])
def test_channels_plane_length_and_place(channels, plane):
    data = secret(200)
    start = 1001 * len(channels)
    image = opened(put(picture(), np.resize(data, 1600 * 12), start, channels, plane))
    (hit,) = search_repeats(image)
    assert (hit.layout.channels, hit.layout.planes, hit.layout.order) == (
        channels,
        (plane,),
        "rows",
    )
    assert hit.block_bits == 1600
    assert hit.copies == pytest.approx(12, abs=0.05)
    (part,) = hit.parts
    first = part.row * WIDTH + part.column
    last = part.end_row * WIDTH + part.end_column
    slack = 20
    assert abs(first - 1001) <= slack
    assert abs(last - (1001 + 1600 * 12 // len(channels))) <= slack
    bits = np.unpackbits(np.frombuffer(read(image, hit), np.uint8))
    # In front of the data, a few bits can be equal by chance.
    assert same_ring(bits[60:], data)


def test_a_part_of_a_copy_at_the_end_belongs_to_it():
    image = opened(put(picture(), np.resize(secret(500), 4000 * 5 + 1900), 7777))
    (hit,) = search_repeats(image)
    assert hit.block_bits == 4000
    assert hit.copies == pytest.approx(5.475, abs=0.01)


def test_two_copies_are_enough():
    image = opened(put(picture(), np.resize(secret(1000), 16000), 30_000))
    (hit,) = search_repeats(image)
    assert abs(hit.block_bits - 8000) <= 20
    assert hit.copies == pytest.approx(2, abs=0.05)


def test_separate_copies_are_all_found():
    pixels = picture()
    starts = (3000, 21_111, 70_002, 100_000, 200_000)
    for start in starts:
        put(pixels, secret(500), start)
    (hit,) = search_repeats(opened(pixels))
    assert hit.part_count == len(hit.parts) == 5
    assert abs(hit.block_bits - 4000) <= 20
    for start, part in zip(starts, hit.parts, strict=True):
        assert abs((part.row * WIDTH + part.column) * 3 - start) <= 30
        assert part.copies == pytest.approx(1, abs=0.01)
    assert hit.share == pytest.approx(20_000 / (HEIGHT * WIDTH * 3), rel=0.01)


def test_copies_at_regular_distances_from_the_first_pixel_on():
    pixels = picture()
    for number in range(8):
        put(pixels, secret(500), number * 14_400)
    (hit,) = search_repeats(opened(pixels))
    assert abs(hit.block_bits - 4000) <= 20
    assert hit.part_count == 8
    assert hit.copies == pytest.approx(8, abs=0.05)
    assert (hit.parts[0].column, hit.parts[0].row, hit.offset) == (0, 0, 0)


def test_two_parts_with_the_same_data():
    pixels = put(picture(), np.resize(secret(300), 2400 * 6), 5000)
    put(pixels, np.resize(secret(300), 2400 * 9), 150_000)
    (hit,) = search_repeats(opened(pixels))
    assert hit.block_bits == 2400
    assert [round(part.copies) for part in hit.parts] == [6, 9]


def test_many_parts_are_counted_but_not_all_listed():
    pixels = picture(480, 640)
    for start in range(0, 900_000, 20_011):
        put(pixels, secret(250), start)
    (hit,) = search_repeats(opened(pixels))
    assert hit.part_count > len(hit.parts) == repeats.MAX_PARTS
    assert hit.copies == pytest.approx(hit.part_count, abs=0.5)


def test_columns_are_searched_on_request():
    image = opened(put(picture(), np.resize(secret(300), 2400 * 9), 9000, order="columns"))
    (hit,) = search_repeats(image, ("rows", "columns"))
    assert (hit.layout.order, hit.block_bits) == ("columns", 2400)
    assert abs(hit.parts[0].column * HEIGHT + hit.parts[0].row - 3000) <= 10


def test_damaged_copies_are_one_find():
    bits = np.resize(secret(500), 4000 * 20)
    wrong = np.random.default_rng(3).random(len(bits)) < 0.002
    image = opened(put(picture(), bits ^ wrong, 11_000))
    (hit,) = search_repeats(image)
    assert hit.block_bits == 4000
    assert hit.copies == pytest.approx(20, abs=1)


def test_planes_that_hold_the_data_together():
    bits = np.resize(secret(300), 2400 * 20)
    pixels = put(picture(), bits[::2], 0, plane=1)
    put(pixels, bits[1::2], 0, plane=0)
    image = opened(pixels)
    (hit,) = search_repeats(image)
    assert (hit.layout.planes, hit.block_bits) == ((1, 0), 2400)
    assert same_ring(np.unpackbits(np.frombuffer(read(image, hit), np.uint8)), secret(300))


def test_different_data_in_two_channels_gives_two_finds():
    pixels = put(picture(), np.resize(secret(300, 1), 2400 * 9), 100, "R")
    put(pixels, np.resize(secret(250, 2), 2000 * 9), 40_000, "B", 2)
    hits = search_repeats(opened(pixels))
    assert {(hit.layout.channels, hit.layout.planes, hit.block_bits) for hit in hits} == {
        ("R", (0,), 2400),
        ("B", (2,), 2000),
    }


def test_readable_data_is_named():
    text = b"Meet at the north gate at nine, and bring the old map of the town with you.\0"
    bits = np.unpackbits(np.frombuffer(text, np.uint8))
    image = opened(put(picture(), np.resize(bits, len(bits) * 20), 8 * 5000))
    (hit,) = search_repeats(image)
    assert hit.block_bits == len(bits)
    assert hit.content.kind == "text"
    unknown = opened(put(picture(), np.resize(secret(300), 2400 * 9), 0))
    assert search_repeats(unknown)[0].content.kind == "unknown"


def test_gray_pictures():
    gray = np.repeat(picture()[:, :, :1], 3, axis=2)
    assert search_repeats(opened(gray)) == ()
    gray[:, :, 0] = put(gray, np.resize(secret(300), 2400 * 9), 500, "R")[:, :, 0]
    gray[:, :, 1] = gray[:, :, 2] = gray[:, :, 0]
    (hit,) = search_repeats(opened(gray))
    assert hit.block_bits == 2400


TILE = photo(64, 40, 3)
NATURAL = {
    "photograph": lambda: picture(),
    "noise": lambda: noise(WIDTH, HEIGHT),
    "flat": lambda: np.full((HEIGHT, WIDTH, 3), 77, np.uint8),
    "two colors": lambda: np.where(noise(WIDTH, HEIGHT)[:, :, :1] > 127, 200, 31).repeat(3, 2),
    "tiles": lambda: np.tile(TILE, (6, 5, 1)),
    "tiles under a gradient": lambda: (
        np.tile(TILE // 2, (6, 5, 1)) + np.linspace(0, 120, HEIGHT)[:, None, None]
    ),
    "tiles in two brightnesses": lambda: (
        np.tile(TILE // 2, (6, 5, 1)) + 16 * (np.indices((HEIGHT, WIDTH))[0] // 40 % 2)[..., None]
    ),
    "mirrored": lambda: np.concatenate((picture(), picture()[:, ::-1]), axis=1),
    "a copied part": lambda: np.concatenate((picture(), picture()[20:90]), axis=0),
    "a gradient": lambda: np.add.outer(np.arange(HEIGHT) // 2, np.arange(WIDTH) // 3)[
        :, :, None
    ].repeat(3, 2),
    "enlarged": lambda: picture(60, 80).repeat(4, 0).repeat(4, 1),
}


@pytest.mark.parametrize("name", NATURAL)
def test_pictures_that_repeat_give_no_find(name):
    pixels = np.ascontiguousarray(NATURAL[name]()).astype(np.uint8)
    assert search_repeats(opened(pixels), ("rows", "columns")) == ()


def test_hidden_data_in_a_tiled_picture():
    tiled = np.tile(TILE, (6, 5, 1)).copy()
    image = opened(put(tiled, np.resize(secret(301), 2408 * 20), 3000))
    assert search_repeats(image)[0].block_bits == 2408


def test_data_that_is_stored_once_gives_no_find():
    assert search_repeats(opened(put(picture(), secret(20_000), 500))) == ()


@pytest.mark.parametrize("shape", [(1, 1), (1, 7), (9, 1), (3, 3), (1, 5000), (5000, 1)])
def test_tiny_and_narrow_pictures(shape):
    assert search_repeats(opened(noise(*shape)), ("rows", "columns")) == ()


def test_the_search_changes_nothing_and_gives_the_same_result_again():
    pixels = put(picture(), np.resize(secret(300), 2400 * 9), 77)
    before = pixels.copy()
    image = opened(pixels)
    assert search_repeats(image) == search_repeats(image)
    assert np.array_equal(image.rgb, before)


def test_marks_stay_under_their_limit(monkeypatch):
    """Keeping fewer marks must keep the same ones in every copy."""
    monkeypatch.setattr(repeats, "MAX_MARKS", 2000)
    image = opened(put(picture(600, 800), np.resize(secret(5000), 40_000 * 20), 123))
    packed = np.packbits(image.rgb.reshape(-1) & 1)
    words, places = repeats._marks(packed)
    assert 0 < len(words) == len(places) <= 2000
    assert search_repeats(image)[0].block_bits == 40_000


def test_very_common_words_do_not_fill_the_memory(monkeypatch):
    """A word that is everywhere cannot be thinned out by its content."""
    monkeypatch.setattr(repeats, "MAX_MARKS", 1000)
    pattern = np.array([*[1, 1, 0, 1, 0, 0] * 9, 1, 0, 1, 1, 1, 0, 1], np.uint8)
    words, places = repeats._marks(np.packbits(np.resize(pattern, 800_000)))
    assert len(words) == len(places) <= 1000


def test_memory_is_released():
    image = opened(put(picture(600, 800), np.resize(secret(500), 4000 * 100), 0))
    search_repeats(image)
    gc.collect()
    tracemalloc.start()
    for _ in range(3):
        assert search_repeats(image)
    gc.collect()
    kept, highest = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert kept < 200_000
    assert highest < 40_000_000


def by_id(result):
    return {item.id: item for item in result.findings}


def test_finding_and_summary():
    pixels = put(picture(), np.resize(secret(200), 1600 * 12), 30_030)
    result = analyze(opened(pixels))
    finding = by_id(result)["repeated_bits"]
    assert (finding.level, finding.kind) == ("suspected", "observation")
    assert "200 bytes, 12 times, in one place from column" in finding.measured
    assert "do not prove" in finding.innocent_explanation
    assert result.summary.level == "suspected"
    assert "watermark" in result.summary.text
    for start in (100_000, 150_000):
        put(pixels, np.resize(secret(200), 1600), start)
    measured = by_id(analyze(opened(pixels)))["repeated_bits"].measured
    assert "in 3 places, the first from column" in measured

    clean = analyze(opened(picture()))
    assert clean.repeats == ()
    assert by_id(clean)["repeated_bits"].level == "ordinary"
    assert by_id(clean)["repeated_bits"].measured == "None"


def test_palette_files_give_no_result():
    """The colors of this pattern alone would look like repeated bits."""
    y, x = np.mgrid[:120, :200]
    index = ((x * 3 + y * 7 + (x * y) % 13) % 64).astype(np.uint8)
    colors = np.array([(i * 4, 255 - i * 3, 80 + i) for i in range(64)], np.uint8)
    assert search_repeats(opened(colors[index]))
    file = Image.fromarray(index, "L").convert("P")
    file.putpalette(colors.tobytes())
    output = io.BytesIO()
    file.save(output, "PNG")
    image = load_png(output.getvalue())
    assert image.has_palette and np.array_equal(image.rgb, colors[index])
    result = analyze(image)
    assert by_id(result)["repeated_bits"].level == "no_result"
    assert result.summary.level == "no_result"


def test_other_findings_stay_the_same(monkeypatch):
    """The search only adds its own result, and links to it."""
    image = opened(put(picture(), np.resize(secret(200), 1600 * 12), 30_030))
    with_search = analyze(image)
    monkeypatch.setattr("stegomine.analysis.analyze.search_repeats", lambda image: ())
    without = analyze(image)
    assert with_search.repeats and not without.repeats
    for name in ("channels", "colors", "metadata", "detection", "layouts", "texts"):
        assert getattr(with_search, name) == getattr(without, name)

    def others(result):
        return [replace(item, related=()) for item in result.findings if item.id != "repeated_bits"]

    assert others(with_search) == others(without)


def test_api_and_report(client):  # noqa: F811
    text = b"<img src=x onerror=alert(1)> Meet at the north gate at nine, and bring the map.\0"
    bits = np.unpackbits(np.frombuffer(text, np.uint8))
    pixels = put(picture(), np.resize(bits, len(bits) * 30), 24_000)
    down = put(pixels, np.resize(secret(300), 2400 * 9), 200, "B", 2, "columns")
    image = upload(client, png_bytes(down)).json()["id"]
    hits = client.post(f"/api/v1/images/{image}/raw/search-repeats").json()
    assert [(hit["layout"]["order"], hit["block_bits"]) for hit in hits if hit["evidence"]]
    assert {hit["layout"]["order"] for hit in hits} == {"rows", "columns"}
    analysis = client.post(f"/api/v1/images/{image}/analyze").json()
    (hit,) = analysis["repeats"]
    assert hit in hits
    assert (hit["block_bits"], hit["part_count"], hit["content"]["kind"]) == (len(bits), 1, "text")
    options = {"layout": hit["layout"], "offset": hit["offset"], "length": len(text)}
    saved = client.post(f"/api/v1/images/{image}/raw/file", json=options).content
    assert saved in text * 2
    assert client.post("/api/v1/images/unknown/raw/search-repeats").status_code == 404

    page = client.post("/api/v1/reports", json={"image_id": image, "format": "html"}).text
    assert "<h3>Repeated bits</h3>" in page and "does not prove hidden data" in page
    assert "<img src=x" not in page
    figures = client.post("/api/v1/reports", json={"image_id": image, "format": "json"}).json()
    (told,) = figures["repeats"]
    assert told["block_bits"] == len(bits) and told["parts"] == hit["parts"]
    assert told["holds"].startswith("readable text")


def test_report_says_when_places_are_left_out(client):  # noqa: F811
    pixels = picture(480, 640)
    for start in range(0, 900_000, 20_011):
        put(pixels, secret(250), start)
    image = upload(client, png_bytes(pixels)).json()["id"]
    page = client.post("/api/v1/reports", json={"image_id": image, "format": "html"}).text
    assert "more places are not listed" in page
