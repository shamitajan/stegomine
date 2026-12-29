"""STEGOMINE payload container, format versions 1 and 2.

Layout: 64-byte header, body, 32-byte SHA-256 digest of header and body.
Version 1 stores data in the lowest 1 to 4 bits. Version 2 names the bit planes instead, and is
written only when they are not the lowest ones, so older readers keep working wherever possible.
The full specification is in docs/payload-format.md.
"""

from __future__ import annotations

import hashlib
import secrets
import struct
import zlib
from dataclasses import dataclass
from enum import IntEnum

from ..core.filenames import safe_filename
from ..crypto import cipher
from ..errors import StegomineError

MAGIC = b"SGMN"
VERSION_LOWEST_BITS = 1
VERSION_PLANES = 2
HEADER_BYTES = 64
DIGEST_BYTES = 32
SEED_BYTES = 8
NAME_LENGTH_BYTES = 2

FLAG_ENCRYPTED = 0b01
FLAG_SCATTERED = 0b10
KDF_NONE = 0
KDF_ARGON2ID = 1

# magic, version, flags, type, channel mask, bits, kdf, plane mask, reserved, body length, seed,
# kdf memory, kdf passes, kdf lanes, reserved, salt, nonce
_FIELDS = struct.Struct(">4sBBBBBBBBI8sIBBH16s12s")
_CRC = struct.Struct(">I")


class UnsupportedVersion(Exception):
    def __init__(self, version: int) -> None:
        super().__init__(version)
        self.version = version


class PayloadType(IntEnum):
    TEXT = 1
    FILE = 2


class HeaderDamaged(Exception):
    """The magic signature is present but the rest of the header is not valid."""


@dataclass(frozen=True)
class Payload:
    type: PayloadType
    content: bytes
    filename: str = ""


@dataclass(frozen=True)
class Header:
    payload_type: PayloadType
    channel_mask: int
    bits: int
    encrypted: bool
    scattered: bool
    body_length: int
    seed: bytes = bytes(SEED_BYTES)
    kdf: cipher.KdfSettings | None = None
    salt: bytes = bytes(cipher.SALT_BYTES)
    nonce: bytes = bytes(cipher.NONCE_BYTES)
    plane_mask: int = 0
    """One bit for each plane used, or 0 for the lowest `bits` planes."""

    @property
    def version(self) -> int:
        return VERSION_PLANES if self.plane_mask else VERSION_LOWEST_BITS

    @property
    def planes(self) -> tuple[int, ...]:
        """The bit planes used, highest first."""
        mask = self.plane_mask or (1 << self.bits) - 1
        return tuple(plane for plane in range(7, -1, -1) if mask >> plane & 1)

    def pack(self) -> bytes:
        kdf = self.kdf
        fields = _FIELDS.pack(
            MAGIC,
            self.version,
            (FLAG_ENCRYPTED if self.encrypted else 0) | (FLAG_SCATTERED if self.scattered else 0),
            self.payload_type,
            self.channel_mask,
            self.bits,
            KDF_ARGON2ID if kdf else KDF_NONE,
            self.plane_mask,
            0,
            self.body_length,
            self.seed,
            kdf.memory_kib if kdf else 0,
            kdf.passes if kdf else 0,
            kdf.lanes if kdf else 0,
            0,
            self.salt,
            self.nonce,
        )
        return fields + _CRC.pack(zlib.crc32(fields))

    @classmethod
    def unpack(cls, raw: bytes) -> Header | None:
        """Return None when the signature is absent; raise when it is present but invalid."""
        if len(raw) != HEADER_BYTES or raw[:4] != MAGIC:
            return None
        if _CRC.unpack(raw[-4:])[0] != zlib.crc32(raw[:-4]):
            raise HeaderDamaged("checksum")
        (
            _,
            version,
            flags,
            kind,
            mask,
            bits,
            kdf_id,
            plane_mask,
            reserved_a,
            body_length,
            seed,
            memory,
            passes,
            lanes,
            reserved_b,
            salt,
            nonce,
        ) = _FIELDS.unpack(raw[:-4])
        if version not in (VERSION_LOWEST_BITS, VERSION_PLANES):
            raise UnsupportedVersion(version)
        encrypted = bool(flags & FLAG_ENCRYPTED)
        scattered = bool(flags & FLAG_SCATTERED)
        kdf = cipher.KdfSettings(memory, passes, lanes) if encrypted else None
        unused_when_plain = (memory, passes, lanes, any(salt), any(nonce))
        minimum_body = NAME_LENGTH_BYTES + (cipher.TAG_BYTES if encrypted else 0)
        # Each set of planes has exactly one valid header, so the lowest planes need version 1.
        planes_match = (
            plane_mask == 0
            if version == VERSION_LOWEST_BITS
            else plane_mask.bit_count() == bits and plane_mask != (1 << bits) - 1
        )
        valid = (
            flags & ~(FLAG_ENCRYPTED | FLAG_SCATTERED) == 0
            and kind in (PayloadType.TEXT, PayloadType.FILE)
            and 1 <= mask <= 7
            and 1 <= bits <= 4
            and planes_match
            and reserved_a == reserved_b == 0
            and kdf_id == (KDF_ARGON2ID if encrypted else KDF_NONE)
            and (scattered or not any(seed))
            and body_length >= minimum_body
            and (kdf.is_acceptable() if kdf else not any(unused_when_plain))
        )
        if not valid:
            raise HeaderDamaged("fields")
        return cls(
            PayloadType(kind),
            mask,
            bits,
            encrypted,
            scattered,
            body_length,
            seed,
            kdf,
            salt,
            nonce,
            plane_mask,
        )


