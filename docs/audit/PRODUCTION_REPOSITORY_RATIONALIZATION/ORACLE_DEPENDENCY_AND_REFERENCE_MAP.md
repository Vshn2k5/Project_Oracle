# Project Oracle — Dependency and Reference Map

**Audit Date:** 2026-12-14  
**Authoritative Root:** `D:\Project_new\Project`  
**Scope:** Phases B (Authoritative Production Source), C (Dependency & Reference Mapping), and I (Dependency Rationalization)

---

## 1. Authoritative Production Entry Points Trace

| Capability / Flow | Authoritative Entry Point | Call Chain & Runtime Behavior |
|---|---|---|
| **Local Stack Launcher** | `start_oracle.bat` -> `launch_oracle.py` | Validates `.venv`, `.env` keys (redacted), `frontend/node_modules`, `frontend/.env.local`; spawns `uvicorn src.api.main:create_app --factory` (`127.0.0.1:8000`) + `npm run dev` (`127.0.0.1:5173`). |
| **Backend ASGI App** | `src/api/main.py::create_app()` | Registers CORS, 6 routers (`health`, `dashboard`, `documents`, `graph`, `evidence`, `retrieval`) under `/api/v1` (14 endpoints total), and `create_lifespan()`. |
| **App Lifespan & State** | `src/api/lifespan.py::build_app_state()` | Loads `Settings.from_environment()` -> `DatabaseLifecycleManager.startup(verify=True)` -> `KnowledgeGraphRepository`, `GraphReadService`, `EntityResolver` (warms catalog only if DB connected) -> CPU `SentenceTransformerEmbedder` (`all-MiniLM-L6-v2`) -> `RetrievalPipeline`. |
| **Frontend Entry & Router** | `frontend/src/main.tsx` -> `frontend/src/App.tsx` | React 19 + Vite SPA; routes `/`, `/dashboard`, `/graph/*`, `/ask/*`, `/documents`, `/documents/:documentId`, `/history`, `/history/:analysisId`, `/settings/*`; gated by client-side `ProtectedRoute` (`services/auth.ts`). |
| **Configuration Loading** | `src/config/settings.py::Settings.from_environment()` | Reads `.env` via `python-dotenv`; requires `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`. Defaults `llm_provider="google-genai"` (`gemini-2.5-flash`) unless `LLM_PROVIDER=openai_compatible` is explicitly set. |
| **Database Init & Schema** | `src/knowledge_graph/connection.py` + `schema.py::apply_schema()` | Managed connection lifecycle (`DatabaseLifecycleManager`), bounded retries, health/recovery probes, vector (`chunk_embedding`, 384-D cosine) and full-text (`chunk_text_index`) indexes. |
| **Document Preparation** | `Project-working/ORACLE-Dataset/scripts/prepare_dataset.py` | Orchestrates register -> audit -> curate -> split -> tables -> visual -> spatial -> provenance -> validate -> approve. |
| **Dataset Corpus Ingestion** | `Project-working/ORACLE-Dataset/scripts/ingest_approved_corpus.py` | Delegates to `Project/.venv` if launched from dataset venv; reads `10_manifests/approval_manifest.json`, invokes `src.ingestion.controlled.ControlledIngestionService` + `AuraDBCapacityGuard` (`src/knowledge_graph/capacity.py`). |
| **Legacy CLI Ingestion** | `ingest.py` / `ingest_smoke_test.py` | Stage 1-3 direct CLI calling `apply_schema`, `IngestionOrchestrator`, `create_embedder`, `create_llm_provider`; `ingest_smoke_test.py` processes 3 chunks of `data/raw/Floods.pdf`. |
| **LLM Provider Init** | `src/extraction/llm.py::create_llm_provider()` | Dispatches `OpenAICompatibleLLMProvider` (Qwen/vLLM `r3.1`) or `GoogleGenAIProvider`; enforces token budgeting (`compute_output_token_budget`), 5 `VerificationStages`, strict JSON/schema validation, and `PersistentExtractionCache` (`src/extraction/cache.py`). |
| **Knowledge Extraction** | `src/extraction/pipeline.py::ExtractionPipeline` | Uses `src/extraction/prompts.py`, `ontology.py` (`r2.1`/`r2.2`), `schemas.py`; offline replay uses `src/extraction/fixture_provider.py`. |
| **Embedding Generation** | `src/embeddings/embedder.py` + `cache.py` | `SentenceTransformerEmbedder` (`all-MiniLM-L6-v2`, 384-D CPU) wrapped optionally by `CachedEmbeddingModel` / `PersistentEmbeddingCache`. |
| **GraphRAG Retrieval** | `src/retrieval/pipeline.py::RetrievalPipeline.retrieve()` | `QueryAnalyzer` + `EntityResolver` -> parallel/bounded `VectorRetriever` (`0.5`), `KeywordRetriever` (`0.2`), `GraphRetriever` (`0.3`) -> `ResultFusionEngine` (`r1.2`) -> `ContextBuilder` (`ISS-006` multi-evidence) -> `assess_evidence_coverage()` (`src/retrieval/applicability.py`, `r1.3`). |
| **Agent I/O Contracts** | `src/agents/input_adapter.py` + `output_validator.py` | `adapt_retrieval_to_agent_input()` -> frozen `CanonicalAgentInput` (`r4.1`, `model_visible_context`, `ReasoningEligibilityDecision`); `validate_agent_output()` -> frozen `CanonicalAgentOutput` (`r4.2`); profiles in `src/models/specialist_profiles.py` (`r4.3`). |
| **Automated Testing** | `pytest.ini` -> `tests/` (1,005 tests) & `ORACLE-Dataset/tests/` (3 tests) | `tests/conftest.py` loads `data/raw/Floods.pdf`; `tests/fixtures/agent_evaluation_loader.py` loads R5.1 & R5.2 JSON fixtures under `docs/stages/stage8r/`. |

