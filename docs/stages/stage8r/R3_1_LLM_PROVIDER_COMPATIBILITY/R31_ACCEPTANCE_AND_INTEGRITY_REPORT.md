# R3.1 Acceptance, Integrity and Rollback Report

---

## 1. Acceptance Criteria Assessment

| Acceptance Check | Verdict | Evidence |
|---|---|---|
| Shared provider abstraction reusable across extraction and future specialist agents | **PASS** | `LLMProvider.generate_structured()`, `StructuredGenerationResult[T]`, `VerificationStages`, verified with `AgentRiskAssessmentDraft` & `DocumentExtractionSchema`. |
| 5-stage verification separation (`transport_ok`, `inference_ok`, `json_parsed`, `schema_valid`, `domain_validated`) | **PASS** | Verified in `test_llm_t06_and_t33` and `test_llm_t07_to_t12` and `test_llm_t13`. |
| Standardized failure taxonomy + backward-compatible `HTTP_ERROR` handling | **PASS** | `AUTHENTICATION_ERROR`, `RATE_LIMIT_ERROR`, `INVALID_REQUEST_ERROR`, `TRANSIENT_SERVER_ERROR`, `ENDPOINT_UNAVAILABLE`, `EXHAUSTED_RETRIES`; all 20 legacy `test_openai_compatible_llm.py` tests pass unchanged. |
| Secret-safe URL sanitization & diagnostic redaction | **PASS** | Verified in `test_llm_t29` (zero `api_key`, `Bearer`, `sk-`, `hf_`, `user:pass@` leakage in message, `details`, or logs). |
| Bounded retries + clean recovery isolation | **PASS** | Verified `429`/`500`/`502`/`503`/`504`/timeout recovery, non-retry on `401`/`403`/`422`, and zero stale state (`test_llm_t25`–`test_llm_t28`). |
| Conservative token budgeting + whole-item evidence packing (`truncated_any_item=False`) | **PASS** | Verified exact + `404` conservative fallback rejection before `/chat/completions`, plus `plan_evidence_token_budget()` (`test_llm_t14`–`test_llm_t20`). |
| Concurrency control & HTTP connection pooling lifecycle | **PASS** | Verified `BoundedSemaphore` thread cap, exception release, and `with provider:` `close()` cleanup (`test_llm_t32`, `test_llm_t34`). |
| Cache invalidation across `model_revision`, `chat_template_kwargs`, `structured_output_mode` | **PASS** | Verified in `test_llm_t30_and_t31` while stub providers remain unaffected. |
| Live inference execution against Qwen3.5-9B AWQ vLLM | **BLOCKED / PENDING** | `.env` has no `LLM_BASE_URL`; Colab runtime is offline. Documented transparently in `R31_LIVE_INFERENCE_VALIDATION_REPORT.md`. |

---

## 2. File SHA-256 Change Ledger

| File | Pre-R3.1 SHA-256 | Post-R3.1 SHA-256 | Bytes |
|---|---|---|---|
| `src/extraction/llm.py` | `2c92b3f25eb7242c1bb3f701d463c15bc763fe0749cf32464e349a178edbd603` | `152bfc91f26f730a63d9a0f3fe04f3280a3bacebbbb890fdb583653c8e62fecc` | `86,070` |
| `src/config/settings.py` | `7c3c539a934f2dcb77c454ce7f096af0af5ff645138d39613132f21974f32e9e` | `53c0f9b9e68920de1768a200f9e02a32ffa80caa40e9550b6622be4d4de9417d` | `20,060` |
| `src/extraction/pipeline.py` | `44911aad7191c88ebb4f5ba18006a339f9221c71709e53f39128307dd564711f` | `9e5f1eedf06e67e5185e7c53b11223ed2fafe425017243f45ae53d9093f43eb3` | `49,905` |
| `.env.example` | `d028bffa8ce4657682c96fa88652bbfadab0710792e46388f63e6c6e716d7b30` | `5928f3e806691fccb2ac8cd72a7943dee646077c213cb59aadc7c27e57cc415d` | `1,984` |
| `tests/test_r3_1_llm_provider_compatibility.py` | *(new)* | `e0b0ca384dd48f33015147b8f3b062860d0fe03c59fe253a3aa7b3f6afe3b6dd` | `38,206` |

---

## 3. Isolated Surgical Rollback Verification Proof

- **Rollback Patch:** `D:\Project_new\Project\docs\stages\stage8r\R3_1_LLM_PROVIDER_COMPATIBILITY\rollback_r3_1.patch`
- **Patch Size:** `108,374` bytes
- **Patch SHA-256:** `71f770ae3077397cd04fb4b58b3df5508e4648e75bf76bbfe60a91af57503cb8`
- **Verification Protocol:** Executed in an isolated temporary Git repository (`core.autocrlf=false`) seeded with the 5 post-R3.1 files:
  1. `git apply --check rollback_r3_1.patch` -> **PASS** (exit `0`)
  2. `git apply rollback_r3_1.patch` -> **PASS** (exit `0`)
  3. `tests/test_r3_1_llm_provider_compatibility.py` deleted -> **CONFIRMED (`True`)**
  4. SHA-256 of all 4 restored files verified byte-for-byte identical to pre-R3.1 snapshots -> **CONFIRMED (`True`)**
