"""Bytes read from chosen layouts must equal the bytes that an independent writer stored."""

import io
import tracemalloc
import zipfile
import zlib
from itertools import permutations, product
from pathlib import Path

import numpy as np
import pytest
from conftest import noise, photo, png_bytes

from stegomine import config
from stegomine.analysis import content
from stegomine.analysis.analyze import analyze
from stegomine.analysis.content import identify, recognize_strictly
from stegomine.analysis.layouts import describe_layout, layouts, search
from stegomine.core.image import load_png
from stegomine.errors import StegomineError
from stegomine.stego import raw
from stegomine.stego.container import HEADER_BYTES, Payload, PayloadType
from stegomine.stego.engine import EmbedSettings, detect, embed
from stegomine.stego.raw import Layout, RawReader

DATA = np.random.default_rng(11).bytes(700)
TEXT = b"Meet at the north gate at nine. Bring the blue folder."


def store(pixels, data, layout, skip=0):
    """Write bits one by one, as a plain loop that shares no code with the reader."""
    pixels = pixels.copy()
    height, width = pixels.shape[:2]
    if layout.order == "rows":
        places = ((y, x) for y in range(height) for x in range(width))
    else:
        places = ((y, x) for x in range(width) for y in range(height))
    bits = []
    for number, byte in enumerate(data):
        order = range(7, -1, -1) if layout.first_bit == "highest" else range(8)
        bits += [byte >> place & 1 for place in order]
        if layout.end_marker:
            bits.append(int(number == len(data) - 1))
    size = 9 if layout.end_marker else 8
    slots = (
        (y, x, "RGBA".index(c), p)
        for y, x in places
        for c in layout.channels
        for p in layout.planes
    )
    for _ in range(skip * size):
        next(slots)
    for bit, (y, x, channel, plane) in zip(bits, slots, strict=False):
        value = int(pixels[y, x, channel])
        pixels[y, x, channel] = value & ~(1 << plane) | bit << plane
    return pixels


def opened(pixels):
    return load_png(png_bytes(pixels))


def refused(code, call):
    with pytest.raises(StegomineError) as error:
        call()
    assert error.value.code == code


@pytest.mark.parametrize("layout", list(layouts(True)), ids=describe_layout)
def test_every_searched_layout_returns_the_exact_bytes(layout):
    pixels = store(noise(67, 101, 4), DATA, layout)
    assert RawReader(opened(pixels), layout).read(0, len(DATA)) == DATA


CHANNEL_ORDERS = ["".join(p) for n in range(1, 5) for p in permutations("RGBA", n)]


@pytest.mark.parametrize("channels", CHANNEL_ORDERS)
def test_every_channel_order(channels):
    layout = Layout(channels, (3, 0, 5), "columns", "lowest")
    pixels = store(noise(43, 61, 4), DATA[:200], layout, skip=5)
    assert RawReader(opened(pixels), layout).read(5, 200) == DATA[:200]


PLANE_ORDERS = [
    *permutations(range(8), 1),
    *permutations(range(8), 2),
    tuple(range(8)),
    (7, 0, 6, 1, 5),
    (4, 2, 0, 6),
    (6, 5, 4, 3, 2, 1, 0),
]


@pytest.mark.parametrize("planes", PLANE_ORDERS, ids=str)
def test_every_plane_order(planes):
    for end_marker, first_bit in product((False, True), ("highest", "lowest")):
        layout = Layout("GB", planes, "rows", first_bit, end_marker)
        pixels = store(noise(50, 40), DATA[:90], layout)
        data = RawReader(opened(pixels), layout).read(0, 90)
        assert data == DATA[:90]


@pytest.mark.parametrize("step", [1, 7, 64])
@pytest.mark.parametrize("layout", [Layout("RGB", (2, 0)), Layout("RGB", (0,), end_marker=True)])
def test_steps_do_not_change_the_result(monkeypatch, layout, step):
    pixels = store(noise(80, 60), DATA, layout)
    monkeypatch.setattr(raw, "STEP", step)
    reader = RawReader(opened(pixels), layout)
    assert reader.read(0, len(DATA)) == DATA
    assert reader.read(100, 33) == DATA[100:133]


def test_the_end_marker_gives_the_exact_length():
    layout = Layout(end_marker=True)
    reader = RawReader(opened(store(noise(), TEXT, layout)), layout)
    assert reader.read(0, reader.capacity) == TEXT


