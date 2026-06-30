"""Dramatiq actor — entrypoint for document ingestion jobs.

Workers instantiate their own repos and services (no FastAPI DI).
"""

from __future__ import annotations

import asyncio
import logging

import dramatiq

import organizational_rag.workers.broker  # noqa: F401 - configure Dramatiq broker on import

from organizational_rag.config import settings
from organizational_rag.providers.llm.factory import create_llm_provider
from organizational_rag.providers.vector_store.factory import create_vector_store_provider
from organizational_rag.repositories.graph_repository import GraphRepository
from organizational_rag.repositories.kb_repository import KBRepository
from organizational_rag.repositories.vector_repository import VectorRepository
from organizational_rag.services.cleaner_service import CleanerService
from organizational_rag.services.chunking_service import ChunkingService
from organizational_rag.services.enrichment_service import EnrichmentService
from organizational_rag.services.graph_service import GraphService
from organizational_rag.services.ingestion_pipeline import (
    PipelineServices,
    run_ingestion_pipeline,
)
from organizational_rag.services.knowledge_base_service import KnowledgeBaseService
from organizational_rag.services.parser_service import ParserService
from organizational_rag.services.vector_store_service import VectorStoreService

logger = logging.getLogger(__name__)


async def _build_and_run(job_id: str, document_id: str, force_reindex: bool) -> None:
    """Build services and run pipeline — all inside the async event loop."""
    llm = create_llm_provider()
    vector_provider = create_vector_store_provider()

    kb_repo = KBRepository()
    graph_repo = GraphRepository()
    vector_repo = VectorRepository(vector_provider)

    services = PipelineServices(
        kb=KnowledgeBaseService(kb_repo),
        parser=ParserService(),
        cleaner=CleanerService(),
        enrichment=EnrichmentService(llm),
        graph=GraphService(graph_repo),
        chunking=ChunkingService(),
        vector_store=VectorStoreService(vector_repo),
    )

    await run_ingestion_pipeline(
        job_id=job_id,
        document_id=document_id,
        services=services,
        force_reindex=force_reindex,
    )


@dramatiq.actor(
    max_retries=settings.max_retries,
    time_limit=settings.ingestion_job_ttl_seconds * 1000,
)
def ingest_document(job_id: str, document_id: str, force_reindex: bool = False) -> None:
    """Process one document through the full ingestion pipeline."""
    logger.info(
        "Starting ingestion job=%s document=%s reindex=%s",
        job_id, document_id, force_reindex,
    )

    try:
        asyncio.run(_build_and_run(job_id, document_id, force_reindex))
    except Exception:
        logger.exception("Unhandled error in ingestion actor job=%s", job_id)