---

## 2. Python & TypeScript Reference Summary

- **Backend Python Coverage (`137` files across `src/`, `tests/`, root CLIs):** AST parsing confirms zero syntax errors and **only one** zero-incoming-reference package inside `src/`: `src/evaluation/__init__.py` (0-byte placeholder for Stage 15, `ISS-005`). Every other `src/` module is imported directly by production routes, services, `__init__.py` re-exports, or tests.
- **Root Python Scripts with 0 Incoming Imports (CLI Entry Points):** `ingest.py`, `ingest_smoke_test.py`, `retrieve.py` (invoked manually via CLI; `launch_oracle.py` is imported by `tests/test_stage8_1_backend_and_launcher.py` and invoked by `start_oracle.bat`).
- **FastAPI Router Registration (`src/api/main.py`):** All 6 route modules in `src/api/routes/` (`health`, `dashboard`, `documents`, `graph`, `evidence`, `retrieval`) are registered under `/api/v1` (14 endpoints total). Dependency injection in `src/api/dependencies.py` reads `app.state.oracle` populated by `src/api/lifespan.py`.
- **Frontend (`106` files in `frontend/src/`):** `npx tsc --noEmit` exits `0`. AST import tracing identifies **8 unreferenced files**:
  1. `frontend/src/services/api/authApi.ts` (dead client calling unimplemented `/auth/login`, `/auth/logout`)
  2. `frontend/src/services/api/documentApi.ts` (superseded duplicate wrapper; `documentsApi.ts` is active)
  3. `frontend/src/types/document.ts` (superseded by `types/documents.ts`)
  4. `frontend/src/types/evidence.ts` (unused type stub; `types/oracleApi.ts` is active)
  5. `frontend/src/data/mockOracleData.ts` (0-byte empty file)
  6. `frontend/src/pages/PlaceholderPage.tsx` (unused template page)
  7. `frontend/src/hooks/useGraphPath.ts` (unused hook for unimplemented `/graph/path`)
  8. `frontend/src/components/documents/DocumentGrid.tsx` (unused alternate card layout)

---

## 3. Critical Non-Code Runtime & Test Dependencies (`docs/`, `data/`, `fixtures/`)

> [!IMPORTANT]
> Do **not** treat `docs/` or `data/` as safe to reorganize arbitrarily: multiple automated pytest suites load or assert exact paths inside `docs/` and `data/`.

