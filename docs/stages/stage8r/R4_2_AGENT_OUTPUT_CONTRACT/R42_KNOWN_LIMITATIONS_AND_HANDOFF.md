# R42 Known Limitations and Handoff Notes

**Next Authorized Stage:** R4.3 — Specialist Prompt/Agent Layer or Symbolic Verification Integration (NOT started in this session)

---

## 1. Explicit Technical Limitations Preserved in R4.2

1. **No Semantic Entailment or NLI Verification:** `AgentOutputValidator` verifies structural schema, provenance IDs/pages, claim-polarity compatibility, and deterministic Phase J keyword/edge guardrails. It sets `semantic_entailment_verified=False` and `domain_validated=False`; a finding citing valid evidence can still misparaphrase prose unless verified by downstream symbolic/entailment checks.
2. **Symbolic Verification Not Yet Implemented:** `symbolic_verification_completed=False` is strictly enforced on every `CanonicalAgentOutput`.
3. **Model Confidence is Uncalibrated:** `UncalibratedModelConfidence.is_calibrated_probability` is locked to `False`.
4. **Live Qwen Inference Pending:** R4.2 structured-output round-trips were validated using `_ScriptedOpenAIServer` against the real `OpenAICompatibleLLMProvider` implementation; live Qwen 3.5-9B validation remains `BLOCKED / PENDING`.
5. **Project-Wide Knowledge Graph Obligations Preserved:** `KnownOperationalLimitations` continues carrying `polarity_backfill_pending=True`, `corpus_and_cardinality_pending=True`, `live_qwen_inference_pending=True`, and deferred ontology categories (`Organization`, `NaturalFeature`, `WeatherEvent`).

---

## 2. Clean Handoff Contract for Downstream Developers

- Downstream specialist agents must request structured output using `SpecialistDraftOutput` via `OpenAICompatibleLLMProvider.generate_structured(..., SpecialistDraftOutput, strict_validation=True)`.
- When `agent_input.eligibility_decision.diagnostic_only` is `True`, specialist agents should short-circuit with `build_deterministic_abstention_output(agent_input)` without spending an LLM call.
- On provider/transport exceptions (`LLMProviderError`), callers must emit `build_inference_failure_output(agent_input, ...)` rather than fabricating empty/insufficient findings.
- All completed LLM drafts must pass through `validate_agent_output(agent_input, draft_or_result)` before reaching any orchestrator, debate loop, Decision Mediator, or API serializer.
