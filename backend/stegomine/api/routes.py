"""HTTP routes. Each one validates input, calls an engine and shapes the result."""

from __future__ import annotations

import base64
import hashlib
import threading
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile

from .. import __version__, config
from ..core.filenames import safe_filename
from ..core.image import encode_png, load_png
from ..errors import StegomineError
from ..forensics.compare import compare
from ..stego import engine
from ..stego.container import Payload, PayloadType
from ..stego.engine import EmbedSettings
from . import schemas
from .store import EmbedRecord, ImageStore

router = APIRouter(prefix="/api/v1")

# Large images and key derivation are memory-hungry, so only a few run at once.
_heavy = threading.BoundedSemaphore(2)


def get_store(request: Request) -> ImageStore:
    return request.app.state.store


Store = Annotated[ImageStore, Depends(get_store)]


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
    )


@router.post("/images", status_code=201)
def upload_image(store: Store, file: Annotated[UploadFile, File()]) -> schemas.ImageOut:
    data = file.file.read(config.MAX_IMAGE_BYTES + 1)
    with _heavy:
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
def delete_image(store: Store, image_id: str) -> None:
    store.remove(image_id)


@router.post("/images/{image_id}/capacity")
def get_capacity(store: Store, image_id: str, options: schemas.CapacityIn) -> schemas.CapacityOut:
    image = store.get(image_id).image
    filename = safe_filename(options.filename) if options.filename else ""
    result = engine.capacity(
        image.width * image.height,
        EmbedSettings(options.channels, options.bits),
        encrypted=options.encrypt,
        filename=filename,
    )
    return schemas.CapacityOut(
        maximum_bytes=min(result.maximum, config.MAX_PAYLOAD_BYTES),
        overhead_bytes=result.overhead,
        total_bytes=result.total,
        limit_bytes=config.MAX_PAYLOAD_BYTES,
    )


def _read_payload(kind: str, text: str | None, file: UploadFile | None) -> Payload:
    if kind == "text":
        if file is not None or not text:
            raise StegomineError("empty_message", "Enter a message to hide.", 422)
        content = text.encode("utf-8", "surrogatepass")
        if len(content) > config.MAX_TEXT_BYTES:
            raise StegomineError(
                "payload_too_large",
                "The message is too long. Hide it as a file instead.",
                413,
                limit_bytes=config.MAX_TEXT_BYTES,
            )
        return Payload(PayloadType.TEXT, content)
    if file is None or text:
        raise StegomineError("missing_file", "Choose a file to hide.", 422)
    content = file.file.read(config.MAX_PAYLOAD_BYTES + 1)
    return Payload(PayloadType.FILE, content, safe_filename(file.filename))


@router.post("/images/{image_id}/embed", status_code=201)
def embed_payload(
    store: Store,
    image_id: str,
    payload_type: Annotated[schemas.PayloadKind, Form()],
    channels: Annotated[str, Form()] = "RGB",
    bits: Annotated[int, Form()] = 1,
    placement: Annotated[schemas.Placement, Form()] = "sequential",
    encrypt: Annotated[bool, Form()] = False,
    password: Annotated[str | None, Form()] = None,
    text: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
) -> schemas.ImageOut:
    # A password that would be ignored could leave the user believing the payload is safe.
    if bool(password) != encrypt:
        raise StegomineError(
            "password_mismatch",
            "Enter a password to encrypt, or turn encryption on to use the password.",
            422,
        )
    source = store.get(image_id)
    settings = EmbedSettings(channels, bits, placement == "scattered")
    payload = _read_payload(payload_type, text, file)
    with _heavy:
        pixels = engine.embed(source.image.rgb, payload, settings, password or None)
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
        payload_type=payload_type,
        payload_bytes=len(payload.content),
        capacity_bytes=min(available.maximum, config.MAX_PAYLOAD_BYTES),
        quality=quality,
    )
    stem = source.filename.rsplit(".", 1)[0]
    return schemas.ImageOut.of(store.add(safe_filename(f"{stem}-stego.png"), result, record))


@router.post("/images/{image_id}/detect")
def detect_payload(store: Store, image_id: str) -> schemas.DetectionOut:
    found = engine.detect(store.get(image_id).image.rgb)
    status = "found" if found.headers else "damaged" if found.damaged else "none"
    return schemas.DetectionOut(
        status=status,
        payloads=[schemas.DetectedOut.of(i, header) for i, header in enumerate(found.headers)],
    )


@router.post("/images/{image_id}/extract")
def extract_payload(store: Store, image_id: str, options: schemas.ExtractIn) -> schemas.ExtractOut:
    item = store.get(image_id)
    with _heavy:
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
