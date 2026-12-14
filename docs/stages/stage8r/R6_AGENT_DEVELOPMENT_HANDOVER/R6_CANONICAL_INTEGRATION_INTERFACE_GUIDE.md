# Project Oracle — R6 Canonical Integration Interface Guide

**Purpose:** Single authoritative code-level reference for Stage 9 and Stage 10 developers. Every module path, contract version, enum member, class field, and function signature below was verified directly against `D:\Project_new\Project` on `Python 3.13.14`.  
**Constraint:** Do **NOT** invent new public interfaces during handover. Stage 9 runtime wrappers described in Section 6 are planned future code, not yet implemented.

---

## 1. Authoritative Import Paths & Contract Versions

### Primary Agent Package Exports (`src.agents`)
Import from **`src.agents`** (`src/agents/__init__.py`) whenever building Stage 9/10 runtime or tests:

- **Input Contract (`src/models/agent_input.py`):**
  - `AGENT_INPUT_CONTRACT_VERSION = "r4.1_canonical_agent_input_v1"`
  - `SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS = ("r4.1_canonical_agent_input_v1", "r4.1_canonical_agent_input_v1.1")`
  - Enums: `SpecialistRole`, `ReasoningEligibility`, `PageStatus`, `EvidencePolarity`, `ClaimAssertionPermission`
  - Error: `AgentInputContractError`
  - Models: `CanonicalAgentInput`, `AgentRequestContext`, `NormalizedPageReference`, `AgentChunkRecord`, `AgentEntityRecord`, `AgentRelationshipRecord`, `ClaimEvidenceLink`, `AgentClaimRecord`, `AgentEvidenceRecord`, `AgentSourceRecord`, `RequirementCoverageItem`, `RetrievalAssessmentSummary`, `ReasoningEligibilityDecision`, `ResourceBudgetSummary`, `ModelVisibleContext`, `KnownOperationalLimitations`
  - Adapter: `GraphRAGAgentInputAdapter`, `adapt_retrieval_to_agent_input`, `normalize_page_reference`
- **Output Contract (`src/models/agent_output.py`):**
  - `AGENT_OUTPUT_CONTRACT_VERSION = "r4.2_canonical_agent_output_v1"`
  - `SUPPORTED_AGENT_OUTPUT_CONTRACT_VERSIONS = ("r4.2_canonical_agent_output_v1",)`
  - Enums: `AgentResponseStatus`, `AssertionKind`, `FinancialAssertionStatus`, `PolicyAssertionStatus`, `GapType`
  - Error: `AgentOutputValidationError`
  - Untrusted Draft Schema (pass to LLM structured generation): `SpecialistDraftOutput`, `DraftFinding`, `DraftRecommendation`, `DraftSourceCitation`, `DraftInformationGap`, `DraftConflictNote`
  - Validated Immutable Output Models: `CanonicalAgentOutput`, `ValidatedFinding`, `ValidatedRecommendation`, `ValidatedSourceCitation`, `ValidatedInformationGap`, `ValidatedConflictNote`, `UncalibratedModelConfidence`, `OutputValidationMetadata`
  - Validator & Builders: `AgentOutputValidator`, `validate_agent_output`, `build_deterministic_abstention_output`, `build_inference_failure_output`
- **Specialist Profiles (`src/models/specialist_profiles.py`):**
  - `SPECIALIST_PROFILE_CONTRACT_VERSION = "r4.3_specialist_profiles_v1"`
  - `SUPPORTED_SPECIALIST_PROFILE_VERSIONS = ("r4.3_specialist_profiles_v1",)`
  - Types & Registry: `SpecialistProfile`, `InterAgentDependency`, `DeterministicAcceptanceGate`, `SPECIALIST_PROFILES`, `SPECIALIST_DEPENDENCIES`, `DETERMINISTIC_ACCEPTANCE_GATES`, `get_specialist_profile`, `list_specialist_profiles`
- **Legacy Compatibility Models (`src/models/agent.py`):**
  - `AgentResult`, `Recommendation` (dataclasses retained for early API/pipeline compatibility; Stage 9/10 agent development must produce `CanonicalAgentOutput`).

