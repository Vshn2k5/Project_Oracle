# Project Oracle — Regression and Test Effectiveness Report (`R1.3-V`)

---

## 1. Non-Double-Counted Suite Execution Inventory (Latest Run)

| Command / Suite | Discovered | Executed | Passed | Failed | Skipped / Deselected | Withheld | Duration | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Targeted Combined Retrieval Suite** (`test_iss007b_v_independent_verification.py` [32] + `test_iss007b_relevance_applicability.py` [34] + `test_iss006_multi_evidence.py` [20] + `test_iss007a_scoring.py` [43] + `test_iss007a_v_independent_verification.py` [72] + `test_retrieval.py` [6]) | 207 | 207 | 207 | 0 | 0 | 0 | 4.49s | 0 |
| **Full Confirmed-Safe Offline Suite** (`pytest -m "not integration" -q`) *(includes all 207 retrieval tests above — NOT summed twice)* | 464 | 446 | 446 | 0 | 18 deselected | 13 of 18 integration | 114.33s | 0 |
| **Live Read-Only AuraDB `d6cee752`** (`tests/integration/test_neo4j_connection.py` [2] + `tests/integration/test_aura_retrieval_readonly.py` [3]) | 5 | 5 | 5 | 0 | 0 | 13 (`test_neo4j_schema.py` [2] + `test_neo4j_repository.py` [11]) | 61.87s | 0 |
| **Frontend TypeScript Check** (`frontend\node_modules\.bin\tsc.cmd -b --noEmit`) | — | 1 build check | 1 | 0 | 0 | — | <17s | 0 |
| **Frontend Lint Check** (`frontend\node_modules\.bin\oxlint.cmd src/pages/AskOraclePage.tsx src/types/oracleApi.ts`) | — | 2 files / 116 rules | 2 | 0 | 0 | — | 65ms | 0 |

*Note: All per-file pytest counts were verified directly via `pytest --collect-only -q` (`464` total across 26 files: 446 offline + 5 live read-only + 2 schema + 11 repository).*

---

## 2. Traceability Matrix (`RV-T01` through `RV-T54`)

All 54 required verification scenarios map directly to executable assertions in `tests/test_iss007b_v_independent_verification.py`:

| Group | Scenarios | Test Class / Methods | Observed Result |
|---|---|---|---|
| **1. Status & Contract** | `RV-T01`–`RV-T06` | `TestStatusAndContract` (`test_rv_t01_live_vs_synthetic_unsupported_classification`, `test_rv_t02_coverage_status_precedence_deterministic`, `test_rv_t03_conflict_keeps_success_with_conflict_readiness`, `test_rv_t04_empty_retrieval_never_applicable`, `test_rv_t05_degraded_retrieval_with_surviving_evidence`, `test_rv_t06_missing_evidence_coverage_conservative_handling`) | **PASS** (6/6 methods) |
| **2. Financial Applicability** | `RV-T07`–`RV-T16` | `TestFinancialApplicability` (`test_rv_t07_t08_t09_proposed_estimated_requested_not_approved`, `test_rv_t10_t11_t12_cancelled_denied_hypothetical_not_approved`, `test_rv_t13_t14_unrelated_project_and_multi_project_isolation`, `test_rv_t15_t16_distinct_categories_and_equivalent_monetary_units`) | **PASS** (4/4 methods) |
| **3. Temporal Consistency** | `RV-T17`–`RV-T23` | `TestTemporalConsistency` (`test_rv_t17_t18_t19_exact_earlier_later_years`, `test_rv_t20_publication_date_differs_from_effective_period`, `test_rv_t21_current_status_unestablished`, `test_rv_t22_t23_multiple_historical_and_revised_allocation`) | **PASS** (4/4 methods) |
| **4. Joint Consistency** | `RV-T24`–`RV-T30` | `TestJointEvidenceConsistency` (`test_rv_t24_unrelated_sources_cannot_combine`, `test_rv_t25_linked_cross_document_evidence_succeeds`, `test_rv_t26_same_named_projects_different_locations`, `test_rv_t27_t28_multiple_geographies_and_comparison_projects`, `test_rv_t29_t30_uncertain_polarity_and_partial_multipart`) | **PASS** (5/5 methods) |
| **5. Evidence Integrity** | `RV-T31`–`RV-T38` | `TestEvidenceIntegrity` (`test_rv_t31_t32_disjoint_applicable_background_and_role_map`, `test_rv_t33_t34_omitted_excluded_valid_text_only_usable`, `test_rv_t35_t36_t37_quarantined_and_dangling_rejected_missing_provenance`, `test_rv_t38_deterministic_order_permutations`) | **PASS** (4/4 methods) |
| **6. Semantic & Policy** | `RV-T39`–`RV-T44` | `TestSemanticAndPolicy` (`test_rv_t39_t40_high_similarity_distractor_vs_synonym_match`, `test_rv_t41_negated_financial_relationship`, `test_rv_t42_t43_t44_national_guidance_policy_obligation_empty`) | **PASS** (5/5 methods) |
| **7. API, Frontend & Engineering** | `RV-T45`–`RV-T54` | `TestIntegrationAndEngineering` (`test_rv_t45_t46_t47_api_and_frontend_compatibility`, `test_rv_t48_t49_t50_prior_stage_preservation`, `test_rv_t51_t52_t53_t54_historical_artifacts_and_db_separation`) | **PASS** (3/3 methods) |
| **Phase E Fault Detection** | 9 defective modes | `TestPhaseEFaultDetection.test_fault_detection_all_nine_defective_doubles_caught` | **PASS** (1/1 method) |

*Total new pytest items in `tests/test_iss007b_v_independent_verification.py`: **32/32 PASSED**.*

---

## 3. Phase E Independent Test-Effectiveness Results

No mutation-testing packages were installed and the operational source tree was never corrupted. Instead, `TestPhaseEFaultDetection` executes shared contract assertions (`_run_shared_contracts`) first against the real `assess_evidence_coverage` function (passing) and then against isolated test-double overrides simulating:

1. Unconditional `success` when any chunk/evidence exists (including FEMA US distractor) -> **CAUGHT** (`AssertionError`)
2. Approval inferred from `"Draft proposal"` funding -> **CAUGHT** (`AssertionError`)
3. Unlinked cross-document synthesis (`FY 2020-21` + `FY 2025-26`) -> **CAUGHT** (`AssertionError`)
4. Historical funding (`2020`) treated as `2025` -> **CAUGHT** (`AssertionError`)
5. Quarantined evidence (`EV-Q`) leaked into `applicable_evidence_ids` -> **CAUGHT** (`AssertionError`)
6. Missing requirements suppressed (`missing_requirements=()`) -> **CAUGHT** (`AssertionError`)
7. Conflicting evidence reported as resolved (`ready_for_synthesis`) -> **CAUGHT** (`AssertionError`)
8. Dangling ID (`EV-DANGLING`) leaked into `applicable_evidence_ids` -> **CAUGHT** (`AssertionError`)
9. Misleading `ready_for_synthesis` emitted on `insufficient_evidence` -> **CAUGHT** (`AssertionError`)

**Known Test-Effectiveness Boundary:** Frontend JSX rendering in `AskOraclePage.tsx` was verified via `tsc.cmd`, `oxlint.cmd`, and source contract assertions; headless Chromium / Playwright runtime UI interaction tests were not run.
