"""Vector repository — delegates to VectorStoreProvider for data access.

Provider handles embedding server-side (Pinecone integrated inference).
"""

from __future__ import annotations

from organizational_rag.domain.models.document import Chunk
from organizational_rag.providers.vector_store.base import VectorStoreProvider


class VectorRepository:
    """Data access for vector store operations. Delegates to the configured provider."""

    def __init__(self, provider: VectorStoreProvider) -> None:
        self._provider = provider

    async def upsert(self, chunks: list[Chunk]) -> None:
        """Store chunks — embedding handled server-side by provider."""
        await self._provider.upsert_chunks(chunks)

    async def delete_by_document_id(self, document_id: str) -> None:
        await self._provider.delete_by_document_id(document_id)

    async def swap_document(self, temp_document_id: str, final_document_id: str) -> None:
        await self._provider.swap_document(temp_document_id, final_document_id)