### Supporting Infrastructure Imports
- **Settings (`src/config/settings.py`):** `Settings`, `Settings.from_environment()`
- **LLM Provider (`src/extraction/llm.py`):** `create_llm_provider`, `LLMProvider`, `OpenAICompatibleLLMProvider`, `GoogleGenAIProvider`, `StructuredGenerationResult`, `LLMCompletionResult`, `VerificationStages`, `LLMFailureCategory`, `LLMProviderError`, `TokenBudgetReport`, `ModelMetadata`, `ConcurrencySnapshot`, `LLMUsage`
- **Ontology (`src/extraction/ontology.py`):** `VOCABULARY_CONTRACT_VERSION = "r2.1_canonical_entity_vocabulary_v1"`, `RELATIONSHIP_CONTRACT_VERSION = "r2.2_canonical_relationship_contract_v1"`, `ENTITY_TYPES`, `RELATIONSHIP_TYPES`, deferred candidates `Organization`, `NaturalFeature`, `WeatherEvent`
- **Retrieval & Applicability (`src/retrieval/pipeline.py`, `src/retrieval/applicability.py`):** `RetrievalPipeline`, `APPLICABILITY_CONTRACT_VERSION = "r1.3_contextual_applicability_v1"`, `extract_query_requirements`, `assess_evidence_coverage`
- **Offline Fixture Loader (`tests/fixtures/agent_evaluation_loader.py`):** `load_all_r52_fixtures`, `load_fixture_bank`, `build_canonical_input_from_fixture`, `load_r51_live_captures`, `load_r51_canonical_inputs`, `load_r51_budget_variants`, `replay_r51_capture_offline`, `normalize_retrieval_envelope`, `reconcile_applicability_contract_version`

---

## 2. Exact Public Function & Method Signatures

```python
# src/agents/input_adapter.py
def adapt_retrieval_to_agent_input(
    retrieval_payload: RetrievedContext | Mapping[str, Any] | Any,
    *,
    specialist_role: SpecialistRole | str,
    request_id: str | None = None,
    mandatory_evidence_ids: Sequence[str] = (),
    max_evidence_tokens: int = 1200,
    chars_per_token: float = 3.2,
    per_item_overhead_tokens: int = 12,
    include_evidence_metadata: bool = False,
    include_evidence_metadata_keys: Sequence[str] | None = None,
    role_focus_parameters: Mapping[str, Any] | None = None,
    allow_diagnostic_only_output: bool = True,
) -> CanonicalAgentInput: ...

# src/agents/output_validator.py
def validate_agent_output(
    agent_input: CanonicalAgentInput,
    draft_or_result: SpecialistDraftOutput | StructuredGenerationResult[SpecialistDraftOutput] | Mapping[str, Any],
    *,
    strict_reject_on_violation: bool = False,
) -> CanonicalAgentOutput: ...

def build_deterministic_abstention_output(
    agent_input: CanonicalAgentInput,
    *,
    summary: str | None = None,
    additional_warnings: Sequence[str] = (),
    original_proposed_status: AgentResponseStatus | None = None,
    violations_detected: Sequence[str] = (),
    provider_verification: Mapping[str, Any] | None = None,
) -> CanonicalAgentOutput: ...

def build_inference_failure_output(
    agent_input: CanonicalAgentInput,
    *,
    error_code: str,
    error_message: str,
    provider_verification: Mapping[str, Any] | None = None,
) -> CanonicalAgentOutput: ...

# src/models/specialist_profiles.py
def get_specialist_profile(role: SpecialistRole | str) -> SpecialistProfile: ...
def list_specialist_profiles() -> tuple[SpecialistProfile, ...]: ...

# src/extraction/llm.py
def create_llm_provider(settings: Settings) -> LLMProvider: ...

# Key methods on OpenAICompatibleLLMProvider:
#   discover_model_metadata(self, *, force_refresh: bool = False) -> ModelMetadata
#   count_prompt_tokens(self, messages: Sequence[dict[str, str]], *, chat_template_kwargs: dict[str, Any] | None = None) -> tuple[int | None, int | None]
#   compute_output_token_budget(self, messages: Sequence[dict[str, str]], *, requested_max_tokens: int | None = None, min_output_tokens: int | None = None, json_schema: dict[str, Any] | None = None, chat_template_kwargs: dict[str, Any] | None = None) -> dict[str, Any]
#   generate_structured(self, messages: Sequence[dict[str, str]], schema: Type[T], *, temperature: float | None = None, max_tokens: int | None = None, min_output_tokens: int | None = None, schema_name: str | None = None, chat_template_kwargs: dict[str, Any] | None = None, request_metadata: dict[str, Any] | None = None, max_retries_override: int | None = None, retry_messages_builder: Callable[[int, str], Sequence[dict[str, str]]] | None = None, strict_validation: bool = True) -> StructuredGenerationResult[T]
#   cache_fingerprint_dict(self) -> dict[str, Any]
#   get_concurrency_snapshot(self) -> ConcurrencySnapshot
#   close(self, *, wait_for_active_seconds: float = 5.0) -> None

# src/retrieval/pipeline.py & src/retrieval/applicability.py
#   RetrievalPipeline.retrieve(self, query: str, top_k: int = 10, *, vector_threshold: float | None = None, keyword_threshold: float | None = None) -> RetrievedContext
#   extract_query_requirements(query: QueryAnalysis) -> QueryRequirements
#   assess_evidence_coverage(query: QueryAnalysis, *, chunks: Sequence[RetrievedChunk], entities: Sequence[Mapping[str, Any]], claims: Sequence[Mapping[str, Any]], evidence: Sequence[Mapping[str, Any]], sources: Sequence[Mapping[str, Any]], context_metadata: Mapping[str, Any], component_statuses: Mapping[str, str], vector_threshold: float = 0.62, had_retriever_errors: bool = False, all_db_failed: bool = False) -> EvidenceCoverageAssessment
```

