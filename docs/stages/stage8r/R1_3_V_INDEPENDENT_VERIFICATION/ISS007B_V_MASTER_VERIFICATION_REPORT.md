# Project Oracle — ISS-007B Independent Verification and Hardening Report (`R1.3-V`)

**Date:** 2026-12-10  
**Stage:** `R1.3-V` — Independent Verification & Targeted Hardening of Contextual Applicability, Evidence Coverage, and Retrieval Outcome Contracts (`ISS-007B`)  
**Repository:** `D:\Project_new\Project` (`main` @ `2cf8ebe187634cade2614a403815c6330c2f9ee6`)  
**Verdict:** **`VERIFIED — HARDENED`** *(Overall `ISS-007` remains **PARTIALLY RESOLVED** pending representative Kochi/Ernakulam operational corpus ingestion and evaluation)*

---

## 1. Executive Summary

An independent technical verification of the R1.3 `ISS-007B` implementation confirmed the core R1.3 architectural direction (`r1.3_contextual_applicability_v1`) while reproducing **10 initial review findings (`R13-F01`–`R13-F10`)** and **3 additional adversarial boundary defects (`RV-F11`–`RV-F13`)**. Targeted, backward-compatible hardening was applied to `src/retrieval/applicability.py`, `frontend/src/types/oracleApi.ts`, and `frontend/src/pages/AskOraclePage.tsx`, backed by 32 new offline verification tests (`tests/test_iss007b_v_independent_verification.py`), before-and-after benchmarks, isolated rollback verification (`rollback_r1_3_corrected.patch` and `rollback_r1_3_v.patch`), and confirmed-safe regression testing.

---

## 2. Mandatory Prerequisite Gate Result (`R1.1`, `R1.2`, `R1.2-V`, `R1.3`)

| Prior Stage | Expected Baseline Artifact Directory | Gate Status | Verified State |
|---|---|---|---|
| **R1.1 (`ISS-006`)** | `docs/stages/stage8r/R1_1_ISS006/` | **PASS** | Multi-evidence tests (`20/20`) present and passing (`tests/test_iss006_multi_evidence.py`). |
| **R1.2 (`ISS-007A`)** | `docs/stages/stage8r/R1_2_ISS007_SCORING/` | **PASS** | Bounded channel scoring tests (`43/43`) present and passing (`tests/test_iss007a_scoring.py`). |
| **R1.2-V (`ISS-007A` Verification)** | `docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/` | **PASS** | Verified independently implemented and accepted (`VERIFIED — HARDENED`); `72/72` R1.2-V tests pass. |
| **R1.3 (`ISS-007B`)** | `docs/stages/stage8r/R1_3_ISS007_RELEVANCE/` | **PASS** | Source, `34/34` tests (`tests/test_iss007b_relevance_applicability.py`), 5/5 pre-R1.3 snapshots matching `ISS007B_CHANGE_LEDGER.md`, and historical reports intact. |

---

## 3. Confirmed Findings Summary (`R13-F01`–`R13-F10` & `RV-F11`–`RV-F13`)

Full traceable register: `ISS007B_V_FINDINGS_REGISTER.csv`.

