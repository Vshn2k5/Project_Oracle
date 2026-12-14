# Project Oracle — Architecture Gap Analysis

> **Audit Date:** `2026-12-06` | **Scope:** Intended Baseline vs. Actual Source Code (`Project/src`, `Project/frontend`, `ORACLE-Dataset`, `LLM.ipynb`, AuraDB `d6cee752`)

---

## 1. Executive Summary of Architectural Drift

Project Oracle currently implements the **bottom half** of its architecture (document preparation, extraction schemas, Neo4j Knowledge Graph schema/storage, 384-D CPU embeddings, hybrid GraphRAG retrieval, and a read-only FastAPI + React UI shell) while the **upper cognitive and verification tiers** (5 specialist agents, LangGraph routing, inter-agent debate, Decision Mediator, online Cypher symbolic verification, and research evaluation engine) exist only as dataclasses or empty packages.

Additionally, while the architecture is described as **domain-agnostic**, the current implementation hardcodes flood-preparedness entities, relations, intent keywords, and extraction prompts across at least 7 core modules (`ISS-008`). At the retrieval layer, Project Oracle implements **Entity-Linked Hybrid GraphRAG** (vector + Lucene full-text + bounded 1–2 hop Neo4j traversal + provenance expansion), which is distinct from **Microsoft GraphRAG** (no Leiden community detection, no hierarchical community summaries, and no global map-reduce synthesis).

---

## 2. Mandatory Architecture Diagrams

### Diagram 1: Intended Architecture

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

### Diagram 2: Actual Implemented Architecture (Verified 2026-12-06)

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

### Diagram 3: Current Runtime Execution Flow (Online Request Path)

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

### Diagram 4: Current Deployment Topology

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

### Diagram 5: Architectural Gaps and Missing Integrations

```mermaid
flowchart LR
    G1["Gap 1: Approved 67p Kochi Pilot in ORACLE-Dataset"] -- "Blocked by offline LLM + missing OCR (135p)" --> G1T["AuraDB stuck on 32 US FEMA fixture nodes"]
    G2["Gap 2: Colab Qwen vLLM 127.0.0.1:8000"] -- "No TLS tunnel / bridge + 2048 token cap" --> G2T["Backend cannot run extraction or online reasoning"]
    G3["Gap 3: Empty src/agents/ & missing langgraph"] -- "0 specialist agents, 0 debate, 0 mediator" --> G3T["POST /decisions/query = 404; UI shows Frozen"]
    G4["Gap 4: Missing src/verification/"] -- "Zero Cypher answer verifier or rule engine" --> G4T["Policy/Budget conflicts (S11) & contradictions (S14) unchecked"]
    G5["Gap 5: Empty src/evaluation/ & missing ground truth"] -- "No benchmark QA set or 6-way ablation" --> G5T["90% accuracy & neuro-symbolic thesis claims unverified"]
    G6["Gap 6: Retrieval & Fault-Handling Bugs"] -- "ISS-006 ev_by_claim, ISS-007 fusion 1.0, ISS-015 43s stall" --> G6T["Truncated multi-doc evidence & slow degraded failover"]
```

---

## 3. Pipeline Execution Path Trace Matrix

### 3.1 Offline Knowledge Construction Pipeline

