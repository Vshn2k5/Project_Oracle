# R3.1 Targeted Provider Closure Report (`R31-R01` through `R31-R06`)

**Repository:** `D:\Project_new\Project`  
**Stage:** `R3.1 Targeted Provider Closure`  
**Date:** `2026-12-12`  
**Base Provider Contract:** `r3.1_shared_openai_compatible_provider_v1` (with Addendum `v1.1`)  

---

## 1. Local Environment & Live Validation Boundary Verification

Safe key-only inspection of `D:\Project_new\Project\.env` reconfirms that zero `LLM_*`, `EXTRACTION_*`, or `FIXTURE_*` keys are present locally (`Settings.from_environment()` resolves to `llm_provider="google-genai"`, `llm_model="gemini-2.5-flash"`, `llm_base_url=None`).  
- Historical `sanskar003/Qwen3.5-9B-AWQ` (`acf12fac67b9591c99f97f6716a9d0e7c20bbff5`) vLLM serving in [LLM.ipynb](file:///D:/Project_new/Project/LLM.ipynb) runs on Colab VM localhost `127.0.0.1:8000` (which does NOT reach Colab when run from Windows without an explicitly authorized tunnel).
- Neither Colab nor Gemini was invoked. Live inference connectivity and live structured-output capability remain **`BLOCKED / PENDING`**.

### Two Distinct Live Validation Procedures Retained

#### Procedure A — Colab-Local Inference Validation (Run Inside Active Colab Session)
1. Start vLLM `0.29.0` inside Colab VM against `/content/drive/MyDrive/Oracle_Models/Qwen3.5-9B-AWQ` (`--served-model-name qwen3.5-9b --max-model-len 2048 --dtype float16 --gpu-memory-utilization 0.80 --reasoning-parser qwen3 --host 127.0.0.1 --port 8000`).
2. Call `GET http://127.0.0.1:8000/v1/models` to confirm `qwen3.5-9b`, `max_model_len`, and checkpoint path.
3. Verify exact prompt tokenization via `POST http://127.0.0.1:8000/tokenize` (`messages`, `chat_template_kwargs={"enable_thinking": false}`).
4. Run one small strict `generate_structured()` request and one approved extraction fixture chunk.
5. Capture completion latency, `prompt_tokens`, `completion_tokens`, `finish_reason`, and `nvidia-smi` Tesla T4 VRAM telemetry.

#### Procedure B — Actual Windows Backend Integration (After Authorized Reachable Endpoint)
1. Configure `.env` with the explicitly authorized reachable `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL`, `LLM_MODEL=qwen3.5-9b`, `LLM_MODEL_REVISION=acf12fac67b9591c99f97f6716a9d0e7c20bbff5`, `LLM_MAX_CONCURRENT_REQUESTS=1`, `LLM_MAX_MODEL_LEN=2048`, `LLM_REQUIRE_BOUNDED_CONTEXT=true`.
2. Instantiate `with create_llm_provider(Settings.from_environment()) as provider:` and run `discover_model_metadata(force_refresh=True)`.
3. Execute the bounded smoke workload through `generate_structured()` and `ExtractionPipeline` and record latency, token budget report (`exact_server_tokenize`), and verification stages.

---

## 2. Finding-by-Finding Closure Outcomes (`R31-R01` – `R31-R06`)

### `R31-R01` — Strict Structured-Output Interpretation (`CLOSED — VERIFIED OFFLINE`)
- **Reproduction:** `_validate_structured_content()` accepted duplicate JSON keys (`{"hazard_level":"low","hazard_level":"critical","confidence":"0.9"}`) with `hazard_level="critical"` and coerced string `"0.9"` -> `0.9` with `schema_valid=True`; stdlib `json.loads()` also accepted `NaN`/`Infinity`/`-Infinity`.
- **Expected vs Actual Pre-Closure:** Ambiguous duplicate keys, `NaN`/`Infinity`, and unrequested string-to-float coercion must fail cleanly without silent resolution.
- **Source References & Corrections ([llm.py](file:///D:/Project_new/Project/src/extraction/llm.py)):** Added `_reject_duplicate_json_keys`, `_reject_nonstandard_json_constant`, `_parse_strict_json_object()`, and `strict_validation: bool = True` on `generate_structured()` (while keeping `strict_validation=False` on `extract_structured_data()` for backward compatibility while still rejecting duplicate keys and `NaN`/`Infinity`). Preserves Pydantic declared defaults (`identified_gaps`), `domain_validated=False`, and `provider_metadata["schema_valid_only_not_factual_truth"] = True`.
- **Regression Evidence:** `TestR31R01StrictStructuredOutput` (`6` tests in [test_r3_1_targeted_provider_closure.py](file:///D:/Project_new/Project/tests/test_r3_1_targeted_provider_closure.py)).
- **Blocking Status:** None offline; live model adherence remains `BLOCKED / PENDING`.

### `R31-R02` — Complete Evidence Serialization and Token Estimation (`CLOSED — VERIFIED OFFLINE`)
- **Reproduction:** `plan_evidence_token_budget()` accepted a 1-char quote with 10,000-char `metadata={"note": ...}` under a 32-token budget (`estimated_tokens_used=16`), allowed duplicate `evidence_id`s, and underestimated non-ASCII/numeric/punctuation strings via plain `len/3.2`.
- **Expected vs Actual Pre-Closure:** Unbudgeted metadata must never silently enter model prompts; every transmitted field must be serialized and accounted for; blank/duplicate IDs rejected; mandatory omissions tracked; heuristic clearly marked as non-upper-bound.
- **Source References & Corrections ([llm.py](file:///D:/Project_new/Project/src/extraction/llm.py)):** Added `serialize_evidence_item_for_prompt()` (excluding `metadata` by default `include_metadata=False` and supporting `include_metadata_keys`), `_estimate_tokens_heuristic()` (weighting non-ASCII Malayalam, digits, and punctuation conservatively), duplicate/blank `evidence_id` validation, `mandatory` + `omitted_mandatory_evidence_ids`, `estimation_mode="heuristic_estimate_not_upper_bound"`, and `exact_tokenization_required=True`. Full agent context assembly remains out of scope for R3.1.
- **Regression Evidence:** `TestR31R02EvidenceSerializationAndEstimation` (`3` tests) + `test_llm_t19`.
- **Blocking Status:** None; contract ready for R4.1.

### `R31-R03` — Final Token-Budget Invariants (`CLOSED — VERIFIED OFFLINE`)
- **Reproduction:** Calling `compute_output_token_budget(msgs, requested_max_tokens=100)` when `min_output_tokens=256` returned `allocated_max_tokens=100`; missing `requested_max_tokens`/`default_max_tokens` when `/tokenize` returned `404` yielded `allocated_max_tokens=None`; server-reported `8192` overrode `configured_max_model_len=2048`.
- **Expected vs Actual Pre-Closure:** Bounded requests must enforce `required_minimum_output <= allocated_output_tokens <= available_completion_capacity`, never silently raise caller caps, prevent server values from defeating `configured_max_model_len`, flag uncertainty cleanly, and reject unknown context limits in bounded mode.
- **Source References & Corrections ([llm.py](file:///D:/Project_new/Project/src/extraction/llm.py), [settings.py](file:///D:/Project_new/Project/src/config/settings.py), [.env.example](file:///D:/Project_new/Project/.env.example)):** Enforced `min(tok_max_len, meta.max_model_len, configured_max_model_len)`, `requested_cap < required_min_output` failure, finite/non-bool config validation, `require_bounded_context` / `LLM_REQUIRE_BOUNDED_CONTEXT`, `is_safely_bounded`, `estimation_uncertainty`, and `reasoning_enabled` tracking. Legacy short `generate_completion(..., max_tokens=128)` with `require_bounded_context=False` and `min_output_tokens=None` intentionally narrows completion minimum to caller `max_tokens` (documented limitation preserving `test_empty_api_key_omits_authorization_header`).
- **Regression Evidence:** `TestR31R03TokenBudgetInvariants` (`5` tests).
- **Blocking Status:** Live `2048`-token server confirmation remains `BLOCKED / PENDING`.

### `R31-R04` — Diagnostic and URL Safety (`CLOSED — VERIFIED WITH DOCUMENTED LIMITATION`)
- **Reproduction:** `_sanitize_url("http://localhost:bad/v1")` and `"http://localhost:65536/v1"` raised `ValueError`; JSON-quoted `{"api_key": "opaque-custom-val-999"}` and dict keys `access_token` / `auth` remained unredacted; port `65536` was accepted in `__init__`.
- **Source References & Corrections ([llm.py](file:///D:/Project_new/Project/src/extraction/llm.py), [settings.py](file:///D:/Project_new/Project/src/config/settings.py)):** Defensive exception-free `_sanitize_url()`, `_SENSITIVE_DETAIL_KEYS`, `_JSON_KV_SECRET_RE` + extended `_KV_SECRET_RE`, `secrets=` propagation into `LLMProviderError`, sanitized constructor/settings URL error messages, port `1..65535` checks, and `from None` exception wrapping on transport errors to avoid chain leaks.
- **Documented Limitation:** Exact redaction applies to configured `api_key` values and recognized token/JSON patterns; regex sanitization does not claim universal detection of arbitrary unrecognized strings.
- **Regression Evidence:** `TestR31R04DiagnosticAndURLSafety` (`3` tests).
- **Blocking Status:** None.

### `R31-R05` — Retry, Concurrency and Resource Lifecycle (`CLOSED — VERIFIED WITHIN PER-INSTANCE SCOPE`)
- **Reproduction:** `discover_model_metadata()` failed immediately on transient HTTP `503` without retry; pre-flight failures omitted `failure_phase`; `BoundedSemaphore.acquire()` had no optional timeout bound; `close()` did not drain active requests or reject subsequent calls.
- **Source References & Corrections ([llm.py](file:///D:/Project_new/Project/src/extraction/llm.py)):** Added `_request_json_preflight()` (`min(1, max_retries)` bounded transient retry with `failure_phase` `"preflight_discovery"` / `"preflight_tokenization"`), `concurrency_acquire_timeout_seconds` (`failure_phase="concurrency_wait"`), and draining `close(wait_for_active_seconds=5.0)` with `self._in_flight_cond` + closed rejection (`failure_phase="provider_closed"`).
- **Documented Limitation:** `BoundedSemaphore` coordinates concurrency per provider instance only (future R4.1 agents must share an instance or coordinated policy; no global GPU lock claimed), and client HTTP timeout cancels waiting on Python side without guaranteeing server-side vLLM CUDA cancellation.
- **Regression Evidence:** `TestR31R05RetryPreflightConcurrencyAndShutdown` (`3` tests).
- **Blocking Status:** None offline.

### `R31-R06` — Original Scenario Traceability Reconciliation (`CLOSED — VERIFIED`)
- Reconciled all `LLM-T01`–`LLM-T36` original requirement IDs against actual executed test coverage and environmental reality in [R31_TARGETED_REGRESSION_AND_INTEGRITY_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R3_1_LLM_PROVIDER_COMPATIBILITY/TARGETED_CLOSURE/R31_TARGETED_REGRESSION_AND_INTEGRITY_REPORT.md), eliminating shifted `T06`–`T20` and `T34`–`T36` labels without modifying historical artifacts or double-counting totals.
