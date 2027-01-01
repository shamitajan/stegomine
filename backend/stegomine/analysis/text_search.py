"""Find readable text that starts anywhere in the picture, not only at its first pixel.

`layouts` reads the start of each layout. This module looks at every bit after it as a possible
start. The text must be one unbroken piece: text that is scattered or has gaps is not found, and
nothing here tells whether data repeats.
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace

import numpy as np

from .. import config
from ..core.image import LoadedImage
from ..stego.container import HEADER_BYTES
from ..stego.engine import Detection, EmbedSettings
from ..stego.lsb import samples_needed
from ..stego.raw import Layout, RawReader
from .content import CHARACTERS, Content, identify, pair_table, readable_start, text_scores
from .layouts import (
    CHANNELS,
    CHANNELS_WITH_ALPHA,
    ENCODED_PLANES,
    MAX_HITS,
    PREVIEW_BYTES,
    LayoutHit,
    preview,
)

# The limits were chosen with the older sets of tools/benchmark, never with the two newest ones.
# A text can start at millions of places, so it needs more points than one at the first pixel.
LIMIT = 30.0
LIMITS_OTHER_SCRIPTS = (35.0, 55.0)
"""For letters of two bytes, and for letters of three bytes, which patterns form more easily."""
LEAST_CHARACTERS = 12
"""Shorter runs of readable characters are never looked at."""
CHANCE_READABLE = -np.log2(len(CHARACTERS) / 256)
LEAST_VARIETY = 8
CHANGES = 4
SCORED_BYTES = 4096
CHUNK = 128 * 1024
"""Bytes that are compared in one step, so that they stay in the fast memory of the processor."""
STRIP_PIXELS = 64 * 1024
LETTER_BYTES = 10
"""Bytes that are needed to recognize letters outside of ASCII."""
PLANES = (*((plane,) for plane in range(8)), (1, 0), (0, 1), (2, 1, 0))
FULL_PIXELS = 1_000_000
"""Above this size the limits rise."""
LOOK_BACK, MAX_STEPS_BACK = 512, 100
"""Bytes in front of a character that are read in one step, to find the start of its text."""
MANY_RUNS = 50
"""From here on, a rough look at all readable parts of a row of bits saves time."""
MAX_LOOKS = 100
"""For letters outside of ASCII, in each row of bits and for each distance to a whole byte."""
# Base64 and hexadecimal text.
ENCODED_MINIMUM, HEXADECIMAL_SAMPLE = 40, 64
ENCODED_RULE, HEXADECIMAL_RULE = (200, 22, 0.85), (HEXADECIMAL_SAMPLE, 12, 0.75)
"""Characters that are compared, and how many different characters and pairs they need."""
HEXADECIMAL = re.compile(rb"[0-9a-f]*|[0-9A-F]*")
ENCODED_RUN = re.compile(rb"[A-Za-z0-9+/=]{%d,}" % ENCODED_MINIMUM)

_REVERSED = np.packbits(np.unpackbits(np.arange(256, dtype=np.uint8)).reshape(-1, 8)[:, ::-1])


def _phases(characters: bytes, reverse: bool) -> np.ndarray:
    """For two bytes in a row: the bit distances (as bits 0 to 7) at which a character starts."""
    known = np.zeros(256, bool)
    known[list(characters)] = True
    if reverse:
        known = known[_REVERSED]
    pairs = np.arange(65536)
    table = np.zeros(65536, np.uint8)
    for phase in range(8):
        table |= known[pairs >> (8 - phase) & 255].astype(np.uint8) << phase
    return table


READABLE = tuple(_phases(CHARACTERS, reverse) for reverse in (False, True))


def _score_table() -> np.ndarray:
    table, places = pair_table()
    result = np.zeros((128, 128), np.float32)
    known = np.flatnonzero(places >= 0)
    result[np.ix_(known, known)] = table[np.ix_(places[known], places[known])]
    return result.reshape(-1)


SCORES = _score_table()
GAINS = np.maximum(SCORES, 0)


def _following(values: np.ndarray, count: int, join: np.ufunc) -> np.ndarray:
    """Each value joined with the next ones, `count` in all."""
    width = 1
    while width * 2 <= count:
        values = join(values[:-width], values[width:])
        width *= 2
    if width < count:
        values = join(values[: width - count], values[count - width :])
    return values


def pack(values: np.ndarray, planes: tuple[int, ...]) -> np.ndarray:
    """The chosen bits of all values as bytes, the first bit highest."""
    if len(planes) == 1:
        return np.packbits(values & np.uint8(1 << planes[0]))
    if planes in ((1, 0), (0, 1)):
        four = values[: len(values) // 4 * 4].view("<u4")
        if planes == (0, 1):
            four = (four & 0x01010101) << 1 | (four >> 1 & 0x01010101)
        else:
            four = four & 0x03030303
        # The lowest byte of the product is no use, the highest one holds all four pairs.
        return ((four * np.uint32(0x40100401)) >> 24).astype(np.uint8)
    eight = values[: len(values) // 8 * 8].view("<u8") & 0x0707070707070707
    # Neighbors are joined to 6, then 12 and then 24 bits.
    eight = eight << 3 & 0x0038003800380038 | eight >> 8 & 0x0007000700070007
    eight = eight << 6 & 0x00000FC000000FC0 | eight >> 16 & 0x0000003F0000003F
    eight = eight << 12 & 0xFFF000 | eight >> 32
    return eight.astype(">u4").view(np.uint8).reshape(-1, 4)[:, 1:].reshape(-1)


def _candidates(packed: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The parts that can hold text, and the place of each byte of them.

    The highest bit of every readable character is 0. So one bit of each byte stays 0 over the whole
    text, which is rare in noise and quick to check for all eight distances and both bit orders.
    """
    count = LEAST_CHARACTERS - 1
    found = []
    for begin in range(0, len(packed), CHUNK):
        part = packed[begin : begin + CHUNK + count - 1]
        if len(part) < count:
            break
        zeros = _following(part, count, np.bitwise_or) != 255
        # Flat areas repeat one byte. Somewhere in a text, a few neighbors in a row differ.
        changes = _following(part[1:] != part[:-1], CHANGES, np.logical_and)
        changes = _following(changes, count - CHANGES, np.logical_or)
        found.append(np.flatnonzero(zeros & changes) + begin)
    starts = np.concatenate(found)
    if not len(starts):
        return packed[:0], starts
    if len(starts) > len(packed) // 8:
        return packed, np.arange(len(packed))
    breaks = np.flatnonzero(np.diff(starts) > count + 4)
    first = np.maximum(starts[np.r_[0, breaks + 1]] - 1, 0)
    last = np.minimum(starts[np.r_[breaks, len(starts) - 1]] + count + 2, len(packed))
    # Two bytes of ones keep the parts from forming a text together.
    lengths = last - first + 2
    ends = np.cumsum(lengths)
    places = np.arange(ends[-1]) + np.repeat(first - (ends - lengths), lengths)
    parts = packed[np.minimum(places, len(packed) - 1)]
    parts[ends - 1] = parts[ends - 2] = 255
    return parts, places


