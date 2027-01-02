"""HTTP routes. Each one validates input, calls an engine and shapes the result."""

from __future__ import annotations

import base64
import hashlib
import threading
from typing import Annotated, Literal
from urllib.parse import quote

import numpy as np
from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile

from .. import __version__, config
from ..analysis.analyze import Analysis, analyze
from ..analysis.content import identify
from ..analysis.layouts import preview, printable, search
from ..analysis.repeats import search_repeats
from ..analysis.text_search import search_text, stored_payloads
from ..core import views
from ..core.filenames import safe_filename
from ..core.image import encode_png, load_png, pixel_hash
from ..errors import StegomineError
from ..experiments import payloads
from ..forensics import report
from ..forensics.compare import Comparison, check_same_size, compare
from ..stego import engine
from ..stego.container import Payload, PayloadType
from ..stego.engine import EmbedSettings
from ..stego.raw import RawReader
from . import schemas
from .store import EmbedRecord, ExperimentStore, ImageStore, StoredImage

router = APIRouter(prefix="/api/v1")

# Large images and key derivation are memory-hungry, so only a few run at once.
heavy = threading.BoundedSemaphore(2)


def get_store(request: Request) -> ImageStore:
    return request.app.state.store


def get_experiments(request: Request) -> ExperimentStore:
    return request.app.state.experiments


Store = Annotated[ImageStore, Depends(get_store)]
Experiments = Annotated[ExperimentStore, Depends(get_experiments)]
Seed = Annotated[str | None, Form(pattern="^[0-9a-f]{16}$")]
TestDataSize = Annotated[int | None, Form(ge=1, le=config.MAX_PAYLOAD_BYTES)]


@router.get("/health")
def health() -> schemas.HealthOut:
    return schemas.HealthOut(
        status="ok",
        version=__version__,
        max_image_bytes=config.MAX_IMAGE_BYTES,
        max_image_pixels=config.MAX_IMAGE_PIXELS,
        max_payload_bytes=config.MAX_PAYLOAD_BYTES,
        max_text_bytes=config.MAX_TEXT_BYTES,
        min_password_chars=config.MIN_PASSWORD_CHARS,
        image_ttl_seconds=config.IMAGE_TTL_SECONDS,
        max_trials=config.MAX_TRIALS,
    )


@router.post("/images", status_code=201)
def upload_image(store: Store, file: Annotated[UploadFile, File()]) -> schemas.ImageOut:
    data = file.file.read(config.MAX_IMAGE_BYTES + 1)
    with heavy:
        image = load_png(data)
    return schemas.ImageOut.of(store.add(safe_filename(file.filename, "image.png"), image))


@router.get("/images")
def list_images(store: Store) -> list[schemas.ImageOut]:
    return [schemas.ImageOut.of(item) for item in store.list()]


@router.get("/images/{image_id}")
def get_image(store: Store, image_id: str) -> schemas.ImageOut:
    return schemas.ImageOut.of(store.get(image_id))


@router.get("/images/{image_id}/file")
def get_image_file(store: Store, image_id: str, download: bool = False) -> Response:
    item = store.get(image_id)
    disposition = "attachment" if download else "inline"
    name = quote(item.filename, safe="")
    return Response(
        item.image.data,
        media_type="image/png",
        headers={"content-disposition": f"{disposition}; filename*=UTF-8''{name}"},
    )


@router.delete("/images/{image_id}", status_code=204)
def delete_image(store: Store, experiments: Experiments, image_id: str) -> None:
    store.remove(image_id)
    experiments.forget_image(image_id)


@router.post("/images/{image_id}/capacity")
def get_capacity(store: Store, image_id: str, options: schemas.CapacityIn) -> schemas.CapacityOut:
    image = store.get(image_id).image
    filename = safe_filename(options.filename) if options.filename else ""
    result = engine.capacity(
        image.width * image.height,
        embed_settings(options.channels, options.bits, options.planes),
        encrypted=options.encrypt,
        filename=filename,
    )
    return schemas.CapacityOut(
        maximum_bytes=min(result.maximum, config.MAX_PAYLOAD_BYTES),
        overhead_bytes=result.overhead,
        total_bytes=result.total,
        limit_bytes=config.MAX_PAYLOAD_BYTES,
    )


