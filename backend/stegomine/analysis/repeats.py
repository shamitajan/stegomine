"""Find rows of bits that are stored more than once in one of the low bit planes.

Nothing has to be known about the data, so this also works for encrypted bytes, as long as every
copy is the same. A picture can repeat too, in tiles, textures and copied parts. There the whole
pixel values repeat. So two places only count as evidence when their bits are equal although the
higher bits of the values differ, and not always by the same step. Repeated bits do not prove that
somebody hid data.

The search works on one row of bits at a time, for each channel and plane:

1. A short pattern of bits marks places, about one in 64. Equal data has the same marks, wherever
   it starts.
2. The 64 bits behind each mark are sorted. Equal ones give the distance between two copies.
3. The unbroken rows of equal bits with this distance are measured and weighed.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace

import numpy as np

from .. import config
from ..core.image import LoadedImage
from ..stego.raw import Layout, RawReader
from .content import Content, identify, recognize_strictly, text_length
from .text_search import pack

# Every limit was chosen with the development sets of tools/benchmark.
LIMIT = 100.0
"""Evidence that a find needs, in bits."""
PLANES = (0, 1, 2, 3, 4)
"""Above them, too few higher bits are left to tell a picture from hidden data."""
PATTERN = (1, 1, 0, 1, 0, 0)
WORD = 64
"""Bits behind a mark that must be the same."""
RHYTHMS = (*range(1, 11), 12, 15, 16, 18, 21, 24)
"""Words that repeat within themselves after so many bits come from even areas."""
CHUNK = 128 * 1024
MAX_MARKS = 3 << 18
"""Marks that are kept for one row of bits. This bounds the memory for every picture."""
MAX_GAPS = 12
"""Distances that are measured in one row of bits, the most frequent ones."""
LEAST_WORDS = 3
MAX_ROWS = 2000
"""Rows of equal bits that are measured for one distance."""
WEIGHED = 2
"""The longest ones that are weighed."""
SAMPLES = 1 << 20
"""Values of one row that are weighed."""
LEAST_DIFFERENT = 50
PER_PAIR = 6
"""How often the same two values can count."""
COMMON_STEPS = 2
"""A part that was made lighter or darker has one step, one with hidden data in it has two."""
WHOLE = 0.9
"""Damaged bits cut a row of copies into pieces. Together they still show this part of one copy."""
SLACK = 8
"""Beside the data, a few bits are equal by chance."""
MAX_FINDS = 20
MAX_PARTS = 20
STRIP = 192 * 1024
SAMPLE_BYTES = 4096


@dataclass(frozen=True)
class RepeatPart:
    """Copies that follow each other without a gap."""

    column: int
    row: int
    """The pixel that holds the first bit, counted from 0."""
    end_column: int
    end_row: int
    """The pixel that holds the last bit."""
    copies: float


@dataclass(frozen=True)
class RepeatHit:
    layout: Layout
    offset: int
    """Whole bytes in front of the first copy, in this layout."""
    block_bits: int
    """Length of one copy."""
    copies: float
    parts: tuple[RepeatPart, ...]
    """Where the copies are, the first MAX_PARTS of them."""
    part_count: int
    share: float
    """Part of the bits of this layout that the copies fill."""
    evidence: float
    content: Content
    """What one copy holds."""


@dataclass(frozen=True)
class _Find:
    names: str
    planes: tuple[int, ...]
    order: str
    gap: int
    block: int
    """Length of one copy, in values."""
    parts: np.ndarray
    """The first value of each part, and the one behind its last."""
    evidence: float

    def pixels(self) -> np.ndarray:
        return self.parts / len(self.names)

    def size(self) -> float:
        """Pixels that the copies fill."""
        return float((self.parts[:, 1] - self.parts[:, 0]).sum()) / len(self.names)


class _Values:
    """The samples of a picture in reading order. Only the lines in use are copied."""

    def __init__(self, turned: np.ndarray, names: str) -> None:
        number = "RGB".index(names) if len(names) == 1 else 0
        self.lines = turned if names == "RGB" else turned[:, :, number : number + 1]
        self.line = self.lines.shape[1] * self.lines.shape[2]
        self.count = len(self.lines) * self.line

    def read(self, begin: int, end: int) -> np.ndarray:
        first = begin // self.line
        part = np.ascontiguousarray(self.lines[first : -(-end // self.line)]).reshape(-1)
        return part[begin - first * self.line : end - first * self.line]


def _words(packed: np.ndarray, places: np.ndarray) -> np.ndarray:
    """The 64 bits that start at each place."""
    first, shift = places >> 3, (places & 7).astype(np.uint64)
    word = np.zeros(len(places), np.uint64)
    for number in range(WORD // 8):
        word = word << np.uint64(8) | packed[first + number]
    return word << shift | packed[first + WORD // 8] >> (np.uint64(8) - shift)


def _rhythmic(words: np.ndarray) -> np.ndarray:
    found = np.zeros(len(words), bool)
    for bits in RHYTHMS:
        found |= (words ^ words << np.uint64(bits)) >> np.uint64(bits) == 0
    return found


def _chosen(words: np.ndarray, halvings: int) -> np.ndarray:
    """One of 2 ** halvings words. It depends on the word alone, so all copies keep the same."""
    return (words * np.uint64(0x9E3779B97F4A7C15)) >> np.uint64(64 - halvings) == 0


def _marks(packed: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The words behind the marks, and the place of their first bit."""
    usable = len(packed) - WORD // 8
    words: list[np.ndarray] = [np.zeros(0, np.uint64)]
    places: list[np.ndarray] = [np.zeros(0, np.int64)]
    halvings = 0
    for begin in range(0, usable, CHUNK):
        part = packed[begin : min(begin + CHUNK, usable) + 1]
        pairs = part[:-1].astype(np.uint16) << 8 | part[1:]
        found = np.full(len(pairs), 255, np.uint8)
        for number, bit in enumerate(PATTERN):
            row = (pairs >> (8 - number)).astype(np.uint8)
            found &= row if bit else ~row
        where = np.flatnonzero(found)
        rows, columns = np.nonzero(np.unpackbits(found[where]).reshape(-1, 8))
        place = (where[rows] + begin) * 8 + columns
        word = _words(packed, place)
        good = ~_rhythmic(word)
        if halvings:
            good &= _chosen(word, halvings)
        words.append(word[good])
        places.append(place[good])
        while sum(map(len, words)) > MAX_MARKS:
            if halvings == 12:
                # Few words that occur very often. The first ones are enough.
                return np.concatenate(words)[:MAX_MARKS], np.concatenate(places)[:MAX_MARKS]
            halvings += 1
            for number, word in enumerate(words):
                good = _chosen(word, halvings)
                words[number], places[number] = word[good], places[number][good]
    return np.concatenate(words), np.concatenate(places)


