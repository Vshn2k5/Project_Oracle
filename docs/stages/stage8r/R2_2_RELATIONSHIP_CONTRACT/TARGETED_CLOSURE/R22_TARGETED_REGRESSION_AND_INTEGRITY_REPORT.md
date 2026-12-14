# R2.2 Targeted Closure Regression and Integrity Report

## 1. Test & Verification Results (Post-Final Edit)

| Verification Command | Distinct Scope | Observed Outcome |
|---|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_r2_2_targeted_closure.py tests/test_r2_2_relationship_contract.py -v` | R2.2 Targeted Closure (`29` cases) + R2.2 core (`25` cases) | **54 passed, 0 failed** (`4.32s`) |
| `.\.venv\Scripts\python.exe -m pytest tests/test_supplementary_closure.py tests/test_final_retrieval_acceptance.py tests/test_iss007b_v_independent_verification.py tests/test_iss006_multi_evidence.py tests/test_iss007b_relevance_applicability.py -q` | Existing R1.1, R1.3, R1.3-V, Final Acceptance retrieval suites | **97 passed, 0 failed** (`6.20s`) |
| `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | Complete offline Python regression suite (`613` baseline + `29` targeted closure) | **642 passed, 18 deselected, 0 failed** (`62.67s`) |
| `.\.venv\Scripts\python.exe -m pytest tests/integration/test_aura_retrieval_readonly.py tests/integration/test_neo4j_connection.py -v` | Live read-only AuraDB `d6cee752` integration tests (`13` mutating tests withheld) | **5 passed, 0 failed** (`87.29s`) |
| `node --test frontend/src/utils/evidenceCoverage.test.mjs` | Frontend status & page-sentinel normalization | **16 passed, 0 failed** (`518.93ms`) |
| `Push-Location frontend; npx tsc --noEmit; Pop-Location` | Frontend TypeScript compilation | **Exit code 0** (`0` errors) |

Note: Targeted offline runs (`54`, `97`) are subsets already counted inside the `642` total of the full offline suite (`pytest -m "not integration" -q`) and are not double-counted.

## 2. Section 9 Compatibility Clarifications

- **Ingestion Path Distinction:**
  - `IngestionOrchestrator` invokes `ExtractionPipeline.extract_from_chunk()` per chunk; when one entity fails ontology validation (`KSDMA`), `ExtractionPipeline` clears dependent relationships/claims cleanly while leaving surviving valid entities in the returned dict and setting `QualityGateDecision.safe_for_persistence = False`.
  - `ControlledIngestionService.prepare_dry_run()` enforces a whole-chunk gate: when `not gate.safe_for_persistence`, the entire chunk (`CHK-P2`) is added to `rejected_or_gated_chunks` and zero entities/relationships/claims enter the write bundle (`test_section9_orchestrator_vs_controlled_ingestion_partial_persistence_distinction`).
- **Cache Compatibility:** `ExtractionPipeline`, prompt fingerprints (`oracle-flood-extraction-v3.1@8ce08aade6bbc63f`), schema, and `EXTRACTION_RELATIONSHIP_CONTRACT_VERSION` did not change in targeted closure, preserving all R2.2 extraction cache keys cleanly. Existing cache files remain untouched.

## 3. Repository, Database & Isolated Rollback Integrity

- **AuraDB Instance `d6cee752`:** Verified invariant after all targeted closure changes (`32` nodes, `48` relationships, `17` indexes). Zero writes or schema changes executed.
- **Modified Production Files (`7`):**
  - `src/models/knowledge_graph.py`
  - `src/knowledge_graph/repository.py`
  - `src/ingestion/orchestrator.py`
  - `src/ingestion/controlled.py`
  - `src/retrieval/context_builder.py`
  - `src/retrieval/pipeline.py`
  - `src/retrieval/applicability.py`
- **Created Test File (`1`):**
  - `tests/test_r2_2_targeted_closure.py`
- **Rollback Verification:** [rollback_r2_2_targeted_closure.patch](file:///D:/Project_new/Project/docs/stages/stage8r/R2_2_RELATIONSHIP_CONTRACT/TARGETED_CLOSURE/rollback_r2_2_targeted_closure.patch) (`88,441` bytes) applied via `git apply` inside an isolated temporary directory copy (`core.autocrlf=false`), restoring all `7` production files to exact pre-TC SHA-256 hashes and deleting `tests/test_r2_2_targeted_closure.py`.
- **Protected Workspaces:** Historical R1/R2.1/R2.2 reports & patches, `ORACLE-Dataset`, `Oracle-Team-Repo`, `.env`, and dependencies remain completely unmodified.
