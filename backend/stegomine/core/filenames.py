"""Filename cleaning for names that come from uploads or recovered payloads."""

from __future__ import annotations

import unicodedata

MAX_NAME_BYTES = 200
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    f"{device}{number}" for device in ("COM", "LPT") for number in "123456789¹²³"
}


def safe_filename(name: str | None, default: str = "payload.bin") -> str:
    """Return a bare filename with no path, control or direction-changing characters."""
    base = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = "".join(
        "_" if char in '<>:"|?*' else char
        for char in base
        if unicodedata.category(char) not in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp")
    ).strip(" .")
    if not cleaned:
        return default
    if cleaned.split(".", 1)[0].upper() in _WINDOWS_RESERVED:
        cleaned = f"_{cleaned}"
    encoded = cleaned.encode("utf-8")
    if len(encoded) > MAX_NAME_BYTES:
        stem, dot, extension = cleaned.rpartition(".")
        suffix = f"{dot}{extension}".encode() if stem and len(extension) <= 16 else b""
        keep = MAX_NAME_BYTES - len(suffix)
        cleaned = (encoded[:keep].decode("utf-8", "ignore").rstrip(" .")) + suffix.decode()
    return cleaned
