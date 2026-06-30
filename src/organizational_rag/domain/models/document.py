"""Internal pipeline contracts for document representations."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from .metadata import DocumentMetadata


# ---------------------------------------------------------------------------
# Source (raw file + metadata loaded from disk)
# ---------------------------------------------------------------------------


@dataclass
class SourceDocument:
    """A document as loaded from the knowledge base source."""

    document_id: str
    metadata: DocumentMetadata
    raw_bytes: bytes
    file_name: str
    mime_type: str


# ---------------------------------------------------------------------------
# Parsed (post-LiteParse/pdfplumber, structure extracted)
# ---------------------------------------------------------------------------


@dataclass
class ParsedDocument:
    """Output of the parser service — structured text ready for cleaning."""

    document_id: str
    text: str
    tables: list[dict] = field(default_factory=list)
    page_count: int = 0


# ---------------------------------------------------------------------------
# Enriched (post-LLM: type, namespace, summary, entities, relationships)
# ---------------------------------------------------------------------------


@dataclass
class Entity:
    """A graph entity extracted by the enrichment LLM."""

    label: str  # "Person", "Project", "Service", "OKR"
    name: str
    properties: dict = field(default_factory=dict)


@dataclass
class Relationship:
    """A graph relationship extracted by the enrichment LLM."""

    source_label: str
    source_name: str
    relation: str  # e.g. "AUTHORED", "BELONGS_TO", "OWNS", "HAS_PROJECT"
    target_label: str
    target_name: str
    properties: dict = field(default_factory=dict)


@dataclass
class EnrichedDocument:
    """Output of the enrichment service — document ready for graph upsert and chunking."""

    document_id: str
    document_type: str
    namespace: str  # "hr" | "engineering" | "product"
    summary: str
    entities: list[Entity]
    relationships: list[Relationship]
    parsed_text: str  # carry-through from ParsedDocument for chunking
    metadata: DocumentMetadata


# ---------------------------------------------------------------------------
# Chunk (post-chunking, ready for embedding)
# ---------------------------------------------------------------------------


@dataclass
class Chunk:
    """A single chunk ready for embedding and vector store write."""

    chunk_id: str  # unique per chunk (document_id + chunk index)
    document_id: str
    text: str
    chunk_index: int
    is_summary: bool = False
    metadata: dict = field(default_factory=dict)
