# Project Oracle — R2.1 Regression Test Report (`ONT-T01` through `ONT-T34`)

## 1. Execution Summary (Distinct Counts — No Double-Counting)

All test commands below ran **after all final R2.1 source edits**:

| Test Scope | Command | Passed | Failed | Deselected / Withheld | Notes |
|---|---|---|---|---|---|
| **Full Confirmed-Safe Offline Python Suite** (incl. 33 new R2.1 tests + 47 lifecycle + 101 extraction/models/storage + 256 Stage 8R retrieval/acceptance + all other offline suites) | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **581** | **0** | **18** (`integration`) | Baseline before R2.1 was `548` passed (`+33` net new distinct parametrized R2.1 tests = `581`). |
| *Targeted Subset — New R2.1 Ontology Vocabulary Suite* *(included in 581 above)* | `.\.venv\Scripts\python.exe -m pytest tests/test_r2_1_ontology_vocabulary.py -v` | *33* | *0* | *0* | Covers `ONT-T01` through `ONT-T28`. |
| *Targeted Subset — Extraction, Ontology, Models, Schema, Repository & Storage* *(included in 581 above)* | `.\.venv\Scripts\python.exe -m pytest tests/test_extraction.py tests/test_extraction_quality_gate.py tests/test_stage5_1_completeness_and_provenance.py tests/test_token_budget_remediation.py tests/test_models.py tests/test_schema.py tests/test_repository.py tests/test_foundational_storage_and_ingestion.py -q` | *101* | *0* | *0* | Verifies `ONT-T29` & `ONT-T30`. |
| *Targeted Subset — Stage 8R Retrieval & Supplementary Closure* *(included in 581 above)* | `.\.venv\Scripts\python.exe -m pytest tests/test_iss006_multi_evidence.py tests/test_iss007a_scoring.py tests/test_iss007a_v_independent_verification.py tests/test_iss007a_v_final_hardening.py tests/test_iss007b_relevance_applicability.py tests/test_iss007b_v_independent_verification.py tests/test_final_retrieval_acceptance.py tests/test_supplementary_closure.py -q` | *256* | *0* | *0* | Verifies retrieval & applicability preservation (`ONT-T27`). |
| *Targeted Subset — Database Lifecycle Hardening (ISS-015)* *(included in 581 above)* | `.\.venv\Scripts\python.exe -m pytest tests/test_iss015_database_lifecycle.py tests/test_iss015_v_lifecycle_hardening.py -q` | *47* | *0* | *0* | Verifies `ONT-T31`. |
| **Live Read-Only AuraDB `d6cee752` Integration Tests** | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_aura_retrieval_readonly.py -v` AND `.\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py -v` | **5** (`3` + `2`) | **0** | **13** (`test_neo4j_repository.py`, `test_neo4j_schema.py` withheld) | Verifies `ONT-T33` read-only DB safety. |
| **Frontend Node Unit Tests** | `node --test frontend/src/utils/evidenceCoverage.test.mjs` | **16** | **0** | **0** | Conservative frontend coverage normalization preserved. |
| **Frontend TypeScript Check** | `npx --prefix frontend tsc -p frontend/tsconfig.app.json --noEmit` | **Exit 0** | **0 errors** | N/A | Covers updated `documents.ts` & `adapters.ts`. |

> **Distinct Totals:** `581` offline Python tests passed + `5` live read-only AuraDB tests passed (`13` mutation-capable integration tests withheld) + `16` frontend Node tests passed + clean `tsc --noEmit`.

---

## 2. Scenario Traceability (`ONT-T01` through `ONT-T34`)

| Scenario | Description | Evidence / Test Symbol | Result |
|---|---|---|---|
| **ONT-T01** | Every existing canonical domain entity type accepted consistently | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t01_canonical_domain_entity_types_accepted_consistently` | **PASS** |
| **ONT-T02** | Provenance types (`Document`, `Chunk`, `Claim`, `Evidence`) remain distinct from domain types | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t02_provenance_types_distinct_from_domain_types` | **PASS** |
| **ONT-T03** | Unknown (`SensorReading`) and deferred (`Organization`, `Agency`, `NaturalFeature`, `WeatherEvent`) categories handled conservatively without silent coercion or premature activation | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t03_unknown_and_deferred_entity_categories_handled_conservatively` | **PASS (Deferred Explicitly)** |
| **ONT-T04** | Malformed entity types (`""`, `"   "`, `" Zone "`, `"Zone; DROP"`, `"Zone123"`, `None`, `42`) rejected | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t04_malformed_entity_type_rejected` (7 parametrized cases) | **PASS** |
| **ONT-T05** | Supported case/synonym aliases resolve consistently via `resolve_entity_type()` | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t05_supported_aliases_resolve_consistently` | **PASS** |
| **ONT-T06** | Semantically distinct categories never merged as aliases (`KSDMA != Policy`, `Chilavannoor Lake != Chilavannoor Canal`, `Location/Agency/Metric != domain`) | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t06_semantically_distinct_categories_never_merged_as_aliases` | **PASS** |
| **ONT-T07** | Extraction prompt (`NORMAL`, `COMPACT`, `RECOVERY`) and schema (`ExtractedEntitySchema`) vocabulary agree | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t07_extraction_prompt_and_schema_vocabulary_agree` | **PASS** |
| **ONT-T08** | Neo4j schema constraints, `KnowledgeGraphRepository`, `EntityResolver`, and ontology validator agree | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t08_schema_repository_retrieval_and_ontology_validator_agree` | **PASS** |
| **ONT-T09** | Municipality (`Kochi` `Zone`) vs municipal corporation (`Kochi Municipal Corporation` organization) separation | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t09_municipality_zone_vs_municipal_corporation_organization` | **PASS** |
| **ONT-T10** | `Organization` canonical vs `agency`/`authority`/`municipal_corporation` role in deferred contract | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t10_organization_canonical_with_agency_role_in_deferred_contract` | **PASS (Deferred Contract)** |
| **ONT-T11** | Natural rivers/lakes/wetlands rejected from `Infrastructure`; engineered assets accepted | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t11_natural_river_lake_wetland_vs_engineered_infrastructure` | **PASS** |
| **ONT-T12** | Ambiguous canal classification preserves uncertainty (`requires_review=True` + pipeline warning) while respecting explicit natural vs engineered cues | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t12_ambiguous_canal_classification_preserves_uncertainty` | **PASS** |
| **ONT-T13** | General flood `Risk` vs specific historical `WeatherEvent` (`Cyclone Ockhi 2017`, `August 2018 Kerala extreme rainfall event`, `15 August 2018 cloudburst`) | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t13_general_flood_risk_vs_specific_historical_weather_event` | **PASS** |
| **ONT-T14** | Observed dated weather event vs hypothetical/projected future hazard (`100-year flood hazard`, `projected 2050 sea-level rise flood risk`) | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t14_observed_weather_event_vs_hypothetical_future_hazard` | **PASS** |
| **ONT-T15** | Distinct entities sharing a name across jurisdictions stay separate (`Ward 12` Kochi vs Chennai) | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t15_distinct_entities_sharing_name_stay_separate` | **PASS** |
| **ONT-T16** | Existing canonical entity IDs remain stable across R2.1 (`TP Canal` / `Perandoor Canal`) | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t16_entity_identity_stability_for_canonical_records` | **PASS** |
| **ONT-T17** | Controlled valid fixture extraction + ambiguous canal review warning | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t17_controlled_valid_extraction_output_and_ambiguous_canal_warning` | **PASS (Fixture Replay Only)** |
| **ONT-T18** | Unsupported extraction output (`Kochi Municipal Corporation as Policy`, `Vembanad Lake as Infrastructure`, `Cyclone Ockhi 2017 as Risk`) triggers collapse / quarantine | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t18_unsupported_extraction_output_quarantined` | **PASS** |
| **ONT-T19** | Offline `KnowledgeGraphRepository` batch/read interface accepts all 7 domain types and rejects deferred/unsupported labels | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t19_persistence_interface_compatibility` | **PASS** |
| **ONT-T20** | Existing 8 relationship constraints & unconfirmed funding guards remain enforced | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t20_existing_relationship_constraints_intact` | **PASS** |
| **ONT-T21** | `EntityResolver` static catalog and `_DOMAIN_LABELS` compatibility | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t21_entity_resolution_compatibility` | **PASS** |
| **ONT-T22** | `GraphRetriever` Cypher query generation compatibility | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t22_graph_retrieval_compatibility` | **PASS** |
| **ONT-T23** | `ContextBuilder` entity/claim/evidence preservation compatibility | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t23_context_construction_compatibility` | **PASS** |
| **ONT-T24** | FastAPI `/api/v1/graph/summary` serialization uses synchronized `ENTITY_TYPES` | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t24_api_serialization_uses_synchronized_labels` | **PASS** |
| **ONT-T25** | Frontend TypeScript `graph.ts`, `documents.ts`, `adapters.ts`, `entityTypeConfig.ts` synchronized & `tsc --noEmit` passes | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t25_frontend_entity_type_handling_synchronized` + `tsc --noEmit` | **PASS** |
| **ONT-T26** | Provenance & quarantine integrity preserved | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t26_provenance_and_ont_t28_unknown_page_and_quarantine_preserved` | **PASS** |
| **ONT-T27** | Retrieval applicability assessment & conclusion-readiness contract preserved | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t27_existing_retrieval_applicability_preserved` + `256` Stage 8R tests | **PASS** |
| **ONT-T28** | Unknown-page sentinel (`page_number=-1`) and `reject_on_review_required` quarantine preserved | `tests/test_r2_1_ontology_vocabulary.py::test_ont_t26_provenance_and_ont_t28_unknown_page_and_quarantine_preserved` | **PASS** |
| **ONT-T29** | Existing ontology regression suite (`test_extraction_quality_gate.py`, `test_models.py`, `test_schema.py`) | Executed in `101 passed` extraction/storage run | **PASS** |
| **ONT-T30** | Existing extraction regression suite (`test_extraction.py`, `test_stage5_1_completeness_and_provenance.py`, `test_token_budget_remediation.py`) | Executed in `101 passed` extraction/storage run | **PASS** |
| **ONT-T31** | Existing database lifecycle regression preservation (`test_iss015_database_lifecycle.py`, `test_iss015_v_lifecycle_hardening.py`) | `47/47 passed` in `10.67s` | **PASS** |
| **ONT-T32** | Full confirmed-safe offline Python regression suite | `pytest -m "not integration" -q` -> `581 passed, 18 deselected` | **PASS** |
| **ONT-T33** | No unauthorized database mutation on live AuraDB `d6cee752` | Pre (`32`/`48`/`17`) == Post (`32`/`48`/`17`); `5/5` read-only tests passed; `13` mutating withheld | **PASS** |
| **ONT-T34** | Surgical rollback verification in isolated temporary copy | `rollback_r2_1.patch` (15 paths, 107,634 bytes, SHA-256 `8405f1e011c0...`): `git apply --check` + `git apply` -> 0 SHA-256 mismatches | **PASS** |
