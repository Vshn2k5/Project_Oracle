# R4.2 Output Contract Dependency Note

**Purpose:** Document the downstream obligations that R4.2 (Specialist Agent Output Contract) must satisfy cleanly when consuming `CanonicalAgentInput` (`r4.1_canonical_agent_input_v1`), without implementing R4.2 during R4.1.

---

## 1. Mandatory Requirements for R4.2 Specialist Outputs

1. **Eligibility Obedience:**
   - When `eligibility_decision.eligibility` is `insufficient_evidence`, `unresolved_conflict`, `service_degraded`, or `contract_incompatible`, the specialist output contract MUST represent an explicit abstention, conflict-preservation, or degraded-service response rather than fabricating grounded conclusions.
   - When `eligibility_decision.eligibility == qualified_synthesis_only`, recommendations MUST carry explicit qualification notices corresponding to `model_visible_context.required_qualifications` and `omitted_evidence_notice`.
2. **Exact Evidence & Claim Binding:**
   - Any cited `evidence_id` or `claim_id` in R4.2 outputs MUST resolve back to `CanonicalAgentInput.evidence` / `CanonicalAgentInput.claims` (never referencing omitted, missing, quarantined, or fabricated IDs).
   - Outputs must preserve claim-specific polarity (`supports`, `contradicts`, `uncertain`) rather than collapsing contradictory claims.
3. **Unknown-Page Citation Discipline:**
   - Any source citation emitted by an R4.2 schema must accept `"Page unknown"` / `page_number=None` cleanly whenever `NormalizedPageReference.page_number is None` and preserve `page_number >= 1` verbatim.
4. **Relationship Caution Reflection:**
   - Budget outputs citing `FUNDS` edges and Policy outputs citing `REGULATES`/`APPLIES_TO` edges must explicitly distinguish graph association from confirmed budget approval or regulatory compliance.
5. **Pre-Inference Tokenization & Shared Provider Reuse:**
   - Every assembled specialist prompt using `model_visible_context` MUST pass `OpenAICompatibleLLMProvider.generate_structured(..., strict_validation=True)` with `compute_output_token_budget()` (`POST /tokenize` when live Qwen is connected) and shared single-instance concurrency control (`max_concurrent_requests=1` for Tesla T4).
6. **Separation from Model Self-Confidence & Truth:**
   - Existing `AgentResult` (`src/models/agent.py`) has legacy `confidence: float` without explicit calibration disclaimers or reasoning-eligibility status fields; R4.2 should either extend or introduce strict versioned specialist output schemas rather than silently relaxing `Recommendation`/`AgentResult` invariants.
