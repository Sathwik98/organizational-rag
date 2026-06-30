"""Vector store service — writes chunks directly (Pinecone embeds server-side).

No separate embedding step. Chunk text is embedded by Pinecone's integrated
inference model (llama-text-embed-v2 or configured alternative).
"""

from __future__ import annotations

from organizational_rag.domain.models.document import Chunk
from organizational_rag.repositories.vector_repository import VectorRepository


class VectorStoreService:
    """Business logic for vector store operations."""

    def __init__(self, repo: VectorRepository) -> None:
        self._repo = repo

    async def upsert_document_chunks(self, chunks: list[Chunk]) -> None:
        """Write chunks. Pinecone generates embeddings + sparse vectors server-side."""
        if not chunks:
            return
        await self._repo.upsert(chunks)

    async def delete_by_document_id(self, document_id: str) -> None:
        await self._repo.delete_by_document_id(document_id)

    async def swap_document(self, temp_document_id: str, final_document_id: str) -> None:
        await self._repo.swap_document(temp_document_id, final_document_id)