| Referenced Path | Consuming Modules / Tests | Purpose |
|---|---|---|
| `data/raw/Floods.pdf` | `tests/conftest.py`, `ingest_smoke_test.py`, `test_models.py`, `test_extraction_quality_gate.py`, `test_iss015_v_lifecycle_hardening.py`, `test_stage5_1_completeness_and_provenance.py`, `test_stage8_1_backend_and_launcher.py`, `test_stage8_retrieval_and_api.py` | Sample PDF fixture; `conftest.py::requires_floods_pdf` skips dependent tests if missing. |
| `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/*.json` | `tests/fixtures/agent_evaluation_loader.py` | Loaded at test runtime for offline GraphRAG replay (`R51_ACTUAL_RETRIEVAL_RESPONSES.json`, `R51_BUDGET_VARIANT_SAMPLES.json`, `R51_CANONICAL_AGENT_INPUT_SAMPLES.json`). |
| `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/*.json` | `tests/fixtures/agent_evaluation_loader.py` | Loaded at test runtime for `84` R5.2 specialist & adversarial control fixtures. |
| `tests/fixtures/*.json` | `test_controlled_ingestion.py`, `test_extraction_quality_gate.py`, `test_r5_2_c_evidence_sufficiency.py`, `test_r5_2_f_final_corrections.py`, `LLM.ipynb` | Reference/heldout extraction banks, controlled KG seed, and `33` R5.2-C standalone correction fixtures. |
| `docs/audit/2026-12-06/ORACLE_MASTER_AUDIT_REPORT.md` | `tests/test_iss007a_v_independent_verification.py` | Verified present on disk as regression integrity check (`test_vfy_t54_historical_reports_preserved`). |
| `docs/stages/stage8r/R1_1_ISS006/ISS006_MASTER_IMPLEMENTATION_REPORT.md` | `tests/test_iss007a_v_independent_verification.py` | Preserved historical implementation report check. |
| `docs/stages/stage8r/R1_2_ISS007_SCORING/ISS007A_MASTER_IMPLEMENTATION_REPORT.md` & `rollback_r1_2.patch` | `tests/test_iss007a_v_independent_verification.py` | Asserts report & rollback patch existence (`stat().st_size > 1000`). |
| `docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/ISS007A_V_MASTER_VERIFICATION_REPORT.md` | `tests/test_iss007b_v_independent_verification.py` | Preserved verification report check. |
| `docs/stages/stage8r/R1_3_ISS007_RELEVANCE/ISS007B_PREREQUISITE_VERIFICATION.md` & `rollback_r1_3.patch` | `tests/test_iss007a_v_independent_verification.py`, `tests/test_iss007b_v_independent_verification.py` | Prerequisite report and rollback patch existence checks. |

---

## 4. Duplicate, Legacy, and Superseded Implementations

| Artifact | Status | Authoritative Replacement |
|---|---|---|
| `src/models/agent.py` (`Recommendation`, `AgentResult`) | Legacy Stage 1-5 dataclass stub (kept for `R5.3` `DEP-T20` backward compatibility) | `src/models/agent_input.py` + `src/models/agent_output.py` (`CanonicalAgentInput` / `CanonicalAgentOutput`) |
| `ingest.py`, `ingest_smoke_test.py`, `retrieve.py` | Legacy Stage 1-3 root CLI scripts | `ORACLE-Dataset/scripts/ingest_approved_corpus.py` & FastAPI `/api/v1/retrieval/search` |
| `artifacts/oracle_extraction_bundle_v3.zip` | Superseded Colab code snapshot | `LLM.ipynb` Cell 17 shallow Git clone of `Vshn2k5/Project_Oracle.git` |
| `D:\Project_new\LLM-before-reset.ipynb` | Exact SHA-256 duplicate (`238,250 B`, `5ae36464...`) | `D:\Project_new\Project\LLM.ipynb` |
| `oracleFrontend (2).zip` | Superseded teammate frontend archive (`48.97 MB`) | `D:\Project_new\Project\frontend/` |
| `frontend/src/services/api/documentApi.ts`, `types/document.ts`, `types/evidence.ts`, `authApi.ts` | Unreferenced/duplicate frontend client & type stubs | `documentsApi.ts`, `types/documents.ts`, `types/oracleApi.ts`, `services/auth.ts` |
| `README.md` (Project vs TeamRepo) | Stale Stage 1 root README (`6,262 B`) vs stub (`240 B` in TeamRepo) | Needs consolidated update reflecting Stage 8.1/R6 state |

---

## 5. Dependency Rationalization (Phase I)

### 5.1 Declared vs. Actual Usage (`pyproject.toml` vs. `requirements.txt`)
- **`pyproject.toml`** declares **17 core dependencies** (lower-bound floors only, e.g., `fastapi>=0.115.0`, `pydantic>=2.10.0`, `neo4j>=5.0.0`, `torch>=2.5.0`) + **3 optional extras** (`gemini`: `google-genai>=1.0.0`; `dataset`: `oracle-dataset`, `openpyxl>=3.1.5`; `dev`: `pytest>=8.0.0`).
- **`requirements.txt`** contains **61 exact-pinned packages** (`fastapi==0.165.1`, `neo4j==6.2.0`, `torch==2.13.0`, `google-genai==3.7.0`, etc.) acting as a `pip freeze` snapshot, **but omits `pytest`** (required for testing) and mixes `google-genai` directly into base install.
- **6 Declared Core Packages Unused in `Project/src/` and `Project/tests/`:** `networkx`, `pandas`, `PyYAML`, `requests`, `scikit-learn`, `scipy` (note: `pandas` is used by `ORACLE-Dataset`, while the remaining 5 have zero AST imports across both workspaces).
- **Dataset Manifests (`ORACLE-Dataset/pyproject.toml` & `requirements.txt`):** Declare `pymupdf>=1.25.0`, `pandas>=2.2.0`, `openpyxl>=3.1.5` (+ `[oracle]` extra: `project-oracle`, `neo4j`, `pydantic`; `[dev]`: `pytest`). Note `ORACLE-Dataset/scripts/extract_tables.py` also imports optional `docling` (`try/except` capability check).
- **Frontend (`frontend/package.json`):** 9 runtime dependencies (`react 19.2.8`, `@xyflow/react`, `axios`, `lucide-react`, `react-hook-form`, `zod`, `react-router-dom`, etc.) and 9 devDependencies (`vite 8.3.0`, `typescript ~6.0.2`, `oxlint`, `tailwindcss`). Active and cleanly type-checked (`tsc --noEmit` exit `0`).
- **Colab GPU Runtime (`LLM.ipynb`):** Isolated Linux `Python 3.12` `uv` environment (`/content/vllm-env`) with `vllm==0.29.0` + CUDA. Correctly kept separate from Windows CPU `.venv` (`Python 3.13.14`, `torch==2.13.0+cpu`, `105` distributions, `pip check` clean).

