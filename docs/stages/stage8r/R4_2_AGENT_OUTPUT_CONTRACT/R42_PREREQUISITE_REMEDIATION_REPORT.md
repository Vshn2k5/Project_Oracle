# R42 Prerequisite Remediation Report (R4.1 Prerequisites P1–P7)

**Stage:** R4.2 — Canonical Specialist Agent Output Contract  
**Target Workspace:** `D:\Project_new\Project`  
**Audit Authority:** Stage 8R R4.1 Input Contract Verification Findings P1–P7  

---

## 1. Summary

Before implementing the canonical specialist output contract (`r4.2_canonical_agent_output_v1`), seven bounded defects (P1–P7) in the R4.1 agent input boundary (`src/models/agent_input.py`, `src/agents/input_adapter.py`) were reproduced, fixed cleanly without breaking R4.1 compatibility, and covered by new regression tests (`AGOUT-T01` through `AGOUT-T08`) plus the 26 existing R4.1 tests.

During strict P1 verification, one pre-existing mock fixture in `tests/test_r4_1_agent_input_contract.py` (`test_agin_t25_to_t31_packing_mandatory_omissions_and_metadata_boundaries`) was found to supply `evidence=[EV-OPT, EV-MAND]` while reusing `base.evidence_coverage` referencing deleted `"EV-1"`. That mock fixture's `requirement_assessments.supporting_evidence_ids` was aligned to `["EV-MAND", "EV-OPT"]` (pre-edit hash snapshotted cleanly in `rollback_r4_2.patch`).

---

## 2. P1–P7 Reproduction, Remediation, and Verification Matrix

| ID | Defect Summary | Pre-Fix Behavior | Implemented Remediation | Post-Fix Verification |
|---|---|---|---|---|
| **P1** | Mandatory requirement support refs not checked post-filtering | `covered` mandatory requirement with nonexistent/quarantined `supporting_evidence_ids` and missing chunk backing yielded `GROUNDED_SYNTHESIS` | `GraphRAGAgentInputAdapter.adapt()` computes `effective_requirement_statuses` post-quarantine, post-dedup, and post-packing; marks unbacked mandatory covered items `invalidated_after_filtering` and downgrades eligibility to `INSUFFICIENT_EVIDENCE` (`mandatory_requirement_support_invalidated`) | `AGOUT-T01` PASS; `26/26` R4.1 tests PASS |
| **P2** | Chunk-only valid context exposed zero blocks in `model_visible_context` | `QUALIFIED_SYNTHESIS_ONLY` emitted with empty `serialized_evidence_blocks` when structured `evidence` was absent | Added bounded chunk-text fallback packing via `plan_evidence_token_budget()` into `ModelVisibleContext.serialized_chunk_blocks`, `model_visible_support_count`, and `model_visible_support_basis`; zero visible blocks after packing now always forces `INSUFFICIENT_EVIDENCE` | `AGOUT-T02` PASS |
| **P3** | Contradiction-only claims allowed unrestricted `GROUNDED_SYNTHESIS` | Claims backed solely by `CONTRADICTS` polarity returned unrestricted `GROUNDED_SYNTHESIS` with no per-claim assertion permission | Added `ClaimAssertionPermission` enum + cross-field validator on `AgentClaimRecord`; contradiction-only claims receive `NEGATIVE_REFUTABLE_ONLY` and downgrade global `GROUNDED_SYNTHESIS` -> `QUALIFIED_SYNTHESIS_ONLY` (`negative_refutation_only_no_affirmative_support`) | `AGOUT-T03` PASS |
| **P4** | Contradictory `ReasoningEligibilityDecision` and lax boolean/empty coverage accepted | Direct model allowed `eligibility=GROUNDED_SYNTHESIS` alongside `diagnostic_only=True`; string `"false"` and empty `requirement_assessments` bypassed checks | Added `_validate_decision_matrix()` `@model_validator` on `ReasoningEligibilityDecision`, `SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS` validator, strict `bool` checks for boolean coverage flags, and empty `requirement_assessments` rejection on `ready_for_synthesis` | `AGOUT-T04` PASS |
| **P5** | Nested dicts/lists mutable on frozen R4.1 models | `res.retrieval_assessment.component_statuses["vector"] = "MUTATED_BY_AGENT"` mutated in-place | Added `_freeze_value()` / `_thaw_value()` (`MappingProxyType` + tuples via `@field_validator(..., mode="after")` and `@field_serializer`) across nested structures plus `CanonicalAgentInput.isolated_copy()` | `AGOUT-T05` PASS (`TypeError` / `AttributeError` raised on mutation; JSON dump/copy preserved) |
| **P6** | Quarantine arrival order & silent source conflict handling | Conflicting duplicate sources silently kept first copy; quarantine/link merge logic needed deterministic order invariance | Added pre-insertion `eid in quarantined_ev_ids_excluded` guard, non-conflicting link/polarity merging on matching duplicates, and conflicting source exclusion (`conflicting_duplicate_identity`) | `AGOUT-T06` PASS |
| **P7** | Prompt-redaction telemetry and full model-visible token estimation missing | Secrets redacted from prompt blocks without tracking IDs or full prompt token total | Added `redacted_evidence_ids`, `redacted_claim_ids`, `redacted_chunk_ids`, and full `estimated_total_model_visible_tokens` (over notice, query, blocks, claims, cautions, and qualifications) on `ModelVisibleContext` | `AGOUT-T07` & `AGOUT-T08` PASS |