@pytest.mark.parametrize("planes", [(0,), (1, 0), (5, 2), (3, 2, 1, 0)])
@pytest.mark.parametrize("channels", ["RGB", "G", "RB"])
def test_scattered_order_of_stegomine(planes, channels):
    """The stored body of an unencrypted payload ends with its content and a digest."""
    payload = Payload(PayloadType.TEXT, TEXT)
    settings = EmbedSettings(channels, scattered=True, planes=planes)
    pixels = embed(noise(90, 70), payload, settings, seed=bytes(range(8)))
    header = detect(pixels).headers[0]
    layout = Layout(channels, planes, seed=header.seed)
    data = RawReader(opened(pixels), layout).read(0, header.body_length)
    assert data.endswith(TEXT)
    assert header.pack() == RawReader(opened(pixels), Layout(channels, planes)).read(
        0, HEADER_BYTES
    )


def test_capacity_and_end_of_the_image():
    reader = RawReader(opened(noise(5, 3)), Layout("RGB", (0,)))
    assert reader.capacity == 45 // 8
    assert len(reader.read(0, 10**9)) == 5
    assert len(reader.read(4, 100)) == 1
    refused("outside_layout", lambda: reader.read(5, 1))
    assert RawReader(opened(noise(5, 3)), Layout(end_marker=True)).capacity == 5
    tiny = RawReader(opened(noise(1, 1)), Layout("R", (0,)))
    refused("outside_layout", lambda: tiny.read(0, 1))
    scattered = RawReader(opened(noise(5, 3)), Layout(seed=bytes(8)))
    assert scattered.capacity == 0


@pytest.mark.parametrize(
    ("options", "code"),
    [
        ({"channels": ""}, "invalid_channels"),
        ({"channels": "RR"}, "invalid_channels"),
        ({"channels": "RGX"}, "invalid_channels"),
        ({"planes": ()}, "invalid_planes"),
        ({"planes": (0, 0)}, "invalid_planes"),
        ({"planes": (8,)}, "invalid_planes"),
        ({"planes": (-1,)}, "invalid_planes"),
        ({"seed": b"short"}, "invalid_seed"),
    ],
)
def test_impossible_layouts(options, code):
    refused(code, lambda: Layout(**options))


def test_alpha_needs_a_transparent_image():
    refused("no_transparency", lambda: RawReader(opened(noise()), Layout("A")))


# Recognizing content


def archive(method=zipfile.ZIP_DEFLATED, size=3000):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", method) as target:
        target.writestr("a.txt", b"hello " * size)
        target.writestr("b.bin", DATA)
    return output.getvalue()


def gzipped(data):
    packer = zlib.compressobj(wbits=31)
    return packer.compress(data) + packer.flush()


FILES = {
    "ZIP archive or Office document": archive(),
    "PNG image": png_bytes(noise(20, 20)),
    "gzip data": gzipped(DATA),
}


@pytest.mark.parametrize("name", FILES)
def test_complete_files_are_confirmed_with_their_exact_size(name):
    data = FILES[name]
    found = identify(data + DATA)
    assert (found.kind, found.name, found.length) == ("complete", name, len(data))
    for broken in (data[:-9], data[:60] + bytes([data[60] ^ 255]) + data[61:]):
        found = identify(broken + bytes(100))
        assert (found.kind, found.name, found.length) == ("signature", name, None)


def test_checks_of_complete_files_are_limited(monkeypatch):
    monkeypatch.setattr(content, "MAX_EXPANDED", 1_000_000)
    for data in (archive(size=400_000), gzipped(bytes(5_000_000))):
        assert identify(data).kind == "signature"
    assert identify(archive(zipfile.ZIP_LZMA)).kind == "signature"
    monkeypatch.setattr(content, "MAX_ARCHIVE_ENTRIES", 1)
    assert identify(archive()).kind == "signature"


PROGRAM = b"MZ" + bytes(58) + (128).to_bytes(4, "little") + bytes(64) + b"PE\0\0" + bytes(20)


@pytest.mark.parametrize(
    ("data", "name"),
    [
        (b"%PDF-1.7 ...", "PDF document"),
        (b"\xff\xd8\xff\xe0\0\x10JFIF\0", "JPEG image"),
        (b"\xff\xd8\xff\xe1\x12\x34Exif\0", "JPEG image"),
        (b"\xff\xd8\xff\xdb\0\x43\0", "JPEG image"),
        (b"\xff\xd8\xff\xe0\x9f\x02....", None),
        (b"\xff\xd8\xff", None),
        (PROGRAM, "Windows program"),
        (b"MZ" + DATA[:200], None),
        (b"MZ", None),
        (b"\x1f\x8b\x08\0" + bytes(9), "gzip data"),
        (b"\x1f\x8b\x07\0", None),
        (b"\x1f\x8b", None),
        (b"GIF89a", "GIF image"),
        (b"\x7fELF", "Linux program"),
        (b"", None),
    ],
)
def test_signatures(data, name):
    assert recognize_strictly(data) == name


