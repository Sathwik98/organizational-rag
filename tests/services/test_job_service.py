"""Tests for JobService + JobRepository."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from organizational_rag.db.models.base import Base
from organizational_rag.repositories.job_repository import JobRepository
from organizational_rag.services.job_service import JobService


@pytest.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite://", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as s:
        yield s

    await engine.dispose()


def svc(session) -> JobService:
    return JobService(JobRepository(session))


@pytest.mark.asyncio
class TestJobService:
    async def test_create_job(self, session):
        job = await svc(session).create_job("doc-001")
        assert job.id is not None
        assert job.status == "queued"

    async def test_duplicate_rejected(self, session):
        s = svc(session)
        await s.create_job("doc-001")
        with pytest.raises(ValueError, match="active job"):
            await s.create_job("doc-001")

    async def test_start_and_complete(self, session):
        s = svc(session)
        job = await s.create_job("doc-001")
        await s.start_job(job.id, "fetching")
        await s.complete_job(job.id)
        completed = await s.get_job(job.id)
        assert completed.status == "completed"

    async def test_fail_job(self, session):
        s = svc(session)
        job = await s.create_job("doc-002")
        await s.start_job(job.id, "parsing")
        await s.fail_job(job.id, "Parse error")
        failed = await s.get_job(job.id)
        assert failed.status == "failed"
        assert "Parse error" in (failed.error_message or "")

    async def test_increment_retry(self, session):
        s = svc(session)
        job = await s.create_job("doc-003")
        await s.increment_retry(job.id)
        updated = await s.get_job(job.id)
        assert updated.retry_count == 1
        assert updated.status == "queued"

    async def test_list_jobs(self, session):
        s = svc(session)
        await s.create_job("doc-a")
        await s.create_job("doc-b")
        jobs = await s.list_jobs()
        assert len(jobs) == 2
