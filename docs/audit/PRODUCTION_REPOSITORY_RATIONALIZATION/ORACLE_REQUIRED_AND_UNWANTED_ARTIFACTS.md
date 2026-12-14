# Project Oracle — Required and Unwanted Artifacts Summary

**Audit Date:** 2026-12-14  
**Register Reference:** [ORACLE_FILE_AND_DIRECTORY_REGISTER.csv](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_FILE_AND_DIRECTORY_REGISTER.csv) (`569` classified entries)  
**Scope:** Phases D (Classification Summary), F (External Dataset Integration), G (LLM Implementation & Notebook Rationalization), H (Backend & Frontend Completeness), and J (Documentation Rationalization)

---

## 1. Classification Distribution Summary (`569` Register Entries)

| Classification | Count | Summary of Artifacts |
|---|---:|---|
| `KEEP_PRODUCTION` | 176 | Backend `src/` (excl. `agent.py`, `evaluation/`, `fixture_provider.py`), active `frontend/src/` & `public/`, `launch_oracle.py`, `start_oracle.bat` |
| `KEEP_ACADEMIC_EVIDENCE` | 190 | `Audits/` (14 reports + 8 screenshots), `docs/Stage*_Final_Report.md`, `docs/query_workload.md`, `docs/audit/2026-12-06/`, unreferenced `docs/stages/stage8r/` reports & evidence JSONs |
| `KEEP_TESTING` | 94 | `tests/` (`43` root + `integration/` + `fixtures/`), `data/raw/Floods.pdf`, `src/extraction/fixture_provider.py`, test-loaded `R5_1_*/*.json`, `R5_2_*/*.json`, and test-asserted patches (`rollback_r1_2.patch`, `rollback_r1_3.patch`) |
| `DELETE_CANDIDATE` | 32 | `oracleFrontend (2).zip` (`48.97 MB`), `../LLM-before-reset.ipynb`, `../venv/`, `oracle_*.log`, `frontend/.kilo/.gitignore`, `scratch/pre_r4_2/*`, `scratch/pre_r4_3/*`, `scratch/r5_1/pre_r51_tree_hashes.json`, 6 dead `frontend/src/` files |
| `ARCHIVE_HISTORICAL` | 25 | `src/models/agent.py` (keep compat export until Stage 9/10), `ingest_smoke_test.py`, `artifacts/oracle_extraction_bundle_v3.zip`, `scratch/r5_1/raw_captures.json`, unreferenced `stage8r/*.patch` files |
| `KEEP_DEVELOPMENT` | 16 | `.git/`, `.gemini/`, `.impeccable/`, `pyproject.toml`, `pytest.ini`, `.gitignore`, `.env.example`, `src/evaluation/__init__.py`, frontend `data/mock/*.ts` |
| `KEEP_DOCUMENTATION` | 16 | `README.md` (requires Stage 8.1/R6 update), `docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/*`, `R6_AGENT_DEVELOPMENT_HANDOVER/*` |
| `GENERATED_REBUILDABLE` | 5 | `.venv/` (`1,257.57 MB`), `venv/` (`24.85 MB` stale), `frontend/node_modules/` (`157.40 MB`), `frontend/build/` (`2.88 MB`), `.pytest_cache/` + `__pycache__/` |
| `REVIEW_REQUIRED` | 5 | `../Project-working/`, `../ORACLE-Dataset/` (orphaned `.venv` only), `frontend/src/components/documents/DocumentGrid.tsx`, `frontend/src/hooks/useGraphPath.ts` |
| `SECURITY_REMEDIATION` | 4 | `.env` (in `Project` git history `8ddcb16`), `../Project-working/.env` (tracked at HEAD `89529e2`), `frontend/.env.local`, `../Neo4j-b56a0597-Created-2026-12-03.txt` |
| `MERGE_OR_CONSOLIDATE` | 3 | `requirements.txt` (consolidate with `pyproject.toml` + lockfile), `ingest.py`, `retrieve.py` |
| `KEEP_INTEGRATION` | 2 | `LLM.ipynb` (authoritative Colab notebook), `Oracle-Team-Repo/` (relocate outside `Project/`) |
| `MOVE_EXTERNAL_STORAGE` | 1 | `../Project-working/ORACLE-Dataset/` (`540.29 MB` — decouple from Git and reunite with `D:\Project_new\ORACLE-Dataset`) |

