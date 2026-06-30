"""Factory for vector store providers."""

from __future__ import annotations

from organizational_rag.config import settings
from .base import VectorStoreProvider
from .pinecone import PineconeProvider


def create_vector_store_provider() -> VectorStoreProvider:
    """Return the configured vector store provider strategy."""
    # Currently only Pinecone; extend when Qdrant is added.
    return PineconeProvider()
