"""Job repository — SQLAlchemy CRUD for the jobs table.

For workers: sync session factory in thread pool (avoids asyncmy greenlet issues).
For FastAPI: AsyncJobRepository uses AsyncSession directly.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from functools import partial
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import sessionmaker, Session

from organizational_rag.db.models.job import Job
from organizational_rag.db.session import sync_session_factory


# ---- Worker repository (sync, thread-pool) ---------------------------------

class JobRepository:
    """Data access for ingestion jobs. Thread-safe via per-call sessions."""

    def __init__(self) -> None:
        self._factory: sessionmaker[Session] = sync_session_factory

    async def create(self, job: Job) -> Job:
        return await _exec(self._factory, _create, job)

    async def find_by_id(self, job_id: str) -> Job | None:
        return await _exec(self._factory, _find_by_id, job_id)

    async def find_active_by_document(self, document_id: str) -> Job | None:
        return await _exec(self._factory, _find_active_by_document, document_id)

    async def list_all(self, *, limit: int = 50, offset: int = 0) -> list[Job]:
        return await _exec(self._factory, _list_all, limit=limit, offset=offset)

    async def list_by_document(self, document_id: str, *, limit: int = 20) -> list[Job]:
        return await _exec(self._factory, _list_by_document, document_id, limit=limit)

    async def find_latest_failed_by_document(self, document_id: str) -> Job | None:
        return await _exec(self._factory, _find_latest_failed_by_document, document_id)

    async def update_job(self, job_id: str, **fields: Any) -> Job | None:
        """Update specific fields on a job row, then return refreshed Job."""
        return await _exec(self._factory, _update_job, job_id, fields)


# ---- Sync helpers ----------------------------------------------------------

def _with_session(factory, fn, *args, **kwargs):
    with factory() as session:
        return fn(session, *args, **kwargs)


def _create(session: Session, job: Job) -> Job:
    session.add(job)
    session.commit()
    session.refresh(job)
    return job


def _find_by_id(session: Session, job_id: str) -> Job | None:
    return session.execute(select(Job).where(Job.id == job_id)).scalar_one_or_none()


def _find_active_by_document(session: Session, document_id: str) -> Job | None:
    return session.execute(
        select(Job).where(Job.document_id == document_id, Job.status.in_(["queued", "processing"]))
    ).scalar_one_or_none()


def _list_all(session: Session, *, limit: int, offset: int) -> list[Job]:
    return list(session.execute(
        select(Job).order_by(Job.created_at.desc()).offset(offset).limit(limit)
    ).scalars().all())


def _list_by_document(session: Session, document_id: str, limit: int) -> list[Job]:
    return list(session.execute(
        select(Job).where(Job.document_id == document_id).order_by(Job.created_at.desc()).limit(limit)
    ).scalars().all())


def _find_latest_failed_by_document(session: Session, document_id: str) -> Job | None:
    return session.execute(
        select(Job)
        .where(Job.document_id == document_id, Job.status == "failed")
        .order_by(Job.finished_at.desc()).limit(1)
    ).scalar_one_or_none()


def _update_job(session: Session, job_id: str, fields: dict) -> Job | None:
    """Update specific fields using SQL UPDATE, then reload the row."""
    stmt = update(Job).where(Job.id == job_id).values(**fields)
    session.execute(stmt)
    session.commit()
    result = session.execute(select(Job).where(Job.id == job_id))
    return result.scalar_one_or_none()


async def _exec(factory: sessionmaker[Session], fn, *args, **kwargs) -> Any:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, partial(_with_session, factory, fn, *args, **kwargs))


# ---- Async version for FastAPI dependency injection ------------------------

class AsyncJobRepository:
    """Async job repository for FastAPI routes (uses AsyncSession)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, job: Job) -> Job:
        self._session.add(job)
        await self._session.commit()
        await self._session.refresh(job)
        return job

    async def find_by_id(self, job_id: str) -> Job | None:
        result = await self._session.execute(select(Job).where(Job.id == job_id))
        return result.scalar_one_or_none()

    async def find_active_by_document(self, document_id: str) -> Job | None:
        result = await self._session.execute(
            select(Job).where(Job.document_id == document_id, Job.status.in_(["queued", "processing"]))
        )
        return result.scalar_one_or_none()

    async def list_all(self, *, limit: int = 50, offset: int = 0) -> list[Job]:
        result = await self._session.execute(
            select(Job).order_by(Job.created_at.desc()).offset(offset).limit(limit)
        )
        return list(result.scalars().all())

    async def list_by_document(self, document_id: str, *, limit: int = 20) -> list[Job]:
        result = await self._session.execute(
            select(Job).where(Job.document_id == document_id).order_by(Job.created_at.desc()).limit(limit)
        )
        return list(result.scalars().all())

    async def find_latest_failed_by_document(self, document_id: str) -> Job | None:
        result = await self._session.execute(
            select(Job)
            .where(Job.document_id == document_id, Job.status == "failed")
            .order_by(Job.finished_at.desc()).limit(1)
        )
        return result.scalar_one_or_none()

    async def update(self, job: Job) -> Job:
        await self._session.merge(job)
        await self._session.commit()
        await self._session.refresh(job)
        return job

    async def update_job(self, job_id: str, **fields: Any) -> Job | None:
        """Update specific fields using SQL UPDATE, then reload."""
        from sqlalchemy import update as sql_update
        stmt = sql_update(Job).where(Job.id == job_id).values(**fields)
        await self._session.execute(stmt)
        await self._session.commit()
        result = await self._session.execute(select(Job).where(Job.id == job_id))
        return result.scalar_one_or_none()