@pytest.mark.parametrize(
    ("data", "length"),
    [
        (TEXT + b"\0\xff", len(TEXT)),
        (b"54:" + TEXT + b"\x88", len(TEXT) + 3),
        (b"line one\r\nline two\n\xff", 19),
        (b"short text\0", 10),
        (b"xq7f\0", None),
        (b"xqzj kvwq\0", None),
        (b"U" * 400, None),
        (b"PUUUPUUUPUUUP]UWP]UTPYUVPaUVPUUU", None),
        (DATA, None),
        (b"", None),
    ],
)
def test_text(data, length):
    found = identify(data)
    assert (found.kind, found.length) == ("text" if length else "unknown", length)


SAMPLES = {
    "JSON": b'{"user":"alice","id":42,"ok":true}',
    "cut JSON": b'{"user": {"name": "alice", "roles": ["admin", "edi',
    "Python": b"def main(path):\n    return open(path)",
    "C": b"for (int i = 0; i < size; i++) {",
    "CSV": b"name,age,city\nanna,31,Oslo\nben,28,Rome\n",
    "Russian": "Встреча в девять часов".encode(),
    "Chinese": "明天早上九点在北门见面".encode(),
    "Arabic": "اللقاء عند البوابة الشمالية".encode(),
    "French": "Rendez-vous à neuf heures près du café".encode(),
}


@pytest.mark.parametrize("name", SAMPLES)
@pytest.mark.parametrize("plane", [0, 3, 6])
def test_search_finds_short_texts_of_many_kinds_in_every_plane(name, plane):
    text = SAMPLES[name]
    (hit, *_) = search(opened(store(noise(67, 101, 4), text + b"\0", Layout(planes=(plane,)))))
    assert (hit.layout.planes, hit.offset, hit.content.kind) == ((plane,), 0, "text")
    assert hit.content.length == len(text)
    assert hit.content.name == ("JSON data" if name == "JSON" else "Readable text")
    shown = "".join(char if char.isprintable() else "." for char in text.decode())
    assert hit.preview.startswith(shown[:15])


@pytest.mark.parametrize("planes", [(0,), (4,)])
def test_encoded_text_counts_only_in_low_planes(planes):
    for text in (b"TWVldCBhdCB0aGUgbm9ydGggZ2F0ZQ==", b"9f3c07e1d8a25b46c0ff1b7e"):
        data = store(noise(67, 101, 4), text + b"\0", Layout(planes=planes))
        assert len(search(opened(data))) == (1 if planes == (0,) else 0)


@pytest.mark.parametrize(
    ("data", "name", "length"),
    [
        (b'{"id":7}\0\xff', "JSON data", 8),
        (b'[1, 2, "three"] and more words', "JSON data", 15),
        (b"[[[[[[[[[[[[", None, None),
        (b"[" * 100_000, None, None),
        (b"{}          ", None, None),
        (b'{"a":' + b"9" * 9000 + b"}", None, None),
        (b"[0,0,0,0,0,0]", None, None),
    ],
)
def test_whole_json_is_named(data, name, length):
    found = identify(data)
    assert found.kind == ("text" if name else "unknown")
    assert (found.name, found.length) == (name, length)


def test_mixed_scripts_and_control_characters_are_not_text():
    for data in ("Ж中あبअ가", "\u202eabc", "\u0085\u0086", "Ж" * 40):
        assert identify(data.encode()).kind == "unknown"
    # An override of the writing direction could show another text than the bytes hold.
    assert content.readable_start("abc\u202edef".encode()) == "abc"
    assert content.readable_start(b"ab\xed\xa0\x80") == "ab"


def test_a_text_that_is_longer_than_the_sample():
    text = ("Встреча у северных ворот в девять часов. " * 20).encode()
    for prefix in (b"", len(text).to_bytes(4, "big")):
        (hit, *_) = search(opened(store(noise(80, 90, 4), prefix + text + b"\0", Layout())))
        assert (hit.offset, hit.content.length) == (len(prefix), len(text))


def test_the_score_table_is_complete():
    table, places = content.pair_table()
    assert table.shape == (98, 98)
    assert table[places[ord("t")], places[ord("h")]] > 3 > 0 > table[places[ord("q")], places[122]]
    assert content.text_score("the") == 0
    assert content.text_score("ababababababab") < content.SCORE_SUPPORT


@pytest.mark.parametrize("text", [b"TWVldCBhdCBub29uLg==", b"9f3c07e1d8a25b46c0ff"])
def test_readable_bytes_behind_encoded_text_do_not_hide_it(text):
    assert identify(text + b"~}\0\xff").kind == "text"
    assert content.text_length(text + b"~}\0\xff", encoded=False) == 0


