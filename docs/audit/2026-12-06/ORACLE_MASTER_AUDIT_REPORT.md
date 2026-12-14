# Project Oracle — Master Technical Architecture, Implementation & Production Readiness Audit Report

> **Audit ID:** `ORACLE-AUDIT-2026-12-06` | **Audit Date/Time:** `2026-12-06T21:18:31+05:30`  
> **Project Full Title:** *A Neuro-Symbolic GraphRAG-Based Multi-Agent Decision Support Framework for Urban Flood Disaster Preparedness and Infrastructure Planning*  
> **Audit Mode:** Strict Audit-Only (Non-Destructive) | **Primary Rule:** Source code, database telemetry, and runtime verification override documentation  
> **Supporting Audit Deliverables:** `ORACLE_EXECUTIVE_SUMMARY.md`, `ORACLE_COMPLETION_MATRIX.csv`, `ORACLE_ISSUE_REGISTER.csv`, `ORACLE_REMAINING_WORK_ROADMAP.md`, `ORACLE_TEST_AND_BENCHMARK_REPORT.md`, `ORACLE_ARCHITECTURE_GAP_ANALYSIS.md`, `ORACLE_AUDIT_EVIDENCE.md`, `ORACLE_PROJECT_STATUS.json`

---

## 1. Executive Summary

Project Oracle is currently a **verified, provenance-tracked hybrid GraphRAG retrieval foundation and React/FastAPI read-only application (`47.33%` implemented, `36.82%` operationally verified; bounds `34.94%–42.20%`)**, **not yet** the intended neuro-symbolic multi-agent decision-support framework.

While substantial engineering quality has been achieved across document auditing/preparation (`ORACLE-Dataset`), Neo4j AuraDB schema integrity (`11` constraints, `17` `ONLINE` indexes, `0` dangling provenance), CPU `all-MiniLM-L6-v2` embeddings, 1–2 hop hybrid retrieval, FastAPI `14`-route serving, and a TypeScript-clean React 19 UI, **five P0 structural blockers** prevent system-level and academic validation today:

1. **Multi-Agent Reasoning (`0.00%` — `ISS-001`):** `src/agents/__init__.py` is `0` lines; zero specialist agents, LangGraph orchestration, Debate Manager, or Decision Mediator exist (`POST /api/v1/decisions/query` returns HTTP `404`).
2. **Online Neuro-Symbolic Verification (`0%` Online; `35.00%` Impl / `28.75%` Ops overall via offline gate — `ISS-002`):** `src/verification/` does not exist; only an offline extraction-time quality gate (`src/extraction/ontology.py`) is implemented.
3. **Knowledge Graph Corpus Mismatch (`ISS-003`):** Live Neo4j AuraDB Free (`d6cee752`) stores only **`32` nodes and `48` relationships** from **1 document** (`DOC-47556119c8318226`, `Floods.pdf` — a US NOAA/FEMA brochure replayed via `FixtureReplayLLMProvider`), with `0` Kochi/Ernakulam docs, `0` `Budget` nodes, and `0` `Project` nodes. All `10` approved Kochi pilot PDF batches (`67` pages) remain un-ingested in `ORACLE-Dataset/09_oracle_ready/`.
4. **Disconnected & Constrained Remote LLM Serving (`ISS-004`):** Google Colab `Qwen3.5-9B-AWQ` (`vllm 0.29.0`) is frozen/offline, bound only to Colab `127.0.0.1:8000` with `max_model_len=2048` and `366.6s` cold startup, with zero network bridge to FastAPI.
5. **Absent Research Evaluation & Benchmark Suite (`ISS-005`):** `src/evaluation/__init__.py` is `0` lines; zero labeled Kochi QA items, IR/faithfulness metrics, or 6-configuration ablation results exist.

---

## 2. Audit Scope and Methodology

This audit was conducted as a multi-disciplinary technical due diligence inspection covering repository structure, Python backend modules, frontend React/TypeScript source, Neo4j AuraDB read-only state, dataset manifests, historical Google Colab serving artifacts, security posture, end-to-end functional probes (`S01`–`S18`), and runtime latency benchmarks.

**Rules Enforced:**
- Zero source edits, zero config edits, zero database mutations, zero package installs, zero credential exposure.
- Authoritative source of truth: verified code execution (`pytest`, `TestClient`, live read-only Cypher, static AST/lint/grep) supersedes claims in `README.md`, stage reports, or UI labels.
- Taxonomy enforced strictly: `VERIFIED COMPLETE`, `IMPLEMENTED — UNVERIFIED`, `PARTIALLY IMPLEMENTED`, `NOT INTEGRATED`, `BROKEN`, `MOCK/STUB`, `NOT IMPLEMENTED`, `BLOCKED`, `NOT APPLICABLE`, paired with `Runtime verified` / `Test verified` / `Static code verified` / `Documentation only` / `Inferred` / `Unknown` and `High` / `Medium` / `Low` confidence.

---

## 3. Environment and Repository Snapshot

| Attribute | Verified Value (`2026-12-06T21:18:31+05:30`) |
|---|---|
| **Operating System** | `Microsoft Windows NT 10.0.26320.0` |
| **Python Runtimes** | `3.13.14` (`D:\Project_new\Project\.venv` & `D:\Project_new\ORACLE-Dataset\.venv`) |
| **Node.js / npm** | `Node v24.18.0`, `npm 12.0.2` |
| **Main App Repository** | `D:\Project_new\Project` — Git branch `main`, HEAD `2cf8ebe187634cade2614a403815c6330c2f9ee6`, `84` initial `git status --porcelain` entries (requires `-c safe.directory=D:/Project_new/Project`) |
| **Dataset Repository** | `D:\Project_new\ORACLE-Dataset` (non-Git workspace; `17` scripts, `20`-source catalog, `10` PDFs on disk, `1` test file) |
| **Key Installed Python Packages (`Project/.venv`)** | `fastapi==0.165.1`, `uvicorn==0.55.0`, `neo4j==6.2.0`, `pydantic==2.13.4`, `sentence-transformers==6.0.0`, `torch==2.13.0`, `pymupdf==1.28.2`, `pytest==9.1.1`, `httpx==0.28.1`, `google-genai==3.7.0`, `tenacity==9.1.4`, `numpy==2.5.2`, `scikit-learn==1.9.0` |
| **Missing Expected Packages** | `langgraph`, `langchain`, `langchain-core`, `openai`, `pdfplumber`, `pydantic-settings`, `pytest-cov`, `pyrefly` (CLI absent on PATH) |
| **Frontend Stack (`Project/frontend`)** | React `19.2.8`, TypeScript `~6.0.2`, Vite `8.3.0`, Tailwind `3.4.17`, `@xyflow/react 12.12.0`, `axios 1.20.0`, `oxlint 1.81.0` (`80+` `.ts`/`.tsx` files) |
| **Live Graph Database** | Neo4j AuraDB Free (`neo4j+s://`), instance/db `d6cee752`, `connected=True`, `ready=True` |
| **LLM Infrastructure (`LLM.ipynb`)** | Google Colab `1 × Tesla T4` (`15,360 MiB`), `vllm==0.29.0`, `sanskar003/Qwen3.5-9B-AWQ` in Google Drive (**Currently OFFLINE / Frozen**) |

**Documentation Conflicts Identified:**
- Root `README.md:1-54` still claims Stage 1 ("Foundation Hardening") and marks extraction, embeddings, retrieval, API, and frontend as "Not Yet Implemented" (`ISS-022`), contradicting actual code and `docs/Stage2_Final_Report.md`, `docs/Stage3_Final_Report.md`, and `Audits/` Stages 2–8.1.

---

## 4. Audit Coverage and Limitations

| Area | Coverage Status | Constraint / Limitation & Missing Evidence |
|---|---|---|
| Backend Python Source (`src/`), Tests (`tests/`), Config (`pyproject.toml`, `.env.example`) | **100% Static + Safe Runtime Inspected** | `pyrefly` CLI absent on PATH (`44` strict `--preset default` errors documented from prior check; `preset="basic"` active); `pytest-cov` missing (`line_coverage_pct = null`). |
| Live Neo4j AuraDB `d6cee752` & Live Retrieval API | **100% Read-Only Verified** | `11` mutating repository integration tests (`test_neo4j_repository.py`) intentionally withheld to preserve AuraDB integrity. |
| Frontend (`frontend/src/`) & Production Bundle | **Static, Build/Lint, Security Scanned** | Browser subagent was spawned in prior phase; automated Playwright E2E UI test suite does not exist. |
| Dataset (`ORACLE-Dataset`) | **100% Manifests, Audit & Pilot Verified** | Missing `tesseract`, `ocrmypdf`, `docling`, `qgis_process`, `geopandas`, `rasterio` blocked OCR & GIS runtime validation. |
| Remote Colab LLM (`Qwen3.5-9B-AWQ`) | **Static Notebook & Saved Telemetry Audited — LIVE BLOCKED** | Colab runtime frozen/offline (`127.0.0.1:8000` only); `GOOGLE_API_KEY` unset; `5/47` requirements (`10.64%` count, `10.50%` weight) partially unevaluated live, yielding `[34.94%, 42.20%]` operational bounds. |
| End-to-End Research Benchmarks | **Unknown / Unmeasured** | No labeled Kochi evaluation QA set exists (`src/evaluation/` empty); IR accuracy & faithfulness cannot be measured cleanly without ground truth. |

---

## 5. Original Project Objectives

Project Oracle aims to deliver a **reusable, modular, domain-agnostic neuro-symbolic GraphRAG multi-agent decision-support framework**, validated first on **Urban Flood Disaster Preparedness and Infrastructure Planning** across 5 pillars:
1. Flood Risk Analysis
2. Infrastructure Planning
3. Budget Prioritization
4. Policy and Regulatory Compliance
5. Mitigation and Disaster Preparedness

Core intended mechanisms include multi-format ingestion -> ontology-governed KG persistence with provenance -> hybrid vector + keyword + graph retrieval -> LangGraph multi-agent reasoning & adversarial debate across 5 specialists + Decision Mediator -> deterministic Cypher symbolic verification -> React explainability UI, targeting `>=90%` retrieval accuracy, `<=3s` response latency, and `100%` source traceability.

---

## 6. Intended Architecture

```mermaid
flowchart TB
    subgraph Domain["Pluggable Domain Pack (Urban Floods First Validation)"]
        DP["Domain Ontology, Prompts, Constraints & Policies"]
    end

    subgraph Offline["Offline Knowledge Acquisition & Construction"]
        RAW["Heterogeneous Docs (PDF, Scans/OCR, Tables, Maps, GIS)"]
        PREP["Preprocess, Audit, Split & Manifests (SHA-256)"]
        EXT["LLM Structured Extractor (Qwen3.5-9B / Fallback)"]
        GATE["Extraction Quality Gate & Canonical Resolution"]
        EMB["384-D CPU Embedder (all-MiniLM-L6-v2)"]
        KG[("Neo4j Knowledge Graph (Constraints, Vector, Fulltext)")]
        RAW --> PREP --> EXT --> GATE --> KG
        PREP --> EMB --> KG
    end

    subgraph Online["Online Neuro-Symbolic Multi-Agent Question Answering"]
        UI["React 19 Web Application (Ask Oracle, Graph, Docs, History)"]
        API["FastAPI Gateway (/decisions/query, Auth, Rate Limit, SSE)"]
        RET["Hybrid GraphRAG Engine (Vector + Keyword + Multi-Hop Graph + Cross-Doc Context)"]
        RTR["Query Router & LangGraph State Orchestrator"]
        subgraph Agents["5 Specialist Reasoning Agents"]
            A1["Risk Analysis Agent"]
            A2["Infrastructure Planning Agent"]
            A3["Budget Prioritization Agent"]
            A4["Policy & Compliance Agent"]
            A5["Mitigation & Preparedness Agent"]
        end
        DEB["Debate Manager (Bounded Critique & Revision Rounds)"]
        MED["Decision Mediator / Synthesis Agent"]
        VER["Online Symbolic Verifier (Cypher Claims, Budget/Policy Rules, Contradictions)"]

        UI <--> API
        API --> RET
        RET --> KG
        API --> RTR
        RTR --> Agents
        Agents <--> DEB
        DEB --> MED
        MED --> VER
        VER <--> KG
        VER --> API
    end

    DP -. configures .-> GATE
    DP -. configures .-> Agents
    DP -. configures .-> VER
```

