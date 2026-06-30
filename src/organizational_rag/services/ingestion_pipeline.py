"""Ingestion pipeline — resumable document processing from raw to vector store.

Stages (each saves checkpoints; resume skips completed stages):
  fetching → parsing → cleaning → enriching → graph_upsert → chunking → vector_store_write → completed

On failure at any stage, re-triggering the same document_id picks up from the
last incomplete stage using saved checkpoints.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from functools import partial

from organizational_rag.db.models.job import JobStage
from organizational_rag.domain.models.document import EnrichedDocument
from organizational_rag.repositories.graph_repository import GraphRepository
from organizational_rag.repositories.job_repository import JobRepository
from organizational_rag.repositories.kb_repository import KBRepository
from organizational_rag.repositories.vector_repository import VectorRepository
from .checkpoint import (
    save_raw,
    load_parsed,
    save_parsed,
    load_cleaned,
    save_cleaned,
    load_enrichment,
    save_enrichment,
    load_chunks,
    save_chunks,
)
from .cleaner_service import CleanerService
from .chunking_service import ChunkingService
from .enrichment_service import EnrichmentService
from .graph_service import GraphService
from .job_service import JobService
from .knowledge_base_service import KnowledgeBaseService
from .parser_service import ParserService
from .vector_store_service import VectorStoreService

logger = logging.getLogger(__name__)

TEMP_ID_PREFIX = "__temp_"

STAGE_ORDER: list[JobStage] = [
    "fetching", "parsing", "cleaning", "enriching",
    "graph_upsert", "chunking", "vector_store_write",
]

# ctx keys for each stage output
STAGE_OUTPUT_KEY: dict[JobStage, str] = {
    "fetching": "source",
    "parsing": "parsed",
    "cleaning": "cleaned",
    "enriching": "enriched",
    "chunking": "chunks",
}


@dataclass
class PipelineServices:
    kb: KnowledgeBaseService
    parser: ParserService
    cleaner: CleanerService
    enrichment: EnrichmentService
    graph: GraphService
    chunking: ChunkingService
    vector_store: VectorStoreService


async def run_ingestion_pipeline(
    job_id: str,
    document_id: str,
    services: PipelineServices,
    *,
    force_reindex: bool = False,
) -> None:
    """Execute the full ingestion pipeline, resuming from any incomplete stage."""

    job_repo = JobRepository()
    job_svc = JobService(job_repo)

    temp_document_id = f"{TEMP_ID_PREFIX}{document_id}" if force_reindex else document_id

    # Determine starting stage
    job = await job_svc.get_job(job_id)
    start_from = job.stage if job and job.stage and job.stage != "completed" else None

    # Shared mutable state — populated from checkpoints on resume
    ctx: dict = {}

    # Fill ctx from checkpoints if resuming (so skipped stages still have data)
    if start_from:
        ctx["source"] = services.kb.load_source_document(document_id)
        if parsed := load_parsed(document_id):
            ctx["parsed"] = parsed
        if cleaned := load_cleaned(document_id):
            ctx["cleaned"] = cleaned
        if enriched := load_enrichment(document_id):
            ctx["enriched"] = enriched
        if chunks := load_chunks(document_id):
            ctx["chunks"] = chunks

    # ---- Stage runner ---------------------------------------------------
    async def run_stage(stage: JobStage, fn, *, skip_if_after: bool = False):
        """Run a stage if not already completed; store output in ctx."""
        nonlocal start_from

        if start_from and STAGE_ORDER.index(stage) < STAGE_ORDER.index(start_from):
            logger.info("Skipping stage %s (already completed) for %s", stage, document_id)
            return

        if skip_if_after:
            return

        await _advance(job_svc, job_id, stage)
        try:
            result = await fn()
            if result is not None:
                key = STAGE_OUTPUT_KEY.get(stage)
                if key:
                    ctx[key] = result
        except Exception as exc:
            await job_svc.fail_job(job_id, f"{stage} failed: {exc}")
            logger.exception("%s failed for %s", stage, document_id)
            raise
        finally:
            start_from = None

    # ---- Stage 1: Fetch -----------------------------------------------
    async def do_fetch():
        source = services.kb.load_source_document(document_id)
        save_raw(document_id, source.file_name, source.raw_bytes)
        return source

    await run_stage("fetching", do_fetch)

    # ---- Stage 2: Parse -----------------------------------------------
    async def do_parse():
        cached = load_parsed(document_id)
        if cached:
            return cached
        parsed = await services.parser.parse(ctx["source"])
        save_parsed(document_id, parsed.text, parsed.tables)
        logger.info("Parsed %s: %d chars, %d tables", document_id, len(parsed.text), len(parsed.tables))
        return parsed

    await run_stage("parsing", do_parse)

    # ---- Stage 3: Clean -----------------------------------------------
    async def do_clean():
        cached = load_cleaned(document_id)
        if cached:
            return cached
        cleaned = await services.cleaner.clean(ctx["parsed"])
        save_cleaned(document_id, cleaned.text)
        logger.info("Cleaned %s: %d chars", document_id, len(cleaned.text))
        return cleaned

    await run_stage("cleaning", do_clean)

    # ---- Stage 4: Enrich ----------------------------------------------
    async def do_enrich():
        cached = load_enrichment(document_id)
        if cached:
            return cached
        service_aliases = await services.graph._repo.get_service_alias_map()
        person_aliases = await services.graph._repo.get_person_alias_map()
        enriched = await services.enrichment.enrich(
            ctx["cleaned"],
            ctx["source"].metadata,
            service_aliases=service_aliases,
            person_aliases=person_aliases,
        )
        save_enrichment(document_id, enriched)
        services.kb._repo.write_enrichment_metadata(document_id, enriched.namespace, enriched.document_type)
        logger.info("Enriched %s → namespace=%s type=%s", document_id, enriched.namespace, enriched.document_type)
        return enriched

    await run_stage("enriching", do_enrich)

    # -------------------------------------------------------------------
    enriched_for_write = _with_temp_id(ctx["enriched"], temp_document_id)

    # ---- Stage 5: Graph upsert (skip HR) -----------------------------
    skip_graph = ctx["enriched"].namespace == "hr"

    async def do_graph():
        await services.graph.upsert_document(enriched_for_write)
        logger.info("Graph upsert completed for %s", document_id)

    await run_stage("graph_upsert", do_graph, skip_if_after=skip_graph)

    if skip_graph:
        logger.info("Skipping graph upsert for HR document %s", document_id)

    # ---- Stage 6: Chunk -----------------------------------------------
    async def do_chunk():
        cached = load_chunks(document_id)
        if cached:
            return cached
        chunks = services.chunking.chunk(enriched_for_write)
        save_chunks(document_id, chunks)
        logger.info("Chunked %s → %d chunks", document_id, len(chunks))
        return chunks

    await run_stage("chunking", do_chunk)

    # ---- Stage 7: Vector store write ---------------------------------
    async def do_vector_write():
        await services.vector_store.upsert_document_chunks(ctx["chunks"])
        logger.info("Vector store write completed for %s", document_id)

    await run_stage("vector_store_write", do_vector_write)

    # ---- Atomic swap (reindex only) -----------------------------------
    if force_reindex:
        try:
            if not skip_graph:
                await services.graph.swap_document(temp_document_id, document_id)
            await services.vector_store.swap_document(temp_document_id, document_id)
        except Exception as exc:
            await job_svc.fail_job(job_id, f"Atomic swap failed: {exc}")
            logger.exception("Swap failed for %s", document_id)
            return

    # ---- Complete -----------------------------------------------------
    await job_svc.complete_job(job_id)
    logger.info("Ingestion completed for %s (job=%s)", document_id, job_id)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _advance(job_svc: JobService, job_id: str, stage: JobStage) -> None:
    job = await job_svc.get_job(job_id)
    if job and job.status == "queued":
        await job_svc.start_job(job_id, stage)
    else:
        await job_svc.update_stage(job_id, stage)


def _with_temp_id(enriched: EnrichedDocument, temp_id: str) -> EnrichedDocument:
    from organizational_rag.domain.models.document import Entity, Relationship

    orig_id = enriched.document_id

    # Remap Document entity name so Neo4j MERGE/MATCH uses the temp ID
    entities = [
        Entity(label=e.label, name=temp_id if (e.label == "Document" and e.name == orig_id) else e.name, properties=e.properties)
        for e in enriched.entities
    ]

    # Remap any relationship source/target that references the original doc ID
    relationships = [
        Relationship(
            source_label=r.source_label,
            source_name=temp_id if r.source_name == orig_id else r.source_name,
            relation=r.relation,
            target_label=r.target_label,
            target_name=temp_id if r.target_name == orig_id else r.target_name,
            properties=r.properties,
        )
        for r in enriched.relationships
    ]

    return EnrichedDocument(
        document_id=temp_id,
        document_type=enriched.document_type,
        namespace=enriched.namespace,
        summary=enriched.summary,
        entities=entities,
        relationships=relationships,
        parsed_text=enriched.parsed_text,
        metadata=enriched.metadata,
    )