---

## 3. Canonical Data Contracts & Schema Summaries

### 3.1 Supported SpecialistRole Identifiers (`5` Domain Roles; Mediator Excluded)
1. `risk_analysis` (`SpecialistRole.RISK_ANALYSIS`)
2. `infrastructure_planning` (`SpecialistRole.INFRASTRUCTURE_PLANNING`)
3. `budget_prioritization` (`SpecialistRole.BUDGET_PRIORITIZATION`)
4. `policy_compliance` (`SpecialistRole.POLICY_COMPLIANCE`)
5. `mitigation_preparedness` (`SpecialistRole.MITIGATION_PREPAREDNESS`)

*(The `Decision Mediator` is a Stage 12 downstream synthesizer, NOT a `SpecialistRole`.)*

### 3.2 `CanonicalAgentInput` Structure (`src/models/agent_input.py`)
- **`request` (`AgentRequestContext`):** `contract_version`, `request_id`, `specialist_role`, `query`, optional `normalized_query`, `retrieval_timestamp_utc`, optional focus filters (`role_focus_parameters`), `allow_diagnostic_only_output`.
- **Graph & Retrieval Collections:** `chunks`, `entities`, `relationships`, `claims`, `evidence`, `sources` (using sanitized `AgentSourceRecord` with **no** filesystem `source_path` exposed).
- **`retrieval_assessment` (`RetrievalAssessmentSummary`):** `coverage_status`, `conclusion_readiness`, `recommended_retrieval_status`, `requirement_assessments`, `missing_requirements`, `potential_conflict_detected`, `ambiguity_preserved`, `component_degraded`, `quarantined_chunk_ids`, `conflicting_evidence_ids`, `upstream_omitted_evidence_ids`.
- **`eligibility_decision` (`ReasoningEligibilityDecision`):** Enforces a strict boolean invariant matrix for the 6 `ReasoningEligibility` states:
  - `grounded_synthesis`: `permits_grounded=True, permits_qualified=True, requires_qualification=False, diagnostic_only=False, contract_consistent=True`
  - `qualified_synthesis_only`: `permits_grounded=False, permits_qualified=True, requires_qualification=True, diagnostic_only=False, contract_consistent=True`
  - `insufficient_evidence`: `permits_grounded=False, permits_qualified=False, requires_qualification=True, diagnostic_only=True, contract_consistent=True`
  - `unresolved_conflict`: `permits_grounded=False, permits_qualified=False, requires_qualification=True, diagnostic_only=True, contract_consistent=True`
  - `service_degraded`: `permits_grounded=False, permits_qualified=False, requires_qualification=True, diagnostic_only=True, contract_consistent=True`
  - `contract_incompatible`: `permits_grounded=False, permits_qualified=False, requires_qualification=True, diagnostic_only=True, contract_consistent=False`
- **`resource_budget` (`ResourceBudgetSummary`):** `max_evidence_tokens`, `estimated_tokens_used`, `retained_evidence_ids`, `omitted_evidence_ids`, `omitted_chunk_ids`, `exact_tokenization_required=True`.
- **`model_visible_context` (`ModelVisibleContext`):** Prompt-safe serialized blocks (`serialized_evidence_blocks`, `serialized_chunk_blocks`, `claim_summaries`, `relationship_cautions`, `required_qualifications`, `missing_requirements`, `omitted_evidence_notice`, `redacted_*_ids`). **Stage 9/10 prompts must read ONLY from `model_visible_context` (never directly from `internal_diagnostics` or unretained records).**
- **`operational_limitations` (`KnownOperationalLimitations`):** Carries `financial_funds_caution`, `policy_compliance_caution`, `deferred_entity_categories`, `polarity_backfill_pending`, `corpus_and_cardinality_pending`, `live_qwen_inference_pending`.
- **`constructed_via_adapter` (`bool`):** `True` when produced by `GraphRAGAgentInputAdapter`.