---

## 7. Actual Implemented Architecture

### 7.1 Implemented Topology, Runtime Flow, Deployment & Gaps (Mermaid Diagrams)

```mermaid
flowchart TB
    subgraph DatasetWS["Separate ORACLE-Dataset Workspace (Not Live-Indexed)"]
        DRAW["10 PDFs (1,683p Audited; 10 Municipal Targets Unacquired)"]
        DOCR["OCR/Table/Spatial Contracts (BLOCKED: Missing Tesseract/Docling/GeoPandas)"]
        DPILOT["10 Approved Pilot Batches (67p in 09_oracle_ready) + 142 Cached Embeddings"]
        DRAW --> DOCR
        DRAW --> DPILOT
    end

    subgraph ProjectCore["Project Backend (D:/Project_new/Project)"]
        FIX["Controlled Fixture Ingestion (Floods.pdf 3 chunks via FixtureReplayLLM)"]
        KG[("Live Neo4j AuraDB Free d6cee752: 32 Nodes, 48 Rels, 100% Provenance")]
        API["FastAPI Backend (14 Read-Only & Search Endpoints, Zero Auth)"]
        HYB["Hybrid GraphRAG Pipeline (QueryAnalyzer + Vector + Keyword + 1-2 Hop Graph + Fusion + ContextBuilder)"]
        UI["React 19 Frontend (Dashboard, Graph, Docs, AskOracle Retrieval/Evidence; Mock History; Frozen Agent Cards)"]

        FIX --> KG
        API --> HYB
        HYB --> KG
        UI <--> API
    end

    subgraph DisconnectedOrEmpty["Missing / Disconnected Subsystems"]
        COLAB["Colab vLLM Qwen3.5-9B-AWQ (OFFLINE / Frozen; 127.0.0.1:8000 Only)"]
        AGENTS["src/agents/__init__.py (0 lines - NOT IMPLEMENTED)"]
        VERIF["src/verification/ (Missing - Offline Extraction Gate Only)"]
        EVAL["src/evaluation/__init__.py (0 lines - NOT IMPLEMENTED)"]
    end

    DPILOT -. zero live DB writes .-> KG
    COLAB -. no network bridge .-> ProjectCore
```

```mermaid
sequenceDiagram
    actor User
    participant UI as "React AskOraclePage"
    participant API as "FastAPI (/api/v1)"
    participant QA as "QueryAnalyzer (Rule-Based)"
    participant NEO as "Neo4j AuraDB d6cee752 (WAN)"
    participant CB as "ContextBuilder"
    participant MA as "Multi-Agent /decisions/query"

    User->>UI: Submit question in Ask Oracle
    UI->>API: POST /api/v1/retrieval/search (query, top_k)
    API->>QA: Analyze query & match in-memory entity catalog (~0.5ms)
    QA->>NEO: Trip 1 - db.index.vector.queryNodes (~464ms + 01N01 warn)
    NEO-->>QA: Candidate chunk IDs + cosine scores
    QA->>NEO: Trip 2 - db.index.fulltext.queryNodes (~377ms + 01N01 warn)
    NEO-->>QA: Keyword chunk IDs + Lucene scores
    QA->>NEO: Trip 3 - Matched entity 1-2 hop MENTIONS/domain edges (~440ms)
    NEO-->>QA: Graph-linked chunks
    QA->>CB: ResultFusionEngine (Min-max normalize & weighted sum)
    CB->>NEO: Trip 4 - Fetch entities, domain edges, claims, evidence (~434ms)
    Note right of CB: Bug ISS-006 keeps only 1 Evidence per claim_id
    NEO-->>CB: Provenance subgraph
    CB-->>API: RetrievedContext JSON (~1,725ms mean warm latency)
    API-->>UI: Chunks, entities, rels, claims, evidence, citations
    User-xMA: Request specialist decision synthesis
    MA-->>UI: HTTP 404 Not Found (UI shows "Unavailable - LLM frozen")
```

```mermaid
flowchart LR
    subgraph WinHost["Local Windows 11 Workstation (Developer Machine)"]
        BAT["start_oracle.bat + launch_oracle.py"]
        VITE["Vite / React Dev or Static Build (localhost:5173 / 4173)"]
        FAST["Uvicorn + FastAPI (127.0.0.1:8000, PyTorch CPU MiniLM)"]
        DSFS["Local Disk Storage: Project/data + ORACLE-Dataset/01_raw..14_checkpoints"]
        BAT --> VITE
        BAT --> FAST
        FAST --> DSFS
    end

    subgraph CloudDB["Neo4j Aura Cloud (Managed Free Tier)"]
        AURA[("AuraDB d6cee752 via neo4j+s:// TLS")]
    end

    subgraph CloudColab["Google Colab Ephemeral VM (Currently OFFLINE)"]
        GDRV["Google Drive Mount (Qwen3.5-9B-AWQ, 7.98 GiB)"]
        VLLM["vllm serve 0.29.0 on Tesla T4 (127.0.0.1:8000 Colab-local)"]
        GDRV --> VLLM
    end

    subgraph CloudGemini["Google Gemini API (Unused)"]
        GEM["google-genai SDK installed; GOOGLE_API_KEY unset"]
    end

    VITE <-- HTTP localhost --> FAST
    FAST <-- neo4j+s:// WAN TLS --> AURA
    FAST -. "NO TUNNEL / OFFLINE" .-> VLLM
    FAST -. "UNCONFIGURED" .-> GEM
```

```mermaid
flowchart LR
    G1["Gap 1: Approved 67p Kochi Pilot in ORACLE-Dataset"] -- "Blocked by offline LLM + missing OCR (135p)" --> G1T["AuraDB stuck on 32 US FEMA fixture nodes"]
    G2["Gap 2: Colab Qwen vLLM 127.0.0.1:8000"] -- "No TLS tunnel / bridge + 2048 token cap" --> G2T["Backend cannot run extraction or online reasoning"]
    G3["Gap 3: Empty src/agents/ & missing langgraph"] -- "0 specialist agents, 0 debate, 0 mediator" --> G3T["POST /decisions/query = 404; UI shows Frozen"]
    G4["Gap 4: Missing src/verification/"] -- "Zero Cypher answer verifier or rule engine" --> G4T["Policy/Budget conflicts (S11) & contradictions (S14) unchecked"]
    G5["Gap 5: Empty src/evaluation/ & missing ground truth"] -- "No benchmark QA set or 6-way ablation" --> G5T["90% accuracy & neuro-symbolic thesis claims unverified"]
    G6["Gap 6: Retrieval & Fault-Handling Bugs"] -- "ISS-006 ev_by_claim, ISS-007 fusion 1.0, ISS-015 43s stall" --> G6T["Truncated multi-doc evidence & slow degraded failover"]
```

### 7.2 Mandatory Summary Table B — Architecture Integration Matrix

| Source Component | Destination Component | Interface | Integration Status | Runtime Verified | Problems |
|---|---|---|---|---|---|
| `ORACLE-Dataset` Pipeline | `Project` Ingestion (`ingest_approved_corpus.py`) | Python import + JSON provenance | `IMPLEMENTED — UNVERIFIED` | No (`0` docs pushed) | Extraction cache empty; `0` Kochi docs in AuraDB `d6cee752` |
| `src/ingestion/*` | `src/extraction/pipeline.py` | `DocumentChunk` / `DocumentExtractionSchema` | `VERIFIED COMPLETE` (fixture) | Offline Only | FixtureReplay only; Colab LLM offline |
| `src/extraction/llm.py` (`OpenAICompatibleLLMProvider`) | Colab vLLM (`qwen3.5-9b`) | HTTP `/v1/chat/completions` + `structured_outputs` | `NOT INTEGRATED` | No (Frozen) | Colab `127.0.0.1:8000` only; zero backend tunnel/key |
| `src/extraction/llm.py` (`GoogleGenAIProvider`) | Gemini API | `google-genai==3.7.0` | `PARTIALLY IMPLEMENTED` | No | SDK installed; `GOOGLE_API_KEY` unset |
| `src/embeddings/embedder.py` | Neo4j Vector Index (`chunk_embedding`) | `384`-D float vectors | `VERIFIED COMPLETE` | Yes (Live AuraDB) | `102.26s` cold boot load; `01N01` deprecation logs |
| `src/retrieval/pipeline.py` | `src/knowledge_graph/connection.py` | Pooled Neo4j driver (`neo4j+s://`) | `VERIFIED COMPLETE` | Yes (Live AuraDB) | 4 sequential WAN trips (`1.72s` mean); `ContextBuilder` drops multi-evidence (`ISS-006`) |
| `src/retrieval/pipeline.py` | `src/agents/*` | `RetrievedContext` -> Agent state | `NOT IMPLEMENTED` | No | `src/agents/` empty (`0` lines); `src/models/agent.py` unused stubs |
| `src/agents/*` | `src/verification/*` | Generated claims -> Cypher rules | `NOT IMPLEMENTED` | No | `src/verification/` absent; `src/models/verification.py` unused stub |
| `src/api/routes/*` | `src/retrieval/*` & `GraphReadService` | FastAPI `OracleAppState` DI | `VERIFIED COMPLETE` | Yes (`14` routes live) | Degraded boot stalls `43.0s` (`ISS-015`); missing `/decisions/query` |
| `frontend/src/services/*` | `src/api/routes/*` | Axios HTTP client (`localhost:8000/api/v1`) | `PARTIALLY IMPLEMENTED` | Partial | Agent UI `"LLM frozen"`; History mocked; Login `404`; Graph path fails |

---

## 8. Annotated Repository Structure

### 8.1 `D:\Project_new\Project`
- `src/config/` (`2` files): `.env` loader & injectable `Settings` (`_verify` & timeout config).
- `src/models/` (`6` files): `Document`, `KG` entities/claims, `Retrieval` models (**active**); `agent.py` (`50` lines) & `verification.py` (`28` lines) (**unused stubs**).
- `src/ingestion/` (`8` files): PyMuPDF `pdf_reader.py`, `text_cleaner.py`, page-aware `chunker.py`, `orchestrator.py`, `controlled.py` (`FixtureReplay` + `GraphReadService`).
- `src/extraction/` (`9` files): `schemas.py`, `ontology.py` (symbolic quality gate), `prompts.py`, `pipeline.py`, `llm.py` (`OpenAICompatibleLLMProvider`, `GoogleGenAIProvider`).
- `src/embeddings/` (`3` files): `all-MiniLM-L6-v2` CPU embedder (`384`-D).
- `src/knowledge_graph/` (`6` files): `connection.py` (`DatabaseLifecycleManager`), `schema.py` (`15` additive schema statements), `repository.py`, `canonical.py`, `deduplication.py`.
- `src/retrieval/` (`10` files): `query_analyzer.py`, `vector_retriever.py`, `keyword_retriever.py`, `graph_retriever.py`, `fusion.py`, `context_builder.py`, `entity_resolver.py`, `pipeline.py`.
- `src/api/` (`11` files): FastAPI app factory, `lifespan.py`, dependencies, sanitized error handlers, `14` read/search endpoints.
- `src/agents/` (`__init__.py` = **`0` lines**) & `src/evaluation/` (`__init__.py` = **`0` lines**); `src/verification/` (**absent**).
- `tests/` (`21` offline/component test files = `245` tests + `4` files under `tests/integration/` = `18` tests); `frontend/` (`80+` `.ts`/`.tsx` files, Vite + React 19 + React Flow); `LLM.ipynb`; `launch_oracle.py`; `start_oracle.bat`.

### 8.2 `D:\Project_new\ORACLE-Dataset`
- `01_raw/`–`15_rejected/`: Data acquisition catalog (`20` targets), `10` official PDFs (`92.64 MiB`, `1,683` pages), page/doc audits, OCR/table/visual/spatial manifests, `10` approved pilot batches (`67` pages in `09_oracle_ready/`), `142` cached embeddings (`13_embedding_cache/`, `1.15 MiB`), `0` extraction caches (`12_extraction_cache/`), large-PDF benchmarks (`11_benchmarks/benchmark_results.json`).
- `scripts/` (`17` files): End-to-end dataset audit, split, provenance manifest builder, `ingest_approved_corpus.py`, `run_benchmarks.py`.
- `tests/test_preparation_pipeline.py` (`212` lines, `3` passing integration tests).

