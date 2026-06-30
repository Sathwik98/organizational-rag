"""Async SQLAlchemy engine and session factory."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from organizational_rag.config import settings

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Async engine for FastAPI
async_engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
)
async_session_factory = async_sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)

# Sync engine for Dramatiq workers (asyncmy breaks under asyncio.run() in threads)
sync_engine = create_engine(
    settings.database_url.replace("mysql+asyncmy://", "mysql+pymysql://"),
    echo=False,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
)
sync_session_factory = sessionmaker(sync_engine, class_=Session, expire_on_commit=False)


async def get_session() -> AsyncSession:
    """Yield an async session for FastAPI dependency injection."""
    async with async_session_factory() as session:
        yield session