1. **`R13-F01` (Coverage-status discrepancy — Medium):** Live `Floods.pdf` in AuraDB has `jurisdiction=None` yielding `uncertain_applicability` (unlike `ISS007B_AGENT_CONTEXT_CONTRACT_NOTE.md` line 54, which reported `scope_mismatch`), and `"United States"` falsely matched substring `"state"` in `_is_broader_jurisdiction_text()`. Fixed `"united states"` exclusion in code and documented actual precedence without modifying historical R1.3 docs.
2. **`R13-F02` (Conflicting evidence with `success` status — High):** `REL-T32` returned `retrieval_status="success"` alongside `coverage_status="conflicting_evidence"` for R1.1 parity. Added `retrieval_execution_status` (`"completed" | "degraded" | "rejected_empty"`) and `conclusion_readiness` (`"ready_for_synthesis" | "qualified_for_synthesis" | "conflict_unresolved_do_not_conclude" | "insufficient_do_not_conclude"`), and surfaced conflict banners in `AskOraclePage.tsx`.
3. **`R13-F03` (Overlapping applicable & background IDs — High):** `REL-T16` placed `E-P1` simultaneously in `applicable_evidence_ids` and `background_evidence_ids`. Enforced mutual exclusivity (`applicable_*` ∩ `background_*` = `∅`), added `RequirementAssessment.background_evidence_ids` / `background_chunk_ids`, and added `evidence_role_map` plus `global_applicability_semantics`.
4. **`R13-F04` (Temporal applicability ambiguity — High):** `source["publication_date"]` (e.g., `2025-01-15`) overrode explicit financial years in chunk/evidence text (`2020`, `RV-T20`). Fixed extraction order to evaluate explicit text temporal tokens before falling back to `publication_date`.
5. **`R13-F05` (Cross-requirement consistency — Critical):** Unrelated sources matching entity/geography in Document A and an unrelated date `FY 2025-26` in Document C jointly yielded `adequate/success`. Added `joint_consistency_status` requiring same-chunk or explicit entity/document linkage across entity, geography, financial approval, and temporal requirements.
6. **`R13-F06` (Context truncation & quarantine — High):** `REL-T34` duplicated `C-FIN-BUDGET` across `applicable_chunk_ids` and `background_chunk_ids` when `EV-2` was omitted. Validated all IDs against clean retained items, excluded omitted/quarantined IDs from `applicable_evidence_ids`, and kept valid text-only chunks usable.
7. **`R13-F07` (Strong semantic similarity — Medium):** Topic-only high-vector distractors (`>= max(threshold + 0.12, 0.74)`) entered `applicable_chunk_ids` with `partial` even when mandatory specific dimensions failed. Excluded topic-only distractors from `applicable_chunk_ids`.
8. **`R13-F08` (Frontend semantic compatibility — High):** Frontend DTOs (`oracleApi.ts`) and `AskOraclePage.tsx` discarded `evidence_coverage`. Extended types and UI to render coverage status, conflict alert, missing requirements, conservative fallback (`RV-T06`), and `"Supporting"` vs `"Background Only"` pills. Static `tsc` (`exit 0`) and `oxlint` (`0 warnings, 0 errors`) passed; live browser UI execution was not performed.
9. **`R13-F09` (Confirmed rollback artifact defect — High):** Preserved `docs/stages/stage8r/R1_3_ISS007_RELEVANCE/rollback_r1_3.patch` untouched (`git apply --check` `rc=1` due to ` (pre-R1.3)` suffixes) and generated `rollback_r1_3_corrected.patch` and `rollback_r1_3_v.patch`, both verified in isolated copies.
10. **`R13-F10` (Evaluation limitations — Medium):** Added `32` offline adversarial/counterfactual/fault-detection tests (`RV-T01`..`RV-T54`), while keeping representative municipal corpus limitations explicit.
11. **`RV-F11` (Approval negation/hypothetical — Critical):** Expanded `_APPROVAL_NEGATION_PATTERN` (`cancelled`, `withdrawn`, `denied`, `rejected`, `revoked`) and added `_APPROVAL_HYPOTHETICAL_PATTERN` (`if approved`, `would be allocated`, `subject to clearance`).
12. **`RV-F12` (Monetary unit & category false conflicts — High):** Normalized Indian/international monetary magnitudes (`Rs 42 crore == INR 420 million`) and exempted clause-scoped distinct budget categories (`capital` vs `maintenance`).
13. **`RV-F13` (Multi-geography conjunction — High):** Evaluated every place in `geographic_scope` individually so missing any requested city (`"Kochi and Chennai"`) downgrades coverage to `partial` / `insufficient_evidence`.

---

## 4. Verification Results Summary (Latest Execution)

- **Targeted Combined Retrieval Suite (`6` files):** `207 passed in 4.49s` (`32` R1.3-V + `34` R1.3 + `20` R1.1 + `43` R1.2 + `72` R1.2-V + `6` `test_retrieval.py`).
- **Full Confirmed-Safe Offline Suite (`pytest -m "not integration"`):** `446 passed, 18 deselected in 114.33s` (`464` discovered).
- **Live Read-Only AuraDB `d6cee752` (`test_neo4j_connection.py`, `test_aura_retrieval_readonly.py`):** `5 passed in 61.87s`; `13` schema/repository tests withheld (`test_neo4j_schema.py` [2], `test_neo4j_repository.py` [11]).
- **Frontend Validation (`D:\Project_new\Project\frontend`):** `tsc.cmd -b --noEmit` exit `0`; `oxlint.cmd src/pages/AskOraclePage.tsx src/types/oracleApi.ts` exit `0` (`0 warnings and 0 errors`).

---

## 5. Readiness Verdict

- **R1.3-V Classification:** **`VERIFIED — HARDENED`**
- **Readiness for R1.4:** **READY** for R1.4 (strictly scoped next stage) once operator authorization is given. Do not proceed automatically.
- **Residual Scope Boundary:** Overall `ISS-007` remains **PARTIALLY RESOLVED** because AuraDB `d6cee752` still contains only `Floods.pdf` (`3` chunks, `32` nodes, `48` relationships) rather than the representative Kochi/Ernakulam municipal corpus (`ORACLE-Dataset`), and live Qwen inference / live browser E2E testing remain outside this offline verification scope.