# The search


@pytest.mark.parametrize(
    "layout", [item for item in layouts(True) if item.planes in {(0,), (1, 0)}], ids=describe_layout
)
def test_search_finds_text_in_every_low_layout(layout):
    image = opened(store(noise(67, 101, 4), TEXT + b"\0", layout))
    (hit, *_) = search(image)
    # Some layouts are two names for the same order of bits, so the first of them is reported.
    assert RawReader(image, hit.layout).read(0, len(TEXT)) == TEXT
    assert (hit.offset, hit.content.kind) == (0, "text")
    assert hit.content.length == len(TEXT)
    assert hit.preview.startswith("Meet at the north gate")


@pytest.mark.parametrize("prefix", [b"", b"\0\0\2\7", b"12345678"])
@pytest.mark.parametrize("planes", [(0,), (7,), (3, 2, 1, 0), (7, 6, 5, 4, 3, 2, 1, 0)])
def test_search_confirms_complete_files(planes, prefix):
    data = FILES["PNG image"]
    layout = Layout("BGR", planes, "columns", "lowest")
    (hit,) = search(opened(store(noise(150, 170), prefix + data, layout)))
    assert (hit.layout, hit.offset) == (layout, len(prefix))
    assert (hit.content.kind, hit.content.length) == ("complete", len(data))


@pytest.mark.parametrize("order", ["big", "little"])
def test_text_with_its_size_in_front(order):
    message = b"Gate nine"
    data = len(message).to_bytes(4, order) + message
    (hit,) = search(opened(store(noise(), data, Layout())))
    assert (hit.offset, hit.content.length, hit.preview[:9]) == (4, 9, "Gate nine")


def test_search_in_pictures_without_data():
    flat = np.full((60, 60, 4), 0x55, dtype=np.uint8)
    for pixels in (noise(), photo(), flat, noise(1, 1), noise(3, 2, 4)):
        assert search(opened(pixels)) == ()


def test_gray_pictures_give_one_hit():
    gray = np.repeat(store(noise(80, 60), TEXT + b"\0", Layout("R"))[:, :, :1], 3, axis=2)
    assert len(search(opened(gray))) == 1


def test_findings_and_summary():
    hidden = analyze(opened(store(noise(80, 60), TEXT + b"\0", Layout())))
    finding = next(f for f in hidden.findings if f.id == "readable_layouts")
    assert finding.level == hidden.summary.level == "suspected"
    assert finding.measured == "RGB, plane 0, rows, highest bit first: readable text, 54 bytes"
    clean = analyze(opened(noise(80, 60)))
    assert next(f for f in clean.findings if f.id == "readable_layouts").level == "ordinary"
    assert clean.layouts == ()


def test_stegomine_payloads_are_not_reported_twice():
    pixels = embed(noise(80, 60), Payload(PayloadType.TEXT, TEXT), EmbedSettings())
    assert search(opened(pixels)) == ()


def test_reading_is_limited(monkeypatch):
    monkeypatch.setattr(config, "MAX_RAW_BYTES", 100)
    data = FILES["PNG image"]
    (hit,) = search(opened(store(noise(150, 170), data, Layout())))
    assert hit.content.kind == "signature"


@pytest.mark.parametrize(
    ("name", "start", "marker"),
    [("stegano-3.0.0.png", b"54:", False), ("stepic-0.5.0.png", b"", True)],
)
def test_images_made_with_other_programs(name, start, marker):
    image = load_png((Path(__file__).parent / "data" / name).read_bytes())
    (hit,) = search(image)
    assert hit.layout == Layout(end_marker=marker)
    size = len(start + TEXT)
    data = RawReader(image, hit.layout).read(0, RawReader(image, hit.layout).capacity)
    assert data[:size] == start + TEXT
    assert not marker or data == TEXT
    assert hit.content.length >= size


def test_large_texts_need_little_memory():
    megabyte = 1024 * 1024
    for unit, name in ((b"the cat sat on ", "Readable text"), (b'{"a":1},', None)):
        data = (b"[" if name is None else b"") + unit * (4 * megabyte // len(unit))
        tracemalloc.start()
        found = identify(data)
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        assert found.name == name
        assert peak < 80 * megabyte


def test_only_the_start_of_long_json_is_parsed():
    short = b"[" + b"12," * 100 + b"3]"
    assert identify(short).name == "JSON data"
    # A longer file is still found as text when its characters look like it.
    entry = b'{"name": "alice", "city": "Rome", "age": 31},\n'
    long = b"[" + entry * (content.JSON_MAXIMUM // len(entry) + 5) + b"{}]"
    assert (identify(long).name, identify(long).length) == ("Readable text", len(long))
