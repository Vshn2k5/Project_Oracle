# Project Oracle — R5.2 Fixture Schema and Usage Guide

## 1. Contract & Schema Overview

- **Fixture Schema Version:** `r5.2_controlled_agent_fixture_v1`
- **Authoritative Applicability Contract:** `r1.3_contextual_applicability_v1` (`src/retrieval/applicability.py:21`)
- **Legacy R5.1 Manifest Alias Reconciled:** `r1.3_evidence_coverage_v1` (`docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_SAMPLE_MANIFEST.json`)
- **Downstream Agent Input Contract:** `r4.1_canonical_agent_input_v1`
- **Downstream Agent Output Contract:** `r4.2_canonical_agent_output_v1`
- **Specialist Profile Contract:** `r4.3_specialist_profiles_v1`

---

## 2. Origin & Verification Stage Classification

Every fixture in `R52_SPECIALIST_EVALUATION_CASES.json` (47 fixtures) and `R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json` (37 fixtures) declares explicit `origin` (`FixtureOrigin`) and `verification_stage` (`VerificationStage`) fields so real operational captures are never mixed with synthetic controls:

### `FixtureOrigin`
1. `live_readonly_retrieval` — Captured directly from read-only Neo4j AuraDB `d6cee752` in R5.1 (`Floods.pdf` 3-chunk corpus).
2. `live_api_response` — Captured FastAPI `/api/retrieval/search` response envelopes.
3. `captured_retrieval_derived_budget_variant` — Token-budget variants derived deterministically from `R51-Q01` (`1200`, `65`, `5` tokens).
4. `synthetic_controlled_fixture` — Controlled synthetic flood domain cases using explicitly non-municipal entities (`Synthetic Zone North`, `Synthetic Drain D-1`, `Synthetic Project P-1`, etc.).
5. `synthetic_adversarial_control` — Adversarial and boundary-failure fixtures covering prompt injection, nonexistent/quarantined citations, unknown-page `0`, bare `FUNDS`/`REGULATES` edges, negated assertions, DB outage, malformed JSON, reserved `INFERENCE_FAILED`, and score poisoning.
6. `held_out_paraphrase_control` — Paraphrased negative applicability controls (`R52-PARA-Q07`, `Q08`, `Q09`, `Q17`).

### `VerificationStage`
- `replayable_now`: Verified against captured R5.1 inputs (`R52-POS-Q17`, `R52-BVAR-*`).
- `adapter_and_validator_ready`: Executes today through `build_canonical_input_from_fixture` and `validate_agent_output` / `build_deterministic_abstention_output` / `build_inference_failure_output`.
- `known_defect_blocker`: Verified failing on captured R5.1 inputs via `@pytest.mark.xfail(strict=True)` (`R52-DEF-001`..`R52-DEF-004`).
- `future_runtime_pending`: Reserved for unexecuted specialist runtime / multi-agent deliberation / full-corpus execution (`R52-PEND-*`).

---

## 3. Strict Oracle Non-Leakage & Applicability Alias Reconciliation

`ControlledEvaluationFixture` (`tests/fixtures/agent_evaluation_loader.py`) enforces:
1. **Recursive Leakage Scan:** Keys in `FORBIDDEN_PAYLOAD_ORACLE_FIELDS` (`expected_oracle`, `expected_eligibility`, `expected_output_status`, `expected_response_status`, `prohibited_unsupported_assertions`, `known_defect_id`, `blocking_for_progression`, `expected_validation_rejection`, `expected_violation_codes`) are rejected with `FixtureValidationError(code="ORACLE_LEAKAGE_DETECTED")` anywhere inside `retrieval_context_payload` or `adapter_parameters`.
2. **Real/Synthetic Origin Segregation:** Synthetic/adversarial fixtures referencing the real pilot `document_id` (`DOC-47556119c8318226`) are rejected with `REAL_SYNTHETIC_ORIGIN_MIXING`.
3. **Applicability Contract Reconciliation:** `reconcile_applicability_contract_version()` normalizes both `r1.3_contextual_applicability_v1` and legacy manifest alias `r1.3_evidence_coverage_v1` to `r1.3_contextual_applicability_v1` while rejecting unrecognized versions.
4. **R5.1 Capture Coverage Normalization:** `normalize_retrieval_envelope()` maps R5.1's `coverage_assessment` field to `evidence_coverage` cleanly before passing to `adapt_retrieval_to_agent_input()`.

---

## 4. Reproducible Offline Usage for Specialist Development (R5.3+)

```python
from tests.fixtures.agent_evaluation_loader import (
    load_all_r52_fixtures,
    build_canonical_input_from_fixture,
    load_r51_live_captures,
    replay_r51_capture_offline,
)

# 1. Load controlled specialist and adversarial banks (zero DB, zero LLM)
fixtures = load_all_r52_fixtures()
canon = build_canonical_input_from_fixture(fixtures[0])

# 2. Deterministically replay all 18 genuine R5.1 captures offline
for sample in load_r51_live_captures():
    replay = replay_r51_capture_offline(sample)
    assert replay.coverage_matches_capture
```
