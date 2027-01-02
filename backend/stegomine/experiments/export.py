"""Export an experiment. The same strict models read an exported file again."""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from typing import TYPE_CHECKING, Annotated, Any, Generic, Literal, TypeVar

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from .. import __version__, config
from ..analysis.assessment import LIMITS, ONE_LINE, PLAYGROUND_SCOPE, in_original
from ..analysis.colors import COLOR_METHOD
from ..analysis.evidence import KINDS, LEVELS, Group, Kind, Level, LinkKind, ReasonKind
from ..analysis.findings import NOTICE
from ..analysis.weighted import BANDS, PLANES, WEIGHTED_METHOD
from ..forensics.html import (
    CHANNEL_NAMES,
    bullets,
    definitions,
    evidence_notes,
    page,
    percent,
    share,
    table,
)

if TYPE_CHECKING:
    from ..api.store import Experiment

FORMAT = "stegomine-experiment"
# Version 1 was written by STEGOMINE 1.1.0, version 2 by 1.2.0 to 1.4.0, and version 3 by 1.5.0. All
# of them can still be read. Version 4 adds reasons, links, values with limits and rule versions.
FORMAT_VERSION = 4
ALREADY_THERE = (
    "The unchanged image already had this result, so it says little about the hidden data."
)
METHODS = [
    "Data replaces bits of the chosen planes. Test data is random-looking and made from a seed.",
    "MSE and PSNR over all RGB values. SSIM with an 11 by 11 Gaussian window "
    "(Wang and others, 2004).",
    "Chi-square test on pairs of values (Westfeld and Pfitzmann, 1999) and sample pair analysis "
    "(Dumitrescu, Wu and Wang, 2003). Both read only the lowest bit.",
    "The pair estimates above bit 0 are experimental and have no alarm level.",
    WEIGHTED_METHOD,
    COLOR_METHOD,
]

Hash = Annotated[str, StringConstraints(pattern=r"\A[0-9a-f]{64}\z")]
Seed = Annotated[str, StringConstraints(pattern=r"\A[0-9a-f]{16}\z")]
Count = Annotated[int, Field(ge=0, le=10**12)]
Share = Annotated[float, Field(ge=0, le=1)]
Text = Annotated[str, StringConstraints(max_length=1000)]
Name = Annotated[str, StringConstraints(max_length=100)]
ChannelName = Literal["R", "G", "B"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False, frozen=True)


class ExportedImage(Strict):
    filename: Annotated[str, StringConstraints(max_length=255)]
    width: Annotated[int, Field(ge=1, le=10**6)]
    height: Annotated[int, Field(ge=1, le=10**6)]
    sha256: Hash
    pixels_sha256: Hash


class ExportedPayload(Strict):
    kind: Literal["text", "file", "test_data"]
    size_bytes: Annotated[int, Field(ge=1, le=config.MAX_PAYLOAD_BYTES)]
    seed: Seed | None
    sha256: Hash | None


class ExportedSettings(Strict):
    channels: Name
    bits: Annotated[int, Field(ge=1, le=4)]
    planes: Annotated[list[Annotated[int, Field(ge=0, le=7)]], Field(min_length=1, max_length=4)]
    placement: Literal["sequential", "scattered"]


class ExportedRegion(Strict):
    left: Count
    top: Count
    width: Count
    height: Count


class ExportedChannelQuality(Strict):
    mse: float
    psnr: float | None
    ssim: float | None


class ExportedQuality(Strict):
    mse: float
    psnr: float | None
    ssim: float | None
    identical: bool
    changed_pixels: Count
    changed_samples: Count
    total_pixels: Count
    max_difference: Annotated[int, Field(ge=0, le=255)]
    changed_region: ExportedRegion | None
    changed_bits: dict[ChannelName, Annotated[list[Count], Field(min_length=8, max_length=8)]]
    channels: dict[ChannelName, ExportedChannelQuality]


class ExportedPlane(Strict):
    plane: Annotated[int, Field(ge=0, le=7)]
    ones: Share
    transitions: Share | None
    entropy: float


class ExportedChiPoint(Strict):
    portion: Share
    p_value: Share | None


class ExportedChannelV1(Strict):
    channel: ChannelName
    histogram: Annotated[list[Count], Field(min_length=256, max_length=256)]
    minimum: Annotated[int, Field(ge=0, le=255)]
    maximum: Annotated[int, Field(ge=0, le=255)]
    mean: float
    deviation: float
    distinct_values: Count
    entropy: float
    planes: Annotated[list[ExportedPlane], Field(min_length=8, max_length=8)]
    chi_square: Annotated[list[ExportedChiPoint], Field(max_length=100)]
    sample_pair_estimate: float | None
    plane_pair_estimates: Annotated[list[float | None], Field(min_length=8, max_length=8)]


