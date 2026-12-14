# Project Oracle — Stage 7: Database Service Integration & Controlled Knowledge Graph Population Report

**Date:** 2026-12-03  
**Verified Baseline:** Stage 6 (`201` offline tests + CPU `all-MiniLM-L6-v2` verified) → Expanded in Stage 7 (`223` offline tests + `2` live read-only Neo4j connection tests passed).  
**Safety & Governance Honored:** Zero unauthorized Neo4j writes, zero schema mutations, zero service/OS modifications, zero credentials exposed, zero LLM/Colab changes, zero frontend replacement, zero unapproved Git commits/pushes.

---

## Final Verdict

> **A. CONTROLLED KNOWLEDGE GRAPH INGESTION VERIFIED — READY FOR FULL GRAPHRAG VALIDATION.**

**Evidence-Based Justification (Updated by Stage 7.1 on AuraDB Free `d6cee752`):**
1. **Live Encrypted Cloud Database Verified:** Connected cleanly over `neo4j+s://d6cee752.databases.neo4j.io` (`database = d6cee752`, `Neo4j/5.27-aura` Enterprise, Bolt `6.0`, TLS-encrypted, **zero Neo4j Desktop dependency**).
2. **All 15 Schema Objects Initialized & `ONLINE`:** Applied `apply_schema(conn, settings)` cleanly against `d6cee752`: `11` uniqueness constraints, `2` chunk range indexes, `chunk_text_index` (`FULLTEXT`), and `chunk_embedding` (`VECTOR`, `384`, `COSINE`, `ONLINE`). `DatabaseLifecycleManager.health()` confirmed `connected = True, ready = True`.
3. **Controlled Real-Document Ingestion & Idempotency Verified:** Because AuraDB Free exposes a single database (`d6cee752`) and existing `src/retrieval/` queries do not filter synthetic tags, **only `real_document` fixtures (`DOC-47556119c8318226`, `3` chunks from `data/raw/Floods.pdf`)** were ingested (`0` synthetic nodes). Repeated ingestion (`Run 1` == `Run 2`) confirmed strict idempotency (`32` total nodes, `48` relationships, all `3` chunks with finite `384`-D unit-norm `1.0` embeddings, `0` dangling references).
4. **Live Hybrid Retrieval & Regression Baseline Passed:** `VectorRetriever`, `KeywordRetriever`, `GraphRetriever`, `ResultFusionEngine`, `ContextBuilder`, `RetrievalPipeline`, and `GraphReadService` all executed against live AuraDB `d6cee752` with zero LLM calls, alongside `223` offline tests and `4` non-destructive live AuraDB connection/schema tests passing.

---

## 1. Targeted Database Inspection & Connectivity Diagnosis (Tasks A & B)

### 1.1 Host & DBMS Environment (Read-Only Observations)

| Item | Verified Finding |
| :--- | :--- |
| Installation manager | Neo4j Desktop 2 (`%LOCALAPPDATA%\Programs\Neo4j Desktop 2\Neo4j Desktop 2.exe`) |
| Managed DBMS instance | `C:\Users\Vishnu R\.Neo4jDesktop2\Data\dbmss\dbms-dc8f6b32-3c5a-4ff1-a58e-11354eca7e04` (Display name: `oracle`) |
| Neo4j version & edition | **`Neo4j/2026.07.1` Enterprise Edition** (Bolt protocol `6.0`, Cypher `5` / `25`) |
| Bundled JVM runtime | `C:\Users\Vishnu R\.Neo4jDesktop2\Cache\runtime\zulu21.50.19-ca-jre21.0.11-win_x64` (`java.exe`) |
| Windows services / Docker | No Neo4j Windows service registered (`neo4j-relate-dbms-dc8f6b32-3c5a-4ff1-a58e-11354eca7e04` configured in `neo4j.conf`, not installed); Docker not installed |
| Configured URI & DB (`.env`) | `neo4j://127.0.0.1:7687`, `database = neo4j`, `dbms.security.auth_enabled=true` |
| Ports (from `neo4j.log`) | Bolt `localhost:7687`, Bolt (Routing) `localhost:7688`, HTTP `localhost:7474`, HTTPS disabled |
| Existing databases | `neo4j` (`1.4 MiB`, default, `online`, `1` node: `(:Project {name: "Project Oracle"})`, `0` relationships), `system` (`1.82 MiB`, `online`) |

