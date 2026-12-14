# R42 Acceptance Criteria Matrix

| Criterion | Description | Evidence | Status |
|---|---|---|---|
| **R42-AC-01** | R4.1 prerequisites P1–P7 reproduced, remediated, and regression-tested | `AGOUT-T01`–`AGOUT-T08`, `test_r4_1_agent_input_contract.py` (`26/26`) | **PASS** |
| **R42-AC-02** | Untrusted `SpecialistDraftOutput` compatible with `OpenAICompatibleLLMProvider.generate_structured(..., strict_validation=True)` | `AGOUT-T09`–`AGOUT-T15` (mocked offline HTTP double) | **PASS** |
| **R42-AC-03** | Immutable `CanonicalAgentOutput` rejects invalid ceiling bypasses and runtime nested mutations | `AGOUT-T24`–`AGOUT-T25`, `AGOUT-T43`–`AGOUT-T45` | **PASS** |
| **R42-AC-04** | Output status never exceeds `ReasoningEligibility` ceiling; all 4 blocked eligibilities abstain deterministically | `AGOUT-T17`–`AGOUT-T21` | **PASS** |
| **R42-AC-05** | `INFERENCE_FAILED` cleanly separated from evidence/database/sufficiency states and secret-sanitized | `AGOUT-T22`–`AGOUT-T23` | **PASS** |
| **R42-AC-06** | Hallucinated, quarantined, budget-omitted IDs and fabricated pages on unknown sentinels rejected | `AGOUT-T26`–`AGOUT-T32` | **PASS** |
| **R42-AC-07** | Negative-only / `NEGATIVE_REFUTABLE_ONLY` polarity constraints and Phase J `FUNDS` / `REGULATES` guardrails enforced | `AGOUT-T03`, `AGOUT-T33`–`AGOUT-T39` | **PASS** |
| **R42-AC-08** | Honesty flags prevent false semantic entailment, symbolic verification, domain validation, or probability calibration claims | `OutputValidationMetadata` & `UncalibratedModelConfidence` validators (`AGOUT-T14`, `AGOUT-T24`) | **PASS** |
| **R42-AC-09** | Zero circular imports; legacy `Recommendation` and `AgentResult` preserved; zero offline/frontend regressions | `753/753` offline pytest, `16/16` Node tests, `tsc --noEmit` exit `0` | **PASS** |
| **R42-AC-10** | Live AuraDB remains unmutated (`32` nodes, `48` rels, `17` indexes) and read-only checks pass | `5/5` read-only AuraDB tests + read-only count check (`13` mutating withheld) | **PASS** |
| **R42-AC-11** | Live remote Qwen 3.5-9B / Colab structured generation validation | Remote Qwen / Colab server intentionally offline | **BLOCKED / PENDING** |
