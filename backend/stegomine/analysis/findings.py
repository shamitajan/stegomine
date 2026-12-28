"""Turn measurements into indicators, each with its evidence and an innocent explanation.

No indicator claims that an image does or does not contain hidden data. The only certain
result is the presence of a STEGOMINE header, which is reported separately as identified.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ..stego.engine import Detection
from .metadata import Metadata
from .statistics import ChannelStatistics

Level = Literal["identified", "notable", "mixed", "ordinary", "no_result"]

CHI_THRESHOLD = 0.95
PAIR_THRESHOLD = 0.10
# Sequential embedding raises both measures. When the chi-square test points to a large
# area but the pair estimate stays far below it, natural texture is the likelier cause.
PAIR_SUPPORT = 0.40

NOTICE = (
    "These are statistical indicators, not proof. Ordinary images can trigger them, "
    "and hidden data can avoid them. In a check of 26 ordinary images, 6 triggered at least "
    "one statistical indicator."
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
            "identified",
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
            "identified",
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
        f"Worth a closer look when p is above {CHI_THRESHOLD} for a part of the image, "
        "counted from the top left."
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
    even = [(point.portion, channel) for channel, point in tested if point.p_value > CHI_THRESHOLD]
    if not even:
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
    portion, channel = max(even, key=lambda item: item[0])
    supported = any(
        item.sample_pair_estimate is None or item.sample_pair_estimate >= PAIR_SUPPORT * reach
        for reach, item in even
    )
    measured = f"p above {CHI_THRESHOLD} up to {_percent(portion)} of the {_name(channel)} channel"
    if not supported:
        measured += ", but the sample pair estimate does not agree"
    return Finding(
        "chi_square",
        "notable" if supported else "mixed",
        title,
        measured,
        rule,
        meaning,
        innocent,
    )


def _sample_pairs(channels: tuple[ChannelStatistics, ...]) -> Finding:
    title = "Estimated LSB replacement (sample pairs)"
    rule = f"Worth a closer look when the estimate is above {_percent(PAIR_THRESHOLD)}."
    meaning = (
        "Compares neighboring pixels to estimate how many LSBs were replaced. It is "
        "strongest for scattered data."
    )
    innocent = (
        "Noise, sharpening and fine texture shift the estimate. "
        "Data stored in order makes it less accurate."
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
    top = max(known, key=lambda item: item.sample_pair_estimate)
    estimate = max(0.0, top.sample_pair_estimate)
    return Finding(
        "sample_pairs",
        "notable" if estimate > PAIR_THRESHOLD else "ordinary",
        title,
        f"{_percent(estimate)} in the {_name(top)} channel",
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
            "notable" if trailing else "ordinary",
            "Data after the end of the image",
            (
                f"{trailing.length:,} bytes"
                + (f", recognized as {trailing.recognized_as}" if trailing.recognized_as else "")
                if trailing
                else "None"
            ),
            "Worth a closer look when any bytes follow the end marker.",
            "Image viewers ignore these bytes, so files can be attached without a visible change.",
            "Some editors, cameras and download tools leave extra bytes behind.",
        )
    )
    unknown = metadata.unknown_chunks
    findings.append(
        Finding(
            "unknown_chunks",
            "notable" if unknown else "ordinary",
            "Nonstandard PNG sections",
            ", ".join(f"{chunk.kind} ({chunk.total_bytes:,} bytes)" for chunk in unknown[:10])
            or "None",
            "Worth a closer look when the file has sections outside the PNG standard.",
            "Private sections can carry any data and do not affect the picture.",
            "Many graphics programs store their own settings this way.",
        )
    )
    return findings


def _name(channel: ChannelStatistics) -> str:
    return {"R": "red", "G": "green", "B": "blue"}[channel.channel]


def interpret(
    channels: tuple[ChannelStatistics, ...], metadata: Metadata, detection: Detection
) -> tuple[Finding, ...]:
    payload = _payload(detection)
    statistical = [_chi_square(channels), _sample_pairs(channels), *_file_structure(metadata)]
    return tuple([payload, *statistical] if payload else statistical)
