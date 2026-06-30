"""Knowledge base repository — filesystem I/O for local KB.

Pure data access: reads metadata JSON and raw files from disk.
No business logic.
"""

from __future__ import annotations

import json
from pathlib import Path

from organizational_rag.config import settings
from organizational_rag.domain.models.document import SourceDocument
from organizational_rag.domain.models.metadata import DocumentMetadata


class KBRepository:
    """Read-only access to knowledge_base/raw/ and knowledge_base/metadata/."""

    def __init__(self) -> None:
        self._raw_dir = settings.raw_dir
        self._metadata_dir = settings.metadata_dir

    # ---- metadata ----------------------------------------------------------

    def list_all_metadata(self) -> list[DocumentMetadata]:
        """Scan metadata/ for all JSON metadata files."""
        documents: list[DocumentMetadata] = []
        if not self._metadata_dir.exists():
            return documents

        for meta_path in sorted(self._metadata_dir.glob("*.json")):
            try:
                documents.append(self._load_metadata(meta_path))
            except Exception:
                continue  # skip malformed files
        return documents

    def find_metadata(self, document_id: str) -> DocumentMetadata | None:
        """Look up metadata for a single document by ID."""
        meta_path = self._metadata_dir / f"{document_id}.json"
        if not meta_path.exists():
            return None
        return self._load_metadata(meta_path)

    # ---- raw file ----------------------------------------------------------

    def load_raw_document(self, document_id: str) -> SourceDocument:
        """Load metadata + raw bytes for a document.

        Raises FileNotFoundError if metadata or raw file is missing.
        """
        meta_path = self._metadata_dir / f"{document_id}.json"
        if not meta_path.exists():
            raise FileNotFoundError(f"Metadata not found for document_id={document_id}")

        metadata = self._load_metadata(meta_path)
        raw_path = self._raw_dir / metadata.file_name
        if not raw_path.exists():
            raise FileNotFoundError(
                f"Raw file not found: {raw_path} (referenced by document_id={document_id})"
            )

        mime_type = _guess_mime_type(raw_path)
        return SourceDocument(
            document_id=document_id,
            metadata=metadata,
            raw_bytes=raw_path.read_bytes(),
            file_name=metadata.file_name,
            mime_type=mime_type,
        )

    # ---- write-back --------------------------------------------------------

    def write_enrichment_metadata(self, document_id: str, namespace: str, document_type: str) -> None:
        """Persist enrichment-derived namespace and type back to the metadata JSON file."""
        meta_path = self._metadata_dir / f"{document_id}.json"
        if not meta_path.exists():
            return
        data = json.loads(meta_path.read_text())
        data["namespace"] = namespace
        data["type"] = document_type
        meta_path.write_text(json.dumps(data, indent=2, default=str))

    # ---- helpers -----------------------------------------------------------

    @staticmethod
    def _load_metadata(path: Path) -> DocumentMetadata:
        data = json.loads(path.read_text())
        return DocumentMetadata(**data)


def _guess_mime_type(path: Path) -> str:
    suffix = path.suffix.lower()
    mapping = {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".doc": "application/msword",
        ".txt": "text/plain",
        ".md": "text/markdown",
    }
    return mapping.get(suffix, "application/octet-stream")
