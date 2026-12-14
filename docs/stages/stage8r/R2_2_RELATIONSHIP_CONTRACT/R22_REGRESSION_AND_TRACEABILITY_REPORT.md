# R2.2 Regression and Traceability Report

## 1. Executed Test Commands & Observed Results

| Verification Command | Scope | Result | Notes |
|---|---|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_r2_2_relationship_contract.py -v` | R2.2 + bounded R2.1 prerequisites (`P1`–`P4`, `REL22-T01`..`T44`) | **25 passed, 0 failed** (3.20s) | Offline synthetic & recording repository tests |
| `.\.venv\Scripts\python.exe -m pytest tests/test_r2_1_ontology_vocabulary.py tests/test_iss006_multi_evidence.py tests/test_iss015_database_lifecycle.py -q` | R2.1 ontology, ISS-006 evidence, ISS-015 lifecycle | **82 passed, 0 failed** (13.68s) | Included cleanly inside full offline run below |
| `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | Full offline Python regression suite | **613 passed, 18 deselected, 0 failed** (68.93s) | Distinct offline total (`588` baseline + `25` new R2.2 tests) |
| `.\.venv\Scripts\python.exe -m pytest tests/integration/test_aura_retrieval_readonly.py tests/integration/test_neo4j_connection.py -v` | Live read-only AuraDB `d6cee752` checks | **5 passed, 0 failed** (83.87s) | `13` mutating integration tests intentionally withheld |
| `node --test frontend/src/utils/evidenceCoverage.test.mjs` | Frontend coverage status normalization | **16 passed, 0 failed** (464.59ms) | Preserves conservative status & page `0` sentinel |
| `Push-Location frontend; npx tsc --noEmit; Pop-Location` | Frontend TypeScript compilation | **Exit code 0** | Zero TypeScript errors |

## 2. Traceability Matrix (`REL22-T01` through `REL22-T44`)

