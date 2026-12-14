# R3.1 Token Budget & Structured Output Specification

---

## 1. Context Window Accounting (`compute_output_token_budget`)

`OpenAICompatibleLLMProvider.compute_output_token_budget()` computes safe completion allocation inside `effective_max_len`:

```
effective_max_len = tok_max_len or meta.max_model_len or configured_max_model_len
```

### Measurement Modes

1. **`exact_server_tokenize` (Preferred — when `POST /tokenize` returns HTTP 200):**
   - `tokenized_prompt_tokens` holds exact server token count (`count`).
   - `available_completion_tokens = effective_max_len - tokenized_prompt_tokens - safety_margin_tokens`.
   - Rejects with `CONTEXT_WINDOW_INSUFFICIENT` if `available_completion_tokens < required_min_output`.
   - Allocates `min(requested_or_default_max_tokens, available_completion_tokens)` (or `available_completion_tokens` when unset).

2. **`conservative_estimate` (Fallback — when `POST /tokenize` returns 404/405/501 and `effective_max_len` is known):**
   - Keeps `tokenized_prompt_tokens = None` (strictly distinguishing measured vs estimated tokens).
   - Computes component breakdown:
     - `system_tokens_est = ceil(system_chars / 3.2)` (if `system_chars > 0`)
     - `user_tokens_est = ceil(user_chars / 3.2)` (if `user_chars > 0`)
     - `template_overhead_tokens = 8 * max(1, len(messages))`
     - `schema_overhead_tokens = ceil(len(json.dumps(json_schema, sort_keys=True)) / 6.0)` (if `json_schema` supplied)
     - `estimated_prompt_tokens = system_tokens_est + user_tokens_est + template_overhead_tokens + schema_overhead_tokens`
   - `available_est = effective_max_len - estimated_prompt_tokens - safety_margin_tokens`.
   - **Pre-flight Oversized Prompt Guard:** Raises `CONTEXT_WINDOW_INSUFFICIENT` BEFORE issuing `/chat/completions` when `available_est < required_min_output`.
   - When `requested_max_tokens` is set, caps `allocated_max_tokens = min(allocated_max_tokens, available_est)`.

3. **`unbounded_no_context_limit`:**
   - Used only when neither `/models`, `/tokenize`, nor `configured_max_model_len` supplies a context limit.

---

## 2. Deterministic Evidence Packing (`plan_evidence_token_budget`)

```python
plan_evidence_token_budget(
    evidence_items: Sequence[EvidenceBudgetItem],
    *,
    max_evidence_tokens: int,
    chars_per_token: float = 3.2,
    per_item_overhead_tokens: int = 12,
) -> EvidenceBudgetPlan
```

### Design Rules
- **Whole-item inclusion only:** Items are accepted in caller priority order while `used_tokens + item_tokens <= max_evidence_tokens`.
- **Zero quote truncation:** Never slices inside an evidence quote (`truncated_any_item` is always `False`).
- **Provenance preservation:** Every `EvidenceBudgetItem` retains intact `evidence_id`, `text`, `document_id`, `page_number`, and `metadata`.
- **Explicit omission reporting:** Items exceeding remaining budget are listed in `omitted_evidence_ids` so future specialist agents know whether retrieved evidence was excluded due to context bounds.

---

## 3. Single-Mechanism Structured Output & 5-Stage Verification

1. Every request sends **at most ONE** structured enforcement parameter (`structured_outputs={"json": schema}` or `response_format={"type": "json_schema", ...}`), never both.
2. In `"auto"` mode, HTTP `400`/`422` triggers at most one fallback from `structured_outputs` to `response_format`.
3. Output parsing rejects without fabrication or heuristic JSON repair:
   - `finish_reason == "length"` → `TRUNCATED_OUTPUT`
   - `finish_reason not in ("stop", "length", None)` → `UNEXPECTED_FINISH_REASON`
   - Empty/whitespace content → `EMPTY_RESPONSE`
   - Content starting with `"Thinking Process:"` → `THINKING_LEAKAGE`
   - Non-JSON or non-object root → `INVALID_JSON`
   - Pydantic `ValidationError` → `SCHEMA_VALIDATION_ERROR`
4. `VerificationStages(transport_ok, inference_ok, json_parsed, schema_valid, domain_validated=False)` separates transport/inference/parsing/schema correctness from downstream domain ontology & grounding verification (`ExtractionPipeline`).
