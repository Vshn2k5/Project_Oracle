# ISS-006 — Regression Test Report

> **Execution Date:** `2026-12-09` | **Python:** `3.13.14` (`D:\Project_new\Project\.venv\Scripts\python.exe`) | **Live DB:** AuraDB `d6cee752` (Read-Only Only)

---

## 1. Execution Summary Across Suites

| Suite / Scope | Command | Discovered | Executed | Passed | Failed | Skipped | Deselected / Withheld | Duration |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **ISS-006 Targeted Suite (`EVID-T01`..`T20`)** | `.venv\Scripts\python.exe -m pytest tests/test_iss006_multi_evidence.py -v --tb=short` | 20 | 20 | **20** | 0 | 0 | 0 | `3.08 s` |
| **Project Full Safe Offline Suite** | `.venv\Scripts\python.exe -m pytest -m "not integration" -q --tb=short` | 283* | 265 | **265** | 0 | 0 | `18` integration deselected (`11` mutating DB) | `118.05 s` |
| **Live Read-Only AuraDB Integration** | `.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_neo4j_schema.py tests/integration/test_aura_retrieval_readonly.py -v --tb=short` | 7 | 7 | **7** | 0 | 0 | `11` (`test_neo4j_repository.py` withheld) | `64.12 s` |
| **ORACLE-Dataset Test Suite** | `D:\Project_new\ORACLE-Dataset\.venv\Scripts\python.exe -m pytest D:\Project_new\ORACLE-Dataset\tests -v --tb=short` | 3 | 3 | **3** | 0 | 0 | 0 | `33.52 s` |
| **Frontend TypeScript Check** | `npx tsc -b --noEmit` (in `frontend/`) | — | Clean check | Exit `0` | 0 errors | — | — | `~30 s` |

*\*263 prior Project tests + 20 new `test_iss006_multi_evidence.py` = 283 Project tests (+ 3 ORACLE-Dataset = 286 total across both workspaces; 275 executed, 275 passed, 11 mutating DB tests intentionally withheld).*

---

## 2. Targeted Scenario Matrix (`EVID-T01` .. `EVID-T20` — Verified 2026-12-09)

