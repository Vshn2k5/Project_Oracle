# Project Oracle — Remaining Work & Completion Roadmap

> **Audit Date:** `2026-12-06` | **Baseline Completion:** `47.33%` Implementation / `36.82%` Verified Operational (`[34.94%, 42.20%]`)  
> **Guiding Principle:** Preserve existing retrieval, provenance, Neo4j schema, and React shell investments; target focused repairs and missing upper layers over full rewrites.  
> **Time Estimates:** Expressed strictly as developer-day **estimates** with explicit assumptions (no calendar dates invented).

---

## 1. Status-Categorized Work Inventory (Section 25 Categories A–I)

### Category A — Completed and Verified
1. Deterministic SHA-256 PDF ingestion (`pdf_reader.py`, `text_cleaner.py`, `chunker.py`) + 358-page chunker optimization (`ORACLE-Dataset/11_benchmarks/`).
2. Neo4j AuraDB `d6cee752` additive schema (`11` constraints, `17` `ONLINE` indexes: `384`-D cosine vector + Lucene full-text) and `DatabaseLifecycleManager` sanitized health checks.
3. Strict extraction-to-graph provenance lineage (`Claim -> Evidence -> Chunk -> Document`) with `0` orphans/dangling references on persisted fixture data.
4. Real CPU `all-MiniLM-L6-v2` embeddings (`384`-D) + live hybrid Vector/Keyword/Graph retrieval + out-of-domain threshold filtering (`0.62`).
5. `14` read-only/search FastAPI routes (`health`, `ready`, `system/status`, `dashboard/summary`, `documents/*`, `evidence/*`, `graph/*`, `retrieval/search`) + React `Dashboard`, `Graph`, `Documents`, `DocumentReader`, `AskOracle` retrieval & `EvidenceInspectionModal`, plus `launch_oracle.py`.
6. Offline regression baseline (`255 / 255` non-mutating tests passing) and clean Python/JS static security hygiene.

### Category B — Implemented but Requiring Verification
1. `ORACLE-Dataset/scripts/ingest_approved_corpus.py` — resumable ingestion of `10` approved Kochi pilot batches (`67` pages in `09_oracle_ready/`) into AuraDB (`0` batches pushed to live DB so far).
2. `OpenAICompatibleLLMProvider` structured-output + `/tokenize` dynamic token budget + `LLM.ipynb` Cells `[17]`–`[18]` live extraction quality validation (`0` live runs saved post-Stage 5.1).
3. Offline mutating repository integration tests (`11` tests in `tests/integration/test_neo4j_repository.py`) — require isolated disposable Neo4j container/instance to avoid mutating `d6cee752`.
4. `GoogleGenAIProvider` (`google-genai==3.7.0`) against live Gemini API key.

### Category C — Partially Implemented
1. **`ContextBuilder` multi-document evidence assembly (`ISS-006`):** `ev_by_claim` currently discards >1 `Evidence` per `claim_id`.
2. **`ResultFusionEngine` normalization & negative domain checks (`ISS-007`):** Min-max single-hit `1.0` inflation and Kochi budget query `S05` false match on US brochure.
3. **Ontology & schema synchronization (`ISS-009`):** Missing `Organization/Agency`, `NaturalFeature`, `WeatherEvent` types; `ALLOCATES` vs `FUNDS` mismatch.
4. **Domain-agnostic modularity (`ISS-008`):** Flood keywords/labels hardcoded in 7+ `src/` modules.
5. **Dataset completeness (`ISS-012`, `ISS-013`):** `10` Kochi municipal sources unacquired; `135` Class B OCR pages & Malayalam legacy fonts (`kerala_orange_book_2026.pdf` pp. 1–82) unextracted.
6. **Confidence calibration (`ISS-023`):** Uniform `1.0` claim confidence.

### Category D — Implemented but Requiring Integration
1. **Colab Qwen3.5-9B-AWQ vLLM server -> FastAPI (`ISS-004`):** Colab serves locally on `127.0.0.1:8000` with zero authenticated tunnel/bridge to `Project` backend.
2. **Prepared `ORACLE-Dataset/09_oracle_ready/` -> Neo4j AuraDB `d6cee752` (`ISS-003`):** Pilot Kochi corpus sits un-ingested on disk.
3. **Frontend `AskOraclePage` Specialist/Mediator/Verification panels -> Backend (`ISS-010`):** UI slots exist but render `"Unavailable (LLM frozen)"`.

