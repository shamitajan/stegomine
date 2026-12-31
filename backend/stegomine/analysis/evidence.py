"""How findings are described: the kinds of evidence, their names, and what they are compared with.

Every view of the application and every report takes its words from here.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal

from .rates import RATES

# How strong a finding is.
# confirmed: a valid STEGOMINE header, checked by signature, checksum and field rules.
# suspected: the file holds bytes that could be hidden data, and they can be pointed at.
# anomaly: a statistic is unusual. That alone does not show that anything is hidden.
Level = Literal["confirmed", "suspected", "anomaly", "mixed", "ordinary", "no_result"]
# What a finding is based on. A strong level never turns one kind into another.
Kind = Literal["confirmed", "observation", "statistical", "estimate"]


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


def agreement(count: int) -> int:
    """Ordinary images in which at least this many pixel tests raised an alarm."""
    return sum(RATES["alarms"][count:])


def vocabulary() -> dict[str, dict[str, Term]]:
    """All names and their meaning, for the interface and the reports."""
    return {"levels": LEVELS, "kinds": KINDS}
