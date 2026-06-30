"""Knowledge base service — business logic over the KB repository."""

from __future__ import annotations

from organizational_rag.domain.models.document import SourceDocument
from organizational_rag.domain.models.metadata import DocumentMetadata
from organizational_rag.repositories.kb_repository import KBRepository


class KnowledgeBaseService:
    """Business logic for knowledge base operations.

    Delegates all data access to KBRepository.
    """

    def __init__(self, repo: KBRepository) -> None:
        self._repo = repo

    def list_documents(self) -> list[DocumentMetadata]:
        """Return metadata for all known documents."""
        return self._repo.list_all_metadata()

    def get_document(self, document_id: str) -> DocumentMetadata | None:
        """Look up metadata for a single document by ID."""
        return self._repo.find_metadata(document_id)

    def load_source_document(self, document_id: str) -> SourceDocument:
        """Load metadata + raw bytes for a document."""
        return self._repo.load_raw_document(document_id)
