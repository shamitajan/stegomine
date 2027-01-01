"""Describe bytes that do not belong to a picture. They are never opened or run."""

from __future__ import annotations

import base64
import io
import json
import re
import unicodedata
import zipfile
import zlib
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

import numpy as np

from ..core.png import parse_structure
from ..errors import StegomineError
from .text_pairs import PAIRS

PREVIEW_BYTES = 32

SIGNATURES = (
    (b"PK\x03\x04", "ZIP archive or Office document"),
    (b"\x89PNG\r\n\x1a\n", "PNG image"),
    (b"\xff\xd8\xff", "JPEG image"),
    (b"GIF87a", "GIF image"),
    (b"GIF89a", "GIF image"),
    (b"%PDF-", "PDF document"),
    (b"Rar!\x1a\x07", "RAR archive"),
    (b"7z\xbc\xaf\x27\x1c", "7-Zip archive"),
    (b"\x1f\x8b", "gzip data"),
    (b"MZ", "Windows program"),
    (b"\x7fELF", "Linux program"),
)

# Names and table sizes that the first section of a JPEG file has.
JPEG_NAMES = (b"JFIF", b"Exif", b"http", b"Adob", b"ICC_")
JPEG_TABLES = (b"\x00\x43", b"\x00\x84")

# Limits for checking whether a recognized file is complete.
MAX_EXPANDED = 64 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 1_000
MAX_ENDINGS = 20

# When the start of some bytes counts as text. The limits were chosen with the older images of
# tools/benchmark and 3,501 small PNG files from Ubuntu packages, never with the final test images.
#
# The score adds up how much more often two characters follow each other in text than in the bits
# of pictures, as a logarithm. Each different pair counts once, because flat areas repeat a few.
# In 9,225 pictures without hidden data one icon reached 22. All others stayed below 15, and with
# other scripts below 19.
SCORE_LIMIT, SCORE_LIMIT_OTHER_SCRIPTS = 20.0, 25.0
# Letters outside of ASCII need two or three bytes that fit together, which is rare by chance. Only
# the most common script of a text counts, and a mixture of scripts speaks against it.
LETTER_SCORES, FOREIGN_LETTER_SCORE = (4.0, 5.0), -2.0
SCORED_BYTES, SCORED_MINIMUM = 512, 6
# The older rule still finds Base64 and hexadecimal text, whose pairs are random, and very short
# words. It accepts patterns from flat areas too, so other texts also need a low score.
TEXT_MINIMUM, TEXT_VARIETY, TEXT_LETTERS, TEXT_COMMON = 12, 8, 0.75, 0.3
SCORE_SUPPORT = 8.0
ENCODED = re.compile(rb"[A-Za-z0-9+/=_\-\r\n]*")
JSON_MINIMUM, JSON_VARIETY = 8, 5
# Parsed JSON can take 100 times the memory of its text. Longer JSON is still readable text.
JSON_MAXIMUM = 1_000_000
SIZED_VARIETY = 5
LINE_BREAKS = b"\t\n\r"
CHARACTERS = LINE_BREAKS + bytes(range(32, 127))
ASCII_TEXT = re.compile(rb"[^\t\n\r\x20-\x7e]")
# The last + forbids going back, which would need 100 times the memory of the data.
UTF8_TEXT = re.compile(rb"(?:[\t\n\r\x20-\x7e]|[\xc2-\xdf][\x80-\xbf]|[\xe0-\xef][\x80-\xbf]{2})*+")
# These two join or part letters in some scripts, and the next two set the writing direction.
INVISIBLE = "\u200c\u200d\u200e\u200f"


@dataclass(frozen=True)
class Extra:
    """Bytes found outside the picture."""

    length: int
    recognized_as: str | None
    preview_hex: str
    complete: bool = True
    """False when reading stopped at a limit, so there are more bytes than `length`."""


def recognize(data: bytes) -> str | None:
    return next((name for magic, name in SIGNATURES if data.startswith(magic)), None)


def describe(start: bytes, length: int, complete: bool = True) -> Extra:
    """`start` holds at least the first bytes, `length` counts all of them."""
    return Extra(length, recognize(start), start[:PREVIEW_BYTES].hex(" "), complete)


# complete: the bytes are a whole file, and its own checksums match.
# signature: the bytes start like a known file type. The rest was not or could not be confirmed.
# text: the bytes start with readable text.
Kind = Literal["complete", "signature", "text", "unknown"]


