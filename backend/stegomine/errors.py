"""Errors that are safe to show to a user."""

from __future__ import annotations

from typing import Any


class StegomineError(Exception):
    """A failure with a stable code. Messages must never contain secrets or payload data."""

    def __init__(self, code: str, message: str, status: int = 400, **details: Any) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = details
