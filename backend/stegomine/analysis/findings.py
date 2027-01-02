"""Turn measurements into indicators, each with its evidence and an innocent explanation.

No indicator claims that an image does or does not contain hidden data. The only certain
result is the presence of a STEGOMINE header, which is reported separately as identified.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from itertools import combinations

import numpy as np

from ..stego.engine import Detection
from .colors import ColorCheck, Run
from .content import Extra
from .evidence import (
    IN_ORDER,
    SCATTERED,
    Group,
    Kind,
    Level,
    LinkKind,
    Measurement,
    Reason,
    ReasonKind,
    Reference,
    SizeRange,
    agreement,
    false_finds,
    group,
    reference,
    share,
    size_range,
)
from .layouts import LayoutHit, describe_content, describe_layout
from .metadata import Metadata
from .rates import RATES
from .repeats import RepeatHit
from .statistics import ChannelStatistics
from .structure import LARGE_BYTES, PixelData, SectionNote
from .surroundings import Picture, Spot
from .surroundings import Reason as Contradiction
from .text_search import TextHit
from .transparency import Transparency
from .weighted import PLANES, Stretch, WeightedPlane, contradicts

REPLACED_TITLE = "Replaced bits by plane"
ORDER_TITLE = "Data stored in order"
CHI_TITLE = "Evenness of value pairs (chi-square)"
PAIRS_TITLE = "Estimated LSB replacement (sample pairs)"
COLORS_TITLE = "Colors that JPEG cannot produce"
REPEATED_TITLE = "Repeated bits"
FLAT_AREAS, FEW_COLORS = "Areas of one color", "Number of different colors"
PALETTE, PIXELS, CHANNEL_COUNT = "Color palette", "Usable pixels", "Number of channels"
JPEG_ORIGIN, ROWS_TITLE = "Origin of the picture", "Rows"
HIGHER_BITS = "Bits that follow from higher bits"
SAME_SURROUNDINGS, DITHERING = "Pixels with the same surroundings", "Ordered dithering"

CHI_THRESHOLD = 0.95
# The pair estimate is less precise for small images, so they need a higher value.
PAIR_MINIMUM, PAIR_MAXIMUM, PAIR_SCALE = 0.05, 0.25, 50
# Sequential embedding raises both measures. When the chi-square test points to a large
# area but the pair estimate stays far below it, natural texture is the likelier cause.
PAIR_SUPPORT = 0.40

# Limits for the weighted stego-image results. They were chosen with the tuning and validation
# images of tools/benchmark and must not be changed without a new test set.
SHARE_LIMIT, SHARE_ERRORS = 0.03, 1.5
# One channel alone needs twice the limit. In the planes above this one it is only mixed, because
# coarse steps in the picture itself often stand out there in one channel.
ONE_CHANNEL, ONE_CHANNEL_PLANES = 2, 5
# A standard error above this says more about the image than about any hidden data.
ERROR_MAXIMUM = 0.25


@dataclass(frozen=True)
class RowRule:
    """When the rows of one channel stand out."""

    inside: float
    outside: float
    strength: float


ROWS = RowRule(0.5, 0.5, 5)
ROWS_ONE_CHANNEL = RowRule(0.7, 0.3, 12)
# Share of rows that two channels must have in common.
ROWS_SHARED = 0.5

# Limits for impossible colors, chosen with the validation images of version 1.4.0.
COLORS_CHECKED, COLORS_FOUND = 5_000, 8
# So many possible colors that are not gray must show that the picture came from a JPEG file.
COLORS_POSSIBLE = 1_000
# Changes that are spread over the whole picture differ little between its parts. When many pixels
# are changed, chance plays a smaller part and the parts must be more alike.
COLORS_FEW, UNEVEN_FEW, UNEVEN_MANY = 0.05, 0.35, 0.12
# From here on, a resized or recolored picture looks the same.
COLORS_MAXIMUM = 0.45
RUN_COUNT, RUN_INSIDE, RUN_OUTSIDE, RUN_EVENNESS = 16, 0.25, 0.002, 0.5
# Changed values leave at most this share of the calm pixels nearby.
RUN_CALM = 0.75
# Pixels between the end of the run and the side of the picture.
RUN_MARGIN = 16
# At least this share of the rows must have flat tiles without changes to withdraw an alarm.
UNTOUCHED = 0.8
# At most 256 colors make coarse steps that look like replaced bits. Hidden bits would have added
# colors that differ from others in one bit, so at least this share of them would have such a twin.
TWINS = 0.3

# Counts how often the results of a test changed under the same rule text. Saved experiments hold
# it, so that an old level is not mistaken for an error. The checks against the picture itself
# (filled planes and ordered dithering) changed these four after version 1.5.0.
RULE_VERSIONS = {"replaced_bits": 2, "data_in_order": 2, "chi_square": 2, "sample_pairs": 2}


def _notice() -> str:
    images = sum(RATES["groups"].values())
    alarms = agreement(1)
    worst = max(RATES["any"], key=lambda name: RATES["any"][name] / RATES["groups"][name])
    return (
        "Statistical results are indicators, not proof. Ordinary images can trigger them, and "
        f"hidden data can avoid them. In a test with {images:,} ordinary images, {alarms:,} "
        f"({share(alarms, images)}) showed a statistical anomaly, most often in {worst}."
    )


NOTICE = _notice()


PALETTE_NOTE = (
    "This image uses a color palette. Neighboring colors then differ in large steps, much as they "
    "do when bits are replaced, so the pixel tests would often raise a false alarm. They give no "
    "result."
)


@dataclass(frozen=True)
class Place:
    """Where a finding points."""

    plane: int
    channels: tuple[str, ...]
    start: float | None = None
    end: float | None = None
    """Rows, as shares of the image height from the top."""


@dataclass(frozen=True)
class Link:
    """Another finding that is not independent of this one."""

    finding: str
    """Its id."""
    kind: LinkKind
    text: str
    places: tuple[Place, ...] = ()
    """What both have in common. Empty when the link does not depend on a place."""


@dataclass(frozen=True)
class Finding:
    id: str
    level: Level
    title: str
    measured: str
    rule: str
    meaning: str
    innocent_explanation: str
    places: tuple[Place, ...] = ()
    kind: Kind = "observation"
    """What the finding is based on, whatever its level."""
    size: SizeRange | None = None
    """How much data would explain an alarm."""
    supported_by: tuple[str, ...] = ()
    """Titles of other pixel tests that raise an alarm too."""
    contradicted_by: tuple[str, ...] = ()
    """What speaks against an alarm, which then is only a mixed signal."""
    reference: Reference | None = None
    """How often ordinary images reach the same result."""
    reasons: tuple[Reason, ...] = ()
    """Why the result is not an alarm, or why a part of the alarm does not count."""
    related: tuple[Link, ...] = ()
    measurements: tuple[Measurement, ...] = ()
    """The values of a pixel test and their limits, by plane and channel."""
    false_finds: Reference | None = field(default=None, metadata={"exported": False})
    """How often this search reports something in unchanged images."""
    group: Group = field(init=False)
    """Where the finding is shown. It follows from the level and the kind."""
    rule_version: int = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "group", group(self.level, self.kind))
        object.__setattr__(self, "rule_version", RULE_VERSIONS.get(self.id, 1))


def _percent(value: float) -> str:
    return f"{value * 100:.1f}%"


def _payload(detection: Detection) -> Finding | None:
    rule = "A STEGOMINE header must match its signature, checksum and every field rule."
    if detection.headers:
        encrypted = sum(header.encrypted for header in detection.headers)
        count = len(detection.headers)
        noun = "payload header" if count == 1 else "payload headers"
        return Finding(
            "stegomine_payload",
            "confirmed",
            "STEGOMINE payload present",
            f"{count} valid {noun}, {encrypted} encrypted",
            rule,
            "This identifies a payload written by STEGOMINE. It is not a statistical estimate.",
            "None. A valid header does not occur by chance in practice.",
            kind="confirmed",
        )
    if detection.damaged or detection.unsupported_version is not None:
        damaged = detection.unsupported_version is None
        return Finding(
            "stegomine_payload",
            "suspected",
            "Damaged STEGOMINE header" if damaged else "STEGOMINE payload from another version",
            "Signature found, header not valid"
            if damaged
            else f"Format version {detection.unsupported_version}",
            rule,
            "The image very likely held a STEGOMINE payload and was changed afterwards."
            if damaged
            else "This version of STEGOMINE cannot read the payload.",
            "A four-byte signature can appear by chance, but this is extremely rare.",
        )
    return None


def _ordered(names: Iterable[str]) -> tuple[str, ...]:
    return tuple(name for name in "RGB" if name in names)


def _only_some(all_names: Iterable[str], found: Iterable[str], what: str) -> list[Reason]:
    """Data hidden in every channel would raise all of them."""
    found = _ordered(found)
    if len(found) == len(set(all_names)):
        return []
    channels = "Only one channel is" if len(found) == 1 else f"Only {len(found)} channels are"
    return [Reason("incomplete", CHANNEL_COUNT, f"{channels} {what}.", 0, found)]


def _estimate_disagrees(channels: tuple[ChannelStatistics, ...]) -> list[Reason]:
    below = [
        item.channel
        for item in channels
        if _usable(plane := item.weighted.planes[0]) and plane.estimate <= _limit(plane)
    ]
    if not below:
        return []
    text = "The estimate of replaced bits in plane 0 is not above its limit."
    return [Reason("against", REPLACED_TITLE, text, 0, tuple(below))]


def _highest_p(tested) -> tuple[Measurement, ...]:
    highest: dict[str, float] = {}
    for channel, point in tested:
        highest[channel.channel] = max(highest.get(channel.channel, 0.0), point.p_value)
    return tuple(
        Measurement(0, name, value, CHI_THRESHOLD, value > CHI_THRESHOLD)
        for name, value in highest.items()
    )


def _chi_square(channels: tuple[ChannelStatistics, ...]) -> Finding:
    rule = (
        f"Reported as an anomaly when p is above {CHI_THRESHOLD} for a part of the image, "
        "counted from the top left, in every channel, the sample pair estimate agrees and the "
        "estimate of replaced bits in plane 0 is above its limit. Reported as mixed otherwise."
    )
    meaning = (
        "Overwriting LSBs evens out the counts of neighboring values such as 100 and 101. "
        "The test is strongest for data stored in order from the top left, and it usually "
        "misses small scattered payloads."
    )
    innocent = (
        "Fine texture, camera noise, small images and heavy editing can also make value pairs even."
    )
    tested = [
        (channel, point)
        for channel in channels
        for point in channel.chi_square
        if point.p_value is not None
    ]
    if not tested:
        return Finding(
            "chi_square",
            "no_result",
            CHI_TITLE,
            "Too few pixels or color values to test",
            rule,
            meaning,
            innocent,
            reasons=(Reason("unsuitable", PIXELS, "Too few pixels or color values to test."),),
        )
    # Real data hidden in all three channels raises all of them. JPEG compression and color
    # processing often raise one or two, so those are reported as mixed.
    names = {channel.channel for channel, _ in tested}
    reach = {
        channel.channel: point.portion for channel, point in tested if point.p_value > CHI_THRESHOLD
    }
    if not reach:
        highest = max(point.p_value for _, point in tested)
        return Finding(
            "chi_square",
            "ordinary",
            CHI_TITLE,
            f"Highest p-value {highest:.3f}",
            rule,
            meaning,
            innocent,
            measurements=_highest_p(tested),
        )
    supported = {
        item.channel
        for item in channels
        if item.channel in reach
        and (
            item.sample_pair_estimate is None
            or item.sample_pair_estimate >= PAIR_SUPPORT * reach[item.channel]
        )
    }
    measured = f"p above {CHI_THRESHOLD} up to {_percent(max(reach.values()))} of the image, in "
    measured += _names(reach)
    confirmed = _lowest_plane_agrees(channels)
    if len(supported) < len(reach):
        measured += ", but the sample pair estimate does not agree"
    elif not confirmed:
        measured += ", but the estimate of replaced bits does not agree"
    alarm = supported == names and confirmed
    return Finding(
        "chi_square",
        "anomaly" if alarm else "mixed",
        CHI_TITLE,
        measured,
        rule,
        meaning,
        innocent,
        contradicted_by=(PAIRS_TITLE,)
        if len(supported) < len(reach)
        else ()
        if confirmed
        else (REPLACED_TITLE,),
        reasons=()
        if alarm
        else (
            *_only_some(names, reach, "above the limit"),
            *(
                [
                    Reason(
                        "against",
                        PAIRS_TITLE,
                        "The sample pair estimate is far below what this test would need.",
                        0,
                        _ordered(set(reach) - supported),
                    )
                ]
                if len(supported) < len(reach)
                else []
            ),
            *_estimate_disagrees(channels),
        ),
        measurements=_highest_p(tested),
    )


def pair_threshold(channels: tuple[ChannelStatistics, ...]) -> float:
    pixels = sum(channels[0].histogram)
    return min(PAIR_MAXIMUM, max(PAIR_MINIMUM, PAIR_SCALE / math.sqrt(pixels)))


def _sample_pairs(channels: tuple[ChannelStatistics, ...]) -> Finding:
    threshold = pair_threshold(channels)
    rule = (
        f"Reported as an anomaly when the estimate is above {_percent(threshold)} in every "
        "channel and the estimate of replaced bits in plane 0 is above its limit. Reported as "
        "mixed when only part of this is true. Smaller images need a higher value."
    )
    meaning = (
        "Compares neighboring pixels to estimate how many LSBs were replaced. It is "
        "strongest for scattered data."
    )
    innocent = (
        "Noise, sharpening, fine texture and earlier JPEG compression shift the estimate, "
        "above all in small images. Data stored in order makes it less accurate."
    )
    known = [item for item in channels if item.sample_pair_estimate is not None]
    if not known:
        return Finding(
            "sample_pairs",
            "no_result",
            PAIRS_TITLE,
            "The method has no solution for this image",
            rule,
            meaning + " It often has no solution when nearly every LSB was replaced.",
            innocent,
            reasons=(Reason("unsuitable", PIXELS, "The method has no solution for these pixels."),),
        )
    above = [item for item in known if item.sample_pair_estimate > threshold]
    values = ", ".join(
        f"{_name(item)} {_percent(max(0.0, item.sample_pair_estimate))}" for item in known
    )
    values = values[0].upper() + values[1:]
    every = len(above) == len(known)
    confirmed = _lowest_plane_agrees(channels)
    if every and not confirmed:
        values += ". The estimate of replaced bits does not agree"
    return Finding(
        "sample_pairs",
        "anomaly" if every and confirmed else "mixed" if above else "ordinary",
        PAIRS_TITLE,
        values,
        rule,
        meaning,
        innocent,
        contradicted_by=(REPLACED_TITLE,) if every and not confirmed else (),
        reasons=()
        if not above or (every and confirmed)
        else (
            *_only_some(
                [item.channel for item in known],
                [item.channel for item in above],
                "above the limit",
            ),
            *_estimate_disagrees(channels),
        ),
        measurements=tuple(
            Measurement(
                0,
                item.channel,
                item.sample_pair_estimate,
                threshold,
                item.sample_pair_estimate > threshold,
            )
            for item in known
        ),
    )


def _limit(item: WeightedPlane) -> float:
    return math.hypot(SHARE_LIMIT, SHARE_ERRORS * item.error)


def _usable(item: WeightedPlane) -> bool:
    return item.estimate is not None and item.error <= ERROR_MAXIMUM


def _lowest_plane_agrees(channels: tuple[ChannelStatistics, ...]) -> bool:
    """Older tests need support from the more exact estimate, unless it has no result."""
    known = [item.weighted.planes[0] for item in channels if _usable(item.weighted.planes[0])]
    return all(item.estimate > _limit(item) for item in known)


def _everywhere(item: WeightedPlane) -> float:
    """The estimate that also holds without the rows that stand out most."""
    return min(item.estimate, item.stretch.outside) if item.stretch else item.estimate


FLAT_NOTE = "areas of one color do not hold the changes this would cause"
FLAT_TEXT = f"{FLAT_NOTE[0].upper()}{FLAT_NOTE[1:]}."


def _flat_tiles_disagree(
    channels: tuple[ChannelStatistics, ...], names: Iterable[str], plane: int, shares: list[float]
) -> bool:
    """Whether the flat tiles of these channels speak against scattered data in the plane."""
    planes = [item.weighted.planes[plane] for item in channels if item.channel in names]
    share = min(1.0, max(SHARE_LIMIT, sum(shares) / len(shares)))
    return contradicts(
        sum(item.flat for item in planes), sum(item.flat_changed for item in planes), share
    )


def _shares(channels: Iterable[ChannelStatistics], plane: int) -> str:
    return ", ".join(
        f"{_name(item)} {_percent(min(1.0, max(0.0, item.weighted.planes[plane].estimate)))}"
        for item in channels
        if item.weighted.planes[plane].estimate is not None
    )


def _estimates(channels: tuple[ChannelStatistics, ...]) -> tuple[Measurement, ...]:
    return tuple(
        Measurement(
            plane,
            item.channel,
            result.estimate,
            limit := _limit(result),
            _everywhere(result) > limit,
        )
        for plane in range(PLANES)
        for item in channels
        if _usable(result := item.weighted.planes[plane])
    )


def _not_counted(reasons: Iterable[Reason]) -> tuple[Reason, ...]:
    """The same reasons beside an alarm that stays because of other places."""
    return tuple(
        replace(reason, kind="not_counted") if reason.kind == "against" else reason
        for reason in reasons
    )


def _against(reasons: Iterable[Reason]) -> tuple[Reason, ...]:
    """The same reasons when nothing of the alarm is left."""
    return tuple(
        replace(reason, kind="against") if reason.kind == "not_counted" else reason
        for reason in reasons
    )


def _replaced_bits(channels: tuple[ChannelStatistics, ...]) -> Finding:
    rule = (
        f"Reported as an anomaly when two channels of a bit plane are above {_percent(SHARE_LIMIT)}"
        ", also without the rows that stand out most, or one channel of planes 0 to 4 is above "
        "twice that limit. The limit is higher for small and noisy images. Reported as mixed when "
        "only some rows are above it, or one channel of plane 5, or when the picture itself speaks "
        "against it."
    )
    parts = (
        "Predicts each pixel from its neighbors and estimates how many bits of planes 0 to 5 were "
        "replaced. It is strongest for scattered data and for full planes.",
        "Drawings, screenshots, repeated patterns and strong editing can give high values. "
        "So can pictures that are made of noise.",
    )
    places, partial, reasons = [], [], []
    flat = False
    known = False
    highest: tuple[float, int] = (-1.0, 0)
    for plane in range(PLANES):
        usable = [item for item in channels if _usable(item.weighted.planes[plane])]
        known = known or bool(usable)
        results = {item.channel: item.weighted.planes[plane] for item in usable}
        above = [name for name, r in results.items() if _everywhere(r) > _limit(r)]
        alone = [
            name
            for name in above
            if _everywhere(results[name]) > ONE_CHANNEL * _limit(results[name])
        ]
        if len(above) >= 2 or (alone and plane < ONE_CHANNEL_PLANES):
            shares = [_everywhere(results[name]) for name in above]
            if _flat_tiles_disagree(channels, above, plane, shares):
                partial.append(f"plane {plane}: {_shares(channels, plane)}, but {FLAT_NOTE}")
                reasons.append(Reason("against", FLAT_AREAS, FLAT_TEXT, plane, tuple(above)))
                flat = True
            else:
                places.append(Place(plane, tuple(above)))
        elif alone:
            partial.append(f"plane {plane}: {_shares(channels, plane)}, but only in one channel")
            text = "Only one channel is above the limit, which is not enough in this plane."
            reasons.append(Reason("incomplete", CHANNEL_COUNT, text, plane, tuple(alone)))
        elif sum(result.estimate > _limit(result) for result in results.values()) >= 2:
            partial.append(f"plane {plane}: {_shares(channels, plane)}, but only in some rows")
            names = [name for name, r in results.items() if r.estimate > _limit(r)]
            text = "The estimate is above the limit only because of some rows."
            reasons.append(Reason("incomplete", ROWS_TITLE, text, plane, tuple(names)))
        for result in results.values():
            highest = max(highest, (result.estimate, plane))
    if not known:
        reason = "Too few pixels can be used. The image is very small, or almost black and white"
        return Finding(
            "replaced_bits",
            "no_result",
            REPLACED_TITLE,
            reason,
            rule,
            *parts,
            reasons=(Reason("unsuitable", PIXELS, f"{reason}."),),
        )
    measurements = _estimates(channels)
    if places:
        measured = "; ".join(f"plane {p.plane}: {_shares(channels, p.plane)}" for p in places)
        measured = measured[0].upper() + measured[1:]
        return Finding(
            "replaced_bits",
            "anomaly",
            REPLACED_TITLE,
            measured,
            rule,
            *parts,
            tuple(places),
            reasons=_not_counted(reasons),
            measurements=measurements,
        )
    if partial:
        measured = "; ".join(partial)
        measured = measured[0].upper() + measured[1:]
        against = (FLAT_AREAS,) if flat else ()
        return Finding(
            "replaced_bits",
            "mixed",
            REPLACED_TITLE,
            measured,
            rule,
            *parts,
            contradicted_by=against,
            reasons=tuple(reasons),
            measurements=measurements,
        )
    measured = f"Highest estimate {_percent(max(0.0, highest[0]))}, in plane {highest[1]}"
    return Finding(
        "replaced_bits",
        "ordinary",
        REPLACED_TITLE,
        measured,
        rule,
        *parts,
        measurements=measurements,
    )


def _stands_out(item: WeightedPlane, rule: RowRule) -> bool:
    found = item.stretch
    return found is not None and (
        found.inside > rule.inside
        and found.outside < rule.outside
        and found.strength > rule.strength
    )


def _overlap(first: Stretch, second: Stretch) -> float:
    shared = min(first.end, second.end) - max(first.start, second.start)
    return shared / (max(first.end, second.end) - min(first.start, second.start))


def _rows(channels: tuple[ChannelStatistics, ...], plane: int) -> tuple[Place, bool] | None:
    """The rows of one plane that look as if data were stored there in order, and whether the flat
    tiles in them agree."""
    results = {item.channel: item.weighted.planes[plane] for item in channels}
    found = {name: r.stretch for name, r in results.items() if _stands_out(r, ROWS)}
    pairs = [
        pair
        for pair in combinations(found, 2)
        if _overlap(found[pair[0]], found[pair[1]]) > ROWS_SHARED
    ]
    if pairs:
        # The clearest pair, and any third channel that agrees with both.
        chosen = max(pairs, key=lambda pair: min(found[name].strength for name in pair))
        names = [
            name
            for name in found
            if name in chosen
            or all(_overlap(found[name], found[other]) > ROWS_SHARED for other in chosen)
        ]
    else:
        alone = [name for name in found if _stands_out(results[name], ROWS_ONE_CHANNEL)]
        if not alone:
            return None
        chosen = names = [max(alone, key=lambda name: found[name].strength)]
    start = sum(found[name].start for name in chosen) / len(chosen)
    end = sum(found[name].end for name in chosen) / len(chosen)
    agree = min(found[name].untouched for name in names) < UNTOUCHED
    return Place(plane, tuple(names), start, end), agree


def _data_in_order(channels: tuple[ChannelStatistics, ...]) -> Finding:
    rule = (
        f"Reported as an anomaly when more than {_percent(ROWS.inside)} of the bits look replaced "
        "in one run of rows, clearly less elsewhere, and two channels agree on the rows. One "
        f"channel alone needs {_percent(ROWS_ONE_CHANNEL.inside)}. Reported as mixed when the "
        "picture itself speaks against it."
    )
    parts = (
        "Compares every run of rows with the rest of the image. Programs that fill an image from "
        "the first pixel leave such a run, and its end shows how much was stored.",
        "A picture put together from different sources, such as a photograph above a drawn area.",
    )
    if not any(
        _usable(plane) and plane.stretch for item in channels for plane in item.weighted.planes
    ):
        reason = "Too few rows can be compared"
        return Finding(
            "data_in_order",
            "no_result",
            ORDER_TITLE,
            reason,
            rule,
            *parts,
            reasons=(Reason("unsuitable", ROWS_TITLE, f"{reason}."),),
        )
    measurements = tuple(
        Measurement(
            plane, item.channel, result.stretch.inside, ROWS.inside, _stands_out(result, ROWS)
        )
        for plane in range(PLANES)
        for item in channels
        if _usable(result := item.weighted.planes[plane]) and result.stretch
    )
    found = [rows for plane in range(PLANES) if (rows := _rows(channels, plane)) is not None]
    if not found:
        return Finding(
            "data_in_order",
            "ordinary",
            ORDER_TITLE,
            "No such rows found",
            rule,
            *parts,
            measurements=measurements,
        )
    supported = tuple(place for place, agree in found if agree)
    reasons = tuple(
        Reason(
            "against", FLAT_AREAS, FLAT_TEXT, place.plane, place.channels, place.start, place.end
        )
        for place, agree in found
        if not agree
    )
    places = supported or tuple(place for place, _ in found)
    measured = "; ".join(
        f"plane {place.plane}: rows from {_percent(place.start)} to {_percent(place.end)} of the "
        f"height, in {_names(place.channels)}"
        for place in places
    )
    measured = measured[0].upper() + measured[1:]
    if not supported:
        measured += f", but {FLAT_NOTE}"
        return Finding(
            "data_in_order",
            "mixed",
            ORDER_TITLE,
            measured,
            rule,
            *parts,
            contradicted_by=(FLAT_AREAS,),
            reasons=reasons,
            measurements=measurements,
        )
    return Finding(
        "data_in_order",
        "anomaly",
        ORDER_TITLE,
        measured,
        rule,
        *parts,
        places,
        reasons=_not_counted(reasons),
        measurements=measurements,
    )


def _changed_run(run: Run) -> bool:
    """Whether the run looks like data stored in order, rather than an edited part."""
    if (
        run.count < RUN_COUNT
        or run.inside < RUN_INSIDE
        or run.outside > RUN_OUTSIDE
        or run.evenness < RUN_EVENNESS
        or run.colored_outside < COLORS_POSSIBLE
    ):
        return False
    calmer = run.calm / run.calm_nearby if run.calm is not None and run.calm_nearby else None
    if calmer is not None and calmer < RUN_CALM:
        return True
    within_row = run.after >= RUN_MARGIN and (run.start < 1e-4 or run.before >= RUN_MARGIN)
    return within_row and calmer is not None and calmer < 1


def _impossible_colors(colors: ColorCheck) -> Finding:
    rule = (
        "Reported as an anomaly when such colors are spread evenly over a picture that otherwise "
        "has none, or fill one run of pixels in reading order. Reported as mixed when they gather "
        "in parts of the picture. No result when more than "
        f"{_percent(COLORS_MAXIMUM)} of the pixels that are not gray have such colors."
    )
    parts = (
        "Opening a JPEG file gives only about a quarter of all colors. Changing single values "
        "afterwards creates other colors, whether bits are replaced or 1 is added and subtracted "
        "(LSB matching). The test works for pictures that were saved as PNG straight from a JPEG "
        "file, and says nothing about resized, recolored or never compressed ones.",
        "Light retouching, a stamp or a caption on a picture from a JPEG file. A JPEG program that "
        "calculates colors in an unusual way.",
    )

    def finding(level: Level, measured: str, *reasons: Reason) -> Finding:
        return Finding(
            "impossible_colors", level, COLORS_TITLE, measured, rule, *parts, reasons=reasons
        )

    if colors.checked < COLORS_CHECKED:
        text = "Too few pixels can be checked"
        return finding("no_result", text, Reason("unsuitable", PIXELS, f"{text}."))
    count = f"{colors.impossible:,} of {colors.checked:,} checked pixels"
    if colors.impossible < COLORS_FOUND:
        if colors.colored < COLORS_POSSIBLE:
            text = "The picture is almost gray, and every gray is possible"
            return finding("no_result", text, Reason("unsuitable", "Gray pixels", f"{text}."))
        return finding("ordinary", count if colors.impossible else f"None of {colors.checked:,}")
    whole = colors.impossible / colors.checked
    share = _percent(whole) if whole >= 0.001 else "under 0.1%"
    measured = f"{count} ({share})"
    if colors.run and _changed_run(colors.run):
        rows = f"rows from {_percent(colors.run.start)} to {_percent(colors.run.end)} of the height"
        return finding("anomaly", f"{measured}, nearly all in {rows}")
    limit = UNEVEN_FEW if colors.share < COLORS_FEW else UNEVEN_MANY
    if colors.share > COLORS_MAXIMUM or colors.colored < COLORS_POSSIBLE:
        text = "The picture was probably resized, recolored or never stored as JPEG"
        return finding(
            "no_result", f"{measured}. {text}", Reason("unsuitable", JPEG_ORIGIN, f"{text}.")
        )
    if colors.unevenness is not None and colors.unevenness < limit:
        return finding("anomaly", f"{measured}, spread evenly over the picture")
    return finding(
        "mixed",
        f"{measured}, but unevenly spread, as after editing parts of a picture",
        Reason(
            "incomplete",
            "Distribution of the colors",
            "The colors gather in parts of the picture, as after editing it there.",
        ),
    )


def _bytes(extra: Extra) -> str:
    more = "" if extra.complete else "more than "
    recognized = f", recognized as {extra.recognized_as}" if extra.recognized_as else ""
    return f"{more}{extra.length:,} bytes{recognized}"


def _pixel_data(pixels: PixelData) -> list[Finding]:
    unread = f"{pixels.problem}, so this could not be checked" if pixels.problem else None
    stream, rows = pixels.after_stream, pixels.after_rows
    shape = f", enough for {pixels.extra_rows:,.1f} more rows" if rows else ""
    measured = _bytes(rows) + shape if rows else unread or "None"
    reasons = (
        (Reason("unsuitable", "Pixel section", f"{unread[0].upper()}{unread[1:]}."),)
        if unread
        else ()
    )
    return [
        Finding(
            "pixel_section_bytes",
            "suspected" if stream else "no_result" if unread else "ordinary",
            "Bytes behind the compressed pixels",
            _bytes(stream) if stream else unread or "None",
            "Suspected when the pixel sections hold bytes after the end of the compressed pixels.",
            "Image viewers stop at that end, so these bytes are never shown.",
            "A program with an error in its PNG writer can leave such bytes. None of 8,968 "
            "ordinary PNG files in a test had them.",
            reasons=() if stream else reasons,
        ),
        Finding(
            "pixel_rows",
            "suspected" if rows else "no_result" if unread else "ordinary",
            "Pixel data below the last row",
            measured[0].upper() + measured[1:],
            "Suspected when the pixel data expands to more bytes than the width and height need.",
            "The file holds more picture rows than its header announces. Viewers skip them. "
            "Lowering the height in the header hides the lower part of a picture this way.",
            "A program that crops a picture by changing only its header leaves the old rows.",
            reasons=() if rows else reasons,
        ),
    ]


def _sections(notes: tuple[SectionNote, ...]) -> Finding:
    foreign = [note for note in notes if note.issue == "foreign"]
    shown = [
        f"{note.kind}: {note.text[0].lower()}{note.text[1:]}"
        + (f" ({_bytes(note.extra)})" if note.extra else "")
        for note in [*foreign, *(note for note in notes if note.issue != "foreign")]
    ]
    more = f"; and {len(shown) - 5} more" if len(shown) > 5 else ""
    return Finding(
        "standard_chunks",
        "suspected" if foreign else "mixed" if notes else "ordinary",
        "Content of standard PNG sections",
        "; ".join(shown[:5]) + more if shown else "As expected",
        "Suspected when a standard section holds bytes that do not fit its purpose or size. Mixed "
        f"when it is valid but above {LARGE_BYTES // 1024} KB, or is repeated although the "
        "standard allows it once.",
        "Text, color profiles and other standard sections can carry data that viewers never show.",
        "Large text is common in pictures from image generators and design programs, which store "
        "their settings there. Some programs write sections with small errors.",
        reasons=(
            Reason(
                "incomplete",
                "Content of the sections",
                "The content is valid. Only its size or its repetition is unusual.",
            ),
        )
        if notes and not foreign
        else (),
    )


def readable_layouts(layouts: tuple[LayoutHit, ...]) -> Finding:
    shown = [f"{describe_layout(hit.layout)}: {describe_content(hit.content)}" for hit in layouts]
    more = f"; and {len(shown) - 3} more" if len(shown) > 3 else ""
    return Finding(
        "readable_layouts",
        "suspected" if layouts else "ordinary",
        "Readable data in a common layout",
        "; ".join(shown[:3]) + more if shown else "None",
        "Suspected when the first bits, read in one of the layouts that common programs use, start "
        "like a known file type or with readable text.",
        "Many programs store data without encryption, in order from the first pixel. Such data can "
        "be read directly. Encrypted, compressed without a header, or scattered data is not found.",
        "Areas of one color can look like text by chance, mostly in small icons. In a test, "
        f"{RATES['readable']['found']} of {RATES['readable']['images']:,} ordinary images and "
        f"{RATES['readable']['found_in_small_files']} of {RATES['readable']['small_files']:,} "
        "small PNG files did.",
        kind="confirmed"
        if any(hit.content.kind == "complete" for hit in layouts)
        else "observation",
    )


def text_elsewhere(texts: tuple[TextHit, ...]) -> Finding:
    shown = [
        f"{describe_layout(hit.layout)}, from column {hit.column:,} and row {hit.row:,}: "
        f"{describe_content(hit.content)}"
        for hit in texts
    ]
    more = f"; and {len(shown) - 3} more" if len(shown) > 3 else ""
    return Finding(
        "text_elsewhere",
        "suspected" if texts else "ordinary",
        "Readable text at another position",
        "; ".join(shown[:3]) + more if shown else "None",
        "Suspected when an unbroken row of bits after the first pixel reads like language, code or "
        "data, in one of the layouts that common programs use.",
        "Text can be stored without encryption from any pixel on, for example behind other data. "
        "Scattered text, text with gaps and encrypted data are not found. This does not tell "
        "whether the data repeats.",
        "A large picture has millions of places where a few characters can look like text by "
        "chance. Read the text before drawing a conclusion.",
        kind="observation",
        false_finds=false_finds("text_elsewhere") if texts else None,
    )


def describe_repeat(hit: RepeatHit) -> str:
    """Length, number and place of the copies."""
    size = f"{hit.block_bits:,} bits" if hit.block_bits % 8 else f"{hit.block_bits // 8:,} bytes"
    often = f"{hit.copies:,.1f}".removesuffix(".0")
    first, place = hit.parts[0], f"in {hit.part_count:,} places, the first"
    return (
        f"{size}, {often} times, {place if hit.part_count > 1 else 'in one place'} from column "
        f"{first.column:,} and row {first.row:,} to column {first.end_column:,} and row "
        f"{first.end_row:,}"
    )


def repeated_bits(repeats: tuple[RepeatHit, ...], *, palette: bool = False) -> Finding:
    if palette:
        return Finding(
            "repeated_bits",
            "no_result",
            REPEATED_TITLE,
            "Not searched in images with a color palette",
            "Never reported for images with a color palette.",
            "In a file with a color palette, the number of a color decides all of its bits. "
            "Equal rows of bits then come from the picture itself.",
            "The same few colors return all over such a picture, and their low bits with them.",
            reasons=(
                Reason("unsuitable", PALETTE, "The number of a color decides all of its bits."),
            ),
        )
    shown = [f"{describe_layout(hit.layout)}: {describe_repeat(hit)}" for hit in repeats]
    more = f"; and {len(shown) - 3} more" if len(shown) > 3 else ""
    return Finding(
        "repeated_bits",
        "suspected" if repeats else "ordinary",
        REPEATED_TITLE,
        "; ".join(shown[:3]) + more if shown else "None",
        "Suspected when the same row of bits is stored at least twice in one of the planes 0 to 4, "
        "although the higher bits of the picture differ there.",
        "Some programs write their data again and again to fill the picture or to survive damage. "
        "This is visible without knowing the data, so also when it is encrypted. Data that is "
        "stored once, scattered data and copies with regular gaps between the bits are not found.",
        "Repeated bits do not prove hidden data. Watermarks, copied or overlaid parts and editing "
        "programs can leave them too, and so can patterns that a formula draws. Tiles and "
        "textures that repeat with their whole colors are left out.",
        kind="observation",
        false_finds=false_finds("repeated_bits") if repeats else None,
    )


def file_structure(metadata: Metadata) -> list[Finding]:
    trailing = metadata.trailing
    unknown = metadata.unknown_chunks
    return [
        *_pixel_data(metadata.pixel_data),
        Finding(
            "trailing_data",
            "suspected" if trailing else "ordinary",
            "Data after the end of the image",
            _bytes(trailing) if trailing else "None",
            "Suspected when any bytes follow the end marker.",
            "Image viewers ignore these bytes, so files can be attached without a visible change.",
            "Some editors, cameras and download tools leave extra bytes behind.",
        ),
        _sections(metadata.notes),
        Finding(
            "unknown_chunks",
            "suspected" if unknown else "ordinary",
            "Nonstandard PNG sections",
            ", ".join(f"{chunk.kind} ({chunk.total_bytes:,} bytes)" for chunk in unknown[:10])
            or "None",
            "Suspected when the file has sections outside the PNG standard.",
            "Private sections can carry any data and do not affect the picture.",
            "Many graphics programs store their own settings this way.",
        ),
    ]


COLORS = {"R": "red", "G": "green", "B": "blue"}


def _name(channel: ChannelStatistics) -> str:
    return COLORS[channel.channel]


def _names(codes) -> str:
    names = [name for code, name in COLORS.items() if code in codes]
    if len(names) == 1:
        return f"the {names[0]} channel only"
    return f"the {', '.join(names[:-1])} and {names[-1]} channels"


def _palette_findings() -> tuple[Finding, ...]:
    titles = {
        "replaced_bits": REPLACED_TITLE,
        "data_in_order": ORDER_TITLE,
        "chi_square": CHI_TITLE,
        "sample_pairs": PAIRS_TITLE,
        "impossible_colors": COLORS_TITLE,
    }
    return tuple(
        Finding(
            name,
            "no_result",
            title,
            "Not used for images with a color palette",
            "Never reported for images with a color palette.",
            PALETTE_NOTE,
            "In a test with ordinary photographs reduced to 256 colors, false alarms rose from 4% "
            "to 24% for small ones and from 1% to 14% for large ones.",
            kind="estimate" if name in ESTIMATES else "statistical",
            reasons=(
                Reason(
                    "unsuitable",
                    PALETTE,
                    "Neighboring colors of a palette differ in large steps, much as they do when "
                    "bits are replaced.",
                ),
            ),
        )
        for name, title in titles.items()
    )


def _transparency(found: Transparency) -> Finding:
    values = "1 value" if found.distinct_values == 1 else f"{found.distinct_values} values"
    measured = (
        f"{_percent(found.opaque)} opaque, {_percent(found.partial)} partly and "
        f"{_percent(found.clear)} fully transparent, with {values}"
    )
    if found.clear:
        colors = "1 color" if found.clear_colors == 1 else f"{found.clear_colors:,} colors"
        measured += f". Fully transparent pixels store {colors}"
    return Finding(
        "transparency",
        "no_result",
        "Transparency channel",
        measured,
        "Measured, but never reported as unusual, because no limit has been tested.",
        "Data can be stored in this channel, or in the invisible color of fully transparent "
        "pixels. Look at the channel and its bit planes to judge it.",
        "Soft edges, shadows and leftover colors of removed areas give many different values.",
        reasons=(
            Reason(
                "no_limit",
                "Transparency",
                "No limit has been tested, so the values cannot be called unusual.",
            ),
        ),
    )


def _everywhere_named(finding: Finding) -> tuple[Place, ...]:
    """The places of an alarm. The two older tests read plane 0 of all channels."""
    return finding.places or (Place(0, ("R", "G", "B")),)


def _withdrawn(finding: Finding, note: str, by: str) -> Finding:
    """An alarm that the picture itself speaks against is only a mixed signal."""
    if finding.level != "anomaly":
        return finding
    text = note.removeprefix("but ")
    text = f"{text[0].upper()}{text[1:]}."
    return replace(
        finding,
        level="mixed",
        measured=f"{finding.measured}, {note}",
        places=(),
        contradicted_by=(*finding.contradicted_by, by),
        reasons=(
            *_against(finding.reasons),
            *(
                Reason("against", by, text, place.plane, place.channels, place.start, place.end)
                for place in _everywhere_named(finding)
            ),
        ),
    )


def _lowest_plane_in_flat_tiles(
    channels: tuple[ChannelStatistics, ...], chi: Finding, pairs: Finding
) -> tuple[Finding, Finding]:
    """The two older tests read only plane 0 and expect data in every channel."""
    names = [item.channel for item in channels]
    estimates = [item.weighted.planes[0].estimate or 0.0 for item in channels]
    shares = [item.sample_pair_estimate or 0.0 for item in channels]
    if _flat_tiles_disagree(channels, names, 0, estimates):
        chi = _withdrawn(chi, f"but {FLAT_NOTE}", FLAT_AREAS)
    if _flat_tiles_disagree(channels, names, 0, shares):
        pairs = _withdrawn(pairs, f"but {FLAT_NOTE}", FLAT_AREAS)
    return chi, pairs


# These give a share, the other pixel tests only say whether something is unusual.
ESTIMATES = ("replaced_bits", "sample_pairs")


def _size(
    findings: tuple[Finding, ...], channels: tuple[ChannelStatistics, ...], pixels: int
) -> tuple[str, SizeRange] | None:
    """A size for the clearest alarm. Rows say more than shares when both stand out."""
    alarms = {item.id: item.places for item in findings if item.level == "anomaly" and item.places}
    if places := alarms.get("data_in_order"):
        bits = [(len(place.channels), (place.end - place.start) * pixels) for place in places]
        return "data_in_order", size_range(bits, IN_ORDER, "in order")
    if places := alarms.get("replaced_bits"):
        bits = []
        for place in places:
            shares = [
                min(1.0, item.weighted.planes[place.plane].estimate)
                for item in channels
                if item.channel in place.channels
            ]
            bits.append((len(shares), sum(shares) / len(shares) * pixels))
        return "replaced_bits", size_range(bits, SCATTERED, "scattered over the picture")
    return None


# What the pixel tests share. The first two read the same estimates, and the two older ones raise
# an alarm only when others agree.
NEEDS = {"chi_square": ("sample_pairs", "replaced_bits"), "sample_pairs": ("replaced_bits",)}
SAME_ESTIMATES = ("replaced_bits", "data_in_order")


def _related_tests(finding: Finding, findings: tuple[Finding, ...]) -> tuple[Link, ...]:
    """Other tests that this result depends on. Only for alarms and mixed signals."""
    if finding.level not in ("anomaly", "mixed"):
        return ()
    others = {item.id: item for item in findings if item.id != finding.id}
    links = []
    if finding.id in SAME_ESTIMATES:
        links += [
            Link(
                name,
                "same_measurement",
                f"{item.title}: both read the same estimates of replaced bits.",
            )
            for name, item in others.items()
            if name in SAME_ESTIMATES and item.level in ("anomaly", "mixed")
        ]
    for name in NEEDS.get(finding.id, ()):
        text = f"{others[name].title}: an alarm here needs the support of this estimate."
        links.append(Link(name, "requires", text))
    return tuple(links)


def _with_evidence(
    findings: tuple[Finding, ...], channels: tuple[ChannelStatistics, ...], pixels: int
) -> tuple[Finding, ...]:
    alarms = [item.title for item in findings if item.level == "anomaly"]
    found = _size(findings, channels, pixels)
    return tuple(
        replace(
            item,
            kind="estimate" if item.id in ESTIMATES else "statistical",
            size=found[1] if found and found[0] == item.id else None,
            supported_by=tuple(title for title in alarms if title != item.title)
            if item.level == "anomaly"
            else (),
            reference=reference(item.id, item.level),
            related=_related_tests(item, findings),
        )
        for item in findings
    )


CHECKED = ("replaced_bits", "data_in_order", "chi_square", "sample_pairs")
AGAINST: dict[Contradiction, tuple[str, str]] = {
    "filled": (HIGHER_BITS, "the higher bits of each pixel decide the bits there"),
    "same": (SAME_SURROUNDINGS, "pixels with the same surroundings have the same bits there"),
    "dithering": (DITHERING, "the bits there follow a dithering pattern"),
}


def _spots(
    finding: Finding, channels: tuple[ChannelStatistics, ...], height: int
) -> dict[tuple[int, str], Spot]:
    """Every channel and plane that an alarm names, with the share of bits it takes as replaced."""
    spots = {}
    for place in finding.places or (Place(0, tuple(item.channel for item in channels)),):
        rows = None
        if place.start is not None:
            rows = round(place.start * height), round(place.end * height)
        for index, item in enumerate(channels):
            if item.channel not in place.channels:
                continue
            plane = item.weighted.planes[place.plane]
            share = plane.estimate
            if finding.id == "data_in_order":
                share = plane.stretch.inside
            elif finding.id == "sample_pairs":
                share = item.sample_pair_estimate
            elif finding.id == "chi_square":
                reach = [p.portion for p in item.chi_square if (p.p_value or 0) > CHI_THRESHOLD]
                share = max(reach, default=0.0)
            share = min(1.0, max(0.0, share or 0.0))
            spots[place.plane, item.channel] = Spot(place.plane, index, share, rows)
    return spots


def _enough(
    finding: Finding,
    plane: int,
    left: list[str],
    channels: tuple[ChannelStatistics, ...],
    filled: bool,
) -> bool:
    """Whether the channels that nothing contradicts still carry the alarm of this plane.

    `filled` says that no bit of the other channels can be data, as the higher bits decide all.
    """
    if finding.id == "data_in_order":
        return bool(left)
    if finding.id in ("chi_square", "sample_pairs") and filled:
        return bool(left)
    if len(left) >= 2 or finding.id != "replaced_bits" or not left:
        return len(left) >= 2
    result = next(item for item in channels if item.channel == left[0]).weighted.planes[plane]
    return plane < ONE_CHANNEL_PLANES and _everywhere(result) > ONE_CHANNEL * _limit(result)


def _filled(reasons: dict[tuple[int, str], Contradiction], place: Place, left: list[str]) -> bool:
    gone = [name for name in place.channels if name not in left]
    return all(reasons[place.plane, name] == "filled" for name in gone)


def _against_the_picture(
    findings: list[Finding], channels: tuple[ChannelStatistics, ...], rgb: np.ndarray
) -> list[Finding]:
    """Withdraw the alarms, or parts of them, that the picture itself speaks against."""
    checked = {
        item.id: _spots(item, channels, len(rgb))
        for item in findings
        if item.id in CHECKED and item.level == "anomaly"
    }
    if not checked:
        return findings
    picture = Picture(rgb, [spot for spots in checked.values() for spot in spots.values()])
    return [
        _weakened(item, checked[item.id], picture, channels) if item.id in checked else item
        for item in findings
    ]


def _contradictions(
    gone: list[tuple[Place, list[str]]],
    reasons: dict[tuple[int, str], Contradiction],
    kind: ReasonKind,
) -> list[Reason]:
    """Every channel and plane that an alarm lost, with the cause."""
    found = []
    for place, names in gone:
        where = {"plane": place.plane, "start": place.start, "end": place.end}
        for cause, (source, why) in AGAINST.items():
            channels = tuple(name for name in names if reasons.get((place.plane, name)) == cause)
            if channels:
                text = f"{why[0].upper()}{why[1:]}."
                found.append(Reason(kind, source, text, channels=channels, **where))
        rest = tuple(name for name in names if (place.plane, name) not in reasons)
        if rest:
            text = "The channels that are left are not enough for an alarm in this plane."
            found.append(Reason(kind, CHANNEL_COUNT, text, channels=rest, **where))
    return found


def _weakened(
    finding: Finding,
    spots: dict[tuple[int, str], Spot],
    picture: Picture,
    channels: tuple[ChannelStatistics, ...],
) -> Finding:
    reasons = {key: reason for key, spot in spots.items() if (reason := picture.reason(spot))}
    if not reasons:
        return finding
    places, gone = [], []
    for place in finding.places or (Place(0, tuple(name for _, name in spots)),):
        left = [name for name in place.channels if (place.plane, name) not in reasons]
        if len(left) == len(place.channels):
            places.append(place)
        elif _enough(finding, place.plane, left, channels, _filled(reasons, place, left)):
            places.append(replace(place, channels=tuple(left)))
            gone.append((place, [name for name in place.channels if name not in left]))
        else:
            gone.append((place, list(place.channels)))
    notes = _contradictions(gone, reasons, "not_counted" if places else "against")
    used = [reason for reason in AGAINST if reason in reasons.values()]
    why = " and ".join(AGAINST[reason][1] for reason in used)
    names = tuple(dict.fromkeys(AGAINST[reason][0] for reason in used))
    if places:
        # The alarm stays, and the text says which part of it no longer counts.
        parts = "; ".join(f"plane {place.plane} in {_names(names)}" for place, names in gone)
        measured = f"{finding.measured}. Not counted: {parts}, because {why}"
        return replace(
            finding,
            measured=measured,
            places=tuple(places) if finding.places else (),
            reasons=(*finding.reasons, *notes),
        )
    return replace(
        finding,
        level="mixed",
        measured=f"{finding.measured}, but {why}",
        places=(),
        contradicted_by=(*finding.contradicted_by, *names),
        reasons=(*_against(finding.reasons), *notes),
    )


def statistical_findings(
    channels: tuple[ChannelStatistics, ...],
    colors: ColorCheck,
    rgb: np.ndarray | None = None,
    *,
    palette: bool = False,
) -> tuple[Finding, ...]:
    """The findings that depend only on the pixels.

    With the picture itself, every alarm is also checked against the surroundings of its pixels.
    """
    if palette:
        return _palette_findings()
    replaced, order = _replaced_bits(channels), _data_in_order(channels)
    chi, pairs = _chi_square(channels), _sample_pairs(channels)
    jpeg = _impossible_colors(colors)
    # Data in order leaves the flat tiles of the other rows alone, so they say nothing then.
    if order.level != "anomaly":
        chi, pairs = _lowest_plane_in_flat_tiles(channels, chi, pairs)
    findings = [replaced, order, chi, pairs]
    if colors.distinct is not None:
        note = f"but the picture has only {colors.distinct} colors, and coarse steps look the same"
        findings = [
            item
            if any(colors.twins[place.plane] >= TWINS for place in item.places or [Place(0, ())])
            else _withdrawn(item, note, FEW_COLORS)
            for item in findings
        ]
    if jpeg.level == "ordinary" and colors.checked >= colors.pixels / 2:
        note = "but the picture has no colors that such changes would create in a JPEG picture"
        findings = [_withdrawn(item, note, COLORS_TITLE) for item in findings]
    if rgb is not None:
        findings = _against_the_picture(findings, channels, rgb)
    return _with_evidence((*findings, jpeg), channels, colors.pixels)


def interpret(
    channels: tuple[ChannelStatistics, ...],
    colors: ColorCheck,
    metadata: Metadata,
    detection: Detection,
    layouts: tuple[LayoutHit, ...],
    transparency: Transparency | None = None,
    texts: tuple[TextHit, ...] = (),
    repeats: tuple[RepeatHit, ...] = (),
    *,
    palette: bool = False,
    rgb: np.ndarray | None = None,
) -> tuple[Finding, ...]:
    payload = _payload(detection)
    others = [
        *statistical_findings(channels, colors, rgb, palette=palette),
        readable_layouts(layouts),
        text_elsewhere(texts),
        repeated_bits(repeats, palette=palette),
    ]
    if transparency:
        others.append(_transparency(transparency))
    others += file_structure(metadata)
    return tuple([payload, *others] if payload else others)


@dataclass(frozen=True)
class Summary:
    level: Level
    title: str
    text: str


def _anomaly_text(count: int) -> str:
    images, reached = sum(RATES["groups"].values()), agreement(count)
    start = (
        "One pixel test gives an unusual result"
        if count == 1
        else (f"{count} pixel tests give an unusual result")
    )
    rate = f" ({share(reached, images)})" if reached else ""
    return (
        f"{start}. In a test, {reached:,} of {images:,} ordinary images{rate} had at "
        "least as many. This does not show that anything is hidden."
    )


def _mixed_text(mixed: list[Finding], palette: bool) -> str:
    names = "; ".join(finding.title for finding in mixed)
    text = f"Mixed signals: {names}. "
    if any(finding.reference for finding in mixed):
        text += "Many ordinary images give such results. "
    if palette:
        text += "The pixel tests do not suit an image with a color palette. "
    return text + "This neither shows nor rules out hidden data."


def summarize(findings: tuple[Finding, ...], *, palette: bool = False) -> Summary:
    """The strongest kind of evidence found, in one or two sentences."""
    levels = {finding.level for finding in findings}
    if "confirmed" in levels:
        return Summary(
            "confirmed",
            "Confirmed STEGOMINE payload",
            "The image holds a valid STEGOMINE header. Recovery then verifies the content.",
        )
    suspected = [finding for finding in findings if finding.level == "suspected"]
    if [finding.id for finding in suspected] == ["repeated_bits"]:
        return Summary(
            "suspected",
            "Suspected hidden data",
            "The same bits are stored more than once, although the picture does not repeat there. "
            "This can be hidden data, but also a watermark or the work of an editing program.",
        )
    if suspected:
        return Summary(
            "suspected",
            "Suspected hidden data",
            "The pixels hold a complete file, and its own checksums match. Who stored it, and why, "
            "remains open."
            if any(item.kind == "confirmed" for item in suspected)
            else "The file holds data that does not belong to the picture. It may be harmless.",
        )
    if "anomaly" in levels:
        return Summary(
            "anomaly",
            "Statistical anomaly only",
            _anomaly_text(sum(finding.level == "anomaly" for finding in findings)),
        )
    mixed = [finding for finding in findings if finding.level == "mixed"]
    if mixed:
        return Summary(
            "mixed",
            "No alarm, but some checks are inconclusive",
            _mixed_text(mixed, palette),
        )
    if palette:
        return Summary(
            "no_result",
            "Pixels not examined",
            "The image uses a color palette, so the pixel tests give no result. The checks of the "
            "file found nothing unusual.",
        )
    return Summary(
        "ordinary",
        "Nothing unusual found",
        "None of the checks found hidden data. This does not rule it out, because small or "
        "carefully hidden payloads can pass every check.",
    )