@dataclass(frozen=True)
class Content:
    kind: Kind
    name: str | None = None
    length: int | None = None
    """Exact size of a complete file, or how far text stays readable."""


def recognize_strictly(data: bytes) -> str | None:
    """Like `recognize`, but short signatures need more proof, as any place could match them."""
    name = recognize(data)
    if data.startswith(b"MZ"):
        header = int.from_bytes(data[60:64], "little")
        return name if header >= 64 and data[header : header + 4] == b"PE\0\0" else None
    if data.startswith(b"\x1f\x8b"):
        return name if data[2:3] == b"\x08" and len(data) > 3 and data[3] < 32 else None
    if data.startswith(b"\xff\xd8\xff"):
        # Three bytes appear by chance. The first section of a real file has a known form.
        known = data[6:10] in JPEG_NAMES or (data[3:4] == b"\xdb" and data[4:6] in JPEG_TABLES)
        return name if known else None
    return name


def _looks_encoded_or_written(text: bytes) -> bool:
    """Whether printable bytes are mostly letters and digits, and not only a few of them."""
    letters = sum(bytes([byte]).isalnum() or byte == 32 for byte in text)
    common = max(text.count(byte) for byte in set(text))
    return letters >= TEXT_LETTERS * len(text) and common <= TEXT_COMMON * len(text)


def readable_start(data: bytes) -> str:
    """The characters from the start up to the first byte that is not readable as UTF-8."""
    found = UTF8_TEXT.match(data).group()
    if found.isascii():
        return found.decode("ascii")
    try:
        text = found.decode("utf-8")
    except UnicodeDecodeError as error:
        text = found[: error.start].decode("utf-8")
    bad = {char for char in set(text) if not _readable(char)}
    return text[: min(map(text.index, bad))] if bad else text


@lru_cache(4096)
def _readable(char: str) -> bool:
    return char.isprintable() or char in "\t\n\r\u00a0\u3000" or char in INVISIBLE


@lru_cache(4096)
def _script(char: str) -> str | None:
    """The first word of the name of a letter, such as CYRILLIC. Marks belong to their letters."""
    if unicodedata.category(char)[0] not in "LM":
        return None
    name = unicodedata.name(char, "").split(" ")[0]
    # Japanese mixes these with Chinese characters.
    return "CJK" if name in ("HIRAGANA", "KATAKANA", "KATAKANA-HIRAGANA") else name or None


@lru_cache(1)
def pair_table() -> tuple[np.ndarray, np.ndarray]:
    size = len(CHARACTERS)
    table = np.frombuffer(zlib.decompress(base64.b64decode(PAIRS)), np.int8)
    places = np.full(128, -1)
    places[np.frombuffer(CHARACTERS, np.uint8)] = np.arange(size)
    return table.reshape(size, size) / 10, places


def text_scores(text: str) -> np.ndarray:
    """The points that each character adds. Each different pair of characters counts once."""
    table, places = pair_table()
    codes = np.array([ord(char) for char in text])
    index = np.where(codes < 128, places[np.minimum(codes, 127)], -1)
    known = np.flatnonzero((index[:-1] >= 0) & (index[1:] >= 0))
    scores = np.zeros(len(text))
    _, first = np.unique(index[known] * len(table) + index[known + 1], return_index=True)
    first = known[first]
    scores[first + 1] = table[index[first], index[first + 1]]
    if not text.isascii():
        letters = {char: text.index(char) for char in set(text) if char > "\x7f" and _script(char)}
        if letters:
            usual = Counter(map(_script, sorted(letters))).most_common(1)[0][0]
            for char, place in letters.items():
                good = _script(char) == usual
                scores[place] = LETTER_SCORES[char > "\u07ff"] if good else FOREIGN_LETTER_SCORE
    return scores


def text_score(text: str) -> float:
    """How strongly the start of readable characters looks like language, code or data.

    The best sum from the start counts, because random characters can follow a short text.
    """
    text = text[:SCORED_BYTES]
    if len(text) < SCORED_MINIMUM:
        return 0.0
    return float(max(0.0, np.cumsum(text_scores(text)).max()))


