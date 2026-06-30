# Organizational RAG — Design Decisions & Reasoning

## Mental Model
RAG has two distinct pipelines:
1. **Ingestion pipeline** — processes and stores documents into a vector DB
2. **Query pipeline** — retrieves relevant chunks and generates answers

These must be designed together — decisions in ingestion directly affect query quality.

---

## Ingestion Pipeline

### Why Vector DB and not a regular DB?
- Regular DBs do exact keyword matching — they miss paraphrased or conceptual queries
- Example: "find projects Sathwik worked on" may be stored as "he contributed to..." or "team member on..." — keyword search misses these
- Vector DBs store embeddings (numbers) for both documents and queries, enabling **semantic similarity search**
- Both query and document live in the same "number space" — similarity becomes a mathematical operation

### Why Namespaces?
- Organizational data spans many domains — HR policies, tech specs, project docs, financial reports
- A single flat vector DB means every query searches everything — noisy and slow
- Solution: store documents in **namespaces** by domain (e.g. `tech`, `product`, `hr`)
- Namespace is determined at ingestion time based on document source and type
- Benefits:
  - Query routing — only search relevant namespaces
  - Cost efficiency — smaller search space
  - Access control potential — HR data stays in HR namespace

### Metadata Schema
Every chunk carries a full metadata envelope:
```
document_id    # from platform API — used for deduplication and updates
author         # who wrote it
team           # which team owns it
manager        # who they report to
date           # when it was created
updated_at     # when it was last modified
project        # which project it belongs to
type           # document type (tech spec, RCA, HR policy, etc.)
source         # which platform it came from (Notion, Confluence, Drive)
namespace      # which domain namespace to store it in
```

**Why each field matters:**
- `document_id` — when a document is updated, find and delete all old chunks by ID, then re-ingest fresh chunks. Name alone is unreliable (duplicates). Platform APIs provide unique IDs for free.
- `updated_at` — handles document versioning
- `type` — drives both namespace routing AND ingestion strategy (e.g. which docs get contextual enrichment)
- `source` + `namespace` — enables intelligent query routing

### Where does metadata come from?
Two sources:
1. **Platform API** — author, created date, updated date, workspace, document ID (Notion, Confluence, Drive all expose this)
2. **Inside the document** — project name, team, decision context parsed from content

### Document Type Classification
- Type cannot always be inferred from source alone (not all orgs have clean source-to-type mapping)
- Fallback: **LLM call** to classify document type
- This LLM call is combined with the contextual enrichment step (one call, two outputs) for cost efficiency

### Document Parsing & Cleaning — Order Matters
1. **Parse first** — extract tables, headers, structure from raw document
2. **Clean second** — remove whitespace, footers, noise from parsed content
- Order matters: cleaning before parsing can destroy structural signals needed for parsing

### Contextual Enrichment (Contextual Retrieval pattern)
**Problem:** A chunk about a decision ("we chose ephemeral DB because of cost") might not match a question-style query ("why did we choose ephemeral DB?") well enough — question vs statement mismatch in embedding space.

**Solution:** Before chunking, pass each document to an LLM with full document context. Ask it to:
1. Classify the document type
2. Write a short summary of what this section is about and where it fits in the document

This summary is **prepended to each chunk** before embedding — making each chunk self-contained and contextually rich.

**Applied selectively based on `type`:**
- ✅ Tech specs, RCAs, decision documents — high value, apply enrichment
- ❌ Holiday calendars, simple reference docs — skip enrichment
- Reason: every chunk goes through an LLM call = significant cost at scale. Be selective.

### Chunking Strategy — Layered Approach
**Why not fixed chunk size?**
- Too small → sparse, loses context when retrieved
- Too large → bloats context window with irrelevant data
- One size doesn't fit all — a Slack message is 2 lines, a legal policy is 10 pages