def _runs(starts: np.ndarray, count: int) -> tuple[np.ndarray, np.ndarray]:
    """First and last place behind each run of neighbors."""
    breaks = np.flatnonzero(np.diff(starts) > 1)
    return starts[np.r_[0, breaks + 1]], starts[np.r_[breaks, len(starts) - 1]] + count


def best_part(scores: np.ndarray) -> tuple[float, int]:
    """The highest sum of neighbors, and the most likely place of its first one."""
    sums = np.concatenate(([0.0], np.cumsum(scores)))
    lowest = np.minimum.accumulate(sums)
    end = int((sums - lowest).argmax())
    # A few characters in front can belong to the text although their pairs are rare. By chance,
    # each of them would be readable in 98 of 256 cases only.
    likely = sums[: end + 1] + CHANCE_READABLE * np.arange(end + 1)
    return float(sums[end] - lowest[end]), end - int(likely[::-1].argmin())


def _pair_scores(text: np.ndarray) -> np.ndarray:
    """The points of each pair in ASCII text. Each different pair counts once."""
    codes = text[:-1].astype(np.int32) * 128 + text[1:]
    values = np.zeros(len(codes))
    _, first = np.unique(codes, return_index=True)
    values[first] = SCORES[codes[first]]
    return values


def _looks_encoded(data: bytes) -> tuple[int, int] | None:
    """Where Base64 or hexadecimal text starts in readable characters, and its length.

    Its pairs are random. Patterns in flat areas repeat the same pairs or use few characters.
    """
    for match in ENCODED_RUN.finditer(data):
        digits = HEXADECIMAL.fullmatch(match.group()[:HEXADECIMAL_SAMPLE])
        size, variety, least = HEXADECIMAL_RULE if digits else ENCODED_RULE
        part = match.group()[:size]
        pairs = len({part[place : place + 2] for place in range(len(part) - 1)})
        if len(set(part)) >= variety and pairs >= least * (len(part) - 1):
            return match.start(), len(match.group())
    return None