---

## 9. Component-Wise Implementation Assessment (Mandatory Table A)

| Component | Intended Capability | Actual Implementation | Status | Completion | Evidence | Remaining Work |
|---|---|---|---|---:|---|---|
| **C01: Project foundation & config** (`5%`) | Env config, typed models, reproducible envs, domain-agnostic core | `Settings` & shared models strong; flood domain hardcoded in 7+ `src/` files; `44` hidden Pyrefly strict errors | `PARTIALLY IMPLEMENTED` | `72.50%` Impl / `67.50%` Ops | `EVID-001`, `EVID-003`, `EVID-018` | Domain-pack loader (`ISS-008`), strict typing cleanup (`ISS-020`) |
| **C02: Dataset engineering & doc processing** (`12%`) | PDF, scans/OCR, tables, GIS, municipal Kochi corpus, resumable batch ingestion | `10` PDFs (`1,683p`) audited, `67p` pilot exported, `358p` chunker fast; OCR/GIS tools absent (`135p` blocked); `10` municipal docs unacquired; `0` in DB | `PARTIALLY IMPLEMENTED` | `70.00%` Impl / `46.00%` Ops | `EVID-005`, `EVID-006`, `EVID-019`, `EVID-020` | Install OCR/GIS, acquire `10` municipal docs, run `ingest_approved_corpus.py` |
| **C03: Knowledge extraction & KG** (`13%`) | Domain-rich Neo4j KG populated via Qwen extraction with strict provenance | Schema (`11` constraints, `17` indexes) & provenance verified, but AuraDB holds ONLY `32` US FEMA fixture nodes (`0` Kochi, `0` Budget, `0` Project) | `PARTIALLY IMPLEMENTED` | `66.00%` Impl / `47.00%` Ops | `EVID-007`, `EVID-008`, `EVID-013`, `EVID-022` | Extract & ingest Kochi pilot corpus (`ISS-003`), add `Organization` & fix `ALLOCATES`/`FUNDS` (`ISS-009`) |
| **C04: GraphRAG & hybrid retrieval** (`15%`) | Vector + keyword + multi-hop + cross-doc synthesis meeting `>=90%` / `<=3s` | Real Vector+Keyword+1–2 hop Graph works; `ContextBuilder` drops >1 evidence (`ISS-006`), `Fusion` inflates single hits (`ISS-007`), `105s` cold boot | `PARTIALLY IMPLEMENTED` | `63.00%` Impl / `54.00%` Ops | `EVID-010`, `EVID-011`, `EVID-016`, `EVID-024` | Fix `ISS-006`/`ISS-007`, batch Cypher round-trips, add local cache/ONNX, global synthesis |
| **C05: Multi-agent reasoning & debate** (`15%`) | 5 Specialists, Router/LangGraph, bounded Debate, Decision Mediator | `src/agents/__init__.py` is `0` lines; `langgraph` missing; `POST /decisions/query` -> `404` | `NOT IMPLEMENTED` | `0.00%` Impl / `0.00%` Ops | `EVID-001`, `EVID-012`, `EVID-027` | Design & build complete specialist + debate + mediator pipeline (`ISS-001`) |
| **C06: Symbolic verification & explainability** (`12%`) | Offline + online Cypher claim validation, budget/CRZ constraint & contradiction checks | Offline extraction gate strong (`31` tests); **0%** online answer/constraint verification (`src/verification/` missing) | `PARTIALLY IMPLEMENTED` | `35.00%` Impl / `28.75%` Ops | `EVID-011`, `EVID-012`, `EVID-013` | Build `src/verification/` Cypher verifier, constraint solver & contradiction detector (`ISS-002`) |
| **C07: Backend & API integration** (`7%`) | Complete authenticated FastAPI for search, decisions, agents, docs & resilient boot | `14` read/search routes live & tested; `/decisions/query`, `/agents/runs/{id}`, `/auth/*`, `/history/*` missing; `43s` DB fail stall (`ISS-015`) | `PARTIALLY IMPLEMENTED` | `48.75%` Impl / `47.50%` Ops | `EVID-011`, `EVID-026`, `EVID-027` | Implement decision/agent/history routes (`ISS-010`), auth/rate limits (`ISS-011`), fix `43s` stall |
| **C08: Frontend & UX** (`6%`) | Live AskOracle (Agents+Debate+Verify), Graph, Docs, History, Login | `Dashboard`, `Graph`, `Docs`, `Reader`, `AskOracle` search live & `tsc` clean; Agent cards `"LLM frozen"`, History mocked, `12` lint warns | `PARTIALLY IMPLEMENTED` | `55.00%` Impl / `43.75%` Ops | `EVID-025`, `EVID-029` | Wire live agent/mediator/verification & history APIs (`ISS-010`), fix 12 `oxlint` warnings |
| **C09: LLM infrastructure & optimization** (`5%`) | Connected, low-latency LLM serving (`Qwen3.5-9B-AWQ` / fallback) with caching | Model on Drive (`7.98 GiB`); Colab runtime **OFFLINE/frozen**, `127.0.0.1:8000` only, `max_model_len=2048`, `366.6s` cold boot; Gemini key unset | `BLOCKED` | `45.00%` Impl / `15.00%` Ops | `EVID-009`, `EVID-015` | Establish remote bridge / tiered online LLM serving + response caching (`ISS-004`) |
| **C10: Testing & research validation** (`7%`) | Comprehensive automated tests + labeled Kochi QA dataset + 6-way ablation | `255/255` tests pass (`11` mutating DB withheld, `pytest-cov` missing); `src/evaluation/` empty; `0` labeled QA items or ablation | `PARTIALLY IMPLEMENTED` | `40.00%` Impl / `33.75%` Ops | `EVID-004`, `EVID-005`, `EVID-012` | Add `pytest-cov`, run isolated DB tests, build 40–60 Kochi QA eval set & 6-way ablation (`ISS-005`) |
| **C11: Deployment, security & docs** (`3%`) | Secure API, Docker/CI, updated README, clean repo, safety disclaimers | Clean Python/JS code scan & error redaction; zero auth/rate limit/Docker/CI; `README.md` at Stage 1; `84` uncommitted Git items | `PARTIALLY IMPLEMENTED` | `43.75%` Impl / `40.00%` Ops | `EVID-001`, `EVID-002`, `EVID-028`, `EVID-031` | Auth/rate limit/prompt guards, Docker/CI, update `README.md`, clean Git tree |

---

## 10. Dataset and Document Processing Assessment

1. **Source Formats Supported:**
   - **Text-based & Large PDFs:** **Fully supported** via PyMuPDF (`src/ingestion/pdf_reader.py`) + optimized page-aware chunker (`ORACLE-Dataset` reduces 358-page `kerala_orange_book_2026.pdf` fragments `<80ch` from `238` to `4`, yielding `649` chunks in `0.3771s`, `2.904 MiB` peak RAM, `100%` page mapping).
   - **CSV / JSON / Manifests:** **Fully supported** for pipeline manifests, provenance manifests, and cached embedding artifacts.
   - **Scanned PDFs / OCR (`135` Class B pages):** **Supported through external preprocessing only — currently BLOCKED** (`tesseract`, `ocrmypdf`, `docling` absent). Three critical statutory/financial documents are **100% scanned images with 0 extractable characters today**: `mha_sdrf_ndrf_norms.pdf` (`11p`), `disaster_management_act_2005.pdf` (`29p`), and `ksdma_lsgdm_plan_report_2019.pdf` (`5p`). Furthermore, `kerala_orange_book_2026.pdf` pp. 1–82 render unreadable ASCII legacy Malayalam fonts.
   - **Tables (`1,025` C pages), Images/Maps (`1,172` D pages), GIS (`220` E pages):** **Partially implemented / Blocked** (`pdfplumber`, `qgis_process`, `geopandas`, `rasterio` missing; only basic manifests exist).
2. **Corpus Completeness for Kochi/Ernakulam Case Study (`NOT READY YET`):**
   - `10` official national/state/district PDFs acquired (`97,135,579 B`, `1,683` pages), `10` verbatim pilot batches (`67` pages across 5 documents) exported and human-approved in `09_oracle_ready/`, and `142` 384-D embeddings cached in `13_embedding_cache/`.
   - **Critical Gaps:** `10` target Kochi municipal sources (Kochi Corporation Budget, Master Plan, Stormwater Drain Plan, Smart City DPRs, municipal GIS) remain unacquired (`ISS-013`), `12_extraction_cache/` has `0` entries, and **`0` documents from `ORACLE-Dataset` are indexed in AuraDB `d6cee752`** (`ISS-003`).

---

## 11. Knowledge Graph and Neo4j Assessment

Live read-only Cypher inspection of Neo4j AuraDB Free (`d6cee752`) confirms:
- **Schema Integrity (`VERIFIED COMPLETE`):** `11` uniqueness constraints and `17` indexes (`ONLINE`), including `chunk_embedding` (`VECTOR`, `384`-D, `COSINE`, `ONLINE`) and `chunk_text_index` (`FULLTEXT`, `ONLINE`).
- **Node Inventory (`32` total):** `Infrastructure: 8`, `Claim: 6`, `Evidence: 6`, `Zone: 4`, `Chunk: 3`, `Risk: 2`, `Document: 1`, `Mitigation: 1`, `Policy: 1`, **`Budget: 0`**, **`Project: 0`**.
- **Relationship Inventory (`48` total):** `MENTIONS: 22`, `ABOUT: 6`, `DERIVED_FROM: 6`, `SUPPORTED_BY: 6`, `CONTAINS: 3`, `HAS_RISK: 3`, `AFFECTS: 2`. Zero (`0`) `REQUIRES`, `FUNDS`, `ALLOCATES`, `LOCATED_IN`, `ADDRESSES`, `REGULATES`, `APPLIES_TO`.
- **Provenance & Integrity (`0` Anomalies):** `0` orphan nodes, `0` duplicate entities, `0` entities without chunks, `0` relationships without provenance, `0` claims without evidence. Every claim links via `(:Claim)-[:SUPPORTED_BY]->(:Evidence)-[:DERIVED_FROM]->(:Chunk)<-[:CONTAINS]-(:Document)`.
- **Domain Substance & Trustworthiness Verdict (`INSUFFICIENT FOR CASE STUDY`):** All `3` chunks (`pages 3, 4, 10`), `6` claims (`uniform confidence=1.0`), and `16` domain entities come exclusively from `DOC-47556119c8318226` (`data/raw/Floods.pdf` — a general US NOAA/FEMA informational pamphlet mentioning US NFIP insurance and 76,000 US dams) replayed deterministically via `FixtureReplayLLMProvider`. **The Knowledge Graph contains zero Kochi/Ernakulam civic data, zero budgets, and zero capital projects (`ISS-003`).**
- **Minor Technical Defects:** Ontology omits `Organization/Authority`, `NaturalFeature`, and `WeatherEvent`, while `repository.py` writes `ALLOCATES` where extraction schemas only define `FUNDS` (`ISS-009`); runtime Cypher emits `01N01` deprecated index procedure warnings (`ISS-016`) and `01N52` missing-property warnings in `deduplication.py` (`ISS-017`).

---

## 12. GraphRAG and Retrieval Assessment

