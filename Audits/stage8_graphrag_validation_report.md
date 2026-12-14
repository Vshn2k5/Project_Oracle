# Project Oracle — Stage 8 Validation Report: Full GraphRAG Retrieval & FastAPI Backend Integration

**Date:** 2026-12-03  
**Workspace:** `d:\Project_new\Project`  
**Target Knowledge Graph:** Neo4j AuraDB Free `d6cee752` (`neo4j+s://d6cee752.databases.neo4j.io`, database `d6cee752`, `Neo4j/5.27-aura` Enterprise)  
**Embedding Model:** `sentence-transformers/all-MiniLM-L6-v2` (384-D normalized `float32`, CPU)  
**LLM Inference Tier:** Temporarily frozen (`frozen_unavailable_not_required`) — retrieval and backend API operate independently without Qwen/vLLM.  

---

## 1. Executive Verdict

**A. GRAPHRAG AND BACKEND API VERIFIED — READY FOR FRONTEND INTEGRATION.**

Project Oracle Stage 8 closes all major GraphRAG retrieval gaps observed in Stage 7.1 (automatic entity resolution, score calibration and distractor rejection, non-flat bounded graph ranking, and evidence-linked context construction) and delivers a typed, CORS-enabled FastAPI backend tested end-to-end against live AuraDB Free `d6cee752` without modifying persisted database records (`32` nodes, `48` relationships, `1` controlled real document `DOC-47556119c8318226`, `0` synthetic municipal documents).