def embed_settings(
    channels: str, bits: int | None, planes: list[int] | None, *, scattered: bool = False
) -> EmbedSettings:
    if planes is None:
        return EmbedSettings(channels, 1 if bits is None else bits, scattered)
    if bits is not None:
        raise StegomineError("invalid_planes", "Choose bits or bit planes, not both.", 422)
    return EmbedSettings(channels, scattered=scattered, planes=tuple(planes))


def read_payload(
    kind: str,
    text: str | None,
    file: UploadFile | None,
    size: int | None = None,
    seed: str | None = None,
) -> Payload:
    if kind == "test_data":
        if size is None or seed is None or text or file is not None:
            raise StegomineError(
                "missing_test_data", "Test data needs a size and a seed, and nothing else.", 422
            )
        return payloads.generate(bytes.fromhex(seed), size)
    if size is not None or seed is not None:
        raise StegomineError(
            "unexpected_test_data", "Only test data takes a payload size and seed.", 422
        )
    if kind == "text":
        # Browsers rewrite line breaks in form fields, so the interface sends messages as a
        # file part, which arrives unchanged. The plain field remains for other clients.
        if (file is None) == (not text):
            raise StegomineError("empty_message", "Enter a message to hide.", 422)
        if file is not None:
            content = file.file.read(config.MAX_TEXT_BYTES + 1)
        else:
            content = text.encode("utf-8", "surrogatepass")
        if not content:
            raise StegomineError("empty_message", "Enter a message to hide.", 422)
        if len(content) > config.MAX_TEXT_BYTES:
            raise StegomineError(
                "payload_too_large",
                "The message is too long. Hide it as a file instead.",
                413,
                limit_bytes=config.MAX_TEXT_BYTES,
            )
        try:
            content.decode("utf-8")
        except UnicodeDecodeError:
            raise StegomineError(
                "invalid_text", "The message contains characters that cannot be stored.", 422
            ) from None
        return Payload(PayloadType.TEXT, content)
    if file is None or text:
        raise StegomineError("missing_file", "Choose a file to hide.", 422)
    content = file.file.read(config.MAX_PAYLOAD_BYTES + 1)
    return Payload(PayloadType.FILE, content, safe_filename(file.filename))


@router.post("/images/{image_id}/embed", status_code=201)
def embed_payload(
    store: Store,
    image_id: str,
    payload_type: Annotated[schemas.PayloadSource, Form()],
    channels: Annotated[str, Form()] = "RGB",
    bits: Annotated[int | None, Form()] = None,
    planes: Annotated[list[int] | None, Form()] = None,
    placement: Annotated[schemas.Placement, Form()] = "sequential",
    seed: Seed = None,
    encrypt: Annotated[bool, Form()] = False,
    password: Annotated[str | None, Form()] = None,
    text: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
    payload_bytes: TestDataSize = None,
    payload_seed: Seed = None,
) -> schemas.ImageOut:
    # A password that would be ignored could leave the user believing the payload is safe.
    if bool(password) != encrypt:
        raise StegomineError(
            "password_mismatch",
            "Enter a password to encrypt, or turn encryption on to use the password.",
            422,
        )
    source = store.get(image_id)
    settings = embed_settings(channels, bits, planes, scattered=placement == "scattered")
    payload = read_payload(payload_type, text, file, payload_bytes, payload_seed)
    with heavy:
        pixels = engine.embed(
            source.image.rgb,
            payload,
            settings,
            password or None,
            seed=bytes.fromhex(seed) if seed else None,
        )
        # Decoding the finished file proves that the download matches what was embedded.
        encoded = encode_png(pixels, source.image)
        if len(encoded) > config.MAX_IMAGE_BYTES:
            # The recipient could not open it, so refuse now instead of after sharing.
            raise StegomineError(
                "output_too_large",
                "The new image would be too large to open again. Use a smaller image.",
                413,
                limit_bytes=config.MAX_IMAGE_BYTES,
            )
        result = load_png(encoded)
        quality = compare(source.image.rgb, result.rgb)
    available = engine.capacity(
        result.width * result.height, settings, encrypted=encrypt, filename=payload.filename
    )
    record = EmbedRecord(
        source_id=source.id,
        settings=settings,
        encrypted=encrypt,
        payload_type=payload.type.name.lower(),
        payload_bytes=len(payload.content),
        capacity_bytes=min(available.maximum, config.MAX_PAYLOAD_BYTES),
        quality=quality,
        pixels_sha256=pixel_hash(result.rgb),
    )
    stem = source.filename.rsplit(".", 1)[0]
    stored = store.add(safe_filename(f"{stem}-stego.png"), result, record)
    stored.result(("comparison", source.id), lambda: quality)
    return schemas.ImageOut.of(stored)


