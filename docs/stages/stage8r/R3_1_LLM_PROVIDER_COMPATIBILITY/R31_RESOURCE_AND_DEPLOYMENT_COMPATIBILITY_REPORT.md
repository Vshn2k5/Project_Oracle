# R3.1 Resource and Deployment Compatibility Report

---

## 1. Compatibility with Approved Colab / Tesla T4 vLLM Deployment

Verified against `LLM.ipynb` Cells 1–20 and R3.1 implementation:

| Resource / Constraint | Observed Target Environment (`LLM.ipynb`) | R3.1 Provider Compatibility Enforcement |
|---|---|---|
| GPU Memory | Tesla T4 `15,360 MiB` (~`10,133 MiB` used after load, `4,780 MiB` free KV/activation headroom) | Default `llm_max_concurrent_requests=1` serializes inference requests on single-GPU T4 via `BoundedSemaphore`, preventing concurrent KV-cache spikes and thrashing (`max_num_seqs=8` stays bounded cleanly). |
| Context Window | `--max-model-len 2048` (`vllm==0.29.0`) | Exact `POST /tokenize` budget enforcement PLUS conservative fallback guard (`system + user + template + schema + safety_margin`) when `/tokenize` is unreachable. |
| Model Artifact | `sanskar003/Qwen3.5-9B-AWQ` (`acf12fac67b9591c99f97f6716a9d0e7c20bbff5`, `7.98 GiB` on Drive) | Optional `llm_model_revision` pins checkpoint identity into `ExtractionCacheIdentity` without storing weights in `D:\Project_new\Project`. |
| Reasoning Parser | `--reasoning-parser qwen3` (`enable_thinking=False` via `chat_template_kwargs`) | Configurable per request and via `LLM_ENABLE_THINKING`; changes invalidate extraction cache via `cache_fingerprint_dict()`; `"Thinking Process:"` leakage caught explicitly. |
| Structured Output Flags | vLLM OpenAI-compatible server (`structured_outputs` vs `response_format`) | Single mechanism per request; `auto` mode performs at most one bounded fallback on HTTP `400`/`422`. |
| Network / Connection Reuse | HTTP keep-alive over localhost / authorized tunnel | Lazy pooled `httpx.Client` (`max_connections=max(4, concurrency*2)`) with `close()` and context-manager cleanup. |

---

## 2. Dependency Footprint Check

- **New packages installed:** **0**.
- `pyproject.toml` already declared `httpx>=0.28.0`, `pydantic>=2.10.0`, `requests>=2.31.0`, and `python-dotenv>=1.0.0`.
- Zero local model downloads or weights added to `D:\Project_new\Project`.
- AuraDB Free storage invariant remains untouched (`32` nodes, `48` relationships, `17` indexes).
