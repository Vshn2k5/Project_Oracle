# Project Oracle — R5.3 Independent Agent Setup Guide

**Target Audience:** Independent R6/Stage 10 Specialist Agent Developer (`risk_analysis`, `infrastructure_planning`, `budget_prioritization`, `policy_compliance`, `mitigation_preparedness`)  
**Workspace Root:** `D:\Project_new\Project`  
**Verified Baseline Python:** `Python 3.13.14` (`D:\Project_new\Project\.venv\Scripts\python.exe`; `pyproject.toml` declares `requires-python = ">=3.11"`)

---

## 1. Reproducible Setup Procedure (For New Clean Machines / Authorized Execution)

> [!IMPORTANT]
> R5.3 executed strictly read-only inspection against the existing `.venv` without running `pip install`. The commands below document the exact procedures matching existing repository files ([pyproject.toml](file:///D:/Project_new/Project/pyproject.toml), [requirements.txt](file:///D:/Project_new/Project/requirements.txt), [.env.example](file:///D:/Project_new/Project/.env.example), [pytest.ini](file:///D:/Project_new/Project/pytest.ini)). **Do not execute package installation commands unless separately authorized.**

### Step 1: Create Virtual Environment (Windows PowerShell 5.1)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
*(Target Python `>=3.11`; `Python 3.13.14` is the currently verified Windows CPU environment. Ignore the stale sibling `venv\` folder containing a leftover Python `3.11.9` `E:\` reference.)*

### Step 2: Project Installation & Dependencies
Currently, [pyproject.toml](file:///D:/Project_new/Project/pyproject.toml) installs all core runtime packages plus optional extras (`[dev]` for `pytest>=8.0.0`, `[gemini]` for `google-genai>=1.0.0`, `[dataset]` for `oracle-dataset` and `openpyxl>=3.1.5`):
```powershell
# Standard backend + editable src/ + dev test runner (matches Environment A + B offline):
pip install -e ".[dev]"

# Alternative pinned snapshot + editable src/ + pytest (Note: requirements.txt omits pytest!):
pip install -r requirements.txt
pip install -e . --no-deps
pip install pytest>=8.0.0
```
- **Editable packaging scope (`pyproject.toml`):** `[tool.setuptools.packages.find]` sets `include = ["src*"]`. Top-level [launch_oracle.py](file:///D:/Project_new/Project/launch_oracle.py) and `tests.fixtures.*` rely on running from repo root (`D:\Project_new\Project`) or setting `PYTHONPATH=D:\Project_new\Project`.
- **Optional external dataset caveat:** Do **not** install `.[dataset]` unless the sibling `D:\Project_new\ORACLE-Dataset` repository is co-located, as `oracle-dataset==0.1.0` is unpinned and only used by one dataset preparation test file.

---

## 2. Configuration Rules (`Required` vs `Optional` for Offline Agent Dev)

### Zero Required Runtime Secrets for Offline Agent Development
Smoke verification (`run_r53_smoke.py`) proved all `10` agent/fixture modules import and execute Phases D & E cleanly with **all 14 `NEO4J_*`, `LLM_*`, `GEMINI_*`, `OPENAI_*`, and `EMBEDDING_*` environment variables unset** and outbound sockets blocked:
- **Required for offline development:** None (no `.env` file, no Neo4j AuraDB credentials, no Qwen/Gemini API keys).
- **Optional runtime configuration (only when executing against live services later; see [.env.example](file:///D:/Project_new/Project/.env.example)):**
  - `LLM_PROVIDER=openai_compatible` (**Critical warning:** `Settings` defaults to `llm_provider="google-genai"` and `llm_model="gemini-2.5-flash"` when `LLM_*` variables are absent! Any future Colab/Qwen integration MUST set `LLM_PROVIDER=openai_compatible`, `LLM_BASE_URL`, `LLM_MODEL_NAME=qwen3.5-9b`, and `LLM_MODEL_REVISION=acf12fac67b9591c99f97f6716a9d0e7c20bbff5` explicitly.)
  - `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE` (required **only** for `integration`-marked live tests, withheld during offline agent development).

---

## 3. Authoritative Offline Commands

Run from `D:\Project_new\Project` in PowerShell 5.1:

```powershell
# 1. Inspect dependency health (read-only)
.\.venv\Scripts\python.exe -m pip check

# 2. Verify zero broken imports across agent/contract/fixture layers offline
.\.venv\Scripts\python.exe -c "from src.agents import adapt_retrieval_to_agent_input, validate_agent_output, get_specialist_profile; from tests.fixtures.agent_evaluation_loader import load_all_r52_fixtures; print(len(load_all_r52_fixtures()))"

# 3. Run targeted offline agent, fixture, applicability & provider suites
.\.venv\Scripts\python.exe -m pytest -m "not integration" tests/test_r4_1_agent_input_contract.py tests/test_r4_2_agent_output_contract.py tests/test_r4_3_specialist_responsibilities.py tests/test_r5_2_controlled_agent_fixtures.py tests/test_r5_2_c_evidence_sufficiency.py tests/test_openai_compatible_llm.py tests/test_r3_1_llm_provider_compatibility.py tests/test_r3_1_targeted_provider_closure.py -q

# 4. Run full confirmed-safe offline suite (withholds all 18 integration tests)
.\.venv\Scripts\python.exe -m pytest -m "not integration" -q
```

---

## 4. Windows vs. Colab Separation & Shared-Provider Integration

| Concern | Local Windows Agent Env (`.venv`) | Colab Inference Server (`LLM.ipynb` Historical Config) |
|---|---|---|
| Python & Accelerator | `Python 3.13.14` (`torch==2.13.0+cpu`, CUDA unavailable) | `Python 3.12`, Linux, NVIDIA T4 (`float16`), `vllm==0.29.0` |
| Role | Agent contracts (`r4.1`, `r4.2`, `r4.3`), `OpenAICompatibleLLMProvider` HTTP client (`httpx==0.28.1` / `urllib.request`), fixtures, offline tests | Serves `sanskar003/Qwen3.5-9B-AWQ` (`acf12fac...`) as `qwen3.5-9b` (`max_model_len=2048`) over `/v1/models`, `/v1/chat/completions`, `/tokenize` |
| How Agents Connect | Inject an offline `transport` callable double into `OpenAICompatibleLLMProvider(..., transport=...)` (see `DEP-T13..T17`) | Connect over HTTP only after KB-2 live verification gates (`KB2-01..14`) close under separate authorization |

---

## 5. Troubleshooting & Proposed Dependency Declarations (Not Applied in R5.3)

1. **`ModuleNotFoundError: No module named 'neo4j'` in a minimal agent venv:** Currently importing `src.agents` triggers `src.extraction.llm` -> `src.extraction.__init__` -> `src.extraction.pipeline` -> `src.knowledge_graph.connection` (unguarded `from neo4j import ...`), even though offline agent code never connects to Neo4j.
   - *Proposed minimal code cleanup (for R6):* Convert eager package exports in [src/extraction/__init__.py](file:///D:/Project_new/Project/src/extraction/__init__.py), [src/knowledge_graph/__init__.py](file:///D:/Project_new/Project/src/knowledge_graph/__init__.py), and [src/models/__init__.py](file:///D:/Project_new/Project/src/models/__init__.py) to lazy `__getattr__` imports (or relocate budget/sanitization helpers out of `src/extraction`).
2. **Proposed `pyproject.toml` `[agent]` extra & version hygiene (unapplied):** Adding an explicit `[project.optional-dependencies] agent = ["pydantic>=2.10.0,<3.0", "httpx>=0.28.0,<1.0", "python-dotenv>=1.0.0,<2.0", "pytest>=8.0.0,<10.0"]` extra alongside justified upper bounds and a generated lockfile would make Environment B independently installable without `torch`, `sentence-transformers`, `fastapi`, or `neo4j`.
3. **`PYTHONPATH` from alternate CWD:** Running outside `D:\Project_new\Project` works cleanly for both `src.*` and `tests.fixtures.agent_evaluation_loader` provided `D:\Project_new\Project` is on `PYTHONPATH` (`DEP-T21` verified from `%TEMP%`).
