import struct
import zlib

import pytest
from conftest import noise, png_bytes, with_chunks
from PIL import Image

from stegomine.analysis import metadata
from stegomine.analysis.metadata import inspect
from stegomine.core.image import load_png


def read(*chunks, trailing=b""):
    return inspect(load_png(with_chunks(png_bytes(noise()), *chunks) + trailing))


def only(result):
    (entry,) = result.entries
    return entry


def test_plain_image():
    result = read()
    assert [chunk.kind for chunk in result.chunks] == ["IHDR", "IDAT", "IEND"]
    assert result.entries == ()
    assert result.trailing is None
    assert result.unknown_chunks == ()


def test_chunks_are_counted_and_unknown_ones_named():
    result = read((b"stEg", b"12345"), (b"stEg", b"678"))
    (unknown,) = result.unknown_chunks
    assert (unknown.kind, unknown.count, unknown.total_bytes) == ("stEg", 2, 8)


@pytest.mark.parametrize(
    ("kind", "data", "name", "value"),
    [
        (b"tEXt", b"Author\0Zo\xeb", "Author", "Zoë"),
        (b"zTXt", b"Note\0\0" + zlib.compress(b"packed"), "Note", "packed"),
        (b"iTXt", b"Title\0\0\0hi\0\0" + "शीर्षक".encode(), "Title", "शीर्षक"),
        (b"iTXt", b"Title\0\1\0\0\0" + zlib.compress(b"small"), "Title", "small"),
        (b"tIME", struct.pack(">HBBBBB", 2024, 2, 9, 7, 5, 3), None, "2024-02-09 07:05:03 UTC"),
        (b"gAMA", struct.pack(">I", 45455), "Gamma", "0.45455"),
        (b"pHYs", struct.pack(">IIB", 2835, 2835, 1), None, "2835 × 2835 pixels per meter"),
    ],
)
def test_entries(kind, data, name, value):
    entry = only(read((kind, data)))
    assert entry.source == kind.decode()
    assert entry.value == value
    assert name is None or entry.name == name


def test_exif():
    exif = Image.Exif()
    exif[0x010F] = "Pocket Camera"
    exif.get_ifd(0x8825)[1] = "N"
    entries = {entry.name: entry.value for entry in read((b"eXIf", exif.tobytes()[6:])).entries}
    assert entries["Make"] == "Pocket Camera"
    assert entries["GPSLatitudeRef"] == "N"


@pytest.mark.parametrize(
    ("kind", "data"),
    [
        (b"zTXt", b"Note\0\0not compressed"),
        (b"iTXt", b"Title\0\0"),
        (b"tIME", b"\0"),
        (b"gAMA", b"\0\0"),
        (b"eXIf", b"MM\0*\xff\xff\xff\xff"),
        (b"eXIf", b"nonsense"),
    ],
)
def test_malformed_sections_do_not_stop_the_analysis(kind, data):
    result = read((kind, data))
    assert kind.decode() in [chunk.kind for chunk in result.chunks]


def test_compressed_text_cannot_exhaust_memory(monkeypatch):
    sizes = []
    inflate = metadata._inflate
    monkeypatch.setattr(metadata, "_inflate", lambda d: sizes.append(len(r := inflate(d))) or r)
    entry = only(read((b"zTXt", b"Bomb\0\0" + zlib.compress(b"a" * 50_000_000))))
    assert sizes == [metadata.MAX_INFLATED]
    assert (len(entry.value), entry.truncated) == (metadata.MAX_TEXT, True)


def test_control_characters_are_replaced():
    entry = only(read((b"tEXt", b"A\x1bB\0one\ntwo\x07\x9b")))
    assert (entry.name, entry.value) == ("A\ufffdB", "one\ntwo\ufffd\ufffd")


def test_entries_are_limited():
    result = read(*[(b"tEXt", b"k\0v")] * 130)
    assert (len(result.entries), result.entries_omitted) == (100, 30)


@pytest.mark.parametrize(
    ("data", "name"), [(b"PK\x03\x04rest", "ZIP archive or Office document"), (b"hello", None)]
)
def test_trailing_data(data, name):
    trailing = read(trailing=data).trailing
    assert (trailing.length, trailing.recognized_as) == (len(data), name)
    assert bytes.fromhex(trailing.preview_hex) == data


def test_trailing_preview_is_short():
    assert len(bytes.fromhex(read(trailing=b"x" * 5000).trailing.preview_hex)) == 32
