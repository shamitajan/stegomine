"""Hide, detect and extract STEGOMINE payloads in decoded pixels."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

import numpy as np

from .. import config
from ..core.filenames import safe_filename
from ..crypto import cipher
from ..errors import StegomineError
from . import container, lsb
from .container import DIGEST_BYTES, HEADER_BYTES, Header, Payload, PayloadType

CHANNELS = "RGB"


@dataclass(frozen=True)
class EmbedSettings:
    channels: str = "RGB"
    bits: int = 1
    scattered: bool = False

    def __post_init__(self) -> None:
        ordered = "".join(name for name in CHANNELS if name in self.channels)
        if not ordered or ordered != self.channels:
            raise StegomineError(
                "invalid_channels", "Choose one or more of the R, G and B channels.", 422
            )
        if not 1 <= self.bits <= 4:
            raise StegomineError("invalid_bits", "Use 1 to 4 bits per channel.", 422)

    @property
    def mask(self) -> int:
        return sum(1 << CHANNELS.index(name) for name in self.channels)

    @property
    def indexes(self) -> list[int]:
        return [CHANNELS.index(name) for name in self.channels]

    @classmethod
    def from_header(cls, header: Header) -> EmbedSettings:
        names = "".join(CHANNELS[i] for i in range(3) if header.channel_mask >> i & 1)
        return cls(names, header.bits, header.scattered)


@dataclass(frozen=True)
class Capacity:
    """All sizes are in bytes. `maximum` is the largest payload content that fits."""

    maximum: int
    overhead: int
    total: int


@dataclass(frozen=True)
class Detection:
    headers: tuple[Header, ...]
    damaged: bool
    unsupported_version: int | None = None


def _body_region(sample_count: int, bits: int) -> tuple[int, int]:
    start = lsb.samples_needed(HEADER_BYTES, bits)
    return start, max(0, sample_count - start)


def capacity(
    pixel_count: int, settings: EmbedSettings, *, encrypted: bool, filename: str = ""
) -> Capacity:
    samples = pixel_count * len(settings.channels)
    _, body_samples = _body_region(samples, settings.bits)
    name_bytes = len(filename.encode("utf-8"))
    body_overhead = DIGEST_BYTES + container.body_size(0, name_bytes, encrypted)
    room = body_samples * settings.bits // 8 - body_overhead
    return Capacity(
        maximum=max(0, room),
        overhead=HEADER_BYTES + body_overhead,
        total=samples * settings.bits // 8,
    )


def embed(
    rgb: np.ndarray,
    payload: Payload,
    settings: EmbedSettings,
    password: str | None = None,
    **build_options,
) -> np.ndarray:
    """Return a new pixel array. The input array is never changed."""
    if payload.type is PayloadType.FILE:
        payload = Payload(payload.type, payload.content, safe_filename(payload.filename))
    elif payload.filename:
        raise ValueError("text payloads have no filename")
    if len(payload.content) > config.MAX_PAYLOAD_BYTES:
        raise StegomineError(
            "payload_too_large",
            "The payload is too large.",
            413,
            limit_bytes=config.MAX_PAYLOAD_BYTES,
        )
    if password is not None:
        cipher.check_new_password(password)

    pixel_count = rgb.shape[0] * rgb.shape[1]
    available = capacity(
        pixel_count, settings, encrypted=password is not None, filename=payload.filename
    )
    # A maximum of 0 can mean that not even an empty payload fits, so check the exact size.
    if not _fits(pixel_count, settings, payload, encrypted=password is not None):
        raise StegomineError(
            "capacity_exceeded",
            "The payload does not fit in this image with these settings.",
            422,
            payload_bytes=len(payload.content),
            maximum_bytes=available.maximum,
        )

    _, packed, sealed = container.build(
        payload,
        channel_mask=settings.mask,
        bits=settings.bits,
        scattered=settings.scattered,
        password=password,
        **build_options,
    )
    samples = rgb[:, :, settings.indexes].reshape(-1)
    start, size = _body_region(len(samples), settings.bits)
    lsb.write(samples, packed, settings.bits, lsb.Placement(0, start, None))
    seed = packed[16:24] if settings.scattered else None
    lsb.write(samples, sealed, settings.bits, lsb.Placement(start, size, seed))

    result = np.array(rgb, dtype=np.uint8, copy=True)
    result[:, :, settings.indexes] = samples.reshape(*rgb.shape[:2], len(settings.channels))
    return result


def _fits(pixel_count: int, settings: EmbedSettings, payload: Payload, *, encrypted: bool) -> bool:
    _, room = _body_region(pixel_count * len(settings.channels), settings.bits)
    body = container.body_size(
        len(payload.content), len(payload.filename.encode("utf-8")), encrypted
    )
    return lsb.samples_needed(body + DIGEST_BYTES, settings.bits) <= room


def detect(rgb: np.ndarray) -> Detection:
    """Look for a valid header under every channel and bit-depth combination."""
    pixel_count = rgb.shape[0] * rgb.shape[1]
    start_of_image = rgb.reshape(-1, 3)[: HEADER_BYTES * 8]
    headers: list[Header] = []
    damaged = False
    unsupported: int | None = None
    for bits, mask in product(range(1, 5), range(7, 0, -1)):
        indexes = [i for i in range(3) if mask >> i & 1]
        needed = lsb.samples_needed(HEADER_BYTES, bits)
        samples = start_of_image[:, indexes].reshape(-1)
        if len(samples) < needed:
            continue
        raw = lsb.read(samples, HEADER_BYTES, bits, lsb.Placement(0, needed, None))
        try:
            header = Header.unpack(raw)
        except container.HeaderDamaged:
            damaged = True
            continue
        except container.UnsupportedVersion as error:
            unsupported = error.version
            continue
        if header is None:
            continue
        _, room = _body_region(pixel_count * len(indexes), bits)
        length = lsb.samples_needed(header.body_length + DIGEST_BYTES, bits)
        if header.channel_mask != mask or header.bits != bits or length > room:
            damaged = True
            continue
        headers.append(header)
    return Detection(tuple(headers), damaged, unsupported)


def extract(rgb: np.ndarray, password: str | None = None, index: int = 0) -> tuple[Header, Payload]:
    found = detect(rgb)
    if not found.headers:
        if found.unsupported_version is not None:
            raise StegomineError(
                "unsupported_version",
                "The payload was made by a different version of STEGOMINE.",
                422,
                version=found.unsupported_version,
            )
        if found.damaged:
            raise container.corrupted()
        raise StegomineError(
            "no_payload_found", "No STEGOMINE payload was found in this image.", 404
        )
    if not 0 <= index < len(found.headers):
        raise StegomineError("no_payload_found", "That payload does not exist.", 404)
    header = found.headers[index]
    settings = EmbedSettings.from_header(header)
    samples = rgb[:, :, settings.indexes].reshape(-1)
    start, size = _body_region(len(samples), settings.bits)
    placement = lsb.Placement(start, size, header.seed if header.scattered else None)
    sealed = lsb.read(samples, header.body_length + DIGEST_BYTES, settings.bits, placement)
    return header, container.open_body(header, sealed, password)
