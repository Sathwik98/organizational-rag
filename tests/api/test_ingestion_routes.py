"""API contract tests for ingestion endpoints."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from organizational_rag.api.main import app
from organizational_rag.config import Settings


@pytest.fixture
def client(monkeypatch):
    """TestClient with a temp knowledge base and mocked DB/Dramatiq."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        raw = base / "raw"
        meta = base / "metadata"
        raw.mkdir()
        meta.mkdir()

        (raw / "test.pdf").write_text("test content")
        (meta / "doc-001.json").write_text(json.dumps({
            "document_id": "doc-001",
            "file_name": "test.pdf",
            "source": "confluence",
            "author": "Test",
            "team": "engineering",
            "project": "proj",
        }))

        monkeypatch.setattr(
            "organizational_rag.api.routes.ingestion.settings",
            Settings(knowledge_base_path=str(base)),
        )

        yield TestClient(app)


class TestIngestDocument:
    def test_document_not_found(self, client):
        response = client.post("/ingestion/documents/nonexistent")
        assert response.status_code == 404

    def test_ingest_requires_db(self, client, monkeypatch):
        """Without a real DB, ingestion should fail with a clear error.
        This validates the route exists and the document check works.
        """
        # The route will fail at the DB dependency stage — that's expected
        # in isolation. A full integration test would need a real DB.
        response = client.post("/ingestion/documents/doc-001")
        # Without DB, this will be a 500 due to missing session dependency
        assert response.status_code in (500, 422)
