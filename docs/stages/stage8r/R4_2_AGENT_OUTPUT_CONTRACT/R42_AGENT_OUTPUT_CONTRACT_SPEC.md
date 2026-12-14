# R42 Canonical Specialist Agent Output Contract Specification

**Contract Identifier:** `r4.2_canonical_agent_output_v1`  
**Modules:** `src/models/agent_output.py`, `src/agents/output_validator.py`  
**Public Exports:** `src/models/__init__.py`, `src/models/agent.py`, `src/agents/__init__.py`

---

## 1. Architectural Separation (Untrusted Draft vs. Validated Output)

R4.2 enforces a strict two-stage boundary between unverified LLM JSON generation and downstream multi-agent / Decision Mediator / symbolic verification consumers:

1. **`SpecialistDraftOutput` (`_StrictDraftModel`)** — untrusted structured output schema passed directly to `OpenAICompatibleLLMProvider.generate_structured(..., strict_validation=True)`:
   - Forbids extra keys (`ConfigDict(extra="forbid")`).
   - Uses `Annotated[EnumType, _strict_enum_str(EnumType)]` `BeforeValidator` wrappers so `model_validate(json.loads(content), strict=True)` accepts valid JSON enum strings (`"grounded_synthesis"`, etc.) while rejecting invalid values and non-string types, and preserving standard JSON Schema `$defs` enums.
   - Uses `mode="before"` numeric validation on `model_confidence` and `DraftSourceCitation.page_number` to reject booleans (`True`/`False`), `NaN`, `Infinity`, and out-of-range values prior to numeric coercion.
2. **`CanonicalAgentOutput` (`_StrictContractModel`)** — validated, deeply immutable output produced ONLY by `AgentOutputValidator` / `validate_agent_output`, `build_deterministic_abstention_output`, or `build_inference_failure_output`:
   - Preserves deep runtime immutability (`MappingProxyType` + `tuple`) via `_freeze_value()` / `_thaw_value()`, JSON compatibility via `@field_serializer`, and `isolated_copy()`.
   - Preserves R4.1 `KnownOperationalLimitations`, provenance `NormalizedPageReference` objects, structured `ValidatedInformationGap`, `ValidatedConflictNote`, and sanitized `internal_diagnostics`.

---

## 2. Canonical Enumerations

- **`AgentResponseStatus`:** `grounded_synthesis`, `qualified_synthesis`, `insufficient_evidence`, `unresolved_conflict`, `service_degraded`, `contract_incompatible`, `inference_failed`
- **`AssertionKind`:** `affirmative_grounded`, `qualified_observation`, `negative_refutation`, `conflict_report`, `unverified_gap_note`
- **`FinancialAssertionStatus`:** `not_applicable`, `verified_approved`, `proposed_or_estimated_only`, `unverified_from_funds_edge`, `contradicted_or_disputed`, `insufficient_financial_evidence`
- **`PolicyAssertionStatus`:** `not_applicable`, `verified_compliant`, `conditionally_applicable`, `unverified_from_policy_edge`, `non_compliant_or_conflicted`, `insufficient_policy_evidence`
- **`GapType`:** `missing_mandatory_requirement`, `insufficient_evidence`, `omitted_by_token_budget`, `scope_or_temporal_mismatch`, `unresolved_conflict`, `service_or_retrieval_degradation`, `policy_or_financial_unverified`, `deferred_ontology_entity`

---

## 3. Honesty & Anti-Overclaim Invariants

Enforced by `@model_validator(mode="after")` on `OutputValidationMetadata` and `UncalibratedModelConfidence`:
- `OutputValidationMetadata.semantic_entailment_verified == False` (schema/provenance checks are not semantic entailment)
- `OutputValidationMetadata.symbolic_verification_completed == False` (reserved for R4.3)
- `OutputValidationMetadata.domain_validated == False`
- `UncalibratedModelConfidence.is_calibrated_probability == False`

Legacy `Recommendation` and `AgentResult` dataclasses in `src/models/agent.py` remain untouched for backward compatibility with existing consumers and `tests/test_models.py`.
