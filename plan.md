# Context

This repository currently has no backend code; the only implementation guide is `OrgBuddy_Final.md`. The immediate goal is to build a first ingestion backend for a **local knowledge base** of `.pdf` / `.docx` files, using **FastAPI** as the control plane and **Dramatiq workers** for long-running ingestion jobs.

## Additional documentation

For the current end-to-end ingestion implementation and operational behavior, see:
- `ingestion_pipeline.md`

That document captures the implemented pipeline stages, checkpoint/resume behavior, graph/vector writes, normalization rules, and current runtime decisions.

The implementation should preserve the key design decisions already captured in `OrgBuddy_Final.md`, especially:

- metadata envelope and `document_id`-based updates (`OrgBuddy_Final.md:30-49`)
- parse first, clean second (`OrgBuddy_Final.md:61-64`)
- selective contextual enrichment (`OrgBuddy_Final.md:66-78`)
- structure-aware chunking (`OrgBuddy_Final.md:80-92`)
- graph + vector dual-write pipeline (`OrgBuddy_Final.md:277-310`)

# Recommended approach

## 1. Project structure and runtime split

Build one Python project managed by `uv`, with shared code and two runtime entrypoints:

- **FastAPI app** for APIs and job submission
- **Dramatiq worker** for background ingestion

Recommended critical files:

- `pyproject.toml`
- `src/organizational_rag/config.py`
- `src/organizational_rag/api/main.py`
- `src/organizational_rag/api/routes/health.py`
- `src/organizational_rag/api/routes/kb.py`
- `src/organizational_rag/api/routes/ingestion.py`
- `src/organizational_rag/api/routes/jobs.py`
- `src/organizational_rag/workers/broker.py`
- `src/organizational_rag/workers/actors.py`

Use one shared settings module so the API and worker processes read the same config for Redis, DB, vector DB, Neo4j, and knowledge-base paths.

## 2. Local knowledge base as the first real source

Treat the local folder as the first real source adapter, not mocked data and not a Google connector.

Recommended knowledge-base layout:

- `knowledge_base/raw/`
- `knowledge_base/metadata/`

Each metadata file should contain at least:

- `document_id`
- `file_name`
- `source`
- `author`
- `team`
- `project`
- `type` (optional if later inferred)
- `created_at`
- `updated_at`
- `namespace` (optional if later inferred)

Implement a `LocalKnowledgeBaseSource` that resolves documents by `document_id`, not by filename alone, so reindex/update logic can reliably replace prior derived data.

Recommended critical files:

- `src/organizational_rag/services/knowledge_base_service.py`
- `src/organizational_rag/domain/models/document.py`
- `src/organizational_rag/domain/models/metadata.py`

## 3. Shared ingestion services

Keep the ingestion pipeline in shared services so the worker can orchestrate the full flow while FastAPI remains thin.

Recommended service breakdown:

- `parser_service.py` — route by file type and call LiteParse
- `cleaner_service.py` — normalize parsed output after parsing
- `enrichment_service.py` — type classification + summary + entity/relationship extraction
- `graph_service.py` — graph upsert and reindex cleanup
- `chunking_service.py` — structure-aware chunking with overlap and summary prepending
- `embedding_service.py` — BGE-large embedding integration
- `vector_store_service.py` — chunk upsert/delete by `document_id`
- `ingestion_pipeline.py` — orchestration wrapper used by the worker

Recommended critical files:

- `src/organizational_rag/services/parser_service.py`
- `src/organizational_rag/services/cleaner_service.py`
- `src/organizational_rag/services/enrichment_service.py`
- `src/organizational_rag/services/graph_service.py`
- `src/organizational_rag/services/chunking_service.py`
- `src/organizational_rag/services/embedding_service.py`
- `src/organizational_rag/services/vector_store_service.py`
- `src/organizational_rag/services/ingestion_pipeline.py`

Implementation guidance:

- preserve **parse -> clean** order
- generate one document-level summary chunk with `is_summary: true`
- apply enrichment selectively for high-value document types
- attach the full metadata envelope to every chunk
- keep enrichment logic inside a dedicated service boundary; do not mix it into routes or workers directly

## 4. Enrichment-service design

The enrichment service should focus only on:

- document type classification
- context summary generation
- entity extraction
- relationship extraction

