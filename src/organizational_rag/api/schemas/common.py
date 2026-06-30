"""Shared API schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Standard error body."""
    detail: str
    error_code: str | None = None
