"""Request checks that run before any route."""

from __future__ import annotations

import json
import logging
import traceback
from urllib.parse import urlsplit

from .. import config

logger = logging.getLogger("stegomine")

LOOPBACK_NAMES = {"127.0.0.1", "localhost", "::1"}

RESPONSE_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"no-referrer"),
    (b"cross-origin-resource-policy", b"same-origin"),
    (b"cross-origin-opener-policy", b"same-origin"),
    (
        b"content-security-policy",
        b"default-src 'self'; img-src 'self' blob: data:; style-src 'self'; "
        b"object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    ),
]


class _BodyTooLarge(Exception):
    pass


class LocalOnlyMiddleware:
    """Accept only loopback hosts and same-origin writes, and cap the request size.

    Unexpected errors also end here, so that no exception message reaches the logs.

    The host check stops DNS rebinding. The origin check stops other websites from
    using the local service through the user's browser.
    """

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {name: value.decode("latin-1") for name, value in scope["headers"]}
        host = headers.get(b"host", "")
        origin = headers.get(b"origin")
        started = False

        async def guarded_send(message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                message = {**message, "headers": [*message["headers"], *RESPONSE_HEADERS]}
                # Without this, the browser could keep private images in its disk cache.
                if scope["path"].startswith("/api/"):
                    message["headers"].append((b"cache-control", b"no-store"))
            await send(message)

        if not _is_loopback(host):
            await _refuse(guarded_send, 403, "host_not_allowed", "Open STEGOMINE on localhost.")
            return
        same_origin = origin is None or origin == f"{scope['scheme']}://{host}"
        if scope["method"] not in ("GET", "HEAD", "OPTIONS") and not same_origin:
            await _refuse(
                guarded_send, 403, "origin_not_allowed", "Requests from other sites are refused."
            )
            return

        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > config.MAX_REQUEST_BYTES:
                raise _BodyTooLarge
            return message

        declared = headers.get(b"content-length", "0")
        try:
            if not declared.isdigit() or int(declared) > config.MAX_REQUEST_BYTES:
                raise _BodyTooLarge
            await self.app(scope, limited_receive, guarded_send)
        except _BodyTooLarge:
            if started:
                raise
            await _refuse(guarded_send, 413, "request_too_large", "The upload is too large.")
        except Exception as error:
            # Exception messages can contain user input, so only the type and place are logged.
            place = traceback.extract_tb(error.__traceback__)[-1]
            logger.error("%s at %s:%s", type(error).__name__, place.filename, place.lineno)
            if not started:
                await _refuse(
                    guarded_send, 500, "internal_error", "The operation was not completed."
                )


def _is_loopback(host: str) -> bool:
    try:
        return urlsplit(f"//{host}").hostname in LOOPBACK_NAMES
    except ValueError:
        return False


async def _refuse(send, status: int, code: str, message: str) -> None:
    body = json.dumps({"error": {"code": code, "message": message, "details": {}}}).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", b"%d" % len(body))]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})
