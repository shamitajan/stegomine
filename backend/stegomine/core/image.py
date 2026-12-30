"""Decode a PNG once into the pixel array that every engine shares."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

import numpy as np
from PIL import Image

from .. import config
from ..errors import StegomineError
from .png import COLOR_TYPES, PICTURE_CHUNKS, SIGNATURE, PngStructure, parse_structure

_IHDR_END = len(SIGNATURE) + 25


@dataclass(frozen=True)
class LoadedImage:
    """A validated image. `data` is the exact file; arrays are read-only."""

    data: bytes
    rgb: np.ndarray
    alpha: np.ndarray | None
    structure: PngStructure
    sha256: str

    @property
    def width(self) -> int:
        return self.structure.width

    @property
    def height(self) -> int:
        return self.structure.height

    @property
    def color_mode(self) -> str:
        return COLOR_TYPES[self.structure.color_type]

    @property
    def converted_to_rgb(self) -> bool:
        return self.structure.color_type not in (2, 6)

    @property
    def has_palette(self) -> bool:
        return self.structure.color_type == 3

    @property
    def memory_bytes(self) -> int:
        alpha = 0 if self.alpha is None else self.alpha.nbytes
        return len(self.data) + self.rgb.nbytes + alpha


def _picture_only(data: bytes, structure: PngStructure) -> bytes:
    """Drop everything that does not affect pixels.

    Damaged metadata must not stop a picture from being examined, so the decoder never
    sees it. The analysis reads metadata separately from the untouched file.
    """
    parts = [
        data[chunk.offset - 8 : chunk.offset + chunk.length + 4]
        for chunk in structure.chunks
        if chunk.kind in PICTURE_CHUNKS
    ]
    return b"".join([SIGNATURE, *parts])


def load_png(data: bytes) -> LoadedImage:
    if not data:
        raise StegomineError("empty_file", "The image file is empty.", 422)
    if len(data) > config.MAX_IMAGE_BYTES:
        raise StegomineError(
            "image_too_large",
            "The image file is too large.",
            413,
            limit_bytes=config.MAX_IMAGE_BYTES,
        )
    structure = parse_structure(data)
    # Pillow silently reduces 16-bit color to 8 bits, so the header decides.
    if structure.bit_depth == 16:
        raise StegomineError(
            "unsupported_png", "16-bit PNG images are not supported. Use 8 bits per channel.", 415
        )
    if structure.width * structure.height > config.MAX_IMAGE_PIXELS:
        raise StegomineError(
            "image_too_large",
            "The image has too many pixels.",
            413,
            width=structure.width,
            height=structure.height,
            limit_pixels=config.MAX_IMAGE_PIXELS,
        )

    try:
        with Image.open(io.BytesIO(_picture_only(data, structure)), formats=("PNG",)) as image:
            image.load()
            has_alpha = "A" in image.getbands() or "transparency" in image.info
            pixels = np.array(image.convert("RGBA" if has_alpha else "RGB"), dtype=np.uint8)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
        raise StegomineError("invalid_png", "The PNG image data is damaged.", 422) from error

    if pixels.shape[:2] != (structure.height, structure.width):
        raise StegomineError("invalid_png", "The PNG image data is damaged.", 422)
    rgb = np.ascontiguousarray(pixels[:, :, :3])
    alpha = np.ascontiguousarray(pixels[:, :, 3]) if has_alpha else None
    rgb.setflags(write=False)
    if alpha is not None:
        alpha.setflags(write=False)
    return LoadedImage(data, rgb, alpha, structure, hashlib.sha256(data).hexdigest())


def pixel_hash(rgb: np.ndarray) -> str:
    """SHA-256 of the size and RGB values.

    A file hash would also depend on the PNG compression, which differs between computers.
    """
    height, width = rgb.shape[:2]
    digest = hashlib.sha256(f"{width}x{height} RGB ".encode())
    digest.update(np.ascontiguousarray(rgb))
    return digest.hexdigest()


def encode_png(rgb: np.ndarray, source: LoadedImage) -> bytes:
    """Write a new PNG with the source's transparency and color display settings."""
    if source.alpha is None:
        image = Image.fromarray(rgb)
    else:
        image = Image.fromarray(np.dstack((rgb, source.alpha)))
    output = io.BytesIO()
    image.save(output, format="PNG", compress_level=4)
    encoded = output.getvalue()

    grayscale = source.structure.color_type in (0, 4)
    kept = [
        chunk
        for chunk in source.structure.display_chunks
        # A grayscale color profile is not valid in an RGB image.
        if not (grayscale and chunk[4:8] == b"iCCP")
    ]
    return encoded[:_IHDR_END] + b"".join(kept) + encoded[_IHDR_END:]