1. **Methodology Classification:** Oracle implements **Entity-Linked Hybrid GraphRAG** (`VectorRetriever` + `KeywordRetriever` + `GraphRetriever` 1–2 hop traversal + `ResultFusionEngine` + `ContextBuilder`), **NOT Microsoft GraphRAG** (no Leiden community clustering, no hierarchical community summaries, no global map-reduce answering).
2. **Demonstrated End-to-End Graph Query Trace (`S09` / Ablation Q1):** Query *"How do flash floods affect roads and buildings in densely populated areas?"* -> `QueryAnalyzer` matches `4` catalog entities -> Vector (`0.8564` on `P03-C0004`, `0.8524` on `P04-C0006`) + Keyword (`2.0039` on `P04-C0006`) + Graph 1–2 hop traversal (`2.50` on `P04-C0006` via `flash floods`, `roads`, `buildings`, `densely populated areas`) -> Fusion promotes **`P04-C0006`** to Rank #1 (`0.9872`, sources `graph+keyword+vector`) above Vector-only #1 `P03-C0004` (`0.8564`) -> `ContextBuilder` returns `5` civic edges (`HAS_RISK`, `AFFECTS`), `6` claims, and `6` evidence records citing pages `[3, 4, 10]`.
3. **Confirmed Retrieval Defects (`ISS-006`, `ISS-007`):**
   - `ContextBuilder` (`src/retrieval/context_builder.py:168-173`) uses `ev_by_claim: dict[str, dict[str, Any]]` with `if cid_ref and cid_ref not in ev_by_claim:`, silently truncating multi-document corroborating/conflicting evidence down to **1 `Evidence` per claim**.
   - `ResultFusionEngine` (`src/retrieval/fusion.py:37-41`) sets `normalized_score = 1.0` whenever `max_score == min_score > 0`, inflating single-hit or homogeneous retriever outputs to `1.0`.
   - False-positive semantic fallback on out-of-corpus domain queries: Kochi budget query `S05` received HTTP `200`, `status="success"` with US FEMA `p. 10` text via vector similarity (`0` matched entities).

---

## 13. Multi-Agent Reasoning Assessment

| Intended Agent / Orchestrator | Implementation File | Actual Status | Input/Output / Tools / Debate / Tests | Verdict |
|---|---|---|---|---|
| Agent 1: **Risk Analysis Agent** | *(None — `src/agents/__init__.py` = `0` lines)* | `NOT IMPLEMENTED` | Zero prompts, tools, Cypher hooks, or tests | **0%** |
| Agent 2: **Infrastructure Planning Agent** | *(None)* | `NOT IMPLEMENTED` | Zero implementation (`src/models/agent.py` has 2 unused dataclasses) | **0%** |
| Agent 3: **Budget Prioritization Agent** | *(None)* | `NOT IMPLEMENTED` | Zero implementation | **0%** |
| Agent 4: **Policy & Compliance Agent** | *(None)* | `NOT IMPLEMENTED` | Zero implementation | **0%** |
| Agent 5: **Mitigation & Preparedness Agent** | *(None)* | `NOT IMPLEMENTED` | Zero implementation | **0%** |
| Agent 6: **Decision Mediator / Synthesis Agent** | *(None)* | `NOT IMPLEMENTED` | `POST /api/v1/decisions/query` -> HTTP `404` | **0%** |
| **LangGraph / Query Router / Debate Manager** | *(None)* | `NOT IMPLEMENTED` | `langgraph`/`langchain` not even installed in `.venv` | **0%** |

> **Correlated-Error Risk Warning:** Sharing a single `Qwen3.5-9B-AWQ` model across all 6 roles risks homogeneous reasoning blind spots unless each specialist is backed by **distinct retrieval scopes, deterministic Cypher sub-queries, structured numerical/policy calculators, and an independent symbolic verification layer**.

---

## 14. Neuro-Symbolic Verification Assessment

1. **What Exists (`~15%` — Offline Extraction Quality Gate Only):** `src/extraction/ontology.py` + `pipeline.py` enforce entity type/relationship compatibility rules (`7` entity labels, `8` relation pairs), verbatim/normalized quote grounding, proposed-vs-approved funding checks, and chunk quarantine (`31` offline tests pass), while `src/knowledge_graph/canonical.py` computes deterministic qualifier/polarity signatures.
2. **What is Missing (`0%` Online Decision Verification):**
   - No `src/verification/` package (`src/models/verification.py` is an unused 28-line dataclass).
   - Zero post-retrieval/post-LLM Cypher claim verification (`S10`/`S15`).
   - Zero deterministic budget limit or CRZ policy conflict checking (`S11` failed with `0` constraint checks).
   - Zero cross-document contradiction detection or resolution (`S14` failed with `0` conflict flags).
   - **Verdict:** Oracle does **not** currently perform online neuro-symbolic verification over generated recommendations.

---

## 15. LLM and Google Colab Infrastructure Assessment

- **Verified Model Specification (`LLM.ipynb` + `Audits/`):** `sanskar003/Qwen3.5-9B-AWQ` (base `Qwen/Qwen3.5-9B`, `Qwen3_5ForConditionalGeneration`, **9B class from model config metadata**, AWQ W4A16 `compressed-tensors` `group_size=128`, `8,570,151,899` bytes / `7.98 GiB`, Apache-2.0, pinned rev `acf12fac67b9591c99f97f6716a9d0e7c20bbff5`) stored persistently in Google Drive (`/content/drive/MyDrive/Oracle_Models/Qwen3.5-9B-AWQ`).
- **Serving Config:** Google Colab Linux VM, `1 × NVIDIA Tesla T4` (`15,360 MiB` VRAM, CC `7.5`), isolated `/content/vllm-env` (`Python 3.12.3`, `vllm==0.29.0`, `torch==2.13.0+cu132`, `--dtype float16 --max-model-len 2048 --max-num-seqs 8 --gpu-memory-utilization 0.8 --host 127.0.0.1 --port 8000 --served-model-name qwen3.5-9b`).
- **Historical Saved Telemetry (NOT live-verified today):** Cold vLLM startup `366.6s` (~6.1 min; earlier Drive FUSE cold load up to `~698s`); VRAM `10,133 / 15,360 MiB`; NL short completions `0.63s–1.47s` (`~32–35 tok/s`); structured JSON extraction `13.69s` (`187p/449c`) to `29.37s` (`420p/1021c`). Stage 5.1 quality Cells `[17]`–`[18]` remain un-executed.
- **Suitability Verdict (`ISS-004`):** `Qwen3.5-9B-AWQ` is viable for **asynchronous offline batch extraction** into `12_extraction_cache/`, but **Colab T4 + `127.0.0.1` + `max_model_len=2048` + `13.7–29.4s` structured calls cannot satisfy interactive multi-agent debate or `<=3s` E2E SLAs** (5 sequential agent/mediator calls would take `~60–120s` estimated, hitting ephemeral Colab idle timeouts and 2K context truncation). Free `google-genai==3.7.0` SDK exists in code as a fallback, but `GOOGLE_API_KEY` is unconfigured.

---

## 16. Backend and API Assessment

- **Architecture & Lifecycle:** Clean FastAPI (`0.165.1`) factory (`src/api/main.py`) with dependency-injected `OracleAppState`, pooled Neo4j driver (`neo4j+s://`), sanitized 500 handler, localhost CORS (`allow_credentials=False`), and degraded-mode fallback.
- **Confirmed Defect (`ISS-015`):** On DB connection outage (`S16`), `EntityResolver.refresh()` executes a 30s-retry Cypher transaction after `db_manager.startup()` already failed, stalling degraded boot for **`42,997.8 ms`**.
- **Discovered Endpoint Inventory (`14` Live Routes, Zero Auth, Zero Rate Limit):**

| Method & Route | Purpose | File | Auth | Operational Status (`2026-12-06`) |
|---|---|---|---|---|
| `GET /api/v1/health` | Liveness probe | `src/api/routes/health.py` | None | `VERIFIED COMPLETE` (`200`, `18.2ms` even in DB outage) |
| `GET /api/v1/ready` | Readiness (AuraDB, vector/fulltext, embedder) | `src/api/routes/health.py` | None | `VERIFIED COMPLETE` (`200` healthy / `503` sanitized on DB outage) |
| `GET /api/v1/system/status` | Subsystem status & unbuilt routes list | `src/api/routes/health.py` | None | `VERIFIED COMPLETE` (`llm_inference="frozen_unavailable_not_required"`) |
| `GET /api/v1/dashboard/summary` | Node/rel/doc counts | `src/api/routes/dashboard.py` | None | `VERIFIED COMPLETE` (Live AuraDB counts) |
| `GET /api/v1/documents`, `/{id}`, `/{id}/chunks` | Read-only document catalog & chunk pages | `src/api/routes/documents.py` | None | `VERIFIED COMPLETE` (Read-only; `404` on missing ID) |
| `GET /api/v1/evidence/{id}` | Provenance evidence inspection | `src/api/routes/evidence.py` | None | `VERIFIED COMPLETE` (`404` on missing ID) |
| `GET /api/v1/graph`, `/summary`, `/search`, `/entity/{id}`, `/entity/{id}/neighbors` | Interactive React Flow graph exploration | `src/api/routes/graph.py` | None | `VERIFIED COMPLETE` (Shortest-path missing) |
| `POST /api/v1/retrieval/search` | Hybrid GraphRAG search + context provenance | `src/api/routes/retrieval.py` | None | `VERIFIED COMPLETE` (`422` validation verified; `1.72s` mean) |
| `POST /api/v1/decisions/query`, `GET /agents/runs/{id}`, `/auth/login`, `/history/*` | Agents, Decision synthesis, Auth, History | *(Listed in `health.py:115-118`)* | — | `NOT IMPLEMENTED` (**HTTP `404`**) |

---

## 17. Frontend Assessment

- **Build & Static Quality:** React `19.2.8` + TypeScript `~6.0.2` (`tsc` = **`0` errors**); `oxlint` (`0` errors, **`12` warnings** across `106` files in `244ms`); JS build bundle secret scan (**`0`** keys/secrets). Windows launcher (`launch_oracle.py`, `start_oracle.bat`) cleanly polls `/api/v1/ready` and shuts down child trees.
- **Page-by-Page Integration Status:**
  - **Connected Live (Read-Only):** `DashboardPage`, `DocumentsPage`, `DocumentReaderPage`, `GraphPage` (except shortest-path button throwing `"not implemented in Stage 8.1"` — `ISS-021`), `AskOraclePage` Hybrid Evidence Search + `EvidenceInspectionModal`, `SettingsPage` System Status section.
  - **Disconnected / Mocked / Disabled:** `AskOraclePage` 5 Specialist Agent cards & Decision Mediator (`"Unavailable (LLM frozen)"`, `queryApi.ts` throws on 404 routes), `HistoryListPage` / `HistoryDetailPage` (populated by mock `historyData.ts` in preview mode; empty in live mode), `LoginPage` (`authApi.ts` calls non-existent `/auth/login`; auto-bypassed in `local_integration`), `SettingsPage` user preferences (`localStorage` only).
- **Academic Demo Verdict:** Visual UX and graph provenance inspection look polished for a **retrieval demo**, but demonstrating multi-agent debate or policy verification in the UI immediately surfaces disabled `"LLM frozen"` panels.

---

## 18. Testing and Quality Assurance Results

- **Fresh `2026-12-06` Totals:** **`266` discovered**, **`255` executed**, **`255` passed (`100%` of executed)**, **`0` failed**, **`11` mutating Neo4j repository tests (`test_neo4j_repository.py`) intentionally withheld**, line coverage = **`null`** (`pytest-cov` absent).
- Breakdown: `245 passed, 18 deselected` in `Project` offline (`109.57s`) + `7 passed` in live read-only AuraDB integration (`51.18s`) + `3 passed` in `ORACLE-Dataset` (`35.02s`).
- **Critical QA Assessment:** Existing tests strongly verify deterministic data pipelines, quality gates, schema idempotency, CPU embeddings, and read-only API contracts, **but rely heavily on `FixtureReplayLLMProvider` / mocked Neo4j sessions for write/LLM paths and completely lack**: (1) agent/debate tests, (2) online verification tests, (3) frontend Playwright tests, (4) `pytest-cov` coverage gates, and (5) any ground-truth evaluation benchmark. *(See `ORACLE_TEST_AND_BENCHMARK_REPORT.md` for full per-file inventory.)*

---

## 19. End-to-End Functional Validation