def _gaps(words: np.ndarray, places: np.ndarray) -> Iterator[tuple[int, np.ndarray]]:
    """Distances after which several different words occur again, and the places of the first."""
    ordered = np.sort(words)
    again = np.unique(ordered[1:][ordered[1:] == ordered[:-1]])
    del ordered
    if len(again) < LEAST_WORDS:
        return
    numbers = np.minimum(np.searchsorted(again, words), len(again) - 1)
    known = again[numbers] == words
    numbers, places = numbers[known], places[known]
    order = np.argsort(numbers, kind="stable")
    numbers, places = numbers[order], places[order]
    pairs = np.flatnonzero(numbers[1:] == numbers[:-1])
    numbers, first = numbers[pairs], places[pairs]
    gaps, inverse, counts = np.unique(
        places[pairs + 1] - first, return_inverse=True, return_counts=True
    )
    for number in np.argsort(-counts, kind="stable")[:MAX_GAPS]:
        mine = inverse == number
        if len(np.unique(numbers[mine])) >= LEAST_WORDS:
            yield int(gaps[number]), np.sort(first[mine])


def _differences(packed: np.ndarray, gap: int, begin: int, end: int) -> np.ndarray:
    """The bytes from begin to end: a 1 for each bit that differs from the one `gap` bits later."""
    far, shift = divmod(gap, 8)
    later = np.zeros(end - begin + 1, np.uint8)
    part = packed[begin + far : end + far + 1]
    later[: len(part)] = part
    if shift:
        later[:-1] = later[:-1] << shift | later[1:] >> (8 - shift)
    return packed[begin:end] ^ later[:-1]


