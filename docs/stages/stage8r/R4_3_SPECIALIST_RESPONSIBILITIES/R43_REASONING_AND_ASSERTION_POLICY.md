# R43 Shared and Role-Specific Reasoning and Assertion Policy

**Enforcing Layers:** `GraphRAGAgentInputAdapter` (R4.1 + R4.2/R4.3 fixes), `AgentOutputValidator` (R4.2 + R4.3 fixes), `SPECIALIST_PROFILES` (`src/models/specialist_profiles.py`)

---

## 1. Unified Response Matrix Across All 10 Operational States

| Condition / State | Input `ReasoningEligibility` / Signal | Required Specialist Behavior | Output `AgentResponseStatus` |
|---|---|---|---|
| **Grounded Synthesis** | `GROUNDED_SYNTHESIS` | Invoke LLM with `SpecialistDraftOutput` + role profile constraints; validate via `AgentOutputValidator`; allow `affirmative_grounded` & recommendations strictly bound to `SUPPORTS` claim-evidence pairs | `grounded_synthesis` (or downgraded if validation rejects items) |
| **Qualified Synthesis Only** | `QUALIFIED_SYNTHESIS_ONLY` | Never exceed `qualified_synthesis`; propagate all input `downgrade_reasons`, `missing_requirements`, & `omitted_evidence_notice`; downgrade `AFFIRMATIVE_GROUNDED` -> `QUALIFIED_OBSERVATION`; allow `NEGATIVE_REFUTATION` only when `CONTRADICTS` polarity exists | `qualified_synthesis` |
| **Insufficient Evidence** | `INSUFFICIENT_EVIDENCE` | **Short-circuit without LLM call** via `build_deterministic_abstention_output()`; zero recommendations; preserve `ValidatedInformationGap` items; never convert absence into negative proof | `insufficient_evidence` |
| **Unresolved Conflict** | `UNRESOLVED_CONFLICT` | **Short-circuit without LLM call**; preserve competing positions in `conflicts` (`conflicting_claim_ids`, `conflicting_evidence_ids`); zero recommendations | `unresolved_conflict` |
| **Service Degradation** | `SERVICE_DEGRADED` | **Short-circuit without LLM call**; report database/retrieval outage cleanly (`SERVICE_OR_RETRIEVAL_DEGRADATION`); never treat outage as zero evidence | `service_degraded` |
| **Contract Incompatibility** | `CONTRACT_INCOMPATIBLE` | **Short-circuit without LLM call**; reject diagnostic-only contradictions safely | `contract_incompatible` |
| **Provider / Inference Failure** | `LLMProviderError` or incomplete `VerificationStages` | Emit `build_inference_failure_output()` with secret- & path-sanitized diagnostics (`deterministic_validator_passed=False`); never allow model JSON to self-declare `inference_failed` | `inference_failed` (reserved for app layer only) |
| **Invalid Generated Output** | Schema failure or total finding/rec rejection | Reject malformed/ungrounded items; replace untrusted `draft.summary` via `_build_conservative_retained_summary()`; downgrade all-rejected drafts to `insufficient_evidence` | `insufficient_evidence` |
| **Missing Mandatory Evidence** | `missing_mandatory_evidence_ids` or `invalidated_after_filtering` | Input eligibility enforces `INSUFFICIENT_EVIDENCE`; short-circuit abstention | `insufficient_evidence` |
| **Mandatory Evidence Omitted by Token Capacity** | `omitted_mandatory_evidence_ids` or `chunk_omitted_ids` emptying visible support | Input eligibility enforces `INSUFFICIENT_EVIDENCE`; short-circuit abstention + `OMITTED_BY_TOKEN_BUDGET` gap | `insufficient_evidence` |

---

## 2. Shared Confidence & Negation Invariants

1. `UncalibratedModelConfidence.is_calibrated_probability` is hardcoded `False` via validator — never treated as flood risk or factual likelihood.
2. Text-only observations without claim-polarity links are allowed ONLY as `QUALIFIED_OBSERVATION` capped at `qualified_synthesis`, never as `AFFIRMATIVE_GROUNDED` or recommendations.
3. Unauthenticated/unverified quotations, cross-chunk citation mismatches, negated approvals (`"not yet been approved"`), negated compliance (`"not compliant"`), and bare `FUNDS`/`REGULATES` claims are deterministically rejected.