Across **18 Phase 12 representative E2E scenarios (`S01`–`S18`)** executed non-destructively on `2026-12-06` against live AuraDB `d6cee752` and isolated `TestClient`:
- **`8` PASS:** `S01` factual retrieval (`5,860.7ms` cold call), `S02` page citation (`1,857ms`, `vector+keyword+graph`), `S03` flood risk retrieval (`2,285ms`), `S04` infrastructure retrieval (`2,115ms`), `S09` multi-hop graph (`2,150ms`, 4 entities / 5 rels), `S12` insufficient evidence abstention (`827ms`), `S13` out-of-domain rejection (`721ms`), `S17` input validation (`422`/`404`). *(Note: `S01`, `S03`, `S04` pass at the retrieval layer only without LLM synthesis or specialist agents.)*
- **`5` PARTIAL / INCONCLUSIVE / BLOCKED:** `S06` policy (`1,402ms`, US NFIP only, no Policy Agent), `S07` mitigation (`1,445ms`, no Mitigation Agent), `S15` LLM failure (`status` reports frozen cleanly; `/decisions/query` -> `404`), `S16` DB failure (`/ready` `503` sanitized, **but `42,997.8ms` degraded startup stall** `ISS-015`), `S18` load (`10/10` + `4/4` `200`, concurrent wall `3,348ms`).
- **`5` FAIL:** `S05` Kochi budget false-positive (`1,281ms`, returned US FEMA `p.10` for Perandoor canal query), `S08` cross-document (`no_relevant_context`, 0 Kochi docs in DB), `S10` multi-agent (`POST /decisions/query` = `404`), `S11` policy/budget conflict (`0` constraint checks), `S14` document contradiction (`0` contradiction checks).

---

## 20. Performance Benchmark Results

### 20.1 Mandatory Summary Table C — Performance Assessment

| Metric | Previous Observation | Target | Current Measured Result (`2026-12-06`) | Gap | Status |
|---|---:|---:|---:|---:|---|
| **Backend Cold Startup** | `49.34 s` (Stage 8) | Fast (`<15 s` est.) | **`105.03 s`** (`105,030.24 ms`) | **`+55.69 s` regression** (`102,263.67 ms` = `97.4%` HF/PyTorch load) | `BROKEN` / Bottleneck |
| **Warm App Init (Embedder Preloaded)** | N/A | `<5 s` (est.) | **`5,483.33 ms`** (`5.48 s`) | Near threshold | `VERIFIED COMPLETE` |
| **Degraded Startup (Unreachable DB)** | Unknown | Fail-fast (`<5 s` est.) | **`42,997.80 ms`** (`43.00 s`) | `EntityResolver.refresh()` 30s retry bug | `BROKEN` (`ISS-015`) |
| **Warm Retrieval Latency (Mean / P95, `N=10`)** | `3,541 ms` median / `8,007 ms` P95 | **`<= 3,000 ms`** *(ambiguous)* | **`1,724.88 ms` mean / `2,069.22 ms` P95** *(32 nodes, no LLM)* | Meets retrieval-only target, leaves `<1.0 s` headroom for agents | `PARTIALLY IMPLEMENTED` |
| **4-Thread Concurrent Retrieval** | `4.30 s` median (Stage 8 fan-out) | `<= 3,000 ms` | **`3,348.37 ms` wall** (`3/4` `3.06–3.34 s`) | Exceeds `3.0 s` under 4-thread load | `PARTIALLY IMPLEMENTED` |
| **End-to-End Multi-Agent Response** | N/A | **`<= 3,000 ms`** | **`null`** *(agents missing)* | Colab Qwen `13.7–29.4s`/call -> `~60–120s` est. unoptimized | `NOT IMPLEMENTED` |
| **Colab vLLM Cold Start (Historical)** | `~698 s` (Drive FUSE) | N/A | **`null` live** (`366.6 s` saved Stage 3) | Incompatible with cold interactive startup | `BLOCKED` |
| **Large-PDF Scaling (`358p`)** | Unmeasured | Scalable ingestion | Audit `9.82s`, Chunk `0.377s` (`649` chunks), Embed `52.83s -> 1.05s` | Fast text/embed cache; OCR & LLM extraction untested | `PARTIALLY IMPLEMENTED` |
| **Retrieval Accuracy** | Unmeasured | **`>= 90%`** *(undefined)* | **`unknown`** *(no labeled dataset)* | Unmeasurable until `src/evaluation/` + gold QA exist | `NOT IMPLEMENTED` |

### 20.2 Key Benchmark Insights (`task-2499`)
- **Critical Path Breakdown (`N=10` warm retrieval):** `entity_resolution_and_analysis` (`0.52 ms`) + `vector` (`463.64 ms`) + `keyword` (`376.92 ms`) + `graph` (`440.11 ms`) + `fusion` (`0.13 ms`) + `context_builder` (`433.66 ms`) = `1,715.07 ms` pipeline total (`1,724.88 ms` HTTP round-trip). **99.9% of warm latency comes from 4 sequential Neo4j AuraDB WAN round-trips.**
- **Empirical Anti-Pattern Warning:** Stage 8 proved naive `ThreadPoolExecutor(3)` parallel fan-out against AuraDB Free **worsened** latency (`2.77s -> 4.30s` median, `7.00s -> 11.02s` P95) due to simultaneous WAN TLS contention. Optimizing requires **consolidating Cypher statements into 1–2 composite trips** plus `local_files_only=True` / ONNX embeddings (`ISS-014`).
- **Realism of Target `<= 3s`:** Achievable for **hybrid retrieval-only** (`~0.6–0.9s` est. after Cypher batching), **NOT achievable on free Colab T4 `Qwen3.5-9B-AWQ` (`13.7–29.4s`/structured call)** for full multi-round multi-agent debate without either switching online synthesis to a low-latency inference endpoint/API or scoping online queries to single-turn synthesis over cached/pre-extracted knowledge.

---

## 21. Research and Academic Validation

### 21.1 Mandatory Summary Table D — Research Objective Assessment

| Research Objective | Implementation Evidence | Evaluation Evidence | Achieved? | Remaining Work |
|---|---|---|---|---|
| **RO-1: Domain-Agnostic Neuro-Symbolic Core** | Core schema/ontology works, **but** hardcoded flood ontology & keywords across 7+ `src/` files (`ISS-008`) | Zero cross-domain test or domain-pack swap verified | **No** (`Partial`) | Extract pluggable `DomainPack` loader (`T-10`) |
| **RO-2: Provenance-Preserving Hybrid GraphRAG** | Hybrid Vector+Keyword+1–2 hop Graph + `Claim->Evidence->Chunk->Document` chain works (`ISS-006`/`ISS-007` defects minor) | Live ablation (3 queries) proves graph promotes multi-signal chunks (`P04-C0006`); **`>=90%` accuracy unmeasured** | **Partially** (Engineering verified; IR metrics unknown) | Fix `ISS-006`/`ISS-007`, measure `P@K`, `Recall@K`, `MRR`, `NDCG` on Kochi gold set |
| **RO-3: Multi-Agent Reasoning & Adversarial Debate** | `src/agents/` = `0` lines; zero specialists, zero LangGraph, zero debate, zero Mediator (`ISS-001`) | `0` experiments; `/decisions/query` = `404` | **No** (`0%`) | Implement 5 specialists + bounded debate + Mediator (`T-05`) |
| **RO-4: Deterministic Online Symbolic Verification** | Offline extraction quality gate (`ontology.py`) passes 31 tests; `src/verification/` = **missing** (`ISS-002`) | S11 (conflict) & S14 (contradiction) failed `0` checks | **No** (Offline gate only; Online `0%`) | Build `src/verification/` Cypher & rule engine (`T-06`) |
| **RO-5: Kochi / Ernakulam Case Study & Grounded Benchmarks** | `10` PDFs audited, `67p` pilot ready on disk, **`0` Kochi docs in AuraDB** (`32` US FEMA nodes only) | `src/evaluation/` empty; `0` labeled QA pairs; `0` 6-way ablation experiments | **No** | Ingest Kochi pilot (`T-03`), build `40–60` QA benchmark & run 6-way ablation (`T-08`) |

### 21.2 Research Novelty & Evaluation Requirements
- **Grounded Attribution Distinction:** Project Oracle's implemented GraphRAG is an **engineering adaptation of Entity-Linked Hybrid GraphRAG with strict Claim/Evidence provenance** (NOT Microsoft Leiden Community GraphRAG). Its **claimed novel contributions** (multi-agent flood debate + online Cypher symbolic constraint verification) have **zero implementation and zero evaluation evidence today**.
- **Required Ablation Plan (`T-08`):** Cannot defend thesis claims without evaluating identical queries across all 6 configurations: *(1) Standalone LLM, (2) Vector RAG, (3) GraphRAG without Agents, (4) GraphRAG + Multi-Agent, (5) GraphRAG + Debate, (6) Complete Oracle + Symbolic Verification* on `Precision@K`, `Recall@K`, `MRR`, `NDCG`, `Context Precision/Recall`, `Answer Faithfulness`, `Claim Grounding Rate`, `Citation Completeness`, `Abstention Rate`, and `Latency`.

---

## 22. Security and Reliability Assessment

- **Verified Strengths (`EVID-028`, `EVID-030`):** Parameterized Neo4j Cypher throughout; `0` instances of `shell=True`, `eval()`, `exec()`, `pickle`, `yaml.load()`, HTTP `verify=False`, or `allow_origins=["*"]` in first-party Python code; clean JS bundle secret scan (`0` secrets); `_sanitize_error_text()` scrubs DB passwords and remote hostnames in health probes and logs.
- **Security & Reliability Gaps:**
  - **Zero API Authentication & Rate Limiting (`ISS-011`):** All 14 endpoints are open; `/auth/login` does not exist; unsafe to expose beyond localhost.
  - **No Indirect Prompt-Injection Defenses (`ISS-011`):** External PDF chunk text is interpolated directly into LLM prompts without structural delimiters or instruction-sanitization guards.
  - **Degraded DB Boot Stall (`ISS-015`):** `42,997.8 ms` stall when AuraDB is unreachable because `EntityResolver.refresh()` attempts a 30s-retry Neo4j read after startup failed.
  - **Human-Supervised Safety Framing (`ISS-025`):** While backend/docs describe decision-support intent, `AskOraclePage` lacks an explicit disaster-planning disclaimer warning against acting on incomplete or unverified output.

---

## 23. Technical Debt and Scalability

- **Immediate Technical Debt:** ContextBuilder 1-evidence truncation (`ISS-006`), Fusion `1.0` inflation (`ISS-007`), `ALLOCATES`/`FUNDS` & missing `Organization` (`ISS-009`), Neo4j `01N01`/`01N52` warnings (`ISS-016`, `ISS-017`), `44` hidden Pyrefly `--preset default` strict errors (`ISS-020`), `12` React `oxlint` warnings (`ISS-021`), stale `README.md` (`ISS-022`), `84` uncommitted Git items (`ISS-024`), and absent `pytest-cov` / CI/CD (`ISS-018`, `ISS-019`).
- **Scalability Assessment (Measured vs. Estimated):**
  - *Document Audit & Storage Chunking:* **Measured** linear scaling up to `358` pages (`9.82s` audit, `0.377s` chunking, `5.18 MiB` RAM, `1.05s` cached embeddings).
  - *AuraDB Free Tier & Sequential Query Latency:* **Measured** `1.72s` mean on `32` nodes; **analytically estimated** to hit AuraDB Free node/relationship limits (`200k` nodes / `400k` rels cap) and higher vector/fulltext traversal latency at `100s–1,000s` of full-extracted documents unless batched/paginated and upgraded beyond free tier for multi-user load.
  - *Multi-User Concurrency:* `4` simultaneous search requests hit `3,348ms` wall (`3/4 > 3s`). Full multi-agent Colab concurrency is **unverified** and bounded by Colab `--max-num-seqs 8` and T4 memory.

---

## 24. Detailed Completion Scorecard

Using Section 23's exact provisional weights across **47 atomic requirements (`100.0%` total weight)** *(complete per-requirement breakdown in `ORACLE_COMPLETION_MATRIX.csv`)*:

| Component | Weight | Weighted Impl % | Weighted Ops % | Weighted Contribution (Impl / Ops) | Partially Unevaluated Reqs |
|---|---:|---:|---:|---:|---|
| C01: Project foundation & config | `5.0%` | `72.50%` | `67.50%` | `3.625%` / `3.375%` | `0/4` |
| C02: Dataset engineering & doc processing | `12.0%` | `70.00%` | `46.00%` | `8.400%` / `5.520%` | `1/5` (`REQ-02.5`) |
| C03: Knowledge extraction & KG | `13.0%` | `66.00%` | `47.00%` | `8.580%` / `6.110%` | `1/5` (`REQ-03.3`) |
| C04: GraphRAG & hybrid retrieval | `15.0%` | `63.00%` | `54.00%` | `9.450%` / `8.100%` | `1/5` (`REQ-04.5`) |
| C05: Multi-agent reasoning & debate | `15.0%` | `0.00%` | `0.00%` | `0.000%` / `0.000%` | `0/4` |
| C06: Symbolic verification & explainability | `12.0%` | `35.00%` | `28.75%` | `4.200%` / `3.450%` | `0/4` |
| C07: Backend & API integration | `7.0%` | `48.75%` | `47.50%` | `3.413%` / `3.325%` | `0/4` |
| C08: Frontend & user experience | `6.0%` | `55.00%` | `43.75%` | `3.300%` / `2.625%` | `0/4` |
| C09: LLM infrastructure & optimization | `5.0%` | `45.00%` | `15.00%` | `2.250%` / `0.750%` | `2/4` (`REQ-09.1`, `REQ-09.2`) |
| C10: Testing & research validation | `7.0%` | `40.00%` | `33.75%` | `2.800%` / `2.362%` | `0/4` |
| C11: Deployment, security & documentation | `3.0%` | `43.75%` | `40.00%` | `1.312%` / `1.200%` | `0/4` |
| **TOTAL** | **`100.0%`** | **`47.33%`** | **`36.82%`** | **`47.33%` / `36.82%`** | **`5/47` (`10.64%` count, `10.50%` wt)** |

- **Operational Completion Bounds (due to offline LLM blocking live verification):** **`34.94%` (lower bound) — `42.20%` (upper bound)**.
- **Readiness Indexes:** Integration Readiness **`42%`** | Test & Eval Readiness **`33.75%`** | Academic Demo Readiness **`40%`** | Research Validation Readiness **`15%`** | Production Readiness **`0 / 8 Release Gates Passed` (`NOT READY`)**.

---

## 25. Completed Work
- Deterministic PyMuPDF ingestion, text cleaning, storage-aware 358-page chunker (`649` chunks in `0.377s`), and `ORACLE-Dataset` curation/export of `10` Kochi pilot PDF batches (`67` pages) + `142` cached embeddings.
- Neo4j AuraDB `d6cee752` schema (`11` constraints, `17` `ONLINE` indexes), strict `Claim->Evidence->Chunk->Document` provenance (`0` orphans), canonical deduplication, and `DatabaseLifecycleManager` sanitized health probes.
- Real CPU `all-MiniLM-L6-v2` embeddings + working hybrid Vector/Keyword/1–2 hop Graph retrieval (`245` offline + `7` live DB read-only + `3` dataset tests pass).
- FastAPI `14`-route read/search backend + TypeScript-clean React 19 UI shell (`Dashboard`, `Graph`, `Documents`, `DocumentReader`, `AskOracle` evidence search) + `launch_oracle.py`.

## 26. Partially Completed Work
- Dataset corpus (`10` PDFs acquired, `10` municipal portal PDFs missing, `135` OCR pages blocked, `0` indexed in DB).
- Knowledge Graph population (`32` US FEMA fixture nodes only; Kochi data absent; ontology lacks `Organization`/`NaturalFeature`/`WeatherEvent`; `ALLOCATES`/`FUNDS` mismatch).
- GraphRAG pipeline (`ContextBuilder` truncates >1 evidence per claim; `Fusion` single-hit inflation; no global synthesis).
- Symbolic Verification (offline extraction gate implemented; online answer/constraint/contradiction verifier `0%`).
- Frontend integration (`AskOracle` Agent panels disabled `"LLM frozen"`, `History` mocked, `Login` 404 bypassed, `Graph` shortest-path unimplemented).
- LLM serving (Drive weights + saved Cell `[13]`/`[19]` Colab logs exist, but server offline/localhost-only with `2048` context limit).

## 27. Missing and Remaining Work
- **P0:** 5 specialist agents, LangGraph router, Debate Manager, Decision Mediator (`src/agents/`); online Cypher claim/policy/budget/contradiction verification (`src/verification/`); ingesting Kochi corpus into AuraDB; authenticated low-latency/bridge LLM setup; 40–60 Kochi QA evaluation benchmark + 6-way ablation (`src/evaluation/`).
- **P1/P2:** Backend routes (`/decisions/query`, `/agents/runs/{id}`, `/graph/path`, `/history/*`, auth/rate limits), fixing `ISS-006`, `ISS-007`, `ISS-015` (43s DB fail stall), `ISS-014` (`105s` cold start + 4-trip latency), installing OCR/GIS stack (`tesseract`/`ocrmypdf`), extracting pluggable DomainPack (`ISS-008`), Neo4j `SEARCH` syntax, Docker/CI, `pytest-cov`, and updating `README.md`.

---

## 28. Critical Problems and Root Causes

The five critical architectural/project blockers are:
1. **Unbuilt Cognitive Layers (`ISS-001`, `ISS-002`):** Development completed Phases 1–8 (data ingestion, Neo4j schema, embeddings, retrieval, and read-only frontend/backend) while `src/agents/`, `src/verification/`, and `src/evaluation/` remained empty placeholders.
2. **Corpus Mismatch (`ISS-003`):** Controlled Stage 7.1 testing used `FixtureReplayLLMProvider` over `Floods.pdf` (`32` US FEMA nodes) while deferring Kochi pilot extraction, leaving AuraDB without Kerala/Ernakulam budgets, projects, or policies.
3. **Ephemeral, Unbridged LLM Serving (`ISS-004`):** Colab `Qwen3.5-9B-AWQ` serves only locally inside Colab (`127.0.0.1:8000`) with `max_model_len=2048` and `13.7–29.4s` structured calls, making synchronous multi-agent invocation impossible today.
4. **Sequential WAN & Uncached Startup Latency (`ISS-014`, `ISS-015`):** PyTorch/HF hub loading adds `102.26s` to cold startup, 4 sequential AuraDB round-trips consume `1.72s` warm, and `EntityResolver` triggers a `43.0s` degraded boot stall during DB failure.

## 29. Risk Register (Mandatory Table E)

| Issue ID | Severity | Component | Root Cause | Impact | Solution | Effort *(Est.)* |
|---|---|---|---|---|---|---|
| **ISS-001** | **P0** | Multi-Agent (`C05`) | Development stopped at Stage 8.1 UI/retrieval without building `src/agents/` or installing `langgraph` | Core thesis multi-agent & debate claim unimplemented (`0%`) | Implement 5 specialists, router, 1–2 round debate & Mediator | `10–16d` |
| **ISS-002** | **P0** | Verification (`C06`) | Only offline extraction gate built; `src/verification/` never created | Zero online claim, budget, CRZ policy, or contradiction checking (`S11`, `S14` fail) | Build CypherClaimVerifier, ConstraintValidator & ContradictionDetector | `6–10d` |
| **ISS-003** | **P0** | Knowledge Graph (`C03`) | Controlled Stage 7.1 used `FixtureReplayLLMProvider` on `Floods.pdf`; Kochi pilot un-ingested | AuraDB holds `32` US FEMA nodes (`0` Kochi, `0` Budget, `0` Project); `S05`/`S08` fail | Extract & ingest `10` approved Kochi batches (`67p`) into AuraDB | `3–5d` |
| **ISS-004** | **P0** | LLM Infra (`C09`) | Free Colab T4 + Drive FUSE (`366.6s` boot), `127.0.0.1:8000`, `2048` context cap, currently frozen | Blocks extraction, multi-agent calls, and `<=3s` SLA (`~60–120s` est. unoptimized) | Bridge/upgrade online LLM tier, split offline batch extraction, cache prompts | `3–6d` |
| **ISS-005** | **P0** | Evaluation (`C10`) | `src/evaluation/__init__.py` empty (`0` lines); no gold QA benchmark constructed | `>=90%` accuracy & neuro-symbolic ablation claims unsubstantiated | Curate `40–60` Kochi QA pairs & run 6-config ablation harness | `6–9d` |
| **ISS-006** | **P1** | Retrieval (`C04`) | `ContextBuilder` `ev_by_claim` stores single dict instead of list per `claim_id` | Drops multi-document corroboration/conflicts silently | Store `list[dict]` per `claim_id` in `context_builder.py` | `1–2d` |
| **ISS-007** | **P1** | Retrieval (`C04`) | `ResultFusionEngine` maps uniform/single-hit lists to `1.0`; lacks domain guard (`S05`) | Inflates weak vector matches & returns US FEMA chunk for Kochi budget query | Calibrated normalization / RRF + negative domain checks | `2–3d` |
| **ISS-008** | **P1** | Architecture (`C01`) | Flood node/relation/keyword/prompt constants hardcoded across 7+ `src/` modules | Violates domain-agnostic framework claim | Extract configurable `DomainPack` loader | `4–6d` |
| **ISS-009** | **P1** | Ontology (`C03`) | Missing `Organization`, `NaturalFeature`, `WeatherEvent`; `ALLOCATES` vs `FUNDS` mismatch | Entity coercion errors & lost budget allocation relations | Sync ontology/schemas/repository & add missing entity types | `1–2d` |
| **ISS-010** | **P1** | Backend/UI (`C07/C08`) | Stage 8.1 omitted `/decisions/query`, `/agents/runs/{id}`, `/graph/path`, `/history/*` | AskOracle Agent/History/Login/Path panels non-functional or mocked live | Implement missing routes & wire React panels | `4–6d` |
| **ISS-011** | **P1** | Security (`C11`) | Local single-user assumption skipped API auth, rate limiting & prompt delimiters | Unsafe outside localhost; indirect PDF prompt-injection risk | Add bearer/API-key auth, rate limiter & strict prompt delimiters | `3–5d` |
| **ISS-012** | **P1** | Dataset (`C02`) | `tesseract`, `ocrmypdf`, `docling`, `qgis_process`, `geopandas`, `rasterio` missing | `135` Class B OCR pages (incl. DM Act 2005, SDRF Norms) unreadable | Install OCR/GIS binaries & preprocess scanned/Malayalam PDFs | `3–5d` |
| **ISS-013** | **P1** | Dataset (`C02`) | Municipal portals require manual browser/CAPTCHA collection | `10` Kochi budget/drain/masterplan/GIS docs unacquired | Manually download & register remaining municipal files | `2–4d + collect` |
| **ISS-014** | **P1** | Performance (`C04`) | PyTorch/HF hub network check (`102.26s` load) + 4 sequential AuraDB trips (`1.72s` mean) | `105.03s` cold startup & `3.35s` 4-thread concurrent latency (>3s) | `local_files_only=True`/ONNX + 1–2 composite Cypher queries | `3–5d` |
| **ISS-015** | **P1** | Reliability (`C07`) | `lifespan.py` runs `EntityResolver.refresh()` (30s retry) even when DB startup failed | **`42,997.8 ms` stall** on unreachable DB boot (`S16`) | Guard `EntityResolver.refresh()` on DB readiness | `0.5d` |
| **ISS-016..024** | **P2/P3** | KG/QA/Docs | `01N01`/`01N52` Neo4j warnings, missing `pytest-cov`/Docker/CI, `44` hidden Pyrefly errors, `12` lint warnings, stale `README.md`, `confidence=1.0`, `84` Git clutter items | Log noise, unknown coverage, stale docs, repo clutter | Targeted cleanup across `repository`, `pyproject.toml`, `frontend`, `README.md` | `6–10d` total |

*(Complete 24-issue register with reproduction steps and acceptance criteria recorded in `ORACLE_ISSUE_REGISTER.csv`.)*

---

## 30. Prioritized Solutions