| ID | Test Method | Before Fix | After Fix (`2026-12-09`) | Notes |
|---|---|---|---|---|
| **EVID-T01** | `test_evid_t01_no_evidence` | Unlinked claim dropped, no `context_metadata` | **PASSED** | `claims=[]`, `evidence=[]`, `retained_evidence_count=0`, zero fabricated evidence |
| **EVID-T02** | `test_evid_t02_singleton_evidence` | Passed | **PASSED** | Scalar `claim_id`, `page_number=4`, `document_id='D1'` preserved + `claim_ids=['C1']` |
| **EVID-T03** | `test_evid_t03_multiple_evidence_records` | **FAILED** (retained only `['E001']`, lost `E002`, `E003`) | **PASSED** | Retains `['E001', 'E002', 'E003']` for `C001`, `evidence_count=3`, `omitted=0` |
| **EVID-T04** | `test_evid_t04_multiple_records_from_one_document` | **FAILED** (`E-B` dropped) | **PASSED** | Distinct passages `('CHK-A', 3, 'DOC-SINGLE')` and `('CHK-B', 18, 'DOC-SINGLE')` both retained |
| **EVID-T05** | `test_evid_t05_evidence_from_multiple_documents` | **FAILED** (`D002`, `D003` lost) | **PASSED** | Documents `{D001, D002, D003}` and pages `{5, 12, 3}` preserved |
| **EVID-T06** | `test_evid_t06_exact_duplicate_evidence` | Kept 1, uncounted | **PASSED** | Input `3` rows -> `distinct=1`, `deduplicated=2`, `retained=1` |
| **EVID-T07** | `test_evid_t07_identical_quotations_with_distinct_sources` | **FAILED** (`EV-DOC-B` dropped) | **PASSED** | Both `EV-DOC-A` (`DOC-A` p.9) and `EV-DOC-B` (`DOC-B` p.22) retained despite identical quotes |
| **EVID-T08** | `test_evid_t08_multiple_claims_distinct_evidence` | **FAILED** (`E-P2` dropped) | **PASSED** | `C-PUMP` retains `['E-P1', 'E-P2']`; `C-BANK` retains `['E-B1']` with zero cross-leakage |
| **EVID-T09** | `test_evid_t09_shared_evidence_across_claims` | Failed / only scalar link supported | **PASSED** | Uses `claim_evidence_links` (`SUPPORTED_BY`); `1` unique `E-SHARED` serves both `C-DRAIN` & `C-EMB` |
| **EVID-T10** | `test_evid_t10_corroborating_passages` | **FAILED** (`E002` dropped) | **PASSED** | Both supporting sources `['E001', 'E002']` retained |
| **EVID-T11** | `test_evid_t11_potentially_contradictory_passages` | **FAILED** (`E003` `supports=False` dropped) | **PASSED** | Both `E001` (`INR 12 crore`, `supports=True`) & `E003` (`INR 9 crore`, `supports=False`) retained |
| **EVID-T12** | `test_evid_t12_conflicting_evidence_identity` | Silently picked first version | **PASSED** | Quarantines `EV-CONFLICT`, populates `conflicting_evidence_ids=['EV-CONFLICT']` & warning |
| **EVID-T13** | `test_evid_t13_missing_provenance_fields_and_malformed_id` | Ignored silently or risked wrong defaults | **PASSED** | Drops missing-ID record (`malformed_evidence_count=1` + warning); keeps `EV-SPARSE` with `None` fields un-fabricated |
| **EVID-T14** | `test_evid_t14_deterministic_ordering_under_permuted_inputs` | Order depended on input iteration | **PASSED** | All `3! = 6` permutations yield identical `['E001', 'E002', 'E003']` ordering |
| **EVID-T15** | `test_evid_t15_context_budget_sufficient` | Failed multi-evidence | **PASSED** | Retains `3/3`, `evidence_truncated=False` |
| **EVID-T16** | `test_evid_t16_exact_budget_boundary` | N/A before fix | **PASSED** | Exact char/evidence boundary retains all `3` with `omitted_evidence_count=0` |
| **EVID-T17** | `test_evid_t17_context_budget_exceeded_tracks_intentional_omissions` | No omission tracking | **PASSED** | Verified under both `max_evidence=2` and `max_total_chars`; `omitted_evidence_ids=['E003']` & explicit reason |
| **EVID-T18** | `test_evid_t18_api_serialization_preserves_multi_evidence_and_compatibility` | API emitted 1 evidence | **PASSED** | Live `TestClient` `/api/v1/retrieval/search` returns `['E001', 'E002', 'E003']` & `context_metadata` |
| **EVID-T19** | `test_evid_t19_graph_and_hybrid_retrieval_integration` | `RetrievalPipeline` dropped `E002`/`E003` | **PASSED** | Full `RetrievalPipeline` returns `RetrievedContext` with all 3 evidence items |
| **EVID-T20** | `test_evid_t20_downstream_compatibility_and_agent_consumption` | Agents would see 1 evidence | **PASSED** | Downstream lookup via `claim['evidence_ids']` resolves all 3 sources cleanly |

---

## 3. Restrictions & Live Database Limitations

- **Withheld Tests:** `11` mutating database integration tests in `tests/integration/test_neo4j_repository.py` were intentionally **not executed** to guarantee zero writes to operational AuraDB `d6cee752`.
- **Live AuraDB Multi-Evidence Gap:** Verified read-only that `d6cee752` currently stores `6` Claims and `6` Evidence (`max_evidence_per_claim = 1`). Thus, live AuraDB validates backward compatibility and read-only Cypher syntax cleanly (`7/7 passed`), while multi-evidence cardinality validation (`>=2` evidence per claim) necessarily rests on controlled synthetic fixtures (`EVID-T01`..`T20`) until real multi-evidence documents are ingested in a future authorized stage.