| Stage | Module / Script | Connected? | Runtime Behaviour | Verified State & Issues |
|---|---|---|---|---|
| 1. Acquisition & Audit | `ORACLE-Dataset/scripts/audit_documents.py` | Standalone | Reads PDFs via PyMuPDF, classifies pages `A`–`F` | `10` PDFs (`1,683` pages) audited; `10` municipal portal PDFs still missing |
| 2. OCR / Table / GIS Prep | `prepare_ocr.py`, `extract_tables.py`, `prepare_spatial_evidence.py` | Contract Only | Fails/skips without external binaries | **BLOCKED:** `tesseract`, `ocrmypdf`, `docling`, `qgis_process`, `geopandas`, `rasterio` missing |
| 3. Split & Pilot Curation | `split_documents.py`, `build_provenance_manifest.py` | Standalone | Exports verbatim PDF batches + SHA-256 JSON manifests | `10` pilot batches (`67` pages) verified in `09_oracle_ready/` |
| 4. Text Cleaning & Chunking | `src/ingestion/pdf_reader.py`, `text_cleaner.py`, `chunker.py` | Connected | Page-aware splitting (`358p` -> `649` chunks in `0.377s`) | Legacy Malayalam ASCII fonts on `kerala_orange_book_2026.pdf` pp. 1–82 unreadable |
| 5. LLM Extraction | `src/extraction/llm.py`, `prompts.py`, `pipeline.py` | Test / Fixture Only | Production path hits `FixtureReplayLLMProvider` in controlled script | Colab Qwen endpoint disconnected; `12_extraction_cache/` has `0` files |
| 6. Extraction Quality Gate & Canonicalization | `src/extraction/ontology.py`, `src/knowledge_graph/canonical.py` | Connected (Offline) | Verbatim quote check, ontology check, quarantine, qualifier hashing | `ALLOCATES` vs `FUNDS` mismatch; lacks `Organization`/`NaturalFeature`/`WeatherEvent` |
| 7. Embeddings | `src/embeddings/embedder.py` | Connected | Real CPU `all-MiniLM-L6-v2` (`384`-D), `142` cached embeddings | Causes `102.26s` cold model load during API startup |
| 8. KG Persistence & Indexing | `src/knowledge_graph/repository.py`, `schema.py` | Connected | Batched parameterized `UNWIND` writes; `17` indexes `ONLINE` | Live AuraDB `d6cee752` holds ONLY 1 US FEMA brochure (`32` nodes, `48` rels) |

### 3.2 Online Question-Answering Pipeline

| Stage | Component | Connected? | Actual Runtime Role | Gap / Bypass |
|---|---|---|---|---|
| 1. Query Entry | `AskOraclePage.tsx` -> `POST /api/v1/retrieval/search` | Connected | Triggers retrieval-only search (Decision UI disabled/frozen) | `POST /api/v1/decisions/query` returns `404` |
| 2. Query Understanding | `src/retrieval/query_analyzer.py` | Connected | Rule-based entity catalog matching (`~0.52ms`), keyword & intent extraction | Flood keywords hardcoded; misses negative domain checks (`S05`) |
| 3. Multi-Path Retrieval | `vector_retriever.py`, `keyword_retriever.py`, `graph_retriever.py` | Connected | 3 sequential Neo4j WAN queries (`~1,281 ms` combined) | Emits `01N01` deprecated procedure warnings |
| 4. Result Fusion | `src/retrieval/fusion.py` | Connected | Weighted min-max fusion (`0.5V / 0.2K / 0.3G`) | Inflates single-hit or equal-score candidate lists to `1.0` (`ISS-007`) |
| 5. Context Assembly | `src/retrieval/context_builder.py` | Connected | 4th Neo4j query expanding entities, domain edges, claims, evidence | Truncates `ev_by_claim` to 1 `Evidence` per `claim_id` (`ISS-006`) |
| 6. Agent Routing & 5 Specialists | `src/agents/__init__.py` | **Missing** | **Bypassed entirely** (`0` lines) | No LangGraph, no router, no 5 specialist tools |
| 7. Inter-Agent Debate & Mediator | *(None)* | **Missing** | **Bypassed entirely** | Zero critique rounds, conflict synthesis, or answer generation |
| 8. Symbolic Verification | `src/verification/` *(None)* | **Missing** | **Bypassed entirely** | Zero Cypher claim checks, budget/CRZ policy rules, or contradiction resolution |

---

## 4. Mandatory Summary Table B — Architecture Integration Matrix

