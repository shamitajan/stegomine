"""How findings are described: the kinds of evidence, their names, and what they are compared with.

Every view of the application and every report takes its words from here.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Literal

from .rates import RATES

# How strong a finding is.
# confirmed: a valid STEGOMINE header, checked by signature, checksum and field rules.
# suspected: the file holds bytes that could be hidden data, and they can be pointed at.
# anomaly: a statistic is unusual. That alone does not show that anything is hidden.
Level = Literal["confirmed", "suspected", "anomaly", "mixed", "ordinary", "no_result"]
# What a finding is based on. A strong level never turns one kind into another.
Kind = Literal["confirmed", "observation", "statistical", "estimate"]

# Under which heading a finding is shown. It follows from the level and the kind.
Group = Literal[
    "confirmed", "observations", "statistics", "estimates", "inconclusive", "nothing_found"
]
# Why a check gives less than an alarm, or why a part of an alarm does not count.
ReasonKind = Literal["against", "incomplete", "not_counted", "unsuitable", "no_limit"]
# Why two findings are not independent of each other.
LinkKind = Literal["same_measurement", "requires", "same_data"]


@dataclass(frozen=True)
class Term:
    label: str
    short: str
    """For narrow tables."""
    meaning: str


LEVELS: dict[Level, Term] = {
    "confirmed": Term(
        "Confirmed", "Confirmed", "A valid STEGOMINE header was read from the pixels."
    ),
    "suspected": Term(
        "Suspected hidden data",
        "Suspected",
        "The file holds bytes that do not belong to the picture. They may be harmless.",
    ),
    "anomaly": Term(
        "Statistical anomaly",
        "Anomaly",
        "A measurement is unusual. Ordinary images cause this too.",
    ),
    "mixed": Term("Mixed signals", "Mixed", "Only part of the evidence points to a change."),
    "ordinary": Term(
        "Nothing unusual",
        "Ordinary",
        "The check found nothing. That does not rule out hidden data.",
    ),
    "no_result": Term("No result", "No result", "The check does not suit this image."),
}
KINDS: dict[Kind, Term] = {
    "confirmed": Term(
        "Confirmed finding",
        "Confirmed",
        "Data was read and its own checksums match. This says what is stored, not why.",
    ),
    "observation": Term(
        "Direct observation",
        "Observed",
        "Read directly from the file and repeatable. What it means is open.",
    ),
    "statistical": Term(
        "Statistical observation",
        "Statistical",
        "A measurement compared with ordinary images. It never proves hidden data.",
    ),
    "estimate": Term(
        "Estimate",
        "Estimate",
        "Calculated with a method that has an error. It never proves hidden data.",
    ),
}

GROUPS: dict[Group, Term] = {
    "confirmed": Term(
        "Confirmed",
        "Confirmed",
        "A valid STEGOMINE header, or a complete file whose own checksums match. Why it is there "
        "remains open.",
    ),
    "observations": Term(
        "Direct observations",
        "Observed",
        "Something that can be read and pointed at. It may be harmless.",
    ),
    "statistics": Term(
        "Statistical observations",
        "Statistical",
        "Unusual measurements. Ordinary images cause them too.",
    ),
    "estimates": Term(
        "Estimates",
        "Estimates",
        "Unusual shares of replaced bits, calculated with a method that has an error.",
    ),
    "inconclusive": Term(
        "Inconclusive",
        "Inconclusive",
        "Checks with mixed signals or without a result. They neither show nor rule out hidden "
        "data. Each one names the reason.",
    ),
    "nothing_found": Term(
        "Nothing found",
        "Nothing found",
        "Checks without a find. That does not rule out hidden data.",
    ),
}
REASONS: dict[ReasonKind, Term] = {
    "against": Term(
        "Speaks against it", "Against", "The picture or another check contradicts an alarm."
    ),
    "incomplete": Term(
        "Incomplete", "Incomplete", "Only some of the channels, rows or signs that are needed."
    ),
    "not_counted": Term(
        "Not counted",
        "Not counted",
        "This part of an alarm does not count. The rest of the alarm stays.",
    ),
    "unsuitable": Term(
        "Not suitable", "Not suitable", "The check cannot say anything about this image."
    ),
    "no_limit": Term(
        "No tested limit",
        "No limit",
        "The value is measured, but it was never tested which values are unusual.",
    ),
}
LINKS: dict[LinkKind, Term] = {
    "same_measurement": Term(
        "Same measurement",
        "Same measurement",
        "Both tests read the same estimates, so they do not confirm each other.",
    ),
    "requires": Term(
        "Needs this result",
        "Needs",
        "This test raises an alarm only when the other estimate agrees.",
    ),
    "same_data": Term(
        "May come from the same data",
        "Same data",
        "Both findings point to the same planes and channels, and to the same rows where these are "
        "known. This changes neither result.",
    ),
}
# Headings of the details of a finding.
NOTES: dict[str, Term] = {
    "size": Term("Estimated size", "Size", "How much data would explain the alarm."),
    "supported_by": Term(
        "Related tests with an alarm (same pixels, not independent)",
        "Related alarms",
        "Other pixel tests that raise an alarm. They read the same pixels, so several alarms are "
        "one line of evidence.",
    ),
    "reasons": Term("Reasons", "Reasons", "Why the result is not an alarm, or not a whole one."),
    "related": Term("Related findings", "Related", "Findings that are not independent."),
    "reference": Term(
        "Compared with ordinary images",
        "Ordinary images",
        "How often ordinary images reach the same result in the same test.",
    ),
    "false_finds": Term(
        "Wrong finds in ordinary images",
        "Wrong finds",
        "How often this search reported something in unchanged images.",
    ),
    "measurements": Term(
        "Values and limits",
        "Values",
        "The measured values and the limits they are compared with.",
    ),
}


def describe_place(plane: int, channels: Iterable[str]) -> str:
    names = [{"R": "red", "G": "green", "B": "blue"}[name] for name in channels]
    joined = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return f"plane {plane} in {joined}"


@dataclass(frozen=True)
class Reason:
    """One cause of a result, recorded where the decision is made."""

    kind: ReasonKind
    source: str
    """The check or the property of the picture that it comes from."""
    text: str
    plane: int | None = None
    channels: tuple[str, ...] = ()
    """Empty when the reason holds for the whole image."""
    start: float | None = None
    end: float | None = None
    """Rows, as shares of the image height from the top."""
    where: str = field(init=False)
    """The place in words. Empty when the reason holds for the whole image."""

    def __post_init__(self) -> None:
        where = ""
        if self.plane is not None:
            where = describe_place(self.plane, self.channels)
            if self.start is not None and self.end is not None:
                where += f", rows from {self.start * 100:.1f}% to {self.end * 100:.1f}%"
        object.__setattr__(self, "where", where)


@dataclass(frozen=True)
class Measurement:
    """A value and the limit it is compared with."""

    plane: int
    channel: str
    value: float
    limit: float
    reached: bool
    """Whether everything that this channel needs for an alarm is there. The level of the finding
    also depends on the other channels and on what speaks against it."""


@dataclass(frozen=True)
class Reference:
    """How often ordinary images reach the same result in the same test."""

    tested: int
    reached: int
    highest: float
    """The share in the kind of picture where it happens most."""
    highest_group: str
    text: str


@dataclass(frozen=True)
class SizeRange:
    """How much data would explain an alarm. It has no meaning when the alarm is false."""

    low_bytes: int
    high_bytes: int
    text: str


# Limits of the range around an estimate, as factors. They were chosen with test images of version
# 1.4.0, so that at least 90% of the true sizes lie inside when 5% or more is filled.
IN_ORDER, SCATTERED = (0.75, 1.5), (0.7, 1.6)


def _rounded(value: float) -> int:
    """Two digits, so that a range does not look more exact than it is."""
    digits = max(0, len(str(int(value))) - 2)
    return round(value / 10**digits) * 10**digits


def group(level: Level, kind: Kind) -> Group:
    """Where a finding is shown. A level or kind never changes because of it."""
    if level == "ordinary":
        return "nothing_found"
    if level == "no_result" or (level == "mixed" and kind != "observation"):
        return "inconclusive"
    if kind == "confirmed":
        return "confirmed"
    if kind == "observation":
        return "observations"
    return "estimates" if kind == "estimate" else "statistics"


def size_range(
    bits: Iterable[tuple[int, float]], limits: tuple[float, float], how: str
) -> SizeRange:
    """`bits` holds, for each plane, the channels that stand out and the estimated bits of one.

    A picture often makes other planes stand out too, so the lower end counts only the strongest.
    Data can also fill channels that do not stand out, so the upper end counts all three.
    """
    found = list(bits)
    low = _rounded(max(count * each for count, each in found) * limits[0] / 8)
    high = _rounded(sum(3 * each for _, each in found) * limits[1] / 8)
    text = (
        f"About {low:,} to {high:,} bytes, if this alarm is right and the data was stored {how}. "
        "This is a rough estimate."
    )
    return SizeRange(low, high, text)


def share(count: int, total: int) -> str:
    value = count / total * 100 if total else 0
    return "under 0.1%" if 0 < value < 0.1 else f"{value:.1f}%" if count else "none"


def reference(test: str, level: Level) -> Reference | None:
    """The measured rate for an alarm or mixed signals. Other results need none."""
    counts = RATES["tests"].get(test, {}).get(level)
    if counts is None:
        return None
    sizes = RATES["groups"]
    tested, reached = sum(sizes.values()), sum(counts.values())
    group = max(counts, key=lambda name: counts[name] / sizes[name])
    highest = counts[group] / sizes[group]
    text = f"{reached:,} of {tested:,} ordinary images in a test had the same result here"
    if reached:
        most = share(counts[group], sizes[group])
        text += f" ({share(reached, tested)}), most often in {group} ({most})"
    text += ". This is not the chance that this image holds hidden data."
    return Reference(tested, reached, highest, group, text)


# Wrong finds of the two searches in unchanged images, from `validation-4`, as published in
# docs/benchmark-1.6.0-text.md and docs/benchmark-1.6.0-repeats.md.
SEARCHES = {
    "text_elsewhere": Reference(
        6_997,
        5,
        1 / 400,
        "pictures with 16-bit color and dithered pictures",
        "5 of 6,997 unchanged images in a test had a wrong find (under 0.1%), most often pictures "
        "with 16-bit color and dithered pictures (1 of 400 each). This is not the chance that this "
        "find is wrong.",
    ),
    "repeated_bits": Reference(
        6_760,
        0,
        0.0,
        "no kind of picture",
        "None of 6,760 unchanged images in a test had a wrong find. The true rate can be up to "
        "0.06%. Watermarks and editing programs can leave repeated bits too. This is not the "
        "chance that this find is hidden data.",
    ),
}


def false_finds(search: str) -> Reference | None:
    """How often a search reports something in unchanged images, or None when not measured."""
    return SEARCHES.get(search)


def agreement(count: int) -> int:
    """Ordinary images in which at least this many pixel tests raised an alarm."""
    return sum(RATES["alarms"][count:])


def vocabulary() -> dict[str, dict[str, Term]]:
    """All names and their meaning, for the interface and the reports."""
    return {
        "levels": LEVELS,
        "kinds": KINDS,
        "groups": GROUPS,
        "reasons": REASONS,
        "links": LINKS,
        "notes": NOTES,
    }
