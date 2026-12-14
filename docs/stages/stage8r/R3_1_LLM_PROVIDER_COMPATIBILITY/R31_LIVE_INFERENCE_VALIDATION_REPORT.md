# R3.1 Live Inference Validation Report

**Live Inference Connectivity:** **BLOCKED / PENDING**  
**Live Structured-Output Capability:** **BLOCKED / PENDING**  
**Date Verified:** 2026-12-12  

---

## 1. Honest Environmental Reality & Blocker Root Cause

No live LLM inference calls were executed or fabricated in R3.1 because the configured Windows workspace has no reachable OpenAI-compatible vLLM endpoint:

1. **Local `.env` Configuration Check:** Safe key inspection of `D:\Project_new\Project\.env` confirms only `NEO4J_*` variables exist; `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_API_KEY` are absent (`Settings.from_environment().llm_base_url is None`).
2. **Historical Serving Location (`LLM.ipynb`):** The approved `sanskar003/Qwen3.5-9B-AWQ` (`acf12fac67b9591c99f97f6716a9d0e7c20bbff5`) vLLM `0.29.0` server runs strictly bound to Colab VM localhost (`http://127.0.0.1:8000/v1`) and explicitly refuses non-localhost bindings without an authorized tunnel.
3. **Authorized Scope Constraint:** R3.1 explicitly forbids restarting Google Colab, creating unauthorized public tunnels/proxies, switching to paid cloud APIs, or fabricating live benchmark results.

---

## 2. Exact Commands to Execute Live Validation Once Authorized Endpoint Is Active

When a Colab session running `LLM.ipynb` is active and exposed via an authorized tunnel (or running directly inside the Colab environment) with `.env` updated to:

```dotenv
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=http://127.0.0.1:8000/v1
LLM_MODEL=qwen3.5-9b
LLM_MODEL_REVISION=acf12fac67b9591c99f97f6716a9d0e7c20bbff5
LLM_MAX_CONCURRENT_REQUESTS=1
LLM_MAX_MODEL_LEN=2048
LLM_STRUCTURED_OUTPUT_MODE=auto
LLM_ENABLE_THINKING=false
```

Run the following controlled smoke probe from `D:\Project_new\Project`:

```powershell
@'
from src.config.settings import Settings
from src.extraction.llm import OpenAICompatibleLLMProvider, create_llm_provider
from pydantic import BaseModel, Field

class LiveSmokeSchema(BaseModel):
    zone_name: str = Field(min_length=1)
    risk_summary: str = Field(min_length=1)

settings = Settings.from_environment()
with create_llm_provider(settings) as provider:
    assert isinstance(provider, OpenAICompatibleLLMProvider)
    meta = provider.discover_model_metadata(force_refresh=True)
    res = provider.generate_structured(
        [
            {"role": "system", "content": "Return compact valid JSON matching the schema."},
            {"role": "user", "content": "Zone: Ward 12 experiences severe monsoon flooding."},
        ],
        LiveSmokeSchema,
    )
    print({"model": meta.model_id, "max_model_len": meta.max_model_len, "parsed": res.parsed.model_dump(), "stages": res.verification.to_dict()})
'@ | .\.venv\Scripts\python.exe -
```