| Source Component | Destination Component | Interface | Integration Status | Runtime Verified | Problems |
|---|---|---|---|---|---|
| `ORACLE-Dataset` Pipeline | `Project` Ingestion (`ingest_approved_corpus.py`) | `import scripts.ingest_approved_corpus` / JSON provenance | `IMPLEMENTED — UNVERIFIED` | No (`0` docs pushed to AuraDB) | Extraction cache empty; `0` approved Kochi batches ingested into AuraDB `d6cee752` |
| `src/ingestion/*` | `src/extraction/pipeline.py` | `DocumentChunk` / Pydantic `DocumentExtractionSchema` | `VERIFIED COMPLETE` (with fixture) | Offline Only | Runs live only with `FixtureReplayLLMProvider`; Qwen endpoint unavailable |
| `src/extraction/llm.py` (`OpenAICompatibleLLMProvider`) | Google Colab vLLM Server (`qwen3.5-9b`) | HTTP `/v1/chat/completions` + `structured_outputs` | `NOT INTEGRATED` | No (Frozen) | Colab bound to `127.0.0.1:8000`; no TLS tunnel or API key bridge configured in `.env` |
| `src/extraction/llm.py` (`GoogleGenAIProvider`) | Gemini API | `google-genai==3.7.0` | `PARTIALLY IMPLEMENTED` | No | SDK installed, mocked tests pass, `GOOGLE_API_KEY` not configured |
| `src/embeddings/embedder.py` | Neo4j Vector Index (`chunk_embedding`) | `384`-D float vectors + cosine index query | `VERIFIED COMPLETE` | Yes (`7` integration tests + benchmarks) | `102.26s` cold startup load on API boot; `01N01` Neo4j deprecation warning |
| `src/retrieval/pipeline.py` | `src/knowledge_graph/connection.py` | Pooled Neo4j driver (`neo4j+s://`) | `VERIFIED COMPLETE` | Yes (Live AuraDB `d6cee752`) | 4 sequential WAN trips (`1.72s` mean); `ContextBuilder` drops multi-evidence (`ISS-006`) |
| `src/retrieval/pipeline.py` | `src/agents/*` | `RetrievedContext` -> Agent shared state | `NOT IMPLEMENTED` | No | `src/agents/` empty (`0` lines); `src/models/agent.py` unused stubs |
| `src/agents/*` | `src/verification/*` | Agent claims/recommendations -> Cypher rules | `NOT IMPLEMENTED` | No | `src/verification/` absent; `src/models/verification.py` unused stub |
| `src/api/routes/*` | `src/retrieval/*` & `GraphReadService` | FastAPI dependency injection (`OracleAppState`) | `VERIFIED COMPLETE` | Yes (`TestClient` live `14` routes) | `EntityResolver` stalls degraded boot `43s` on DB outage (`ISS-015`); missing `/decisions/query` |
| `frontend/src/services/*` | `src/api/routes/*` | Axios HTTP client (`localhost:8000/api/v1`) | `PARTIALLY IMPLEMENTED` | Partial (`Documents/Graph/Retrieval` live) | `AskOracle` Agent cards frozen; `History` mocked; `Login` (`/auth/login`) returns `404`; `Graph` shortest-path fails |

---

## 5. Domain-Agnostic Assessment & GraphRAG Classification

1. **Domain-Agnosticism (`NOT ACHIEVED — HARDCODED TO FLOODS`):** Flood preparedness concepts are embedded directly inside core framework modules (`src/extraction/ontology.py`, `src/extraction/prompts.py`, `src/knowledge_graph/schema.py`, `src/knowledge_graph/repository.py`, `src/knowledge_graph/canonical.py`, `src/retrieval/query_analyzer.py`, and `src/retrieval/graph_retriever.py`). Adapting Oracle to healthcare, supply-chain, or wildfire resilience requires editing source files rather than swapping a configuration pack (`ISS-008`).
2. **GraphRAG Classification (`Entity-Linked Hybrid GraphRAG != Microsoft GraphRAG`):**
   - **What IS implemented:** Dual dense/full-text chunk retrieval combined with deterministic query entity linking and 1–2 hop Neo4j entity/claim/evidence neighborhood assembly (`graph_retriever.py`, `context_builder.py`). Ablation confirms the graph channel actively shifts final ranking and supplies relational edges (`HAS_RISK`, `AFFECTS`).
   - **What is NOT implemented:** Microsoft GraphRAG's Leiden hierarchical community clustering, community summary generation at multiple hierarchy levels, and global map-reduce answering for corpus-wide thematic questions.