class ExportedStretch(Strict):
    start: Share
    end: Share
    inside: float
    outside: float
    strength: float


class ExportedWeightedPlane(Strict):
    plane: Annotated[int, Field(ge=0, lt=PLANES)]
    estimate: float | None
    error: float | None
    bands: Annotated[list[float | None], Field(max_length=BANDS)]
    stretch: ExportedStretch | None


class ExportedWeighted(Strict):
    residual: float | None
    planes: Annotated[list[ExportedWeightedPlane], Field(min_length=PLANES, max_length=PLANES)]


class ExportedChannel(ExportedChannelV1):
    weighted: ExportedWeighted


class ExportedPlace(Strict):
    plane: Annotated[int, Field(ge=0, lt=PLANES)]
    channels: Annotated[list[ChannelName], Field(min_length=1, max_length=3)]
    start: Share | None
    end: Share | None


class ExportedFindingV1(Strict):
    id: Name
    level: Level
    title: Text
    measured: Text
    rule: Text
    meaning: Text
    innocent_explanation: Text


class ExportedFindingV2(ExportedFindingV1):
    places: Annotated[list[ExportedPlace], Field(max_length=PLANES)]


class ExportedSize(Strict):
    low_bytes: Count
    high_bytes: Count
    text: Text


class ExportedReference(Strict):
    tested: Count
    reached: Count
    highest: Share
    highest_group: Name
    text: Text


class ExportedFindingV3(ExportedFindingV2):
    kind: Kind
    size: ExportedSize | None
    supported_by: Annotated[list[Name], Field(max_length=10)]
    contradicted_by: Annotated[list[Name], Field(max_length=10)]
    reference: ExportedReference | None


class ExportedReason(Strict):
    kind: ReasonKind
    source: Name
    text: Text
    plane: Annotated[int, Field(ge=0, le=7)] | None
    channels: Annotated[list[ChannelName], Field(max_length=3)]
    start: Share | None
    end: Share | None
    where: Text


class ExportedLink(Strict):
    finding: Name
    kind: LinkKind
    text: Text
    places: Annotated[list[ExportedPlace], Field(max_length=8)]


class ExportedMeasurement(Strict):
    plane: Annotated[int, Field(ge=0, lt=PLANES)]
    channel: ChannelName
    value: float
    limit: float
    reached: bool


class ExportedFinding(ExportedFindingV3):
    group: Group
    rule_version: Annotated[int, Field(ge=1, le=10**6)]
    reasons: Annotated[list[ExportedReason], Field(max_length=100)]
    related: Annotated[list[ExportedLink], Field(max_length=20)]
    measurements: Annotated[list[ExportedMeasurement], Field(max_length=3 * PLANES)]


ChannelModel = TypeVar("ChannelModel", bound=ExportedChannelV1)
FindingModel = TypeVar("FindingModel", bound=ExportedFindingV1)


class ExportedMeasurements(Strict, Generic[ChannelModel, FindingModel]):
    channels: Annotated[list[ChannelModel], Field(min_length=3, max_length=3)]
    findings: Annotated[list[FindingModel], Field(max_length=10)]


class ExportedTrialBase(ExportedMeasurements[ChannelModel, FindingModel]):
    number: Annotated[int, Field(ge=1, le=config.MAX_TRIALS)]
    settings: ExportedSettings
    seed: Seed | None
    capacity_bytes: Count
    recovered: bool
    quality: ExportedQuality
    embed_ms: float
    extract_ms: float
    pixels_sha256: Hash | None


class ExportedTrial(ExportedTrialBase[ExportedChannel, ExportedFinding]):
    in_original: Annotated[list[Name], Field(max_length=10)]


class ExportedBase(Strict, Generic[ChannelModel, FindingModel]):
    format: Literal["stegomine-experiment"]
    format_version: int
    tool_version: Name
    created_at: AwareDatetime
    notice: Text
    methods: Annotated[list[Text], Field(max_length=20)]
    image: ExportedImage
    payload: ExportedPayload
    original: ExportedMeasurements[ChannelModel, FindingModel]
    trials: Annotated[
        list[ExportedTrialBase[ChannelModel, FindingModel]],
        Field(min_length=1, max_length=config.MAX_TRIALS),
    ]


class ExportedExperimentV1(ExportedBase[ExportedChannelV1, ExportedFindingV1]):
    format_version: Literal[1]


class ExportedExperimentV2(ExportedBase[ExportedChannel, ExportedFindingV2]):
    format_version: Literal[2]