---

## 2. External Knowledge Base & Dataset Integration (Phase F)

- **Workspace Split Discovery:** `D:\Project_new\ORACLE-Dataset` currently contains only an orphaned `.venv` (`252.41 MB`, `6,158` files) and `.pytest_cache`. The active dataset tree (`540.29 MB`, `12,146` files) resides inside `D:\Project_new\Project-working\ORACLE-Dataset\` and is committed into `Project-working/.git`, even though `10_manifests/*.json` and `preparation_state.json` still record `D:\Project_new\ORACLE-Dataset` paths.
- **Inventory & Processing State (`preparation_state.json` + `02_document_audit/audit_summary.md`):**
  - **Raw Documents:** `10` PDFs (`92.64 MB`, `1,683` audited pages, `0` exact duplicates).
  - **Registered vs. Unregistered:** All `10` raw PDFs are registered in `document_manifest.json`; `10` of `20` targeted sources in `source_acquisition_catalog.csv` (Kochi municipal budgets, stormwater drain plans, GIS shapefiles) remain unacquired (`ISS-013`).
  - **OCR (`03_searchable_pdfs/`):** `135` Class B image-only pages identified (including 100% of `disaster_management_act_2005.pdf` 29p, `mha_sdrf_ndrf_norms.pdf` 11p, `ksdma_lsgdm_plan_report_2019.pdf` 5p), plus legacy ASCII Malayalam font encoding on `kerala_orange_book_2026.pdf` pp. 1–82. `tesseract` and `ocrmypdf` are absent (`ISS-012`).
  - **Tables (`04_extracted_tables/`):** `62` CSV/JSON tables extracted for `DOC-49e4190f4271620b` (`kerala_floods_2018_memorandum_1.pdf`), but not wired into `ControlledIngestionService`.
  - **Visual & Spatial (`05_visual_evidence/`, `06_spatial_analysis/`):** `49` files (`61.80 MB`) exported for `DOC-49e4190f4271620b` & `DOC-3586e30c88620e80`; `spatial_registry.json` is unpopulated because `qgis_process`/`geopandas`/`rasterio` are absent.
  - **Prepared, Validated & Approved (`07_`..`09_`):** `10` human-approved English verbatim batches (`67` pages across `DOC-e0f6bf43b9108642`, `DOC-49e4190f4271620b`, `DOC-32b34c66222187a3`, `DOC-45ea695b0523bfaf`, `DOC-a86344108039e891`) sit in `09_oracle_ready/` with `.provenance.json` sidecars; `1` batch remains `requires_review`.
  - **Caches & Checkpoints:** `13_embedding_cache/` holds `142` validated 384-D shard files (`1.15 MB`), whereas `12_extraction_cache/` (`0` files) and `14_ingestion_checkpoints/` (`0` files) are empty.
- **Connection Without New Databases or Pipelines:** `ORACLE-Dataset/scripts/ingest_approved_corpus.py` already connects directly to `Project/src/` (`ControlledIngestionService`, `AuraDBCapacityGuard`, `KnowledgeGraphRepository`, `SentenceTransformerEmbedder`, `OpenAICompatibleLLMProvider`) by delegating to `Project/.venv`. Only external dataset path reunification (`D:\Project_new\ORACLE-Dataset`), OCR/table wiring, and authorized live extraction/AuraDB execution (`ISS-003`) are needed.
- **Placement Boundary:** Keep `data/raw/Floods.pdf` inside `Project/` (test fixture); keep all `01_raw`–`15_rejected` corpus assets, caches, and dataset preparation scripts in external `D:\Project_new\ORACLE-Dataset/` (outside application Git).

---

## 3. LLM Implementation and Notebook Rationalization (Phase G)

- **Authoritative Notebook:** `D:\Project_new\Project\LLM.ipynb` (`21` cells, `238,250` bytes). `D:\Project_new\LLM-before-reset.ipynb` is an exact SHA-256 duplicate (`5ae364641611...`) and should be deleted. Zero other `.ipynb` files exist under `notebooks/`.
- **4-State Configuration Matrix:**

| Dimension | Historically Verified (`R3.1` / `LLM.ipynb` Cells 1–16) | Current Implemented (`src/extraction/llm.py`, `settings.py`) | Live-Verified Today | Proposed Future (`ISS-004` / Stage 9+) |
|---|---|---|---|---|
| **Provider Selection** | `OpenAICompatibleLLMProvider` (`openai_compatible`) | `Settings.llm_provider` **defaults to `"google-genai"`** (`gemini-2.5-flash`); `.env` defines 0 `LLM_*` keys | Offline mocks only (`live_llm_invoked=false`) | Explicit `LLM_PROVIDER=openai_compatible` in `.env` for Qwen |
| **Model & Revision** | `sanskar003/Qwen3.5-9B-AWQ` @ `acf12fac67b9591c99f97f6716a9d0e7c20bbff5`, served as `qwen3.5-9b` | `LLM_MODEL_REVISION` stored in metadata & cache fingerprint only (not checked against server) | Unverified live (`KB2-03` pending) | Verify `/v1/models` + manifest revision parity (`KB2-03`/`04`) |
| **Serving & Connectivity** | Colab Tesla T4, `vllm==0.29.0`, `Python 3.12` `/content/vllm-env`, `127.0.0.1:8000`, `float16`, `--gpu-memory-utilization 0.80`, `--max-num-seqs 8`, `--reasoning-parser qwen3` | Pooled `httpx.Client` (lazy) + `BoundedSemaphore(1)`, `timeout=180s`, `max_retries=2`; no Windows-to-Colab tunnel | Colab server offline/frozen; Cells `[17]`–`[18]` un-executed | Authorized authenticated tunnel (or fast hosted API) for Windows backend & Stage 9 |
| **Context & Token Budget** | `max_model_len=2048`; cold load `~366.6s`, `~32-35 tok/s`, `13.7-29.4s`/call | `/tokenize` (server exact) with `3.2 chars/token` conservative fallback, `safety_margin=64`, `min_output=256`, `LLM_REQUIRE_BOUNDED_CONTEXT` | Offline `httpx.MockTransport` only | Live `/tokenize` parity check (`KB2-05`..`10`) + batch vs interactive tuning |
| **Structured Output & Cache** | `structured_outputs={"json": schema}`; strict Pydantic validation | Single-mechanism (`auto`/`structured_outputs`/`response_format`/`none`), duplicate-key & `Thinking Process:` rejection, `PersistentExtractionCache` | Offline unit tests (`R3.1`, `DEP-T13..19`) | Populate `12_extraction_cache/` in Colab batch before offline AuraDB ingestion |

---

## 4. Backend and Frontend Completeness & Actionable Plan (Phase H)

### 4.1 Backend Endpoint & Capability Matrix (`src/api/` — `14` Implemented Routes)
| Capability | Implemented? | Registered & Tested? | Frontend Connected? | Gap / Action |
|---|---|---|---|---|
| System health (`/health`, `/ready`) | Yes | Yes (`test_stage8_1_*`, `test_iss015_*`) | Yes (`dashboardApi.ts`) | None |
| System status (`/system/status`) | Yes | Yes | Yes (`settingsApi.ts` -> `SystemStatusSection`) | Reports `llm_inference = frozen_unavailable_not_required` |
| Dashboard summary (`/dashboard/summary`) | Yes | Yes | Yes (`dashboardApi.ts` -> `DashboardPage`) | None |
| Document management (`GET /documents`, `/{id}`, `/{id}/chunks`) | Yes (read-only) | Yes | Yes (`documentsApi.ts` -> `DocumentsPage`, `DocumentReaderPage`) | Missing write/delete/reprocess |
| Graph exploration (`GET /graph`, `/summary`, `/search`, `/entity/{id}`, `/entity/{id}/neighbors`) | Yes | Yes | Yes (`graphApi.ts` -> `GraphPage`) | Missing shortest-path route (`/graph/path`) |
| Evidence retrieval (`GET /evidence/{evidence_id}`) | Yes | Yes | Yes (`evidenceApi.ts` -> `EvidenceInspectionModal`) | None |
| Hybrid search & applicability (`POST /retrieval/search`) | Yes | Yes (`test_stage8_*`, `R5.2-V`) | Yes (`queryApi.ts` -> `AskOraclePage` search mode) | Latency median `3.27s` (`ISS-014`) |
| Document registration / upload / processing / job progress / ingestion | **Missing** | N/A | Disabled (`documentApi.ts` throws) | Implement Stage 8.2 upload & async job routes |
| Agent / decision integration (`/decisions/query`, `/agents/runs/{id}`) | **Missing** | N/A | `queryApi.submitQuery()` throws explicit frozen message | Team Stage 9-14 implementation |
| Analysis history persistence (`/history/*`) | **Missing** | N/A | `historyApi.ts` returns empty in `local_integration`, mock in `preview` | Add SQLite/Neo4j history store in Stage 14 |
| Authentication & authorization (`/auth/*`, middleware) | **Missing** | N/A | `auth.ts` uses `localStorage`; `authApi.ts` is unreferenced | Add JWT/API-key middleware + wire `authApi` (`ISS-011`) |
| Error handling | Yes | Yes (`422`/`404`/`503` sanitized) | Yes (`classifyApiError` in `client.ts`) | Add rate limiting (`slowapi`) |

### 4.2 Frontend Completeness & Actionable Completion Plan
- **Live-Connected in `local_integration` Mode:** `DashboardPage`, `DocumentsPage`, `DocumentReaderPage`, `GraphPage` (snapshot, search, entity inspector, neighbors), `EvidenceInspectionModal`, `SystemStatusSection`, and `AskOraclePage` Evidence Search.
- **Mocked / Stubbed / Disabled:** `AskOraclePage` Multi-Agent Synthesis (`submitQuery` throws explicit disabled msg), `HistoryListPage` & `HistoryDetailPage` (`historyApi` uses `mockHistorySummaries` in `preview` mode, empty in `local_integration`), `LoginPage` (`services/auth.ts` local mock session), `SettingsContext` (`localStorage` + `mockUserSettings` defaults), and `GraphPage` shortest-path button (`throws 'not implemented in Stage 8.1'`).
- **Actionable Frontend Plan:**
  1. *(Immediate)* Remove 6 confirmed dead files (`authApi.ts`, `documentApi.ts`, `types/document.ts`, `types/evidence.ts`, `mockOracleData.ts`, `PlaceholderPage.tsx`) and resolve the `12` `oxlint` warnings (`ISS-021`). Keep `DocumentGrid.tsx` and `useGraphPath.ts` under review until Stage 14 confirms path UI.
  2. *(Stage 8.2)* Connect document upload & ingestion job polling UI to new Stage 8.2 endpoints.
  3. *(Stage 14)* Wire `AskOraclePage` synthesis cards to `POST /api/v1/decisions/query`, `History*Page` to real persistence endpoints, `useGraphPath` to `GET /api/v1/graph/path` (or disable button cleanly), and `LoginPage` to real JWT auth (or gate login behind `VITE_APP_MODE=authenticated`).
  4. *(Verification)* Add Vitest/Playwright smoke tests (`ISS-019`).

---

## 5. Documentation & Historical Artifact Rationalization (Phase J)

Recommended 7-tier hierarchy (preserving exact paths for all test-loaded JSON/MD/patch artifacts until test loaders are updated):

1. **Maintained Root Docs:** `README.md` (rewrite to Stage 8.1/R6), `docs/query_workload.md`.
2. **Developer Handover:** `docs/stages/stage8r/R6_AGENT_DEVELOPMENT_HANDOVER/`, `docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/`.
3. **Architecture & Contracts:** `docs/architecture/` (consolidate ontology `r2.1`, relationship `r2.2`, agent I/O `r4.1`/`r4.2`/`r4.3`, and Stage 2/3 summaries).
4. **API Reference:** `docs/api/` (generated OpenAPI schema + Stage 8.1/8.2 endpoint spec).
5. **Evaluation & Test-Loaded Evidence (Preserve Exact Paths):** `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/` and `R5_2_CONTROLLED_AGENT_FIXTURES/` (loaded by `tests/fixtures/agent_evaluation_loader.py`), plus test-asserted `R1_1`, `R1_2`, `R1_3` reports/patches and `docs/audit/2026-12-06/ORACLE_MASTER_AUDIT_REPORT.md`.
6. **Academic Evidence:** `Audits/` (consolidate 14 reports + 8 screenshots under `docs/evidence/audits/`) and `docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/`.
7. **Historical Archive:** Unreferenced `stage8r/*.patch` files (`rollback_final_acceptance.patch`, `rollback_r1_2_v.patch`, `rollback_r1_3_v_complete.patch`, etc.), `scratch/r5_1/raw_captures.json`, and `artifacts/oracle_extraction_bundle_v3.zip` -> `archive/historical/`.