### Category E — Broken and Requiring Repair
1. **Degraded DB startup `43.0s` stall (`ISS-015`):** `EntityResolver.refresh()` attempts a 30s Neo4j transaction after `db_manager.startup()` already failed.
2. **Cold startup `105.03s` regression (`ISS-014`):** `102.26s` spent loading PyTorch/HF embedder with network check.
3. **`GraphPage` shortest-path UI failure (`ISS-021`):** Calls unimplemented backend endpoint.

### Category F — Not Yet Implemented
1. **Multi-Agent Reasoning, LangGraph Routing, Debate & Mediator (`ISS-001`):** `5` specialist agents, router, 1–2 round critique, synthesis mediator (`src/agents/` = 0 lines).
2. **Online Neuro-Symbolic Verification Engine (`ISS-002`):** `src/verification/` Cypher claim verification, budget/CRZ policy constraint validation, contradiction detection, verification propagation.
3. **Decision, Agent Run, Shortest-Path & History API routes (`ISS-010`):** `POST /api/v1/decisions/query`, `GET /api/v1/agents/runs/{id}`, `/graph/path`, `/history/*`, real `/auth/login`.
4. **API Auth, Rate Limiting & Prompt-Injection Sanitization (`ISS-011`).**
5. **Ground-Truth Evaluation Dataset & Metrics Suite (`ISS-005`):** `src/evaluation/` curated Kochi benchmark QA pairs, IR/faithfulness metrics, 6-way ablation harness.
6. **Containerization, CI/CD & Production Observability (`ISS-018`).**

### Category G — Optimization and Technical Debt
1. Composite Neo4j Cypher retrieval transactions (cut 4 sequential WAN round-trips to 1–2) & `local_files_only=True` / ONNX embeddings (`ISS-014`).
2. Upgrade `db.index.vector.queryNodes` & `db.index.fulltext.queryNodes` to Cypher `SEARCH` syntax (`ISS-016`) and silence `01N52` warnings (`ISS-017`).
3. Eliminate `44` hidden Pyrefly `--preset default` strict typing errors (`ISS-020`), fix `12` React `oxlint` warnings (`ISS-021`), install `pytest-cov` (`ISS-019`), clean 84 uncommitted Git entries (`ISS-024`).

### Category H — Research and Evaluation Work
1. Construct `40–60` authoritative Kochi/Ernakulam flood planning evaluation questions with gold source chunks, page numbers, entity/relationship targets, policy/budget constraints, and unanswerable probes (`S12`/`S13`/`S14`).
2. Execute controlled **6-configuration ablation benchmark** (1. Standalone LLM, 2. Vector RAG, 3. GraphRAG w/o Agents, 4. GraphRAG + Multi-Agent, 5. GraphRAG + Debate, 6. Complete Oracle + Symbolic Verification).
3. Measure `Precision@K`, `Recall@K`, `MRR`, `NDCG`, `Context Precision/Recall`, `Answer Faithfulness`, `Claim Grounding Rate`, `Citation Completeness`, `Abstention Rate`, and `End-to-End Latency`.

### Category I — Documentation and Academic Presentation Work
1. Rewrite stale `README.md` (`ISS-022`) to match actual Stage 8.1+ state, reproducible setup, and known limitations.
2. Add prominent "Decision-Support Advisory — Human Verification Required" banner in `AskOraclePage` (`ISS-025` / Security framing).
3. Document GraphRAG methodology distinctly (Entity-Linked Hybrid GraphRAG vs Microsoft GraphRAG) and clarify target SLA definitions (`<=3s` retrieval vs end-to-end).

---

## 2. Development Dependency Graph

