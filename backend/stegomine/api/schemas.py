"""Response and request shapes. Field names are the public API."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..forensics.compare import Comparison
from ..stego.container import Header
from ..stego.engine import EmbedSettings
from .store import EmbedRecord, StoredImage

Placement = Literal["sequential", "scattered"]
PayloadKind = Literal["text", "file"]


class SettingsOut(BaseModel):
    channels: str
    bits: int
    placement: Placement

    @classmethod
    def of(cls, settings: EmbedSettings) -> SettingsOut:
        placement = "scattered" if settings.scattered else "sequential"
        return cls(channels=settings.channels, bits=settings.bits, placement=placement)


class QualityOut(BaseModel):
    mse: float
    psnr: float | None = Field(description="Decibels. Null when the images are identical.")
    identical: bool
    changed_pixels: int
    changed_samples: int
    total_pixels: int
    max_difference: int

    @classmethod
    def of(cls, comparison: Comparison) -> QualityOut:
        return cls(**vars(comparison))


class EmbedOut(BaseModel):
    source_id: str
    settings: SettingsOut
    encrypted: bool
    payload_type: PayloadKind
    payload_bytes: int
    capacity_bytes: int
    quality: QualityOut

    @classmethod
    def of(cls, record: EmbedRecord) -> EmbedOut:
        return cls(
            source_id=record.source_id,
            settings=SettingsOut.of(record.settings),
            encrypted=record.encrypted,
            payload_type=record.payload_type,
            payload_bytes=record.payload_bytes,
            capacity_bytes=record.capacity_bytes,
            quality=QualityOut.of(record.quality),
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
    bits: int = 1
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

    @classmethod
    def of(cls, index: int, header: Header) -> DetectedOut:
        return cls(
            index=index,
            version=1,
            settings=SettingsOut.of(EmbedSettings.from_header(header)),
            encrypted=header.encrypted,
            payload_type=header.payload_type.name.lower(),
            stored_bytes=header.body_length,
        )


class DetectionOut(BaseModel):
    status: Literal["found", "damaged", "none"]
    payloads: list[DetectedOut]


class ExtractIn(BaseModel):
    password: str | None = Field(default=None, max_length=1024)
    index: int = Field(default=0, ge=0, le=27)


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
