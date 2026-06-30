"""Knowledge base API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class DocumentSummary(BaseModel):
    """Lightweight document listing."""
    document_id: str
    file_name: str
    source: str
    author: Optional[str] = None
    team: Optional[str] = None
    project: Optional[str] = None
    type: Optional[str] = None
    namespace: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class DocumentDetail(DocumentSummary):
    """Full document metadata."""
    author_email: Optional[str] = None
    manager: Optional[str] = None
