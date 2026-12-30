import io
import struct
import zlib

import numpy as np
import pytest
from PIL import Image

PASSWORD = "correct horse battery"


def noise(width=64, height=48, channels=3, seed=7):
    return np.random.default_rng(seed).integers(0, 256, (height, width, channels), dtype=np.uint8)


def png_bytes(pixels, **save_options):
    output = io.BytesIO()
    Image.fromarray(pixels).save(output, format="PNG", **save_options)
    return output.getvalue()


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def raw_png(width, height, bit_depth, color_type, scanlines, extra=b""):
    header = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + extra
        + chunk(b"IDAT", zlib.compress(scanlines))
        + chunk(b"IEND", b"")
    )


@pytest.fixture
def cover():
    return noise()


def photo(width=320, height=240, seed=3):
    """A smooth scene with mild sensor-like noise, closer to a photograph than pure noise."""
    y, x = np.mgrid[0:height, 0:width]
    scene = np.stack(
        [
            120 + 60 * np.sin(x / 41) + 30 * np.cos(y / 23),
            110 + 50 * np.sin((x + y) / 53),
            130 + 70 * np.cos(x / 67) * np.sin(y / 37),
        ],
        axis=2,
    )
    grain = np.random.default_rng(seed).normal(0, 1.2, scene.shape)
    return np.clip(np.round(scene + grain), 0, 255).astype(np.uint8)


def from_jpeg(pixels, quality=90, subsampling=2):
    """The same picture after saving it as JPEG and opening it again."""
    output = io.BytesIO()
    Image.fromarray(pixels).save(output, "JPEG", quality=quality, subsampling=subsampling)
    return np.asarray(Image.open(output)).copy()


def with_chunks(png, *chunks):
    """Insert chunks directly after the image header."""
    return png[:33] + b"".join(chunk(kind, data) for kind, data in chunks) + png[33:]
