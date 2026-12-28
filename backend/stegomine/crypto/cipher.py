"""Password-based authenticated encryption: Argon2id and AES-256-GCM."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from .. import config
from ..errors import StegomineError

SALT_BYTES = 16
NONCE_BYTES = 12
TAG_BYTES = 16
KEY_BYTES = 32


@dataclass(frozen=True)
class KdfSettings:
    memory_kib: int = 64 * 1024
    passes: int = 3
    lanes: int = 4

    def is_acceptable(self) -> bool:
        """Bounds for settings read from an untrusted image."""
        return (
            1 <= self.passes <= 10
            and 1 <= self.lanes <= 8
            and 8 * self.lanes <= self.memory_kib <= 256 * 1024
        )


# RFC 9106, section 4, second recommended option.
DEFAULT_KDF = KdfSettings()


def check_new_password(password: str) -> None:
    if len(password) < config.MIN_PASSWORD_CHARS:
        raise StegomineError(
            "password_too_short",
            f"Use a password of at least {config.MIN_PASSWORD_CHARS} characters.",
            422,
            minimum=config.MIN_PASSWORD_CHARS,
        )
    if len(password) > config.MAX_PASSWORD_CHARS:
        raise StegomineError("password_too_long", "The password is too long.", 422)


def derive_key(password: str, salt: bytes, settings: KdfSettings) -> bytes:
    # The same visible password can be typed as different Unicode sequences.
    secret = unicodedata.normalize("NFC", password).encode("utf-8", "surrogatepass")
    return Argon2id(
        salt=salt,
        length=KEY_BYTES,
        iterations=settings.passes,
        lanes=settings.lanes,
        memory_cost=settings.memory_kib,
    ).derive(secret)


def encrypt(
    plaintext: bytes,
    password: str,
    *,
    salt: bytes,
    nonce: bytes,
    associated_data: bytes,
    settings: KdfSettings,
) -> bytes:
    """Return ciphertext followed by the 16-byte tag."""
    key = derive_key(password, salt, settings)
    return AESGCM(key).encrypt(nonce, plaintext, associated_data)


def decrypt(
    ciphertext: bytes,
    password: str,
    *,
    salt: bytes,
    nonce: bytes,
    associated_data: bytes,
    settings: KdfSettings,
) -> bytes:
    key = derive_key(password, salt, settings)
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, associated_data)
    except InvalidTag as error:
        raise StegomineError(
            "wrong_password_or_tampered",
            "Decryption failed. The password is wrong, or the payload was deliberately altered.",
            422,
        ) from error