### 3.3 `SpecialistDraftOutput` vs. `CanonicalAgentOutput` (`src/models/agent_output.py`)
- **`SpecialistDraftOutput` (strict LLM schema):** `proposed_status` (`AgentResponseStatus`), non-blank `summary`, `findings` (`DraftFinding`), `recommendations` (`DraftRecommendation`), `qualifications`, `information_gaps` (`DraftInformationGap`), `conflicts` (`DraftConflictNote`), optional `model_confidence` in `[0.0, 1.0]`, optional `confidence_rationale`.
- **`CanonicalAgentOutput` (validated output):** Immutable output returned after `validate_agent_output(...)` or deterministic abstention/failure builders. Adds `request_id`, `specialist_role`, `input_eligibility`, `response_status`, `uncalibrated_confidence` (`is_calibrated_probability=False`), `validation_metadata` (`OutputValidationMetadata`), `operational_limitations`, and `internal_diagnostics`.

---

## 4. Provider Execution & Verification Contract (`OpenAICompatibleLLMProvider`)

Every call to `generate_structured(..., schema=SpecialistDraftOutput)` populates `StructuredGenerationResult`:
1. **`VerificationStages`:**
   - `transport_ok`: HTTP transport & endpoint availability succeeded.
   - `inference_ok`: Completion received without non-retryable finish errors / thinking leakage.
   - `json_parsed`: Raw model content extracted cleanly as valid JSON.
   - `schema_valid`: `SpecialistDraftOutput` Pydantic validation (`strict=True` when enabled) passed.
   - `domain_validated`: **Remains `False` at provider level** (`OpenAICompatibleLLMProvider` proves schema syntax only, NEVER evidence grounding; `AgentOutputValidator` executes deterministic citation/polarity checks, and `validation_metadata.semantic_entailment_verified`, `symbolic_verification_completed`, and `domain_validated` remain `False`).
2. **Structured Errors (`LLMProviderError` + `LLMFailureCategory`):** `CONFIGURATION_ERROR`, `TRANSPORT_ERROR`, `ENDPOINT_UNAVAILABLE`, `TIMEOUT_ERROR`, `HTTP_ERROR`, `AUTHENTICATION_ERROR`, `RATE_LIMIT_ERROR`, `INVALID_REQUEST_ERROR`, `TRANSIENT_SERVER_ERROR`, `MODEL_NOT_FOUND`, `CONTEXT_WINDOW_INSUFFICIENT`, `TRUNCATED_OUTPUT`, `UNEXPECTED_FINISH_REASON`, `EMPTY_RESPONSE`, `THINKING_LEAKAGE`, `INVALID_JSON`, `SCHEMA_VALIDATION_ERROR`, `UNEXPECTED_RESPONSE_STRUCTURE`, `EXHAUSTED_RETRIES`, `PROVIDER_ERROR`.

---

## 5. Known Trust-Boundary & Scope Limitations (Preserved from R4.2 / R5.2-F)

1. **Direct Model Construction Bypass:** While `validate_agent_output()` sets `validation_metadata.constructed_via_validator = True` and `adapt_retrieval_to_agent_input()` sets `constructed_via_adapter = True`, Python/Pydantic cannot physically block callers from manually calling `CanonicalAgentOutput(...)` or mutating inputs via `model_copy`. Stage 9 orchestration and Stage 11–13 consumers should reject artifacts lacking `constructed_via_adapter == True` and `validation_metadata.constructed_via_validator == True`.
2. **Free-Text Summary Integrity:** If all findings/recommendations are clean and status is not downgraded, `AgentOutputValidator` sanitizes and preserves `draft.summary` — **deterministic checks do not prove semantic entailment of prose summaries against citations**. Whenever *any* finding/recommendation is rejected or status is downgraded (`status_downgraded`), `AgentOutputValidator` discards `draft.summary` (storing it under `internal_diagnostics["untrusted_draft_summary_discarded"]`) and substitutes a conservative template summary.
3. **Complete Prompt Token Budgeting (`resource_budget` vs Full Prompt):** `adapt_retrieval_to_agent_input` estimates evidence tokens heuristically (`chars_per_token=3.2`, `exact_tokenization_required=True`) **without** counting specialist system instructions, JSON schema grammar tokens, or chat-template overhead. Stage 9 **must** measure the *complete* serialized message payload via `provider.count_prompt_tokens(...)` and `provider.compute_output_token_budget(...)` before invoking inference.
4. **General Semantic Entailment Limits:** `AgentOutputValidator` guarantees citation existence, claim-polarity compatibility, verbatim/redacted quote alignment, and financial/policy edge guardrails (`_has_unnegated_financial_approval`, `_has_unnegated_policy_compliance`), NOT full natural-language logical entailment. Stage 13 will add symbolic rule verification.