**Layered strategy:**
1. **Structure-aware chunking first** — respect document sections, headers, natural boundaries (don't cut mid-section)
2. **Recursive character splitting within large sections** — if a section is still too large, split by paragraph → sentence → word boundaries
3. **Chunk overlap** — share tokens between adjacent chunks so context isn't lost at boundaries
4. **Light sentence window retrieval** — when a chunk is retrieved, optionally pull neighboring chunks too for more context. Used sparingly to avoid fetching unnecessary data.

**Why recursive over fixed?** Recursive splitting respects natural language boundaries (double newline → single newline → sentence → word) rather than cutting at exactly N tokens regardless of meaning.

### Embedding Model — BGE-large (on-premise)
**Why on-premise?**
- Razorpay is a fintech — documents contain salary data, employee performance, financial decisions, customer data
- Sending this to a third-party API (like OpenAI) is a **data privacy and compliance risk**
- On-premise = data never leaves org infrastructure

**Why BGE-large?**
- Strong **retrieval score on MTEB benchmark** (the standard benchmark for embedding models)
- Handles **asymmetric search** — matching question-style queries to statement-style documents
- Covers English + technical/domain language well
- Open source, self-hostable

**How to pick:** Filter MTEB by retrieval task → compare scores → BGE-large and similar models consistently rank well.

---

## Query Pipeline

### Intelligent Router (replaces Intent Classifier)
**Why not just an intent classifier?**
- Original diagram had an intent classifier — but for organizational RAG, classification alone isn't enough
- Need to also handle complex multi-part queries

**What it does (single small LLM call):**
1. **Route** — identify which namespace(s) the query should search
2. **Decompose** — break complex queries into sub-queries, each routed to the right namespace

**Example:**
- Query: "What projects did Sathwik work on and is he eligible for promotion?"
- Sub-query 1 → projects namespace ("what projects did Sathwik work on")
- Sub-query 2 → HR namespace ("is Sathwik eligible for promotion")

**Why one LLM call for both?** Fewer LLM calls = lower latency. Decomposition and routing are related tasks — one call handles both efficiently.

### Hybrid Search
Runs **per sub-query, per namespace**. Two methods in parallel:

1. **Semantic search** (embedding similarity)
   - Handles paraphrased, conceptual, question-style queries
   - Misses exact names, IDs, specific terms
   
2. **BM25** (keyword search)
   - Handles exact matches — names, project IDs, specific terms
   - Misses conceptual/paraphrased queries

**Why both?** Each method has blind spots the other covers. Hybrid = best of both.

**K = 5 per method** → max 10 candidates per sub-query before deduplication.

### Deduplication
- Semantic search and BM25 search the **same vector DB** — can return the same chunk
- Deduplicate by **chunk ID** — simple, fast, no re-embedding needed
- Same chunk ID = same chunk, discard duplicates before reranking

### Reranker
- Takes deduplicated candidates from all sub-queries
- Scores each chunk against the original query for **deep relevance** (not just surface similarity)
- Filters noise — removes chunks that matched superficially but aren't actually relevant
- Works on raw text — no re-embedding needed

**Why can't embedding search + fetch top K just do this?**
- Embedding similarity is fast but shallow — optimized for speed over precision
- Reranker is slower but much more precise — worth it for the final selection

### Context Assembly
- Reranked chunks from all sub-queries combined into the LLM context window
- LLM synthesizes across all chunks to generate the final answer

### Generation
- LLM generates the final answer from assembled context

---

## Agentic RAG (Deferred)

**Problem with standard RAG:**
- Single-pass retrieval can return skewed results
- Example: query about Sathwik's projects returns 4 chunks from one project, missing others entirely
- The agent doesn't know what it doesn't know

**Proposed solution — self-reflection loop:**
1. Retrieve chunks (standard pipeline)
2. LLM checks: "Do I have enough information to answer this confidently?"
3. If **yes** → generate final answer
4. If **no** → reformulate query, retrieve again
5. Repeat until sufficient OR max iterations hit

**Why max iterations?** Without a cap, the loop can run indefinitely → infinite cost and latency. Typical cap: 2-3 iterations.

**When to use agentic RAG:**
- Queries requiring diverse coverage across many documents (e.g. "all projects Sathwik worked on")
- Multi-hop reasoning (answer to one question changes what you need to retrieve next)
- When standard RAG consistently returns insufficient context for a query type

**Status: Deferred** — implement after core pipeline is stable and validated.

---

## Open Questions / Future Work
- **Metadata filtering during retrieval** — filter by author, date range, project before semantic search. Deferred.
- **Slack and conversational data** — short, unstructured, decision rationale scattered across threads. Needs different chunking and ingestion strategy. Deferred.
- **Cross-document reasoning** — when an answer spans multiple documents. Partially addressed by query decomposition and context assembly.
- **Dynamic K** — adjusting how many chunks to fetch based on query type and complexity. Future optimization.

---

## Graph Database (GraphRAG)

### Why Graph DB alongside Vector DB?
- Vector DB is great for semantic similarity search but struggles with:
  1. **Exhaustive entity queries** — "ALL projects Sathwik worked on" (not just similar ones)
  2. **Relationship traversal** — "what is my manager working on" (following relationship chains)
  3. **Decision lineage** — "why was this decision taken" (tracing back through connected entities)
- Graph DB naturally represents entities and relationships — enables traversal queries
- **Split responsibility:**
  - Vector DB → document chunks, semantic search, meaning
  - Graph DB → entities and relationships, traversal queries

### Why not separate graphs for Product vs Engineering?
- Queries often span both — "why was this feature built this way?" needs both PRD (product) and tech spec (engineering)
- Separate graphs can't traverse across each other
- One graph, use `type` properties to distinguish product vs engineering documents
- `role` property on Person handles PM vs Engineer distinction

### Graph Schema

#### Nodes
| Node | Description | Key Properties |
|------|------------|----------------|
| **OKR** | Organizational goal/objective | target, progress, metrics, status |
| **Person** | Employee in the org | name, role, team (property) |
| **Project** | Unit of work | name, status, timeline |
| **Service** | Engineering service/system | name, team (property) |
| **Document** | Any written artifact | type (PRD/TechSpec/RCA), content |
| **Task** | Granular unit of work within a project | description, status |

#### Why OKR is a node, not a property
- One OKR can spawn **multiple projects** across **multiple teams**
- OKR has its own lifecycle — target, progress, metrics, status
- Need to query "which teams are aligned to this goal" — requires traversal from OKR to Projects to People
- Test: "Does anything else need to connect to it?" — yes → make it a node

#### Edges (Relationships)
| From | Edge | To | Notes |
|------|------|----|-------|
| OKR | `HAS_PROJECT` | Project | One OKR spawns multiple projects |
| Project | `INCLUDES` | Service | A project works on multiple services |
| Project | `HAS_TASK` | Task | Project decomposes into tasks |
| Document | `BELONGS_TO` | Project | Each document is tied to a project |
| Document | `HAS_TASK` | Task | Tasks can spawn from tech specs |
| Person | `OWNS` | Service | Service ownership |
| Person | `AUTHORED` | Document | Who wrote the document |
| Person | `IMPLEMENTED` | Document | Who did the engineering work (can be different from author) |
| Person | `ASSIGNED_TO` | Task | Who is doing the task |
| Person | `REPORTS_TO` | Person | Manager hierarchy (**temporal edge**) |
| Task | `TOUCHES` | Service | Which service a task changes |

#### Temporal Edges
- Some relationships change over time (e.g. reporting structure)
- Instead of creating new nodes on change, add **time properties to the edge itself**
- Example: `Person REPORTS_TO Person { start_date: "2024-01", end_date: "2025-03" }`
- Enables historical queries like "who reported to Manager A last year?" by filtering edges by date range
- Consider applying temporal properties to other edges that change: `OWNS`, `ASSIGNED_TO`

#### Multiple People per Relationship
- Graph DBs handle this naturally — multiple Person nodes can have edges to the same Document/Task/Service
- Example: 3 engineers each have `IMPLEMENTED` edges to the same tech spec document

#### How Graph Answers Queries Vector DB Cannot
| Query | Graph traversal path |
|-------|---------------------|
| All projects Sathwik worked on | Person → ASSIGNED_TO → Task → Project (exhaustive, not similarity-based) |
| What is my manager working on | Person → REPORTS_TO → Person → ASSIGNED_TO → Task → Project |
| Who implemented payment retry | Service ← TOUCHES ← Task ← ASSIGNED_TO ← Person |
| Which teams aligned to this OKR | OKR → HAS_PROJECT → Project → INCLUDES → Service → OWNS ← Person |

### Open Graph Questions
- **Task node expansion** — currently parked, needed for granular work attribution within a project
- **Slack integration** — decisions in conversations not yet captured in graph
- **Historical edge tracking** — which other edges beyond REPORTS_TO need temporal properties

---

## Updated Ingestion Pipeline (with Graph DB)

### Key Change
The LLM call at ingestion now does **three things** in one call:
1. Classify document type
2. Generate context summary (prepended to chunks)
3. **Extract entities and relationships** for graph DB

### Graph Upsert Step
After LLM call, before chunking:
- **Match before creating** — check if node already exists in graph (upsert pattern)
- **Person matching** — use `author_email` from platform API as unique identifier (reliable, always present)
- **Project/Service matching** — normalize name (lowercase, trim) and match by name. Use DevRev ID where available, fall back to name matching.
- Risk: similar project names could cause false matches — mitigated by using DevRev IDs where org follows the practice

### Linking Vector DB and Graph DB
- Each vector DB chunk carries `document_id` in metadata
- Graph DB has a Document node with the same `document_id`
- `document_id` is the **bridge** between the two systems at query time
- No need to store embeddings in graph DB — clean separation of responsibilities:
  - Graph DB → relationships and traversal
  - Vector DB → semantic search
  - `document_id` → joins them at query time

### Final Ingestion Pipeline (9 steps)
1. **Fetch metadata** — from platform API (author_email, document_id, dates) + inside document
2. **Parse document** — tables, headers, structure
3. **Clean data** — remove noise, whitespace, footers
4. **LLM call** — classify type + generate context summary + extract entities and relationships
5. **Graph DB upsert** — create/update nodes (OKR, Person, Project, Service, Document, Task) and edges
6. **Chunking** — structure-aware → recursive with overlap → prepend context summary
7. **Attach metadata** — full metadata envelope attached to each chunk
8. **BGE embedding** — on-premise, strong MTEB retrieval score
9. **Vector DB** — store in correct namespace with full metadata

### Open Questions
- How to handle Project name collisions when DevRev ID is not available
- Temporal edge updates — when REPORTS_TO changes, how to detect and update at ingestion time
- Task extraction — can LLM reliably extract tasks from documents, or does this need a separate step

---

## Updated Query Pipeline (with Graph DB)

### Intelligent Router (expanded)
The intelligent router LLM call now does **four things** simultaneously:
1. Decompose complex queries into sub-queries
2. Route each sub-query to correct namespace(s)
3. **Decide which system to query** — Vector DB, Graph DB, or both
4. **Flag generation strategy** — simple LLM call or multi-agent

**Three routing paths:**
| Path | When to use | Example |
|------|-------------|---------|
| Graph only | Relationship/traversal queries | "All projects Sathwik worked on" |
| Vector only | Semantic/meaning queries | "Why was this decision taken" |
| Graph + Vector | Hybrid queries | "What did Sathwik's team work on and what were the key decisions" |

**Signals for graph vs vector routing:**
- Entity + exhaustive queries → graph
- Conceptual/semantic queries → vector
- Relationship traversal queries → graph
- Summarization across many documents → graph (find) + vector (summarize)

### Graph Query Strategy
Three-layer approach to avoid hallucinated Cypher:

1. **Pre-built templates** — cover common traversal patterns:
   - Person-centric: "all projects Sathwik worked on"
   - Service-centric: "all RCAs for account-service"
   - Manager-centric: "all projects under Kailash's team in time period"
   - OKR-centric: "which projects are under this OKR"

2. **Chain of thought fallback** — for queries that don't fit templates:
   - LLM first reasons traversal path in plain English
   - Then converts to Cypher
   - Reduces hallucination risk significantly

3. **Validation layer** — before any Cypher executes:
   - Validates against graph schema
   - Catches invalid node/edge references
   - Prevents bad queries from hitting the DB

**Example Cypher queries:**
```cypher
-- All projects Sathwik worked on
MATCH (p:Person {email: "sathwik@razorpay.com"})-[:ASSIGNED_TO]->(t:Task)<-[:HAS_TASK]-(proj:Project)
RETURN DISTINCT proj.name

-- All projects under Kailash's management in 2024
MATCH (person:Person)-[r:REPORTS_TO]->(manager:Person {name: "Kailash"})
MATCH (person)-[:ASSIGNED_TO]->(t:Task)<-[:HAS_TASK]-(proj:Project)
WHERE r.start_date <= "2024-12-31" AND (r.end_date IS NULL OR r.end_date >= "2024-01-01")
AND t.date >= "2024-01-01" AND t.date <= "2024-12-31"
RETURN DISTINCT person.name, proj.name

-- All RCAs for account-service
MATCH (s:Service {name: "account-service"})<-[:TOUCHES]-(t:Task)<-[:HAS_TASK]-(d:Document {type: "RCA"})
RETURN d.document_id, d.summary
```

### Document Summary Chunk
**Problem:** Graph traversal returns `document_id`s but fetching all chunks per document bloats context.

**Solution:** At ingestion, generate a **standalone document-level summary chunk** with `is_summary: true` in metadata.
- Generated by the LLM call at step 4 (same call, additional output)
- Stored as a special chunk in vector DB alongside regular chunks
- At query time: `document_id + is_summary: true` → single clean summary per document
- Graph DB stores only `document_id` — no text duplication, single source of truth

### Generation Strategy (Orchestrator Pattern)
Generation strategy is determined by the **intelligent router at query start** based on query intent — not chunk count.

**Simple LLM call** — for targeted, document-specific queries:
- Normal queries around specific documents
- Few chunks retrieved, fits in context window
- Example: "what does this tech spec say about retry logic"

**Multi-agent** — for analytical, cross-document queries:
- Broad analytical queries spanning many documents
- Results too large for single context window
- Example: "summarize all RCAs for account-service and find patterns"
- Each agent handles a subset of documents independently
- Results joined at an **aggregator**
- Final summarization on top of aggregated results

**Flow:**
```
Intelligent router (flags generation strategy)
    ↓
Retrieval (graph + vector)
    ↓
Orchestrator (reads flag from router)
    ↓
Simple LLM call OR Multi-agent → Aggregator → Final answer
```

### Open Questions
- Direct Document → Service edge for RCAs (bypassing Task node) — deferred to implementation
- Threshold for simple vs multi-agent — how many documents trigger multi-agent?
- Agent parallelism — how many agents can run simultaneously for multi-agent generation?