| Scenario ID | Verification Coverage (Test / Evidence) | Status |
|---|---|---|
| REL22-T01 | `test_rel22_t01_cross_layer_relationship_vocabulary_synchronization` | PASS |
| REL22-T02 | `test_rel22_t03_resolve_relationship_type_classifications[CAUSES-unsupported-None]` & `test_rel22_t05` | PASS |
| REL22-T03 | `test_rel22_t03_resolve_relationship_type_classifications[-malformed-None]` & `funds`/`has risk` | PASS |
| REL22-T04 | `test_rel22_t04_every_valid_matrix_pair_passes_and_reversed_direction_fails` | PASS |
| REL22-T05 | `test_rel22_t04` + `check_relationship_ontology_compatibility` invalid source tests | PASS |
| REL22-T06 | `test_rel22_t04` + `check_relationship_ontology_compatibility` invalid target tests | PASS |
| REL22-T07 | `test_rel22_t04` (reversed pairs yield `REVERSED_RELATIONSHIP_DIRECTION`) | PASS |
| REL22-T08 | `test_rel22_t05`, `test_rel22_p2_partial_persistence_isolation`, `test_rel22_t08` | PASS |
| REL22-T09 | `test_rel22_t07_budget_project_writes_canonical_funds_not_allocates` | PASS |
| REL22-T10 | `test_rel22_t08_batch_link_validates_endpoints_self_loops_and_financial_periods` | PASS |
| REL22-T11 | `test_rel22_t07` + `test_rel22_t01` (`FUNDS` across direct/batch/schema/frontend) | PASS |
| REL22-T12 | `test_rel22_t05`, `test_rel22_t07` (write reject `ALLOCATES`, read-only allowed in `find_relationships`) | PASS |
| REL22-T13 | `test_rel22_t05` (`UNCONFIRMED_FUNDING_COMMITMENT` on proposed/estimated funding) | PASS |
| REL22-T14 | `test_rel22_t14_estimated_cost_and_single_contradictory_multi_duplicate_and_missing` | PASS |
| REL22-T15 | `test_rel22_t08` (`FY 2023-24` and `FY 2024-25` preserved separately on `FUNDS`) | PASS |
| REL22-T16 | `test_rel22_t13_text_conflict_still_quarantines_and_single_claim_fallback_preserved` | PASS |
| REL22-T17 | `test_rel22_t14` (`C-CON` single claim with `contradicts` polarity) | PASS |
| REL22-T18 | `test_rel22_t14` (`C-SUP` retaining multiple supporting evidence items `EV-M1`, `EV-M2`) | PASS |
| REL22-T19 | `test_rel22_t10_shared_evidence_supports_one_claim_and_contradicts_another_via_edges` & `test_rel22_t11` | PASS |
| REL22-T20 | `test_rel22_t12` (`uncertain` multi-claim downgrade) & `test_rel22_t14` (`missing` polarity) | PASS |
| REL22-T21 | `test_rel22_t10` (`conflicting_evidence_polarity` preserved in `assess_evidence_coverage`) | PASS |
| REL22-T22 | `test_rel22_t14` (`deduplicated_evidence_count == 1` across duplicate rows) | PASS |
| REL22-T23 | `test_rel22_t13` (`EV-BAD` text conflict excluded from retained claims/evidence) | PASS |
| REL22-T24 | `test_rel22_t10`..`test_rel22_t14` + `test_iss006_multi_evidence.py` (`82 passed` group) | PASS |
| REL22-T25 | `test_rel22_t07` + `link_claim_to_evidence` conflict validation in `test_rel22_t09` | PASS |
| REL22-T26 | `test_rel22_t07` (`ALLOCATES` write rejected) + `test_rel22_t08` (self-loop/missing chunk rejected) | PASS |
| REL22-T27 | `test_rel22_p2_partial_persistence_isolation` (quarantined `KSDMA` blocks orphaned edge) | PASS |
| REL22-T28 | `test_rel22_p2_partial_persistence_isolation` (accepted entity isolated, `safe_for_persistence=False` blocks write bundle) | PASS |
| REL22-T29 | `test_rel22_t15_cache_revalidation_and_api_schema_compatibility` (valid cache hit preserves accepted relationship) | PASS |
| REL22-T30 | `test_rel22_t09` (`IngestionOrchestrator._write_to_neo4j` forwarding `supports`/`polarity` via `SUPPORTED_BY` batch) + `test_iss006` / `test_stage5_1` idempotency tests | PASS |
| REL22-T31 | `test_rel22_t07` (`DROP_ALL` / `ALLOCATES` rejected cleanly before dynamic Cypher formatting) | PASS |
| REL22-T32 | `test_rel22_t06_prompts_and_cache_versions_derive_from_relationship_contract` (normal prompt) | PASS |
| REL22-T33 | `test_rel22_t06` (compact prompt derived from matrix, ratio `0.3532 < 0.65`) | PASS |
| REL22-T34 | `test_rel22_t06` (`entities_and_claims` recovery includes canonical `RELATIONSHIP_TYPES`) | PASS |
| REL22-T35 | `test_rel22_t06` & `test_rel22_t15` (stale `relationship_contract_version` / prompt fingerprint cache miss) | PASS |
| REL22-T36 | `test_rel22_t02_deferred_entity_relationship_specs_remain_inactive` | PASS |
| REL22-T37 | `test_rel22_t10` + `test_aura_retrieval_readonly.py` live read-only retrieval checks (`5 passed`) | PASS |
| REL22-T38 | `test_rel22_t15` (`RetrievedChunkDTO` page `0`, `EvidenceDetailResponse` tri-state `supports=None`) | PASS |
| REL22-T39 | `frontend/src/types/graph.ts` check in `test_rel22_t01` + `16/16` `evidenceCoverage.test.mjs` + `npx tsc --noEmit` | PASS |
| REL22-T40 | Prior R2.1 (`40`), ISS-006 (`20`), ISS-015 (`47`), R1.x/R2.x (`613` total offline passed) | PASS |
| REL22-T41 | `test_rel22_p1`..`test_rel22_p4` | PASS |
| REL22-T42 | Live AuraDB check confirmed `32` nodes, `48` rels, `17` indexes unchanged; `13` mutating tests withheld | PASS |
| REL22-T43 | Isolated `git apply` test of `rollback_r2_2.patch` restored all `11` tracked paths bit-for-bit | PASS |
| REL22-T44 | `pytest -m "not integration" -q` -> `613 passed, 18 deselected` | PASS |