def _equal_row(packed: np.ndarray, count: int, gap: int, place: int) -> tuple[int, int]:
    """First and last place, around this one, of the bits that are equal `gap` bits later."""
    last = count - gap
    low, high = 0, last
    step, begin = 64, place // 8 + 1
    while begin > 0:
        start = max(0, begin - step)
        found = _differences(packed, gap, start, begin)
        where = np.flatnonzero(found)
        if len(where):
            value = int(found[where[-1]])
            low = (start + int(where[-1])) * 8 + 9 - (value & -value).bit_length()
            break
        begin, step = start, min(step * 4, CHUNK)
    step, end = 64, place // 8 + 1
    while end * 8 < last:
        stop = min(end + step, -(-last // 8))
        found = _differences(packed, gap, end, stop)
        where = np.flatnonzero(found)
        if len(where):
            value = int(found[where[0]])
            high = min(last, (end + int(where[0])) * 8 + 8 - value.bit_length())
            break
        end, step = stop, min(step * 4, CHUNK)
    return low, high


def _equal_rows(
    packed: np.ndarray, count: int, gap: int, places: np.ndarray
) -> list[tuple[int, int]]:
    rows: list[tuple[int, int]] = []
    end = -1
    for place in places.tolist():
        if place >= end:
            low, end = _equal_row(packed, count, gap, place)
            rows.append((low, end))
            if len(rows) == MAX_ROWS:
                break
    return rows


def _news(counts: np.ndarray) -> float:
    """Bits of information in a plane for somebody who knows the higher planes."""
    sums = counts.sum(1)
    counts, sums = counts[sums > 0], sums[sums > 0]
    share = np.maximum(counts / sums[:, None], 1e-12)
    return float((-(share * np.log2(share)).sum(1) * sums).sum() / sums.sum())


def _evidence(values: _Values, plane: int, gap: int, start: int, stop: int) -> float:
    """How strongly equal bits say that the plane repeats although the picture does not."""
    step = SAMPLES // 8
    blocks = [(start, stop)]
    if stop - start > SAMPLES:
        begins = np.linspace(start, stop - step, 8).astype(np.int64).tolist()
        blocks = [(begin, begin + step) for begin in begins]
    rest = np.uint8(255 & ~(1 << plane))
    pairs, steps = np.zeros((65536, 2), np.int64), np.zeros(511, np.int64)
    alone = np.zeros((256, 2), np.int64)
    for begin, end in blocks:
        here, there = values.read(begin, end), values.read(begin + gap, end + gap)
        # Differences in lower planes alone can come from data that is hidden there.
        other = (here ^ there) >> (plane + 1) != 0
        here, there = here[other], there[other]
        bit = here >> plane & 1
        here, there = (here & rest).astype(np.int32), (there & rest).astype(np.int32)
        for ones in (0, 1):
            mine = bit == ones
            pairs[:, ones] += np.bincount(here[mine] << 8 | there[mine], minlength=65536)
            alone[:, ones] += np.bincount(here[mine] >> (plane + 1), minlength=256)
        steps += np.bincount(there - here + 255, minlength=511)
    total = int(steps.sum())
    if total < LEAST_DIFFERENT:
        return 0.0
    # Two values count again only when their bit changes, because drawings repeat a few values.
    both = pairs.min(1)[pairs.any(1)]
    weight = len(both) + np.minimum(both, PER_PAIR - 1).sum()
    common = np.sort(steps)[-COMMON_STEPS:].sum() / total
    return float(weight * _news(alone) * (1 - common))


def _joined(parts: np.ndarray, slack: float = 0) -> np.ndarray:
    """Parts that touch or overlap become one."""
    parts = parts[np.argsort(parts[:, 0], kind="stable")]
    ends = np.maximum.accumulate(parts[:, 1])
    breaks = np.flatnonzero(parts[1:, 0] > ends[:-1] + slack)
    return np.stack((parts[np.r_[0, breaks + 1], 0], ends[np.r_[breaks, len(parts) - 1]]), 1)


def _covered(rows: list[tuple[int, int]], gap: int) -> int:
    """How many places of one copy these rows show. Copies with space between them leave it out."""
    parts = []
    for start, stop in rows:
        if stop - start >= gap:
            return gap
        begin = start % gap
        parts += [(begin, min(begin + stop - start, gap)), (0, max(0, begin + stop - start - gap))]
    joined = _joined(np.array(parts))
    return int((joined[:, 1] - joined[:, 0]).sum())


def _common(first: np.ndarray, second: np.ndarray) -> float:
    """How much of the smaller area both cover. The parts of each do not overlap."""
    one, two, union = (
        float((part[:, 1] - part[:, 0]).sum())
        for part in (first, second, _joined(np.concatenate((first, second))))
    )
    return (one + two - union) / max(min(one, two), 1e-9)


def _copies(words: np.ndarray, places: np.ndarray, start: int, block: int) -> np.ndarray:
    """Every place where the block at `start` begins again, by the marks in it."""
    inside = (places >= start) & (places + WORD <= start + block)
    known, first = np.unique(words[inside], return_index=True)
    if not len(known):
        return np.array([start])
    numbers = np.minimum(np.searchsorted(known, words), len(known) - 1)
    same = known[numbers] == words
    distance = (places[inside] - start)[first]
    starts, counts = np.unique(places[same] - distance[numbers[same]], return_counts=True)
    # A copy at the first pixel lacks the bits that are equal by chance in front of the others.
    return starts[(counts >= max(2, len(known) // 4)) & (starts > -block)]


def _look(
    packed: np.ndarray, values: _Values, names: str, plane: int, order: str, limit: float
) -> list[_Find]:
    """Every repetition in one row of bits. `values` are the samples that hold them."""
    finds: list[_Find] = []
    count = values.count
    marks = _marks(packed)
    for gap, places in _gaps(*marks):
        rows = _equal_rows(packed, count, gap, places)
        longest = sorted(rows, key=lambda row: row[0] - row[1])[:WEIGHED]
        evidence, low, high = max(
            (_evidence(values, plane, gap, low, high), low, high) for low, high in longest
        )
        if evidence < limit:
            continue
        if _covered(rows, gap) >= WHOLE * gap:
            block = gap
            parts = _joined(np.array([(start, stop + gap) for start, stop in rows]), SLACK)
        else:
            block = high - low
            parts = _joined(np.array([(low, high), (low + gap, high + gap)]))
        if any(_common(parts, find.parts) > 0.5 for find in finds):
            continue
        starts = _copies(*marks, low, block)
        # The last copy of a part can be cut off. The row of equal bits knows its end.
        before = np.searchsorted(parts[:, 0], starts, side="right") - 1
        starts = starts[(before < 0) | (starts >= parts[before, 1] - SLACK)]
        others = np.stack((np.maximum(starts, 0), np.minimum(starts + block, count)), 1)
        parts = _joined(np.concatenate((parts, others)), SLACK)
        finds.append(_Find(names, (plane,), order, gap, block, parts, evidence))
    return finds


def _exceeded(find: _Find, finds: list[_Find]) -> bool:
    size = find.size()
    return any(
        len(other.names) == 1
        and (other.order, other.planes) == (find.order, find.planes)
        and other.size() > 1.5 * size
        and _common(find.pixels(), other.pixels()) > 0.5
        for other in finds
    )


def _together(finds: list[_Find]) -> list[_Find]:
    """One entry for data that several channels or planes show."""
    result: list[_Find] = []
    # A channel without data can look equal in small areas. Then the others show more of it.
    finds = [find for find in finds if len(find.names) == 1 or not _exceeded(find, finds)]
    # RGB comes first, because each of its channels repeats as well.
    for find in sorted(finds, key=lambda f: (-len(f.names), f.order != "rows", -f.evidence)):
        for number, other in enumerate(result):
            if _common(find.pixels(), other.pixels()) < 0.5:
                continue
            same = (other.order, other.gap) == (find.order, find.gap)
            if find.planes[0] not in other.planes:
                if same and find.names == other.names:
                    planes = tuple(sorted((*other.planes, *find.planes), reverse=True))
                    result[number] = replace(other, planes=planes)
                    break
                continue
            # Two single channels with the same distance hold the data together.
            if same and len(other.planes) == 1 and find.names not in other.names:
                names = "".join(sorted(other.names + find.names, key="RGB".index))
                scale = len(names) / len(other.names)
                parts = np.rint(other.parts * scale).astype(np.int64)
                block = round(other.block * scale)
                result[number] = replace(other, names=names, parts=parts, block=block)
            break
        else:
            result.append(find)
    return sorted(result, key=lambda find: -find.evidence)[:MAX_FINDS]


def _content(image: LoadedImage, layout: Layout, first: int, size: int) -> tuple[int, Content]:
    """The first bit of something readable in one copy. The bits before it can be equal too."""
    for bit in range(first, first + SLACK + 1):
        reader = RawReader(image, replace(layout, skip_bits=bit % 8))
        start = reader.read(bit // 8, min(size, SAMPLE_BYTES))
        if recognize_strictly(start) or text_length(start):
            content = identify(reader.read(bit // 8, min(size, config.MAX_RAW_BYTES)))
            if content.kind != "unknown":
                return bit, content
    return first, Content("unknown")


def _hit(image: LoadedImage, find: _Find) -> RepeatHit:
    names, planes = len(find.names), len(find.planes)
    line = image.width if find.order == "rows" else image.height

    def pixel(value: int) -> tuple[int, int]:
        place, position = divmod(value // names, line)
        return (position, place) if find.order == "rows" else (place, position)

    sizes = find.parts[:, 1] - find.parts[:, 0]
    layout = Layout(find.names, find.planes, find.order)
    bits = find.block * planes
    first, content = _content(image, layout, int(find.parts[0, 0]) * planes, bits // 8)
    return RepeatHit(
        replace(layout, skip_bits=first % 8),
        first // 8,
        bits,
        float(sizes.sum() / find.block),
        tuple(
            RepeatPart(*pixel(start), *pixel(stop - 1), (stop - start) / find.block)
            for start, stop in find.parts[:MAX_PARTS].tolist()
        ),
        len(find.parts),
        float(sizes.sum() / (image.width * image.height * names)),
        find.evidence,
        content,
    )


def _rows_of_bits(values: _Values) -> Iterator[tuple[int, np.ndarray]]:
    """The packed bits of each plane, one plane at a time to save memory."""
    # Eight lines always fill whole bytes.
    step = max(1, STRIP // values.line // 8) * 8 * values.line
    for plane in PLANES:
        parts = []
        for begin in range(0, values.count, step):
            parts.append(pack(values.read(begin, min(begin + step, values.count)), (plane,)))
        yield plane, np.concatenate(parts)


def search_repeats(
    image: LoadedImage, orders: Sequence[str] = ("rows",), limit: float = LIMIT
) -> tuple[RepeatHit, ...]:
    """Bits that are stored at least twice, the strongest evidence first.

    In a palette file the same few colors decide all bits, so those say nothing about hidden data.
    """
    if image.has_palette:
        return ()
    finds: list[_Find] = []
    red, green, blue = (image.rgb[:, :, channel] for channel in range(3))
    gray = np.array_equal(red, green) and np.array_equal(red, blue)
    for order in orders:
        turned = image.rgb if order == "rows" else image.rgb.transpose(1, 0, 2)
        for names in ("R",) if gray else ("RGB", "R", "G", "B"):
            values = _Values(turned, names)
            for plane, packed in _rows_of_bits(values):
                finds += _look(packed, values, names, plane, order, limit)
    return tuple(_hit(image, find) for find in _together(finds))
