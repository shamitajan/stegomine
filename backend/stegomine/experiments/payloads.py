"""Test data that looks random and can be made again from its seed."""

from __future__ import annotations

import hashlib

from ..stego.container import Payload, PayloadType

FILENAME = "test-data.bin"


def generate(seed: bytes, size: int) -> Payload:
    """The same seed and size give the same bytes on every system and version.

    The bytes are as evenly spread as encrypted content, so they stand in for it.
    """
    content = hashlib.shake_256(b"stegomine-test-data-v1" + seed).digest(size)
    return Payload(PayloadType.FILE, content, FILENAME)
