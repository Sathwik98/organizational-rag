"""Metadata model loaded from knowledge_base/metadata/*.json."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DocumentMetadata(BaseModel):
    """Metadata envelope for a document in the local knowledge base.

    Loaded from JSON files under knowledge_base/metadata/.
    Fields mirror Google Drive / Notion API responses.
    """

    document_id: str
    file_name: str
    title: Optional[str] = None
    source: str
    author: str
    author_email: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    # Optional enrichment hints — set via admin or manual override
    team: Optional[str] = None
    project: Optional[str] = None
    type: Optional[str] = None
    namespace: Optional[str] = None
    manager: Optional[str] = None
