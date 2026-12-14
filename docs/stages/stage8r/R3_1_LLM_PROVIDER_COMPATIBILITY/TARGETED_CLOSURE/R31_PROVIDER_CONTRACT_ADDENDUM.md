# R3.1 Provider Contract Addendum (R4.1 Readiness Boundary)

**Contract Identifier:** `r3.1_shared_openai_compatible_provider_v1.1`  
**Effective After:** R3.1 Targeted Provider Closure (`R31-R01` – `R31-R06`)

---

## 1. Strict Structured-Output Validation Rules

1. **Strict RFC 8259 JSON Parsing:** `_parse_strict_json_object()` is mandatory for all `extract_structured_data()` and `generate_structured()` calls:
   - Duplicate keys anywhere in top-level or nested JSON objects raise `INVALID_JSON`.
   - Non-standard constants (`NaN`, `Infinity`, `-Infinity`) raise `INVALID_JSON`.
2. **Type Strictness (`strict_validation`):**
   - `generate_structured(..., strict_validation=True)` (default for R4.1 specialist agents) invokes `schema.model_validate(parsed_dict, strict=True)`, rejecting unexpected string-to-numeric coercions (such as `"0.9"` for a `float` field) while preserving declared Pydantic schema defaults.
   - `extract_structured_data()` keeps `strict_validation=False` to preserve compatibility with existing chunk extraction schemas.
3. **Verification Boundary:** `VerificationStages(transport_ok, inference_ok, json_parsed, schema_valid, domain_validated=False)` strictly certifies syntax and schema shape only. It **never** establishes factual accuracy or calibrated confidence.

---

## 2. Evidence Serialization & Token Heuristic Boundaries

1. **Model-Visible Serialization (`serialize_evidence_item_for_prompt`):**
   - Only fields present in the returned serialized string enter the model prompt.
   - `include_metadata=False` by default so internal `EvidenceBudgetItem.metadata` cannot inflate unbudgeted prompt context; selective keys can be opted in via `include_metadata_keys=[...]`.
2. **Whole-Item Evidence Budget (`plan_evidence_token_budget`):**
   - Rejects blank or duplicate `evidence_id` values (`ValueError`).
   - Preserves complete verbatim quotations and document/page provenance without truncation (`truncated_any_item=False`).
   - Exposes `omitted_evidence_ids`, `omitted_mandatory_evidence_ids`, `serialized_blocks`, `estimation_mode="heuristic_estimate_not_upper_bound"`, and `exact_tokenization_required=True`.
3. **Estimation Boundary:** Character-based multilingual/punctuation/digit heuristics (`_estimate_tokens_heuristic`) account for dense non-ASCII scripts (e.g., Malayalam) and numbers conservatively, but are **not** guaranteed tokenizer upper bounds; exact pre-flight server `POST /tokenize` remains authoritative whenever reachable.

---

## 3. Token-Budget Invariants & Conservative Bounded Mode

1. **Accepted Request Invariant:**
   `required_minimum_output <= allocated_max_tokens <= available_completion_capacity`
   - Rejects `requested_max_tokens < required_minimum_output` before calling completion without silently increasing caller caps.
   - Note: `generate_completion(..., max_tokens=...)` with `require_bounded_context=False` and `min_output_tokens=None` narrows its completion minimum to `min(self.min_output_tokens, max_tokens)` for explicit short free-form chat calls; `compute_output_token_budget()` and `generate_structured()` strictly enforce `self.min_output_tokens`.
2. **Application Cap Precedence:** `effective_max_len = min(tokenized_max_model_len, discovered_max_model_len, configured_max_model_len)` — a larger server-reported limit cannot defeat an application-side `configured_max_model_len`.
3. **Bounded Agent Mode:** Setting `LLM_REQUIRE_BOUNDED_CONTEXT=true` (`require_bounded_context=True`) rejects unknown-context-limit calls instead of allowing unbounded requests; live `2048`-token vLLM compatibility remains `PENDING` live server testing.

---

## 4. Diagnostic & URL Sanitization Scope

- Port syntax and range (`1..65535`) are validated in both `Settings` and `OpenAICompatibleLLMProvider.__init__` without exposing embedded credentials.
- `_sanitize_url()`, `_sanitize_diagnostic_text()`, `_sanitize_details()`, and `LLMProviderError(..., secrets=...)` redact configured secrets (`len >= 4`), URL userinfo/query secrets, `Bearer` headers, `sk-/rk-/pk-/hf_/AIza` tokens, and quoted/unquoted secret key-value fields (`_SENSITIVE_DETAIL_KEYS`) while preserving token telemetry counts (`prompt_tokens`, `max_tokens`, etc.).
- Exception chaining on wrapped transport failures (`from None`) prevents raw URL credential leakage.
- **Explicit Limitation:** Pattern-based sanitization is defense-in-depth and does **not** guarantee detection of arbitrary unknown secret formats that were not configured in `secrets`.

---

## 5. Pre-Flight Retry, Semaphore Waiting, and Lifecycle Boundaries

- Pre-flight `GET /models` and `POST /tokenize` use `_request_json_preflight()` (`min(1, max_retries)` transient retry cap) with explicit `failure_phase` (`"preflight_discovery"`, `"preflight_tokenization"`, `"preflight_budget"`, `"concurrency_wait"`, `"provider_closed"`, `"completion"`). Permanent HTTP `400`/`401`/`403`/`404`/`405`/`422`/`501` probes are never retried.
- `concurrency_acquire_timeout_seconds` optionally bounds waiting on the per-instance `BoundedSemaphore(max_concurrent_requests)`. Future multi-agent callers in R4.1 must **share a single provider instance** or coordinate externally, as per-instance semaphores do not provide a global GPU lock.
- `close(wait_for_active_seconds=5.0)` marks `_closed=True`, drains in-flight requests up to the grace period, closes the pooled `httpx.Client`, and rejects subsequent calls (`failure_phase="provider_closed"`).
- Client HTTP timeouts stop client waiting only and do not guarantee immediate server-side GPU kernel cancellation.
