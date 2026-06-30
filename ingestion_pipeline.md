# Ingestion Pipeline

This document describes the end-to-end ingestion pipeline used in `organizational-rag`.

## Overview

The system ingests local knowledge-base documents and processes them through a resumable pipeline:

1. `fetching`
2. `parsing`
3. `cleaning`
4. `enriching`
5. `graph_upsert`
6. `chunking`
7. `vector_store_write`
8. `completed`

The pipeline is implemented in:
- `src/organizational_rag/services/ingestion_pipeline.py`

The worker is executed through Dramatiq:
- `src/organizational_rag/workers/actors.py`
- `src/organizational_rag/workers/broker.py`

## High-Level Architecture

### Entry point
A document ingestion request is submitted through the API:
- `POST /ingestion/documents/{document_id}`

The API creates or reuses a job record and enqueues a Dramatiq task.

### Runtime components
- **FastAPI**: request handling and job APIs
- **Dramatiq + Redis**: background execution
- **MySQL**: job tracking
- **Neo4j**: graph storage
- **Pinecone**: vector storage with integrated inference
- **Filesystem**: local knowledge base and checkpoints

## Data Sources

Documents are loaded from the local knowledge base:
- raw files: `knowledge_base/raw/`
- metadata: `knowledge_base/metadata/`

Repository/service path:
- `src/organizational_rag/repositories/kb_repository.py`
- `src/organizational_rag/services/knowledge_base_service.py`

Each source document contains:
- `document_id`
- metadata (`author`, `file_name`, timestamps, etc.)
- raw bytes
- MIME type

## Stage-by-Stage Flow

## 1. Fetching

### Purpose
Load document metadata and raw file bytes from the local knowledge base.

### Inputs
- `document_id`

### Outputs
- `SourceDocument`

### Actions
- Read metadata JSON from `knowledge_base/metadata/{document_id}.json`
- Read raw file from `knowledge_base/raw/{file_name}`
- Detect MIME type from file extension
- Save raw file into checkpoints

### Checkpoint output
Saved by:
- `save_raw()` in `src/organizational_rag/services/checkpoint.py`

## 2. Parsing

### Purpose
Convert raw bytes into structured text plus extracted tables.

### Implementation
- `src/organizational_rag/services/parser_service.py`

### Supported backends
Configured by `PARSER_BACKEND`:
- `liteparse`
- `pdfplumber`

### Current preferred local backend
- `pdfplumber`

### File handling
- **PDF** → text + tables via `pdfplumber`
- **DOCX** → paragraphs + tables via `python-docx`
- **TXT/MD** → plain UTF-8 decode

### Outputs
- `ParsedDocument`
  - `text`
  - `tables`
  - `page_count`

### Checkpoint output
- `parsed.txt`
- `parsed_tables.json`

## 3. Cleaning

### Purpose
Normalize parsed text without losing useful structure.

### Implementation
- `src/organizational_rag/services/cleaner_service.py`

### Cleaning behavior
- collapse excessive blank lines
- trim trailing whitespace per line
- normalize unicode spaces
- strip document-level leading/trailing whitespace
- convert extracted tables to markdown and append them to cleaned text

### Why tables are appended
This allows chunking, enrichment, and vectorization to see tabular content in text form.

### Outputs
- cleaned `ParsedDocument`-like object

### Checkpoint output
- `cleaned.txt`

## 4. Enriching

### Purpose
Use the configured LLM to classify the document and extract normalized entities.

### Implementation
- `src/organizational_rag/services/enrichment_service.py`
- prompt loading: `src/organizational_rag/services/prompt_registry.py`
- default prompt: `src/organizational_rag/services/prompts/default.txt`

### LLM providers
Configured through `ENRICHMENT_LLM_PROVIDER`:
- `nebius`
- `fireworks`

### Current preferred provider/model
- Nebius
- `Qwen/Qwen3-32B`

### Output schema
Structured output is validated against:
- `src/organizational_rag/domain/models/enrichment.py`

