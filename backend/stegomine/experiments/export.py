"""Export an experiment. The same strict models read an exported file again."""

from __future__ import annotations

from datetime import UTC, datetime
from html import escape
from typing import TYPE_CHECKING, Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

from .. import __version__, config
from ..analysis.findings import NOTICE, Level
from ..forensics.html import CHANNEL_NAMES, LEVELS, definitions, page, percent, table

if TYPE_CHECKING:
    from ..analysis.statistics import ChannelStatistics
    from ..api.store import Experiment

FORMAT = "stegomine-experiment"
FORMAT_VERSION = 1
METHODS = [
    "Data replaces bits of the chosen planes. Test data is random-looking and made from a seed.",
    "MSE and PSNR over all RGB values. SSIM with an 11 by 11 Gaussian window "
    "(Wang and others, 2004).",
    "Chi-square test on pairs of values (Westfeld and Pfitzmann, 1999) and sample pair analysis "
    "(Dumitrescu, Wu and Wang, 2003). Both read only the lowest bit.",
    "The pair estimates above bit 0 are experimental and have no alarm level.",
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


class ExportedChannel(Strict):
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


class ExportedFinding(Strict):
    id: Name
    level: Level
    title: Text
    measured: Text
    rule: Text
    meaning: Text
    innocent_explanation: Text


Channels = Annotated[list[ExportedChannel], Field(min_length=3, max_length=3)]
Findings = Annotated[list[ExportedFinding], Field(max_length=10)]


class ExportedOriginal(Strict):
    channels: Channels
    findings: Findings


class ExportedTrial(Strict):
    number: Annotated[int, Field(ge=1, le=config.MAX_TRIALS)]
    settings: ExportedSettings
    seed: Seed | None
    capacity_bytes: Count
    recovered: bool
    quality: ExportedQuality
    channels: Channels
    findings: Findings
    embed_ms: float
    extract_ms: float
    pixels_sha256: Hash | None


class ExportedExperiment(Strict):
    format: Literal["stegomine-experiment"]
    format_version: Literal[1]
    tool_version: Name
    created_at: AwareDatetime
    notice: Text
    methods: Annotated[list[Text], Field(max_length=20)]
    image: ExportedImage
    payload: ExportedPayload
    original: ExportedOriginal
    trials: Annotated[list[ExportedTrial], Field(min_length=1, max_length=config.MAX_TRIALS)]


def _plain(item: Any) -> Any:
    """Turn engine results into the plain values that a JSON file holds."""
    if hasattr(item, "__dataclass_fields__"):
        return {name: _plain(getattr(item, name)) for name in item.__dataclass_fields__}
    if isinstance(item, dict):
        return {key: _plain(value) for key, value in item.items()}
    if isinstance(item, (list, tuple)):
        return [_plain(value) for value in item]
    return item


def _channels(channels: tuple[ChannelStatistics, ...]) -> list[dict[str, Any]]:
    """The figures that this format holds."""
    return [
        {name: _plain(getattr(channel, name)) for name in ExportedChannel.model_fields}
        for channel in channels
    ]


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
            "channels": _channels(experiment.channels),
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
                "channels": _channels(trial.channels),
                "findings": _plain(trial.findings),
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


def _level(findings: list[ExportedFinding], finding_id: str) -> str:
    return next((LEVELS[item.level] for item in findings if item.id == finding_id), "No result")


def _decibels(value: float | None) -> str:
    return "Infinite" if value is None else f"{value:.2f} dB"


def _similarity(value: float | None) -> str:
    return "No result" if value is None else f"{value:.6f}"


def to_html(data: ExportedExperiment) -> bytes:
    image, payload, original = data.image, data.payload, data.original
    kinds = {"text": "Message", "file": "File", "test_data": "Test data"}
    tests = ("chi_square", "sample_pairs")
    unseen = [str(trial.number) for trial in data.trials if 0 not in trial.settings.planes]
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
                "Chi-square",
                "Sample pairs",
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
    ]
    if unseen:
        sections.append(
            "<p>Both tests read only the lowest bit, so they miss data in other planes "
            f"(number {', '.join(unseen)}).</p>"
        )
    for trial in data.trials:
        planes = sorted({0, *trial.settings.planes})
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
            "<h3>By channel</h3>",
            table(
                [
                    "Channel",
                    "MSE",
                    "PSNR",
                    "SSIM",
                    *(f"Pair estimate, plane {plane}" for plane in planes),
                ],
                [
                    [
                        CHANNEL_NAMES[after.channel],
                        f"{quality.channels[after.channel].mse:.6g}",
                        _decibels(quality.channels[after.channel].psnr),
                        _similarity(quality.channels[after.channel].ssim),
                        *(
                            f"{percent(before.plane_pair_estimates[plane])} to "
                            f"{percent(after.plane_pair_estimates[plane])}"
                            for plane in planes
                        ),
                    ]
                    for before, after in zip(original.channels, trial.channels, strict=True)
                ],
            ),
        ]
    methods = "".join(f"<li>{escape(text)}</li>" for text in data.methods)
    sections.append(f"<h2>Methods</h2><ul>{methods}</ul>")
    return page(f"Algorithm Playground results: {image.filename}", sections)
