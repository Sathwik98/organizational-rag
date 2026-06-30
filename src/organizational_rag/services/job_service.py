"""Job service — business logic over the JobRepository."""

from __future__ import annotations

from datetime import datetime, timezone

from organizational_rag.db.models.job import Job, JobStage
from organizational_rag.repositories.job_repository import JobRepository


class JobService:
    """Business logic for ingestion job lifecycle.

    Delegates all data access to JobRepository.
    """

    def __init__(self, repo: JobRepository) -> None:
        self._repo = repo

    # ---- create ------------------------------------------------------------

    async def create_job(self, document_id: str, *, force_reindex: bool = False) -> Job:
        """Create a new job. Raises ValueError if an active job exists for the document."""
        existing = await self._repo.find_active_by_document(document_id)
        if existing:
            raise ValueError(
                f"Document '{document_id}' already has an active job: {existing.id}"
            )

        job = Job(
            document_id=document_id,
            status="queued",
            force_reindex=force_reindex,
            retry_count=0,
        )
        return await self._repo.create(job)

    # ---- lifecycle ---------------------------------------------------------

    async def start_job(self, job_id: str, stage: JobStage) -> Job | None:
        return await self._repo.update_job(
            job_id,
            status="processing",
            stage=stage,
            started_at=datetime.now(timezone.utc),
        )

    async def update_stage(self, job_id: str, stage: JobStage) -> Job | None:
        return await self._repo.update_job(job_id, stage=stage)

    async def complete_job(self, job_id: str) -> Job | None:
        return await self._repo.update_job(
            job_id,
            status="completed",
            stage="completed",
            finished_at=datetime.now(timezone.utc),
        )

    async def fail_job(self, job_id: str, error_message: str) -> Job | None:
        return await self._repo.update_job(
            job_id,
            status="failed",
            error_message=error_message,
            finished_at=datetime.now(timezone.utc),
        )

    async def increment_retry(self, job_id: str) -> Job | None:
        job = await self._repo.find_by_id(job_id)
        if job is None:
            return None
        return await self._repo.update_job(
            job_id,
            retry_count=job.retry_count + 1,
            status="queued",
            stage=None,
        )

    # ---- queries -----------------------------------------------------------

    async def get_job(self, job_id: str) -> Job | None:
        return await self._repo.find_by_id(job_id)

    async def list_jobs(self, *, limit: int = 50, offset: int = 0) -> list[Job]:
        return await self._repo.list_all(limit=limit, offset=offset)

    async def list_jobs_by_document(self, document_id: str, *, limit: int = 20) -> list[Job]:
        return await self._repo.list_by_document(document_id, limit=limit)

    async def get_failed_job(self, document_id: str) -> Job | None:
        """Return the most recent failed job for a document, or None."""
        return await self._repo.find_latest_failed_by_document(document_id)

    async def reset_job_for_retry(self, job_id: str) -> Job | None:
        """Mark a failed job as queued (keeps its stage so pipeline resumes from it)."""
        job = await self._repo.find_by_id(job_id)
        if job is None:
            return None
        return await self._repo.update_job(
            job_id,
            status="queued",
            error_message=None,
            retry_count=job.retry_count + 1,
            finished_at=None,
        )
