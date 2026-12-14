# Project Oracle — R1.2-V Final Regression Report

---

## 1. Non-Double-Counted Test Execution Summary

| Suite / Command | Discovered | Executed | Passed | Failed | Deselected / Withheld | Duration | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|
| **R1.2-V Final Hardening Suite** (`pytest tests\test_iss007a_v_final_hardening.py -v`) | 44 | 44 | 44 | 0 | 0 | 3.14s | 0 |
| **Combined Retrieval Regression Suite** (`test_iss007a_v_final_hardening.py` [44] + `test_iss007a_v_independent_verification.py` [72] + `test_iss007a_scoring.py` [43] + `test_iss006_multi_evidence.py` [20] + `test_iss007b_relevance_applicability.py` [34] + `test_iss007b_v_independent_verification.py` [32] + `test_retrieval.py` [6] + `test_stage8_retrieval_and_api.py` [10]) | 261 | 261 | 261 | 0 | 0 | 4.33s | 0 |
| **Full Confirmed-Safe Offline Suite** (`pytest -m "not integration" -q`) *(includes the 261 retrieval tests above — not summed twice)* | 508 | 490 | 490 | 0 | 18 deselected (13 schema/mutating withheld) | 101.68s | 0 |
| **Frontend TypeScript Check** (`frontend\node_modules\.bin\tsc.cmd -b --noEmit`) | — | 1 build check | 1 | 0 | 0 | 23s | 0 |

---

## 2. Section 6 Mandatory 20-Scenario Traceability Matrix

Every scenario is implemented in [`tests/test_iss007a_v_final_hardening.py`](file:///d:/Project_new/Project/tests/test_iss007a_v_final_hardening.py):

| Scenario # | Requirement | Test Method(s) |
|---|---|---|
| 1 | Whitespace-equivalent duplicate text in both orders | `test_01_whitespace_variant_text_quarantined_both_orders_and_single_verbatim` |
| 2 | Equivalent optional metadata in both orders | `test_02_equivalent_optional_metadata_canonicalized_both_orders` |
| 3 | Incompatible original text for same `chunk_id` | `test_03_incompatible_original_text_quarantined_both_orders` |
| 4 | Cross-channel provenance inconsistency | `test_04_cross_channel_provenance_inconsistency_in_pipeline` |
| 5 | Valid sparse optional metadata merging | `test_05_sparse_optional_metadata_merging_both_orders` |
| 6 | Valid integer page reference | `test_06_valid_integer_page_references` (`1, 4, 10, 250`) |
| 7 | Fractional page reference (`1.9`, etc.) | `test_07_fractional_or_float_page_reference_quarantined` (`1.9, 1.5, 0.5, 1.0, 2.0`) |
| 8 | Positive infinite page reference (`float("inf")`) | `test_08_09_10_non_finite_float_page_references_quarantined_no_overflow[pos_inf]` |
| 9 | Negative infinite page reference (`float("-inf")`) | `test_08_09_10_non_finite_float_page_references_quarantined_no_overflow[neg_inf]` |
| 10 | `NaN` page reference (`float("nan")`) | `test_08_09_10_non_finite_float_page_references_quarantined_no_overflow[nan]` |
| 11 | Boolean / non-positive page reference | `test_11_boolean_and_non_positive_int_page_quarantined` (`True, False, 0, -1, -5`) |
| 12 | Missing page reference contract preserved | `test_12_missing_page_reference_contract_preserved` (`None`, omitted, sparse merge, `0` sentinel) |
| 13 | Numeric-string page reference contract | `test_13_numeric_and_text_string_page_quarantined` (`"3", " 3 ", "1.9", "abc", "", "inf"`) |
| 14 | Malformed provenance field types | `test_14_malformed_provenance_field_types_quarantined` (10 malformed field parameterizations) |
| 15 | Deterministic output under candidate permutations | `test_15_deterministic_permutations_across_mixed_pool` (all 120 `permutations(pool)`) |
| 16 | Exact source quotation & evidence-span preservation | `test_16_exact_source_quotation_and_span_offset_preservation` |
| 17 | No fabricated evidence or source identity | `test_17_no_fabricated_evidence_or_source_identity` |
| 18 | API serialization & diagnostic propagation | `test_18_19_api_serialization_diagnostics_and_singleton_multichannel_preservation` |
| 19 | Preservation of singleton & multi-channel retrieval | `test_18_19_api_serialization_diagnostics_and_singleton_multichannel_preservation` + `test_iss007a_scoring.py` |
| 20 | Preservation of R1.3 behavior & cross-stage isolation | `test_20_section7_quarantined_chunk_cannot_leak_into_r13_secondary_context` |
