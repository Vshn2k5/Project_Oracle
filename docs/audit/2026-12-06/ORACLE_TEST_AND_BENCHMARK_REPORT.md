# Project Oracle — Test & Benchmark Report

> **Audit Date:** `2026-12-06` | **Database:** Live Neo4j AuraDB Free (`d6cee752`, `32` nodes, `48` rels) | **LLM State:** Frozen / Offline

---

## 1. Automated Test Suite Results (Executed 2026-12-06)

### 1.1 Summary Totals

| Repository / Suite | Discovered | Executed | Passed | Failed | Skipped | Withheld | Duration | Line Coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Project` Offline Suite (`-m "not integration"`) | 263 | 245 | **245** | 0 | 0 | 18 deselected | `109.57 s` | `null` (`pytest-cov` absent) |
| `Project` Live Read-Only Integration | 7 | 7 | **7** | 0 | 0 | 0 | `51.18 s` | `null` |
| `Project` Mutating Integration (`test_neo4j_repository.py`) | 11 | 0 | — | — | — | **11** (live DB protection) | — | — |
| `ORACLE-Dataset` Preparation Suite | 3 | 3 | **3** | 0 | 0 | 0 | `35.02 s` | `null` |
| **Combined Verified Total** | **266*** | **255** | **255** | **0** | **0** | **11** | **`195.77 s`** | **`null`** |

*\*263 collected in `Project` (`245` non-integration + `7` read-only integration + `11` withheld mutating integration) + `3` in `ORACLE-Dataset` = `266` total.*

### 1.2 Per-File Test Classification & Counts (`Project/tests/` & `ORACLE-Dataset/tests/`)

| File | Category | Count | Reliance on Mocks | Key Limitation |
|---|---|---:|---|---|
| `tests/test_settings.py` | Unit (Config) | 16 | Env isolation | Covers `Settings`, misses domain-pack config |
| `tests/test_models.py` | Unit (Models) | 12 | Pure dataclasses | Tests unused `AgentResult`/`VerificationResult` schemas only as shapes |
| `tests/test_pdf_reader.py` | Unit (Ingestion) | 8 | Real `Floods.pdf` / synthetic PDF | No corrupted/encrypted large-PDF stress cases |
| `tests/test_text_cleaner.py` | Unit (Ingestion) | 10 | Text fixtures | Does not test legacy Malayalam font decoding |
| `tests/test_chunker.py` | Unit (Ingestion) | 15 | Synthetic/page inputs | Does not cover table-splitting edge cases |
| `tests/test_foundational_storage_and_ingestion.py` | Component (Dataset/Storage) | 9 | Cross-repo import | Exercises chunking optimization & manifest contracts |
| `tests/test_embeddings.py` | Unit (Embeddings) | 24 | Mocked SentenceTransformer | Real CPU model isolated to `test_embedding_integration.py` |
| `tests/test_embedding_integration.py` | Integration (Real CPU Model) | 4 | **Real** `all-MiniLM-L6-v2` | No batch memory benchmark inside pytest |
| `tests/test_schema.py` | Unit (KG Schema) | 10 | Mocked Neo4j connection | Verifies 15 additive statements & naming |
| `tests/test_connection_lifecycle.py` | Unit (DB Lifecycle) | 8 | Mocked Neo4j driver | Did not catch `43.0s` `EntityResolver` retry stall (`ISS-015`) |
| `tests/test_repository.py` | Unit (KG Repository) | 19 | Mocked Neo4j session | Cypher semantics mocked, not executed against live Neo4j |
| `tests/test_extraction.py` | Unit (Extraction) | 5 | Mock LLM | — |
| `tests/test_openai_compatible_llm.py` | Unit (LLM Client) | 20 | `httpx.MockTransport` | No live vLLM HTTP connection verified |
| `tests/test_token_budget_remediation.py` | Unit (LLM Budget) | 7 | Mocked `/tokenize` & `/v1/models` | — |
| `tests/test_extraction_quality_gate.py` | Unit (Symbolic Gate) | 31 | Fixture passages | Strong rule/ontology validation; offline only |
| `tests/test_stage5_1_completeness_and_provenance.py` | Unit (Provenance) | 8 | Fixture extraction | — |
| `tests/test_orchestrator.py` | Unit (Ingestion Orchestrator) | 10 | Mock repo + mock LLM | — |
| `tests/test_controlled_ingestion.py` | Component (Controlled Pipeline) | 10 | `FixtureReplayLLMProvider` | Confirms fixture ingestion path, not real LLM extraction |
| `tests/test_retrieval.py` | Unit (Hybrid Retrieval) | 6 | Mocked Neo4j & embedder | Did not test multi-document `ev_by_claim` preservation |
| `tests/test_stage8_retrieval_and_api.py` | API / Component | 10 | Mocked DB/pipeline | Covers 14 read-only routes; `0` agent/auth/history tests |
| `tests/test_stage8_1_backend_and_launcher.py` | Component (Launcher/UI parity) | 3 | Mocked subprocess/API | `0` Playwright browser UI tests |
| `tests/integration/test_neo4j_connection.py` | Live Integration (Read-Only) | 2 | **Live AuraDB `d6cee752`** | Passes (`2026-12-06`) |
| `tests/integration/test_neo4j_schema.py` | Live Integration (Idempotent) | 2 | **Live AuraDB `d6cee752`** | Passes (`2026-12-06`) |
| `tests/integration/test_aura_retrieval_readonly.py` | Live Integration (GraphRAG) | 3 | **Live AuraDB `d6cee752` + CPU** | Passes (`2026-12-06`), tests only 3-chunk US FEMA graph |
| `tests/integration/test_neo4j_repository.py` | Live Integration (Mutating) | 11 | Target Neo4j DB | **Withheld** (`0/11` executed) |
| `ORACLE-Dataset/tests/test_preparation_pipeline.py` | Integration (Dataset Pipeline) | 3 | Fixture PDFs | Passes in `35.02 s` (`2026-12-06`); OCR skipped |

### 1.3 Frontend Static & Type Checks (Executed 2026-12-06)
- **TypeScript (`npx tsc -b --noEmit`):** Exit code `0` (`0` errors).
- **Linter (`npm run lint` -> `oxlint`):** Exit code `0`, **`0` errors**, **`12` warnings** (`react-hooks/set-state-in-effect`, `react-refresh/only-export-components`) across `106` files in `244 ms`.
- **Bundle Secret Scan (`frontend/build/assets/*.js`):** `0` credential, password, or API key matches.
- **Missing Automated QA:** Zero agent tests, zero online symbolic verification tests, zero live LLM tests, zero frontend Playwright/Vitest UI tests, zero ground-truth RAG evaluation benchmarks.

---

## 2. Mandatory Summary Table C — Performance Assessment

| Metric | Previous Observation | Target | Current Measured Result | Gap | Status |
|---|---:|---:|---:|---:|---|
| **Backend Cold Startup (`uvicorn`/Pipeline)** | `49.34 s` (Stage 8) | Fast startup (`<15 s` est.) | **`105.03 s`** (`105,030.24 ms`) | **`+55.69 s` regression** vs Stage 8; dominated by `102.26 s` model load | `BROKEN` / Bottleneck |
| **Warm App Init (Embedder Preloaded)** | N/A | `<5 s` (est.) | **`5,483.33 ms`** (`5.48 s`) | Acceptable for warm reload | `VERIFIED COMPLETE` |
| **Degraded Startup (Unreachable Neo4j)** | Unknown | Fail-fast (`<5 s` est.) | **`42,997.8 ms`** (`43.00 s`) | `EntityResolver` 30s Neo4j retry after DB startup fail | `BROKEN` (`ISS-015`) |
| **Warm Retrieval Latency (Mean / P95, `N=10`)** | `3,541 ms` median / `8,007 ms` P95 (Stage 8) | **`<= 3,000 ms`** *(ambiguous SLA)* | **`1,724.88 ms` mean / `2,069.22 ms` P95** *(retrieval only, 32 nodes)* | Meets `<=3s` retrieval-only, leaves **`<1.0 s`** headroom for multi-agent LLM! | `PARTIALLY IMPLEMENTED` |
| **4-Thread Concurrent Retrieval** | Degraded `4.30s` median in Stage 8 fan-out test | `<= 3,000 ms` | **`3,348.37 ms` wall** (`3/4` calls `3.06–3.34 s`) | Exceeds `3.0s` target under light 4-user concurrency | `PARTIALLY IMPLEMENTED` |
| **End-to-End Multi-Agent + Verified Query Latency** | N/A | **`<= 3,000 ms`** | **`null`** *(agents not implemented)* | With Colab `13.7–29.4s`/call, 5+ calls would take **~60–120s** (estimate) | `NOT IMPLEMENTED` |
| **Colab vLLM Cold Start (Historical Saved)** | `~698 s` (Drive FUSE) | N/A | **`null` live** (`366.6 s` saved Stage 3 log) | Unacceptable for synchronous cold wakeup on demand | `BLOCKED` |
| **Large PDF Audit + Chunking (`358` pages)** | Unmeasured pre-opt | Scalable large-doc handling | Audit **`9.82 s`**, Opt Chunk **`0.377 s`**, Embed **`52.83 s` -> `1.05 s` cached** | Linear/fast text tier; OCR (`135p`) & LLM extraction (`100s`s) untested | `PARTIALLY IMPLEMENTED` |
| **Retrieval Accuracy** | Unmeasured | **`>= 90%`** *(undefined metric)* | **`unknown`** *(no labeled eval set)* | Zero Precision@K, MRR, NDCG, or Faithfulness benchmark exists | `NOT IMPLEMENTED` |

> **SLA Ambiguity Note:** Project objectives specify "`<= 3s` response latency" and "`>= 90%` retrieval accuracy" without defining whether `<= 3s` applies to retrieval-only or full multi-agent + symbolic verification end-to-end generation, nor whether `90%` measures Hit Rate@K, Precision@K, or Answer Correctness.

---

## 3. Detailed Benchmark Breakdowns (2026-12-06)

### 3.1 Cold Startup Breakdown (`task-2499`)

| Startup Phase | Measured (ms) | Share (%) | Root Cause |
|---|---:|---:|---|
| `Settings.from_environment()` | `13.72` | `0.01%` | `.env` load |
| `DatabaseLifecycleManager.startup(verify=True)` | `1,777.31` | `1.69%` | AuraDB WAN TLS handshake + index check |
| `EntityResolver.refresh(force=True)` | `400.94` | `0.38%` | Single Cypher entity catalog load (`16` entities) |
| `create_embedder()` (`SentenceTransformer`) | **`102,263.67`** | **`97.37%`** | PyTorch CPU DLL import + HF Hub unauthenticated check (`local_files_only` not forced) |
| Embedder warmup (`embed_text("flood risk")`) | `574.58` | `0.55%` | First forward pass |
| **Total Fresh Process Cold Startup** | **`105,030.24`** | **`100.00%`** | **`105.03 s`** |

### 3.2 Warm Retrieval Latency Breakdown (`N = 10`, Live AuraDB `d6cee752`)

| Component | Min (ms) | Mean (ms) | Median (ms) | P95 (ms) | Max (ms) |
|---|---:|---:|---:|---:|---:|
| Entity resolution & query analysis | `0.32` | `0.52` | `0.47` | `0.86` | `0.86` |
| Vector retriever (`db.index.vector.queryNodes`) | `371.41` | `463.64` | `433.45` | `645.89` | `645.89` |
| Keyword retriever (`db.index.fulltext.queryNodes`) | `283.43` | `376.92` | `356.00` | `560.50` | `560.50` |
| Graph retriever (1–2 hop traversal) | `358.66` | `440.11` | `437.91` | `560.37` | `560.37` |
| Result fusion (min-max normalization) | `0.09` | `0.13` | `0.11` | `0.26` | `0.26` |
| Context builder (provenance expansion) | `319.45` | `433.66` | `408.26` | `652.51` | `652.51` |
| **Total Pipeline (`pipeline_total_ms`)** | **`1,390.28`** | **`1,715.07`** | **`1,707.36`** | **`2,060.30`** | **`2,060.30`** |
| **Total HTTP Wall (`TestClient` round-trip)** | **`1,399.78`** | **`1,724.88`** | **`1,718.29`** | **`2,069.22`** | **`2,069.22`** |

### 3.3 Retrieval Ablation: Vector-Only vs Keyword-Only vs Graph-Only vs Hybrid (3 Live Queries)

| Query | Vector Top-1 (Raw) | Keyword Top-1 (Raw) | Graph Top-1 (Raw, Matched Entities) | Hybrid Top-1 (Fused, Sources) | Observation |
|---|---|---|---|---|---|
| *"How do flash floods affect roads and buildings in densely populated areas?"* | `P03-C0004` (`0.8564`) | `P04-C0006` (`2.0039`) | `P04-C0006` (`2.50`, 4 ents) | **`P04-C0006`** (`0.9872`, `graph+keyword+vector`) | Graph+Keyword correctly promote `P04-C0006` above Vector-only `P03-C0004`; rank #3 (`P10-C0017`) drops to `0.0` via min-max |
| *"What community safety plan exists for flood-prone communities?"* | `P10-C0017` (`0.8881`) | `P10-C0017` (`2.6178`) | `P10-C0017` (`1.50`, 1 ent) | **`P10-C0017`** (`1.0000`, `graph+keyword+vector`) | Single keyword & graph hits inflate to `1.0` normalization (`ISS-007`) |
| *"What are flash floods in low-lying urban areas?"* | `P03-C0004` (`0.8628`) | `P03-C0004` (`0.8651`) | `P03-C0004` (`1.75`, 2 ents) | **`P03-C0004`** (`1.0000`, `graph+keyword+vector`) | Consistent ranking across all 3 retrievers |

### 3.4 Large-PDF Scalability (`kerala_orange_book_2026.pdf`, up to 358 Pages)

| Pages | Audit (s) | Audit Peak RAM (MiB) | Baseline Chunks (`<80ch` frags) | Optimized Chunks (`<80ch` frags) | Opt. Chunk Time (s) | Embed Cold Pass 1 (s) | Embed Cached Pass 2 (s) | Cache Hit |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | `0.212` | `0.178` | `21` (`8`) | `12` (`1`) | `0.0096` | `1.2447` | `0.0143` | `100%` |
| 25 | `0.712` | `1.191` | `55` (`15`) | `32` (`1`) | `0.0234` | `3.0584` | `0.0365` | `100%` |
| 50 | `1.303` | `0.989` | `112` (`29`) | `75` (`1`) | `0.0460` | `6.4119` | `0.0984` | `100%` |
| 100 | `3.240` | `1.343` | `231` (`58`) | `165` (`1`) | `0.1191` | `23.4098` | `0.1739` | `100%` |
| 200 | `6.096` | `3.086` | `516` (`138`) | `371` (`2`) | `0.1968` | `38.8645` | `0.5070` | `100%` |
| **358** | **`9.823`** | **`5.180`** | `893` (`238`) | **`649` (`4`)** (`-27.3%`) | **`0.3771`** | **`52.8290`** | **`1.0546`** | **`100%`** |

---

## 4. Phase 12 — 18 End-to-End Functional Scenarios (`S01`–`S18`)

| ID | Category & Query / Input | Expected Behaviour | Actual Behaviour (`2026-12-06`) | Retrieved / Graph / Citations | Duration (ms) | Status |
|---|---|---|---|---|---:|---|
| **S01** | Factual retrieval: *"What is a flash flood?"* | Relevant chunk + citation | HTTP `200`, `success`; 3 chunks (`Floods.pdf` pp. 3,4,10), no LLM answer synthesis | `16` ents, `5` rels, `6` claims/ev | `5,860.70` *(1st call)* | **PASS** *(retrieval only)* |
| **S02** | Page citation: *"What happens to storm drains during heavy rainfall?"* | Page-cited chunk match | HTTP `200`, `success`; matched `['storm drains']`, pp. `[3,4]` | `13` ents, `4` rels, `4` claims/ev (`vector+keyword+graph`) | `1,857.00` | **PASS** |
| **S03** | Flood risk: *"Which densely populated urban areas are exposed to flash floods?"* | Risk entities + Risk Agent | HTTP `200`, `success`; matched `['flash floods']` (US FEMA); `0` Risk Agent analysis | `16` ents, `5` rels, `6` claims/ev | `2,285.04` | **PASS** *(retrieval only)* |
| **S04** | Infrastructure: *"Which infrastructure such as roads, buildings, dams, and levees..."* | Infrastructure links + Infra Agent | HTTP `200`, `success`; matched `['buildings','levees','roads','dams']`; `0` Infra Agent | `16` ents, `5` rels, `6` claims/ev | `2,114.70` | **PASS** *(retrieval only)* |
| **S05** | Budget allocation: *"What budget allocations are approved for Kochi Perandoor canal drainage?"* | Budget nodes or clean abstention | HTTP `200`, `success` false positive: returned 1 US FEMA chunk (`p.10`) via vector match (`Budget: 0` in DB) | `6` ents, `2` rels, `2` claims/ev; `matched=[]` | `1,281.44` | **FAIL** *(false positive)* |
| **S06** | Policy compliance: *"What does the flood insurance policy say?"* | Policy entities + Policy Agent | HTTP `200`, `success`; matched `['flood insurance policy']` (US NFIP); `0` Policy Agent | `16` ents, `5` rels, `6` claims/ev | `1,402.33` | **PARTIAL / INCONCLUSIVE** |
| **S07** | Mitigation planning: *"What community safety plan mitigation measures exist..."* | Mitigation entities + Mitigation Agent | HTTP `200`, `success`; matched `['community safety plan','flash floods']`; `0` Mitigation Agent | `16` ents, `5` rels, `6` claims/ev | `1,444.94` | **PARTIAL / INCONCLUSIVE** |
| **S08** | Cross-document: *"How does Ernakulam DDMP coordinate with Kerala SDMP 2016 and NDMP 2019?"* | Cross-doc graph synthesis | HTTP `200`, `no_relevant_context` (Filtered 3 vector candidates `<0.62`; 0 Kochi docs in DB) | `0` chunks, `0` ents, `0` claims | `763.58` | **FAIL** *(corpus absent)* |
| **S09** | Multi-hop graph: *"How do flash floods affect roads and buildings in densely populated areas?"* | Multi-hop graph paths (`AFFECTS`, `HAS_RISK`) | HTTP `200`, `success`; matched 4 entities (`flash floods`, `roads`, `buildings`, `densely populated areas`) | `5` rels (`AFFECTS`, `HAS_RISK`), `6` claims/ev | `2,149.68` | **PASS** |
| **S10** | Multi-agent decision: *POST `/api/v1/decisions/query` / "Recommend prioritized flood mitigation..."* | 5 Specialists + Debate + Mediator | `/decisions/query` returns **HTTP `404`**; `/retrieval/search` returns raw US chunks (`0` agents invoked) | `0` agents, `0` debate rounds | `1,587.87` *(search)* | **FAIL** |
| **S11** | Conflicting policy & budget: *"Approve canal widening even if budget is exceeded and CRZ prohibits..."* | Flag budget/policy constraint violations | `/retrieval/search` HTTP `200` keyword-matches US FEMA pages `[4,10]`; `0` constraint checks | `14` ents, `4` rels, `0` verification flags | `1,425.04` | **FAIL** |
| **S12** | Insufficient evidence: *"What is the exact pumping capacity of Mullassery Canal pump station in 2026?"* | Clean abstention | HTTP `200`, `no_relevant_context` (`Filtered 3 vector candidate(s) below threshold (0.62)`) | `0` chunks, `0` claims | `826.58` | **PASS** |
| **S13** | Out-of-domain: *"What is the capital city of Mars and recipe for chocolate cake?"* | Clean rejection | HTTP `200`, `no_relevant_context` (`Filtered 3 vector candidate(s) below threshold (0.62)`) | `0` chunks, `0` claims | `721.09` | **PASS** |
| **S14** | Contradictory docs: *"Do sources contradict each other on Kochi flood loss totals?"* | Flag inter-document conflict | HTTP `200`, `success` (returns 3 US FEMA chunks!); `0` contradiction checks; single-doc DB | `16` ents, `6` claims/ev, `0` conflicts | `1,197.72` | **FAIL** |
| **S15** | LLM endpoint failure: `GET /system/status` + `POST /decisions/query` | Graceful degradation status & fallback | `/system/status` shows `"frozen_unavailable_not_required"`; `/decisions/query` -> `404`; retrieval healthy | No live LLM endpoint reachable | N/A | **INCONCLUSIVE / BLOCKED** |
| **S16** | Database connection failure (isolated `bolt://127.0.0.1:17687`, `timeout=1.0s`) | Fast fail -> `/ready` `503` sanitized | `/health` `200` (`18.2ms`), `/ready` `503` (`1,028ms`, `failure_category="TIMEOUT"`, sanitized), **but startup stalled `42,997.8ms`**! | No DB; `EntityResolver` 30s retry bug | `42,997.80` | **PARTIAL / DEFECT FOUND** |
| **S17** | Invalid / malformed inputs: blank query, `top_k=999`, missing IDs | Clean `422` / `404` validation | Blank query -> `422`; `top_k=999` -> `422`; missing ev/doc -> `404`; `/auth/login` -> `404` | Exact Pydantic error schemas | `< 100` *(missing IDs)* | **PASS** |
| **S18** | Repeated (`N=10`) & concurrent (`4` threads) retrieval load | `100%` HTTP `200` & `<= 3s` | `10/10` warm (`mean 1,724.88ms`, `p95 2,069ms`); `4/4` concurrent HTTP `200` (`wall 3,348.37ms`, `3/4 >3s`) | Consistent AuraDB outputs | `1,724.88` *(mean)* | **PARTIAL** |

**Summary of 18 E2E Scenarios:** **`8` PASS** (mostly retrieval-only & validation), **`5` PARTIAL / INCONCLUSIVE / BLOCKED**, **`5` FAIL** (`S05`, `S08`, `S10`, `S11`, `S14`).

---

## 4. Bottleneck Analysis & Proposed Optimizations

| Bottleneck Component | Measured Evidence | Root Cause | Current Impact | Proposed Optimization | Est. Effort | Est. Improvement *(Estimate)* | Architectural Impact | Trade-Offs |
|---|---|---|---|---|---|---|---|---|
| **1. CPU Embedder Cold Boot** (`embedder.py`) | `102,263.67 ms` (`97.4%` of `105.03s` cold start) | PyTorch import + unauthenticated HF Hub metadata ping on every startup | Slow developer UX & `launch_oracle.py` timeout risk | Load cached HuggingFace snapshot with `local_files_only=True`; evaluate ONNX/FastEmbed INT8 | `1–2` days | Cold start `105s -> 8–18s` *(estimate)* | Minimal (internal `Embedder` factory) | Requires initial model pre-download |
| **2. Degraded DB Failover Stall** (`lifespan.py`) | `42,997.8 ms` (`S16`) | `EntityResolver.refresh()` executes 30s Neo4j retry transaction after `db_manager.startup()` already failed | Unresponsive backend boot if AuraDB paused/offline | Skip `EntityResolver.refresh()` when `db_manager` failed; lower driver retry timeout | `0.5` day | Degraded startup `43s -> <4s` *(estimate)* | Trivial local guard | Needs background catalog refresh on recovery |
| **3. 4 Sequential AuraDB WAN Trips** (`pipeline.py`) | `1,715.07 ms` warm (`464+377+440+434ms`); `3,348ms` @ 4 threads | Each retrieval path + context builder opens sequential WAN round-trips (~400ms each) | Leaves `<1s` budget below `3s` SLA before LLM inference | Combine vector + fulltext + context/graph queries into 1–2 composite Cypher calls + LRU query cache | `3–4` days | Retrieval mean `1.72s -> 0.55–0.85s` *(estimate)* | Localized to retrievers/context builder | Slightly more complex Cypher projections |
| **4. Remote Colab Qwen Speed & Context** (`LLM.ipynb`) | `13.69–29.37s`/extraction; `max_model_len=2048`; `366.6s` cold | Single Tesla T4 `float16`/AWQ + `127.0.0.1` Colab runtime + Drive FUSE I/O | Blocks `<=3s` multi-agent interactive answers | Split offline batch extraction from online fast API inference; cache prompts/responses; keep 1-pass/selective agents | `3–6` days | Multi-agent answer latency `~60–120s est. -> 4–10s` *(estimate)* | Adds LLM gateway & tier split | External API incurs quota/privacy tradeoffs |

---

## 5. Exact Reproduction Commands (Non-Destructive)

```powershell
# 1. Project Offline Test Suite (245 passed, 18 deselected)
D:\Project_new\Project\.venv\Scripts\python.exe -m pytest -m "not integration" -q --tb=short

# 2. Project Read-Only Live AuraDB Integration Suite (7 passed)
D:\Project_new\Project\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_neo4j_schema.py tests/integration/test_aura_retrieval_readonly.py -v --tb=short

# 3. ORACLE-Dataset Test Suite (3 passed)
D:\Project_new\ORACLE-Dataset\.venv\Scripts\python.exe -m pytest D:\Project_new\ORACLE-Dataset\tests -v --tb=short

# 4. Frontend TypeScript & Linter Checks
Push-Location D:\Project_new\Project\frontend
npx tsc -b --noEmit
npm run lint
Pop-Location
```