def _json_length(text: str) -> int:
    """Characters of a whole JSON object or list at the start, or 0."""
    if text[:1] not in ("{", "["):
        return 0
    try:
        value, end = json.JSONDecoder().raw_decode(text[:JSON_MAXIMUM])
    except (ValueError, RecursionError):
        return 0
    return end if value and end >= JSON_MINIMUM and len(set(text[:end])) >= JSON_VARIETY else 0


def text_length(data: bytes, encoded: bool = True) -> int:
    """How many bytes from the start are readable, or 0 when they do not look like text.

    `encoded` also accepts what only the older rule finds, above all Base64 and hexadecimal text.
    """
    text = readable_start(data)
    if len(text) < SCORED_MINIMUM:
        return 0
    size = len(text.encode())
    if _json_length(text):
        return size
    score = text_score(text)
    if score >= (SCORE_LIMIT if text[:SCORED_BYTES].isascii() else SCORE_LIMIT_OTHER_SCRIPTS):
        return size
    # The older rule counts to the first byte outside of ASCII.
    other = ASCII_TEXT.search(data)
    length = other.start() if other else len(data)
    start = data[: min(length, SCORED_BYTES)]
    if not encoded:
        return 0
    if score < SCORE_SUPPORT:
        # Other readable characters can follow by chance.
        start = ENCODED.match(start).group()
    enough = len(start) >= TEXT_MINIMUM and len(set(start)) >= TEXT_VARIETY
    return length if enough and _looks_encoded_or_written(start) else 0


def sized_text(data: bytes, encoded: bool = True, cut: bool = False) -> bool:
    """Whether all of these bytes are text. For places where the size in front of it agrees.

    `cut` says that the text goes on, so its last character can be incomplete.
    """
    text = readable_start(data)
    rest = len(data) - len(text.encode())
    if rest > (2 if cut else 0) or len(set(data)) < SIZED_VARIETY:
        return False
    return text_score(text) >= SCORE_SUPPORT or (
        encoded and data.isascii() and _looks_encoded_or_written(data)
    )


def _complete_png(data: bytes) -> int | None:
    try:
        return len(data) - parse_structure(data).trailing_bytes
    except StegomineError:
        return None


def _complete_gzip(data: bytes) -> int | None:
    stream = zlib.decompressobj(wbits=31)
    try:
        pending, expanded = data, 0
        while not stream.eof:
            part = stream.decompress(pending, 1024 * 1024)
            pending = stream.unconsumed_tail
            expanded += len(part)
            if expanded > MAX_EXPANDED or not (part or pending):
                return None
    except zlib.error:
        return None
    return len(data) - len(stream.unused_data)


def _complete_zip(data: bytes) -> int | None:
    position = 0
    for _ in range(MAX_ENDINGS):
        position = data.find(b"PK\x05\x06", position)
        if position < 0 or position + 22 > len(data):
            return None
        end = position + 22 + int.from_bytes(data[position + 20 : position + 22], "little")
        if end <= len(data) and _zip_matches(data[:end]):
            return end
        position += 4
    return None


def _zip_matches(data: bytes) -> bool:
    """Whether every file in the archive has the right checksum. Files are read, not saved."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = archive.infolist()
            return (
                0 < len(entries) <= MAX_ARCHIVE_ENTRIES
                and sum(entry.file_size for entry in entries) <= MAX_EXPANDED
                # Other methods can ask for a large amount of memory.
                and all(
                    entry.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and not entry.flag_bits & 1
                    for entry in entries
                )
                and archive.testzip() is None
            )
    except (zipfile.BadZipFile, zlib.error, ValueError, OSError, EOFError, NotImplementedError):
        return False


COMPLETE_CHECKS = (
    (b"\x89PNG", _complete_png),
    (b"\x1f\x8b", _complete_gzip),
    (b"PK\x03\x04", _complete_zip),
)


def identify(data: bytes) -> Content:
    """The strongest statement that can be made about these bytes."""
    name = recognize_strictly(data)
    if name:
        check = next((check for magic, check in COMPLETE_CHECKS if data.startswith(magic)), None)
        length = check(data) if check else None
        return Content("complete" if length else "signature", name, length)
    length = text_length(data)
    if not length:
        return Content("unknown")
    text = readable_start(data)
    whole = _json_length(text)
    if whole:
        return Content("text", "JSON data", len(text[:whole].encode()))
    return Content("text", "Readable text", length)
