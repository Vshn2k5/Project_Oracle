# Project Oracle — API and Frontend Compatibility Report (`R1.3-V`)

---

## 1. FastAPI Backend Contract Inspection (`/api/v1/retrieval/search`)

- **Inspected Modules:** [`src/api/schemas.py`](file:///d:/Project_new/Project/src/api/schemas.py), [`src/api/routes/retrieval.py`](file:///d:/Project_new/Project/src/api/routes/retrieval.py), [`src/models/retrieval.py`](file:///d:/Project_new/Project/src/models/retrieval.py)
- **Additive Backward Compatibility:**
  - Public endpoint paths (`GET /api/v1/health`, `GET /api/v1/ready`, `GET /api/v1/system/status`, `GET /api/v1/documents`, `GET /api/v1/graph`, `POST /api/v1/retrieval/search`, `GET /api/v1/evidence/{evidence_id}`) are unchanged.
  - Existing fields (`request_id`, `query`, `retrieval_status`, `score_calibration`, `scoring_metadata`, `chunks`, `claims`, `evidence`, `sources`, `component_latencies_ms`, `component_statuses`, `warnings`, `limitations`, `context_metadata`) retain their structure and semantics.
  - `evidence_coverage` remains serialized via `SearchResponse` and now carries additive requirement-level hardening fields (`retrieval_execution_status`, `conclusion_readiness`, `global_applicability_semantics`, `evidence_role_map`, and `RequirementAssessment.background_evidence_ids` / `background_chunk_ids`).
- **Verified HTTP Sample (`TestClient` on isolated `create_app`):** Captured in `ISS007B_V_ADVERSARIAL_BEFORE_AFTER_EVIDENCE.json` (`status_code=200`, `retrieval_status="insufficient_evidence"`, `conclusion_readiness="insufficient_do_not_conclude"`).

---

## 2. Frontend Inspection & Compatible Consumer Hardening (`R13-F08`)

### Pre-Hardening Finding
Before R1.3-V, [`frontend/src/types/oracleApi.ts`](file:///d:/Project_new/Project/frontend/src/types/oracleApi.ts) omitted `evidence_coverage` and `scoring_metadata` from `BackendSearchResponse`, and [`frontend/src/pages/AskOraclePage.tsx`](file:///d:/Project_new/Project/frontend/src/pages/AskOraclePage.tsx) did not render `coverage_status`, `conclusion_readiness`, conflict warnings, missing requirements, or `"Supporting"` vs `"Background Only"` evidence roles. A user viewing `"success"` on conflicting results (`REL-T32`) or partial hits saw no coverage boundary.

### Minimal Compatible Fixes Applied
1. **`frontend/src/types/oracleApi.ts`:** Added `BackendRequirementAssessment`, `BackendEvidenceCoverage`, `BackendEvidenceRoleEntry`, and optional `scoring_metadata` + `evidence_coverage` properties on `BackendSearchResponse` without breaking preview mode or existing mock adapters.
2. **`frontend/src/pages/AskOraclePage.tsx`:**
   - Added an **Evidence Coverage & Applicability** panel displaying `coverage_status`, `conclusion_readiness`, and `retrieval_execution_status`.
   - Rendered a prominent conflict alert banner (`Conflicting evidence detected`) whenever `potential_conflict_detected` is `true` or `coverage_status === "conflicting_evidence"`.
   - Listed `missing_requirements` and `diagnostic_reasons` transparently so partial hits cannot masquerade as complete answers.
   - Added a conservative fallback warning when `evidence_coverage` is absent or empty (`RV-T06`).
   - Badged retrieved evidence and chunks with `"Supporting"` vs `"Background Only"` pills derived from `evidence_role_map` / `applicable_*_ids` vs `background_*_ids`.

---

## 3. Frontend Verification Results & Scope Disclosure

- `.\node_modules\.bin\tsc.cmd -b --noEmit` in `D:\Project_new\Project\frontend`: **Exit 0** (zero TypeScript errors).
- `.\node_modules\.bin\oxlint.cmd src/pages/AskOraclePage.tsx src/types/oracleApi.ts`: **Exit 0** (`Found 0 warnings and 0 errors. Finished in 65ms on 2 files with 116 rules`).
- **Explicit Disclosure:** Live headless browser (Playwright) rendering and interactive click-through verification were **not** executed in this offline verification session; runtime frontend behavior is attested via static type-checking, lint validation, and unit assertions over the API payload contract.