@dataclass(frozen=True)
class _Found:
    score: float
    bit: int
    """The place of the first bit in the row of bits."""
    length: int
    reverse: bool
    encoded: bool = False
    """Base64 or hexadecimal text, which has no points."""


class _Bits:
    """One row of bits, read as bytes from any bit."""

    def __init__(self, packed: np.ndarray) -> None:
        self.packed = packed

    def read(self, bit: int, count: int, reverse: bool) -> bytes:
        count = min(count, (len(self.packed) * 8 - bit) // 8)
        part = self.packed[bit // 8 : bit // 8 + count + 1]
        shift = bit % 8
        if shift:
            part = (part[:-1] << shift | part[1:] >> (8 - shift)).astype(np.uint8)
        part = part[:count]
        return (_REVERSED[part] if reverse else part).tobytes()

    def _readable_before(self, bit: int, reverse: bool) -> int:
        """How many bytes in front of this bit are readable, at most LOOK_BACK."""
        data = self.read(bit - min(LOOK_BACK, bit // 8) * 8, min(LOOK_BACK, bit // 8), reverse)
        start = end = len(data)
        while end:
            end -= 1
            if data[end] in CHARACTERS and start == end + 1:
                start = end
            elif data[end] < 0xC2:
                if data[end] < 0x80 or start - end > 3:
                    break
            elif start - end <= 4 and len(readable_start(data[end:start]).encode()) == start - end:
                start = end
            else:
                break
        return len(data) - start

    def _readable_length(self, bit: int, reverse: bool) -> int:
        size = 1024
        while True:
            data = self.read(bit, size, reverse)
            length = len(readable_start(data).encode())
            # The sample can end within a character.
            if length < len(data) - 3 or len(data) < size or size >= config.MAX_RAW_BYTES:
                return length
            size *= 8

    def whole_text(self, bit: int, reverse: bool) -> tuple[_Found, str]:
        """The text around a character, with letters of any script, and those outside of ASCII."""
        begin = bit
        for _ in range(MAX_STEPS_BACK):
            before = self._readable_before(begin, reverse)
            begin -= before * 8
            if before < LOOK_BACK - 3:
                break
        text = readable_start(self.read(begin, SCORED_BYTES, reverse))
        if len(set(text)) < LEAST_VARIETY:
            return _Found(0.0, bit, 0, reverse), ""
        score, skip = best_part(text_scores(text))
        # The points of a pair belong to its second character.
        if skip and not (text[skip] > "\x7f" and text[skip - 1] <= "\x7f"):
            skip -= 1
        begin += len(text[:skip].encode()) * 8
        length = self._readable_length(begin, reverse)
        letters = "".join(char for char in text[skip:] if char > "\x7f")
        return _Found(score, begin, length, reverse), letters


def _ascii_texts(packed: np.ndarray, limit: float, encoded: bool) -> Iterator[_Found]:
    """ASCII text in one row of bits, by the pairs of its characters."""
    packed, places = _candidates(packed)
    if not len(packed):
        return
    pairs = packed[:-1].astype(np.uint16) << 8 | packed[1:]
    for reverse in (False, True):
        runs = _following(READABLE[reverse][pairs], LEAST_CHARACTERS, np.bitwise_and)
        where = np.flatnonzero(runs != 0)
        phases = runs[where]
        for phase in range(8):
            starts = where[phases >> phase & 1 > 0]
            if not len(starts):
                continue
            first, last = _runs(starts, LEAST_CHARACTERS)
            least = ENCODED_MINIMUM if encoded else len(packed)
            if len(first) > MANY_RUNS:
                # No part can score more than all positive pairs together.
                lengths = last - first
                ends = np.cumsum(lengths)
                inside = np.arange(ends[-1]) + np.repeat(first - (ends - lengths), lengths)
                text = (pairs[inside] >> (8 - phase)).astype(np.uint8)
                if reverse:
                    text = _REVERSED[text]
                codes = text[:-1].astype(np.int32) * 128 + text[1:]
                sums = np.concatenate(([0.0], np.cumsum(GAINS[codes], dtype=np.float64)))
                chosen = (sums[ends - 1] - sums[ends - lengths] >= limit) | (lengths >= least)
                first, last = first[chosen], last[chosen]
            for start, stop in zip(first.tolist(), last.tolist(), strict=True):
                part = (pairs[start:stop] >> (8 - phase)).astype(np.uint8)
                if reverse:
                    part = _REVERSED[part]
                codes = part[:-1].astype(np.int32) * 128 + part[1:]
                if stop - start < least and GAINS[codes].sum() < limit:
                    continue
                score, skip = best_part(_pair_scores(part[:SCORED_BYTES]))
                length, random = len(part) - skip, score < limit
                if random:
                    found = _looks_encoded(part.tobytes()) if encoded else None
                    if not found:
                        continue
                    (skip, length), score = found, limit
                yield _Found(score, int(places[start + skip]) * 8 + phase, length, reverse, random)


def _letter_marks(packed: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The bits at which four letters of two bytes, or three of three bytes, can follow each other.

    Only the bits that UTF-8 fixes are compared. A 1 in the upper half of a value marks such a
    place, in the first result for the highest bit first, in the second one for the lowest.
    """
    count = len(packed) - LETTER_BYTES + 1
    # Each value holds a byte and the one behind it, so that every bit distance is a shift.
    wide = packed[:-1].astype(np.uint16)
    wide <<= 8
    wide |= packed[1:]
    rows = [wide[start : start + count] for start in range(LETTER_BYTES - 1)]

    def both(numbers: tuple[int, ...]) -> tuple[np.ndarray, np.ndarray]:
        """Bits that are 1 in all of these rows, and bits that are 0 in all of them."""
        every, any_of = rows[numbers[0]] & rows[numbers[1]], rows[numbers[0]] | rows[numbers[1]]
        for number in numbers[2:]:
            every &= rows[number]
            any_of |= rows[number]
        return every, np.invert(any_of, out=any_of)

    results = [np.full(count, 0, np.uint16) for _ in range(2)]
    for first, following, ones in (
        ((0, 2, 4, 6), (1, 3, 5, 7), 2),
        ((0, 3, 6), (1, 2, 4, 5, 7, 8), 3),
    ):
        # Every letter starts with two or three ones and a zero, its other bytes with 1 and 0.
        every, zeros = both(first)
        next_ones, next_zeros = both(following)
        next_ones &= every
        next_zeros &= every
        for result, shifts in zip(results, ((0, 1, 2, 3), (7, 6, 5, 4)), strict=True):
            marks = next_ones << np.uint16(shifts[0])
            marks &= next_zeros << np.uint16(shifts[1])
            marks &= zeros << np.uint16(shifts[ones])
            if ones == 3:
                marks &= every << np.uint16(shifts[2])
            result |= marks
    for result in results:
        result &= 0xFF00
    return results[0], results[1]


def _other_scripts(bits: _Bits, extra: float) -> Iterator[_Found]:
    if len(bits.packed) < 2 * LEAST_CHARACTERS:
        return
    found = ([], [])
    for begin in range(0, len(bits.packed) - LETTER_BYTES, CHUNK):
        both = _letter_marks(bits.packed[begin : begin + CHUNK + LETTER_BYTES])
        for marks, parts in zip(both, found, strict=True):
            where = np.flatnonzero(marks != 0)
            parts.append((where + begin, marks[where]))
    for reverse, parts in zip((False, True), found, strict=True):
        where, marks = (np.concatenate(values) for values in zip(*parts, strict=True))
        for phase in range(8):
            starts = where[marks << phase & 0x8000 > 0]
            # One look is enough for letters that are close together.
            starts = starts[np.diff(starts, prepend=-LOOK_BACK) > LOOK_BACK // 4][:MAX_LOOKS]
            end = 0
            for start in starts.tolist():
                bit = start * 8 + phase
                if bit >= end and len(set(readable_start(bits.read(bit, 96, reverse)))) > 4:
                    text, letters = bits.whole_text(bit, reverse)
                    end = text.bit + text.length * 8
                    long = sum(letter > "\u07ff" for letter in letters) * 2 > len(letters)
                    if letters and text.score >= LIMITS_OTHER_SCRIPTS[long] + extra:
                        yield text


def scan(
    packed: np.ndarray, *, extra: float = 0.0, encoded: bool = False, scripts: bool = False
) -> list[_Found]:
    """Every text in one row of bits. `extra` raises the limits for large pictures."""
    if len(packed) <= LEAST_CHARACTERS:
        return []
    bits = _Bits(packed)
    found = []
    for item in _ascii_texts(packed, LIMIT + extra, encoded):
        # Long rows of one character, and letters outside of ASCII, can cut a text into parts.
        whole, _ = bits.whole_text(item.bit, item.reverse)
        if item.encoded or not whole.bit <= item.bit < whole.bit + whole.length * 8:
            whole = item
        found.append(replace(whole, score=item.score))
    if scripts:
        found += _other_scripts(bits, extra)
    return _without_overlap(found)


def _without_overlap(found: list[_Found]) -> list[_Found]:
    """Parts of one text are found several times. The strongest one stays, with its whole length."""
    kept: list[_Found] = []
    for item in sorted(found, key=lambda item: (-item.score, item.bit)):
        end = item.bit + item.length * 8
        if all(end <= other.bit or other.bit + other.length * 8 <= item.bit for other in kept):
            kept.append(item)
    return kept


@dataclass(frozen=True)
class TextHit(LayoutHit):
    column: int
    row: int
    """The pixel that holds the first bit, counted from 0."""


UNKNOWN_END = 2**62
Region = tuple[Layout, int, int]
"""A part of one layout that is already explained, from its first bit to the one behind it."""


def _shared(first: Region, second: Region) -> bool:
    """Whether two parts use the same bits of the picture, in the same or in another order.

    One text can be read twice with other characters, for example with each half of a byte reversed.
    """
    (one, start, stop), (other, begin, end) = first, second
    if replace(one, skip_bits=0) == replace(other, skip_bits=0):
        return start < end and begin < stop
    if max(stop, end) == UNKNOWN_END or one.order != other.order:
        return False
    if not (set(one.planes) & set(other.planes) and set(one.channels) & set(other.channels)):
        return False
    pixel, pixels = (len(layout.planes) * len(layout.channels) for layout in (one, other))
    return start * pixels < end * pixel and begin * pixel < stop * pixels


def _taken(hits: Sequence[LayoutHit]) -> list[Region]:
    """What the search from the first pixel has found. The size of some files is unknown."""
    return [
        (
            hit.layout,
            hit.offset * 8,
            (hit.offset + hit.content.length) * 8 if hit.content.length else UNKNOWN_END,
        )
        for hit in hits
        if not hit.layout.end_marker
    ]


def stored_payloads(detection: Detection) -> list[Region]:
    """Where STEGOMINE payloads are. Their text is not reported a second time."""
    regions = []
    for header in detection.headers:
        settings = EmbedSettings.from_header(header)
        if settings.scattered:
            continue
        layout = Layout(settings.channels, settings.planes)
        start = samples_needed(HEADER_BYTES, len(settings.planes)) * len(settings.planes)
        regions.append((layout, 0, start + header.body_length * 8))
    return regions


def _rows_of_bits(
    turned: np.ndarray, names: str, sets: Sequence[tuple[int, ...]]
) -> Iterator[tuple[tuple[int, ...], np.ndarray]]:
    """The packed bits of a whole picture for each set of planes."""
    first = "RGBA".index(names[0])
    backwards = len(names) > 1 and first > 0
    # RGB and RGBA, BGR and ABGR, or one channel.
    chosen = slice(first, None, -1) if backwards else slice(first, first + len(names))
    # Small parts stay in the fast memory of the processor. Eight lines always fill whole bytes.
    lines = max(1, STRIP_PIXELS // turned.shape[1] // 8) * 8
    parts: list[list[np.ndarray]] = [[] for _ in sets]
    for begin in range(0, len(turned), lines):
        values = np.ascontiguousarray(turned[begin : begin + lines, :, chosen]).reshape(-1)
        for planes, part in zip(sets, parts, strict=True):
            part.append(pack(values, planes))
    for planes, part in zip(sets, parts, strict=True):
        yield planes, np.concatenate(part)


def search_text(
    image: LoadedImage, hits: Sequence[LayoutHit] = (), known: Sequence[Region] = ()
) -> tuple[TextHit, ...]:
    """Readable text that starts at any bit of a layout. `hits` and `known` are not repeated."""
    pixels = image.width * image.height
    # Twice as many places to start give twice as many chances for a false find.
    extra = float(max(0.0, np.log2(pixels / FULL_PIXELS)))
    regions = [*_taken(hits), *known]
    sources = image.rgb if image.alpha is None else np.dstack((image.rgb, image.alpha))
    channels = (*CHANNELS, *CHANNELS_WITH_ALPHA) if image.alpha is not None else CHANNELS
    found: list[tuple[_Found, Layout]] = []

    def look(packed: np.ndarray, planes: tuple[int, ...]) -> list[_Found]:
        low = planes in ENCODED_PLANES
        return scan(packed, extra=extra, encoded=low, scripts=low)

    # Threads were tried and do not help, because most steps are too short.
    for order in ("rows", "columns"):
        if order == "columns":
            sources = np.ascontiguousarray(sources.transpose(1, 0, 2))
        for names in channels:
            # An opaque channel adds the same bits to every pixel, which often read as digits.
            sets = [item for item in PLANES if len(item) == 1 or "A" not in names]
            for planes, packed in _rows_of_bits(sources, names, sets):
                found += [
                    (text, Layout(names, planes, order, "lowest" if text.reverse else "highest"))
                    for text in look(packed, planes)
                ]

    result: list[TextHit] = []
    seen: set[bytes] = set()
    for text, place in sorted(found, key=lambda item: -item[0].score):
        region = (place, text.bit, text.bit + text.length * 8)
        if any(_shared(region, other) for other in regions):
            continue
        regions.append(region)
        layout = replace(place, skip_bits=text.bit % 8)
        data = RawReader(image, layout).read(text.bit // 8, text.length)
        # A gray picture gives the same bytes for every channel.
        if data in seen:
            continue
        seen.add(data)
        content = identify(data)
        if content.kind != "text":
            content = Content("text", "Readable text", text.length)
        pixel = text.bit // len(place.planes) // len(place.channels)
        lines = divmod(pixel, image.width if place.order == "rows" else image.height)
        row, column = lines if place.order == "rows" else lines[::-1]
        result.append(
            TextHit(
                layout, text.bit // 8, content, preview(data[:PREVIEW_BYTES], content), column, row
            )
        )
        if len(result) == MAX_HITS:
            break
    return tuple(result)
