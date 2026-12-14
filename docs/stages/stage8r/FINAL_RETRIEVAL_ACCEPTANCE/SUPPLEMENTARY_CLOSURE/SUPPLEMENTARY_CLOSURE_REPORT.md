# Project Oracle — Supplementary Closure Report (`CAV-F04 Residual`, `CAV-F07`, `CAV-F08`)

**Date:** 2026-12-11  
**Workspace:** `D:\Project_new\Project`  
**Decision:** **`ACCEPTED WITHIN VERIFIED SCOPE — READY FOR R1.4`** *(Prior `CAV-F01`–`CAV-F06` closures preserved; representative municipal corpus ingestion, live multi-evidence cardinality validation, and general natural-language entailment remain separate outstanding obligations. Halted cleanly before R1.4.)*

---

## 1. Explicit Closure Evidence

### 1.1 `CAV-F04 residual` — Conservative Frontend Status Normalization (**CLOSED — VERIFIED**)
- **Affected Source:** [`frontend/src/utils/evidenceCoverage.ts`](file:///d:/Project_new/Project/frontend/src/utils/evidenceCoverage.ts) (`normalizeEvidenceCoverage()`, `resolveItemBadge()`), [`frontend/src/pages/AskOraclePage.tsx`](file:///d:/Project_new/Project/frontend/src/pages/AskOraclePage.tsx)
- **Before-Fix Reproductions (`SUPPLEMENTARY_VERIFICATION_EVIDENCE.json`):**
  - *Reproduction A (unknown `retrieval_execution_status: "unknown_future_status"`):* previously returned `conclusionReadiness: "ready_for_synthesis"`, `isSafeForAffirmativeConclusion: true`, badge `"Supporting"`.
  - *Reproduction B (inconsistent `coverage_status: "partial"` + `missing_requirements` + `ready_for_synthesis`):* previously returned `conclusionReadiness: "ready_for_synthesis"`, `isSafeForAffirmativeConclusion: true` (utility-level consumer gate contradicted badge `"Partial / Scope-Limited"`).
  - *Reproduction C (incomplete response missing `retrieval_execution_status` & `recommended_retrieval_status`):* previously returned `ready_for_synthesis`, `isSafeForAffirmativeConclusion: true`, badge `"Supporting"`.
- **Utility vs Rendered UI Distinction:** Before hardening, `AskOraclePage.tsx` consumed `normCov.isSafeForAffirmativeConclusion` directly on the readiness pill color (green emerald styling on Reproductions A/B/C) and `resolveItemBadge()` emitted green `"Supporting"` pills on Reproductions A & C while Reproduction B showed a contradictory emerald readiness badge above an amber `"Partial / Scope-Limited"` pill.
- **Correction Applied:**
  - Enforced complete status-contract validation matching [`src/retrieval/applicability.py`](file:///d:/Project_new/Project/src/retrieval/applicability.py):
    - `isSafeForAffirmativeConclusion = true` requires ALL of: `coverageStatus === "adequate"`, `conclusion_readiness === "ready_for_synthesis"`, `retrieval_execution_status === "completed"`, `recommended_retrieval_status === "success"`, zero `missing_requirements`, zero conflicts/degradation/ambiguity, and valid mandatory `requirement_assessments`.
    - `isQualifiedForSynthesis = true` (with `isSafeForAffirmativeConclusion = false`) requires `coverage_status === "adequate_with_qualifications"`, `conclusion_readiness === "qualified_for_synthesis"`, `retrieval_execution_status` in `{"completed", "degraded"}`, `recommended_retrieval_status === "success"`, zero missing requirements, zero conflicts/ambiguity, and valid assessments.
    - All incomplete, unknown, or incompatible payloads downgrade conservatively (`insufficient_do_not_conclude` / `service_degraded_do_not_conclude` / `conflict_unresolved_do_not_conclude`), set `statusContractConsistent = false`, render an explicit amber contract-downgrade warning banner in `AskOraclePage.tsx`, and restrict `resolveItemBadge()` to `"Partial / Scope-Limited"` / `"Background Only"`.
- **Verification:** `16/16` Node v24.18.0 tests passing in [`evidenceCoverage.test.mjs`](file:///d:/Project_new/Project/frontend/src/utils/evidenceCoverage.test.mjs), `tsc` exit `0`, `oxlint` exit `0`, `vite build` exit `0`. Headless Playwright browser execution is not installed and remains explicitly undisclosed outside static/Node scope.

### 1.2 `CAV-F07` — Post-Filter Context Referential Integrity (**CLOSED — VERIFIED**)
- **Affected Source:** [`src/retrieval/pipeline.py`](file:///d:/Project_new/Project/src/retrieval/pipeline.py) (`RetrievalPipeline.retrieve()` quarantine-filtering branch)
- **Before-Fix Reproduction (`SUPPLEMENTARY_VERIFICATION_EVIDENCE.json`):**
  - Mixed claim `CLM-MIX` (`evidence_ids=["EV-OK", "EV-SHARED"]`) retained stale `evidence_count: 3`; `CLM-DROP` retained `source_chunk_id="C-CONF"` and stale `evidence_count: 2`; `ctx_meta["retained_evidence_count"]` stayed `4` while `len(ctx.evidence) == 2`; quarantined-only source `"D-CONF"` remained in `ctx.sources`.
- **Correction Applied:**
  - Preserved mixed-evidence claims retaining clean evidence while updating `evidence_ids` and `evidence_count = len(surv_eids)` and re-anchoring `source_chunk_id` / document metadata cleanly onto surviving clean evidence when the original anchor was quarantined.
  - Pruned reverse `evidence["claim_ids"]` and `evidence["claim_id"]` strictly to retained claims (dropping orphaned evidence).
  - Filtered `ctx.sources` to document IDs referenced by surviving chunks, evidence, or claims (excluding quarantined-only `D-CONF`).
  - Recomputed `ctx_meta["retained_evidence_count"] = len(final_ev)`, recorded `quarantined_chunk_ids` and `quarantined_chunk_evidence_ids`, and kept budget `omitted_evidence_*` counters isolated from quarantined IDs.
- **Verification:** `test_mixed_evidence_claim_preserved_counts_and_sources_consistent` in [`tests/test_supplementary_closure.py`](file:///d:/Project_new/Project/tests/test_supplementary_closure.py) passed end-to-end including FastAPI `/api/v1/retrieval/search`.

### 1.3 `CAV-F08` — Unknown-Page Sentinel Convention & Display (**CLOSED — VERIFIED**)
- **Affected Sources:** [`src/retrieval/context_builder.py`](file:///d:/Project_new/Project/src/retrieval/context_builder.py), [`src/models/retrieval.py`](file:///d:/Project_new/Project/src/models/retrieval.py), [`src/api/schemas.py`](file:///d:/Project_new/Project/src/api/schemas.py), [`frontend/src/utils/evidenceCoverage.ts`](file:///d:/Project_new/Project/frontend/src/utils/evidenceCoverage.ts), [`frontend/src/pages/AskOraclePage.tsx`](file:///d:/Project_new/Project/frontend/src/pages/AskOraclePage.tsx)
- **Authoritative Unknown-Page Sentinel Contract (Agent & Consumer Note):**
  1. Valid physical document pages are strictly 1-based positive integers (`page_number >= 1`).
  2. When ingested source chunks legitimately omit `page_number` (`None` across all merged candidates), [`ResultFusionEngine.fuse()`](file:///d:/Project_new/Project/src/retrieval/fusion.py) emits `RetrievedChunk.page_number = 0` strictly as a legacy non-breaking unknown-page sentinel (`int` schema backward compatibility).
  3. Supplied invalid page inputs (`0`, `-1`, floats such as `1.9`, `±inf`, `nan`, `bool`, strings) are rejected/quarantined at fusion time and NEVER reach `RetrievedChunk` (`CAV-F08` / `VFY-R02` / `VFY-R03`).
  4. `ContextBuilder` enriches Evidence/Claim `page_number` ONLY when `src_chunk.page_number > 0`, leaving unknown pages as `None` on Evidence and Claim dicts.
  5. UI/agent citation consumers MUST interpret `page_number <= 0` or missing/non-integer values as `"Page unknown"` (never `(Page 0)` and never `?page=0` document-reader deep links).
- **Verification:** `test_missing_page_emits_zero_sentinel_without_polluting_evidence_or_claims` + `evidenceCoverage.test.mjs` test #16 passed.

---

## 2. Final Acceptance Statement
With `VFY-R01`–`VFY-R03`, `CAV-F01`–`CAV-F06`, `CAV-F04 residual`, `CAV-F07`, and `CAV-F08` all verified closed within offline Python, FastAPI `TestClient`, Node utility, TypeScript, lint, Vite build, and read-only AuraDB boundaries, **the retrieval foundation is ACCEPTED within its verified scope and READY FOR R1.4**.