def body_size(content_bytes: int, name_bytes: int, encrypted: bool) -> int:
    return NAME_LENGTH_BYTES + name_bytes + content_bytes + (cipher.TAG_BYTES if encrypted else 0)


def _digest(header: bytes, body: bytes) -> bytes:
    digest = hashlib.sha256(header)
    digest.update(body)
    return digest.digest()


def build(
    payload: Payload,
    *,
    channel_mask: int,
    bits: int,
    scattered: bool,
    password: str | None,
    plane_mask: int = 0,
    seed: bytes | None = None,
    random_bytes=secrets.token_bytes,
) -> tuple[Header, bytes, bytes]:
    """Return the header, its packed form, and the body followed by the digest.

    `seed` decides the scattered positions and nothing else. The salt and nonce must be new
    for every payload, so they never depend on it.
    """
    name = payload.filename.encode("utf-8")
    envelope = struct.pack(">H", len(name)) + name + payload.content
    encrypted = password is not None
    header = Header(
        payload_type=payload.type,
        channel_mask=channel_mask,
        bits=bits,
        encrypted=encrypted,
        scattered=scattered,
        body_length=body_size(len(payload.content), len(name), encrypted),
        seed=(random_bytes(SEED_BYTES) if seed is None else seed)
        if scattered
        else bytes(SEED_BYTES),
        kdf=cipher.DEFAULT_KDF if encrypted else None,
        salt=random_bytes(cipher.SALT_BYTES) if encrypted else bytes(cipher.SALT_BYTES),
        nonce=random_bytes(cipher.NONCE_BYTES) if encrypted else bytes(cipher.NONCE_BYTES),
        plane_mask=plane_mask,
    )
    packed = header.pack()
    if encrypted:
        body = cipher.encrypt(
            envelope,
            password,
            salt=header.salt,
            nonce=header.nonce,
            associated_data=packed,
            settings=header.kdf,
        )
    else:
        body = envelope
    return header, packed, body + _digest(packed, body)


def open_body(header: Header, sealed: bytes, password: str | None) -> Payload:
    """Verify integrity, decrypt if needed and return the original payload."""
    packed = header.pack()
    body, stored = sealed[:-DIGEST_BYTES], sealed[-DIGEST_BYTES:]
    if len(body) != header.body_length or _digest(packed, body) != stored:
        raise corrupted()
    if header.encrypted:
        if not password:
            raise StegomineError(
                "password_required", "This payload is encrypted. Enter its password.", 422
            )
        body = cipher.decrypt(
            body,
            password,
            salt=header.salt,
            nonce=header.nonce,
            associated_data=packed,
            settings=header.kdf,
        )
    name_length = struct.unpack_from(">H", body)[0]
    if NAME_LENGTH_BYTES + name_length > len(body):
        raise corrupted()
    raw_name = body[NAME_LENGTH_BYTES : NAME_LENGTH_BYTES + name_length]
    content = body[NAME_LENGTH_BYTES + name_length :]
    if header.payload_type is PayloadType.TEXT:
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise corrupted() from error
        return Payload(PayloadType.TEXT, content)
    return Payload(PayloadType.FILE, content, safe_filename(raw_name.decode("utf-8", "replace")))


def corrupted() -> StegomineError:
    return StegomineError(
        "payload_corrupted",
        "A STEGOMINE payload is present but damaged. The image was changed after hiding.",
        422,
    )
