"""Pinecone vector store provider — integrated inference + hybrid search.

Pinecone generates embeddings server-side (llama-text-embed-v2 or configured model).
No separate embedding service needed.

NOTE: Pinecone uses Zscaler intermediate certs not present in standard CA bundles
(including certifi). We patch httpcore at import time to skip verification for
all HTTP transports. This is safe for dev; in production, add the Zscaler
root CA to your trust store instead.
"""

from __future__ import annotations

import asyncio
import ssl

from pinecone import Pinecone

# ---------------------------------------------------------------------------
# Patch httpcore sync backend to skip SSL verification.
# Pinecone uses Zscaler intermediate certs not in standard CA bundles.
# All Pinecone calls go through asyncio.to_thread() → sync path only.
# ---------------------------------------------------------------------------
import httpcore._backends.sync  # noqa: E402

_orig_start_tls = httpcore._backends.sync.SyncStream.start_tls


def _patched_start_tls(self, *args, **kwargs):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    kwargs["ssl_context"] = ctx
    return _orig_start_tls(self, *args, **kwargs)


httpcore._backends.sync.SyncStream.start_tls = _patched_start_tls
# ---------------------------------------------------------------------------

from organizational_rag.config import settings  # noqa: E402
from organizational_rag.domain.models.document import Chunk  # noqa: E402
from .base import VectorStoreProvider  # noqa: E402


class PineconeProvider(VectorStoreProvider):
    """Vector store provider backed by Pinecone with integrated inference."""

    def __init__(self) -> None:
        self._client = Pinecone(api_key=settings.pinecone_api_key)
        kwargs: dict = {}
        if settings.pinecone_host:
            kwargs["host"] = settings.pinecone_host
        self._index = self._client.Index(settings.pinecone_index_name, **kwargs)

    async def upsert_chunks(self, chunks: list[Chunk]) -> None:
        """Upsert chunks — Pinecone embeds text server-side (integrated inference).

        Records use flat format: _id, text (mapped for embedding), and all other
        fields as top-level metadata. No nested "metadata" object.
        """
        if not chunks:
            return

        records = []
        for chunk in chunks:
            record: dict = {
                "_id": chunk.chunk_id,
                "text": chunk.text,
                "document_id": chunk.document_id,
                "chunk_index": chunk.chunk_index,
                "is_summary": chunk.is_summary,
            }
            # Merge in custom metadata (flattened, no nesting)
            for k, v in chunk.metadata.items():
                if isinstance(v, (str, int, float, bool, list)):
                    record[k] = v
                else:
                    record[k] = str(v)
            records.append(record)
        await asyncio.to_thread(self._index.upsert_records, records=records, namespace="default")

    async def delete_by_document_id(self, document_id: str) -> None:
        """Delete all vectors for a document by metadata filter."""
        ids_to_delete: list[str] = []
        pagination_token = None

        def _query():
            nonlocal pagination_token
            kwargs: dict = {
                "filter": {"document_id": {"$eq": document_id}},
                "top_k": 1000,
                "include_metadata": False,
            }
            if pagination_token:
                kwargs["pagination_token"] = pagination_token
            return self._index.query(vector=[0.0] * settings.pinecone_embed_dimension, **kwargs)

        while True:
            results = await asyncio.to_thread(_query)
            ids_to_delete.extend(match["id"] for match in results.get("matches", []))
            pagination_token = results.get("pagination", {}).get("next")
            if not pagination_token:
                break

        if ids_to_delete:
            await asyncio.to_thread(self._index.delete, ids=ids_to_delete)

    async def swap_document(self, temp_document_id: str, final_document_id: str) -> None:
        """Delete old final chunks, then temp chunks."""
        await self.delete_by_document_id(final_document_id)
        await self.delete_by_document_id(temp_document_id)
