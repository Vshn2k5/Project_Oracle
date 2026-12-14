# R4.1 Serialization & Token Budget Contract

---

## 1. Integration with R3.1 Evidence Packing (`llm.py`)

`GraphRAGAgentInputAdapter` directly reuses `EvidenceBudgetItem`, `serialize_evidence_item_for_prompt()`, and `plan_evidence_token_budget()` from [src/extraction/llm.py](file:///D:/Project_new/Project/src/extraction/llm.py) — zero duplicate packers or competing tokenizers are introduced.

### Deterministic Adapter Packing Policy
1. Validate requested `mandatory_evidence_ids` against safe-identifier rules (`_UNSAFE_ID_CHARS_RE` blocks `\x00-\x1f`, `\x7f`, `|`, `[`, `]` to keep serialized evidence headers unambiguous).
2. Compute `missing_mandatory_evidence_ids` BEFORE packing by identifying requested mandatory IDs absent from valid non-quarantined evidence.
3. **Mandatory Prioritization Policy (`mandatory_first_preserving_relative_order`):** Present mandatory items are ordered ahead of optional evidence items (preserving relative rank within each group) before invoking `plan_evidence_token_budget()`.
4. Call `plan_evidence_token_budget()` with normalized page numbers (`None` for sentinels `-1` / `0`, positive int `>= 1` untouched) and `include_metadata=include_evidence_metadata` (default `False` so unbudgeted `metadata` dicts cannot bloat prompts).
5. Track `omitted_evidence_ids` and `omitted_mandatory_evidence_ids` explicitly, reconcile retained claims/evidence references post-packing, and downgrade `ReasoningEligibility` conservatively whenever mandatory evidence is missing or omitted by capacity (`INSUFFICIENT_EVIDENCE`), or when optional evidence is omitted (`QUALIFIED_SYNTHESIS_ONLY`).

---

## 2. Token Accounting & Live Exact-Tokenization Obligation

- `ResourceBudgetSummary.estimation_mode` is pinned to `"heuristic_estimate_not_upper_bound"`, and `exact_tokenization_required` is `True`.
- As documented in R3.1, heuristic packing inside `plan_evidence_token_budget()` is a deterministic pre-assembly budget guide, NOT a guaranteed tokenizer upper bound for Qwen3.5-9B.
- Future specialist agents (R4.2+) MUST pass the final assembled prompt messages through `OpenAICompatibleLLMProvider.compute_output_token_budget()` (`POST /tokenize`) before live vLLM execution.

---

## 3. Model-Visible Boundary & Prompt-Injection Caution (Phase I)

`ModelVisibleContext` strictly limits prompt exposure to:
- `query` (sanitized), `specialist_role`, `contract_version`, `eligibility`, `required_qualifications`, `missing_requirements`, `omitted_evidence_notice`, `relationship_cautions`, `claim_summaries` (statement text sanitized), and exact `serialized_evidence_blocks`.
- **Excluded completely:** API keys, Authorization headers, environment variables, local filesystem `source_path` values, unbudgeted `Evidence.metadata`, and `internal_diagnostics`.
- Retrieved evidence blocks are accompanied by `evidence_data_notice`, explicitly declaring retrieved text as untrusted evidence data and documenting that delimiters alone do NOT provide complete prompt-injection immunity.
