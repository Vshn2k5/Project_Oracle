# R3.1 LLM Infrastructure Audit

## 1. Inspected Authoritative Artifacts

- `D:\Project_new\Project\LLM.ipynb` (21 cells, `238,250` bytes)
- `D:\Project_new\Project\src\extraction\llm.py`
- `D:\Project_new\Project\src\config\settings.py`
- `D:\Project_new\Project\src\extraction\pipeline.py`
- `D:\Project_new\Project\.env` (inspected safely; zero `LLM_*` / `EXTRACTION_*` keys exposed or present)
- `D:\Project_new\Project\.env.example`
- `D:\Project_new\Project\pyproject.toml`

---

## 2. Historical Qwen / vLLM Serving Configuration (`LLM.ipynb`, Cells 1–20)

| Parameter | Observed Historical Value in `LLM.ipynb` |
|---|---|
| Hugging Face Repo / Model | `sanskar003/Qwen3.5-9B-AWQ` (base: `Qwen/Qwen3.5-9B`) |
| Pinned Revision | `acf12fac67b9591c99f97f6716a9d0e7c20bbff5` |
| Architecture / Quantization | `Qwen3_5ForConditionalGeneration`, `compressed-tensors` (W4A16, `group_size=128`), Apache-2.0 |
| Drive Model Artifacts | `/content/drive/MyDrive/Oracle_Models/Qwen3.5-9B-AWQ` (`8` mandatory files, `8,570,146,547` bytes / `7.98 GiB`, SHA-256 verified) |
| Colab Environment | Linux `6.6.159+`, Colab Python `3.13.16`, isolated vLLM venv `/content/vllm-env` (Python `3.12.3`) |
| Core Inference Packages | `torch==2.13.0+cu132`, `vllm==0.29.0` |
| GPU Hardware | `Tesla T4` (`15,360 MiB` VRAM, Compute Capability `7.5`, CUDA Driver `580.82.07`) |
| VRAM Utilization Observed | ~`10,133 MiB` used / `4,780 MiB` free after model + KV cache load |
| Launch Flags | `--dtype float16 --max-model-len 2048 --max-num-seqs 8 --gpu-memory-utilization 0.80 --tensor-parallel-size 1 --host 127.0.0.1 --port 8000 --served-model-name qwen3.5-9b --reasoning-parser qwen3` |
| Server Bind & Auth | `http://127.0.0.1:8000/v1` (explicitly localhost-only inside Colab VM; no API key required locally) |
| Historically Observed Startup | ~`366.6s` |
| Historically Tested Endpoints | `GET /v1/models`, `POST /tokenize` (`396..610` normal, `216..448` compact), `POST /v1/chat/completions` |

---

## 3. Pre-R3.1 Code Deficiencies Confirmed Before Remediation

Using the captured baseline in `R31_BEFORE_AFTER_PROVIDER_EVIDENCE.json`:

1. **Missing Reusable Agent Interface:** `OpenAICompatibleLLMProvider` lacked `generate_structured()` and `StructuredGenerationResult[T]`; `LLMProvider` only exposed `extract_structured_data()` and `generate_completion()`.
2. **Coarse Error Taxonomy & Missing Retry Handling:** HTTP `401`, `403`, `400`, `422`, `429`, `500`, `502`, `503`, `504` all collapsed to `LLMFailureCategory.HTTP_ERROR` without `sub_category`, `status_code`, or `retryable`. HTTP `429` (`RATE_LIMIT_ERROR`) and `500` were not retried.
3. **Diagnostic Secret Exposure:** Echoed `api_key` or `Bearer` tokens in HTTP error bodies appeared unredacted in `LLMProviderError` string messages and `details` dicts.
4. **Unprotected Fallback Budgeting When `/tokenize` Returns 404:** Oversized prompts (`~13,800` chars against `max_model_len=2048`) passed `compute_output_token_budget()` without pre-flight rejection when `/tokenize` was unavailable (`404`).
5. **No Whole-Item Evidence Packing Helper:** Context callers had no deterministic `plan_evidence_token_budget()` primitive preserving intact verbatim quotes and provenance.
6. **Missing Shared Concurrency & Pooling Controls:** Concurrent calls lacked a `BoundedSemaphore` cap (risking OOM/queue stalls on single T4 VRAM), lacked keep-alive `httpx.Client` reuse + `close()`, and lacked `model_revision` / `cache_fingerprint_dict()` invalidation inside `ExtractionPipeline._build_cache_identity()`.
7. **Weak URL Validation:** `"http://:8000/v1"` bypassed `startswith(("http://", "https://"))`.

---

## 4. Local `.env` Environment Status

Inspected `D:\Project_new\Project\.env` safely without reading/printing secret values:
- Present keys are strictly Neo4j AuraDB variables (`NEO4J_*`).
- `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, `EXTRACTION_MODE`, `FIXTURE_SEED_PATH` are unset locally (defaulting `Settings.from_environment()` to `llm_provider="google-genai"`, `llm_base_url=None`).
- No Colab runtime or authorized HTTP tunnel is running. Live inference validation is therefore **BLOCKED / PENDING**.
