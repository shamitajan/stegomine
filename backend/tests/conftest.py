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
