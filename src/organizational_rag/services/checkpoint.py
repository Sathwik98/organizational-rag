"""Save & load intermediate pipeline outputs for inspection and resume."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from organizational_rag.domain.models.document import CleanedDocument, Chunk
    from organizational_rag.domain.models.enrichment import EnrichmentResult

CHECKPOINT_DIR = Path(os.environ.get("CHECKPOINT_DIR", "checkpoints"))


def _ensure_dir(document_id: str) -> Path:
    d = CHECKPOINT_DIR / document_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_raw(document_id: str, file_name: str, raw_bytes: bytes) -> None:
    d = _ensure_dir(document_id)
    (d / file_name).write_bytes(raw_bytes)


def save_parsed(document_id: str, text: str, tables: list) -> None:
    d = _ensure_dir(document_id)
    (d / "parsed.txt").write_text(text)
    (d / "parsed_tables.json").write_text(json.dumps(tables, indent=2, default=str))


def save_cleaned(document_id: str, text: str) -> None:
    d = _ensure_dir(document_id)
    (d / "cleaned.txt").write_text(text)


def save_enrichment(document_id: str, result: object) -> None:
    d = _ensure_dir(document_id)
    if hasattr(result, "model_dump"):
        data = result.model_dump(mode="json")
    elif hasattr(result, "dict"):
        data = result.dict()
    else:
        data = str(result)
    (d / "enrichment.json").write_text(json.dumps(data, indent=2, default=str))


def save_chunks(document_id: str, chunks: list) -> None:
    d = _ensure_dir(document_id)
    data = [
        {
            "chunk_id": c.chunk_id,
            "document_id": c.document_id,
            "chunk_index": c.chunk_index,
            "text": c.text,
            "is_summary": c.is_summary,
            "metadata": c.metadata,
        }
        for c in chunks
    ]
    (d / "chunks.json").write_text(json.dumps(data, indent=2, default=str))


# -----------------------------------------------------------------------
# Loaders — used for pipeline resume after failure
# -----------------------------------------------------------------------

def load_parsed(document_id: str) -> Any | None:
    """Reconstruct ParsedDocument from checkpoint."""
    from organizational_rag.domain.models.document import ParsedDocument
    txt_path = CHECKPOINT_DIR / document_id / "parsed.txt"
    tbl_path = CHECKPOINT_DIR / document_id / "parsed_tables.json"
    if not txt_path.exists():
        return None
    text = txt_path.read_text()
    tables: list = []
    if tbl_path.exists() and tbl_path.stat().st_size > 2:
        tables = json.loads(tbl_path.read_text())
    return ParsedDocument(document_id=document_id, text=text, tables=tables)


def load_cleaned(document_id: str) -> Any | None:
    """Reconstruct parsed-like doc from cleaned text checkpoint."""
    from organizational_rag.domain.models.document import ParsedDocument
    path = CHECKPOINT_DIR / document_id / "cleaned.txt"
    if not path.exists():
        return None
    return ParsedDocument(document_id=document_id, text=path.read_text(), tables=[])


def load_enrichment(document_id: str) -> Any | None:
    """Reconstruct EnrichedDocument from checkpoint."""
    from datetime import datetime, timezone
    from organizational_rag.domain.models.document import EnrichedDocument, Entity, Relationship
    from organizational_rag.domain.models.metadata import DocumentMetadata

    path = CHECKPOINT_DIR / document_id / "enrichment.json"
    if not path.exists():
        return None
    raw = json.loads(path.read_text())
    if not isinstance(raw, dict):
        return None  # corrupted/stale checkpoint

    entities = [Entity(**e) for e in raw.get("entities", [])]
    relationships = [Relationship(**r) for r in raw.get("relationships", [])]
    meta_raw = raw.get("metadata", {})
    for date_field in ("created_at", "updated_at"):
        if date_field in meta_raw and isinstance(meta_raw[date_field], str):
            meta_raw[date_field] = datetime.fromisoformat(meta_raw[date_field])
    metadata = DocumentMetadata(**meta_raw)

    return EnrichedDocument(
        document_id=raw["document_id"],
        document_type=raw["document_type"],
        namespace=raw["namespace"],
        summary=raw["summary"],
        entities=entities,
        relationships=relationships,
        parsed_text=raw["parsed_text"],
        metadata=metadata,
    )


def load_chunks(document_id: str) -> list | None:
    """Reconstruct chunks from checkpoint."""
    from organizational_rag.domain.models.document import Chunk
    path = CHECKPOINT_DIR / document_id / "chunks.json"
    if not path.exists():
        return None
    raw = json.loads(path.read_text())
    return [Chunk(**c) for c in raw]