1. **Immediate Targeted Fixes (No LLM Required — `3–4` dev-days est.):** Fix `EntityResolver` 43s DB-failure stall (`ISS-015`), `ContextBuilder` multi-evidence list (`ISS-006`), `ResultFusionEngine` single-hit inflation (`ISS-007`), Ontology `Organization`/`ALLOCATES` (`ISS-009`), and `local_files_only=True` embedder loading (`ISS-014`).
2. **Adopt Two-Tier LLM Serving Architecture (`ISS-004`):** Keep `Qwen3.5-9B-AWQ` on Colab for **offline batch document extraction** into `12_extraction_cache/`; pair with a fast accessible endpoint (authenticated GPU tunnel or free/low-cost fast API fallback + backend response cache) for interactive multi-agent query synthesis.
3. **Populate Kochi KG Using Existing Pipeline (`ISS-003`):** Run OCR on DM Act 2005 / SDRF Norms (`ISS-012`) + extract and ingest the `10` approved Kochi pilot batches (`67p`) into AuraDB `d6cee752` (or an isolated validation instance) via `ingest_approved_corpus.py`.
4. **Build Lean, Typed Multi-Agent + Symbolic Verification Core (`ISS-001`, `ISS-002`):** Implement 5 focused specialist prompts/tools + 1-round structured critique + Decision Mediator, followed immediately by deterministic `CypherClaimVerifier`, budget/CRZ `ConstraintValidator`, and `ContradictionDetector`.

---

## 31. Development Dependency Graph

```mermaid
flowchart TD
    T0["T-01: Fix 43s Stall + ContextBuilder + Fusion + Ontology"]
    T1["T-02: Restore LLM Inference & Authenticated Bridge"]
    T2["T-03: Extract & Ingest 67p Kochi Pilot into AuraDB"]
    T3["T-04: Install OCR/GIS & Acquire Municipal Docs (Parallel)"]
    T4["T-05: Implement 5 Specialists + Router + Debate + Mediator"]
    T5["T-06: Implement Online Cypher Verifier & Policy/Budget Rules"]
    T6["T-07: Expose /decisions/query + Wire AskOracle UI"]
    T7["T-08: Build 40-60 Kochi Eval QA Set & Run 6-Way Ablation"]
    T8["T-09..11: Batch Cypher Latency, DomainPack, Auth, Docker, README"]

    T0 --> T2
    T1 --> T2
    T2 --> T4
    T3 -.-> T2
    T1 --> T4
    T4 --> T5
    T2 --> T5
    T5 --> T6
    T6 --> T7
    T6 --> T8
```

---

## 32. Recommended Completion Roadmap (Mandatory Table F)

| Task | Priority | Dependency | Estimated Effort *(Estimate)* | Acceptance Criteria |
|---|---|---|---|---|
| **T-01:** Core retrieval/failover/schema fixes (`ISS-006`, `007`, `009`, `015`) | P1 | None | `3–4` dev-days | Multi-evidence kept per claim; `<5s` DB-fail boot; aligned `ALLOCATES`/`FUNDS` & `Organization` |
| **T-02:** LLM serving bridge & two-tier separation (`ISS-004`) | P0 | Team infra decision | `3–6` dev-days | `/system/status` reports LLM `online`; structured JSON extraction passes cleanly |
| **T-03:** Ingest `67p` Kochi pilot corpus into AuraDB (`ISS-003`) | P0 | `T-01`, `T-02` | `3–5` dev-days | `>=5` Kochi/Kerala docs persisted with `Budget`, `Project`, `Policy`, `Risk`, `Zone`, `0` dangling provenance |
| **T-04:** OCR/GIS toolchain & manual Kochi acquisition (`ISS-012`, `013`) | P1 | Binaries + manual download | `5–8` dev-days + collection | `135` Class B pages text-extracted; Kochi budget/drain PDFs ingested |
| **T-05:** Build 5 Specialists, Router, Debate & Mediator (`ISS-001`) | P0 | `T-02`, `T-03` | `10–16` dev-days | Distinct specialist outputs + 1-round critique + cited Mediator synthesis pass tests |
| **T-06:** Build `src/verification/` Cypher & rule validator (`ISS-002`) | P0 | `T-03`, `T-05` | `6–10` dev-days | Claims tagged `verified`/`qualified`/`rejected`; `S11` conflict & `S14` contradiction caught |
| **T-07:** Wire `/decisions/query`, `/agents/runs/{id}`, `/graph/path`, UI (`ISS-010`) | P1 | `T-05`, `T-06` | `4–6` dev-days | End-to-end AskOracle live demo works without `"LLM frozen"` placeholders |
| **T-08:** Kochi `40–60` QA benchmark & 6-way ablation (`ISS-005`) | P0 | `T-06`, `T-07` | `6–9` dev-days | Measured `P@K`, `Recall@K`, `MRR`, `Faithfulness`, `Grounding` across all 6 baselines |
| **T-09..11:** Performance (`ISS-014`, `016`), `DomainPack` (`ISS-008`), Security/CI/Docs | P1/P2 | `T-01`..`T-07` | `10–16` dev-days | Cold boot `<15s`, P95 `<1s` retrieval, Auth+Rate limits active, `README` accurate |

---

## 33. Final-Year Demonstration Readiness

- **Current Readiness:** **`40%` — Conditional Retrieval & Knowledge Graph UI Demo ONLY.** The team can safely demonstrate PDF audit/chunking, live Neo4j AuraDB schema/provenance (`32` nodes), 1–2 hop GraphRAG retrieval, and the React Flow Graph/Document/Evidence inspector.
- **What CANNOT Be Demonstrated Today:** Live Kochi/Ernakulam flood analysis (DB only has US FEMA brochure), budget/project trade-offs (`0` Budget/Project nodes), multi-agent debate (`404` / UI says `"LLM frozen"`), or online symbolic constraint verification. Attempting a full decision-support demo before completing **`T-01`–`T-07`** would fail examiner scrutiny.

---

## 34. Production Readiness Assessment

| Production Release Gate | Current Result | Verdict |
|---|---|---|
| Gate 1: Core functional completeness (Multi-agent + Online verification) | `0%` Agents / `0%` Online Verification | **FAIL** |
| Gate 2: Representative verified corpus & provenance | `32` US FEMA nodes (`0` Kochi docs) | **FAIL** |
| Gate 3: API authentication, RBAC & rate limiting | None implemented (`14` unauthenticated routes) | **FAIL** |
| Gate 4: End-to-end SLA (`<=3s` latency under concurrency) | Concurrent retrieval `3.35s`; full multi-agent unmeasured | **FAIL** |
| Gate 5: Resilience & fast failover | `43.0s` degraded DB startup stall; `105.0s` cold boot | **FAIL** |
| Gate 6: Quantified evaluation & safety guardrails | No benchmark suite, no prompt-injection guards | **FAIL** |
| Gate 7: Automated coverage & UI/E2E verification | Coverage `null` (`pytest-cov` absent), `0` Playwright tests | **FAIL** |
| Gate 8: Reproducible containers, CI/CD & observability | Zero Dockerfile, CI/CD, or metrics exporters | **FAIL** |

**Overall Production Verdict:** **`NOT READY` (`0 / 8` Release Gates Passed).**

---

## 35. Final Technical Verdict & Mandatory Table G

### 35.1 Mandatory Summary Table G — Project Readiness Summary

| Assessment | Score/Status | Confidence | Evidence | Main Blocker |
|---|---:|---|---|---|
| **Implementation completion** | **47.33%** | High | 47-req weighted audit (`ORACLE_COMPLETION_MATRIX.csv`) | `C05` Multi-agent (`0%`) & `C06` online verification missing |
| **Verified operational completion** | **36.82%** (`[34.94%, 42.20%]`) | High | Live AuraDB + FastAPI benchmarks + 255 tests | Frozen Colab LLM, empty Kochi KG, unbuilt cognitive tiers |
| **Architecture integration** | **42% / PARTIAL** | High | Execution path & Table B integration matrix | No Colab bridge, empty `src/agents/`, missing `src/verification/` |
| **Dataset readiness** | **46.0% / PARTIAL** | High | `10` PDFs (`1,683p`) audited, `67p` pilot exported | Missing OCR (`135p` blocked), GIS tools, `10` municipal PDFs |
| **Knowledge Graph readiness** | **47.0% / NOT READY FOR CASE STUDY** | High | AuraDB `d6cee752` query (`32` nodes, `48` rels) | Only 1 US FEMA brochure (`0` Kochi, `0` Budget, `0` Project) |
| **GraphRAG readiness** | **54.0% / PARTIAL** | High | Hybrid retrieval + 3-query ablation + `1.72s` mean | Single-evidence bug (`ISS-006`), single-hit `1.0` (`ISS-007`), no global synthesis |
| **Multi-agent readiness** | **0.0% / NOT IMPLEMENTED** | High | `src/agents/` = `0` lines; `/decisions/query` -> `404` | Zero specialists, router, debate, or Mediator |
| **Symbolic verification readiness** | **28.75% / OFFLINE GATE ONLY** | High | `ontology.py` vs absent `src/verification/` | Zero online Cypher claim/policy/budget/contradiction checking |
| **Testing readiness** | **33.75% / UNIT STRONG, EVAL MISSING** | High | `255/255` tests pass; `src/evaluation/` = `0` lines | Coverage `null`, `11` mutating DB withheld, zero QA eval/ablation |
| **Academic demonstration readiness** | **40% / CONDITIONAL (Retrieval Demo Only)** | High | React + FastAPI + AuraDB live retrieval | Agent panels `"LLM frozen"`, US brochure in DB, `S05/08/10/11/14` fail |
| **Research validation readiness** | **15% / NOT READY** | High | `0` labeled QA pairs or ablation measurements | `90%` accuracy, `<=3s` E2E & ablation claims empirically unsupported |
| **Production readiness** | **NOT READY (`0 / 8` Gates)** | High | Security/DevOps/E2E evaluation | No auth/rate limit, no Docker/CI, `105s` cold / `43s` fail boot |

---

## 36. Evidence and Reproduction Appendix & Final 25 Audit Questions

### 36.1 Quick Reproduction Commands (Verified Read-Only)
- Offline tests (`245 passed`): `D:\Project_new\Project\.venv\Scripts\python.exe -m pytest -m "not integration" -q`
- Live AuraDB read-only integration (`7 passed`): `D:\Project_new\Project\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_neo4j_schema.py tests/integration/test_aura_retrieval_readonly.py -v`
- Dataset tests (`3 passed`): `D:\Project_new\ORACLE-Dataset\.venv\Scripts\python.exe -m pytest D:\Project_new\ORACLE-Dataset\tests -v`
- Frontend check (`0` tsc errors, `0` oxlint errors, `12` warnings): `cd D:\Project_new\Project\frontend && npx tsc -b --noEmit && npm run lint`
- Complete Evidence Ledger & Benchmark Logs: `docs/audit/2026-12-06/ORACLE_AUDIT_EVIDENCE.md` & `docs/audit/2026-12-06/ORACLE_TEST_AND_BENCHMARK_REPORT.md`.

---

### 36.2 Direct Answers to All 25 Mandatory Audit Questions (Section 29)

1. **What is Project Oracle's actual current development state?**  
   Project Oracle is at a mid-project engineering milestone (Stage 8.1+): it has a functional PDF audit/curation pipeline, Neo4j AuraDB schema/provenance model, real CPU embeddings, hybrid GraphRAG retrieval, and a live read-only FastAPI + React 19 UI, **while lacking multi-agent reasoning (`0%`), online neuro-symbolic verification (`0%`), remote live LLM connectivity, a populated Kochi Knowledge Graph, and a research evaluation harness.**

2. **What percentage of the intended implementation is complete?**  
   **`47.33%`** (weighted across 47 atomic requirements using Section 23 weights).

3. **What percentage is integrated and operationally verified?**  
   **`36.82%`**, bounded between **`34.94%` and `42.20%`** (due to `5/47` requirements [`10.50%` weight] partially blocked from live verification by the frozen Colab LLM).

4. **What has the team successfully achieved so far?**  
   Clean `Settings` DI, `11`-constraint / `17`-index AuraDB schema with zero orphan provenance, working 384-D `all-MiniLM-L6-v2` hybrid retrieval (`vector+keyword+1–2 hop graph`), an impressive `ORACLE-Dataset` curation/optimization pipeline (`10` PDFs / `1,683` pages audited, `67` pilot pages ready, `358p` chunker cut short fragments `238 -> 4`), `14` clean FastAPI endpoints, a TypeScript-clean React 19 + React Flow frontend shell, Windows one-click launcher, and `255 / 255` passing executed tests.

