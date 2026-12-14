# Project Oracle — Stage 8.1: Existing Frontend and Backend Integration Report

**Date:** 2026-12-03  
**Workspace:** `d:\Project_new\Project`  
**Target Database:** Neo4j AuraDB Free (`d6cee752`, encrypted `neo4j+s://`)  
**Scope:** Integration of the teammate-supplied React + TypeScript + Vite frontend (`oracleFrontend (2).zip`) with the Stage 8 FastAPI + GraphRAG backend without requiring a live LLM, Neo4j Desktop, Colab, Docker, or elevated privileges.

---

## 1. Executive Summary

Stage 8.1 preserved and integrated the teammate-developed frontend inside `d:\Project_new\Project\frontend\` and connected it cleanly to the local FastAPI backend (`http://127.0.0.1:8000/api/v1`) backed by Neo4j AuraDB Free (`d6cee752`) and CPU `all-MiniLM-L6-v2` embeddings.

All 14 integration deliverables were completed and verified after final edits:
- **Frontend quality & security:** `oxlint` reports `0 errors` (`12 warnings`, down from baseline `55 errors` and `13 warnings`); TypeScript + Vite production build exits `0` (`frontend/build/`); JS bundle secret scan reports `0` `.env` secret value hits and `0` environment key name hits (`[]`).
- **Live & degraded UI verification:** Headless Chrome CDP E2E tests verified all views (`01`–`07` live + `08` unavailable backend) with `0` console errors, `0` uncaught exceptions, `0` failed HTTP requests, `localStorage.token = null`, and `18` live API calls.
- **Backend & AuraDB safety:** Offline test suite passed (`236 passed, 18 deselected, 1 warning in 98.25s`); live read-only AuraDB tests passed (`7 passed in 41.22s`); post-test Neo4j state remained strictly unmutated (`32` nodes, `48` relationships, `1` real `Document` `DOC-47556119c8318226`, `0` synthetic records).

---

## 2. Frontend Extraction & Baseline vs. Final Checks

