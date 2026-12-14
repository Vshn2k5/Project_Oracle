# Project Oracle — R1.2-V Regression, Adversarial Verification & Test Effectiveness Report (`ISS-007A`)

> **Stage:** `R1.2-V` | **Date:** `2026-12-10` | **Test File Added:** `tests/test_iss007a_v_independent_verification.py`

---

## 1. Execution Summary Across All Suites

| Suite / Check | Exact Command | Discovered | Selected | Executed | Passed | Failed | Skipped | Deselected / Withheld | Duration |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **R1.2-V Independent Verification Suite** (`VFY-T01`..`T56`) | `.\.venv\Scripts\python.exe -m pytest tests\test_iss007a_v_independent_verification.py -v` | 72 | 72 | 72 | **72** | 0 | 0 | 0 | `4.73 s` |
| **Targeted R1.2 + Historical Retrieval Suite** | `.\.venv\Scripts\python.exe -m pytest tests\test_iss007a_scoring.py tests\test_retrieval.py -v` | 49 | 49 | 49 | **49** | 0 | 0 | 0 | `3.34 s` |
| **Targeted R1.1 Multi-Evidence Suite** | `.\.venv\Scripts\python.exe -m pytest tests\test_iss006_multi_evidence.py -v` | 20 | 20 | 20 | **20** | 0 | 0 | 0 | `3.26 s` |
| **Related Stage 8 + Settings + Models + R1.3 Suite** | `.\.venv\Scripts\python.exe -m pytest tests\test_settings.py tests\test_models.py tests\test_stage8_retrieval_and_api.py tests\test_stage8_1_backend_and_launcher.py tests\test_iss007b_relevance_applicability.py -v` | 75 | 75 | 75 | **75** | 0 | 0 | 0 | `55.88 s` |
| **Full Confirmed-Safe Offline Suite** *(includes targeted suites above once)* | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -v` | 432 | 414 | 414 | **414** | 0 | 0 | 18 deselected | `118.97 s` |
| **Confirmed Read-Only Live AuraDB `d6cee752`** | `.\.venv\Scripts\python.exe -m pytest tests\integration\test_neo4j_connection.py tests\integration\test_aura_retrieval_readonly.py -v` | 5 | 5 | 5 | **5** | 0 | 0 | 13 withheld (`2` schema + `11` repo write/CRUD) | `111.84 s` |
| **Frontend TypeScript Check** | `Set-Location D:\Project_new\Project\frontend; .\node_modules\.bin\tsc.cmd -b --noEmit` | — | — | 1 | **1** (`exit 0`) | 0 | 0 | — | `~11 s` |

*(Note: Targeted runs are reported separately above and counted once inside the `414` full offline suite total — never double-counted. `ORACLE-Dataset` suite was not triggered because zero dataset contracts changed.)*

---

## 2. Traceable Independent Verification Scenario Register (`VFY-T01` through `VFY-T56`)

| Scenario ID | Verification Method | Test Reference | Key Input | Independent Expected Behavior | Actual Observed Behavior | Exec Mode | Result | Limitations |
|---|---|---|---|---|---|---|---|---|
| `VFY-T01` | Pure-Python ref math | `test_vfy_t01_t02_weak_and_strong_singleton_reference` | Vector singleton `0.01` | `norm=0.01`, `final=0.005` | Exact match (`abs_diff < 1e-12`) | Offline | **PASS** | Synthetic vector score |
| `VFY-T02` | Pure-Python ref math | `test_vfy_t01_t02_weak_and_strong_singleton_reference` | Vector singleton `0.95` | `norm=0.95`, `final=0.475` | Exact match (`abs_diff < 1e-12`) | Offline | **PASS** | Synthetic vector score |
| `VFY-T03` | Pure-Python ref math | `test_vfy_t03_homogeneous_weak_and_strong_scores` | Pairs `[0.15,0.15]`, `[0.90,0.90]` | `0.075` and `0.45` | Exact match (`abs_diff < 1e-12`) | Offline | **PASS** | Synthetic vectors |
| `VFY-T04` | Pure-Python ref math | `test_vfy_t04_multichannel_and_single_channel_reference` | `(0.8,2.0,1.5)`, `k=2.0`, `g=1.5` | `0.713333333333`, `0.133333333333`, `0.18` | Exact match (`abs_diff < 1e-12`) | Offline | **PASS** | Uncalibrated blend |
| `VFY-T05` | Candidate independence | `test_vfy_t05_candidate_set_independence` | `T` alone vs with extremes | Identical normalized & final scores | Exact equality | Offline | **PASS** | None |
| `VFY-T06` | Monotonic grid | `test_vfy_t06_monotonicity_across_valid_scores` | Increasing vec/kw/graph grids | Strict monotonic increase | Strict `<` preserved | Offline | **PASS** | Float64 saturates `>=1e16` |
| `VFY-T07` | Domain bounds check | `test_vfy_t07_finite_bounded_transformed_outputs` | High valid values `[1.0,1000,1000]` | Finite outputs in `[0.0, 1.0]` | Finite and `<= 1.0` | Offline | **PASS** | None |
| `VFY-T08` | AST call-site audit | `test_vfy_t08_active_production_path_excludes_legacy_minmax` | Full AST walk of `src/` | Zero calls to `_normalize_scores` in `src/`; compat `[0.12,0.12]->0.12` | `0` production call sites | Static + Offline | **PASS** | None |
| `VFY-T09` | Boundary test | `test_vfy_t09_valid_vector_boundaries` | `0.0, 1e-12, 1.0` | Accepted cleanly, `invalid=0` | `0.0, 1e-12, 1.0` | Offline | **PASS** | None |
| `VFY-T10` | Retriever + fusion probe | `test_vfy_t10_out_of_domain_vector_rejected_before_clamping_everywhere` | `-1.1e-6, -1e-5, -0.5, 1.0+1.1e-6, 1.0+1e-5, 100.0` | Rejected BEFORE clamping in `VectorRetriever` & `ResultFusionEngine` | Empty results, `invalid_count=1` *(hardened)* | Offline | **PASS** | None |
| `VFY-T11` | Tolerance test | `test_vfy_t11_floating_point_epsilon_jitter_clamped_within_1e_6` | `-1e-6`, `1.0 + 1e-6`, `1.0 + 5e-7` | Clamped to `0.0` / `1.0`, `invalid=0` | Clamped cleanly | Offline | **PASS** | Assumes jitter `<=1e-6` |
| `VFY-T12`..`T15` | Type/non-finite suite | `test_vfy_t12_t13_t14_t15_invalid_types_and_non_finite_rejected` | `NaN, ±inf, None, bool, "0.8", "bad", [], {}` across all 3 channels | Rejected without inflating (`invalid=1`) | Empty result & `invalid=1` | Offline | **PASS** | None |
| `VFY-T16`..`T17` | Extreme finite sweep | `test_vfy_t16_t17_extreme_finite_keyword_and_graph_scores` | `1e-12 .. sys.float_info.max` | Finite output `<= 1.0`; `< 1.0` up to `1e15` | Finite; float64 rounds to `1.0` at `>=1e100` | Offline | **PASS** | IEEE 754 float64 limit |
| `VFY-T18` | Schema serialization | `test_vfy_t18_non_finite_serialization_prevented` | `NaN, ±inf` in `RetrievedChunkDTO` | Raises `ValidationError`; valid DTO passes `json.dumps(..., allow_nan=False)` | `ValidationError` raised *(hardened)* | Offline | **PASS** | None |
| `VFY-T19`..`T21` | Weight configs | `test_vfy_t19_t20_t21_valid_and_zero_weight_configs` | `(0.5,0.2,0.3)`, `(1/3,1/3,1/3)`, `(1,0,0)`, `(0.5,0,0.5)` | Accepted with fixed non-redistributed weights | Exact match | Offline | **PASS** | None |
| `VFY-T22`..`T23` | Invalid weights | `test_vfy_t22_t23_invalid_and_non_finite_weights_rejected` | `(0,0,0), (-0.1,.6,.5), NaN, inf, bool, str` | Raises `ValueError` / `ConfigurationError` | All rejected | Offline | **PASS** | None |
| `VFY-T24` | Weight-sum boundaries | `test_vfy_t24_weight_sum_boundaries` | `(0.2,0.2,0.2)`, `(0.5,0.5,0.5)`, `(0.8,0.8,0.8)`, `1±1e-5` vs `1+5e-7` | Outside `1.0±1e-6` rejected *(hardened)*; `1+5e-7` accepted | All invalid sums rejected; `1+5e-7` passes | Offline | **PASS** | Requires weights summing to `1.0` |
| `VFY-T25`..`T26` | Duplicate dedup | `test_vfy_t25_t26_within_channel_duplicates_unequal_and_equal` | `[0.65, 0.90]`, `[0.90, 0.65]`, `[0.8, 0.8]` | Order-invariant max, merged entity_ids | Identical `RetrievedChunk`, `0.90 -> 0.45` | Offline | **PASS** | None |
| `VFY-T27`..`T29` | Conflict quarantine (`G3,G4,G5`) | `test_vfy_t27..`, `test_vfy_t28..`, `test_vfy_t29..` | Same `chunk_id`, differing `text`/`doc_id`/`page`/`source_path` | Conflicting `chunk_id` quarantined; `last_metadata_conflict_count=1`; no hybrid provenance | Quarantined order-invariantly *(hardened)* | Offline | **PASS** | Quarantine drops whole conflicting ID |
| `VFY-T30` | Text collision check | `test_vfy_t30_distinct_identities_with_identical_text_not_merged` | Distinct `C-DOC1`, `C-DOC2` identical text | Retained as 2 distinct chunks | Both preserved | Offline | **PASS** | None |
| `VFY-T31` | Malformed identity (`G7`) | `test_vfy_t31_missing_or_malformed_chunk_id_rejected` | `None, "", "   ", "\t\n", 123, True, ["C1"], {"id":"C1"}` | Rejected, `invalid_count=1` | Rejected all 8 *(hardened)* | Offline | **PASS** | None |
| `VFY-T32` | Non-mutation | `test_vfy_t32_caller_inputs_not_mutated_across_repeated_calls` | Deep-copied lists with nested `entity_ids` | Exact equality before/after; idempotent repeats | Unmutated & identical | Offline | **PASS** | None |
| `VFY-T33` | Tie-break order | `test_vfy_t33_exact_tie_breaker_hierarchy` | Tied final scores across channels & lex IDs | `(-final, -vec_raw, -graph_raw, -kw_raw, chunk_id)` | Exact rank order | Offline | **PASS** | None |
| `VFY-T34` | Permutation invariance | `test_vfy_t34_exhaustive_and_seeded_random_permutations` | 50 `Random(42)` shuffles across 3 channels | Byte-identical `RetrievedChunk` output list | `50 / 50` exact match | Offline | **PASS** | Seeded sample (not all `15!`) |
| `VFY-T35` | `top_k` slice | `test_vfy_t35_stable_top_k_boundary` | 8 candidates, `top_k=3` vs `8` | `top3 == full[:3]` | Exact prefix match | Offline | **PASS** | None |
| `VFY-T36`..`T37` | `nextafter` threshold bounds | `test_vfy_t36..`, `test_vfy_t37..` | `nextafter(0.62, 0/1)`, `nextafter(0.60, 0/1)`, `100.0`, `-0.5` | Strict `< threshold` filter on raw scores + out-of-domain rejected | Exact pass/fail & `filtered=2, invalid=1` | Offline | **PASS** | Uncalibrated fixed threshold |
| `VFY-T38`..`T39` | Valid singleton & dup cap | `test_vfy_t38_t39_valid_singleton_and_no_duplicate_inflation` | `S1=0.77` vs `3x [0.77]` | Single hit kept at `0.385`; 3x equal | Exact equality | Offline | **PASS** | None |
| `VFY-T40`..`T42` | Missing/failed channels | `test_vfy_t40_t41_t42_missing_empty_and_unavailable_channels` | Failed keyword, empty all-OK | No weight redistribution; distinct status vs empty | Exact statuses & warnings | Offline | **PASS** | Mocked DB errors |
| `VFY-T43` | Warning propagation | `test_vfy_t43_warning_propagation_for_retriever_invalid_scores_and_conflicts` | `VectorRetriever` `100.0` + cross-channel conflict | Both `invalid_scores_filtered` and `conflicting_chunk_ids` surfaced in `warnings` & `scoring_metadata`, no secrets | Propagated cleanly *(hardened)* | Offline | **PASS** | None |
| `VFY-T44`..`T45` | API JSON contract | `test_vfy_t44_t45_t47_api_serialization_and_r11_multi_evidence_preserved` | FastAPI `TestClient` `/retrieval/search` | HTTP 200, `scoring_metadata`, `score_calibration`, valid JSON | Strict JSON passes | Offline API | **PASS** | Uses `_IsolatedReadConn` |
| `VFY-T46` | Frontend semantic label | `test_vfy_t46_frontend_semantic_score_labels` | `AskOraclePage.tsx` inspection | No `"calibrated relevance thresholds"`; `(heuristic)` rank_signal present | `"configured relevance thresholds"` *(hardened)* | Static + `tsc` | **PASS** | Runtime Playwright UI not executed in R1.2-V |
| `VFY-T47` | R1.1 preservation | `test_vfy_t44_t45_t47_api_serialization_and_r11_multi_evidence_preserved` | Multi-evidence claim `[EV-1, EV-2]` | Both preserved in `evidence` & `context_metadata` | Preserved (`retained=2`) | Offline API | **PASS** | Live AuraDB remains single-evidence |
| `VFY-T48` | Fault detection: singleton | `test_vfy_t48_detects_restored_singleton_fallback` | `_DefectiveSingletonFusion` (`->1.0`) | Shared verifier passes prod & raises `AssertionError` on double | Caught cleanly | Offline double | **PASS** | Synthetic test double |
| `VFY-T49` | Fault detection: `100.0`/`NaN` | `test_vfy_t49_detects_invalid_score_acceptance` | `_DefectiveValidatorFusion` | Shared verifier raises `AssertionError` on double | Caught cleanly | Offline double | **PASS** | Synthetic test double |
| `VFY-T50` | Fault detection: dup sum | `test_vfy_t50_detects_duplicate_credit_inflation` | `_defective_sum_fuse` | Shared verifier raises `AssertionError` on double | Caught cleanly | Offline double | **PASS** | Synthetic test double |
| `VFY-T51` | Fault detection: metadata | `test_vfy_t51_detects_order_dependent_metadata_selection` | `_DefectiveFirstWinsFusion` | Shared verifier raises `AssertionError` on double | Caught cleanly | Offline double | **PASS** | Synthetic test double |
| `VFY-T52` | Fault detection: threshold | `test_vfy_t52_detects_wrong_threshold_stage_application` | `_DefectiveWeightedThresholdRetriever` | Shared verifier raises `AssertionError` on double | Caught cleanly | Offline double | **PASS** | Synthetic double |
| `VFY-T53` | Rollback verification | `test_vfy_t53_rollback_patch_exists` + isolated `git apply` check | `rollback_r1_2.patch` & `rollback_r1_2_v.patch` | Check applicability honestly in temp copy | `rollback_r1_2_v.patch`: `8/8` byte-exact; historical `rollback_r1_2.patch` has CRLF/header & R1.3 hunk drift (`VFY-F07`) | Isolated Git | **PASS** *(R1.2-V)* | Historical patch fails raw `git apply` (`VFY-F07`) |
| `VFY-T54` | Artifact preservation | `test_vfy_t54_historical_reports_preserved` | Audit, R1.1, R1.2, R1.3 blocker paths | Present & unmodified | Exact paths/hashes intact | Static | **PASS** | None |
| `VFY-T55` | Dependency invariance | `test_vfy_t55_dependency_files_unmodified_vs_head` | Package versions, `requirements.txt`, `pyproject.toml` | Zero package changes vs pre-R1.2-V | Exact SHA-256 match | Static | **PASS** | None |
| `VFY-T56` | Live DB safety | `test_vfy_t56_write_and_schema_tests_isolated_from_readonly_suite` + `LIVE_RO_EXIT=0` | `5` live RO tests; `13` withheld | `read_session()` only; `32` nodes/`48` rels unchanged | `5/5` passed; counts unchanged | Live RO | **PASS** | Mutating DB paths withheld by policy |

---

## 3. Historical & Withheld Suite Reconciliation

- **`docs/stages/stage8r/R1_2_ISS007_SCORING/ISS007A_REGRESSION_TEST_REPORT.md` Reconciliation:** Reported `49/49` targeted (`test_iss007a_scoring.py` + `test_retrieval.py`) and `308/308` offline (`2026-12-10` pre-R1.3). Subsequent completion of R1.3 added `34` offline tests (`342` pre-R1.2-V), and R1.2-V added `72` verification tests, bringing the verified full offline suite to **`414` passing tests**.
- **Explicitly Withheld Tests (`13` live mutation/schema integration tests):**
  - `tests/integration/test_neo4j_schema.py` (`2` tests calling `apply_schema()`).
  - `tests/integration/test_neo4j_repository.py` (`11` CRUD/upsert tests).
