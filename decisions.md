# Ingestion Pipeline — Implementation Decisions

Decisions made during plan review, resolving all open questions from `plan.md` and `OrgBuddy_Final.md`.

---

## 1. LiteParse Parser (pdfium)

LiteParse uses **pdfium** under the hood for PDF parsing, producing structured text with layout awareness. The parser service wraps LiteParse behind an abstraction boundary — no other part of the application imports LiteParse directly.

- **Fallback:** None for MVP. If LiteParse fails, the job is marked `failed`.
- **Output contract:** The parser service normalizes LiteParse output into a `ParsedDocument` model.

---

## 2. Enrichment LLM — Strategy + Factory Pattern

The enrichment LLM is abstracted behind a **strategy + factory pattern** to allow provider swaps (Nebius → Fireworks → others) with zero code changes.

| Component | Role |
|-----------|------|
| `LLMProvider` (ABC) | Interface with `generate(prompt, ...)` |
| `NebiusProvider` | Concrete strategy for Nebius AI |
| `FireworksProvider` | Concrete strategy for Fireworks AI |
| `LLMProviderFactory` | Returns the configured provider based on settings |

Both Nebius and Fireworks expose OpenAI-compatible chat completions APIs, so the interface is modeled on that contract.

- Enrichment service receives a provider via injection — never knows which backend is active.
- LangChain is used **only inside the enrichment service** for prompt template management.

---

## 3. Application DB — Postgres + SQLAlchemy + Alembic

**Postgres** is the application DB for job tracking. Python equivalent of GORM:

| Python | GORM equivalent |
|--------|----------------|
| SQLAlchemy 2.0 (declarative) | `db.Model`, `session.add()`, `session.query()` |
| Alembic | `db.AutoMigrate()` |
| `DeclarativeBase` subclass | GORM model struct |

- **SQLAlchemy 2.0 + Alembic** is the chosen stack.
- Pydantic stays at boundaries (API schemas), not on DB models.
- For MVP, Postgres holds **only job tracking**. Document registry, prompt versions, etc. deferred.

---

## 4. Vector DB — Pinecone (Abstracted)

**Pinecone** is the initial vector DB, with a strategy + factory pattern to allow swapping to Qdrant later.

| Component | Role |
|-----------|------|
| `VectorStoreProvider` (ABC) | Interface for upsert, delete, query by `document_id` |
| `PineconeProvider` | Concrete strategy |
| `QdrantProvider` (future) | Swap-in replacement |
| `VectorStoreProviderFactory` | Returns the configured provider |

The rest of the pipeline (`vector_store_service.py`, `ingestion_pipeline.py`) talks only to the abstract interface.

---

## 5. Metadata ↔ Raw File Mapping — Option C

```
knowledge_base/
  raw/
    doc-001.pdf
    doc-002.docx
  metadata/
    doc-001.json   → { "document_id": "doc-001", "file_name": "doc-001.pdf", ... }
    doc-002.json   → { "document_id": "doc-002", "file_name": "doc-002.docx", ... }
```

- Metadata JSON filename = `document_id` (for discoverability).
- `file_name` field in the JSON points to the corresponding file in `raw/`.
- `document_id` is the canonical key everywhere.

---

## 6. `document_id` Origin — User-Provided

The `document_id` is whatever the user puts in the metadata JSON (`document_id` field). It is **not** auto-generated or derived from filenames.

---

## 7. Single Active Job Enforcement — App Check + DB Constraint

Two-layer enforcement:

1. **App-level:** API route checks for existing `queued`/`processing` job for the same `document_id` → returns `409 Conflict` with the existing `job_id`.
2. **DB-level:** Unique partial index on `(document_id)` WHERE `status IN ('queued', 'processing')` — safety net against races.

---

## 8. Dramatiq Retry & Time Limits

| Parameter | Value |
|-----------|-------|
| Max retries | 3 |
| Backoff | Exponential: 1 min, 5 min, 15 min |
| Time limit per attempt | 15 minutes |
| `retry_count` | Recorded in job table |

On failure, the job restarts from scratch (fetch → parse → ...). The `stage` field captures where it failed for observability.

---

## 9. Namespace Classification — LLM Output

The enrichment LLM call outputs namespace as one of three values:

- `hr`
- `engineering`
- `product`

This is **not rule-based**, **not metadata-driven** — it comes from the LLM. The enrichment service now produces **five outputs** in one call: type, namespace, summary, entities, relationships. All validated by Pydantic before downstream use.

---

## 10. Graph Upsert — Matching Rules

| Node type | Match key | Fallback |
|-----------|-----------|----------|
| Person | `name` (email is bonus signal when present) | If no email, create/update by name |
| Project | Normalized name (lowercase, trim) | First match wins for collisions (MVP) |
| Service | Normalized name | Same as Project |

