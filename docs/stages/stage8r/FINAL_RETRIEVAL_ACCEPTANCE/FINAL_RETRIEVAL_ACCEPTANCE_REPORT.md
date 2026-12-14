# Project Oracle — Final Combined Retrieval Acceptance Report (`R1.2-V` & `R1.3-V` Integration Closure)

**Date:** 2026-12-11  
**Workspace:** `D:\Project_new\Project`  
**Decision:** **`ACCEPTED WITHIN VERIFIED SCOPE — READY FOR R1.4`** *(Overall `ISS-007` remains **PARTIALLY RESOLVED** pending representative Kochi/Ernakulam municipal corpus ingestion and live evaluation; halted cleanly before R1.4)*

---

## 1. Independent Closure Assessment

| Scope Component | Closure Status | Basis |
|---|---|---|
| **R1.2-V Residual Provenance Closure (`VFY-R01`–`VFY-R03`)** | **CLOSED — VERIFIED (`VERIFIED — HARDENED`)** | Verified under [`FINAL_HARDENING`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/FINAL_HARDENING/R12V_FINAL_HARDENING_REPORT.md): exact non-stripped `text` comparison, canonical stripped metadata fields, strict 1-based `int >= 1` (or `None` sparse) `page_number` validation preventing `1.9 -> 1` truncation and `±inf` `OverflowError`, and pipeline-level quarantined-chunk filtering (`44/44` passing tests). |
| **R1.3-V Implementation & Combined Hardening (`CAV-F01`–`CAV-F05`)** | **CLOSED — VERIFIED (`VERIFIED — HARDENED`)** | Closed all 5 combined acceptance findings below (`9/9` Python acceptance tests, `10/10` Node frontend tests, `270/270` targeted retrieval tests, `499/499` offline tests, `5/5` live read-only AuraDB tests). |
| **Representative Corpus Operational Evaluation (`ISS-007`)** | **OPEN — PENDING REPRESENTATIVE DATA** | AuraDB `d6cee752` still contains only `Floods.pdf` (`3` chunks, `32` nodes, `48` relationships); synthetic/controlled fixtures do not establish real-world Kochi municipal precision/recall. |

---

## 2. Investigation Outcomes (`CAV-F01` through `CAV-F05`)