class ExportedExperimentV3(ExportedBase[ExportedChannel, ExportedFindingV3]):
    format_version: Literal[3]


class ExportedExperiment(ExportedBase[ExportedChannel, ExportedFinding]):
    format_version: Literal[4]
    scope: Text
    limits: Annotated[list[Text], Field(max_length=20)]
    trials: Annotated[list[ExportedTrial], Field(min_length=1, max_length=config.MAX_TRIALS)]


VERSIONS = {
    1: ExportedExperimentV1,
    2: ExportedExperimentV2,
    3: ExportedExperimentV3,
    4: ExportedExperiment,
}
AnyExperiment = (
    ExportedExperimentV1 | ExportedExperimentV2 | ExportedExperimentV3 | ExportedExperiment
)


def _plain(item: Any) -> Any:
    """Turn engine results into the plain values that a JSON file holds."""
    if hasattr(item, "__dataclass_fields__"):
        return {
            name: _plain(getattr(item, name))
            for name, field in item.__dataclass_fields__.items()
            if field.metadata.get("exported", True)
        }
    if isinstance(item, dict):
        return {key: _plain(value) for key, value in item.items()}
    if isinstance(item, (list, tuple)):
        return [_plain(value) for value in item]
    return item


def collect(
    experiment: Experiment, *, fingerprints: bool, now: datetime | None = None
) -> ExportedExperiment:
    payload = experiment.payload
    # A hash of private content lets anyone check a guess, so it needs the user's consent.
    # Generated content holds nothing private.
    show = fingerprints or payload.kind == "test_data"
    return ExportedExperiment(
        format=FORMAT,
        format_version=FORMAT_VERSION,
        tool_version=__version__,
        created_at=(now or datetime.now(UTC)).replace(microsecond=0),
        notice=NOTICE,
        methods=METHODS,
        scope=PLAYGROUND_SCOPE,
        limits=list(LIMITS),
        image=ExportedImage(
            filename=experiment.filename,
            width=experiment.width,
            height=experiment.height,
            sha256=experiment.image_sha256,
            pixels_sha256=experiment.pixels_sha256,
        ),
        payload=ExportedPayload(
            kind=payload.kind,
            size_bytes=payload.size,
            seed=payload.seed.hex() if payload.seed else None,
            sha256=payload.sha256 if show else None,
        ),
        original={
            "channels": _plain(experiment.channels),
            "findings": _plain(experiment.findings),
        },
        trials=[
            {
                "number": number,
                "settings": {
                    "channels": trial.settings.channels,
                    "bits": trial.settings.bits,
                    "planes": list(trial.settings.planes),
                    "placement": "scattered" if trial.settings.scattered else "sequential",
                },
                "seed": trial.seed.hex() if trial.seed else None,
                "capacity_bytes": trial.capacity_bytes,
                "recovered": trial.recovered,
                "quality": _plain(trial.quality),
                "channels": _plain(trial.channels),
                "findings": _plain(trial.findings),
                "in_original": list(in_original(experiment.findings, trial.findings)),
                "embed_ms": trial.embed_ms,
                "extract_ms": trial.extract_ms,
                "pixels_sha256": trial.pixels_sha256 if show else None,
            }
            for number, trial in enumerate(experiment.trials, 1)
        ],
    )


def to_json(data: ExportedExperiment) -> bytes:
    return data.model_dump_json(indent=1).encode("utf-8")


def describe(settings: ExportedSettings) -> str:
    planes = ", ".join(str(plane) for plane in settings.planes)
    word = "plane" if settings.bits == 1 else "planes"
    return f"{settings.channels}, {word} {planes}, {settings.placement}"


def _evidence(findings: list[ExportedFinding], in_original: list[str]) -> list[str]:
    """Reasons and related findings of every test that is not ordinary."""
    sections = []
    for item in findings:
        if item.level == "ordinary":
            continue
        lines = evidence_notes(item.model_dump())
        if item.id in in_original:
            lines.append(ALREADY_THERE)
        if lines:
            sections.append(f"<h4>{escape(item.title)}</h4>")
            sections += [f"<p>{line}</p>" for line in lines]
    return sections


def _level(findings: list[ExportedFinding], finding_id: str) -> str:
    return next(
        (LEVELS[item.level].label for item in findings if item.id == finding_id), "No result"
    )


def _decibels(value: float | None) -> str:
    return "Infinite" if value is None else f"{value:.2f} dB"


def _similarity(value: float | None) -> str:
    return "No result" if value is None else f"{value:.6f}"


