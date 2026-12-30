"""Bytes hidden in the parts of a PNG file that viewers do not show."""

import io
import struct
import zlib

import numpy as np
import pytest
from conftest import chunk, noise, png_bytes, raw_png, with_chunks
from PIL import Image

from stegomine.analysis import structure
from stegomine.analysis.analyze import analyze
from stegomine.analysis.structure import inspect_pixels, inspect_sections
from stegomine.core.image import load_png

SECRET = b"PK\x03\x04" + bytes(range(256)) * 4
FILE_CHECKS = {
    "pixel_section_bytes",
    "pixel_rows",
    "trailing_data",
    "standard_chunks",
    "unknown_chunks",
}


def scanlines(width=64, height=48, seed=7):
    return b"".join(b"\0" + row.tobytes() for row in noise(width, height, seed=seed))


def png(*idat, width=64, height=48, header=None, before=b"", after=b""):
    header = header or struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + before
        + b"".join(chunk(b"IDAT", part) for part in idat)
        + chunk(b"IEND", b"")
        + after
    )


def pixels(data):
    return inspect_pixels(load_png(data))


def notes(*chunks):
    return inspect_sections(load_png(with_chunks(png_bytes(noise()), *chunks)))


def levels(data):
    return {f.id: f.level for f in analyze(load_png(data)).findings if f.id in FILE_CHECKS}


STREAM = zlib.compress(scanlines())
TALL = zlib.compress(scanlines() + SECRET)
CASES = {
    "pixel_section_bytes": png(STREAM + SECRET),
    "pixel_rows": png(TALL),
    "trailing_data": png(STREAM, after=SECRET),
    "standard_chunks": png(STREAM, before=chunk(b"tIME", SECRET)),
    "unknown_chunks": png(STREAM, before=chunk(b"stEg", SECRET)),
}


@pytest.mark.parametrize("place", CASES)
def test_each_hiding_place_raises_only_its_own_finding(place):
    found = levels(CASES[place])
    assert set(found) == FILE_CHECKS
    assert {name for name, level in found.items() if level != "ordinary"} == {place}
    assert found[place] == "suspected"
    finding = next(f for f in analyze(load_png(CASES[place])).findings if f.id == place)
    assert "1,028 bytes" in finding.measured


def test_an_ordinary_file_raises_none_of_them():
    assert set(levels(png(STREAM)).values()) == {"ordinary"}


@pytest.mark.parametrize(
    "parts",
    [
        (STREAM + SECRET,),
        (STREAM, SECRET),
        (STREAM[:-2], STREAM[-2:] + SECRET[:3], b"", SECRET[3:]),
        tuple(bytes([byte]) for byte in STREAM + SECRET),
    ],
    ids=["one section", "own section", "split end", "one byte each"],
)
def test_bytes_behind_the_compressed_pixels(parts):
    found = pixels(png(*parts))
    assert found.after_stream.length == len(SECRET)
    assert found.after_stream.recognized_as == "ZIP archive or Office document"
    assert bytes.fromhex(found.after_stream.preview_hex) == SECRET[:32]
    assert (found.after_rows, found.problem) == (None, None)


def test_data_below_the_last_row():
    found = pixels(png(TALL[:100], TALL[100:]))
    assert found.after_rows.length == len(SECRET)
    assert found.after_rows.complete
    assert bytes.fromhex(found.after_rows.preview_hex) == SECRET[:32]
    assert found.extra_rows == pytest.approx(len(SECRET) / (1 + 64 * 3))
    assert found.after_stream is None


def test_a_lowered_height_is_noticed():
    full = zlib.compress(scanlines(64, 48))
    found = pixels(png(full, height=40))
    assert found.extra_rows == 8


def test_both_places_at_once():
    found = pixels(png(TALL + SECRET[:9]))
    assert (found.after_rows.length, found.after_stream.length) == (len(SECRET), 9)