5. **Which components are functioning correctly?**  
   Configuration & data models (`C01`), PyMuPDF chunking & curation manifests (`C02`), Neo4j AuraDB schema/lifecycle & read-only queries (`C03`/`C07`), 384-D CPU embeddings (`C04`), hybrid retrieval ranking/abstention (`C04` except defects `ISS-006`/`007`), offline extraction quality gate (`C06`), and the read-only React `Dashboard`/`Graph`/`Documents`/`AskOracle` search UI (`C08`).

6. **Which components are incomplete or broken?**  
   **Completely Missing (`0%`):** 5 specialist agents, LangGraph orchestrator, Debate Manager, Decision Mediator (`C05`), online Cypher symbolic verifier & constraint/contradiction checks (`C06`), decision/agent/auth/history API routes (`C07`), and labeled evaluation benchmark (`C10`). **Broken / Defective:** `EntityResolver` `43.0s` degraded-boot stall (`ISS-015`), `105.03s` cold startup (`ISS-014`), `ContextBuilder` 1-evidence truncation (`ISS-006`), `ResultFusionEngine` single-hit `1.0` inflation (`ISS-007`), `GraphPage` shortest-path error (`ISS-021`), and blocked OCR/GIS processing (`ISS-012`). **Unrepresentative Data:** AuraDB holds only `32` US FEMA fixture nodes (`ISS-003`). **Offline/Blocked:** Colab Qwen vLLM server (`ISS-004`).

7. **What is the largest current technical bottleneck?**  
   Two coupled blockers top the critical path: **(a)** the **empty cognitive/verification layers (`src/agents/` and `src/verification/` absent)** paired with **(b)** the **disconnected, latency-constrained remote Colab LLM (`ISS-004`) and empty Kochi KG (`ISS-003`)**. Without accessible LLM inference and Kochi data in AuraDB, agents and verifiers cannot execute end-to-end.

8. **What is preventing us from achieving our performance targets?**  
   - **Cold startup (`105.03s` vs `<15s`):** PyTorch import + unauthenticated HF Hub network call consumes `102.26s` (`97.4%` of boot).
   - **Warm latency (`1.72s` mean retrieval, `3.35s` 4-thread concurrent, `null` multi-agent vs `<=3s` SLA):** `4` sequential AuraDB WAN round-trips take `~1.72s` before any LLM call, while Colab Qwen takes `13.7–29.4s` per structured call.
   - **Accuracy target (`>=90%` unknown):** No ground-truth benchmark dataset exists to measure it.

9. **Is the current Qwen setup sufficient for our intended workloads?**  
   **Sufficient for offline batch extraction, NOT sufficient alone for low-latency online multi-agent debate.** `Qwen3.5-9B-AWQ` fits T4 `15.36 GiB` VRAM (`10.13 GiB` used) and executes structured JSON cleanly (`13.69–29.37s`/chunk in saved tests), making it good for offline `12_extraction_cache/` generation. However, `--max-model-len 2048` and `13–29s` structured latency cannot run 5 specialist agents + debate + mediator inside a `<=3s` interactive response budget.

10. **Can our Google Colab infrastructure support the complete system?**  
    **No, not as an always-on interactive backend.** Free Colab VMs are ephemeral, hibernate on idle, require `366.6s–698s` Drive FUSE cold reloads, bind to `127.0.0.1:8000` without persistent ingress, and serialize concurrency. Colab works well as an **offline batch extraction worker**, not as a production/live interactive server.

11. **Can large PDFs, tables, images and GIS data be handled using the existing architecture?**  
    - **Large text-based PDFs (`358–500p`):** **Yes** (verified on `358p` `kerala_orange_book_2026.pdf`: `9.82s` audit, `0.377s` optimized chunking, `5.18 MiB` RAM, resumable manifests).  
    - **Scanned PDFs / OCR (`135p`), complex tables (`1,025p`), images/maps (`1,172p`), GIS (`220p`):** **No (Blocked today)** because `tesseract`, `ocrmypdf`, `docling`, `pdfplumber`, `qgis_process`, `geopandas`, and `rasterio` are missing, and `kerala_orange_book_2026.pdf` pp. 1–82 use legacy non-Unicode Malayalam fonts. External preprocessing is required.

12. **Is the Knowledge Graph sufficiently populated and trustworthy?**  
    **Structurally trustworthy on stored fixture rows (`0` orphans, `100%` provenance, `11` constraints), but COMPLETELY INSUFFICIENT in domain content (`NOT READY`).** It contains only `32` nodes and `48` edges from `1` US FEMA pamphlet (`Floods.pdf`, `3` chunks), `0` Kochi documents, `0` `Budget` nodes, `0` `Project` nodes, and uniform `confidence=1.0`.

13. **Is Oracle genuinely implementing GraphRAG?**  
    **Yes, partially — specifically Entity-Linked Hybrid GraphRAG, NOT Microsoft GraphRAG.** Live ablation confirms 1–2 hop Neo4j entity traversal changes chunk rankings (`P04-C0006` promoted to #1 via `graph+keyword+vector`) and expands structural `Claim`/`Evidence`/`Relationship` context. However, `ContextBuilder` drops >1 evidence per claim (`ISS-006`) and Oracle lacks hierarchical Leiden community summaries/global map-reduce.

14. **Is Oracle genuinely implementing multi-agent reasoning?**  
    **No (`0%`).** Neither the 5 specialist agents, LangGraph router, Debate Manager, nor Decision Mediator exist outside `0`-line `src/agents/__init__.py` and `2` unused dataclasses in `src/models/agent.py`.

15. **Is Oracle genuinely implementing neuro-symbolic verification?**  
    **No for online decision-making (`0%` online); Yes only as an offline ingestion quality gate (`~15%` contribution).** `src/extraction/ontology.py` deterministically validates extracted JSON against ontology/quote rules before writing to Neo4j, but **zero** symbolic Cypher claim checks, budget/policy rules, or contradiction checks run on user queries or answers (`src/verification/` absent).

16. **Are our answers verifiable and traceable to source documents?**  
    **Retrieval evidence cards are strictly traceable (`100%` `Claim->Evidence->Chunk->Document+page` in Neo4j & UI modal), except multi-document corroboration is truncated to 1 `Evidence` (`ISS-006`). Generated multi-agent/LLM answers do not exist yet, so answer-level claim verification is `0%`.**

17. **Can our existing test results defend our research claims?**  
    **No.** Passing `255 / 255` tests proves software reliability of the ingestion, Neo4j schema, embeddings, and read-only retrieval API — mostly with deterministic fixtures (`FixtureReplayLLMProvider`). It provides **zero** empirical evidence for multi-agent debate, online symbolic verification, Kochi case-study performance, `>=90%` retrieval accuracy, or 6-way ablation superiority.

18. **Can we demonstrate the entire system successfully to academic examiners?**  
    **Only as a Phase-1/Stage-8.1 Retrieval & Knowledge Graph prototype (`40%`), NOT as the complete thesis project.** Demonstrating "Ask Oracle" live immediately reveals `"Unavailable (LLM frozen)"` agent cards, `"Floods.pdf"` US FEMA data instead of Kochi flood plans, and `404`/failed policy-budget queries (`S05`, `S08`, `S10`, `S11`).

19. **What is the minimum remaining work required to deliver a complete academic project?**  
    Estimated **`~25–38` developer-days** (plus `6–9d` for research evaluation): **(1)** fix `ISS-006`/`007`/`009`/`015`; **(2)** establish an accessible LLM tier (`T-02`); **(3)** extract & ingest the `67`-page Kochi pilot corpus (`T-03`, plus OCR for `DM Act 2005` & `SDRF Norms`); **(4)** build the 5 specialists + bounded 1-round debate + Mediator (`T-05`); **(5)** build online `CypherClaimVerifier` + budget/policy/contradiction rules (`T-06`); **(6)** wire `/decisions/query` to `AskOraclePage` (`T-07`); and **(7)** execute the `40–60` Kochi QA evaluation + 6-way ablation (`T-08`).

20. **What additional work is required for production readiness?**  
    Adding API authentication/RBAC + per-IP rate limiting + prompt-injection defenses (`ISS-011`), containerized deployment + CI/CD (`ISS-018`), dedicated GPU hosting + upgraded AuraDB tier beyond Free (`ISS-004`), automated coverage/Playwright E2E (`ISS-019`), fast degraded boot + Cypher latency consolidation (`ISS-014`, `015`), and domain-pack decoupling (`ISS-008`) — an additional **`~15–22` developer-days** beyond academic completion.

21. **What should the development team work on next?**  
    Immediately parallelize two tracks: **(Track A — Backend Quick Fixes, no LLM needed):** fix `ISS-015` (43s DB-fail stall), `ISS-006` (`ContextBuilder` multi-evidence), `ISS-007` (Fusion inflation), `ISS-009` (`Organization` + `ALLOCATES`/`FUNDS`), and `local_files_only=True` embedder loading (`ISS-014`); **(Track B — Data & Infra Decision):** decide on the online LLM serving bridge (`T-02`), install Tesseract/OCRmyPDF for `DM Act 2005` + `SDRF Norms` (`T-04`), and run offline extraction + ingestion of the `67`-page Kochi pilot (`T-03`).

22. **Which proposed improvements can be achieved without changing the existing architecture?**  
    Fixing `ContextBuilder`, `ResultFusionEngine`, `EntityResolver` startup guard, `local_files_only=True` cold start, Neo4j `SEARCH` query upgrade, Cypher query batching, ontology entity additions, running `ingest_approved_corpus.py`, installing OCR/GIS preprocessing tools, and adding `src/agents/`, `src/verification/`, and `src/evaluation/` into their already-reserved packages/dataclasses cleanly fit the existing architecture.

23. **Which major architectural decisions require reconsideration, if any?**  
    Two key decisions require reconsideration:
    1. **Two-Tier LLM Serving Split (`T-02`):** Replace the assumption that a single Colab T4 `127.0.0.1` instance (`13.7–29.4s`/call, `2048` context) can run both batch extraction and real-time multi-agent debate under a `<=3s` SLA. Use Colab Qwen for **offline batch extraction** and use a fast endpoint / cached streamlined routing for online synthesis.
    2. **Clarifying Domain-Agnostic Scope vs Deadline (`T-10`):** Either extract a real `DomainPack` loader (`4–6d`) to justify the "domain-agnostic framework" claim, or explicitly narrow thesis wording to an extensible flood-domain architecture if time is constrained.

24. **What should the team avoid spending unnecessary time on?**  
    - Do **not** rewrite `src/ingestion/`, `src/knowledge_graph/`, `src/retrieval/`, or the React frontend shell.
    - Do **not** build Microsoft Leiden hierarchical community clustering unless corpus-wide global themes fail under `ContextBuilder` multi-doc expansion.
    - Do **not** add parallel multi-threaded Neo4j fan-out against AuraDB Free (already benchmarked in Stage 8 as slower than sequential pooled sessions).
    - Do **not** build custom enterprise auth/login/multi-tenant Docker orchestration ahead of fixing `ISS-001`–`ISS-005` for an academic defense.

25. **What evidence is still missing before a reliable final verdict can be reached?**  
    Five empirical pieces remain absent (`unknown`/`null` today): **(1)** Live LLM structured-extraction telemetry & accuracy on real Kochi pilot documents (Colab Cells `[17]`–`[18]` un-executed); **(2)** Actual end-to-end latency, token cost, and debate quality once `src/agents/` and an online LLM endpoint are wired; **(3)** Measured IR metrics (`Precision@K`, `Recall@K`, `MRR`, `NDCG`) and answer faithfulness/grounding rates from a labeled Kochi benchmark + 6-way ablation; **(4)** Execution results for the `11` withheld mutating repository tests against an isolated Neo4j instance; and **(5)** Python line coverage (`pytest-cov`) and OCR text accuracy across the `135` scanned statutory/financial pages.
