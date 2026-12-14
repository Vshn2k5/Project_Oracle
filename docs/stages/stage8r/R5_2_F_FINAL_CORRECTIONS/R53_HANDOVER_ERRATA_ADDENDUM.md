# R5.3 Handover Errata Addendum — Authoritative `LLM_MODEL` Environment Variable

**Stage:** R5.2-F (Non-mutating Errata Addendum to R5.3 Handover Documentation)  
**Authoritative Source Verified:** `src/config/settings.py` (line 419)  
**Historical Preservation:** Zero files in `docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/` were modified (`46/46` historical SHA-256 hashes unchanged).

---

## 1. Confirmed Documentation Defect in R5.3

Inspection of `src/config/settings.py` establishes that `Settings.from_environment()` reads:

- Line 418: `llm_provider = os.getenv("LLM_PROVIDER", "google-genai").strip()`
- Line 419: `llm_model = os.getenv("LLM_MODEL", "gemini-2.5-flash").strip()`
- Line 420: `llm_model_revision = os.getenv("LLM_MODEL_REVISION", "").strip() or None`
- Line 421: `llm_max_model_len = max(256, int(os.getenv("LLM_MAX_MODEL_LEN", "8192")))`

The codebase contains **no reference** to `LLM_MODEL_NAME` under `src/`.

### Affected Historical R5.3 Passages (Unmodified, Documented Here Only)

1. `docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_INDEPENDENT_AGENT_SETUP_GUIDE.md` (line 43) erroneously wrote `LLM_MODEL_NAME=qwen3.5-9b` alongside `LLM_PROVIDER=openai_compatible` and `LLM_MODEL_REVISION`. Setting `LLM_MODEL_NAME` has no effect on `Settings.from_environment()`, leaving `llm_model` at its default `"gemini-2.5-flash"`.
2. `docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_PUBLIC_IMPORT_AND_SMOKE_TEST_REPORT.md` (line 14) listed `LLM_MODEL_NAME` in the subprocess environment-stripping inventory alongside the real `LLM_MODEL` variable.
3. By contrast, `docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_COLAB_PROVIDER_COMPATIBILITY_REQUIREMENTS.md` (lines 41 and 67) already used the correct variable name `LLM_MODEL=qwen3.5-9b`.

---

## 2. Authoritative Configuration for R6 / Future Live Qwen Serving

Any R6 or live Qwen integration using an OpenAI-compatible vLLM endpoint must configure:

```env
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=<verified-openai-compatible-v1-endpoint>
LLM_MODEL=qwen3.5-9b
LLM_MODEL_REVISION=acf12fac67b9591c99f97f6716a9d0e7c20bbff5
```

(Verify API key / server settings against `src/config/settings.py` before enabling live calls; live Qwen inference remains out of scope and unexecuted in R5.2-F.)
