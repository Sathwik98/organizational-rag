"""Knowledge base endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from organizational_rag.api.schemas.common import ErrorResponse
from organizational_rag.api.schemas.kb import DocumentDetail, DocumentSummary
from organizational_rag.repositories.kb_repository import KBRepository
from organizational_rag.services.knowledge_base_service import KnowledgeBaseService

router = APIRouter(prefix="/kb", tags=["knowledge-base"])

# Application-level singletons — repos + services
_kb_repo = KBRepository()
_kb_svc = KnowledgeBaseService(_kb_repo)


@router.get(
    "/documents",
    response_model=list[DocumentSummary],
    responses={500: {"model": ErrorResponse}},
)
async def list_documents() -> list[DocumentSummary]:
    """Return all known documents in the local knowledge base."""
    try:
        docs = _kb_svc.list_documents()
        return [
            DocumentSummary(
                document_id=d.document_id,
                file_name=d.file_name,
                source=d.source,
                author=d.author,
                team=d.team,
                project=d.project,
                type=d.type,
                namespace=d.namespace,
                created_at=d.created_at,
                updated_at=d.updated_at,
            )
            for d in docs
        ]
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get(
    "/documents/{document_id}",
    response_model=DocumentDetail,
    responses={404: {"model": ErrorResponse}},
)
async def get_document(document_id: str) -> DocumentDetail:
    """Return metadata for a single document."""
    doc = _kb_svc.get_document(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")

    return DocumentDetail(
        document_id=doc.document_id,
        file_name=doc.file_name,
        source=doc.source,
        author=doc.author,
        team=doc.team,
        project=doc.project,
        type=doc.type,
        namespace=doc.namespace,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        author_email=doc.author_email,
        manager=doc.manager,
    )
