# Project Oracle — R5.3 Colab / LLM Provider Compatibility Requirements

**Stage:** `R5.3` (Dependency compatibility and environment verification) · **Owner section:** `dep_auditor` (Phases B, F)
**Provider contract audited:** `r3.1_shared_openai_compatible_provider_v1.1` (`src/extraction/llm.py`, `R3_1_LLM_PROVIDER_COMPATIBILITY/`)
**Execution mode of this audit:** read-only; **zero live LLM calls, zero Colab startup, zero installs, zero live Neo4j/AuraDB**.

> [!IMPORTANT]
> Everything in Environment C below is the **historical authorized configuration** recorded in `LLM.ipynb` and the R3.1 / R5.2-V documents. It is **not** a newly verified live deployment. Live Qwen availability remains **`ISS-004` — BLOCKED / PENDING** (restored from the former `R52C-L01` reassignment, see `R53_LIMITATION_AND_ACCEPTANCE_GATE_REGISTER.csv`). The local `.env` contains only `NEO4J_*` key names (`NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`); no `LLM_*` key is defined. No secret value was printed.

---

## 1. Environment Profiles (Phase B)

| | **Environment A — Main backend** | **Environment B — Independent agent development** | **Environment C — Colab inference** |
|---|---|---|---|
| Purpose | FastAPI backend, ingestion, embeddings, GraphRAG retrieval, tests | Developing/testing specialist agents offline against R4.1/R4.2 contracts and R5.2 fixtures | Serving the approved Qwen model over an OpenAI-compatible HTTP API |
| Where | Windows, `.venv`, Python **3.13.14**, CPU-only `torch 2.13.0+cpu` (`cuda_available=False`) | Same `.venv` today (no separate minimal env has been built or installed in R5.3) | Remote Google Colab GPU VM (Tesla T4, CC 7.5), isolated `uv` Python **3.12** env at `/content/vllm-env` |
| Declared by | `pyproject.toml` core deps, `requirements.txt` | Nothing dedicated yet (see `R53_INDEPENDENT_AGENT_SETUP_GUIDE.md`) | `LLM.ipynb` `CONFIG` dict only (not in `pyproject.toml`/`requirements.txt`) |
| Executed evidence | Full offline suite `941 passed / 0 failed / 0 skipped / 18 deselected` (`boundary_tester`, board #28) | Agent modules import and offline smoke pass with network blocked (board #28) | **None in R5.3** — historical R3.1/ISS-004 notebook configuration only |
| Unverified | Clean fresh install; Linux/macOS; Python 3.11/3.12; CUDA | A genuinely minimal Environment B (agent import currently loads `neo4j`, `numpy`, `pymupdf` transitively; `torch`/`sentence_transformers`/`fastapi`/`httpx`/`google.genai` are **not** loaded) | Everything live: server start, `/v1/models`, `/tokenize`, structured generation, latency |

### Environment C — preserved historical authorized configuration

| Item | Value (source: `LLM.ipynb` `CONFIG`) | Status |
|---|---|---|
| Base model | `Qwen/Qwen3.5-9B` | historical |
| Model repo | `sanskar003/Qwen3.5-9B-AWQ` (compressed-tensors, W4A16, `group_size=128`) | historical |
| Pinned revision | `acf12fac67b9591c99f97f6716a9d0e7c20bbff5` | historical, pinned |
| Served model name | `qwen3.5-9b` | historical |
| `max_model_len` | `2048` | historical |
| Server | vLLM `0.29.0`, isolated Python 3.12 `uv` env, `--dtype float16`, `--max-num-seqs 8`, `--gpu-memory-utilization 0.80`, `--reasoning-parser qwen3` (when supported) | historical |
| Binding | `127.0.0.1:8000` (notebook refuses non-localhost binding) | historical; **no authorized tunnel exists** |
| Last recorded performance (ISS-004 register) | cold startup ≈ `366.6 s`, ≈ `32–35 tok/s`, `13.7–29.4 s` per structured call | historical, not re-measured |

Note: R5.2 handoff text that says "Qwen 2.5-14B" is superseded by the above (recorded in the R5.2-C P6 finding); the authorized model is Qwen3.5-9B AWQ.

---

## 2. What the Provider Code Actually Implements (Phase F, source-grounded)

Audited in `src/extraction/llm.py` (2,534 lines). `OpenAICompatibleLLMProvider` is selected for `LLM_PROVIDER=openai_compatible`; `GoogleGenAIProvider` is the other provider and **is the code default** (`Settings.llm_provider="google-genai"`, `llm_model="gemini-2.5-flash"` when `LLM_PROVIDER`/`LLM_MODEL` are unset).

> [!WARNING]
> Because the defaults are Gemini and `.env` defines no `LLM_*` keys, an agent runtime that calls `create_llm_provider(Settings.from_environment())` without explicit configuration would attempt the **Gemini path**, not Qwen. Environment C use requires explicitly setting `LLM_PROVIDER=openai_compatible`.

| Requirement | Implemented behaviour (code) | Verified in R5.3? |
|---|---|---|
| `GET {base}/models` discovery | `discover_model_metadata()` reads `max_model_len`; raises `MODEL_NOT_FOUND` when the list is returned and excludes the configured served name; otherwise falls back to `LLM_MAX_MODEL_LEN` (`configured_max_model_len`) | Offline mocks only (R3.1 tests) |
| `POST {server-root}/tokenize` | Derives server root by stripping `/v1`; sends chat messages + identical `chat_template_kwargs`; returns exact prompt token count and `max_model_len`; 404/405/501 → fallback | Offline mocks only |
| `POST {base}/chat/completions` | Pooled `httpx.Client` (lazy import) or injected `transport` callable; stdlib `urllib` default otherwise | Offline `httpx.MockTransport` + scripted transport (R3.1 tests; `boundary_tester` DEP-T13..T17) |
| Structured-output modes | `LLM_STRUCTURED_OUTPUT_MODE` ∈ `auto`, `structured_outputs`, `response_format`, `none`; **at most one** mechanism per request; `auto` falls back once on HTTP 400/422 | Offline mocks only; the notebook uses `structured_outputs` (vLLM 0.29.0) |
| JSON Schema | Schema derived from the caller's Pydantic `BaseModel`; sent as `structured_outputs={"json": schema}` or `response_format=json_schema` | Offline only |
| Strict validation | Duplicate JSON keys, `NaN`/`Infinity`, non-object roots rejected; `finish_reason=length` → `TRUNCATED_OUTPUT`; `Thinking Process:` prefix → `THINKING_LEAKAGE`; Pydantic `ValidationError` → `SCHEMA_VALIDATION_ERROR`; **no JSON repair** | Offline (`DEP-T17`: extra-field draft rejected) |
| Served-name check | Enforced via `/models` (`MODEL_NOT_FOUND`) | Offline only |
| **Revision check** | `LLM_MODEL_REVISION` is stored in `provider_metadata` and `cache_fingerprint_dict()` only. **The provider does not compare it with anything the server reports** (vLLM `/v1/models` exposes no revision). Revision identity must be verified out-of-band | Gap — see §3 item 5 |
| Request token budgeting | `compute_output_token_budget()`: `exact_server_tokenize` preferred; `conservative_estimate` (3.2 chars/token heuristic, `safety_margin_tokens=64`, `min_output_tokens=256`) when `/tokenize` unavailable; `CONTEXT_WINDOW_INSUFFICIENT` raised before the chat call; `LLM_REQUIRE_BOUNDED_CONTEXT=true` forbids unbounded requests | Offline only |
| Bounded retries | `LLM_MAX_RETRIES` (default `2`, `.env.example`); retryable: 429/500/502/503/504, transport, timeout; probes get ≤1 transient retry; permanent: 401/403/404/`MODEL_NOT_FOUND`/`CONTEXT_WINDOW_INSUFFICIENT`; timeout default `180 s` | Offline only |
| Concurrency | `threading.BoundedSemaphore(LLM_MAX_CONCURRENT_REQUESTS)`, default `1` (Tesla T4); counters via `get_concurrency_snapshot()` | Offline only |
| Thinking control | `LLM_ENABLE_THINKING` → `chat_template_kwargs={"enable_thinking": false}`; applied identically to `/tokenize` and chat | Offline only |
| Secret safety | URL userinfo/token query redaction, bearer/`sk-`/`hf_`/`AIza` patterns; `cache_fingerprint_dict()` excludes `api_key`/`base_url`; `DEP-T16` showed no leaked dummy secret | Offline (`boundary_tester`) |

### Phase F environment configuration (to be set only when an authorized endpoint exists)

```dotenv
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=<authorized Colab endpoint ending in /v1>   # never commit; no public tunnel was authorized in R3.1/R5.3
LLM_MODEL=qwen3.5-9b
LLM_MODEL_REVISION=acf12fac67b9591c99f97f6716a9d0e7c20bbff5
LLM_MAX_MODEL_LEN=2048
LLM_MAX_CONCURRENT_REQUESTS=1
LLM_STRUCTURED_OUTPUT_MODE=auto
LLM_ENABLE_THINKING=false
LLM_REQUIRE_BOUNDED_CONTEXT=true      # recommended for specialist agents; default false
LLM_TIMEOUT_SECONDS=180
LLM_MAX_RETRIES=2
```

---

## 3. Known Compatibility Risks for Specialist Agents (not fixed in R5.3)

1. **Context ceiling `2048`:** `max_model_len=2048` must hold system prompt + serialized `CanonicalAgentInput` evidence + schema overhead + completion. Evidence must be packed with `plan_evidence_token_budget` (whole items, no truncation); a large mandatory evidence set may be impossible to fit and must degrade to deterministic abstention rather than truncate.
2. **Tokenizer parity:** the local conservative heuristic is not the Qwen BPE tokenizer; only `/tokenize` against the live server gives exact counts (unverified, `ISS-004`).
3. **Reasoning parser:** the notebook enables `--reasoning-parser qwen3`; the provider handles `reasoning_content` and `THINKING_LEAKAGE`, but real Qwen3.5 behaviour under `enable_thinking=false` is unobserved in this stage.
4. **Default provider drift:** see §2 warning (Gemini default).
5. **Revision pinning is declarative:** `LLM_MODEL_REVISION` is not machine-verified against the running server.
6. **No authorized network path from the Windows backend to Colab:** the endpoint is `127.0.0.1` inside Colab. Any tunnel requires explicit user authorization.
7. **Optional Gemini path:** `google-genai 3.7.0` is installed (declared floor `>=1.0.0` in extra `gemini`) but no Gemini call was executed; its compatibility is **Unverified**.

---

## 4. KB-2 Live Verification Checklist (to be executed only after explicit authorization)

*(The label "KB-2" is not defined in any repository document; this checklist is the live-verification gate derived from R3.1 `R31_LIVE_INFERENCE_VALIDATION_REPORT.md`, R2.1/R5.2 `ISS-004` carry-forwards, and the provider contract above. Every row is currently **NOT EXECUTED**.)*

| # | Check | Pass criterion | Status |
|---|---|---|---|
| KB2-01 | User explicitly authorizes starting/using the Colab session and states the permitted endpoint/tunnel | Written authorization recorded; no public tunnel created without it | NOT EXECUTED |
| KB2-02 | Colab runtime is a GPU VM (`nvidia-smi`, Tesla T4) and `LLM.ipynb` Stage 3 completes | vLLM `0.29.0` imports with native extension; server state `READY` | NOT EXECUTED |
| KB2-03 | Model identity | Loaded repo is `sanskar003/Qwen3.5-9B-AWQ` at revision `acf12fac67b9591c99f97f6716a9d0e7c20bbff5` (from notebook manifest/log, not from the provider) | NOT EXECUTED |
| KB2-04 | `GET /v1/models` | Lists `qwen3.5-9b`; `max_model_len == 2048` | NOT EXECUTED |
| KB2-05 | `POST /tokenize` with the production `chat_template_kwargs` | HTTP 200; exact `count` returned; `max_model_len == 2048`; `measurement_mode == exact_server_tokenize` | NOT EXECUTED |
| KB2-06 | Pre-flight guard | A deliberately oversized prompt raises `CONTEXT_WINDOW_INSUFFICIENT` before any `/chat/completions` call | NOT EXECUTED |
| KB2-07 | Structured generation (`LiveSmokeSchema` probe from R3.1 §2) | `verification` = `transport_ok, inference_ok, json_parsed, schema_valid` all `true`; `structured_mechanism_used` recorded; no thinking leakage; `finish_reason=stop` | NOT EXECUTED |
| KB2-08 | `structured_outputs` vs `response_format` | Exactly one mechanism sent per request; `auto` fallback behaviour observed on a 400/422 | NOT EXECUTED |
| KB2-09 | Strict-validation negatives | Extra-field / truncated / empty responses are rejected, never repaired | NOT EXECUTED |
| KB2-10 | Specialist-shaped request | A real `CanonicalAgentInput` serialization + `SpecialistDraftOutput` schema fits in 2048 tokens with `allocated_max_tokens ≥ min_output_tokens`; `validate_agent_output` accepts/rejects as expected | NOT EXECUTED |
| KB2-11 | Retries and failures | Transient 5xx/429/timeout retried ≤ `LLM_MAX_RETRIES`; `build_inference_failure_output` yields `inference_failed`; no secret in any diagnostic | NOT EXECUTED |
| KB2-12 | Concurrency | `peak_concurrent_requests ≤ LLM_MAX_CONCURRENT_REQUESTS (1)` under a concurrent burst | NOT EXECUTED |
| KB2-13 | Latency | Per-structured-call latency recorded (historical `13.7–29.4 s`, ≈`32–35 tok/s`); end-to-end specialist latency measured separately from retrieval (`1558.11 ms` historical matched median vs `3269.66 ms` R5.2-V median; `ISS-014`) | NOT EXECUTED |
| KB2-14 | Evidence | Raw verification output saved under `docs/stages/…` with endpoint URL, tokens, and keys redacted; `.env` unchanged | NOT EXECUTED |

---

## 5. Classification Summary (no unexecuted claim made)

| Class | Items |
|---|---|
| **Declared** | `LLM_*` keys in `.env.example`; Colab values in `LLM.ipynb` `CONFIG`; `google-genai>=1.0.0` (extra `gemini`) |
| **Installed** | `google-genai 3.7.0`, `httpx 0.28.1`, `pydantic 2.13.4`, `huggingface_hub 1.28.0` (local); vLLM only on the remote Colab VM |
| **Executed** | Provider logic against offline doubles/mocks (R3.1 `test_openai_compatible_llm.py`, `test_r3_1_llm_provider_compatibility.py`, `test_r3_1_targeted_provider_closure.py`; `boundary_tester` DEP-T13..T17); full offline suite 941 passed (board #28) |
| **Unverified** | Live Qwen reachability, `/v1/models`, `/tokenize`, real structured generation, revision identity, GPU/vLLM startup, Gemini live path, clean fresh install of any environment |