- **Orphans:** No cleanup on reindex. Orphaned nodes left as-is for MVP.
- **OKRs:** Extracted if present in document content (best-effort).
- **Tasks:** Skipped entirely for MVP.

---

## 11. Chunking Parameters

| Parameter | Value |
|-----------|-------|
| Target chunk size | 1024 tokens |
| Overlap | 128 tokens |
| Structure boundaries | Markdown headers (`#`, `##`, `###`) from LiteParse output |
| Recursive splitting | Paragraph → sentence → word |
| Minimum chunk size | 50 tokens (drop below) |

Structure-aware chunking first, recursive character splitting within oversized sections.

---

## 12. Embedding Model — OpenAI Embeddings

**OpenAI embeddings** (`text-embedding-3-small` or `text-embedding-3-large`) instead of self-hosted BGE-large.

- No GPU requirement, no model loading, no extra container.
- Overrides the on-premise stance from OrgBuddy_Final for MVP velocity.
- The embedding service is a thin wrapper over the OpenAI API.

---

## 13. OKR & Task Nodes — Scope

- **Tasks:** Skipped entirely for MVP.
- **OKRs:** Extracted by the enrichment LLM if present in the document. Best-effort — not a hard failure if none found.

Graph nodes for MVP: **Document**, **Person**, **Project**, **Service**, **OKR**.

---

## 14. Reindex Atomicity — Temp ID + Atomic Swap

Safer approach than delete-then-rebuild:

1. Write new chunks/embeddings/graph data under **temporary IDs** (e.g., `__temp_{document_id}`).
2. On success: atomically **delete old data** for `document_id`, **promote temp data**.
3. On failure: temp data is discarded, original data remains untouched.

Both `vector_store_service` and `graph_service` need `swap(document_id)` methods.

---

## 15. Bulk Ingestion — Not Implemented

`POST /ingestion/bulk` is **skipped** for MVP. Only individual document ingestion via `POST /ingestion/documents/{document_id}` and reindex endpoint.

---

## 16. Docker — Worker Base Image

| Aspect | Decision |
|--------|----------|
| Base image | `python:3.12-slim` |
| Native deps | LibreOffice, Tesseract, ImageMagick via `apt-get` |
| GPU | Not needed (OpenAI embeddings) |
| Volume mount | `./knowledge_base:/app/knowledge_base` (bind mount for dev) |

Separate Dockerfiles: `docker/api.Dockerfile` and `docker/worker.Dockerfile`.

---

## 17. Config Module — pydantic-settings

Single shared `Settings` class using `pydantic-settings`, reading from environment variables and `.env` file.

```python
class Settings(BaseSettings):
    redis_url: str
    postgres_url: str
    openai_api_key: str
    pinecone_api_key: str
    enrichment_llm_provider: str  # "nebius" | "fireworks"
    knowledge_base_path: str = "./knowledge_base"
    # ...

    class Config:
        env_file = ".env"
```

Both API and worker processes use the same `Settings` class. Docker overrides via environment variables in `docker-compose.yml`.

---

## 18. Testing — pytest + Mocks

| Area | Strategy |
|------|----------|
| Framework | pytest |
| KB source tests | Real filesystem with temp directories + sample files |
| External services (Postgres, Pinecone, Neo4j, Redis) | Mocks |
| API contract tests | FastAPI `TestClient` with mocked services |

No Testcontainers for MVP — mocks suffice for external dependencies.

---

## 19. API Port & Networking

| Service | Port | Notes |
|---------|------|-------|
| FastAPI | 8000 | Standard |
| Worker | None | Internal only, connects to Redis |
| Redis | 6379 | Dramatiq broker |
| Postgres | 5432 | Job tracking |
| Neo4j | 7474 (HTTP), 7687 (Bolt) | Graph DB |
| Pinecone | Cloud API | No local container |

docker-compose service names: `api`, `worker`, `redis`, `postgres`, `neo4j`.

---

## 20. Document Summary — Vector DB Only

The enrichment LLM generates a document-level summary. It is:

- **Embedded and stored in the vector DB** as a standalone entry
- Marked with `is_summary: true` in chunk metadata
- **Not** prepended to regular chunks
- **Not** stored in the graph DB

At retrieval time (future), the summary can be pulled by querying `document_id + is_summary: true`.

---

## Summary of Enrichment LLM Outputs (Single Call)

```python
class EnrichmentResult(BaseModel):
    document_type: str           # e.g., "tech_spec", "rca", "hr_policy"
    namespace: Literal["hr", "engineering", "product"]
    summary: str                 # Document-level summary
    entities: list[Entity]       # Person, Project, Service, OKR nodes
    relationships: list[Relationship]  # Edges between entities
```

All five outputs validated by Pydantic before graph upsert, chunking, or vector writes.
