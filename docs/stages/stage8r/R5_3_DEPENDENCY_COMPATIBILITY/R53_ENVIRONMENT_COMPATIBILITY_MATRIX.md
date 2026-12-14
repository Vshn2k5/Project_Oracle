# Project Oracle — R5.3 Environment Compatibility Matrix

**Stage:** `R5.3` — Dependency Compatibility, Environment Reproducibility & Independent Agent Readiness  
**Verified Interpreter:** `D:\Project_new\Project\.venv\Scripts\python.exe` (`Python 3.13.14`, Windows AMD64)  
**Dependency Health (`pip check`):** `No broken requirements found.` (`105` installed Python distributions)  
**Execution Boundary:** Strictly offline; zero package installs/upgrades; zero live AuraDB/LLM calls.

---

## 1. Environment Separation (Phases B & E)

| Profile | Intended Scope | Required Runtime Stack | Confirmed Coupling / Caveats | Verification Status in R5.3 |
|---|---|---|---|---|
| **Environment A — Main Backend** | FastAPI API, GraphRAG retrieval, Neo4j AuraDB communication, CPU embeddings (`all-MiniLM-L6-v2`), PDF/OCR ingestion, extraction, agent contracts, shared LLM provider | `python >=3.11` (`3.13.14` verified), `project-oracle==0.1.0` (editable), `fastapi==0.165.1`, `uvicorn==0.55.0`, `httpx==0.28.1`, `neo4j==6.2.0`, `pydantic==2.13.4`, `sentence-transformers==6.0.0`, `torch==2.13.0+cpu`, `transformers==5.15.1`, `numpy==2.5.2`, `pymupdf==1.28.2`, `python-dotenv==1.2.3`; optional `[gemini]` (`google-genai==3.7.0`), `[dataset]` (`oracle-dataset==0.1.0` editable sibling + `openpyxl==3.1.5`), `[dev]` (`pytest==9.1.1`) | Declared-but-unused core deps: `networkx`, `pandas`, `PyYAML`, `requests`, `scikit-learn`, `scipy`. Secondary `venv/` folder (`Python 3.11.9`, stale `E:\` path) is unexecuted. `oracle-dataset` depends on external sibling `D:\Project_new\ORACLE-Dataset`. | **Executed Offline (`941 passed, 18 deselected`)**; `uvicorn` server launch, live AuraDB, live Gemini/Qwen **Unverified in R5.3** |
| **Environment B — Independent Agent Development** | `CanonicalAgentInput`, `SpecialistDraftOutput`, `CanonicalAgentOutput`, `SpecialistProfile`, `GraphRAGAgentInputAdapter`, `AgentOutputValidator`, `OpenAICompatibleLLMProvider`, R5.1/R5.2/R5.2-C offline fixtures & smoke tests | Logical minimal runtime: `python >=3.11` (`3.13.14`), `pydantic>=2.10.0` (`2.13.4`), `pytest>=8.0.0` (`9.1.1`), `httpx>=0.28.0` (`0.28.1` lazy in provider), `python-dotenv>=1.0.0` (`1.2.3`); **zero** `torch`, `sentence_transformers`, `cuda`, `fastapi`, `uvicorn`, `google-genai`, Neo4j DB server, or `.env` needed | **Coupling Finding (`DEP-T12`):** `src.agents` -> `src.agents.input_adapter` -> `src.extraction.llm` -> `src.extraction.__init__` -> `src.extraction.pipeline` -> `src.knowledge_graph.canonical` -> `src.knowledge_graph.__init__` -> `src.knowledge_graph.connection` (line 25) currently performs an **unguarded eager `neo4j` import** (pulling `numpy`). `src.models.agent` -> `src.models.__init__` -> `src.models.document` -> `src.ingestion.pdf_reader` (lines 5-8) imports `pymupdf` inside a **guarded `try/except ImportError`**. `torch` and `sentence_transformers` remain `False` in `sys.modules`. | **Executed Offline in Dual CWD (`repo_cwd` & `%TEMP%`)** (`10/10` imports, `6/6` smoke cases, `319` targeted agent/provider/fixture tests passed); clean minimal venv install without `neo4j` blocked until lazy `__init__.py` cleanup |
| **Environment C — Colab Inference (Historical Authorized Config)** | Remote Qwen structured generation serving OpenAI-compatible HTTP endpoints | Historical `LLM.ipynb` config: Python `3.12` (Colab), `vllm==0.29.0`, `sanskar003/Qwen3.5-9B-AWQ` @ `acf12fac67b9591c99f97f6716a9d0e7c20bbff5`, served name `qwen3.5-9b`, `max_model_len=2048`, `dtype=float16`, `max_num_seqs=8`, `gpu_memory_utilization=0.8`, `host=127.0.0.1`, CUDA T4 GPU | Distinct Linux + CUDA GPU stack; **not** compatible with local Windows CPU `.venv` (`torch 2.13.0+cpu`, `cuda_available=False`). Local `.env` has no `LLM_*` keys so `Settings` defaults to `google-genai` / `gemini-2.5-flash` unless `LLM_PROVIDER=openai_compatible` is explicitly configured. | **Historical Config Preserved Only — Live Runtime Unverified (`ISS-004` / KB2-01..14 Pending)** |

---

## 2. Core Package Compatibility Matrix (Phase C)

| Package | Declared (`pyproject.toml`) | Installed (`.venv`) | Floor / Drift Note | Compatibility Classification | Verification Evidence / Unverified Scope |
|---|---|---|---|---|---|
| `python` | `>=3.11` | `3.13.14` | No upper bound | **Executed** (3.13.14 only) | `python -m pip check` clean; stale 3.11.9 venv & 3.12 Colab unexecuted |
| `pydantic` | `>=2.10.0` | `2.13.4` | Compatible (`+0.3` minor) | **Executed** | `941` offline tests + `DEP-T18`/`T19` `extra="forbid"`, `frozen=True`, strict enum & JSON round-trip |
| `httpx` | `>=0.28.0` | `0.28.1` | Exact minor match | **Executed (Offline Double)** | Lazy in `src/extraction/llm.py`; verified via `MockTransport` / offline transport callable; live HTTP **Unverified** |
| `fastapi` | `>=0.115.0` | `0.165.1` | Above floor; pulls `opentelemetry-api` | **Executed (TestClient)** | `941` offline tests; API routes covered offline by FastAPI `TestClient` |
| `neo4j` | `>=5.0.0` | `6.2.0` | +1 major over floor | **Executed (Mocks)** / Live **Unverified in R5.3** | Eagerly imported by `src.knowledge_graph.connection`; `18` integration tests deselected in R5.3 |
| `sentence-transformers` | `>=3.0.0` | `6.0.0` | +3 majors over floor | **Executed (CPU Offline)** | Lazy import in `embedder.py`; `4` `embedding_integration` tests (local cached `all-MiniLM-L6-v2` on CPU) ran within `941` offline pass; GPU/download **Unverified** |
| `torch` | `>=2.5.0` | `2.13.0+cpu` | CPU-only build (`cuda_available=False`) | **Executed (CPU)** / CUDA **Unverified** | Indirect via `sentence-transformers`; CUDA/GPU execution **Unverified** locally |
| `transformers` | `>=4.45.0` | `5.15.1` | +1 major over floor | **Executed (CPU)** | Indirect via `sentence-transformers` CPU tests; standalone Qwen tokenizer execution locally **Unverified** |
| `numpy` | `>=2.0.0` | `2.5.2` | Above floor | **Executed** | Imported by embedder and transitively by `neo4j._optional_deps` |
| `pymupdf` | `>=1.25.0` | `1.28.2` | Guarded optional fallback in `pdf_reader.py` | **Executed** | Offline PDF ingestion tests; guarded cleanly against absence |
| `pytest` | `[dev] >=8.0.0` | `9.1.1` | +1 major; **absent from `requirements.txt`** | **Executed** | Executed `941` offline tests + `pytest -m "integration" --collect-only` (`18`) |
| `google-genai` | `[gemini] >=1.0.0` | `3.7.0` | +2 majors over floor | **Installed Only — Unverified** | Lazy import in `GoogleGenAIProvider`; `0` tests import or call live Gemini (`httpx2`/`httpcore2` transitive) |
| `uvicorn` | `>=0.30.0` | `0.55.0` | Above floor | **Declared+Installed — Unverified** | Invoked only via `launch_oracle.py` subprocess; server startup not tested in R5.3 |

*(Also clean fresh `pip install` from declared `pyproject.toml` floors onto an isolated machine was **not** executed and remains **Unverified** because `pip install` is prohibited in R5.3.)*

---

## 3. Architecture & Candidate Library Change Control (Phase G)

Zero unapproved libraries were installed or integrated into `src/`. Candidate classification:

| Candidate / Library | Installed in `.venv`? | Imports in `src/` | Classification | Architectural Rationale |
|---|---|---|---|---|
| `pydantic`, `httpx`, `fastapi`, `neo4j`, `sentence-transformers`, `pymupdf`, `python-dotenv`, `pytest` | Yes | Active | **Already installed and used** (Core / `[dev]` baseline) | Forms the verified R1–R5.2 backend, retrieval, contract, provider, and test foundation |
| `oracle-dataset` (`0.1.0` editable), `openpyxl` (`3.1.5`) | Yes (`[dataset]`) | `scripts` in 1 test | **Optional / External dataset extra** | Required only for external corpus preparation tests referencing sibling `D:\Project_new\ORACLE-Dataset`; **must not** be required for Environment B |
| `google-genai` (`3.7.0`) | Yes (`[gemini]`) | Lazy fallback | **Optional existing fallback extra** | Lazy-loaded only when `LLM_PROVIDER=google-genai`; **not** used in R6 offline agent dev |
| `langgraph` | **No** (`null`) | `0` | **Deferred to Stage 9/10** | Agent orchestration/deliberation graph candidate; deferred until R6 handover and Stage 9 shared runtime design |
| `litellm` | **No** (`null`) | `0` | **Deferred / Not required** | Project already uses `r3.1_shared_openai_compatible_provider_v1.1` (`OpenAICompatibleLLMProvider` + `httpx`/urllib) |
| `neo4j-graphrag` | **No** (`null`) | `0` | **Deferred / Not required** | Custom hybrid GraphRAG + `r1.3_contextual_applicability_v1` already operational and hardened |
| `z3-solver`, `ortools` | **No** (`null`) | `0` | **Deferred to Stage 9/10 (Symbolic Verification)** | Neuro-symbolic constraint verification candidates; explicitly out of scope for R5.3/R6 contracts |
| `ragas`, `deepeval` | **No** (`null`) | `0` | **Optional future evaluation enhancement** | Controlled evaluation currently relies on deterministic R5.2/R5.2-C fixtures without external eval SDKs |
| `openai`, `vllm` | **No** (`null`) | `0` | **Deferred / Colab Environment C only** | `vllm==0.29.0` belongs strictly in Environment C (Colab GPU server); `OpenAICompatibleLLMProvider` uses raw HTTP (`httpx`/urllib), not the `openai` SDK |
| `networkx`, `pandas`, `PyYAML`, `requests`, `scikit-learn`, `scipy` | Yes (Core in `pyproject.toml`) | `0` in `src/`/`tests/` | **Declared core review candidates (Future cleanup)** | Currently unused in scanned `src/` and `tests/`; do not remove without separate authorization |
