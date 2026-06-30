"""Job status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from organizational_rag.api.schemas.common import ErrorResponse
from organizational_rag.api.schemas.jobs import JobListResponse, JobResponse
from organizational_rag.db.session import get_session
from organizational_rag.repositories.job_repository import AsyncJobRepository
from organizational_rag.services.job_service import JobService

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get(
    "/{job_id}",
    response_model=JobResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_job(
    job_id: str,
    session: AsyncSession = Depends(get_session),
) -> JobResponse:
    """Get status of a single job."""
    job_repo = AsyncJobRepository(session)
    job_svc = JobService(job_repo)
    job = await job_svc.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return JobResponse.model_validate(job)


@router.get("", response_model=JobListResponse)
async def list_jobs(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
) -> JobListResponse:
    """List recent jobs, newest first."""
    job_repo = AsyncJobRepository(session)
    job_svc = JobService(job_repo)
    jobs = await job_svc.list_jobs(limit=limit, offset=offset)
    return JobListResponse(
        jobs=[JobResponse.model_validate(j) for j in jobs],
        total=len(jobs),
        limit=limit,
        offset=offset,
    )
