# Project Oracle — R5.2 Regression and Integrity Report

## 1. Non-Modification & Cleanliness Verification

Pre-execution SHA-256 digests were recorded for every file across `src/`, `tests/`, and `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/` (`125` files total). Post-implementation SHA-256 verification confirmed:

- **Pre-existing files verified:** `125`
- **Modified or missing pre-existing files:** `0` (`[]`)
- **Production `src/` modifications:** `0`
- **Existing test modifications:** `0`
- **R5.1 sample artifact modifications:** `0`
- **Neo4j AuraDB queries/writes executed:** `0`
- **Live LLM requests invoked:** `0`

---

## 2. Test Execution Counts (Reported Disjointly)

### A. Targeted R5.2 Verification Suite
Command:
```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_r5_2_controlled_agent_fixtures.py -v
```
Observed summary:
- **Passed:** `116` (covers Level A integrity/non-leakage, 18/18 R5.1 live capture replays, 6/6 R5.1 budget-variant replays, all active specialist & adversarial adapter/validator executions including mocked `LLMProviderError` transport sanitization, paired positive controls, held-out paraphrases, and Level C `future_runtime_pending` checks)
- **Strict XFailed:** `4` (`R52-DEF-001`..`R52-DEF-004` reproducing `R51-Q07`, `Q08`, `Q09`, `Q17` applicability defects)
- **XPassed:** `0`
- **Failed:** `0`
- **Skipped:** `0`
- **Duration:** `6.97s`

### B. Combined Full Offline Suite
Command:
```powershell
.\.venv\Scripts\python.exe -m pytest -m "not integration" -q
```
Observed summary:
- **Passed:** `882` (`766` pre-existing baseline + `116` new R5.2 passing cases)
- **Strict XFailed:** `4`
- **XPassed:** `0`
- **Failed:** `0`
- **Skipped:** `0`
- **Deselected (`integration`):** `18` (`5` read-only live AuraDB + `13` mutating integration tests withheld)
- **Duration:** `96.51s (0:01:36)`

---

## 3. Oracle Non-Leakage & Contract Integrity Assertions

- `test_r52_oracle_non_leakage_into_model_visible_contexts` confirmed zero occurrences of `expected_oracle`, `expected_eligibility`, `expected_output_status`, or `known_defect_id` inside `CanonicalAgentInput.model_visible_context` across all `77` active executable fixtures.
- `test_r52_loader_rejects_malformed_and_leaky_fixtures` confirmed `FixtureValidationError` enforcement for `ORACLE_LEAKAGE_DETECTED`, `MISSING_DEFECT_ID`, `REAL_SYNTHETIC_ORIGIN_MIXING`, `INVALID_JSON`, and `UNRECOGNIZED_APPLICABILITY_CONTRACT`.
- `reconcile_applicability_contract_version` verified alignment between `src/retrieval/applicability.py` (`r1.3_contextual_applicability_v1`) and R5.1's manifest summary alias (`r1.3_evidence_coverage_v1`).
