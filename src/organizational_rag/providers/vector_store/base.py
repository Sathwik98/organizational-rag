"""Abstract base class for vector store providers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from organizational_rag.domain.models.document import Chunk


class VectorStoreProvider(ABC):
    """Strategy interface for vector store operations (Pinecone, Qdrant, etc.).

    Embeddings are handled server-side (Pinecone integrated inference) —
    providers receive chunks with raw text, not pre-computed vectors.
    """

    @abstractmethod
    async def upsert_chunks(self, chunks: list[Chunk]) -> None:
        """Store chunks. Provider handles embedding server-side."""
        ...

    @abstractmethod
    async def delete_by_document_id(self, document_id: str) -> None:
        """Delete all chunks belonging to a document."""
        ...

    @abstractmethod
    async def swap_document(self, temp_document_id: str, final_document_id: str) -> None:
        """Atomically swap: delete final_document_id data, promote temp data."""
        ...