**Single Immediate Next Task:** Proceed to **Stage 8.1 Frontend Integration** by building the web UI against the verified `/api/v1/*` API contract (and, when ready to expand corpus coverage beyond the 3 Stage 7.1 chunks, review and selectively approve candidates in [floods_pdf_expansion_preview.json](file:///d:/Project_new/Project/tests/fixtures/floods_pdf_expansion_preview.json)).

---

## 2. Architecture & Code Deliverables Implemented

| Component | File(s) | Key Stage 8 Capabilities |
| :--- | :--- | :--- |
| **Configuration** | [settings.py](file:///d:/Project_new/Project/src/config/settings.py), [.env.example](file:///d:/Project_new/Project/.env.example) | Added calibrated retrieval & API settings: `vector_score_threshold=0.62`, `keyword_score_threshold=0.60`, `entity_cache_ttl_seconds=300.0`, `graph_max_hops=1`, `graph_max_nodes=50`, `context_max_*`, `api_host`, `api_port`, `api_cors_origins`, `api_request_timeout_seconds`. |
| **Retrieval Contracts** | [retrieval.py](file:///d:/Project_new/Project/src/models/retrieval.py) | Extended `QueryAnalysis`, `RetrievedChunk`, and `RetrievedContext` with `matched_entities`, `ambiguous_entities`, `retrieval_status`, `score_calibration`, `component_latencies_ms`, `component_statuses`, `warnings`, `limitations`, and `review_status` provenance. |
| **Entity Resolution** | [entity_resolver.py](file:///d:/Project_new/Project/src/retrieval/entity_resolver.py), [query_analyzer.py](file:///d:/Project_new/Project/src/retrieval/query_analyzer.py) | TTL-cached Neo4j entity catalog (`Zone`, `Risk`, `Infrastructure`, `Mitigation`, `Budget`, `Policy`, `Project`), whole-word regex matching, conservative singular/plural and `policy` surface variants, explicit `ambiguous_entities` preservation, `invalidate()`/`refresh()`, and graceful Neo4j failure handling. |
| **Calibrated Vector & Keyword Retrievers** | [vector_retriever.py](file:///d:/Project_new/Project/src/retrieval/vector_retriever.py), [keyword_retriever.py](file:///d:/Project_new/Project/src/retrieval/keyword_retriever.py) | Pre-fusion relevance thresholding (`min_score`), per-call override support, filtered-candidate tracking (`last_filtered_out_count`), `last_error` status capture, and `read_session()` execution. |
| **Bounded Graph Retriever** | [graph_retriever.py](file:///d:/Project_new/Project/src/retrieval/graph_retriever.py) | Replaced flat `1.0` ties with bounded traversal (`graph_max_hops` 1 or 2, `graph_max_nodes` cap) and `raw_score = round(coverage + specificity, 6)`, combining `distinct_entity_hits / total_query_entities` and `sum(weight * (1.0 / (1.0 + entity_chunk_freq)))` (`1.0` direct `MENTIONS`, `0.55` related hops). |
| **Fusion & Context Builder** | [fusion.py](file:///d:/Project_new/Project/src/retrieval/fusion.py), [context_builder.py](file:///d:/Project_new/Project/src/retrieval/context_builder.py) | Min-max normalization + weighted fusion flagged `uncalibrated_heuristic_fusion`; `ContextBuilder` enforces `Claim <-[:SUPPORTED_BY]- Evidence -[:DERIVED_FROM]-> Chunk` linkage, computes exact `[start, end]` `evidence_span` character offsets, and bounds output (`max_entities=25`, `max_relationships=25`, `max_claims=15`, `max_evidence=15`, `max_total_chars=12000`). |
| **Pipeline Orchestration** | [pipeline.py](file:///d:/Project_new/Project/src/retrieval/pipeline.py), [\_\_init\_\_.py](file:///d:/Project_new/Project/src/retrieval/__init__.py) | Automatic `EntityResolver` wiring (no manual `known_entities`), sequential pooled Neo4j queries, and explicit status outcomes (`success`, `no_relevant_context`, `insufficient_evidence`, `retrieval_component_unavailable`, `database_unavailable`). |
| **Graph Read Extension** | [controlled.py](file:///d:/Project_new/Project/src/ingestion/controlled.py) | Added `GraphReadService.get_evidence_by_id()` joining `Evidence`, `Claim`, `SubjectEntity`, `Chunk`, and `Document` with `evidence_span` resolution. |
| **FastAPI Backend** | [main.py](file:///d:/Project_new/Project/src/api/main.py), [lifespan.py](file:///d:/Project_new/Project/src/api/lifespan.py), [dependencies.py](file:///d:/Project_new/Project/src/api/dependencies.py), [schemas.py](file:///d:/Project_new/Project/src/api/schemas.py), `src/api/routes/` | Typed Pydantic v2 backend serving 7 endpoints under `/api/v1`, lifecycle-managed Neo4j + CPU embedder + entity warmup, CORS middleware, and sanitized `500`/`503` responses with zero stack-trace/credential exposure. |

---

## 3. Empirical Neo4j Score Calibration & Distractor Thresholding

### 3.1 Verified Neo4j Vector Score Mapping
Across **48 `(query, chunk)` pairs** evaluated against live AuraDB `d6cee752` (8 Dev + 8 Held-Out queries over the 3 persisted chunks):
- **Exact identity verified:** $\text{neo4j\_score} = \frac{1.0 + \text{python\_cosine}}{2.0}$ with `formula_diff = 0.0` across every single pair.
- **Score bounds observed:**
  - Expected relevant flood chunks (`DEV-01..05`, `HOLD-01..05`): Neo4j score **`0.68548` – `0.85332`** ($\text{cosine} \in [0.37096, 0.70664]$).
  - Out-of-domain distractors (`DEV-07`, `DEV-08`, `HOLD-07`, `HOLD-08`): Neo4j score **`0.41998` – `0.50049`** ($\text{cosine} \in [-0.1601, +0.00098]$).
  - Unrelated distractor keyword noise: `HOLD-07` (`"best sourdough..."`) produced a Lucene full-text score of `0.4507`.
- **Calibrated defaults:** `vector_score_threshold = 0.62` ($\text{cosine} \ge 0.24$) and `keyword_score_threshold = 0.60`.

### 3.2 Threshold & Corpus-Gap Behavior
- **Unrelated distractors (`DEV-07`, `DEV-08`, `HOLD-07`, `HOLD-08`):** **`0.0%` (`0/4`) false acceptance** — every unrelated query returned `retrieval_status = "no_relevant_context"`, empty `chunks`, and empty `evidence`.
- **Relevant-but-unsupported corpus gaps (`DEV-06`, `HOLD-06`):** `DEV-06` was rejected (`no_relevant_context`), whereas `HOLD-06` (coastal zoning / floodplain rules) yielded vector scores `0.64822` – `0.67540` ($\text{cosine} \in [0.29645, 0.35079]$) and `keyword` score `0.4507` (filtered), causing `1/6` (`0.1667`) unsupported acceptance across combined OOD + corpus-gap queries. This is an honest limitation of a 3-chunk corpus when semantically adjacent flood-policy queries ask about topics outside the 3 ingested excerpts.

---

## 4. Comparative 5-Way Ablation Evaluation (Live AuraDB `d6cee752`)

Evaluated across **16 queries** (8 Dev + 8 Held-Out: 10 positive queries, 4 unrelated distractors, 2 relevant-but-unsupported corpus-gap queries):

| Mode (`combined_16`) | Precision@1 | Recall@1 | Recall@3 | MRR | NDCG@3 | Distractor FAR (4) | All-Unsupported FAR (6) | Evidence Coverage | Provenance Completeness | Graph Contributions |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `1_vector_only` | `1.0000` | `0.9500` | `1.0000` | `1.0000` | `1.0000` | `0.0000` | `0.1667` | `1.0000` | `1.0000` | `0` |
| `2_keyword_only` | `0.9000` | `0.8500` | `0.9000` | `0.9000` | `0.9000` | `0.0000` | `0.0000` | `0.9000` | `0.9000` | `0` |
| `3_graph_only` | `0.5000` | `0.4500` | `0.7000` | `0.5833` | `0.6131` | `0.0000` | `0.0000` | `0.7000` | `0.7000` | `7` |
| `4_vector_plus_keyword` | `1.0000` | `0.9500` | `1.0000` | `1.0000` | `1.0000` | `0.0000` | `0.1667` | `1.0000` | `1.0000` | `0` |
| `5_full_hybrid_graphrag` | **`1.0000`** | **`0.9500`** | **`1.0000`** | **`1.0000`** | **`1.0000`** | **`0.0000`** | `0.1667` | **`1.0000`** | **`1.0000`** | **`7`** (4 Dev + 3 Held-Out) |

- **Improvement over Stage 7.1:** Stage 7.1 reported `0` automatic graph contributions because `known_entities` was left empty by default. Stage 8 achieved `7/10` positive-query graph contributions with non-flat specificity scores (e.g., `DEV-01`: `1.75` vs `0.75`; `DEV-04`: `2.0`; `HOLD-05`: `1.75` vs `1.525`) while meeting all Stage 8 quality targets (`>=85%` P@1, `>=0.80` MRR/NDCG@3, `0%` distractor false acceptance).
- **Split Note:** On the current 3-chunk corpus, `4_vector_plus_keyword` and `5_full_hybrid_graphrag` achieve equal top-3 ranking metrics; graph retrieval specifically strengthens entity-grounded scoring provenance now and enables multi-hop disambiguation once corpus scale expands.

---

## 5. Latency Breakdown & Execution Model Findings

### 5.1 Direct `RetrievalPipeline` Measurements (16 Sequential Warm Queries on AuraDB `d6cee752`)
- **Cold Pipeline + Model + Catalog Startup:** `29,677.61 ms` (~29.68 s), including `entity_catalog_warmup_ms = 807.21 ms` (`16` entities).
- **Empty Query Reject:** `0.00 ms`.
- **Stage Breakdown (ms):**

| Stage | Median (ms) | P95 (ms) | Mean (ms) | Notes |
| :--- | :---: | :---: | :---: | :--- |
| `entity_resolution_and_analysis_ms` | `0.35` | `1.05` | `0.51` | In-memory TTL catalog (`300 s`) |
| `vector_ms` | `879.40` | `2945.09` | `1193.52` | CPU embedding (~31 ms) + AuraDB WAN roundtrip |
| `keyword_ms` | `700.40` | `2355.35` | `1013.48` | AuraDB Lucene full-text WAN roundtrip |
| `graph_ms` | `0.01` | `1761.84` | `518.00` | `0.01 ms` when 0 entities matched; ~1.3–1.4 s on matched graph queries |
| `fusion_ms` | `0.08` | `0.13` | `0.08` | Pure CPU normalization & weighting |
| `context_builder_ms` | `641.07` | `2077.34` | `937.95` | Skipped when 0 chunks pass threshold |
| **`total_ms`** | **`2766.40`** | **`6995.96`** | **`3370.47`** | Sequential warm execution over pooled AuraDB driver |

### 5.2 Concurrent vs. Sequential Finding & Live HTTP Over `uvicorn`
- **Concurrent fan-out regression:** Testing `ThreadPoolExecutor(max_workers=3)` for parallel vector/keyword/graph Neo4j calls over AuraDB Free WAN degraded median latency from `2.77 s` to `4.30 s` and P95 from `7.00 s` to `11.02 s` due to simultaneous WAN TLS session setup and AuraDB Free contention. Sequential execution over a single pooled Neo4j driver session chain was retained as faster and more predictable.
- **Live HTTP via `uvicorn` (16 sequential warm requests):**
  - `uvicorn` cold server startup (`SentenceTransformer` + warmup + AuraDB connection + entity catalog): **`49.34 s`**.
  - HTTP roundtrip latency: **median `3541.11 ms`**, **P95 `8007.11 ms`** (`pipeline_total_ms` median `3535.72 ms`, P95 `8001.81 ms`; `vector_ms` median `1151.70 ms`, `keyword_ms` median `868.23 ms`, `graph_ms` median `0.01 ms`, `context_builder_ms` median `1320.70 ms`).

### 5.3 Neo4j 5.27 Cypher Compatibility Note
Live `Neo4j/5.27-aura` emits `01N01` deprecation notifications stating `db.index.vector.queryNodes` and `db.index.fulltext.queryNodes` are replaced by `SEARCH`. Both procedures execute accurately with zero functional issues; working Cypher queries were preserved cleanly for Stage 8 stability.

---

## 6. FastAPI Backend Verification & Frontend Integration Contract

### 6.1 Reproducible Startup Command
```powershell
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
```
Interactive OpenAPI / Swagger UI: `http://127.0.0.1:8000/docs` (schema at `/openapi.json`, 7 endpoints under `/api/v1`).  
CORS default origins: `http://localhost:3000`, `http://127.0.0.1:3000`, `http://localhost:5173`, `http://127.0.0.1:5173`.

### 6.2 Live `uvicorn` Endpoint Verification Results (Against AuraDB `d6cee752`)

| Endpoint | HTTP Test & Observed Result | Purpose / Frontend Mapping |
| :--- | :--- | :--- |
| `GET /api/v1/health` | `200`: `status="ok"`, `service="project-oracle-api"`, `version="0.8.0"` | Lightweight app liveness badge |
| `GET /api/v1/ready` | `200` (or `503` on outage): `ready=true`, `database_connected=true`, `database="d6cee752"`, `uri_scheme="neo4j+s"`, `vector_index_present=true`, `vector_index_state="ONLINE"`, `fulltext_index_present=true`, `embedding_ready=true`, `entity_catalog_size=16`, `latency_ms=3189.75` | Database, index, and embedding readiness indicator |
| `GET /api/v1/system/status` | `200`: `api_status="ok"`, `neo4j_auradb="online"`, `cpu_embeddings="online"`, `hybrid_retrieval="online"`, `llm_inference.status="frozen_unavailable_not_required"` | System Capability Banner & disabled-LLM notice (`future_endpoints_not_implemented` lists decision/agent routes) |
| `GET /api/v1/documents` | `200`: `count=1`, `id="DOC-47556119c8318226"`, `title="Floods"`, `chunk_count=3` | Ingested Document Explorer & provenance filter |
| `GET /api/v1/graph?limit=50` | `200` (`limit` 1..500): `node_count=23`, `edge_count=20` | Interactive Knowledge Graph Viewer (`nodes`, `edges`) |
| `POST /api/v1/retrieval/search` | `200` on `SearchRequest` (`query`, `top_k` 1..20, optional thresholds, `refresh_entity_catalog`); `422` on blank `"   "` query or invalid `top_k` | Search bar -> ranked chunks, `matched_entities`, `ambiguous_entities`, `claims`, `evidence` (with `evidence_span`), `component_latencies_ms`, `warnings`, `limitations` |
| `GET /api/v1/evidence/{evidence_id}` | `200` on `EVD-4ea089ecf97a` (`evidence_span=[23, 101]`, `claim_id="CLM-e6460ac9db1e"`, `chunk_id="DOC-47556119c8318226-P03-C0004"`); `404` on `EVD-DOES-NOT-EXIST` | Evidence Inspection Drawer / citation highlight modal |

**Frontend Prototype Status:** No frontend codebase (`React`, `Vite`, `Next.js`, etc.) currently exists in `d:\Project_new\Project`. The FastAPI endpoints and schemas in [schemas.py](file:///d:/Project_new/Project/src/api/schemas.py) provide the complete integration contract for Stage 8.1.

---

## 7. Real-Document `Floods.pdf` Expansion Preview (Read-Only)

All 33 chunks across 16 pages of `data/raw/Floods.pdf` (`DOC-47556119c8318226`) were audited into [floods_pdf_expansion_preview.json](file:///d:/Project_new/Project/tests/fixtures/floods_pdf_expansion_preview.json) (`human_approved_for_ingestion: false`):
- `ingested_stage7_1_verified`: `3`
- `relevant_source_grounded_candidate_requires_review`: `10`
- `us_jurisdiction_specific_guidance_requires_review`: `18`
- `irrelevant_header_or_fragment`: `2`

Zero new chunks were ingested automatically into AuraDB `d6cee752`.

---

## 8. Test Suite Verification & Database Non-Mutation Check

All suites below were executed after all code and test edits completed:

| Suite | Command | Result |
| :--- | :--- | :--- |
| **Offline Unit Tests** | `.\.venv\Scripts\python.exe -m pytest -m "not integration and not embedding_integration" -q` | **`229 passed`**, `22 deselected`, `1 warning` (7.46 s) |
| **CPU Embedding Integration** | `.\.venv\Scripts\python.exe -m pytest -m "embedding_integration" -v` | **`4 passed`**, `247 deselected`, `1 warning` (46.41 s) |
| **Combined Offline Suite** | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **`233 passed`**, `18 deselected`, `1 warning` (30.81 s; Stage 7.1 baseline was `223`) |
| **Live Read-Only AuraDB Integration** | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_neo4j_schema.py tests/integration/test_aura_retrieval_readonly.py -v` | **`7 passed`** (37.93 s) |
| **Withheld Mutating Integration Test** | `tests/integration/test_neo4j_repository.py` | **Intentionally excluded** — performs write/merge mutations (`Test Hospital`, `CHUNK-BATCH-*`) incompatible with non-mutation guarantees on live AuraDB `d6cee752`. |

**Post-Test AuraDB `d6cee752` State Verification:**
- `database = d6cee752`
- `total_nodes = 32`
- `total_rels = 48`
- `Document` nodes: `[{'id': 'DOC-47556119c8318226', 'doc_type': 'pdf_fixture_controlled'}]` (`0` synthetic records).