| Check | Baseline (Post-`npm ci` from ZIP) | Final (After Integration Edits) |
| :--- | :--- | :--- |
| Archive / Workspace | `117` files extracted from `oracleFrontend (2).zip` (excluding `.git/`, `node_modules/`, stale `dist/`); `157` npm packages installed (`Node v24.18.0`, `npm 12.0.2`) | Preserved teammate UI structure under `d:\Project_new\Project\frontend\` |
| Lint (`npm run lint` / `oxlint`) | Exit `1` — `55 errors`, `13 warnings` (`useMock` naming violating `rules-of-hooks`; conditional/post-return hooks in `GraphPage.tsx`, `DocumentEditModal.tsx`) | **Exit `0`** — `0 errors`, `12 warnings` (`106` files, `116` rules) |
| Typecheck & Build (`tsc -b && vite build`) | Exit `0` (`7.99 s`) | **Exit `0`** (`11.76 s`, `2201` modules, `outDir: 'build'`) |
| JS Bundle Secret Scan (`frontend/build/*.js`) | Not scanned at baseline | **Pass** — `Secret value hits: 0`, `Env key name hits: []` |

> **Windows Build Note:** An existing OS handle lock (`EPERM` / `DELETE_PENDING`) on `frontend\dist\assets` blocked Vite's directory cleanup. `frontend/vite.config.ts` configures `build.outDir: 'build'` (gitignored alongside `dist/`) so builds run cleanly without admin privileges.

---

## 3. Architecture & Runtime Mode Separation

To avoid coupling placeholder authentication to live data retrieval, `frontend/src/config/runtimeMode.ts` defines three explicit modes:

1. **`local_integration` (Default in `frontend/.env.local` & `.env.example`):**
   - `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1`
   - `VITE_APP_MODE=local_integration`
   - `VITE_API_TIMEOUT_MS=30000`
   - Bypasses login gating with an explicit `Local Workspace` session (`localStorage.token = null`), queries live FastAPI + AuraDB endpoints, and disables unimplemented write/upload/export controls clearly as `(Read-Only)`.
2. **`preview`:** Explicit mock/preview mode (`?mode=preview` / `VITE_APP_MODE=preview`).
3. **`authenticated`:** Reserved for bearer-token authenticated deployments (`Authorization: Bearer <token>` header in `frontend/src/services/api/client.ts`).

Credential hygiene guarantees zero AuraDB URIs, usernames, passwords, database IDs, or API secrets exist in `frontend/.env*`, frontend source, or built bundles.

---

## 4. Backend Hardening & Read-Only API Extensions

To serve the teammate frontend cleanly while preserving Stage 8 invariants:
- **Thread-safe retriever state:** Added `ThreadLocalField` descriptor in `src/retrieval/_thread_state.py` and applied it to `VectorRetriever`, `KeywordRetriever`, `GraphRetriever`, `ContextBuilder`, and `EntityResolver`.
- **Read-only graph & document endpoints:** Extended `GraphReadService` in `src/ingestion/controlled.py` (`get_graph_snapshot()` now returning `:Chunk` and `:Evidence` nodes plus deterministic edge IDs, `get_graph_summary()`, `get_dashboard_summary()`, `search_graph_entities()`, `get_graph_entity_details()`, `get_entity_neighbors()`, `get_document_detail()`, `get_document_chunks()`), backed by typed Pydantic models in `src/api/schemas.py` and read-only FastAPI routes (`src/api/routes/dashboard.py` -> `/api/v1/dashboard/summary`, plus `documents.py`, `graph.py`, `main.py`).

---

## 5. Frontend Integration & Data Fidelity Highlights

- **Typed Adapters (No Fabricated Metrics):** `frontend/src/types/oracleApi.ts` and `frontend/src/services/api/adapters.ts` map live backend payloads to UI view models without inventing document years, categories, page counts, file sizes, or calibrated confidence percentages.
- **Dashboard (`DashboardPage.tsx`):** Displays real database counts (`1` Document with `3 / 33` ingested chunks, `16` Domain Entities across `32` total graph nodes, `6` Evidence records supporting `6` claims), live subsystem health, unavailable specialist analysis history, and honest spatial map unavailability (`GIS flood-risk map tiles are not ingested yet`).
- **Knowledge Graph (`GraphPage.tsx`, `GraphToolbar.tsx`, `entityTypeConfig.ts`):** Aligned filter labels and visual config to the Project Oracle ontology (`Zone`, `Risk`, `Infrastructure`, `Mitigation`, `Budget`, `Policy`, `Project`, plus `Document`, `Chunk`, `Claim`, `Evidence`) and restricted neighborhood depth controls (`Depth: 1 2`) to match the backend `1`–`2` hop limit.
- **Document Library & Reader (`DocumentsPage.tsx`, `DocumentReaderPage.tsx`):** Lists `Floods` (`DOC-47556119c8318226`), notes partial coverage (`3 of 33 PDF chunks across 16 pages`, indexed pages `p.3`, `p.4`, `p.10`), displays verbatim persisted chunks, and disables upload/edit/download buttons in read-only mode.
- **Ask Oracle & Evidence Inspection (`AskOraclePage.tsx`, `EvidenceInspectionModal.tsx`):** Executes live `POST /api/v1/retrieval/search` hybrid vector/keyword/graph retrieval with per-component telemetry (`entity_resolver=ok`, `vector=ok`, `keyword=ok`, `graph=ok`, `context_builder=ok`) and `calibration: uncalibrated_heuristic_fusion`, while clearly reporting deferred LLM synthesis. Clicking an evidence item opens live `GET /api/v1/evidence/{evidence_id}` provenance with highlighted `[start, end]` offsets and linked claim/subject metadata.
- **Settings (`SettingsPage.tsx`, `SystemStatusSection.tsx`, `SecuritySection.tsx`):** Displays live API version (`v0.8.0`), AuraDB readiness, vector/full-text index health (`ONLINE`), frozen LLM status, and session security posture. Increasing `VITE_API_TIMEOUT_MS` to `30000` eliminated transient 20s boundary timeout alerts during AuraDB health probes.

---

## 6. One-Click Windows Launcher

Created `d:\Project_new\Project\launch_oracle.py` and `d:\Project_new\Project\start_oracle.bat`:
- Validates `.venv`, Neo4j environment key presence (without printing values), `frontend/node_modules`, and `frontend/.env.local` (creating safe `local_integration` `30000ms` defaults if absent).
- Redirects backend/frontend process output to log files (`oracle_backend.log`, `oracle_frontend.log`) to prevent Windows `subprocess.PIPE` buffer deadlocks observed around request #7 under Neo4j driver warning output.
- Polls `/api/v1/ready` (`180s` default timeout accommodating cold `all-MiniLM-L6-v2` + AuraDB wakeup) before opening the UI and performs clean process-tree shutdown on exit.

---

## 7. Verification Evidence & Screenshots

### Automated Backend & AuraDB Verification (Final Run)
- **Offline tests:** `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` -> **`236 passed, 18 deselected, 1 warning in 98.25s`**
- **Live read-only AuraDB tests:** `.\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_neo4j_schema.py tests/integration/test_aura_retrieval_readonly.py -v` -> **`7 passed in 41.22s`**
- **Post-test database non-mutation check (`d6cee752`):**
  - `total_nodes = 32`
  - `total_rels = 48`
  - `docs = [{'id': 'DOC-47556119c8318226', ...}]` (`0` synthetic documents, `0` unintended writes)

### UI Screenshots (`d:\Project_new\Project\Audits\screenshots\`)
1. `01_dashboard_live.png` — Overview metrics, unavailable map/history states, live subsystem health.
2. `02_knowledge_graph_live.png` — `32` nodes, `49` edges rendered, ontology filters, `Depth: 1 2`, `storm drains` (`ENT-3852cf4d429e`) entity details.
3. `03_documents_library_live.png` — Real `Floods` (`DOC-47556119c8318226`) entry, `3 of 33 PDF chunks`, disabled read-only upload.
4. `04_document_reader_live.png` — Page `3 / 16` (`p.3, p.4, p.10`), verbatim flash-flood chunk, read-only download disabled.
5. `05_ask_oracle_evidence_search.png` — Live hybrid evidence retrieval, matched entities, claims, `uncalibrated_heuristic_fusion`, and frozen LLM banner.
6. `06_evidence_inspector_modal.png` — `EVD-4ea089ecf97a` live provenance modal highlighting character span `[23, 101]` inside `DOC-47556119c8318226-P03-C0004`.
7. `07_settings_system_status.png` — System & Architecture diagnostics (`v0.8.0`, `d6cee752`, `Operational`, `ONLINE` indexes, zero timeout alerts).
8. `08_backend_unavailable.png` — Clean degraded UI when FastAPI is stopped (`Unable to load dashboard data. Cannot reach Project Oracle API at http://127.0.0.1:8000/api/v1. Verify the FastAPI server is running.`, `Try again`, `—` metric placeholders, no fabricated numbers).
