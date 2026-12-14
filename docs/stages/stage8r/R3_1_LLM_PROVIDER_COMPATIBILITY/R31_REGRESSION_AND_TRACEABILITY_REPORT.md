# R3.1 Regression and Traceability Report (`LLM-T01` through `LLM-T36`)

**Suite File:** `D:\Project_new\Project\tests\test_r3_1_llm_provider_compatibility.py`  
**Isolated Test Result:** `35 passed in 4.30s` (covering every scenario `LLM-T01` through `LLM-T36` via deterministic scripted HTTP transports, `httpx.MockTransport`, and multi-threaded execution—zero production logic mocked).  
**Related Suites:** `51 passed` across `test_openai_compatible_llm.py`, `test_token_budget_remediation.py`, `test_stage5_1_completeness_and_provenance.py`, `test_settings.py` (`86 passed` combined in `4.66s`).  
**Full Offline Suite:** `677 passed, 18 deselected, 0 failed in 99.59s`.

---

## Full `LLM-T01` – `LLM-T36` Traceability Matrix

| ID | Scenario Description | Automated Test Coverage | Outcome |
|---|---|---|---|
| LLM-T01 | Environment loading of `LLM_*` settings (`model_revision`, `max_concurrent_requests`, `max_model_len`, `structured_output_mode`, `enable_thinking`) | `test_llm_t01_settings_from_environment_loads_r31_fields` | PASS |
| LLM-T02 | Invalid R3.1 config rejected (`max_concurrent_requests < 1`, non-positive `max_model_len`, unknown structured mode, blank revision) | `test_llm_t02_invalid_r31_settings_rejected` | PASS |
| LLM-T03 | Base URL normalization and malformed URL rejection (`http://`, `http://:8000/v1`, `\n`, query/fragment, ftp scheme) | `test_llm_t03_url_normalization_and_malformed_url_rejection` | PASS |
| LLM-T04 | Factory `create_llm_provider()` passes R3.1 args and enforces zero paid-API fallback | `test_llm_t04_factory_wiring_and_no_paid_api_fallback` | PASS |
| LLM-T05 | Single structured-output mechanism per request payload (`structured_outputs` XOR `response_format`) | `test_llm_t05_single_structured_mechanism_payload_serialization` | PASS |
| LLM-T06 | Valid JSON structured response decoded and validated cleanly | `test_llm_t06_and_t33_generic_specialist_agent_schema_and_verification_stages` | PASS |
| LLM-T07 | Empty and whitespace assistant content rejected as `EMPTY_RESPONSE` | `test_llm_t07_to_t12_output_failure_classifications_without_repair` (`""`, `"   "`) | PASS |
| LLM-T08 | Malformed / markdown-fenced non-JSON rejected without heuristic repair (`INVALID_JSON`) | `test_llm_t07_to_t12_output_failure_classifications_without_repair` | PASS |
| LLM-T09 | Wrong top-level JSON root type (`[1, 2, 3]`) rejected as `INVALID_JSON` | `test_llm_t07_to_t12_output_failure_classifications_without_repair` | PASS |
| LLM-T10 | Pydantic schema validation failure without fabricating fields (`SCHEMA_VALIDATION_ERROR`) | `test_llm_t07_to_t12_output_failure_classifications_without_repair` | PASS |
| LLM-T11 | `finish_reason="length"` rejected cleanly (`TRUNCATED_OUTPUT`) | `test_llm_t07_to_t12_output_failure_classifications_without_repair` | PASS |
| LLM-T12 | `"Thinking Process:"` leakage rejected cleanly (`THINKING_LEAKAGE`) | `test_llm_t07_to_t12_output_failure_classifications_without_repair` | PASS |
| LLM-T13 | Schema validity (`schema_valid=True`, `domain_validated=False`) decoupled from downstream `ExtractionPipeline` ontology/grounding gate | `test_llm_t13_schema_valid_vs_domain_ontology_separation` | PASS |
| LLM-T14 | Exact `/tokenize` budgeting (`measurement_mode == "exact_server_tokenize"`) | `test_context_budgeting_rejects_insufficient_context` & `test_compact_retry_increases_output_budget_and_records_full_attempt_telemetry` | PASS |
| LLM-T15 | Conservative fallback token budgeting when `/tokenize` returns `404` (`tokenized_prompt_tokens is None`) | `test_llm_t14_to_t18_exact_and_conservative_budgeting_guards` | PASS |
| LLM-T16 | Pre-flight rejection (`CONTEXT_WINDOW_INSUFFICIENT`) on oversized prompt before `/chat/completions` even when `/tokenize` is `404` | `test_llm_t14_to_t18_exact_and_conservative_budgeting_guards` | PASS |
| LLM-T17 | Minimum output token reservation enforced (`min_output_tokens`) | `test_llm_t14_to_t18_exact_and_conservative_budgeting_guards` | PASS |
| LLM-T18 | Component breakdown (`system_tokens_est`, `user_tokens_est`, `template_overhead_tokens`, `schema_overhead_tokens`) | `test_llm_t14_to_t18_exact_and_conservative_budgeting_guards` | PASS |
| LLM-T19 | Whole-item evidence budget packing preserves quotes/provenance and reports `omitted_evidence_ids` | `test_llm_t19_evidence_budget_packing_preserves_quotes_and_provenance` | PASS |
| LLM-T20 | `configured_max_model_len` fallback when `/models` returns `404` | `test_llm_t20_configured_max_model_len_fallback_when_models_404` | PASS |
| LLM-T21 | Endpoint unavailable / connection refused -> `TRANSPORT_ERROR` (`sub_category=ENDPOINT_UNAVAILABLE`, `retryable=True`) | `test_llm_t21_endpoint_unavailable_mapped_cleanly` | PASS |
| LLM-T22 | Timeout mapped to `TIMEOUT_ERROR` and retried within bound | `test_llm_t22_timeout_mapped_and_retried_bounded` | PASS |
| LLM-T23 | HTTP `401`/`403` -> `HTTP_ERROR` + `sub_category=AUTHENTICATION_ERROR`, `retryable=False` (not retried) | `test_llm_t23_auth_errors_non_retryable` (`401`, `403`) | PASS |
| LLM-T24 | HTTP `422` -> `HTTP_ERROR` + `sub_category=INVALID_REQUEST_ERROR`, `retryable=False` | `test_llm_t24_invalid_request_422_sub_category` | PASS |
| LLM-T25 | Transient HTTP `429`, `500`, `502`, `503`, `504` (`RATE_LIMIT_ERROR`, `TRANSIENT_SERVER_ERROR`) retried and recovered | `test_llm_t25_transient_rate_limit_and_server_errors_retried_and_recovered` | PASS |
| LLM-T26 | Strict bounded retry enforcement (`attempts <= max_retries + 1`) | `test_llm_t26_and_t27_bounded_retries_and_exhausted_metadata` | PASS |
| LLM-T27 | Exhausted retry terminal metadata (`sub_category=EXHAUSTED_RETRIES`, `details["exhausted_retries"]=True`) | `test_llm_t26_and_t27_bounded_retries_and_exhausted_metadata` | PASS |
| LLM-T28 | Clean subsequent request succeeds after prior failed request (zero state leak) | `test_llm_t28_clean_subsequent_request_after_failed_request` | PASS |
| LLM-T29 | API keys, Bearer headers, query params, URL userinfo never appear in error strings, `details`, or logs | `test_llm_t29_secret_safe_diagnostics_and_logging` | PASS |
| LLM-T30 | `ExtractionPipeline` compatibility with upgraded provider | `test_pipeline_end_to_end_and_grounding_report` & `test_llm_t13_schema_valid_vs_domain_ontology_separation` | PASS |
| LLM-T31 | Extraction cache invalidation on `model_revision`, `chat_template_kwargs`, `structured_output_mode` changes | `test_llm_t30_and_t31_extraction_pipeline_and_cache_invalidation` | PASS |
| LLM-T32 | Threaded `BoundedSemaphore` concurrency enforcement & release on exception | `test_llm_t32_concurrency_semaphore_and_release_on_failure` | PASS |
| LLM-T33 | Future specialist-agent structured reasoning contract (`AgentRiskAssessmentDraft`, `request_metadata`, `VerificationStages`) | `test_llm_t06_and_t33_generic_specialist_agent_schema_and_verification_stages` | PASS |
| LLM-T34 | `httpx.Client` connection-pool usage + context-manager / idempotent `close()` | `test_llm_t34_and_t36_httpx_pool_and_context_manager_lifecycle` | PASS |
| LLM-T35 | `auto` mode single fallback from `structured_outputs` to `response_format` on HTTP `400`/`422` in `generate_structured()` | `test_llm_t35_auto_mode_single_fallback_in_generate_structured` | PASS |
| LLM-T36 | Multi-entry-point failure isolation (`_total_failures` / active counter reset) + zero paid-API fallback | `test_llm_t32_concurrency_semaphore_and_release_on_failure` & `test_llm_t04_factory_wiring_and_no_paid_api_fallback` | PASS |
