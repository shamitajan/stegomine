import numpy as np
import pytest
from conftest import chunk, noise, png_bytes, raw_png, with_chunks
from PIL import Image

from stegomine import config
from stegomine.core.filenames import safe_filename
from stegomine.core.image import encode_png, load_png
from stegomine.errors import StegomineError


def fails_with(code, data):
    with pytest.raises(StegomineError) as error:
        load_png(data)
    assert error.value.code == code


def test_loads_rgb_exactly(cover):
    image = load_png(png_bytes(cover))
    assert np.array_equal(image.rgb, cover)
    assert image.alpha is None
    assert not image.converted_to_rgb
    with pytest.raises(ValueError):
        image.rgb[0, 0, 0] = 1


def test_alpha_and_hidden_colors_survive_encoding():
    pixels = noise(channels=4)
    pixels[:10, :, 3] = 0
    source = load_png(png_bytes(pixels))
    again = load_png(encode_png(source.rgb, source))
    assert np.array_equal(again.rgb, pixels[:, :, :3])
    assert np.array_equal(again.alpha, pixels[:, :, 3])


@pytest.mark.parametrize("mode", ["L", "LA", "P", "1"])
def test_other_color_modes_convert_to_rgb(mode):
    original = Image.fromarray(noise()).convert(mode)
    image = load_png(_save(original))
    assert image.converted_to_rgb
    assert np.array_equal(image.rgb, np.array(original.convert("RGB")))


def _save(image):
    import io

    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_display_chunks_are_kept_and_text_is_dropped():
    gamma = chunk(b"gAMA", (45455).to_bytes(4, "big"))
    text = chunk(b"tEXt", b"Author\0someone")
    source = load_png(raw_png(1, 1, 8, 2, b"\0\1\2\3", gamma + text))
    result = load_png(encode_png(source.rgb, source))
    assert "gAMA" in result.structure.chunk_types
    assert "tEXt" not in result.structure.chunk_types


def test_trailing_bytes_are_counted(cover):
    assert load_png(png_bytes(cover) + b"extra").structure.trailing_bytes == 5


def test_rejects_16_bit():
    fails_with("unsupported_png", raw_png(1, 1, 16, 2, b"\0\1\2\3\4\5\6"))


def test_rejects_animation():
    control = chunk(b"acTL", b"\0\0\0\1\0\0\0\0")
    fails_with("unsupported_png", raw_png(1, 1, 8, 2, b"\0\1\2\3", control))


@pytest.mark.parametrize("data", [b"\xff\xd8\xff\xe0jpeg", b"GIF89a", b"plain text", b"\x89PNG"])
def test_rejects_other_formats(data):
    fails_with("unsupported_format", data)


def test_rejects_empty():
    fails_with("empty_file", b"")


def test_rejects_truncation_at_any_point(cover):
    data = png_bytes(cover)
    for length in range(8, len(data), 97):
        fails_with("invalid_png", data[:length])


def test_rejects_changed_byte_in_pixels(cover):
    data = bytearray(png_bytes(cover))
    data[len(data) // 2] ^= 1
    fails_with("invalid_png", bytes(data))


def test_rejects_too_little_pixel_data():
    fails_with("invalid_png", raw_png(50, 50, 8, 2, b"\0\1\2\3"))


def test_rejects_huge_dimensions_before_decoding():
    fails_with("image_too_large", raw_png(60_000, 60_000, 8, 2, b"\0"))


def test_rejects_large_file(monkeypatch, cover):
    monkeypatch.setattr(config, "MAX_IMAGE_BYTES", 100)
    fails_with("image_too_large", png_bytes(cover))


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("report.pdf", "report.pdf"),
        ("../../etc/passwd", "passwd"),
        ("C:\\temp\\evil.exe", "evil.exe"),
        ("..", "payload.bin"),
        ("", "payload.bin"),
        (None, "payload.bin"),
        ("a\r\nSet-Cookie: x", "aSet-Cookie_ x"),
        ("invoice\u202efdp.exe", "invoicefdp.exe"),
        ("CON.txt", "_CON.txt"),
        ("परीक्षा.txt", "परीक्षा.txt"),
    ],
)
def test_safe_filename(given, expected):
    assert safe_filename(given) == expected


def test_safe_filename_limits_length_and_keeps_extension():
    name = safe_filename("é" * 500 + ".pdf")
    assert len(name.encode()) <= 200
    assert name.endswith(".pdf")


def test_damaged_metadata_does_not_stop_the_picture_from_opening():
    pixels = noise()
    png = with_chunks(png_bytes(pixels), (b"gAMA", b"\0"), (b"iCCP", b"bad"), (b"zTXt", b"bad"))
    image = load_png(png)
    assert np.array_equal(image.rgb, pixels)
    assert image.data == png
