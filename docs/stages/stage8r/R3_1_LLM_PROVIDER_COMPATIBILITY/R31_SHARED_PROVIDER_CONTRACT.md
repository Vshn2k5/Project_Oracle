# R3.1 Shared Provider Contract

**Contract Version:** `r3.1_shared_openai_compatible_provider_v1`  
**Modules:** `src/extraction/llm.py`, `src/config/settings.py`, `src/extraction/pipeline.py`

---

## 1. Provider Abstraction (`LLMProvider` & `OpenAICompatibleLLMProvider`)

All callers—existing document extraction (`ExtractionPipeline`) and future specialist agents—interact through the shared interface without vendor lock-in:

1. **`extract_structured_data(text, schema) -> T`**: Preserved for structured chunk extraction (`DocumentExtractionSchema`).
2. **`generate_completion(messages, *, temperature, max_tokens, min_output_tokens, json_schema, schema_name, chat_template_kwargs) -> LLMCompletionResult`**: Unparsed text/JSON completion primitive.
3. **`generate_structured(messages, schema, *, temperature=None, max_tokens=None, min_output_tokens=None, schema_name=None, chat_template_kwargs=None, request_metadata=None, max_retries_override=None, retry_messages_builder=None) -> StructuredGenerationResult[T]`**: Generic schema-validated reasoning entry point for any Pydantic `BaseModel`.

### StructuredGenerationResult Contract

| Field | Type | Purpose |
|---|---|---|
| `parsed` | `T` (Pydantic `BaseModel`) | Validated output instance; never silently repaired or fabricated. |
| `completion` | `LLMCompletionResult` | Content, finish reason, usage tokens, latency, reasoning text. |
| `verification` | `VerificationStages` | Explicit 5-stage flags: `transport_ok`, `inference_ok`, `json_parsed`, `schema_valid`, `domain_validated` (`False` by default—owned by downstream ontology/verifier). |
| `token_budget` | `dict[str, Any]` | `TokenBudgetReport.to_dict()` telemetry. |
| `attempts` | `int` | Total attempts executed (`1` to `max_retries + 1`). |
| `attempt_log` | `list[dict[str, Any]]` | Per-attempt latency, mechanism, budget, and status trace. |
| `structured_mechanism_used` | `str` | `"structured_outputs"`, `"response_format"`, or `"none"`. |
| `provider_metadata` | `dict[str, Any]` | Provider class, `model_name`, `model_revision`, `schema_class`, `request_metadata`. |

---

## 2. Standardized Error Taxonomy & Backward Compatibility

HTTP errors preserve top-level `category = LLMFailureCategory.HTTP_ERROR` for backward compatibility while exposing structured metadata on `LLMProviderError`:

| Failure Condition | `category` | `sub_category` | `retryable` | `status_code` |
|---|---|---|---|---|
| HTTP `401` / `403` | `HTTP_ERROR` | `AUTHENTICATION_ERROR` | `False` | `401` / `403` |
| HTTP `400` / `422` | `HTTP_ERROR` | `INVALID_REQUEST_ERROR` | `False` (`auto` fallback allowed once) | `400` / `422` |
| HTTP `429` | `HTTP_ERROR` | `RATE_LIMIT_ERROR` | `True` | `429` |
| HTTP `500`, `502`, `503`, `504` | `HTTP_ERROR` | `TRANSIENT_SERVER_ERROR` | `True` | `500`–`504` |
| Connection error / DNS failure | `TRANSPORT_ERROR` | `ENDPOINT_UNAVAILABLE` | `True` | `None` |
| Socket / HTTP timeout | `TIMEOUT_ERROR` | `None` (or `EXHAUSTED_RETRIES` after retries) | `True` | `None` |
| Exhausted retryable attempts | Root failure `category` | `EXHAUSTED_RETRIES` (`details["exhausted_retries"]=True`) | Preserved | Preserved |

---

## 3. Secret-Safe Diagnostics Contract

- `_sanitize_url(url)` removes embedded `username:password@` userinfo and replaces sensitive query parameters (`key`, `api_key`, `apikey`, `token`, `access_token`, `secret`, `password`, `auth`, `sig`) with `[REDACTED]`.
- `_sanitize_diagnostic_text(text, secrets=...)` strips configured `api_key` values, `Bearer ...`, `sk-/rk-/pk-...`, `hf_...`, `AIza...`, and key-value token patterns.
- `LLMProviderError` applies redaction automatically across `message` and recursively across `details`.
- `cache_fingerprint_dict()` never contains `api_key` or `base_url`.

---

## 4. Concurrency, Pooling, and Cache Identity Contract

- `OpenAICompatibleLLMProvider` guards every HTTP call using `threading.BoundedSemaphore(max_concurrent_requests)` (default `1` for Colab Tesla T4), always releasing in `finally`.
- `get_concurrency_snapshot()` reports `max_concurrent_requests`, `active_requests`, `peak_concurrent_requests`, `total_requests`, and `total_failures`.
- Pooled keep-alive transport uses `httpx.Client` when `transport is None` and `use_connection_pool=True`, cleanly closed via `close()` or `with OpenAICompatibleLLMProvider(...) as provider:`.
- `ExtractionPipeline._build_cache_identity()` includes `provider.cache_fingerprint_dict()` (`model_name`, `model_revision`, `structured_output_mode`, `default_temperature`, `chat_template_kwargs`), preventing stale cache hits when model checkpoint revision or thinking flags change.
