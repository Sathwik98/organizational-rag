"""Ingestion API schemas."""

from __future__ import annotations

from pydantic import BaseModel


class IngestionResponse(BaseModel):
    """Returned after enqueuing an ingestion job."""
    job_id: str
    document_id: str
    status: str  # "queued"
    message: str