@router.post("/images/{image_id}/detect")
def detect_payload(store: Store, image_id: str) -> schemas.DetectionOut:
    return schemas.DetectionOut.of(engine.detect(store.get(image_id).image.rgb))


def analysis_of(item: StoredImage) -> Analysis:
    with heavy:
        return item.result("analysis", lambda: analyze(item.image))


def _comparison(original: StoredImage, suspect: StoredImage) -> Comparison:
    with heavy:
        return suspect.result(
            ("comparison", original.id), lambda: compare(original.image.rgb, suspect.image.rgb)
        )


def _view(pixels: np.ndarray) -> Response:
    return Response(views.to_png(pixels), media_type="image/png")


@router.post("/images/{image_id}/analyze")
def analyze_image(store: Store, image_id: str) -> schemas.AnalysisOut:
    return schemas.AnalysisOut.of(analysis_of(store.get(image_id)))


@router.get("/images/{image_id}/view")
def view_image(
    store: Store, image_id: str, channel: str = "RGB", plane: int | None = None
) -> Response:
    image = store.get(image_id).image
    with heavy:
        return _view(views.layer(image.rgb, channel, plane, image.alpha))


@router.get("/images/{image_id}/pixels")
def get_pixels(
    store: Store,
    image_id: str,
    left: Annotated[int, Query(ge=0)],
    top: Annotated[int, Query(ge=0)],
    size: Annotated[int, Query(ge=1, le=64)] = 32,
) -> schemas.PixelsOut:
    image = store.get(image_id).image
    if left >= image.width or top >= image.height:
        raise StegomineError("outside_image", "That position is outside the image.", 422)
    block = image.rgb[top : top + size, left : left + size]
    alpha = image.alpha
    return schemas.PixelsOut(
        left=left,
        top=top,
        width=block.shape[1],
        height=block.shape[0],
        rows=block.tolist(),
        alpha=None if alpha is None else alpha[top : top + size, left : left + size].tolist(),
    )


@router.post("/compare")
def compare_images(store: Store, options: schemas.CompareIn) -> schemas.ComparisonOut:
    original, suspect = store.get(options.original_id), store.get(options.suspect_id)
    return schemas.ComparisonOut.of(_comparison(original, suspect))


@router.get("/compare/view")
def view_difference(
    store: Store,
    original_id: str,
    suspect_id: str,
    mode: Literal["changed", "amplified"] = "changed",
) -> Response:
    original, suspect = store.get(original_id), store.get(suspect_id)
    first, second = original.image.rgb, suspect.image.rgb
    check_same_size(first, second)
    if mode == "changed":
        with heavy:
            return _view(views.changed_pixels(first, second))
    factor = views.amplification(_comparison(original, suspect).max_difference)
    with heavy:
        return _view(views.amplified_difference(first, second, factor))


@router.post("/reports")
def create_report(store: Store, options: schemas.ReportIn) -> Response:
    suspect = store.get(options.image_id)
    original = store.get(options.original_id) if options.original_id else None
    data = report.collect(
        suspect.filename,
        suspect.image,
        analysis_of(suspect),
        original=(original.filename, original.image) if original else None,
        comparison=_comparison(original, suspect) if original else None,
    )
    with heavy:
        content = report.to_json(data) if options.format == "json" else report.to_html(data)
    return attachment(content, suspect.filename, "report", options.format)