def to_html(data: ExportedExperiment) -> bytes:
    image, payload, original = data.image, data.payload, data.original
    kinds = {"text": "Message", "file": "File", "test_data": "Test data"}
    tests = ("replaced_bits", "data_in_order", "chi_square", "sample_pairs", "impossible_colors")
    unseen = [str(trial.number) for trial in data.trials if min(trial.settings.planes) >= PLANES]
    created = data.created_at.isoformat()
    sections = [
        f"<h1>Algorithm Playground results</h1><p class='sub'>{escape(image.filename)}. "
        f"Created {escape(created)} by STEGOMINE {escape(data.tool_version)}.</p>",
        f"<p class='notice'>{escape(data.notice)}</p>",
        "<h2>Experiment</h2>",
        definitions(
            [
                ("Image", image.filename),
                ("Dimensions", f"{image.width} × {image.height} pixels"),
                ("Image SHA-256", image.sha256),
                ("Payload", f"{kinds[payload.kind]}, {payload.size_bytes:,} bytes, not encrypted"),
                *([("Payload seed", payload.seed)] if payload.seed else []),
                *([("Payload SHA-256", payload.sha256)] if payload.sha256 else []),
            ]
        ),
        "<h2>Results</h2>",
        table(
            [
                "No.",
                "Configuration",
                "Used",
                "PSNR",
                "SSIM",
                "Replaced bits",
                "In order",
                "Chi-square",
                "Sample pairs",
                "JPEG colors",
                "Recovered",
            ],
            [
                ["", "Original image", "", "", "", *(_level(original.findings, t) for t in tests)]
                + [""],
                *(
                    [
                        trial.number,
                        describe(trial.settings),
                        percent(payload.size_bytes / max(1, trial.capacity_bytes), 2),
                        _decibels(trial.quality.psnr),
                        _similarity(trial.quality.ssim),
                        *(_level(trial.findings, t) for t in tests),
                        "Every byte" if trial.recovered else "Failed",
                    ]
                    for trial in data.trials
                ),
            ],
        ),
        "<p>“Nothing unusual” does not mean that hidden data cannot be found.</p>",
        f"<p>{escape(data.scope)}</p>",
        f"<p>{escape(ONE_LINE)}</p>",
    ]
    if unseen:
        sections.append(
            "<p>Only the check of JPEG colors can notice data in planes 6 and 7 "
            f"(number {', '.join(unseen)}).</p>"
        )
    if evidence := _evidence(original.findings, []):
        sections += ["<h2>Original image</h2>", *evidence]
    for trial in data.trials:
        planes = [p for p in sorted({0, *trial.settings.planes}) if p < PLANES]
        quality = trial.quality
        sections += [
            f"<h2>{trial.number}. {escape(describe(trial.settings))}</h2>",
            definitions(
                [
                    *([("Seed", trial.seed)] if trial.seed else []),
                    ("Capacity", f"{trial.capacity_bytes:,} bytes"),
                    ("Changed pixels", f"{quality.changed_pixels:,} of {quality.total_pixels:,}"),
                    ("Largest difference", f"{quality.max_difference} of 255"),
                    ("MSE", f"{quality.mse:.6g}"),
                    *([("Pixel SHA-256", trial.pixels_sha256)] if trial.pixels_sha256 else []),
                    (
                        "Time, one run",
                        f"Embed {trial.embed_ms:.1f} ms, extract {trial.extract_ms:.1f} ms",
                    ),
                ]
            ),
            "<h3>Test results</h3>",
            table(
                ["Test", "Kind of evidence", "Result", "Measured", "Estimated size"],
                [
                    [
                        item.title,
                        KINDS[item.kind].label,
                        LEVELS[item.level].label,
                        item.measured,
                        item.size.text if item.size else "",
                    ]
                    for item in trial.findings
                ],
            ),
            *_evidence(trial.findings, trial.in_original),
            "<h3>By channel</h3>",
            table(
                [
                    "Channel",
                    "MSE",
                    "PSNR",
                    "SSIM",
                    *(f"Replaced bits, plane {plane}" for plane in planes),
                ],
                [
                    [
                        CHANNEL_NAMES[after.channel],
                        f"{quality.channels[after.channel].mse:.6g}",
                        _decibels(quality.channels[after.channel].psnr),
                        _similarity(quality.channels[after.channel].ssim),
                        *(
                            f"{share(before.weighted.planes[plane].estimate)} to "
                            f"{share(after.weighted.planes[plane].estimate)}"
                            for plane in planes
                        ),
                    ]
                    for before, after in zip(original.channels, trial.channels, strict=True)
                ],
            ),
        ]
    sections += ["<h2>Known limits of the pixel tests</h2>", bullets(data.limits)]
    sections += ["<h2>Methods</h2>", bullets(data.methods)]
    return page(f"Algorithm Playground results: {image.filename}", sections)