### 5.2 Reproducibility & Packaging Findings (Preserving R5.3 Evidence)
- **R5.3 Evidence Preserved:** `pip check` passes with zero broken requirements in `.venv`, and isolated dual-CWD offline smoke tests (`DEP-T04..T21`) pass without `torch`, `sentence_transformers`, `fastapi`, or `google.genai` loaded at import time.
- **`DEP-T12` Import Coupling:** Importing `src.agents` -> `src.extraction.llm` -> `src.extraction.__init__` triggers an eager `from neo4j import ...` via `src.knowledge_graph.connection`. A genuinely minimal `[agent]` venv (without `neo4j`) will fail until lazy `__getattr__` exports are added to `src/extraction/__init__.py`, `src/knowledge_graph/__init__.py`, and `src/models/__init__.py`.
- **Missing Reproducibility Controls:** No `uv.lock` / `pip-compile` lockfile exists; `pyproject.toml` lacks upper bounds (`R5.3` observed installed packages sit 1–3 majors above declared floors); `pyproject.toml` hides **44 strict Pyrefly diagnostics** under `preset = "basic"` (`ISS-020`); `pytest-cov` is absent (`ISS-019`).

---

## 6. Removal & Relocation 7-Point Impact Matrix

| Candidate Artifact | (1) Referenced By | (2) Runtime Req | (3) Test Req | (4) Deploy Req | (5) Repro / History Req | (6) Agent Team Req | (7) Remaining Stage Req | Safe Action |
|---|---|---|---|---|---|---|---|---|
| `oracle_backend.log`, `oracle_frontend.log` | None | No | No | No | No | No | No | Delete (Package 1) |
| `Project/venv/`, `../venv/`, `.pytest_cache/`, `__pycache__/` | None (`launch_oracle.py` uses `.venv`) | No | No (auto-rebuilt) | No | No | No | No | Delete safely (Package 1) |
| `frontend/build/` | None | Rebuildable via `npm run build` | No | Rebuild at deploy | No | No | No | Delete / rebuild on demand (Package 1) |
| `../LLM-before-reset.ipynb` | None | No | No | No | Identical to `LLM.ipynb` | No | No | Delete after SHA-256 verify (Package 2) |
| `oracleFrontend (2).zip` | None | No | No | No | Superseded by `frontend/` | No | No | Archive externally / delete (Package 2) |
| `scratch/pre_r4_2/*`, `scratch/pre_r4_3/*`, `r5_1/pre_r51_tree_hashes.json` | None | No | No | No | Covered by Git + patches | No | No | Delete after verifying Git/patches (Package 2) |
| `scratch/r5_1/raw_captures.json` | None | No | No | No | Raw R5.1 backup | No | No | Archive under `archive/historical/` (Package 2) |
| `artifacts/oracle_extraction_bundle_v3.zip` | None | No | No | No | Historical Colab bundle | No | No | Archive under `archive/historical/` (Package 2) |
| `frontend/src/` 6 dead files (`authApi.ts`, `documentApi.ts`, `mockOracleData.ts`, `PlaceholderPage.tsx`, `types/document.ts`, `types/evidence.ts`) | None | No | No | No | No | No | No | Delete after `tsc` + `build` check (Package 5) |
| `docs/stages/stage8r/R5_1_*/*.json`, `R5_2_*/*.json`, `rollback_r1_2.patch`, `rollback_r1_3.patch`, `ORACLE_MASTER_AUDIT_REPORT.md` | `agent_evaluation_loader.py`, `test_iss007*` | No | **YES** | No | **YES** | **YES** | **YES** | **KEEP IN PLACE** (or update loader paths atomically) |
| `data/raw/Floods.pdf` | `conftest.py` + 6 test files + `ingest_smoke_test.py` | No | **YES** | No | **YES** | Yes (pilot) | No | **KEEP IN PLACE** |
| `Oracle-Team-Repo/` | None | No | No | No | Shared team Git clone | **YES** | **YES** | Relocate outside `Project/` after sync (Package 6) |
