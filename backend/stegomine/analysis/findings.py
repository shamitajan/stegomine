"""Turn measurements into indicators, each with its evidence and an innocent explanation.

No indicator claims that an image does or does not contain hidden data. The only certain
result is the presence of a STEGOMINE header, which is reported separately as identified.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from ..stego.engine import Detection
from .metadata import Metadata
from .statistics import ChannelStatistics

# confirmed: a valid STEGOMINE header, checked by signature, checksum and field rules.
# suspected: the file holds bytes that could be hidden data, and they can be pointed at.
# anomaly: a statistic is unusual. That alone does not show that anything is hidden.
Level = Literal["confirmed", "suspected", "anomaly", "mixed", "ordinary", "no_result"]

CHI_THRESHOLD = 0.95
# The pair estimate is less precise for small images, so they need a higher value.
PAIR_MINIMUM, PAIR_MAXIMUM, PAIR_SCALE = 0.05, 0.25, 50
# Sequential embedding raises both measures. When the chi-square test points to a large
# area but the pair estimate stays far below it, natural texture is the likelier cause.
PAIR_SUPPORT = 0.40

NOTICE = (
    "These are statistical indicators, not proof. Ordinary images can trigger them, "
    "and hidden data can avoid them. In a test with 408 ordinary photographs and wallpapers, "
    "48 (12%) showed a statistical anomaly."
)


@dataclass(frozen=True)
class Finding:
    id: str
    level: Level
    title: str
    measured: str
    rule: str
    meaning: str
    innocent_explanation: str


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


def _chi_square(channels: tuple[ChannelStatistics, ...]) -> Finding:
    title = "Evenness of value pairs (chi-square)"
    rule = (
        f"Reported as an anomaly when p is above {CHI_THRESHOLD} for a part of the image, "
        "counted from the top left, in every channel and the sample pair estimate agrees. "
        "Reported as mixed otherwise."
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
            title,
            "Too few pixels or color values to test",
            rule,
            meaning,
            innocent,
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
            title,
            f"Highest p-value {highest:.3f}",
            rule,
            meaning,
            innocent,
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
    if len(supported) < len(reach):
        measured += ", but the sample pair estimate does not agree"
    return Finding(
        "chi_square",
        "anomaly" if supported == names else "mixed",
        title,
        measured,
        rule,
        meaning,
        innocent,
    )


def pair_threshold(channels: tuple[ChannelStatistics, ...]) -> float:
    pixels = sum(channels[0].histogram)
    return min(PAIR_MAXIMUM, max(PAIR_MINIMUM, PAIR_SCALE / math.sqrt(pixels)))


def _sample_pairs(channels: tuple[ChannelStatistics, ...]) -> Finding:
    title = "Estimated LSB replacement (sample pairs)"
    threshold = pair_threshold(channels)
    rule = (
        f"Reported as an anomaly when the estimate is above {_percent(threshold)} in every "
        "channel, and as mixed when only some channels are. Smaller images need a higher value."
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
            title,
            "The method has no solution for this image",
            rule,
            meaning + " It often has no solution when nearly every LSB was replaced.",
            innocent,
        )
    above = [item for item in known if item.sample_pair_estimate > threshold]
    values = ", ".join(
        f"{_name(item)} {_percent(max(0.0, item.sample_pair_estimate))}" for item in known
    )
    return Finding(
        "sample_pairs",
        "anomaly" if len(above) == len(known) else "mixed" if above else "ordinary",
        title,
        values[0].upper() + values[1:],
        rule,
        meaning,
        innocent,
    )


def _file_structure(metadata: Metadata) -> list[Finding]:
    findings = []
    trailing = metadata.trailing
    findings.append(
        Finding(
            "trailing_data",
            "suspected" if trailing else "ordinary",
            "Data after the end of the image",
            (
                f"{trailing.length:,} bytes"
                + (f", recognized as {trailing.recognized_as}" if trailing.recognized_as else "")
                if trailing
                else "None"
            ),
            "Suspected when any bytes follow the end marker.",
            "Image viewers ignore these bytes, so files can be attached without a visible change.",
            "Some editors, cameras and download tools leave extra bytes behind.",
        )
    )
    unknown = metadata.unknown_chunks
    findings.append(
        Finding(
            "unknown_chunks",
            "suspected" if unknown else "ordinary",
            "Nonstandard PNG sections",
            ", ".join(f"{chunk.kind} ({chunk.total_bytes:,} bytes)" for chunk in unknown[:10])
            or "None",
            "Suspected when the file has sections outside the PNG standard.",
            "Private sections can carry any data and do not affect the picture.",
            "Many graphics programs store their own settings this way.",
        )
    )
    return findings


COLORS = {"R": "red", "G": "green", "B": "blue"}


def _name(channel: ChannelStatistics) -> str:
    return COLORS[channel.channel]


def _names(codes) -> str:
    names = [name for code, name in COLORS.items() if code in codes]
    if len(names) == 1:
        return f"the {names[0]} channel only"
    return f"the {', '.join(names[:-1])} and {names[-1]} channels"


def statistical_findings(channels: tuple[ChannelStatistics, ...]) -> tuple[Finding, ...]:
    """The two findings that depend only on pixel statistics."""
    return _chi_square(channels), _sample_pairs(channels)


def interpret(
    channels: tuple[ChannelStatistics, ...], metadata: Metadata, detection: Detection
) -> tuple[Finding, ...]:
    payload = _payload(detection)
    others = [*statistical_findings(channels), *_file_structure(metadata)]
    return tuple([payload, *others] if payload else others)


@dataclass(frozen=True)
class Summary:
    level: Level
    title: str
    text: str


def summarize(findings: tuple[Finding, ...]) -> Summary:
    """The strongest kind of evidence found, in one sentence each."""
    levels = {finding.level for finding in findings}
    if "confirmed" in levels:
        return Summary(
            "confirmed",
            "Confirmed STEGOMINE payload",
            "The image holds a valid STEGOMINE header. Recovery then verifies the content.",
        )
    if "suspected" in levels:
        return Summary(
            "suspected",
            "Suspected hidden data",
            "The file holds data that does not belong to the picture. It may be harmless.",
        )
    if "anomaly" in levels:
        return Summary(
            "anomaly",
            "Statistical anomaly only",
            "The lowest bits look unusual. Ordinary images often do, so this does not show "
            "that anything is hidden.",
        )
    return Summary(
        "ordinary",
        "Nothing unusual found",
        "None of the checks found hidden data. This does not rule it out, because small or "
        "carefully hidden payloads can pass every check.",
    )