### Enrichment returns
- `summary`
- `type`
- `namespace` (`hr`, `engineering`, `product`)
- extracted entities:
  - `Person`
  - `Service`
  - `Project`
  - `OKR`

### Important rules
- `type` is top-level, not nested in `meta_data`
- relationships are **not** taken from the LLM directly
- relationships are derived deterministically in code

### Service normalization
Service extraction is constrained by prompt rules and then normalized in code.

Normalization flow:
1. exact alias match
2. `-service` suffix stripping
3. fuzzy fallback
4. fail ingestion if still unmapped

Service aliases come from seeded Neo4j `Service` nodes.

### Person normalization
Extracted person names are normalized against seeded `Person` aliases when possible, including safe first-name alias resolution for unique names.

### Self-healing service prompt behavior
The current prompt instructs the LLM to:
- extract only canonical internal application/business services
- avoid infra/resource/environment names
- return an empty service list when confidence is low
- prefer under-extraction over wrong extraction

### Metadata write-back
After successful enrichment, namespace and type are written back to the document metadata JSON.

### Checkpoint output
- `enrichment.json`

## 5. Graph Upsert

### Purpose
Persist graph entities and relationships into Neo4j.

### Implementation
- `src/organizational_rag/services/graph_service.py`
- `src/organizational_rag/repositories/graph_repository.py`

### Nodes created/upserted
- `Document`
- `Person`
- `Project`
- `Service`
- `OKR`

### Relationships currently used
- `(:Person)-[:AUTHORED]->(:Document)`
- `(:Document)-[:BELONGS_TO]->(:Project)`
- `(:Document)-[:BELONGS_TO]->(:OKR)`
- `(:Document)-[:BELONGS_TO]->(:Service)`
- `(:Person)-[:WORKED_ON]->(:Project)`
- seeded ownership: `(:Service)-[:OWNED_BY]->(:Person)`
- seeded reporting line: `(:Person)-[:REPORTS_TO]->(:Person)`

### HR special case
If the enriched namespace is `hr`, graph upsert is skipped entirely.

## 6. Chunking

### Purpose
Split enriched text into retrieval-friendly chunks.

### Implementation
- `src/organizational_rag/services/chunking_service.py`

### Strategy
1. create one summary chunk
2. split document by markdown headers
3. recursively split oversized sections by paragraphs/sentences
4. apply overlap between adjacent chunks
5. fallback to hard token splitting if needed

### Chunk metadata
Each chunk carries:
- source metadata
- `document_type`
- `namespace`
- `is_summary`

### Outputs
- list of `Chunk`

### Checkpoint output
- `chunks.json`

## 7. Vector Store Write

### Purpose
Write chunks into Pinecone.

### Implementation
- `src/organizational_rag/services/vector_store_service.py`
- `src/organizational_rag/repositories/vector_repository.py`
- `src/organizational_rag/providers/vector_store/pinecone.py`

### Vector behavior
- Pinecone performs embedding server-side
- integrated inference model is used
- flat record format is written
- chunk text is stored in top-level `text`

### Current embed configuration
- model: `llama-text-embed-v2`
- dimension: `1024`

### Namespace used in Pinecone
- `default`

## 8. Completion

When all stages succeed:
- the MySQL job is marked `completed`
- completion timestamps are updated

## Resume / Checkpoint Model

The pipeline is resumable.

### Checkpoint directory
- default: `checkpoints/`
- configurable via `CHECKPOINT_DIR`

Each document gets its own folder:
- `checkpoints/{document_id}/`

Possible contents:
- raw file copy
- `parsed.txt`
- `parsed_tables.json`
- `cleaned.txt`
- `enrichment.json`
- `chunks.json`

### Resume behavior
On retry, the pipeline:
- loads the existing job stage from MySQL
- reloads any available checkpoint data into context
- skips stages already completed before the failed stage

### Why this exists
This prevents redoing expensive stages like parsing and LLM enrichment when a later stage fails.

## Job Tracking

Jobs are stored in MySQL.

### Status model
Typical job statuses:
- `queued`
- `processing`
- `completed`
- `failed`

