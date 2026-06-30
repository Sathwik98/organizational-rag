"""Tests for KnowledgeBaseService + KBRepository."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from organizational_rag.config import Settings
from organizational_rag.repositories.kb_repository import KBRepository
from organizational_rag.services.knowledge_base_service import KnowledgeBaseService


@pytest.fixture
def kb_dirs():
    """Create a temporary knowledge base with sample metadata and a raw file."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw"
        meta = Path(tmp) / "metadata"
        raw.mkdir()
        meta.mkdir()
        (raw / "sample.pdf").write_text("dummy pdf content")
        (meta / "doc-001.json").write_text(json.dumps({
            "document_id": "doc-001",
            "file_name": "sample.pdf",
            "source": "confluence",
            "author": "Test Author",
            "team": "engineering",
            "project": "test-proj",
            "type": "tech_spec",
        }))
        yield raw, meta


@pytest.fixture
def service(kb_dirs, monkeypatch):
    """KnowledgeBaseService wired to temp repo."""
    raw_dir, meta_dir = kb_dirs
    monkeypatch.setattr(
        "organizational_rag.repositories.kb_repository.settings",
        Settings(knowledge_base_path=str(raw_dir.parent)),
    )
    repo = KBRepository()
    return KnowledgeBaseService(repo)


class TestListDocuments:
    def test_lists_metadata(self, service):
        docs = service.list_documents()
        assert len(docs) == 1
        assert docs[0].document_id == "doc-001"

    def test_empty_dir(self, kb_dirs, monkeypatch):
        raw_dir, meta_dir = kb_dirs
        (meta_dir / "doc-001.json").unlink()
        monkeypatch.setattr(
            "organizational_rag.repositories.kb_repository.settings",
            Settings(knowledge_base_path=str(raw_dir.parent)),
        )
        repo = KBRepository()
        svc = KnowledgeBaseService(repo)
        assert svc.list_documents() == []


class TestGetDocument:
    def test_found(self, service):
        doc = service.get_document("doc-001")
        assert doc is not None
        assert doc.document_id == "doc-001"

    def test_not_found(self, service):
        assert service.get_document("nonexistent") is None


class TestLoadSourceDocument:
    def test_loads_successfully(self, service):
        source = service.load_source_document("doc-001")
        assert source.document_id == "doc-001"
        assert source.raw_bytes == b"dummy pdf content"
        assert source.mime_type == "application/pdf"

    def test_missing_metadata(self, service):
        with pytest.raises(FileNotFoundError, match="Metadata not found"):
            service.load_source_document("nonexistent")

    def test_missing_raw_file(self, kb_dirs, monkeypatch):
        raw_dir, meta_dir = kb_dirs
        (raw_dir / "sample.pdf").unlink()
        monkeypatch.setattr(
            "organizational_rag.repositories.kb_repository.settings",
            Settings(knowledge_base_path=str(raw_dir.parent)),
        )
        repo = KBRepository()
        svc = KnowledgeBaseService(repo)
        with pytest.raises(FileNotFoundError, match="Raw file not found"):
            svc.load_source_document("doc-001")
