"""Job model for tracking ingestion job lifecycle (MySQL)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal, Optional

from sqlalchemy import String, Text, Boolean, Index, Computed, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base

JobStatus = Literal["queued", "processing", "completed", "failed"]
JobStage = Literal[
    "fetching", "parsing", "cleaning", "enriching",
    "graph_upsert", "chunking", "embedding", "vector_store_write", "completed",
]


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    document_id: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    status: Mapped[JobStatus] = mapped_column(String(20), nullable=False, default="queued")
    stage: Mapped[Optional[JobStage]] = mapped_column(String(30), nullable=True)
    force_reindex: Mapped[bool] = mapped_column(Boolean, default=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(default=0)

    # Generated column (MySQL VIRTUAL): NULL unless status is active.
    # Enforced by unique index — only one active job per document_id.
    active_document_id: Mapped[Optional[str]] = mapped_column(
        String(255), Computed("CASE WHEN status IN ('queued', 'processing') THEN document_id END", persisted=False), nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    started_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    __table_args__ = (
        Index("ix_jobs_active_document_id", "active_document_id", unique=True),
    )