```mermaid
flowchart TD
    T0["RM-06: Fix 43s DB-Fail Stall + ContextBuilder ISS-006 + Fusion ISS-007 + Schema ISS-009"]
    T1["RM-01: Restore / Decide Accessible LLM Serving & Auth Bridge (ISS-004)"]
    T2["RM-02: Offline-Cache Extract & Ingest 67p Kochi Pilot Corpus into AuraDB (ISS-003)"]
    T2B["RM-02B: Install OCR/GIS Tools & Process 135 Scanned Pages + Missing Municipal Docs (ISS-012, ISS-013)"]
    T3["RM-03: Implement 5 Specialist Agents, Router, Bounded Debate & Mediator in src/agents/ (ISS-001)"]
    T4["RM-04: Implement Online Symbolic Verifier in src/verification/ (ISS-002)"]
    T5["RM-07: Wire /decisions/query & /agents/runs/{id} + AskOracle UI + History (ISS-010)"]
    T6["RM-08: Build Ground-Truth Kochi Eval Set + Run 6-Way Ablation in src/evaluation/ (ISS-005)"]
    T7["RM-09: Auth, Rate Limit, Prompt Guard, Docker/CI, README & Lint Cleanup (ISS-011, ISS-018, ISS-022)"]

    T0 --> T2
    T1 --> T2
    T2 --> T3
    T2B -. enriches .-> T2
    T1 --> T3
    T3 --> T4
    T2 --> T4
    T4 --> T5
    T5 --> T6
    T5 --> T7
```

---

## 3. Mandatory Summary Table F — Remaining Development Work

| Task | Priority | Dependency | Estimated Effort *(Estimate)* | Acceptance Criteria |
|---|---|---|---|---|
| **T-01:** Fix `ContextBuilder` (`ISS-006`), `Fusion` (`ISS-007`), `lifespan` 43s stall (`ISS-015`), Ontology `Organization` + `ALLOCATES`/`FUNDS` (`ISS-009`) | **P1** | None (can start immediately) | `3–4` dev-days | Multi-evidence preserved per claim; single hits not inflated to `1.0`; unreachable DB boot `<5s`; unit tests green |
| **T-02:** Establish reliable LLM serving & backend bridge (Colab TLS tunnel or approved fallback endpoint + response cache) (`ISS-004`) | **P0 (Blocker)** | Team infrastructure decision | `3–6` dev-days | FastAPI `/system/status` reports LLM `online`; structured JSON extraction completes reproducibly |
| **T-03:** Extract & ingest 10 approved Kochi pilot batches (`67` pages) into AuraDB (`ISS-003`) | **P0 (Blocker)** | `T-01`, `T-02` | `3–5` dev-days | AuraDB holds `>=5` Kochi/Kerala docs with `Budget`, `Project`, `Policy`, `Risk`, `Zone`, `0` dangling provenance |
| **T-04:** Install OCR/GIS stack & process `135` Class B scanned pages + manual municipal acquisition (`ISS-012`, `ISS-013`) | **P1** | System binaries + manual download | `5–8` dev-days + collection | `DM Act 2005`, `SDRF/NDRF Norms`, & Kochi budget/drain PDFs text-extracted & ingested |
| **T-05:** Implement `src/agents/`: 5 Specialists, Router, bounded 1-round Debate & Decision Mediator (`ISS-001`) | **P0 (Blocker)** | `T-02`, `T-03` | `10–16` dev-days | End-to-end query executes distinct specialist analyses, critique round, and cited synthesis via `Mediator` |
| **T-06:** Implement `src/verification/`: Cypher claim validation, budget/CRZ policy rules, contradiction detector (`ISS-002`) | **P0 (Blocker)** | `T-03`, `T-05` | `6–10` dev-days | Every decision claim labeled `verified`/`qualified`/`rejected`; S11 conflict & S14 contradiction caught deterministically |
| **T-07:** Add `POST /decisions/query`, `/agents/runs/{id}`, `/graph/path`, real `/history/*`, & wire React `AskOracle` (`ISS-010`) | **P1** | `T-05`, `T-06` | `4–6` dev-days | Full live React workflow from query -> specialist outputs -> debate -> verification badges -> evidence modal |
| **T-08:** Construct `40–60` Kochi eval benchmark & execute 6-way ablation in `src/evaluation/` (`ISS-005`) | **P0 (Research)** | `T-06`, `T-07` | `6–9` dev-days | Measured IR (`P@K`, `MRR`, `NDCG`) + Faithfulness + Grounding + Latency across all 6 configurations |
| **T-09:** Optimize startup (`local_files_only=True`/ONNX) & Cypher round-trips (`ISS-014`, `ISS-016`, `ISS-017`) | **P1** | `T-01` | `3–5` dev-days | Cold startup `<15s`; warm retrieval P95 `<1.0s`; `0` Neo4j `01N01`/`01N52` warnings |
| **T-10:** Extract Domain-Pack config layer (`ISS-008`) | **P1** | `T-05` | `4–6` dev-days | Core modules read node/relation ontology & prompts from configurable domain pack; non-flood smoke test passes |
| **T-11:** API Auth, Rate Limiting, Prompt-Injection Sanitization, Docker/CI, Coverage & README (`ISS-011`, `ISS-018`–`024`) | **P1/P2** | `T-07` | `6–9` dev-days | Auth/rate limits active, `pytest-cov` `>=80%`, `oxlint` `0` warnings, updated `README.md` |