MEDIA_TYPES = {"json": "application/json", "html": "text/html", "bin": "application/octet-stream"}


def attachment(content: bytes, image_name: str, suffix: str, extension: str) -> Response:
    """A download named after the image it describes."""
    stem = image_name.rsplit(".", 1)[0]
    name = quote(safe_filename(f"{stem}-{suffix}.{extension}"), safe="")
    return Response(
        content,
        media_type=MEDIA_TYPES[extension],
        headers={"content-disposition": f"attachment; filename*=UTF-8''{name}"},
    )


@router.post("/images/{image_id}/extract")
def extract_payload(store: Store, image_id: str, options: schemas.ExtractIn) -> schemas.ExtractOut:
    item = store.get(image_id)
    with heavy:
        header, payload = engine.extract(item.image.rgb, options.password, options.index)
    is_text = payload.type is PayloadType.TEXT
    return schemas.ExtractOut(
        payload=schemas.DetectedOut.of(options.index, header),
        integrity="verified",
        authenticated=header.encrypted,
        filename=None if is_text else payload.filename,
        size_bytes=len(payload.content),
        sha256=hashlib.sha256(payload.content).hexdigest(),
        text=payload.content.decode("utf-8") if is_text else None,
        content_base64=base64.b64encode(payload.content).decode("ascii"),
    )


@router.post("/images/{image_id}/raw/search")
def search_layouts(store: Store, image_id: str) -> list[schemas.LayoutHitOut]:
    item = store.get(image_id)
    with heavy:
        hits = item.result("layouts", lambda: search(item.image))
    return [schemas.LayoutHitOut.model_validate(hit) for hit in hits]


@router.post("/images/{image_id}/raw/search-text")
def search_texts(store: Store, image_id: str) -> list[schemas.TextHitOut]:
    """Readable text that starts anywhere. What `raw/search` finds is not repeated."""
    item = store.get(image_id)
    with heavy:
        layouts = item.result("layouts", lambda: search(item.image))
        known = stored_payloads(engine.detect(item.image.rgb))
        texts = item.result("texts", lambda: search_text(item.image, layouts, known))
    return [schemas.TextHitOut.model_validate(text) for text in texts]


@router.post("/images/{image_id}/raw/search-repeats")
def find_repeats(store: Store, image_id: str) -> list[schemas.RepeatHitOut]:
    """Bits that are stored more than once. The analysis only reads rows, this also columns."""
    item = store.get(image_id)
    with heavy:
        hits = item.result("repeats", lambda: search_repeats(item.image, ("rows", "columns")))
    return [schemas.RepeatHitOut.model_validate(hit) for hit in hits]


def _read_raw(store: ImageStore, image_id: str, options: schemas.RawIn) -> tuple[int, bytes]:
    reader = RawReader(store.get(image_id).image, options.layout.layout())
    return reader.capacity, reader.read(options.offset, options.length)


@router.post("/images/{image_id}/raw/preview")
def preview_raw(store: Store, image_id: str, options: schemas.RawIn) -> schemas.RawPreviewOut:
    with heavy:
        capacity, data = _read_raw(store, image_id, options)
        content = identify(data)
    start = data[: config.RAW_PREVIEW_BYTES]
    return schemas.RawPreviewOut(
        capacity_bytes=capacity,
        available_bytes=len(data),
        content=schemas.ContentOut.model_validate(content),
        preview_hex=start.hex(" "),
        preview_text=printable(start),
        readable=preview(start, content) if content.kind == "text" else None,
    )


@router.post("/images/{image_id}/raw/file")
def save_raw(store: Store, image_id: str, options: schemas.RawIn) -> Response:
    """The bytes as a download. The name never suggests a type that a computer would open."""
    with heavy:
        _, data = _read_raw(store, image_id, options)
    return attachment(data, store.get(image_id).filename, "raw", "bin")
