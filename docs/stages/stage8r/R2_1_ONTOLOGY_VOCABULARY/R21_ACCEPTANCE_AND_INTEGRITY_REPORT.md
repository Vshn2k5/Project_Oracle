# Project Oracle — R2.1 Acceptance Criteria and Engineering Integrity Report

## 1. Acceptance Criteria Assessment (`AC-01` through `AC-26`)

| Criterion | Description | Verdict | Supporting Evidence |
|---|---|---|---|
| **AC-01** | Current ontology vocabulary established from actual source | **PASS** | Inspected `ontology.py`, `schemas.py`, `prompts.py`, `llm.py`, `canonical.py`, `repository.py`, `controlled.py`, `entity_resolver.py`, `graph_retriever.py`, `schema.py`, and frontend TS files. |
| **AC-02** | Domain and provenance entity types distinguished | **PASS** | `CANONICAL_DOMAIN_ENTITY_TYPES` (7) vs `CANONICAL_PROVENANCE_NODE_TYPES` (4); enforced on `Entity.__post_init__`, `resolve_entity_type`, `CanonicalEntityResolver.resolve` (`test_ont_t02`). |
| **AC-03** | Cross-layer vocabulary inconsistencies identified | **PASS** | Recorded 6 confirmed defects (`VOC-01`–`VOC-06`) in `R21_VOCABULARY_CONSISTENCY_MATRIX.csv` and `R21_BEFORE_AFTER_VALIDATION_EVIDENCE.json`. |
| **AC-04** | Proposed additions supported by domain requirements | **PASS** | `Organization`, `NaturalFeature`, `WeatherEvent` justified and specified in `DEFERRED_ENTITY_TYPES`; `Agency` consolidated under `Organization.organization_role`. |
| **AC-05** | Approved architecture compatibility verified | **PASS** | Zero Neo4j schema mutations (`14` `SCHEMA_STATEMENTS` untouched), zero R2.2 relationship edits, existing GraphRAG/API architecture preserved. |
| **AC-06** | Canonical vocabulary is internally consistent | **PASS** | Single authoritative definition chain (`knowledge_graph.py` -> `ontology.py` -> extraction/persistence/retrieval) + frontend `graph.ts` -> `documents.ts` & `adapters.ts`; schema import-time assertion added. |
| **AC-07** | Unknown and ambiguous types handled conservatively | **PASS** | `resolve_entity_type()` rejects unknown/malformed/deferred/provenance types cleanly (`ONT-T03`, `ONT-T04`); `assess_watercourse_classification()` flags ambiguous canals `requires_review=True` (`ONT-T12`, `ONT-T17`). |
| **AC-08** | Existing entity identity semantics preserved | **PASS** | Existing 7-type `ENT-{sha256[:12]}` hashes verified unchanged (`test_ont_t16` & `test_foundational_storage_and_ingestion.py`). |
| **AC-09** | Existing valid entity types remain supported | **PASS** | All existing 101 extraction/models/storage/repository tests + `test_ont_t01` pass without regression. |
| **AC-10** | Extraction prompts and schemas are synchronized | **PASS** | `prompts.py`, `schemas.py`, and `llm.py` consume `ontology.ENTITY_TYPES` and `RELATIONSHIP_TYPES` (`test_ont_t07`). |
| **AC-11** | Validators enforce the supported vocabulary | **PASS** | `check_entity_ontology_compatibility()` enforces all 7 types, blocks agencies/natural waterbodies/dated weather episodes across all active types (`test_ont_t09`, `t11`, `t13`, `t18`). |
| **AC-12** | Unsupported new categories are not prematurely activated | **PASS** | `Organization`, `NaturalFeature`, and `WeatherEvent` remain in `DEFERRED_ENTITY_TYPES` (`status="deferred_not_active"`) and are blocked by `ExtractedEntitySchema`, `Entity`, `CanonicalEntityResolver`, and `KnowledgeGraphRepository` (`test_ont_t03`, `t19`). |
| **AC-13** | Existing relationship constraints remain intact | **PASS** | `RELATIONSHIP_TYPES` (8) & `RELATIONSHIP_COMPATIBILITY_MATRIX` untouched (`test_ont_t20`). |
| **AC-14** | Persistence and retrieval dependencies are documented | **PASS** | Documented in `R21_VOCABULARY_CONSISTENCY_MATRIX.csv`, `R21_GRAPH_MIGRATION_IMPACT_PLAN.md`, and `R21_R2_2_RELATIONSHIP_DEPENDENCY_REPORT.md`. |
| **AC-15** | Existing provenance integrity is preserved | **PASS** | `test_ont_t26` + `256` Stage 8R tests confirm multi-evidence, chunk provenance, and claim linkage remain intact. |
| **AC-16** | Applicable API and frontend contracts remain compatible | **PASS** | `test_ont_t24`, `test_ont_t25`, `16` frontend Node tests, and `tsc --noEmit` (0 errors) all pass. |
| **AC-17** | Controlled positive and negative tests have traceable results | **PASS** | `33` test cases in `tests/test_r2_1_ontology_vocabulary.py` mapped 1:1 to `ONT-T01`–`ONT-T28` + `ONT-T29`–`ONT-T34` in `R21_REGRESSION_TEST_REPORT.md`. |
| **AC-18** | Existing relevant regression tests pass | **PASS** | `581/581` offline Python tests pass (`18` integration deselected), including `47` lifecycle & `256` retrieval acceptance tests. |
| **AC-19** | No unauthorized database mutation occurs | **PASS** | Pre & post read-only snapshots on AuraDB `d6cee752`: `32` nodes, `48` rels, `17` indexes identically preserved; `13` mutating integration tests withheld. |
| **AC-20** | No unauthorized dependency or architecture change occurs | **PASS** | Zero packages installed (`requirements.txt` / `package.json` untouched), zero models downloaded, zero Colab/LLM restarts. |
| **AC-21** | Existing developer work is protected | **PASS** | Pre-R2.1 uncommitted Stage 8/R1.x work untouched; `ORACLE-Dataset` and `Oracle-Team-Repo` untouched. |
| **AC-22** | Migration requirements are documented without execution | **PASS** | Complete non-executed plan in `R21_GRAPH_MIGRATION_IMPACT_PLAN.md`. |
| **AC-23** | Live LLM validation limitations remain explicit | **PENDING** (live LLM accuracy) / **PASS** (explicit disclosure) | Local contracts & fixture compatibility verified; live Qwen3.5-9B-AWQ accuracy remains **PENDING** (`ISS-004`). Disclosure requirement: **PASS**. |
| **AC-24** | R2.2 dependencies are clearly established | **PASS** | Detailed in `R21_R2_2_RELATIONSHIP_DEPENDENCY_REPORT.md` including `ALLOCATES` vs `FUNDS` and deferred-type edges. |
| **AC-25** | Complete rollback is verified where source changes occur | **PASS** | `rollback_r2_1.patch` (`107,634` bytes, `15` paths, SHA-256 `8405f1e011c0dfe0d044c8d9407cbb9fc07099b053923067016ddc25fb52cb25`) verified in isolated temp copy with `0` SHA-256 mismatches across all 14 restored files and clean deletion of added test file. |
| **AC-26** | Final closure reflects actual evidence | **PASS** | Scoped closure separates verified local contract hardening from deferred operational extensions (`Organization`/`NaturalFeature`/`WeatherEvent`) and pending live LLM accuracy. |

