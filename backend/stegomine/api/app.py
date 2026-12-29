"""Application factory."""

from __future__ import annotations

import asyncio
import mimetypes
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartParser

from .. import __version__, config
from ..errors import StegomineError
from . import experiments, routes
from .security import LocalOnlyMiddleware
from .store import ExperimentStore, ImageStore

FRONTEND_BUILD = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def _error(status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "details": details or {}}}
    return JSONResponse(body, status_code=status)


async def _known_error(_: Request, error: StegomineError) -> JSONResponse:
    return _error(error.status, error.code, error.message, error.details)


async def _invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
    # The framework's default response repeats submitted values, including passwords.
    fields = [
        {"field": ".".join(str(part) for part in item["loc"][1:]), "problem": item["type"]}
        for item in error.errors()
    ]
    return _error(422, "invalid_request", "The request is not valid.", {"fields": fields})


async def _http_error(_: Request, error: HTTPException) -> JSONResponse:
    if error.detail and "exceeded maximum size" in str(error.detail):
        return _error(413, "payload_too_large", "The message is too long. Hide it as a file.")
    codes = {404: "not_found", 405: "method_not_allowed", 413: "request_too_large"}
    code = codes.get(error.status_code, "invalid_request")
    return _error(error.status_code, code, "The request could not be handled.")


# Windows can map these to the wrong type in its registry, and browsers then refuse them.
ASSET_TYPES = {
    ".js": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".woff2": "font/woff2",
}


@asynccontextmanager
async def _cleanup(app: FastAPI) -> AsyncIterator[None]:
    """Remove expired images even when nobody is using the application."""

    async def sweep() -> None:
        while True:
            await asyncio.sleep(config.CLEANUP_SECONDS)
            app.state.store.drop_expired()
            app.state.experiments.drop_expired()

    task = asyncio.create_task(sweep())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


def create_app(frontend: Path = FRONTEND_BUILD) -> FastAPI:
    # Keep uploads in memory: by default, parts above 1 MB are written to temporary files.
    MultiPartParser.spool_max_size = config.MAX_REQUEST_BYTES + 1

    for extension, media_type in ASSET_TYPES.items():
        mimetypes.add_type(media_type, extension)

    app = FastAPI(
        title="STEGOMINE", version=__version__, docs_url=None, redoc_url=None, lifespan=_cleanup
    )
    app.state.store = ImageStore()
    app.state.experiments = ExperimentStore()
    app.add_exception_handler(StegomineError, _known_error)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(HTTPException, _http_error)
    app.include_router(routes.router)
    app.include_router(experiments.router)
    if frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    app.add_middleware(LocalOnlyMiddleware)
    return app