@pytest.mark.parametrize("size", [(64, 48), (1, 1), (5, 3), (4, 9), (3, 1), (33, 17)])
@pytest.mark.parametrize("mode", ["1", "L", "P", "LA", "RGB", "RGBA"])
def test_expected_size_matches_real_files(mode, size):
    output = io.BytesIO()
    Image.fromarray(noise(*size)).convert(mode).save(output, format="PNG")
    found = pixels(output.getvalue())
    assert (found.after_rows, found.after_stream, found.problem) == (None, None, None)
    data = output.getvalue()
    image = load_png(data)
    joined = b"".join(
        data[c.offset : c.offset + c.length] for c in image.structure.chunks if c.kind == "IDAT"
    )
    assert structure.expected_bytes(image.structure)[0] == len(zlib.decompress(joined))


def interlaced(width, height, extra=b""):
    values = noise(width, height)
    data = b""
    for x, y, across, down in structure.PASSES:
        for row in values[y::down, x::across]:
            if row.size:
                data += b"\0" + row.tobytes()
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 1)
    return values, png(zlib.compress(data + extra), header=header)


@pytest.mark.parametrize("size", [(64, 48), (1, 1), (5, 3), (4, 9), (3, 1), (33, 17)])
def test_interlaced_files(size):
    values, data = interlaced(*size)
    assert np.array_equal(load_png(data).rgb, values)
    assert pixels(data).after_rows is None
    assert pixels(interlaced(*size, extra=b"hidden")[1]).after_rows.length == 6


def test_expansion_is_limited(monkeypatch):
    monkeypatch.setattr(structure, "MAX_EXTRA_ROWS", 1_000_000)
    bomb = zlib.compress(scanlines() + bytes(200_000_000))
    found = pixels(png(bomb))
    assert 1_000_000 < found.after_rows.length < 1_200_000
    assert not found.after_rows.complete
    finding = next(f for f in analyze(load_png(png(bomb))).findings if f.id == "pixel_rows")
    assert finding.measured.startswith("More than 1,0")
    assert levels(png(bomb))["pixel_section_bytes"] == "no_result"


def test_pixels_without_a_proper_end_are_reported_as_not_checked():
    unfinished = zlib.compressobj()
    data = unfinished.compress(scanlines()) + unfinished.flush(zlib.Z_SYNC_FLUSH)
    found = levels(png(data))
    assert found["pixel_section_bytes"] == found["pixel_rows"] == "no_result"


def test_wrong_checksum_of_the_pixels_does_not_stop_the_analysis():
    try:
        image = load_png(png(STREAM[:-4] + b"\0\0\0\0"))
    except Exception as error:
        assert getattr(error, "code", None) == "invalid_png"  # The decoder may refuse it.
    else:
        assert inspect_pixels(image).problem


def profile(size=200, extra=b""):
    body = struct.pack(">I", size) + bytes(32) + b"acsp"
    return body + bytes(size - len(body)) + extra


@pytest.mark.parametrize(
    ("kind", "data", "text", "length"),
    [
        (b"tEXt", b"Note\0" + SECRET, "Text that is not readable", 1028),
        (b"zTXt", b"Note\0\0" + zlib.compress(SECRET), "Text that is not readable", 1028),
        (b"zTXt", b"Note\0\0" + zlib.compress(b"hi") + SECRET, "Bytes behind the compressed", 1028),
        (b"zTXt", b"Note\0\0" + SECRET, "Marked as compressed text", 1028),
        (b"iTXt", b"Note\0\0\0\0\0" + SECRET, "Text that is not readable", 1028),
        (b"iTXt", b"Note\0\1\0\0\0" + zlib.compress(b"hi") + b"xyz", "Bytes behind the", 3),
        (b"iTXt", b"Note\0\0\0nothing", "Not built as", 14),
        (b"iCCP", b"P\0\0" + zlib.compress(profile()) + SECRET, "Bytes behind the color", 1028),
        (b"iCCP", b"P\0\0" + zlib.compress(profile(extra=b"abc")), "Bytes behind the end", 3),
        (b"iCCP", b"P\0\0" + zlib.compress(SECRET), "Not a color profile", 1028),
        (b"iCCP", b"P\0\0" + SECRET, "The color profile is not compressed", 1028),
        (b"eXIf", SECRET, "Not Exif data", 1028),
        (b"gAMA", bytes(5), "Wrong size", 5),
        (b"sRGB", b"", "Wrong size", 0),
        (b"bKGD", bytes(7), "Wrong size", 7),
        (b"sBIT", bytes(4), "Wrong size", 4),
        (b"hIST", bytes(4), "Wrong size", 4),
        (b"sPLT", b"P\0\x08" + bytes(7), "Wrong size", 10),
        (b"sPLT", b"", "Wrong size", 0),
        (b"PLTE", bytes(3 * 257), "Wrong size", 771),
    ],
)
def test_foreign_bytes_in_standard_sections(kind, data, text, length):
    (note,) = notes((kind, data))
    assert (note.kind, note.issue) == (kind.decode(), "foreign")
    assert note.text.startswith(text)
    assert note.extra.length == length


