"""Response and request shapes. Field names are the public API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .. import config
from ..analysis.analyze import Analysis
from ..analysis.assessment import PLAYGROUND_SCOPE, LineId, in_original
from ..analysis.content import Kind
from ..analysis.evidence import Group, Level, LinkKind, ReasonKind, vocabulary
from ..analysis.evidence import Kind as EvidenceKind
from ..analysis.findings import NOTICE, Finding
from ..experiments import export as exports
from ..experiments.runner import Trial
from ..forensics.compare import Comparison
from ..stego.container import Header
from ..stego.engine import MAX_HEADERS, Detection, EmbedSettings
from ..stego.raw import Layout
from .store import EmbedRecord, Experiment, StoredImage

Placement = Literal["sequential", "scattered"]
PayloadKind = Literal["text", "file"]
PayloadSource = Literal["text", "file", "test_data"]


class Out(BaseModel):
    """A response read directly from an engine result with the same field names."""

    model_config = ConfigDict(from_attributes=True)


class SettingsOut(BaseModel):
    channels: str
    bits: int
    planes: list[int] = Field(description="The bit planes used, highest first.")
    placement: Placement

    @classmethod
    def of(cls, settings: EmbedSettings) -> SettingsOut:
        placement = "scattered" if settings.scattered else "sequential"
        return cls(
            channels=settings.channels,
            bits=settings.bits,
            planes=settings.planes,
            placement=placement,
        )


class RegionOut(Out):
    left: int
    top: int
    width: int
    height: int


class ChannelQualityOut(Out):
    mse: float
    psnr: float | None
    ssim: float | None


class ComparisonOut(Out):
    mse: float
    psnr: float | None = Field(description="Decibels. Null when the images are identical.")
    ssim: float | None = Field(description="Null when an image side is under 11 pixels.")
    identical: bool
    changed_pixels: int
    changed_samples: int
    total_pixels: int
    max_difference: int
    changed_region: RegionOut | None
    changed_bits: dict[str, list[int]] = Field(description="Changed pixels in bits 0 to 7.")
    channels: dict[str, ChannelQualityOut]

    @classmethod
    def of(cls, comparison: Comparison) -> ComparisonOut:
        return cls.model_validate(comparison)


class EmbedOut(BaseModel):
    source_id: str
    settings: SettingsOut
    encrypted: bool
    payload_type: PayloadKind
    payload_bytes: int
    capacity_bytes: int
    quality: ComparisonOut
    pixels_sha256: str

    @classmethod
    def of(cls, record: EmbedRecord) -> EmbedOut:
        return cls(
            source_id=record.source_id,
            settings=SettingsOut.of(record.settings),
            encrypted=record.encrypted,
            payload_type=record.payload_type,
            payload_bytes=record.payload_bytes,
            capacity_bytes=record.capacity_bytes,
            quality=ComparisonOut.of(record.quality),
            pixels_sha256=record.pixels_sha256,
        )


class ImageOut(BaseModel):
    id: str
    filename: str
    created_at: datetime
    width: int
    height: int
    file_bytes: int
    sha256: str
    bit_depth: int
    color_mode: str
    has_alpha: bool
    converted_to_rgb: bool
    trailing_bytes: int
    embed: EmbedOut | None

    @classmethod
    def of(cls, item: StoredImage) -> ImageOut:
        image = item.image
        return cls(
            id=item.id,
            filename=item.filename,
            created_at=item.created_at,
            width=image.width,
            height=image.height,
            file_bytes=len(image.data),
            sha256=image.sha256,
            bit_depth=image.structure.bit_depth,
            color_mode=image.color_mode,
            has_alpha=image.alpha is not None,
            converted_to_rgb=image.converted_to_rgb,
            trailing_bytes=image.structure.trailing_bytes,
            embed=EmbedOut.of(item.embed) if item.embed else None,
        )


class CapacityIn(BaseModel):
    channels: str = "RGB"
    bits: int | None = Field(default=None, description="The lowest 1 to 4 bits. 1 when omitted.")
    planes: list[int] | None = Field(default=None, max_length=8, description="Instead of bits.")
    encrypt: bool = False
    filename: str = Field(default="", max_length=1000)


class CapacityOut(BaseModel):
    maximum_bytes: int
    overhead_bytes: int
    total_bytes: int
    limit_bytes: int


class DetectedOut(BaseModel):
    index: int
    version: int
    settings: SettingsOut
    encrypted: bool
    payload_type: PayloadKind
    stored_bytes: int
    seed: str | None = Field(description="Scatter seed in hexadecimal. Null when sequential.")

    @classmethod
    def of(cls, index: int, header: Header) -> DetectedOut:
        return cls(
            index=index,
            version=header.version,
            settings=SettingsOut.of(EmbedSettings.from_header(header)),
            encrypted=header.encrypted,
            payload_type=header.payload_type.name.lower(),
            stored_bytes=header.body_length,
            seed=header.seed.hex() if header.scattered else None,
        )


class DetectionOut(BaseModel):
    status: Literal["found", "damaged", "unsupported", "none"]
    payloads: list[DetectedOut]

    @classmethod
    def of(cls, found: Detection) -> DetectionOut:
        if found.headers:
            status = "found"
        elif found.unsupported_version is not None:
            status = "unsupported"
        else:
            status = "damaged" if found.damaged else "none"
        payloads = [DetectedOut.of(i, header) for i, header in enumerate(found.headers)]
        return cls(status=status, payloads=payloads)


class ChiPointOut(Out):
    portion: float
    p_value: float | None


class PlaneOut(Out):
    plane: int
    ones: float
    transitions: float | None
    entropy: float


class StretchOut(Out):
    start: float = Field(description="First row, as a share of the height from the top.")
    end: float
    inside: float = Field(description="Estimated share of replaced bits in these rows.")
    outside: float
    strength: float = Field(description="Difference between the two, in standard errors.")


class WeightedPlaneOut(Out):
    plane: int
    estimate: float | None = Field(
        description="Estimated share of replaced bits. It can be slightly below 0 or above 1."
    )
    error: float | None
    bands: list[float | None] = Field(
        description="The estimate for up to 64 equal strips from top to bottom."
    )
    stretch: StretchOut | None = Field(
        description="The run of rows that stands out most, whether or not it is unusual."
    )


class WeightedOut(Out):
    residual: float | None = Field(
        description="Mean squared distance between pixels and their prediction."
    )
    planes: list[WeightedPlaneOut]


class ChannelOut(Out):
    channel: Literal["R", "G", "B"]
    histogram: list[int]
    minimum: int
    maximum: int
    mean: float
    deviation: float
    distinct_values: int
    entropy: float
    planes: list[PlaneOut]
    chi_square: list[ChiPointOut]
    sample_pair_estimate: float | None
    plane_pair_estimates: list[float | None] = Field(
        description="Experimental estimates for bits 0 to 7. No finding uses them above bit 0."
    )
    weighted: WeightedOut = Field(description="Weighted stego-image analysis of bits 0 to 5.")


class RunOut(Out):
    start: float = Field(description="Position from the top, as a share of the height.")
    end: float
    inside: float = Field(description="Share of impossible colors within the run.")
    outside: float
    count: int


class ColorsOut(Out):
    pixels: int
    checked: int = Field(description="Pixels in which no channel is 0 or 255.")
    impossible: int = Field(description="Checked pixels whose color no JPEG decoder produces.")
    gray: int = Field(description="Checked pixels with three equal values.")
    unevenness: float | None = Field(
        description="How much their share differs between parts of the picture. 0 is even."
    )
    run: RunOut | None = Field(
        description="The run of pixels, in reading order, that holds most of them."
    )
    distinct: int | None = Field(
        description="Number of different colors. Null when there are more than 256."
    )


class ChunkOut(Out):
    kind: str
    description: str | None
    count: int
    total_bytes: int


class EntryOut(Out):
    source: str
    name: str
    value: str
    truncated: bool


class ExtraOut(Out):
    length: int
    recognized_as: str | None
    preview_hex: str = Field(description="The first 32 bytes.")
    complete: bool = Field(description="False when reading stopped at a limit.")


class PixelDataOut(Out):
    after_stream: ExtraOut | None = Field(description="Bytes behind the compressed pixels.")
    after_rows: ExtraOut | None = Field(description="Expanded bytes below the last row.")
    extra_rows: float
    problem: str | None = Field(description="Why the check stopped early. Null when it did not.")


class SectionNoteOut(Out):
    kind: str
    issue: Literal["foreign", "repeated", "large"]
    text: str
    extra: ExtraOut | None


class MetadataOut(Out):
    chunks: list[ChunkOut]
    entries: list[EntryOut]
    entries_omitted: int
    trailing: ExtraOut | None
    pixel_data: PixelDataOut
    notes: list[SectionNoteOut] = Field(description="Unusual content of standard sections.")


class PlaceOut(Out):
    plane: int
    channels: list[Literal["R", "G", "B"]]
    start: float | None = Field(description="First row, as a share of the height. Null for all.")
    end: float | None


class SizeRangeOut(Out):
    low_bytes: int
    high_bytes: int
    text: str


class ReferenceOut(Out):
    tested: int = Field(description="Ordinary images in the test.")
    reached: int = Field(description="Those with the same level in the same test.")
    highest: float = Field(description="The share in the kind of picture where it is highest.")
    highest_group: str
    text: str


class ReasonOut(Out):
    kind: ReasonKind
    source: str = Field(description="The check or the property of the picture it comes from.")
    text: str
    plane: int | None
    channels: list[Literal["R", "G", "B"]] = Field(description="Empty for the whole image.")
    start: float | None = Field(description="First row, as a share of the height. Null for all.")
    end: float | None
    where: str = Field(description="The place in words. Empty for the whole image.")


class LinkOut(Out):
    finding: str = Field(description="Id of the other finding.")
    kind: LinkKind
    text: str
    places: list[PlaceOut] = Field(description="Planes and channels that both use.")


class MeasurementOut(Out):
    plane: int
    channel: Literal["R", "G", "B"]
    value: float
    limit: float
    reached: bool = Field(
        description="Whether this channel has all that it needs for an alarm. The level also "
        "depends on the other channels and on the picture."
    )


class TermOut(Out):
    label: str
    short: str
    meaning: str


class VocabularyOut(BaseModel):
    levels: dict[Level, TermOut]
    kinds: dict[EvidenceKind, TermOut]
    groups: dict[Group, TermOut] = Field(description="Headings for findings, in order.")
    reasons: dict[ReasonKind, TermOut]
    links: dict[LinkKind, TermOut]
    notes: dict[str, TermOut] = Field(description="Names of the details of a finding.")

    @classmethod
    def current(cls) -> VocabularyOut:
        return cls.model_validate(vocabulary(), from_attributes=True)


class FindingOut(Out):
    id: str
    level: Level
    title: str
    measured: str
    rule: str
    meaning: str
    innocent_explanation: str
    places: list[PlaceOut] = Field(description="Planes, channels and rows that are unusual.")
    kind: EvidenceKind = Field(description="What the finding is based on, whatever its level.")
    size: SizeRangeOut | None = Field(description="How much data would explain an alarm.")
    supported_by: list[str] = Field(description="Other pixel tests that raise an alarm too.")
    contradicted_by: list[str] = Field(description="What speaks against an alarm.")
    reference: ReferenceOut | None = Field(
        description="How often ordinary images reach the same result. Null when not measured."
    )
    reasons: list[ReasonOut] = Field(
        description="Why this is not an alarm, or which part of the alarm does not count."
    )
    related: list[LinkOut] = Field(description="Findings that are not independent of this one.")
    measurements: list[MeasurementOut] = Field(description="Values and limits of a pixel test.")
    false_finds: ReferenceOut | None = Field(
        description="How often this search finds something in unchanged images."
    )
    group: Group = Field(description="Where it is shown. Follows from the level and the kind.")
    rule_version: int = Field(description="Rises when the results of this test change.")


class SummaryOut(Out):
    level: Level
    title: str
    text: str


class LineOut(Out):
    id: LineId
    title: str
    level: Level = Field(description="The strongest level among the findings.")
    group: Group
    text: str
    findings: list[str] = Field(description="Ids of all findings that count as this one line.")


class OverviewOut(Out):
    lines: list[LineOut] = Field(description="Separate lines of evidence. There is no score.")
    disagreements: list[str]
    notes: list[str]
    not_examined: list[str]
    limits: list[str] = Field(description="Known weaknesses of the pixel tests.")


class TransparencyOut(Out):
    histogram: list[int]
    minimum: int
    maximum: int
    distinct_values: int
    entropy: float
    opaque: float = Field(description="Share of pixels with the value 255.")
    partial: float
    clear: float = Field(description="Share of pixels with the value 0.")
    clear_colors: int = Field(description="Different colors stored by fully transparent pixels.")
    planes: list[PlaneOut]


class AnalysisOut(BaseModel):
    notice: str
    summary: SummaryOut
    overview: OverviewOut
    findings: list[FindingOut]
    channels: list[ChannelOut]
    colors: ColorsOut = Field(description="Colors that JPEG cannot produce.")
    metadata: MetadataOut
    detection: DetectionOut
    transparency: TransparencyOut | None = Field(description="Null without transparency.")
    pixel_note: str | None = Field(description="Why the pixel tests give no result.")
    layouts: list[LayoutHitOut] = Field(description="Readable data in common layouts.")
    texts: list[TextHitOut] = Field(description="Readable text at other positions.")
    repeats: list[RepeatHitOut] = Field(description="Bits that are stored more than once.")
    vocabulary: VocabularyOut = Field(description="Names of the levels and kinds of evidence.")

    @classmethod
    def of(cls, analysis: Analysis) -> AnalysisOut:
        return cls(
            notice=NOTICE,
            summary=SummaryOut.model_validate(analysis.summary),
            overview=OverviewOut.model_validate(analysis.overview),
            findings=[FindingOut.model_validate(item) for item in analysis.findings],
            channels=[ChannelOut.model_validate(item) for item in analysis.channels],
            colors=ColorsOut.model_validate(analysis.colors),
            transparency=TransparencyOut.model_validate(analysis.transparency)
            if analysis.transparency
            else None,
            pixel_note=analysis.pixel_note,
            layouts=[LayoutHitOut.model_validate(item) for item in analysis.layouts],
            texts=[TextHitOut.model_validate(item) for item in analysis.texts],
            repeats=[RepeatHitOut.model_validate(item) for item in analysis.repeats],
            metadata=MetadataOut.model_validate(analysis.metadata),
            detection=DetectionOut.of(analysis.detection),
            vocabulary=VocabularyOut.current(),
        )


class TrialOut(BaseModel):
    number: int = Field(description="Position in the experiment, from 1.")
    settings: SettingsOut
    seed: str | None
    payload_bytes: int
    capacity_bytes: int
    quality: ComparisonOut
    channels: list[ChannelOut]
    findings: list[FindingOut]
    in_original: list[str] = Field(
        description="Tests whose alarm or mixed signals the unchanged image already had."
    )
    recovered: bool = Field(description="The digest was valid and every byte came back.")
    embed_ms: float
    extract_ms: float
    pixels_sha256: str

    @classmethod
    def of(cls, number: int, trial: Trial, original: tuple[Finding, ...]) -> TrialOut:
        return cls(
            number=number,
            settings=SettingsOut.of(trial.settings),
            seed=trial.seed.hex() if trial.seed else None,
            payload_bytes=trial.payload_bytes,
            capacity_bytes=trial.capacity_bytes,
            quality=ComparisonOut.of(trial.quality),
            channels=[ChannelOut.model_validate(item) for item in trial.channels],
            findings=[FindingOut.model_validate(item) for item in trial.findings],
            in_original=in_original(original, trial.findings),
            recovered=trial.recovered,
            embed_ms=trial.embed_ms,
            extract_ms=trial.extract_ms,
            pixels_sha256=trial.pixels_sha256,
        )


class ExperimentPayloadOut(BaseModel):
    kind: PayloadSource
    size_bytes: int
    seed: str | None


class ExperimentOut(BaseModel):
    id: str
    created_at: datetime
    image_id: str
    filename: str
    payload: ExperimentPayloadOut
    notice: str
    scope: str = Field(description="What the Playground does not search.")
    channels: list[ChannelOut] = Field(description="Statistics of the unchanged image.")
    findings: list[FindingOut]
    trials: list[TrialOut]
    vocabulary: VocabularyOut

    @classmethod
    def of(cls, item: Experiment) -> ExperimentOut:
        payload = item.payload
        return cls(
            id=item.id,
            created_at=item.created_at,
            image_id=item.image_id,
            filename=item.filename,
            payload=ExperimentPayloadOut(
                kind=payload.kind,
                size_bytes=payload.size,
                seed=payload.seed.hex() if payload.seed else None,
            ),
            notice=NOTICE,
            scope=PLAYGROUND_SCOPE,
            channels=[ChannelOut.model_validate(channel) for channel in item.channels],
            findings=[FindingOut.model_validate(finding) for finding in item.findings],
            trials=[TrialOut.of(i, trial, item.findings) for i, trial in enumerate(item.trials, 1)],
            vocabulary=VocabularyOut.current(),
        )


class ExportIn(BaseModel):
    format: Literal["html", "json"] = "html"
    fingerprints: bool = Field(
        default=False, description="Include hashes of a message or file and of its images."
    )


class RecipeOut(BaseModel):
    """What is needed to repeat an exported experiment, and how a repetition compares."""

    created_at: datetime
    tool_version: str
    format_version: int
    recorded: exports.AnyExperiment = Field(
        description="Everything the file holds, as its version of STEGOMINE recorded it. It is "
        "never calculated again."
    )
    image: exports.ExportedImage
    payload: exports.ExportedPayload
    trials: list[RecipeTrialOut]
    differences: list[DifferenceOut] | None = Field(
        description="Null when no experiment was given. Empty when every figure is the same."
    )
    vocabulary: VocabularyOut
    rule_changes: list[RuleChangeOut] | None = Field(
        description="Results that differ because the rules changed after the file was made. These "
        "are not errors. Null when no experiment was given."
    )


class RecipeTrialOut(BaseModel):
    settings: SettingsOut
    seed: str | None


class DifferenceOut(Out):
    trial: int | None = Field(description="Position in the file, or null for the original image.")
    figure: str
    expected: str
    found: str


class RuleChangeOut(Out):
    trial: int | None = Field(description="Position in the file, or null for the original image.")
    finding: str
    title: str
    recorded: Level = Field(description="The level in the file.")
    recalculated: Level = Field(description="The level under the current rules.")
    places_differ: bool = Field(
        description="Whether the planes, channels or rows differ, also at the same level."
    )


class CompareIn(BaseModel):
    original_id: str = Field(max_length=64)
    suspect_id: str = Field(max_length=64)


class PixelsOut(BaseModel):
    left: int
    top: int
    width: int
    height: int
    rows: list[list[list[int]]] = Field(description="Red, green and blue for each pixel.")
    alpha: list[list[int]] | None = Field(description="Null without transparency.")


class ReportIn(BaseModel):
    image_id: str = Field(max_length=64)
    original_id: str | None = Field(default=None, max_length=64)
    format: Literal["html", "json"] = "html"


class LayoutIn(BaseModel):
    channels: str = Field(default="RGB", max_length=4, description="Reading order, such as BGR.")
    planes: list[int] = Field(default=[0], max_length=8, description="Reading order.")
    order: Literal["rows", "columns"] = "rows"
    first_bit: Literal["highest", "lowest"] = "highest"
    end_marker: bool = Field(default=False, description="Every ninth bit marks the last byte.")
    seed: str | None = Field(default=None, pattern="^[0-9a-f]{16}$")
    skip_bits: int = Field(default=0, ge=0, le=7, description="Bits in front of the first byte.")

    def layout(self) -> Layout:
        seed = bytes.fromhex(self.seed) if self.seed else None
        return Layout(
            self.channels,
            tuple(self.planes),
            self.order,
            self.first_bit,
            self.end_marker,
            seed,
            self.skip_bits,
        )


class LayoutOut(Out):
    channels: str
    planes: list[int]
    order: Literal["rows", "columns"]
    first_bit: Literal["highest", "lowest"]
    end_marker: bool
    skip_bits: int


class ContentOut(Out):
    kind: Kind = Field(
        description="complete: a whole file whose checksums match. signature: only the start "
        "matches. text: the start is readable, and is named JSON data when it is whole JSON."
    )
    name: str | None
    length: int | None = Field(description="Size of a complete file or of the text.")


class LayoutHitOut(Out):
    layout: LayoutOut
    offset: int
    content: ContentOut
    preview: str


class TextHitOut(LayoutHitOut):
    column: int = Field(description="The pixel with the first bit, from 0.")
    row: int


class RepeatPartOut(Out):
    column: int = Field(description="The pixel with the first bit, from 0.")
    row: int
    end_column: int = Field(description="The pixel with the last bit.")
    end_row: int
    copies: float


class RepeatHitOut(Out):
    layout: LayoutOut
    offset: int
    block_bits: int = Field(description="Length of one copy.")
    copies: float
    parts: list[RepeatPartOut] = Field(description="Where the copies are, at most 20 places.")
    part_count: int = Field(description="All places, also those that are not listed.")
    share: float = Field(description="Share of the bits of this layout that the copies fill.")
    evidence: float = Field(description="Strength in bits. 100 are needed.")
    content: ContentOut = Field(description="What one copy holds.")


class RawIn(BaseModel):
    layout: LayoutIn = LayoutIn()
    offset: int = Field(default=0, ge=0, le=2**40, description="Bytes to skip.")
    length: int = Field(default=config.MAX_RAW_BYTES, ge=1, le=config.MAX_RAW_BYTES)


class RawPreviewOut(BaseModel):
    capacity_bytes: int = Field(description="Whole bytes in this layout, before the offset.")
    available_bytes: int = Field(description="Bytes that can be saved with this request.")
    content: ContentOut
    preview_hex: str
    preview_text: str = Field(description="Printable ASCII. Other bytes are dots.")
    readable: str | None = Field(description="The same start as text in any script, or null.")


class ExtractIn(BaseModel):
    password: str | None = Field(default=None, max_length=1024)
    index: int = Field(default=0, ge=0, lt=MAX_HEADERS)


class ExtractOut(BaseModel):
    payload: DetectedOut
    integrity: Literal["verified"]
    authenticated: bool = Field(description="True when AES-256-GCM confirmed the payload.")
    filename: str | None
    size_bytes: int
    sha256: str
    text: str | None
    content_base64: str


class HealthOut(BaseModel):
    status: Literal["ok"]
    version: str
    max_image_bytes: int
    max_image_pixels: int
    max_payload_bytes: int
    max_text_bytes: int
    min_password_chars: int
    image_ttl_seconds: int
    max_trials: int
