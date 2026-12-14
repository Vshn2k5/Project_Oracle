# Project Oracle — R1.2 Regression & Verification Test Report (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** R1.2 | **Date:** `2026-12-10`

---

## 1. Execution Summary Across All Suites

| Suite / Check | Exact Command | Discovered | Selected | Executed | Passed | Failed | Skipped | Deselected / Withheld | Duration |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **Targeted R1.2 + Updated Retrieval** | `.\.venv\Scripts\python.exe -m pytest tests\test_iss007a_scoring.py tests\test_retrieval.py -v` | 49 | 49 | 49 | **49** | 0 | 0 | 0 | `3.99 s` |
| **Targeted R1.1 + Stage 8 + Settings + Models** | `.\.venv\Scripts\python.exe -m pytest tests\test_iss006_multi_evidence.py tests\test_stage8_retrieval_and_api.py tests\test_stage8_1_backend_and_launcher.py tests\test_settings.py tests\test_models.py -v` | 61 | 61 | 61 | **61** | 0 | 0 | 0 | `51.93 s` |
| **Full Safe Project Offline Suite** *(includes targeted suites above once)* | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -v` | 326 | 308 | 308 | **308** | 0 | 0 | 18 deselected | `83.26 s` |
| **Live Confirmed Read-Only AuraDB `d6cee752`** | `.\.venv\Scripts\python.exe -m pytest tests\integration\test_neo4j_connection.py tests\integration\test_aura_retrieval_readonly.py -v` | 5 | 5 | 5 | **5** | 0 | 0 | 13 withheld (`2` schema + `11` mutating repo) | `37.74 s` |
| **Frontend TypeScript Check** | `Set-Location D:\Project_new\Project\frontend; .\node_modules\.bin\tsc.cmd -b --noEmit` | — | — | 1 | **1** (`exit 0`) | 0 | 0 | — | ~21 s |

*(Note: Targeted offline tests are reported cleanly in their own rows above and counted once in the `308` full offline suite total — not double-counted.)*

---

## 2. Modified Historical Test Expectations (`tests/test_retrieval.py`)

| Test Method | Original Expectation | Why Original Encoded Defective Behavior | New Mathematically Derived Expectation |
|---|---|---|---|
| `TestFusionEngine.test_min_max_normalization_fallback_zero_variance` | Asserted `results[0]["normalized_score"] == 1.0` and `results[1]["normalized_score"] == 1.0` for `[0.8, 0.8]` | Directly encoded the `max_score == min_score -> 1.0` fallback that inflated weak ties/singletons to `1.0`. | Asserts `results[0]["normalized_score"] == pytest.approx(0.8)` and `results[1]["normalized_score"] == pytest.approx(0.8)` via bounded vector identity `clamp(0.8, 0, 1) = 0.8`. |
| `TestFusionEngine.test_fuse_deduplication_and_weighting` | Asserted `C1` had `vector_norm=1.0`, `graph_norm=1.0`, `keyword_norm=0.0` (collapsed against `C2=0.9`), `final=0.8`; `C2` had `keyword_norm=1.0`, `final=0.2` | Relied simultaneously on zero-variance `1.0` fallback for singletons (`C1` vector/graph) AND relative collapse of `0.5 -> 0.0` in keyword channel. | Asserts exact derived transforms: `C1` (`v=0.8`, `k=0.5/1.5`, `g=1.0/2.0`, `final=0.8*0.5 + (0.5/1.5)*0.2 + 0.5*0.3 ≈ 0.616667`); `C2` (`k=0.9/1.9`, `final=(0.9/1.9)*0.2 ≈ 0.094737`); ranking `C1 > C2`. |

`TestFusionEngine.test_min_max_normalization_standard` (`[0.5, 1.0, 0.0]`) passed unchanged (`0.5, 1.0, 0.0`).

---

## 3. Scenario Coverage Matrix (`FUSE-T01` through `FUSE-T40`)

All 40 mandatory scenarios execute cleanly in `tests/test_iss007a_scoring.py` (43 pytest cases including `FUSE-T08` parameterized inputs):

| Scenario IDs | Test Method(s) in `tests/test_iss007a_scoring.py` | Fixture Source | Result | Key Observed Verification |
|---|---|---|---|---|
| `FUSE-T01` | `test_fuse_t01_empty_result_lists` | In-memory synthetic | **PASS** | Returns `[]`, `last_invalid_score_count == 0`, handles `top_k=0` |
| `FUSE-T02` | `test_fuse_t02_weak_singleton_vector_score` | In-memory synthetic | **PASS** | `0.01 -> norm=0.01, final=0.005 < 0.05` |
| `FUSE-T03` | `test_fuse_t03_strong_singleton_vector_score` | In-memory synthetic | **PASS** | `0.95 -> norm=0.95, final=0.475` (`> 50x` weak singleton) |
| `FUSE-T04` | `test_fuse_t04_weak_homogeneous_vector_scores` | In-memory synthetic | **PASS** | `[0.15, 0.15] -> norm=0.15, final=0.075` |
| `FUSE-T05` | `test_fuse_t05_strong_homogeneous_vector_scores` | In-memory synthetic | **PASS** | `[0.90, 0.90] -> norm=0.90, final=0.45` |
| `FUSE-T06` | `test_fuse_t06_heterogeneous_valid_vector_scores` | In-memory synthetic | **PASS** | `[0.20, 0.65, 0.92]` preserve magnitudes `[0.10, 0.325, 0.46]` |
| `FUSE-T07` | `test_fuse_t07_valid_numerical_boundaries` | In-memory synthetic | **PASS** | `0.0, 1.0, 1.0+1e-8, 100.0, 10.0` clamped/saturated cleanly |
| `FUSE-T08` (14 cases) | `test_fuse_t08_invalid_numerical_values_never_inflate` | Parameterized invalid inputs | **PASS** | `None, str, bool, NaN, ±inf, -0.5, 1.5, -1.0` rejected, `count==1` |
| `FUSE-T09` | `test_fuse_t09_unbounded_keyword_and_graph_monotonicity` | Unbounded channel inputs | **PASS** | Strict monotonic order `< 1.0` without clipping `>1.0` |
| `FUSE-T10`..`T12` | `test_fuse_t10_t11_t12_single_channel_retrieval` | Single-channel dicts | **PASS** | Vector-only, keyword-only (`2.0`), graph-only (`1.5`) accurate |
| `FUSE-T13` | `test_fuse_t13_multichannel_candidate_distinct_contributions` | Overlap dict | **PASS** | All 3 raw/norm scores + sources (`graph,keyword,vector`) retained |
| `FUSE-T14` | `test_fuse_t14_duplicate_candidate_within_one_channel` | Duplicate dicts `[0.4,0.9]` & `[0.9,0.4]` | **PASS** | Both orders produce `0.90 -> 0.45` and merged `("ENT-A","ENT-B")` |
| `FUSE-T15` | `test_fuse_t15_disjoint_candidate_sets` | Disjoint multi-channel | **PASS** | Distinct candidates ordered correctly across channels |
| `FUSE-T16`..`T18` | `test_fuse_t16_t17_t18_empty_degraded_and_all_empty_channels` | `_ControlledConn` pipeline | **PASS** | Empty channel non-inflated; failed vector keeps keyword; all empty returns `no_relevant_context` |
| `FUSE-T19` | `test_fuse_t19_zero_weight_channel_supported` | Weights `(0.5, 0.0, 0.5)` | **PASS** | Zero-weighted keyword preserves raw score with `0.0` contribution |
| `FUSE-T20` | `test_fuse_t20_invalid_weighting_configuration` | `ResultFusionEngine` + `Settings` | **PASS** | Rejects negative, `bool`, `NaN`, all-zero weights |
| `FUSE-T21`..`T22` | `test_fuse_t21_deterministic_tie_breaking`, `test_fuse_t22_...` | Equal scores + 36 permutations | **PASS** | Stable `chunk_id` tie-break across all permutations |
| `FUSE-T23` | `test_fuse_t23_candidate_set_independence` | Solo vs competitor set | **PASS** | `C1` norm & fused scores completely invariant |
| `FUSE-T24` | `test_fuse_t24_monotonicity_under_score_improvement` | Stepwise raw increase | **PASS** | Strict monotonic `final_score` increase |
| `FUSE-T25`..`T26` | `test_fuse_t25_t26_no_singleton_fallback_or_duplicate_inflation` | Weak singleton + 3x dup | **PASS** | Zero `1.0` fallback; zero duplicate addition |
| `FUSE-T27` | `test_fuse_t27_raw_scores_preserved_and_inputs_not_mutated` | Dict copy check | **PASS** | Caller dict unmutated; raw preserved |
| `FUSE-T28`..`T32` | `test_fuse_t28_t29_t30_t31_t32_...` | `RetrievalPipeline`, `TestClient`, TS DTO, R1.1 multi-ev | **PASS** | R1.1 `EV-1,EV-2` preserved; API `scoring_metadata` present; TS keys present; invalid score warning propagated |
| `FUSE-T33`..`T34` | `test_fuse_t33_t34_graph_supported_and_lexical_semantic_retrieval` | `_ControlledConn` 3-channel | **PASS** | Combined 3-channel score exact (`1.65` graph raw -> `0.6226` norm) |
| `FUSE-T35` | `test_fuse_t35_historical_unsupported_query_diagnostic` | Isolated Floods distractor (`0.635`) | **PASS** | Preserves `0.3175` instead of `0.5`; contextual rejection left cleanly to R1.3 |
| `FUSE-T36` | `test_fuse_t36_vector_threshold_boundaries` | `VectorRetriever` (`0.62`) | **PASS** | `0.6199` dropped, `0.6200/0.6201` kept, `NaN` rejected |
| `FUSE-T37` | `test_fuse_t37_keyword_threshold_boundaries` | `KeywordRetriever` (`0.60`) | **PASS** | `0.5999` dropped, `0.6000/0.6001` kept, `inf` rejected |
| `FUSE-T38` | `test_fuse_t38_independent_numerical_reference_calculation` | Pure-Python ref math | **PASS** | `abs(actual - ref_final) < 1e-12` on every candidate |
| `FUSE-T39` | `test_fuse_t39_updated_historical_assertions_retain_exact_verification` | `tests/test_retrieval.py` | **PASS** | Verified updated historical tests assert real derived math |
| `FUSE-T40` | `test_fuse_t40_public_score_interpretation_and_contract_versioning` | `describe_scoring_contract()` | **PASS** | Contract version `r1.2_bounded_channel_fusion_v1`, `is_calibrated_probability=False` |

---

## 4. Withheld & Unexecuted Checks (Explicit Safety Classification)

- **Withheld Schema Integration Tests (`tests/integration/test_neo4j_schema.py`, 2 tests):** Withheld because `apply_schema()` executes `CREATE CONSTRAINT / INDEX IF NOT EXISTS` statements, which is restricted under Phase M.
- **Withheld Mutating Repository Tests (`tests/integration/test_neo4j_repository.py`, 11 tests):** Withheld to protect live AuraDB `d6cee752` (`32` nodes, `48` relationships).
- **`ORACLE-Dataset` Suite:** Not modified; no shared ingestion/dataset contract changed by R1.2.