---

## 4. Critical Path, Track Separation & Strategic Guidance

1. **Critical Path (Sequential Blockers):** `T-01 (3-4d) -> T-02 (3-6d) -> T-03 (3-5d) -> T-05 (10-16d) -> T-06 (6-10d) -> T-07 (4-6d) -> T-08 (6-9d)` = **`~35–56` estimated developer-days** sequentially (**can be compressed if backend/dataset/frontend/eval tracks parallelize after `T-02`/`T-03`**).
2. **Parallel Tracks Available Immediately:** `T-01` (retrieval/startup bugfixes), `T-04` (OCR/Tesseract + manual Kochi downloads), `T-09` (cold-start + Neo4j `SEARCH` upgrade), and `T-10` (domain pack extraction prep) can begin in parallel without waiting for Colab LLM restoration.
3. **Three Completion Milestones:**
   - **Minimum Viable Academic Project Demo (`~25–38` dev-days est.):** `T-01` + `T-02` + `T-03` + `T-05` + `T-06` + `T-07` + clean `README` + basic benchmark runs on `67`-page Kochi pilot (can defer Docker, CI/CD, Playwright, full 20-doc acquisition, and full multi-domain refactor unless required).
   - **Defensible Research / Thesis Submission (`~35–55` dev-days est.):** Above + `T-08` (40–60 QA gold dataset + full 6-configuration ablation + statistical grounding/faithfulness analysis) + `T-04` key statutory OCR (`DM Act 2005`, `SDRF/NDRF Norms`).
   - **Production / Multi-User Deployment (`+15–22` additional dev-days est.):** Above + `T-10` + `T-11` + paid/dedicated GPU hosting + AuraDB Professional/Enterprise cluster + automated upload security & telemetry.
4. **Team Decisions & External Dependencies Needed Now:**
   - Decide online inference strategy (**hybrid two-tier model** strongly recommended: keep Qwen3.5-9B-AWQ on Colab for *offline batch extraction*, and evaluate a dedicated fast inference host or API tier for interactive multi-agent `<3s–5s` query synthesis).
   - Acquire missing Kochi municipal budgets, drainage masterplans, and GIS files manually (`ISS-013`).
   - Decide scope of domain-pack refactor (`T-10`) before final-year review.
5. **What to AVOID Spending Time On:**
   - Do **not** rewrite `src/ingestion/`, `src/knowledge_graph/`, `src/retrieval/`, or the React shell — they work well and only need targeted fixes (`ISS-006`, `ISS-007`, `ISS-009`, `ISS-015`).
   - Do **not** implement Microsoft Leiden community clustering unless corpus-wide global summarization is explicitly tested and needed; Entity-Linked Hybrid GraphRAG + cross-document `ContextBuilder` fix already fits civic fact/policy synthesis.
   - Do **not** build parallel multi-threaded AuraDB Free fan-out (already empirically shown in Stage 8 to worsen WAN latency from `2.77s -> 4.30s`).
