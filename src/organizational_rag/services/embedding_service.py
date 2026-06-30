"""Embedding service — generates embeddings for chunks via OpenAI.

Pipeline step 8: embed chunks after chunking.
"""

from __future__ import annotations

import asyncio

from openai import AsyncOpenAI

from organizational_rag.config import settings
from organizational_rag.domain.models.document import Chunk


class EmbeddingService:
    """Generate embeddings for document chunks."""

    BATCH_SIZE = 50  # OpenAI supports up to 2048 inputs per request

    def __init__(self) -> None:
        self._client = AsyncOpenAI(
            api_key=settings.embedding_api_key,
            base_url=settings.embedding_base_url,
        )
        self._model = settings.embedding_model

    async def embed_chunks(self, chunks: list[Chunk]) -> list[list[float]]:
        """Generate embeddings for a list of chunks, batched."""
        if not chunks:
            return []

        embeddings: list[list[float]] = []

        for i in range(0, len(chunks), self.BATCH_SIZE):
            batch = chunks[i:i + self.BATCH_SIZE]
            texts = [chunk.text for chunk in batch]
            batch_embeddings = await self._embed_batch(texts)
            embeddings.extend(batch_embeddings)

        return embeddings

    async def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        response = await self._client.embeddings.create(
            model=self._model,
            input=texts,
        )
        return [item.embedding for item in response.data]