Implementation guidance:

- use **LangChain only inside `enrichment_service`** for prompt templates and prompt-version management
- do **not** use LangChain for knowledge-base fetching, worker orchestration, graph writes, vector writes, or general ingestion control flow
- keep source loading, parsing, storage, and job orchestration as plain service-layer code

Recommended optional/supporting files:

- `src/organizational_rag/domain/models/enrichment.py`
- `src/organizational_rag/services/prompt_registry.py` (optional; can also stay inside `enrichment_service.py`)

Prompt-versioning guidance:

- version prompt templates in code first
- optionally store a prompt version identifier in enrichment/job metadata for traceability
- defer external prompt-management platforms until the enrichment contract stabilizes

## 5. Pydantic usage boundary

Use **Pydantic** only at system boundaries, not everywhere internally.

Recommended uses:

- metadata loaded from `knowledge_base/metadata/*.json`
- FastAPI request/response schemas
- enrichment output returned by the LLM/tool call
- shared job/config models where validation matters

Recommended boundary models:

- `DocumentMetadata`
- `EnrichmentResult`
- `JobResponse`

Pydantic is a validation/parsing layer, not a replacement for LangChain. Even if the LLM is instructed to follow a tool/schema, validate the final payload before using it for:

- graph upserts
- chunk metadata
- namespace routing
- type-driven enrichment decisions

Recommended schema files:

- `src/organizational_rag/api/schemas/common.py`
- `src/organizational_rag/api/schemas/kb.py`
- `src/organizational_rag/api/schemas/ingestion.py`
- `src/organizational_rag/api/schemas/jobs.py`

## 6. Parsing choice

Use **LiteParse** as the preferred parser abstraction for the MVP because it supports the document formats under discussion (`.pdf`, `.docx`, and broader office/image coverage).

Important constraints:

- wrap LiteParse behind your own parser service boundary
- do not let the rest of the application depend directly on LiteParse-specific APIs
- if PDF-specific quality issues appear later, add targeted fallbacks behind the same parser service boundary

Worker/container dependencies to plan for up front:

- LibreOffice for Office document conversion
- Tesseract for OCR/scanned content
- ImageMagick if broader image-type support is needed

## 7. Worker and async-job approach

Use **Dramatiq + Redis** for background ingestion jobs.

Do **not** rely on:

- FastAPI background tasks
- plain `async` request handlers
- Go workers
- Airflow for the first API-triggered ingestion implementation

Why:

- ingestion is long-running, retryable, and operationally separate from request/response handling
- the current requirement is **API-triggered background ingestion**, which fits Dramatiq better than Airflow
- the ingestion pipeline is already Python-centric because of FastAPI, LiteParse, and likely later retrieval-side Python tooling

Dramatiq role in this architecture:

- FastAPI receives ingestion requests and enqueues jobs
- Redis acts as the broker/queue
- Dramatiq workers process documents asynchronously

Worker processes should instantiate their own DB/service clients instead of trying to reuse FastAPI dependency injection.

## 8. Document-level worker jobs

For MVP, use **one document-level job per ingestion request** and keep the full pipeline inside that worker job.

Recommended actor signature:

- `ingest_document(job_id: str, document_id: str, force_reindex: bool = False)`

Worker flow:

1. mark job `processing` at stage `fetching`
2. load document from `LocalKnowledgeBaseSource`
3. parse with LiteParse
4. clean parsed output
5. enrich/classify/extract entities
6. if `force_reindex`, delete old vector and graph data for `document_id`
7. graph upsert
8. chunk
9. embed
10. vector-store upsert
11. mark job `completed` or `failed`

Recommended critical files:

- `src/organizational_rag/workers/broker.py`
- `src/organizational_rag/workers/actors.py`
- `src/organizational_rag/services/job_service.py`
- `src/organizational_rag/db/models/job.py`

Dramatiq guidance:

- use Redis as the broker
- pass only JSON-serializable arguments (job ID, document ID, flags)
- set retries with bounded backoff for transient failures
- set a time limit on ingestion actors to avoid stuck OCR/conversion jobs
- write job status to the application DB instead of depending on a Dramatiq result backend for MVP

## 9. Reindex semantics

Reindex means rebuilding the derived representation of an existing document from scratch:

- fetch latest source file/metadata
- re-parse
- re-clean
- re-enrich
- re-chunk
- re-embed
- replace old vector/graph representations for the same `document_id`

For the first implementation, use the simplest reliable strategy:

- delete prior derived data by `document_id`
- rebuild fresh

## 10. Job tracking and minimal API surface

Build the smallest useful API set first.

Recommended endpoints:

- `GET /health`
- `GET /kb/documents`
- `GET /kb/documents/{document_id}`
- `POST /ingestion/documents/{document_id}`
- `POST /ingestion/documents/{document_id}/reindex`
- `POST /ingestion/bulk`
- `GET /jobs/{job_id}`
- `GET /jobs`

Recommended job table fields:

- `id`
- `document_id`
- `status` (`queued`, `processing`, `completed`, `failed`)
- `stage` (`fetching`, `parsing`, `cleaning`, `enriching`, `graph_upsert`, `chunking`, `embedding`, `vector_store_write`, `completed`)
- `force_reindex`
- `error_message`
- `created_at`
- `started_at`
- `finished_at`

Also enforce one active ingestion job per `document_id` so duplicate requests do not create conflicting writes.

## 11. Containerization

Containerize API and worker separately from the beginning.

Recommended files:

- `docker/api.Dockerfile`
- `docker/worker.Dockerfile`
- `docker-compose.yml`

Container responsibilities:

- **API container**: FastAPI only
- **Worker container**: Dramatiq + LiteParse + native binaries
- **Redis container**: broker
- optionally **Postgres**, **Neo4j**, and the chosen vector DB for local dev

## 12. What is intentionally deferred

Do not treat the following as part of the first ingestion build:

- retrieval orchestration
- agentic retry loops
- multi-agent orchestration
- retrieval-side LangGraph flows
- nightly/full scheduled syncs and DAG orchestration

If later needed:

- LangGraph belongs to the **retrieval/query pipeline**, not ingestion
- Airflow or another scheduler can be introduced later for periodic refreshes or scheduled reindex workflows

## 13. Minimal normalized internal contracts

Keep a normalized internal shape across source -> parser -> enrichment -> chunking.

At minimum, plan for models equivalent to:

- `SourceDocument`
- `ParsedDocument`
- `EnrichedDocument`
- `Chunk`
- `Job`

This keeps the pipeline flexible even if prompt templates, parser backends, or storage adapters change later.

# Verification

## Functional verification

1. Place at least two sample files in `knowledge_base/raw/`:
   - one `.docx`
   - one `.pdf`
2. Add matching metadata JSON files under `knowledge_base/metadata/`
3. Start Redis, the FastAPI app, and the Dramatiq worker
4. Call `GET /kb/documents` and confirm the local knowledge base is discoverable
5. Call `POST /ingestion/documents/{document_id}` and confirm:
   - a job row is created
   - the API returns immediately with `job_id`
   - the worker picks up the job
6. Poll `GET /jobs/{job_id}` and confirm stage transitions progress in the expected order
7. Verify vector DB writes contain:
   - chunk metadata with `document_id`
   - one `is_summary: true` summary chunk per document
8. Verify Neo4j contains a `Document` node linked via the extracted entities/relationships
9. Modify a document or metadata, call `POST /ingestion/documents/{document_id}/reindex`, and confirm old vector/graph data for that `document_id` is replaced

## Failure-path verification

1. Attempt ingestion for a missing `document_id` and confirm the API returns a clear validation error
2. Attempt ingestion with malformed metadata and confirm the job fails with a useful error message
3. Attempt ingestion of an unsupported/corrupt file and confirm the worker marks the job `failed`
4. Submit duplicate ingestion requests for the same `document_id` and confirm active-job deduplication works

## Test coverage

Add tests for:

- `LocalKnowledgeBaseSource` document/metadata loading
- parser routing by file extension/MIME type
- job creation and status transitions
- reindex cleanup by `document_id`
- API contract tests for `GET /kb/documents`, `POST /ingestion/documents/{document_id}`, and `GET /jobs/{job_id}`

Recommended test paths:

- `tests/services/test_knowledge_base_service.py`
- `tests/services/test_job_service.py`
- `tests/api/test_ingestion_routes.py`
- `tests/api/test_kb_routes.py`
- `tests/workers/test_ingestion_actor.py`