def test_data_in_the_end_marker():
    data = png(STREAM)[:-12] + chunk(b"IEND", SECRET)
    (note,) = inspect_sections(load_png(data))
    assert (note.kind, note.extra.length) == ("IEND", 1028)


@pytest.mark.parametrize(
    ("kind", "data"),
    [
        (b"tEXt", b"Author\0Zo\xeb"),
        (b"tEXt", b"Title\0" + "मौसम का हाल 天気予報".encode()),
        (b"tEXt", b"Note\0one\r\n\ttwo\x07"),
        (b"zTXt", b"Note\0\0" + zlib.compress(b"packed")),
        (b"iTXt", b"Title\0\0\0hi\0\0" + "शीर्षक".encode()),
        (b"iTXt", b"Title\0\1\0\0\0" + zlib.compress(b"small")),
        (b"iCCP", b"P\0\0" + zlib.compress(profile())),
        (b"eXIf", b"MM\0*\0\0\0\x08\0\0\0\0\0\0"),
        (b"sPLT", b"P\0\x08" + bytes(12)),
        (b"sPLT", b"P\0\x10" + bytes(20)),
        (b"bKGD", bytes(6)),
        (b"sBIT", bytes(3)),
        (b"PLTE", bytes(3 * 200)),
        (b"cHRM", bytes(32)),
    ],
)
def test_ordinary_sections(kind, data):
    assert notes((kind, data)) == ()


def test_palette_files_use_their_own_sizes():
    image = Image.fromarray(noise()).quantize(16)
    output = io.BytesIO()
    image.save(output, format="PNG", transparency=3)
    assert inspect_sections(load_png(output.getvalue())) == ()
    rows = b"".join(b"\0" + bytes(8) for _ in range(4))
    palette = chunk(b"PLTE", bytes(3 * 5))
    small = raw_png(16, 4, 4, 3, rows, palette + chunk(b"tRNS", bytes(6)))
    assert [note.kind for note in inspect_sections(load_png(small))] == ["tRNS"]


def test_large_and_repeated_sections_are_only_mixed():
    large = with_chunks(png_bytes(noise()), (b"tEXt", b"Workflow\0" + b"setting " * 10_000))
    repeated = with_chunks(png_bytes(noise()), *[(b"tIME", bytes(7))] * 3)
    for data, text in ((large, "80,009 bytes in total"), (repeated, "stored 3 times")):
        finding = next(f for f in analyze(load_png(data)).findings if f.id == "standard_chunks")
        assert finding.level == "mixed"
        assert text in finding.measured
        assert analyze(load_png(data)).summary.level != "suspected"


def test_split_text_is_added_up():
    (note,) = notes(*[(b"tEXt", b"a\0" + b"x" * 30_000)] * 3)
    assert (note.issue, note.kind) == ("large", "tEXt")


def test_compressed_sections_cannot_exhaust_memory():
    (note,) = notes((b"zTXt", b"Bomb\0\0" + zlib.compress(b"a" * 50_000_000)))
    assert (note.issue, note.text) == ("large", "Text that expands to more than 1 MB")
    (note,) = notes((b"iCCP", b"Bomb\0\0" + zlib.compress(bytes(50_000_000))))
    assert note.extra.length == structure.MAX_INFLATED
    assert not note.extra.complete


def test_notes_are_limited():
    assert len(notes(*[(b"gAMA", b"\0")] * 500)) == structure.MAX_NOTES + 1
