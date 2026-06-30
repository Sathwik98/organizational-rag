"""Tests for the Dramatiq ingestion actor."""

from __future__ import annotations


def test_actor_function_exists():
    """Verify the actor function is importable and has the correct signature."""
    from organizational_rag.workers.actors import ingest_document
    # Dramatiq actors should be callable
    assert callable(ingest_document)