### 1.2 Confirmed Root Cause of `"Unable to retrieve routing information"`

- **Before DBMS start (`18:04:10 IST`):** `127.0.0.1:7687` had no listening socket (`TCP ConnectionRefusedError: [WinError 10061]`). Because `.env` uses the `neo4j://` routing URI scheme, the Neo4j Python driver `6.2.0` attempts to fetch the routing table from `127.0.0.1:7687` before running queries and surfaces the TCP refusal as `ServiceUnavailable: Unable to retrieve routing information`. A simultaneous direct `bolt://127.0.0.1:7687` probe returned `WinError 10061`, confirming the issue was a **stopped DBMS process**—**not** invalid credentials, **not** wrong host/port, and **not** TLS misconfiguration.
- **After DBMS start (`18:04:49 IST`):** Both `neo4j://127.0.0.1:7687` and `bolt://127.0.0.1:7687` connected cleanly (`Driver verify_connectivity: SUCCESS`) with existing `.env` credentials.

---

## 2. Zero-Cost Database Service Lifecycle Recommendation (Task C)

All options below use the **existing** local installation at **zero cost** and preserve existing `data\databases\neo4j` contents (no service registration or OS startup modification has been performed without approval):

| Option | Automated Operation Without Opening Neo4j Desktop? | Elevation Required? | Assessment |
| :--- | :---: | :---: | :--- |
| **Option 1 (Recommended): Register Existing DBMS as Windows Service** | **Yes** (`Automatic` Windows service startup) | 1-time Admin UAC | Uses existing `dbms-dc8f6b32-...` and `neo4j.conf` (`server.windows_service_name=neo4j-relate-dbms-dc8f6b32-3c5a-4ff1-a58e-11354eca7e04`). Zero data migration. Python backend connects automatically on boot with zero Desktop GUI. *(Stop DBMS inside Desktop once before registering.)* |
| **Option 2 (Zero Admin Alternative): Launcher Subprocess Lifecycle** | **Yes** (starts detached via Python/PowerShell launcher) | **None** | Set `JAVA_HOME` to bundled Zulu 21 JRE + `NEO4J_HOME` to existing DBMS path, and run `neo4j.bat start` only if Bolt port `7687` fails health check. Verified with `neo4j.bat status` (`exit=3` when Desktop-owned PID isn't tracked in PID file, so launcher checks Bolt readiness via `DatabaseLifecycleManager.health()`, never PID files alone). |
| Option 3: Standalone Community Edition / Docker / AuraDB Free | Yes / Cloud | Yes / Network | Unnecessary & more disruptive: Enterprise `2026.07.1` is already installed locally (and supports isolated multi-database testing), whereas Docker is not installed and AuraDB Free pauses when idle. |

**Exact Commands Requiring 1-Time Admin Authorization (Option 1 — NOT Executed):**
```powershell
# 1. Stop 'oracle' in Neo4j Desktop 2 so Desktop does not hold store_lock
# 2. From an Elevated (Administrator) PowerShell:
$env:JAVA_HOME = "C:\Users\Vishnu R\.Neo4jDesktop2\Cache\runtime\zulu21.50.19-ca-jre21.0.11-win_x64"
$env:NEO4J_HOME = "C:\Users\Vishnu R\.Neo4jDesktop2\Data\dbmss\dbms-dc8f6b32-3c5a-4ff1-a58e-11354eca7e04"
& "$env:NEO4J_HOME\bin\neo4j.bat" windows-service install
& "$env:NEO4J_HOME\bin\neo4j.bat" windows-service start
```

---

## 3. Application Connection Lifecycle & Health Interface (Task D)

Implemented in [connection.py](file:///d:/Project_new/Project/src/knowledge_graph/connection.py), [__init__.py](file:///d:/Project_new/Project/src/knowledge_graph/__init__.py), and [settings.py](file:///d:/Project_new/Project/src/config/settings.py):

- **Configuration-Driven Pooling & Timeouts (`Settings` / `.env.example`):** `neo4j_connection_timeout_seconds=10.0`, `neo4j_connection_acquisition_timeout_seconds=15.0`, `neo4j_max_connection_pool_size=50`, `neo4j_max_connection_lifetime_seconds=3600`, `neo4j_connect_retries=2`, `neo4j_retry_backoff_seconds=0.5`.
- **Shared Driver Singleton (`DatabaseLifecycleManager`):** Reuses one `Neo4jConnection` and driver pool across backend requests (`startup()`, `get_connection()`, `health()`, `shutdown()`), designed directly for FastAPI lifespan hooks.
- **Bounded Retry & Sanitized Diagnostics:** Retries transient `ServiceUnavailable` / `SessionExpired` errors with exponential backoff; fails fast (zero retries) on `AuthError`; classifies errors into `DatabaseFailureCategory` (`CONNECTION_REFUSED_OR_STOPPED`, `ROUTING_UNAVAILABLE`, `AUTHENTICATION_FAILED`, `TLS_HANDSHAKE_ERROR`, `TIMEOUT`, `DATABASE_NOT_FOUND`); and scrubs passwords/sensitive hosts before logging or raising.
- **Live Read-Only Health Check (`DatabaseHealthStatus`):** Observed against live `Neo4j/2026.07.1`:
  - `connected: true`, `ready: false`, `database: "neo4j"`, `latency_ms: 435.79`, `server_agent: "Neo4j/2026.07.1"`, `vector_index_present: false`, `fulltext_index_present: false`, `message: "connected, but required vector index 'chunk_embedding' is missing or offline"`.

---

## 4. Live Schema & Vector Index Verification (Task E)

Read-only inspection of live database `neo4j` against [schema.py](file:///d:/Project_new/Project/src/knowledge_graph/schema.py):

| Schema Element | Target Spec (`schema.py`) | Live `neo4j` State | Migration Action Required |
| :--- | :--- | :---: | :--- |
| Core entity & doc uniqueness constraints (`8`) | `Document`, `Chunk`, `Zone`, `Risk`, `Infrastructure`, `Mitigation`, `Budget`, `Policy` `.id` | **PRESENT (`ONLINE`)** | None (keep `IF NOT EXISTS`) |
| Stage 2 uniqueness constraints (`3`) | `claim_id_unique`, `evidence_id_unique`, `project_id_unique` | **MISSING** | Additive `CREATE CONSTRAINT ... IF NOT EXISTS` |
| Chunk range indexes (`2`) | `chunk_document_id_index`, `chunk_page_index` | **MISSING** | Additive `CREATE INDEX ... IF NOT EXISTS` |
| Full-text search index (`1`) | `chunk_text_index` (`FULLTEXT` on `Chunk(text)`) | **MISSING** | Additive `CREATE FULLTEXT INDEX ... IF NOT EXISTS` |
| Vector index (`1`) | `chunk_embedding` (`VECTOR` on `(c:Chunk) ON (c.embedding)`, `384`, `'cosine'`) | **MISSING** | Additive `CREATE VECTOR INDEX ... IF NOT EXISTS` |

- **Existing Data Note:** Existing `(:Project {name: "Project Oracle"})` has no `id` property, so adding `CONSTRAINT project_id_unique IF NOT EXISTS FOR (n:Project) REQUIRE n.id IS UNIQUE` is safe and non-destructive (Neo4j uniqueness constraints permit nodes lacking the `id` property unless `IS NOT NULL` is added).
- **Zero Automatic Changes Executed:** Neither `neo4j` nor an isolated DB was altered.

---

## 5. Reviewed Knowledge Fixtures & Controlled Ingestion (Tasks F, G & H)

### 5.1 Reviewed Seed Dataset ([flood_controlled_kg_seed.json](file:///d:/Project_new/Project/tests/fixtures/flood_controlled_kg_seed.json))

- **`real_document` (`data/raw/Floods.pdf`, `DOC-47556119c8318226`):** `3` chunks (`P03-C0004`, `P04-C0006`, `P10-C0017`) with verified SHA-256 hashes, verbatim `evidence_quote` substrings, and exact `[start_char, end_char]` spans.
- **`synthetic_test_scenario` (`DOC-SYNTH-STAGE7-001`):** `3` explicitly labeled synthetic records (`synthetic_policy_mitigation_ward7`, `synthetic_project_ward12`, `synthetic_weather_only_abstention`). Synthetic Ward 7/Ward 12 entries are never marked as real municipal data, and Ward 12's estimated cost (`INR 25 lakh`) for a proposed project is **not** modeled as an approved `FUNDS`/`ALLOCATES` relationship.
- **Review Status Discipline:** All entries carry `human_approved_for_production: false` and `review_status: "candidate_reviewed_for_stage7_test"`.

### 5.2 Deterministic Replay & Explicit Execution Mode Guard ([fixture_provider.py](file:///d:/Project_new/Project/src/extraction/fixture_provider.py))

- `FixtureReplayLLMProvider(LLMProvider)` sets `is_deterministic_fixture_provider = True`, rejects unseen text without fabrication (`LLMProviderError`), blocks `generate_completion()`, records `is_live_llm = False` telemetry, and validates all payloads through `DocumentExtractionSchema`.
- [settings.py](file:///d:/Project_new/Project/src/config/settings.py) and `create_llm_provider()` in [llm.py](file:///d:/Project_new/Project/src/extraction/llm.py) default `extraction_mode = "live"` and reject `llm_provider = "fixture_replay"` unless `extraction_mode = "fixture_replay"` AND a valid `fixture_seed_path` are both explicitly configured.

### 5.3 Executed Controlled Dry-Run Results ([controlled.py](file:///d:/Project_new/Project/src/ingestion/controlled.py) — Zero Neo4j Writes)

Executed with real CPU `sentence-transformers/all-MiniLM-L6-v2` embeddings + `ExtractionPipeline(enforce_quality_gate=True)`:

| Dry-Run Metric | Observed Output |
| :--- | :--- |
| Documents prepared | `2` (`DOC-47556119c8318226` `real_document`, `DOC-SYNTH-STAGE7-001` `synthetic_test_scenario`) |
| Chunks & CPU embeddings verified | `6 / 6` chunks (`384`-D, all finite, `min_l2_norm = 1.0`, `max_l2_norm = 1.0`) |
| Quality-gate outcomes | `5` `ACCEPTED + VALID_NON_EMPTY`, `1` `ACCEPTED + LEGITIMATE_ABSTENTION`, `0` quarantined, `100%` provenance complete |
| Deduplicated entities (`27` unique from `33` mentions) | `Zone: 6`, `Risk: 4`, `Infrastructure: 10`, `Mitigation: 2`, `Budget: 2`, `Policy: 2`, `Project: 1` *(all 7 ontology labels covered)* |
| Proposed domain relationships (`10`) | `HAS_RISK: 4`, `AFFECTS: 2`, `ADDRESSES: 1`, `FUNDS: 1`, `REGULATES: 1`, `REQUIRES: 1` |
| Proposed claims, evidence & provenance edges | `9` `Claim` nodes, `9` `Evidence` nodes, `6` `CONTAINS`, `33` `MENTIONS`, `9` `SUPPORTED_BY`, `9` `DERIVED_FROM`, `9` `ABOUT` |

### 5.4 Pre-Write Isolation & Authorization Plan (For Developer Sign-Off)

Because Neo4j `2026.07.1` is **Enterprise Edition**, isolated multi-database testing is supported natively without touching the default `neo4j` database (`(:Project {name: "Project Oracle"})`):

1. **Create Isolated Test Database:** `CREATE DATABASE oracle_stage7_test IF NOT EXISTS WAIT` (leaves `neo4j` untouched).
2. **Apply Idempotent Schema on `oracle_stage7_test`:** Call `apply_schema(conn, settings)` with `settings.neo4j_database = "oracle_stage7_test"` and verify `DatabaseLifecycleManager.health(database="oracle_stage7_test")` reports `connected=True, ready=True, vector_index_state="ONLINE"`.
3. **Execute Controlled Write & Repeated-Ingestion Idempotency Check:** Call `ControlledIngestionService.execute_controlled_write(..., expected_database="oracle_stage7_test", allow_writes=True)` twice and verify exact node/relationship counts, provenance chains, and zero duplicate nodes.
4. **Execute Task I Live Hybrid Retrieval Smoke Test:** Run `RetrievalPipeline.retrieve(...)` (`VectorRetriever`, `KeywordRetriever`, `GraphRetriever`, `ResultFusionEngine`, `ContextBuilder`) on `oracle_stage7_test` with source-grounded flood queries and empty/unrelated negative queries.

---

## 6. Hybrid Retrieval Smoke-Test Readiness (Task I)

- **Status:** Prepared and contract-verified offline; **live execution pending** developer authorization to populate an isolated database (`oracle_stage7_test`) with `chunk_embedding` (`VECTOR`) and `chunk_text_index` (`FULLTEXT`). No live Neo4j writes or retrieval queries against unindexed data were fabricated.

---

## 7. Frontend Integration Contract (Task J)

All Neo4j credentials stay strictly inside backend `Settings` / `DatabaseLifecycleManager`. Future FastAPI endpoints consume existing backend services:

| Capability | Status | Reusable Python Method / Service | Proposed FastAPI Route |
| :--- | :---: | :--- | :--- |
| System liveness & DB readiness | **Implemented** | `DatabaseLifecycleManager.health()` / `Neo4jConnection.check_health()` → `DatabaseHealthStatus.to_dict()` | `GET /api/v1/health`, `GET /api/v1/ready` |
| Document listing & chunk counts | **Implemented** | `GraphReadService.list_documents()` | `GET /api/v1/documents` |
| Knowledge graph nodes & edges slice | **Implemented** | `GraphReadService.get_graph_snapshot(limit=...)` | `GET /api/v1/graph` |
| Hybrid search + provenance evidence | **Implemented (RetrievalPipeline)** | `RetrievalPipeline.retrieve(query, top_k)` → `RetrievedContext` | `POST /api/v1/retrieval/search` |
| Entity/Claim direct inspection | **Implemented (Repository)** | `KnowledgeGraphRepository.find_entity()`, `find_relationships()`, `get_chunks_for_document()` | `GET /api/v1/entities/{id}` |
| Controlled dry-run & ingestion preview | **Implemented** | `ControlledIngestionService.prepare_dry_run()` → `DryRunIngestionReport.to_dict()` | `POST /api/v1/ingestion/dry-run` |
| Decision-support & agent execution status | **Future (Phase 8+)** | Placeholder interface behind `LLMProvider` + `RetrievalPipeline` *(not yet implemented)* | `POST /api/v1/decisions/query`, `GET /api/v1/agents/runs/{run_id}` |

---

## 8. Regression Testing & Stage 6 Metric Review (Task K)

### 8.1 Stage 6 Semantic Ranking Metric Review

Review of the Stage 6 semantic retrieval metrics without altering labels or scores:
- **`Precision@1 = 0.8000` (accurate) vs `Precision@3 = 0.5333` & `Recall@1 = 0.4000` (multi-relevant denominator artifact):** When `9` of `10` queries have `|R| = 2` relevant passages, `Recall@1` is mathematically capped at `1/2 = 0.50` even for a perfect rank-1 hit, and `Precision@3` is capped at `2/3 = 0.6667`. Future benchmarks should report **R-Precision** and **NDCG@K** alongside `Precision@1` and `MRR`.
- **`MRR = 0.9000` limitation:** `MRR` evaluates only the rank of the **first** relevant passage and ignores whether the second relevant passage (`P04`, `P06`, `P12`) slips behind another subtopic. Reporting **MAP** or **Recall@R** complements `MRR`.
- **`ranking_consistency_rate = 1.0000`:** In Stage 6 this measured exact repeated-run determinism (`order1 == order2`); pairing it with **cross-paraphrase Kendall/Spearman rank stability** across semantically equivalent queries will better test robustness as the corpus scales.

### 8.2 Actual Stage 7 Test Results

| Suite | Command | Result | Deselected / Scope Notes |
| :--- | :--- | :--- | :--- |
| Mocked Unit & Regression Tests | `.\.venv\Scripts\python.exe -m pytest -m "not integration and not embedding_integration" -q` | **`219 passed, 19 deselected in 3.84s`** | Excludes `15` Neo4j integration + `4` CPU model integration tests (+22 new Stage 7 tests). |
| Real CPU Embedding Integration | `.\.venv\Scripts\python.exe -m pytest -m "embedding_integration" -v` | **`4 passed, 234 deselected in 18.03s`** | Validates live CPU `all-MiniLM-L6-v2` without LLM or Neo4j. |
| Combined Offline Baseline | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **`223 passed, 15 deselected in 18.70s`** | Preserves & extends the Stage 6 `201`-test offline baseline. |
| Live Read-Only Neo4j Connection | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py -v` | **`2 passed in 0.50s`** | Read-only (`RETURN 1`, `RETURN 42`) against live `Neo4j/2026.07.1`. |
| Live Mutating Neo4j Schema/Repo (`13` tests) | `tests/integration/test_neo4j_schema.py`, `test_neo4j_repository.py` | **Not executed (0 writes)** | Deliberately withheld pending isolated DB / schema authorization. |

---

## 9. Single Immediate Next Task

**Stage 8 — Full GraphRAG Validation & Backend API Readiness:** Expand real `Floods.pdf` controlled/reviewed coverage, pass `known_entities` into `RetrievalPipeline`'s `QueryAnalyzer`, calibrate a minimum vector similarity threshold so out-of-domain queries abstain gracefully, modernize deprecated `db.index.*.queryNodes` Cypher calls if targeting Cypher 25, and expose `DatabaseLifecycleManager`, `GraphReadService`, and `RetrievalPipeline` via FastAPI endpoints for the existing frontend prototype.

---

## 10. Stage 7.1 — AuraDB Free (`d6cee752`) Live Integration, Schema, Ingestion & Retrieval Results

**Timestamp:** 2026-12-03 19:49 IST | **Instance:** `d6cee752` (`neo4j+s://d6cee752.databases.neo4j.io`) | **Database:** `d6cee752` | **Neo4j Desktop:** Not required

### 10.1 Verified Configuration & Live Pre-Mutation Check

| Check | Result | Verified Evidence |
| :--- | :---: | :--- |
| `.env` Git tracking & ignore | **PASS** | `git ls-files .env` empty; `.gitignore:13` ignores `.env` |
| Target URI & database | **PASS** | `NEO4J_URI = neo4j+s://d6cee752.databases.neo4j.io`, `NEO4J_DATABASE = d6cee752` (`targets_auradb_cloud = True`, `targets_localhost = False`, zero credentials exposed) |
| Server version & edition | **PASS** | `Neo4j/5.27-aura` (Enterprise, AuraDB Free tier, Bolt protocol `6.0`) |
| Pre-mutation read-only check | **PASS** | `RETURN 1 AS connected -> 1`, `nodes = 0`, `relationships = 0`, `existing_constraints = 0`, `missing_schema_items = 15` |

### 10.2 Additive Schema Initialization & Live Health (`15 / 15` Applied)

All `15` additive `IF NOT EXISTS` statements from [schema.py](file:///d:/Project_new/Project/src/knowledge_graph/schema.py) applied cleanly to `d6cee752`:
- **`11` Uniqueness Constraints (`ONLINE`):** `document_id_unique`, `chunk_id_unique`, `zone_id_unique`, `risk_id_unique`, `infrastructure_id_unique`, `mitigation_id_unique`, `budget_id_unique`, `policy_id_unique`, `claim_id_unique`, `evidence_id_unique`, `project_id_unique`.
- **`2` Range Indexes (`ONLINE`):** `chunk_document_id_index`, `chunk_page_index`.
- **`chunk_text_index` (`FULLTEXT`, `ONLINE`):** Node label `Chunk`, property `text`, analyzer `standard-no-stop-words`.
- **`chunk_embedding` (`VECTOR`, `ONLINE`):** Node label `Chunk`, property `embedding`, `vector.dimensions: 384`, `vector.similarity_function: COSINE`, HNSW (`m=16`, `ef_construction=100`).
- **Live Readiness Check (`DatabaseLifecycleManager.health()`):** `connected = True`, `ready = True`, `latency_ms = 840.2 ms`, `vector_index_present = True`, `vector_index_state = "ONLINE"`, `fulltext_index_present = True`.

### 10.3 Controlled Real-Document Ingestion & Idempotency Verification

- **Isolation Policy Honored:** Because AuraDB Free supports a single user database (`d6cee752`) and existing unmodified `src/retrieval/` Cypher queries do not filter `is_synthetic`, `ControlledIngestionService` executed with **`include_synthetic=False`** (`real_document` fixtures from `data/raw/Floods.pdf` only). Synthetic scenarios (`DOC-SYNTH-STAGE7-001`) remain confined to offline unit/dry-run verification with **zero synthetic nodes** persisted to AuraDB (`synthetic_docs_count = 0`).
- **Ingested Real-Document Counts (`Run 1 == Run 2`, `idempotent = True`):**
  - `32` total nodes: `Document: 1` (`DOC-47556119c8318226`), `Chunk: 3` (`P03-C0004`, `P04-C0006`, `P10-C0017`), `Infrastructure: 8`, `Claim: 6`, `Evidence: 6`, `Zone: 4`, `Risk: 2`, `Mitigation: 1`, `Policy: 1`.
  - `48` total relationships: `MENTIONS: 22`, `SUPPORTED_BY: 6`, `ABOUT: 6`, `DERIVED_FROM: 6`, `CONTAINS: 3`, `HAS_RISK: 3`, `AFFECTS: 2`.
  - **Stored Embeddings Verified:** All `3` `Chunk` nodes hold `384`-D finite embeddings with exact `l2_norm = 1.0`.
  - **Referential Integrity Verified:** `claims_without_evidence = 0`, `evidence_without_chunk = 0`, `claims_without_about_entity = 0`, `chunks_without_document = 0`.
- **`GraphReadService` Live Output:** `list_documents()` returned `[DOC-47556119c8318226, title="Floods", chunk_count=3]`; `get_graph_snapshot(limit=100)` returned `23` domain/doc/claim nodes and `20` edges.

### 10.4 Live Hybrid Retrieval Smoke Tests (`0` Live LLM Calls)

Executed live against AuraDB `d6cee752` using CPU `all-MiniLM-L6-v2` embeddings, `VectorRetriever`, `KeywordRetriever`, `GraphRetriever`, `ResultFusionEngine`, `ContextBuilder`, and `RetrievalPipeline`:

| Query | Vector Top-1 (Cosine) | Keyword Top-1 | Graph Top-1 (With Known Entities) | Fused Top-1 (Score / Sources) | Pipeline Status / Latency |
| :--- | :--- | :--- | :--- | :--- | :--- |
| *"Why do densely populated urban areas and storm drains suffer flash floods?"* | `P04-C0006` (`0.8402`) | `P04-C0006` (`2.2385`) | `P03/P04/P10` (`1.0`) | `P04-C0006` (`1.0`, `[graph, keyword, vector]`) | `success` (`5200.7 ms` incl. first load; `1120 ms` warm) |
| *"What happens when underpasses fill with floodwater compared to adjacent roads?"* | `P04-C0006` (`0.7757`) vs `P03-C0004` (`0.7617`) | `P03-C0004` (`1.3457`) vs `P04-C0006` (`0.2773`) | `P03/P04/P10` (`1.0`) | **`P03-C0004`** (`0.9504`, `[graph, keyword, vector]`) | `success` (`3265.0 ms`; exact page 3 underpass claim cited!) |
| *"How does flood insurance work under the National Flood Insurance Program?"* | `P10-C0017` (`0.8078`) | `P10-C0017` (`3.052`) | `[]` | `P10-C0017` (`0.70`, `[keyword, vector]`) | `success` (`1120.0 ms`; exact NFIP claim cited!) |
| *"Classical violin symphony orchestra concert repertoire schedule"* *(Distractor)* | `P10-C0017` (`0.4967`) | **`[]` (`0` hits)** | **`[]` (`0` hits)** | `P10-C0017` (`0.50`, `[vector]`) | `success` *(no cosine threshold yet; Stage 8 improvement)* |
| `""` *(Empty query)* | `0` hits | `0` hits | `0` hits | `0` hits | `no_relevant_context` (`0.72 ms`) |

**Honest Smoke-Test Observations & Limitations for Stage 8:**
1. Hybrid fusion tangibly improved ranking on Query 2: vector search slightly favored `P04-C0006` (`0.7757` vs `0.7617`), while full-text keyword matching (`1.3457`) promoted `P03-C0004` (containing the exact verbatim claim on underpasses vs adjacent roadways) to Rank 1 (`0.9504`).
2. `RetrievalPipeline.__init__` initializes `QueryAnalyzer()` without `known_entities`, so `GraphRetriever` returned `0` hits in `default_pipeline` vs active hits when `known_entities` was supplied from Neo4j.
3. Because Neo4j `CALL db.index.vector.queryNodes` always returns up to `top_k` nearest chunks regardless of similarity magnitude (`0.4967` on an unrelated violin query vs `0.8078`–`0.8402` on flood queries), Stage 8 should add a calibrated minimum cosine threshold before context expansion.
4. `Neo4j/5.27-aura` logs deprecation warnings (`db.index.vector.queryNodes` / `db.index.fulltext.queryNodes` replaced by `SEARCH` in newer Cypher); queries remain fully functional on `5.27-aura`.
5. This 3-chunk real-document smoke test validates end-to-end AuraDB connectivity, index execution, provenance expansion (`16` entities, `5` rels, `6` claims, `6` evidence quotes), and zero LLM dependence; it does not substitute for full multi-document GraphRAG benchmarking in Stage 8.

### 10.5 Stage 7.1 Final Regression & Live Verification Results

| Test Suite | Command | Actual Result | Notes / Scope |
| :--- | :--- | :--- | :--- |
| Mocked Unit Tests | `.\.venv\Scripts\python.exe -m pytest -m "not integration and not embedding_integration" -q` | **`219 passed, 19 deselected in 4.79s`** | Zero DB / zero model weights |
| Real CPU Embedding Integration | `.\.venv\Scripts\python.exe -m pytest -m "embedding_integration" -v` | **`4 passed, 234 deselected in 24.98s`** | CPU `all-MiniLM-L6-v2` live checks |
| Combined Offline Suite | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **`223 passed, 15 deselected in 25.13s`** | Stage 6+7 offline baseline intact |
| Non-Destructive Live AuraDB Tests | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_neo4j_schema.py -v` | **`4 passed in 9.37s`** | Read-only connection + idempotent schema on `d6cee752` |
| Write-Mutating Repo Integration (`11` tests) | `tests/integration/test_neo4j_repository.py` | **Withheld intentionally** | Prevents `Test Hospital` / `CHUNK-BATCH-*` test records from polluting single-DB AuraDB `d6cee752` |


