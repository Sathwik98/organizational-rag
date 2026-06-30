"""API contract tests for knowledge base endpoints."""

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
            "type": "tech_spec",
        }))

        # Patch the module-level KBRepository settings used in kb routes
        monkeypatch.setattr(
            "organizational_rag.repositories.kb_repository.settings",
            Settings(knowledge_base_path=str(base)),
        )

        yield TestClient(app)


class TestListDocuments:
    def test_returns_documents(self, client):
        response = client.get("/kb/documents")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["document_id"] == "doc-001"


class TestGetDocument:
    def test_found(self, client):
        response = client.get("/kb/documents/doc-001")
        assert response.status_code == 200
        assert response.json()["document_id"] == "doc-001"

    def test_not_found(self, client):
        response = client.get("/kb/documents/nonexistent")
        assert response.status_code == 404
