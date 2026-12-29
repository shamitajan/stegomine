"""Hide, detect and extract STEGOMINE payloads in decoded pixels."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations

import numpy as np

from .. import config
from ..core.filenames import safe_filename
from ..crypto import cipher
from ..errors import StegomineError
from . import container, lsb
from .container import DIGEST_BYTES, HEADER_BYTES, MAGIC, SEED_BYTES, Header, Payload, PayloadType

CHANNELS = "RGB"
MAX_PLANES = 4

# Every set of planes that can hold data, highest plane first. The lowest bits come first
# because nearly all payloads use them.
_LOWEST = [lsb.lowest(bits) for bits in range(1, MAX_PLANES + 1)]
PLANE_SETS = _LOWEST + [
    planes
    for bits in range(1, MAX_PLANES + 1)
    for planes in combinations(range(7, -1, -1), bits)
    if planes not in _LOWEST
]
CHANNEL_MASKS = range(7, 0, -1)
MAX_HEADERS = len(PLANE_SETS) * len(CHANNEL_MASKS)

_MAGIC_BITS = np.unpackbits(np.frombuffer(MAGIC, dtype=np.uint8))
# For each plane set, where the bits of the signature are in a table with one row per sample
# and one column per plane. Comparing them all at once keeps the search fast.
_MAGIC_PLACES = np.array(
    [
        [(bit // len(planes)) * 8 + planes[bit % len(planes)] for bit in range(len(_MAGIC_BITS))]
        for planes in PLANE_SETS
    ]
)


@dataclass(frozen=True)
class EmbedSettings:
    """Where data goes. `planes` replaces `bits`, which then holds the number of planes."""

    channels: str = "RGB"
    bits: int = 1
    scattered: bool = False
    planes: tuple[int, ...] | None = None

    def __post_init__(self) -> None:
        ordered = "".join(name for name in CHANNELS if name in self.channels)
        if not ordered or ordered != self.channels:
            raise StegomineError(
                "invalid_channels", "Choose one or more of the R, G and B channels.", 422
            )
        if not 1 <= self.bits <= 4:
            raise StegomineError("invalid_bits", "Use 1 to 4 bits per channel.", 422)
        if self.planes is None:
            planes = lsb.lowest(self.bits)
        else:
            planes = tuple(sorted(self.planes, reverse=True))
            if planes not in PLANE_SETS:
                raise StegomineError(
                    "invalid_planes", "Choose 1 to 4 different bit planes from 0 to 7.", 422
                )
        object.__setattr__(self, "planes", planes)
        object.__setattr__(self, "bits", len(planes))

    @property
    def plane_mask(self) -> int:
        """The header's plane mask: 0 when the planes are simply the lowest bits."""
        if self.planes == lsb.lowest(self.bits):
            return 0
        return sum(1 << plane for plane in self.planes)

    @property
    def mask(self) -> int:
        return sum(1 << CHANNELS.index(name) for name in self.channels)

    @property
    def indexes(self) -> list[int]:
        return [CHANNELS.index(name) for name in self.channels]

    @classmethod
    def from_header(cls, header: Header) -> EmbedSettings:
        names = "".join(CHANNELS[i] for i in range(3) if header.channel_mask >> i & 1)
        return cls(names, header.bits, header.scattered, header.planes)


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
    *,
    seed: bytes | None = None,
    **build_options,
) -> np.ndarray:
    """Return a new pixel array. The input array is never changed.

    The same `seed` gives the same scattered positions. Without one, a random seed is used.
    """
    if seed is not None and (len(seed) != SEED_BYTES or not settings.scattered):
        raise StegomineError(
            "invalid_seed", "A seed has 8 bytes and needs scattered placement.", 422
        )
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

    header, packed, sealed = container.build(
        payload,
        channel_mask=settings.mask,
        bits=settings.bits,
        plane_mask=settings.plane_mask,
        seed=seed,
        scattered=settings.scattered,
        password=password,
        **build_options,
    )
    samples = rgb[:, :, settings.indexes].reshape(-1)
    start, size = _body_region(len(samples), settings.bits)
    lsb.write(samples, packed, settings.planes, lsb.Placement(0, start, None))
    order = lsb.Placement(start, size, header.seed if settings.scattered else None)
    lsb.write(samples, sealed, settings.planes, order)

    result = np.array(rgb, dtype=np.uint8, copy=True)
    result[:, :, settings.indexes] = samples.reshape(*rgb.shape[:2], len(settings.channels))
    return result


def _fits(pixel_count: int, settings: EmbedSettings, payload: Payload, *, encrypted: bool) -> bool:
    _, room = _body_region(pixel_count * len(settings.channels), settings.bits)
    body = container.body_size(
        len(payload.content), len(payload.filename.encode("utf-8")), encrypted
    )
    return lsb.samples_needed(body + DIGEST_BYTES, settings.bits) <= room


def _signatures(start_of_image: np.ndarray) -> list[tuple[tuple[int, ...], int]]:
    """Every plane set and channel mask whose first bytes are the signature."""
    matches = np.zeros((len(PLANE_SETS), len(CHANNEL_MASKS)), dtype=bool)
    for column, mask in enumerate(CHANNEL_MASKS):
        indexes = [i for i in range(3) if mask >> i & 1]
        samples = start_of_image[:, indexes].reshape(-1)[: len(_MAGIC_BITS)]
        # Tiny images may end before the signature does. The value 2 never matches a bit.
        bits = np.full((len(_MAGIC_BITS), 8), 2, dtype=np.uint8)
        bits[: len(samples)] = (samples[:, None] >> np.arange(8, dtype=np.uint8)) & 1
        matches[:, column] = (bits.reshape(-1)[_MAGIC_PLACES] == _MAGIC_BITS).all(axis=1)
    return [(PLANE_SETS[row], CHANNEL_MASKS[column]) for row, column in np.argwhere(matches)]


def detect(rgb: np.ndarray) -> Detection:
    """Look for a valid header under every combination of channels and bit planes."""
    pixel_count = rgb.shape[0] * rgb.shape[1]
    start_of_image = rgb.reshape(-1, 3)[: HEADER_BYTES * 8]
    headers: list[Header] = []
    damaged = False
    unsupported: int | None = None
    for planes, mask in _signatures(start_of_image):
        bits = len(planes)
        indexes = [i for i in range(3) if mask >> i & 1]
        needed = lsb.samples_needed(HEADER_BYTES, bits)
        samples = start_of_image[:, indexes].reshape(-1)
        if len(samples) < needed:
            continue
        raw = lsb.read(samples, HEADER_BYTES, planes, lsb.Placement(0, needed, None))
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
        if header.channel_mask != mask or header.planes != planes or length > room:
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
    sealed = lsb.read(samples, header.body_length + DIGEST_BYTES, settings.planes, placement)
    return header, container.open_body(header, sealed, password)