---

## 6. Authoritative 11-Step Execution Blueprint for Stage 9 (NOT Implemented in R6)

Future Stage 9 reusable runner (`run_specialist_agent(agent_input, *, provider, ...)` or equivalent) **must** follow this exact 11-step sequence using existing public APIs:

1. **Receive Authoritative Canonical Input:** Accept `CanonicalAgentInput` (require `agent_input.constructed_via_adapter is True`; optionally create `agent_input.isolated_copy()`).
2. **Confirm Role & Contract Compatibility:** Validate `agent_input.request.contract_version in SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS` and resolve `profile = get_specialist_profile(agent_input.request.specialist_role)`. Return `build_deterministic_abstention_output(...)` or `CONTRACT_INCOMPATIBLE` handling if incompatible.
3. **Check Reasoning Eligibility:** Inspect `agent_input.eligibility_decision.eligibility` against blocked states (`INSUFFICIENT_EVIDENCE`, `UNRESOLVED_CONFLICT`, `SERVICE_DEGRADED`, `CONTRACT_INCOMPATIBLE`).
4. **Return Deterministic Abstention When Required:** If blocked (i.e., `not eligibility_decision.permits_grounded_synthesis and not eligibility_decision.permits_qualified_synthesis`), return **`build_deterministic_abstention_output(agent_input)`** immediately with **zero LLM calls**.
5. **Construct Role-Specific Prompt Using Authorized Model-Visible Data:** Assemble system + user `messages: list[dict[str, str]]` strictly from `profile` rules (`objective`, `role_specific_reasoning_constraints`, `prohibited_fabrications`, `abstention_conditions`, guardrail notices) and `agent_input.model_visible_context` (`query`, `serialized_evidence_blocks` / `serialized_chunk_blocks`, `claim_summaries`, `relationship_cautions`, `required_qualifications`, `missing_requirements`, `omitted_evidence_notice`) + `agent_input.operational_limitations`.
6. **Measure Complete Prompt Against Actual Model Context Limit:** Call `provider.count_prompt_tokens(messages, ...)` and `provider.compute_output_token_budget(messages, ...)` (accounting for `max_model_len`, e.g., `2048` on Qwen, plus JSON schema/output reserve). If context overflows, re-adapt with tighter `max_evidence_tokens` (mandatory-first) or fail cleanly with `CONTEXT_WINDOW_INSUFFICIENT`.
7. **Invoke Shared Provider:** Call `result = provider.generate_structured(messages, SpecialistDraftOutput, ...)`, catching `LLMProviderError` cleanly.
8. **Check Actual Provider Verification Stages:** Confirm `result.verification.transport_ok`, `inference_ok`, `json_parsed`, and `schema_valid` are all `True`. Note `result.verification.domain_validated` stays `False` until validator/domain stages run.
9. **Parse & Inspect Draft Output:** Extract `result.parsed` (`SpecialistDraftOutput`), attaching `provider_metadata` / `VerificationStages` summary into `provider_verification` dict without exposing credentials.
10. **Execute Deterministic `AgentOutputValidator`:** Call `validate_agent_output(agent_input, result)` (passing the `StructuredGenerationResult` directly preserves `provider_verification` automatically). Apply role-specific deterministic checks (e.g., deterministic financial arithmetic for `budget_prioritization` in Stage 10).
11. **Return `CanonicalAgentOutput` or Typed Failure:** Return the validated `CanonicalAgentOutput`; on `LLMProviderError`, contract failure, or stage failure, return **`build_inference_failure_output(agent_input, error_code=..., error_message=..., provider_verification=...)`** rather than crashing the coordinator or emitting unvalidated text.