### Stage tracking
The current stage is updated stage-by-stage so retries can resume from the last failed point.

### Key code
- `src/organizational_rag/db/models/job.py`
- `src/organizational_rag/repositories/job_repository.py`
- `src/organizational_rag/services/job_service.py`

## Reindex / Atomic Swap

The pipeline supports reindex-safe writes.

### Mechanism
If `force_reindex=True`:
- a temp document ID is used: `__temp_{document_id}`
- graph/vector data is written under the temp ID
- at the end, an atomic swap is attempted

### Swap behavior
- Neo4j: delete final document node, rename temp document node
- Pinecone: delete old final vectors, then delete temp vectors according to current provider logic

### Purpose
Avoid partial visible updates during a reindex operation.

## Org Seeding Dependency

Before ingestion, the org graph should be seeded using:
- `scripts/seed_org.py`

This seeds:
- `Person` nodes
- `Service` nodes
- person aliases
- service aliases
- `REPORTS_TO`
- `OWNED_BY`

This seed data is required for reliable service and person normalization during enrichment.

## Current Pipeline Rules / Decisions

### Namespaces
Only these namespaces are valid:
- `hr`
- `engineering`
- `product`

### HR behavior
- HR docs still get chunked and written to Pinecone
- HR docs do **not** get written to Neo4j

### Relationship derivation
Relationships are derived from:
- metadata author
- extracted persons
- extracted project/service/okr entities

They are **not** derived from metadata `project` and are **not** copied directly from the LLM.

### Service governance
Unknown service names fail ingestion unless the LLM self-corrects to an empty list or a canonical service.

### Minimal metadata approach
Chunk/vector metadata is intentionally kept fairly minimal and flattened.

## Current Configuration Highlights

Important runtime settings include:
- `PARSER_BACKEND=pdfplumber`
- `ENRICHMENT_LLM_PROVIDER=nebius`
- `NEBIUS_BASE_URL=https://api.tokenfactory.nebius.com/v1/`
- `NEBIUS_MODEL=Qwen/Qwen3-32B`
- `CHECKPOINT_DIR=checkpoints`
- worker command: `dramatiq organizational_rag.workers.actors --processes 1 --threads 1`

## Operational Notes

### Worker mode
The worker is intentionally run single-process/single-thread during debugging and local stability work.

### Neo4j on Colima
Neo4j heap and page cache were reduced to fit the local Colima VM.

### OPENAI warnings
`OPENAI_API_KEY` warnings may appear in compose output; they are non-blocking for the Nebius path.

## Useful Files

### Core pipeline
- `src/organizational_rag/services/ingestion_pipeline.py`
- `src/organizational_rag/workers/actors.py`

### Knowledge base
- `src/organizational_rag/repositories/kb_repository.py`
- `src/organizational_rag/services/knowledge_base_service.py`

### Parsing / cleaning / enrichment
- `src/organizational_rag/services/parser_service.py`
- `src/organizational_rag/services/cleaner_service.py`
- `src/organizational_rag/services/enrichment_service.py`
- `src/organizational_rag/services/prompts/default.txt`

### Graph / vector
- `src/organizational_rag/services/graph_service.py`
- `src/organizational_rag/repositories/graph_repository.py`
- `src/organizational_rag/providers/vector_store/pinecone.py`

### Checkpoints / jobs
- `src/organizational_rag/services/checkpoint.py`
- `src/organizational_rag/services/job_service.py`
- `src/organizational_rag/repositories/job_repository.py`

### Seeding / maintenance
- `scripts/seed_org.py`
- `scripts/purge_stores.py`

## Current Verified State

As of the latest clean validation run:
- all `22/22` local documents completed ingestion successfully
- no suspicious stray service nodes were created in Neo4j
- HR documents skipped graph upsert as expected
- canonical service extraction behavior improved after prompt hardening

## Future Hardening Ideas

Possible next improvements:
- add code-side infra-like service filtering as a second line of defense
- improve `save_enrichment()` serialization consistency
- add a dedicated admin reset endpoint for local debugging
- add graph/vector integrity audit scripts
