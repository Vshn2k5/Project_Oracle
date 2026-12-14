# R43 Specialist Development Interface Guide

This guide documents the authorized public integration boundary for future specialist implementations without creating separate per-agent LLM checkpoints or duplicating adapters/validators.

---

## 1. Authorized Public Imports

All specialist implementations must import shared types and validation helpers cleanly from `src.agents` (or `src.models`):

```python
from src.agents import (
    CanonicalAgentInput,
    CanonicalAgentOutput,
    ReasoningEligibility,
    SpecialistDraftOutput,
    SpecialistProfile,
    SpecialistRole,
    build_deterministic_abstention_output,
    build_inference_failure_output,
    get_specialist_profile,
    validate_agent_output,
)
from src.extraction.llm import LLMProviderError, OpenAICompatibleLLMProvider
```

---

## 2. Standard 8-Step Future Specialist Execution Pattern

1. **Receive Validated Input:** Accept a `CanonicalAgentInput` constructed via `adapt_retrieval_to_agent_input(...)` (`constructed_via_adapter == True`).
2. **Inspect Eligibility:** Check `agent_input.eligibility_decision.eligibility` and `.diagnostic_only`, plus load role constraints via `profile = get_specialist_profile(agent_input.request.specialist_role)`.
3. **Deterministic Short-Circuit:** When `agent_input.eligibility_decision.diagnostic_only` is `True`, return `build_deterministic_abstention_output(agent_input)` immediately without calling an LLM.
4. **Construct Role-Specific Prompt:** Frame the prompt using ONLY `agent_input.model_visible_context` (`evidence_data_notice`, `serialized_evidence_blocks` / `serialized_chunk_blocks`, `claim_summaries`, `relationship_cautions`, `required_qualifications`, `missing_requirements`) and `profile` exclusions/prohibited fabrications.
5. **Final Complete-Prompt Budget Check:** Confirm total prompt + `SpecialistDraftOutput` JSON schema overhead fits within the shared provider's token budget (`compute_output_token_budget()`).
6. **Invoke Shared Provider Resource Policy:** Execute `provider.generate_structured(..., SpecialistDraftOutput, strict_validation=True)` using ONE shared `OpenAICompatibleLLMProvider` configuration and coordinated concurrency budget (no independent checkpoint per specialist).
7. **Deterministic Validation:** Validate the returned `StructuredGenerationResult[SpecialistDraftOutput]` through `validate_agent_output(agent_input, result)` checking `VerificationStages`, provenance, claim-evidence pairs, quotation integrity, clause-level financial/policy negations, and ceiling bounds.
8. **Fail Explicitly on Inference Errors:** Catch `LLMProviderError` (or incomplete `VerificationStages`) and return `build_inference_failure_output(agent_input, ...)` — never converting provider errors into fake `INSUFFICIENT_EVIDENCE` or empty `GROUNDED_SYNTHESIS`.
