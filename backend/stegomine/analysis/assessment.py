"""Put the findings of one analysis together: what belongs to the same data, and what stays open.

Nothing here changes a result. Findings that share pixels are linked, because they do not confirm
each other, and the overview says how many separate lines of evidence there are. There is no score:
the tests are not independent, so their rates must not be multiplied.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace
from typing import Literal

from ..stego.container import HEADER_BYTES
from ..stego.engine import Detection, EmbedSettings
from ..stego.lsb import samples_needed
from ..stego.raw import Layout
from .evidence import LEVELS, Group, Level, describe_place
from .findings import Finding, Link, Place
from .layouts import LayoutHit
from .repeats import RepeatHit
from .text_search import TextHit

LineId = Literal["pixels", "content", "repetition", "file"]
LINES: dict[LineId, tuple[str, tuple[str, ...]]] = {
    "pixels": (
        "Pixel statistics",
        ("replaced_bits", "data_in_order", "chi_square", "sample_pairs", "impossible_colors"),
    ),
    "content": (
        "Content read from the pixels",
        ("stegomine_payload", "readable_layouts", "text_elsewhere"),
    ),
    "repetition": ("Repetition", ("repeated_bits",)),
    "file": (
        "File structure",
        (
            "pixel_section_bytes",
            "pixel_rows",
            "trailing_data",
            "standard_chunks",
            "unknown_chunks",
        ),
    ),
}
PIXEL_TESTS = LINES["pixels"][1]
STRENGTH: tuple[Level, ...] = (
    "confirmed",
    "suspected",
    "anomaly",
    "mixed",
    "ordinary",
    "no_result",
)
WORDS = {
    "confirmed": "confirmed",
    "suspected": "suspected hidden data",
    "anomaly": "an alarm",
    "mixed": "mixed signals",
    "ordinary": "nothing unusual",
    "no_result": "no result",
}

ONE_LINE = "These five tests read the same pixels, so together they are one line of evidence."
OTHER_PLANES = (
    "Hidden data in one plane can also raise alarms in the planes beside it. STEGOMINE does not "
    "say which plane is the right one."
)
UNKNOWN_KIND = (
    "STEGOMINE does not know which kind of picture this is, so the rates of all kinds together and "
    "of the worst kind are given."
)
STORED_ONCE = (
    "Encrypted or compressed data that is stored once cannot be recognized by reading it. Only the "
    "pixel statistics can notice it."
)
SCATTERED_TEXT = "Text that is scattered over the pixels or stored with gaps is not found."
HIGH_PLANES = (
    "Planes 6 and 7 are not estimated. Only the check of JPEG colors can notice data there."
)
RECOVERY = "The STEGOMINE header is valid. Only recovery checks the content behind it."
# The accepted limits of docs/benchmark-1.6.0-alarms.md.
LIMITS = (
    "Pictures with 16-bit color raise more false alarms than intended: 4.5% and 3.8% in two sets "
    "of unchanged pictures. The target of 3% was missed.",
    "Screenshots raise as many false alarms as in version 1.5.0: 4.5% and 5.5% in two sets of "
    "unchanged pictures. The intended improvement was not reached.",
    "Random data in the lowest stored plane of a picture with ordered dithering cannot be told "
    "apart from the dithering.",
    "The comparison of pixels with similar surroundings is switched off. It removed false alarms, "
    "mostly in screenshots, but also lost genuine finds.",
)
PLAYGROUND_SCOPE = (
    "The Playground examines only the pixels. Files, readable content and repeated bits are not "
    "searched here. Open a result as a stego image and analyze it to search them."
)


@dataclass(frozen=True)
class Line:
    """Findings that count as one piece of evidence, however many there are."""

    id: LineId
    title: str
    level: Level
    """The strongest level among the findings."""
    group: Group
    """The group of the finding that has this level."""
    text: str
    findings: tuple[str, ...]
    """The ids of all findings of this line."""


@dataclass(frozen=True)
class Overview:
    lines: tuple[Line, ...]
    disagreements: tuple[str, ...]
    """Where findings do not fit together."""
    notes: tuple[str, ...]
    """What to keep in mind when reading these findings."""
    not_examined: tuple[str, ...]
    """What no check has looked at, or cannot see."""
    limits: tuple[str, ...]
    """Known weaknesses of the pixel tests. Empty when they were not used."""


# One channel and plane, and the rectangles that are used there. A rectangle holds the first row,
# the one behind the last, and the same for columns.
Rectangle = tuple[int, int, int, int]
Area = dict[tuple[str, int], list[Rectangle]]


def _rectangles(first: int, stop: int, size: tuple[int, int], order: str) -> list[Rectangle]:
    """A run of pixels in reading order, as up to three rectangles."""
    width, height = size
    line = width if order == "rows" else height
    first, stop = max(0, first), min(stop, width * height)
    if first >= stop:
        return []
    top, left = divmod(first, line)
    bottom, right = divmod(stop, line)
    if top == bottom:
        parts = [(top, top + 1, left, right)]
    else:
        parts = [(top, top + 1, left, line), (top + 1, bottom, 0, line)]
        parts.append((bottom, bottom + 1, 0, right))
    parts = [part for part in parts if part[0] < part[1] and part[2] < part[3]]
    return parts if order == "rows" else [(c, d, a, b) for a, b, c, d in parts]


def _bits(layout: Layout, first: int, stop: int, size: tuple[int, int]) -> Area:
    """Exactly the pixels whose bits from `first` to `stop` of a layout are used."""
    step = len(layout.channels) * len(layout.planes)
    area: Area = {}
    for number, (channel, plane) in enumerate(
        (channel, plane) for channel in layout.channels for plane in layout.planes
    ):
        begin, end = -((number - first) // step), -((number - stop) // step)
        if found := _rectangles(begin, end, size, layout.order):
            area[channel, plane] = found
    return area


def _place(place: Place, size: tuple[int, int]) -> Area:
    width, height = size
    rows = (0, height)
    if place.start is not None and place.end is not None:
        rows = round(place.start * height), round(place.end * height)
    return {(channel, place.plane): [(*rows, 0, width)] for channel in place.channels}


def _common(first: Area, second: Area) -> tuple[Place, ...]:
    """The planes and channels in which both areas use the same pixels."""
    found: dict[int, str] = {}
    for channel, plane in first.keys() & second.keys():
        if any(
            max(a[0], b[0]) < min(a[1], b[1]) and max(a[2], b[2]) < min(a[3], b[3])
            for a in first[channel, plane]
            for b in second[channel, plane]
        ):
            found[plane] = found.get(plane, "") + channel
    return tuple(
        Place(plane, tuple(name for name in "RGB" if name in names))
        for plane, names in sorted(found.items())
        if set(names) & set("RGB")
    )


@dataclass(frozen=True)
class _Source:
    """Something that was read from the pixels, and where."""

    finding: str
    area: Area
    exact: bool = True
    """False for scattered data, of which only the planes and channels are known."""


def _sources(
    size: tuple[int, int],
    detection: Detection,
    layouts: Iterable[LayoutHit],
    texts: Iterable[TextHit],
    repeats: Iterable[RepeatHit],
) -> Iterator[_Source]:
    for header in detection.headers:
        settings = EmbedSettings.from_header(header)
        layout = Layout(settings.channels, settings.planes)
        if settings.scattered:
            whole = _bits(layout, 0, size[0] * size[1] * len(layout.channels) * 8, size)
            yield _Source("stegomine_payload", whole, exact=False)
        else:
            planes = len(settings.planes)
            stop = samples_needed(HEADER_BYTES, planes) * planes + header.body_length * 8
            yield _Source("stegomine_payload", _bits(layout, 0, stop, size))
    for name, hits in (("readable_layouts", layouts), ("text_elsewhere", texts)):
        for hit in hits:
            unit = hit.layout.bits_per_byte
            first = hit.layout.skip_bits + hit.offset * unit
            # Only the start of data of unknown length is known.
            stop = first + (hit.content.length or 1) * unit
            yield _Source(name, _bits(hit.layout, first, stop, size))
    for hit in repeats:
        layout = hit.layout
        line = size[0] if layout.order == "rows" else size[1]
        area: Area = {(name, plane): [] for name in layout.channels for plane in layout.planes}
        for part in hit.parts:
            first, last = (part.row, part.column), (part.end_row, part.end_column)
            if layout.order == "columns":
                first, last = first[::-1], last[::-1]
            # Not every channel of the first and last pixel belongs to the copies.
            edge = int(len(layout.channels) > 1)
            begin, end = first[0] * line + first[1] + edge, last[0] * line + last[1] + 1 - edge
            for found in area.values():
                found += _rectangles(begin, end, size, layout.order)
        yield _Source("repeated_bits", area)


def _alarm_places(finding: Finding) -> tuple[Place, ...]:
    """Where an alarm points. The two older tests read plane 0 of all channels."""
    if finding.level != "anomaly" or finding.id == "impossible_colors":
        return ()
    return finding.places or (Place(0, ("R", "G", "B")),)


def _merged(places: Iterable[Place]) -> tuple[Place, ...]:
    found: dict[int, set[str]] = {}
    for place in places:
        found.setdefault(place.plane, set()).update(place.channels)
    return tuple(
        Place(plane, tuple(name for name in "RGB" if name in names))
        for plane, names in sorted(found.items())
    )


def describe_places(places: Iterable[Place]) -> str:
    return "; ".join(describe_place(place.plane, place.channels) for place in places)


def relate(
    findings: tuple[Finding, ...],
    size: tuple[int, int],
    detection: Detection,
    layouts: tuple[LayoutHit, ...] = (),
    texts: tuple[TextHit, ...] = (),
    repeats: tuple[RepeatHit, ...] = (),
) -> tuple[Finding, ...]:
    """Link the findings that use the same bits. `size` is the width and height of the picture."""
    sources = list(_sources(size, detection, layouts, texts, repeats))
    if not sources:
        return findings
    titles = {item.id: item.title for item in findings}
    shared: dict[tuple[str, str], list[Place]] = {}
    exact: dict[tuple[str, str], bool] = {}

    def add(first: str, second: str, places: tuple[Place, ...], known: bool) -> None:
        if places:
            for pair in ((first, second), (second, first)):
                shared.setdefault(pair, []).extend(places)
                exact[pair] = exact.get(pair, False) or known

    for item in findings:
        for place in _alarm_places(item):
            area = _place(place, size)
            for source in sources:
                # Scattered data has no rows that could be compared with those of an alarm.
                if source.exact or place.start is None:
                    add(item.id, source.finding, _common(area, source.area), source.exact)
    for number, first in enumerate(sources):
        for second in sources[number + 1 :]:
            if first.finding != second.finding and first.exact and second.exact:
                add(first.finding, second.finding, _common(first.area, second.area), True)

    def links(item: Finding) -> tuple[Link, ...]:
        found = []
        for (own, other), places in shared.items():
            if own == item.id:
                places = _merged(places)
                where = describe_places(places)
                text = (
                    f"{titles[other]}: both point to the same part of {where}."
                    if exact[own, other]
                    else f"{titles[other]}: both use {where}. The data is scattered, so the exact "
                    "places are not compared."
                )
                found.append(Link(other, "same_data", text, places))
        return tuple(found)

    return tuple(replace(item, related=(*item.related, *links(item))) for item in findings)


def _line_text(line: LineId, found: list[Finding]) -> str:
    if line == "pixels":
        counts = [
            (sum(item.level == level for item in found), WORDS[level])
            for level in STRENGTH
            if any(item.level == level for item in found)
        ]
        parts = [f"{count} with {words}" for count, words in counts]
        return f"{len(found)} tests: {', '.join(parts)}. {ONE_LINE}"
    shown = [item for item in found if item.level in ("confirmed", "suspected", "mixed")]
    if shown:
        return (
            "; ".join(f"{item.title}: {LEVELS[item.level].label.lower()}" for item in shown) + "."
        )
    if all(item.level == "no_result" for item in found):
        return "Not searched."
    unread = [item.title for item in found if item.level == "no_result"]
    return "Nothing found." + (f" No result: {'; '.join(unread)}." if unread else "")


def _lines(findings: tuple[Finding, ...]) -> Iterator[Line]:
    for name, (title, ids) in LINES.items():
        found = [item for item in findings if item.id in ids]
        if not found:
            continue
        strongest = min(found, key=lambda item: STRENGTH.index(item.level))
        yield Line(
            name,
            title,
            strongest.level,
            strongest.group,
            _line_text(name, found),
            tuple(item.id for item in found),
        )


def _disagreements(findings: tuple[Finding, ...]) -> Iterator[str]:
    tests = [item for item in findings if item.id in PIXEL_TESTS]
    alarms = [item for item in tests if item.level == "anomaly"]
    quiet = [item for item in tests if item.level in ("ordinary", "mixed")]
    if alarms and quiet:
        yield (
            f"Alarm: {'; '.join(item.title for item in alarms)}. No alarm: "
            f"{'; '.join(item.title for item in quiet)}. Each test sees only some ways to store "
            "data, so this alone settles nothing."
        )
    for item in tests:
        if item.level == "mixed":
            sources = dict.fromkeys(r.source for r in item.reasons if r.kind == "against")
            if sources:
                yield f"{item.title}: {'; '.join(sources)} speaks against an alarm."
    read = [item for item in findings if item.id in (*LINES["content"][1], "repeated_bits")]
    if any(item.level in ("confirmed", "suspected") for item in read):
        for item in alarms:
            linked = {
                (place.plane, name)
                for link in item.related
                if link.kind == "same_data"
                for place in link.places
                for name in place.channels
            }
            open_places = _merged(
                Place(place.plane, rest)
                for place in _alarm_places(item)
                if (rest := tuple(n for n in place.channels if (place.plane, n) not in linked))
            )
            if open_places:
                yield (
                    f"{item.title}: the alarm for {describe_places(open_places)} is not explained "
                    "by the data that was read."
                )


def overview(findings: tuple[Finding, ...], *, palette: bool = False) -> Overview:
    """The findings of a whole analysis as separate lines of evidence."""
    tests = [item for item in findings if item.id in PIXEL_TESTS]
    alarm = any(item.level == "anomaly" for item in tests)
    notes = []
    if any(item.level == "confirmed" for item in findings):
        notes.append(RECOVERY)
    if alarm:
        notes.append(OTHER_PLANES)
    if any(item.reference for item in tests):
        notes.append(UNKNOWN_KIND)
    missing = [
        f"{item.title}: {reason.text}"
        for item in findings
        if item.level == "no_result"
        for reason in item.reasons[:1]
    ]
    if not palette:
        missing.append(HIGH_PLANES)
    missing += [STORED_ONCE, SCATTERED_TEXT]
    return Overview(
        lines=tuple(_lines(findings)),
        disagreements=tuple(_disagreements(findings)),
        notes=tuple(notes),
        not_examined=tuple(missing),
        limits=() if palette else LIMITS,
    )


def in_original(before: tuple[Finding, ...], after: tuple[Finding, ...]) -> tuple[str, ...]:
    """Tests whose alarm or mixed signals the unchanged image already had at the same level."""
    levels = {item.id: item.level for item in before}
    return tuple(
        item.id
        for item in after
        if item.level in ("anomaly", "mixed") and levels.get(item.id) == item.level
    )