---

## 2. File SHA-256 Change Ledger

| File Path | Pre-R2.1 SHA-256 | Post-R2.1 SHA-256 |
|---|---|---|
| `src/models/knowledge_graph.py` | `a65e2118f4588197406a9dd1fab3636607e4acd87aca303eaab103ea1871d36f` | `cf2a7c2cc36adc6caf8d2e8bcc481fe32df0c9560c97479b5f80b496d16a85c0` |
| `src/extraction/ontology.py` | `0dd3f8cb6d11cfe5083614570612d946adafa5981ec95f02070397e9ee9d86f0` | `ab980ac9dbbc1904e4fbfbe06a8397d2e56b1cc650058a76532ae4c3428c2fae` |
| `src/extraction/schemas.py` | `01b003628aea3b0a5b9bd957aa6eccde7c7397d7e3975e46d2eff96614c5689c` | `ccf36d6e117cc8641cd1b251f04fbe336aeb4a5fef5081d090341986a2a22db4` |
| `src/extraction/prompts.py` | `3e1855b6bdc2589eefeaa236b9a69843a029b0d0ec559562917baafa866b087d` | `1cea5d1420e22f2f2ceb88a2fef5c4860e9783531f6c8da41cde008a1da8c231` |
| `src/extraction/llm.py` | `5b8b6c800b031278c7d700cac5ab79d51dde8e7fa9949a16bad40f7398538770` | `2c92b3f25eb7242c1bb3f701d463c15bc763fe0749cf32464e349a178edbd603` |
| `src/extraction/pipeline.py` | `2b0d859539604f483025d62ad5b545b7496d242eb79c8edde286d504db2a9fab` | `a9399c9bd6e39b177b5d0bbd1e090a867fc4a059b4b04c0f6fa03c2f238c3093` |
| `src/knowledge_graph/canonical.py` | `39de07aa2eb83e43a16d8bdbc0cf2b73d6e62c0f74a42376267f969c38541dbf` | `2a85e661d7531dd790426eb23fcb9471360cd1db9a11e57b8a8cc00d88fb9789` |
| `src/knowledge_graph/repository.py` | `c06b430429c4efce413781c9ed8e7a12b9061610e989034bdb964799dae93404` | `f75620c1f1b58c8dc65fe4d70a31917ba16ec95ff5adb4801ced67aca0fec2d1` |
| `src/knowledge_graph/capacity.py` | `7d55e2746214f8b97e0d76c826bd096fa570fe4a61b0ad6435568f707683685c` | `fd795c747adad728f30bf6d1a0a04378c0bcb279284821a152041396eac74750` |
| `src/ingestion/controlled.py` | `09ac18bfca3689b39eaa12825636eeb1208abddcdaa0ee017dbf712e283b0a4c` | `1d393d03a6a72690338c7e565ecadb7a424055d028d96813409d6609b7da0cdd` |
| `src/retrieval/entity_resolver.py` | `96d8962013ad3127fb63b2b7a82e62b484cdf6f9daaf76bbf35d349d21b5b50c` | `0029483b6db0287c6946dd07fb587ada95f070344e5e2d8c3aa50bde894cd479` |
| `src/retrieval/graph_retriever.py` | `7065f16386ae8fa3f52dabce5261124f83dc859fad07c368c0f003901b734705` | `8d5aad450777681cf07dfc35628323f8fc29bad61a7cdfd4369dd2d5680bbb81` |
| `frontend/src/types/documents.ts` | `76c3ba01aa27f9710af802fd7a5e98ae943abd1cf186ebd92fcbb70e026a05d1` | `c9a301149cb22235a212d866cdd1d6f3a8ace84458d07d4f52c447451391bee5` |
| `frontend/src/services/api/adapters.ts` | `3779a55e07040ad38d0f5f4515ec5bf3be84e1231c08705c8d2c00a07f38fd24` | `33e151df5e60123dae8cf03388392ffa2677206cd95fc80535de5607b8330494` |
| `tests/test_r2_1_ontology_vocabulary.py` | *(new file)* | `06394aca5d89d4eda8ef1f86d6771e2b874abc35bf499929ea75ff5878940278` |
