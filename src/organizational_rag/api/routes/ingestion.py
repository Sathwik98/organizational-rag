"""Ingestion endpoints — enqueue document ingestion jobs."""

from __future__ import annotations

import dramatiq
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from organizational_rag.api.schemas.common import ErrorResponse
from organizational_rag.api.schemas.ingestion import IngestionResponse
from organizational_rag.db.session import get_session
from organizational_rag.repositories.job_repository import AsyncJobRepository
from organizational_rag.repositories.kb_repository import KBRepository
from organizational_rag.services.job_service import JobService
from organizational_rag.services.knowledge_base_service import KnowledgeBaseService

router = APIRouter(prefix="/ingestion", tags=["ingestion"])

_kb_repo = KBRepository()
_kb_svc = KnowledgeBaseService(_kb_repo)


@router.post(
    "/documents/{document_id}",
    response_model=IngestionResponse,
    status_code=202,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
async def ingest_document(
    document_id: str,
    session: AsyncSession = Depends(get_session),
) -> IngestionResponse:
    """Enqueue an ingestion job for a document."""
    doc = _kb_svc.get_document(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")

    job_repo = AsyncJobRepository(session)
    job_svc = JobService(job_repo)

    # Resume a failed job (picks up from last incomplete stage via checkpoints)
    failed_job = await job_svc.get_failed_job(document_id)
    if failed_job:
        job = failed_job
        await job_svc.reset_job_for_retry(job.id)
    else:
        try:
            job = await job_svc.create_job(document_id, force_reindex=False)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    from organizational_rag.workers.actors import ingest_document as ingest_actor
    ingest_actor.send(job.id, document_id, force_reindex=False)

    return IngestionResponse(
        job_id=job.id,
        document_id=document_id,
        status="queued",
        message=f"Ingestion job enqueued for document '{document_id}'",
    )


@router.post(
    "/documents/{document_id}/reindex",
    response_model=IngestionResponse,
    status_code=202,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
    },
)
async def reindex_document(
    document_id: str,
    session: AsyncSession = Depends(get_session),
) -> IngestionResponse:
    """Enqueue a reindex job for a document."""
    doc = _kb_svc.get_document(document_id)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Document not found: {document_id}")

    job_repo = AsyncJobRepository(session)
    job_svc = JobService(job_repo)
    try:
        job = await job_svc.create_job(document_id, force_reindex=True)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))

    from organizational_rag.workers.actors import ingest_document as ingest_actor
    ingest_actor.send(job.id, document_id, force_reindex=True)

    return IngestionResponse(
        job_id=job.id,
        document_id=document_id,
        status="queued",
        message=f"Reindex job enqueued for document '{document_id}'",
    )