1. **`CAV-F01` — Joint Consistency & Financial-Period Binding (`Confirmed Defect -> Fixed`):**
   - *Reproduced Pre-Fix:* `_units_are_linked()` allowed equal `document_id` or generic entity IDs to bridge records, and Case 3 (`FY 2020-21` approval + unrelated `FY 2025-26` calendar in same doc) and Case 4 (multi-project, multi-period single passage) falsely returned `adequate / success / ready_for_synthesis`. Explicitly revised/approved records (`Case 6`) flagged a false currency conflict (`Rs 12 crore` vs `Rs 42 crore`) and failed `matches_geo` when jurisdiction was only in `sources`.
   - *Correction ([`src/retrieval/applicability.py`](file:///d:/Project_new/Project/src/retrieval/applicability.py)):* Removed bare `document_id` linkage; restricted entity linkage to non-generic entities (excluding `Zone`, `Risk`, `Mitigation`, `Policy`, geography, and generic risk/mitigation terms) and blocked linking when a competing non-requested asset is named; preserved text technical-ID linkage (`PRJ-KOC-01`, `RV-T25`); enforced clause-level period checks (`explicit_period`) and superseded/revised approval handling (`_REVISION_SUPERSEDE_PATTERN` + out-of-period clause filtering in requested-period monetary conflict checks + source jurisdiction fallback).
2. **`CAV-F02` — Complete Outcome-Status Vocabulary (`Confirmed Doc Omission -> Reconciled`):**
   - Audited all code branches across `src/retrieval/applicability.py` and documented every value across `retrieval_execution_status`, `coverage_status`, `recommended_retrieval_status`, and `conclusion_readiness` in [`FINAL_RETRIEVAL_CONTRACT.md`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/FINAL_RETRIEVAL_CONTRACT.md). Added explicit `empty_query`, `unavailable_database`/`failed`/`service_degraded_do_not_conclude`, `degraded_no_candidates`/`retrieval_component_unavailable`, and `no_relevant_candidates` contract coverage.
3. **`CAV-F03` — Evidence-Role Contract Reconciliation (`Confirmed Doc Drift -> Reconciled`):**
   - Historical prose referenced `supports_dimensions`, `background_dimensions`, and `"background"`, whereas `assess_evidence_coverage().to_dict()` emits `covered_dimensions`, `partial_dimensions`, `mismatched_or_unestablished_dimensions`, and `role: "supporting" | "background_only"`. Reconciled the authoritative contract strictly to the serialized JSON schema without mutating historical reports.
4. **`CAV-F04` — Frontend Runtime & Semantic Compatibility (`Confirmed Gap -> Fixed & Verified Within Static/Node Scope`):**
   - *Correction:* Added [`frontend/src/utils/evidenceCoverage.ts`](file:///d:/Project_new/Project/frontend/src/utils/evidenceCoverage.ts), updated [`oracleApi.ts`](file:///d:/Project_new/Project/frontend/src/types/oracleApi.ts) (`BackendEvidenceRoleEntry` matching real keys), and hardened [`AskOraclePage.tsx`](file:///d:/Project_new/Project/frontend/src/pages/AskOraclePage.tsx) so `undefined`, `null`, `{}`, missing arrays, unknown/unsupported statuses, service degradation, conflicts, and partial/historical/proposed items render safely without throwing or labelling partial evidence as full `"Supporting"` proof.
   - *Verified:* `10/10` Node v24.18.0 runtime tests (`evidenceCoverage.test.mjs`), `tsc.cmd -b --noEmit` (`exit 0`), `oxlint.cmd` (`0` warnings/errors), `vite build` (`exit 0`). Headless browser DOM execution (Playwright) is not installed and remains explicitly unexecuted.
5. **`CAV-F05` — Complete Rollback Artifact Coverage (`Confirmed Path Completeness Gap -> Fixed`):**
   - `rollback_r1_3_corrected.patch` (`5` targets) omitted the 2 new R1.3 deletions, and `rollback_r1_3_v.patch` (`3` targets) omitted deleting `tests/test_iss007b_v_independent_verification.py`. Preserved historical patches untouched and generated complete isolated-verified patches [`rollback_final_acceptance.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/rollback_final_acceptance.patch) (`6/6`), [`rollback_r1_3_v_complete.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/rollback_r1_3_v_complete.patch) (`4/4`), and [`rollback_r1_3_complete.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/rollback_r1_3_complete.patch) (`7/7`).

---

## 3. Cross-Stage Compatibility, Operational DB Safety & Limitations

- **Cross-Stage Compatibility:** `assess_evidence_coverage()` now directly enforces `context_metadata["quarantined_chunk_ids"]` (`Section 8`), matching `RetrievalPipeline`'s filtering and blocking standalone callers from regaining applicability through quarantined chunks (`VFY-R01`/`R02`/`R03` + `R13` + `CAV-F01` verified via `TestClient`).
- **Operational Database Safety:** Zero Neo4j mutations, schema writes, or dataset edits. Confirmed read-only live AuraDB `d6cee752` checks passed (`5/5` in `42.38s`), while the `13` schema/repository tests remained withheld.
- **Scientific Limitations & Distinction of Claims:** Deterministic pattern matching is NOT general natural-language entailment; historical vs current corpus representation in AuraDB `d6cee752` remains `Floods.pdf` (`3` chunks), so municipal decision accuracy awaits representative corpus ingestion and live R1.4/agent validation.

## 4. R1.4 Readiness
**READY FOR R1.4** within verified offline, provenance, applicability, API, frontend static/Node, and read-only AuraDB boundaries. Halted cleanly before R1.4.
