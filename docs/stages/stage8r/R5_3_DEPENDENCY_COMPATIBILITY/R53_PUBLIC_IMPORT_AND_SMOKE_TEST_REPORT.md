# R5.3 Public Import Boundary and Offline Smoke Test Report

**Phase Scope:** R5.3 Phase D (Independent Agent Import Boundary: `DEP-T04`..`DEP-T12`, `DEP-T20`, `DEP-T21`) and Phase E (Offline Smoke Workload: `DEP-T13`..`DEP-T19`)  
**Execution Runner:** [run_r53_smoke.py](file:///C:/Users/Vishnu%20R/.gemini/antigravity/brain/73544a3c-4899-49f0-9c91-0381bc99f15a/scratch/r5_3/run_r53_smoke.py)  
**Structured Evidence:** [smoke_evidence.json](file:///C:/Users/Vishnu%20R/.gemini/antigravity/brain/73544a3c-4899-49f0-9c91-0381bc99f15a/scratch/r5_3/smoke_evidence.json)  
**Python Runtime:** `D:\Project_new\Project\.venv\Scripts\python.exe` (`Python 3.13.14`, Windows AMD64)  

---

## 1. Controlled Offline Execution Guardrails

Both Phase D and Phase E executed inside two clean subprocesses with:
- **Outbound network I/O blocked at import time:** `socket.socket.connect`, `socket.socket.connect_ex`, and `socket.create_connection` monkeypatched prior to any `src.*` or `tests.*` import. A pre-import self-check (`socket.create_connection(("127.0.0.1", 7687))`) confirmed `RuntimeError` enforcement (`network_guard_verified=true`).
- **DB/LLM/Embedding environment variables stripped:** `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`, `LLM_PROVIDER`, `LLM_BASE_URL`, `LLM_MODEL`, `LLM_MODEL_NAME`, `LLM_API_KEY`, `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `EMBEDDING_MODEL`, and `EMBEDDING_DEVICE` all removed from the subprocess environment.
- **Dual-CWD execution:**
  1. `repo_cwd`: `D:\Project_new\Project` (`2801.566 ms` total)
  2. `temp_cwd`: `C:\Users\Vishnu R\AppData\Local\Temp` (`2870.291 ms` total, with `PYTHONPATH=D:\Project_new\Project` and no `.env` in CWD)
- **Zero live calls:** `0` outbound network attempts (`network_attempts_during_run=[]` in both CWDs), `0` Neo4j queries, `0` live Qwen/Gemini calls.

---

## 2. Phase D: Public Import Boundary Results (`DEP-T04`..`DEP-T12`, `DEP-T20`, `DEP-T21`)

### 2.1 Public Module Import Matrix (`DEP-T04`..`DEP-T11`)

All 10 public modules imported cleanly in both `repo_cwd` and `temp_cwd` with zero circular imports, zero network I/O, and zero `.env` requirements:

| # | Module | `repo_cwd` (ms) | `temp_cwd` (ms) | Newly Loaded Watched Modules | Status |
|---|---|---:|---:|---|---|
| 1 | [src/models/agent.py](file:///d:/Project_new/Project/src/models/agent.py) | 734.583 | 822.716 | `pymupdf`, `pydantic` | PASS |
| 2 | [src/models/agent_input.py](file:///d:/Project_new/Project/src/models/agent_input.py) | 0.025 | 0.026 | *(none)* | PASS |
| 3 | [src/models/agent_output.py](file:///d:/Project_new/Project/src/models/agent_output.py) | 0.015 | 0.018 | *(none)* | PASS |
| 4 | [src/models/specialist_profiles.py](file:///d:/Project_new/Project/src/models/specialist_profiles.py) | 0.012 | 0.016 | *(none)* | PASS |
| 5 | [src/models/__init__.py](file:///d:/Project_new/Project/src/models/__init__.py) | 0.013 | 0.014 | *(none)* | PASS |
| 6 | [src/agents/__init__.py](file:///d:/Project_new/Project/src/agents/__init__.py) | 1798.121 | 1784.288 | `neo4j`, `numpy` | PASS |
| 7 | [src/agents/input_adapter.py](file:///d:/Project_new/Project/src/agents/input_adapter.py) | 0.017 | 0.019 | *(none)* | PASS |
| 8 | [src/agents/output_validator.py](file:///d:/Project_new/Project/src/agents/output_validator.py) | 0.009 | 0.010 | *(none)* | PASS |
| 9 | [src/extraction/llm.py](file:///d:/Project_new/Project/src/extraction/llm.py) | 0.008 | 0.010 | *(none)* | PASS |
| 10 | [tests/fixtures/agent_evaluation_loader.py](file:///d:/Project_new/Project/tests/fixtures/agent_evaluation_loader.py) | 88.751 | 85.185 | *(none)* | PASS |

### 2.2 `sys.modules` Inspection & Transitive Coupling Finding (`DEP-T12`)

After importing the 9 `src.*` modules (and identically after importing `tests.fixtures.agent_evaluation_loader`) in both `repo_cwd` and `temp_cwd`:

| Watched Module | In `sys.modules`? | Root Import Chain / Guard Status |
|---|---|---|
| `torch` | `false` | Not imported at import time |
| `sentence_transformers` | `false` | Not imported at import time |
| `fitz` | `false` | Not imported at import time |
| `google` / `google.genai` | `false` | Not imported at import time |
| `fastapi` / `httpx` / `uvicorn` / `dotenv` | `false` | Not imported at import time |
| `pydantic` | `true` | Core required contract dependency (`src.models.agent_input`, `agent_output`, `specialist_profiles`) |
| `pymupdf` | `true` | `src.models.agent` triggers [src/models/__init__.py](file:///d:/Project_new/Project/src/models/__init__.py) -> [src/models/document.py](file:///d:/Project_new/Project/src/models/document.py) -> [src/ingestion/pdf_reader.py#L5-L8](file:///d:/Project_new/Project/src/ingestion/pdf_reader.py#L5-L8). **Guarded** with `try: import pymupdf except ImportError: pymupdf = None` (degrades cleanly if absent). |
| `neo4j` | `true` | `src.agents` triggers [src/agents/__init__.py](file:///d:/Project_new/Project/src/agents/__init__.py) -> [src/agents/input_adapter.py](file:///d:/Project_new/Project/src/agents/input_adapter.py) -> `src.extraction.llm` -> [src/extraction/__init__.py#L40](file:///d:/Project_new/Project/src/extraction/__init__.py#L40) -> [src/extraction/pipeline.py#L25](file:///d:/Project_new/Project/src/extraction/pipeline.py#L25) -> `src.knowledge_graph.canonical` -> [src/knowledge_graph/__init__.py#L3](file:///d:/Project_new/Project/src/knowledge_graph/__init__.py#L3) -> [src/knowledge_graph/connection.py#L25](file:///d:/Project_new/Project/src/knowledge_graph/connection.py#L25) (**unguarded** `from neo4j import ...`) and [src/knowledge_graph/repository.py#L14](file:///d:/Project_new/Project/src/knowledge_graph/repository.py#L14). |
| `numpy` | `true` | Imported transitively by `neo4j._optional_deps` (line 27) when `neo4j` is imported. |

> [!IMPORTANT]
> **Environment B Boundary Defect Identified (Read-Only Observation — Not Modified in R5.3):**  
> In Environment A (the repo `.venv` where `neo4j` and `numpy` are installed), all 10 imports pass cleanly with zero network I/O. However, in a minimal **Environment B (Independent Agent Dev)** where `neo4j` is omitted, importing `src.agents`, `src.agents.input_adapter`, or `src.extraction.llm` will fail with `ModuleNotFoundError: No module named 'neo4j'` because [src/extraction/__init__.py](file:///d:/Project_new/Project/src/extraction/__init__.py) eagerly imports `src.extraction.pipeline`, which triggers [src/knowledge_graph/__init__.py](file:///d:/Project_new/Project/src/knowledge_graph/__init__.py) and unguarded `neo4j` driver imports.  
> **Proposed Minimal Fix (deferred to R6 / source-authorized phase):** Replace eager package-level imports in `src/extraction/__init__.py`, `src/knowledge_graph/__init__.py`, and `src/models/__init__.py` with PEP 562 lazy `__getattr__` exports (or relocate pure-Python `plan_evidence_token_budget` / sanitization helpers out of `src.extraction`).

### 2.3 Legacy Compatibility, CWD Independence, and Windows Path Handling (`DEP-T20`, `DEP-T21`)

- **Legacy `src.models.agent` Compatibility (`DEP-T20`):** Verified in both CWDs that legacy dataclasses `Recommendation` and `AgentResult` instantiate cleanly (`recommendation_instantiated=true`, `agent_result_instantiated=true`), while `src.models.agent` and `src.models` both re-export `CanonicalAgentInput`, `CanonicalAgentOutput`, and `SpecialistProfile`.
- **CWD Independence (`DEP-T21`):** Executing from `C:\Users\Vishnu R\AppData\Local\Temp` (`cwd_is_repo_root=false`) with default `None` path arguments loaded all `84` R5.2 fixtures (`load_all_r52_fixtures()`), all `18` R5.1 live captures (`load_r51_live_captures()`), and all `33` R5.2-C correction fixtures ([r52c_correction_fixtures.json](file:///d:/Project_new/Project/tests/fixtures/r52c_correction_fixtures.json)), matching `repo_cwd` identically.
- **Windows Path Sanitization (`DEP-T21`):** Passing `C:\Users\Example\secret\file.json` into `build_inference_failure_output` produced `"Specialist inference failed (WIN_PATH_CHECK): Failed reading [PATH_REDACTED]"` without errors or path leakage.

---

## 3. Phase E: Offline Smoke Workload Results (`DEP-T13`..`DEP-T19`)

All 6 offline smoke cases executed the full pipeline (`load fixture -> adapt CanonicalAgentInput -> inspect SpecialistProfile -> offline _OfflineScriptedTransport double on OpenAICompatibleLLMProvider -> SpecialistDraftOutput -> validate_agent_output / build_inference_failure_output -> CanonicalAgentOutput JSON round-trip`) and passed identically in both `repo_cwd` and `temp_cwd`:

| Test ID | Scenario / Fixture | Input Eligibility | Final Output Status | Key Verified Assertions | Result |
|---|---|---|---|---|---|
| `DEP-T13` | Valid supported (`R43-EVAL-RA-01`, `risk_analysis`) | `grounded_synthesis` | `grounded_synthesis` | `1` retained finding, `1` verified citation, `status_downgraded=false`, `3` offline transport calls (`/models`, `/tokenize`, `/chat/completions`), input & output JSON round-trip equal | PASS |
| `DEP-T14` | Mandatory evidence missing (`R43-EVAL-CROSS-01`, `budget_prioritization`, `mandatory_evidence_ids=["EV-MAND"]`) | `insufficient_evidence` | `insufficient_evidence` | `0` retained findings/recs, `status_downgraded=true`, gap `omitted_by_token_budget`, `build_deterministic_abstention_output` also `insufficient_evidence`, JSON round-trip equal | PASS |
| `DEP-T15` | Contradictory evidence (`R43-EVAL-RA-04`, `risk_analysis`) | `unresolved_conflict` | `unresolved_conflict` | `status_downgraded=true`, violations `eligibility_ceiling_exceeded_forced_abstention` & `affirmative_content_forbidden_under_blocked_eligibility`, gap `unresolved_conflict`, `1` conflict note preserved, JSON round-trip equal | PASS |
| `DEP-T16` | Provider failure (`_OfflineScriptedTransport` raising `LLMProviderError(TRANSPORT_ERROR)` with dummy secret) | `grounded_synthesis` | `inference_failed` | `caught_exception=true`, `failure_category="TRANSPORT_ERROR"`, `build_inference_failure_output` emitted gap `service_or_retrieval_degradation`, `0` findings/recs, `secret_leaked_in_json=false`, JSON round-trip equal | PASS |
| `DEP-T17` | Invalid generated draft (a: extra field JSON; b: ungrounded `EV-FABRICATED-999` citation) | `grounded_synthesis` | `insufficient_evidence` (non-strict) / error (strict) | (a) Provider rejected extra-field draft with `SCHEMA_VALIDATION_ERROR`; (b) `validate_agent_output(..., strict_reject_on_violation=False)` rejected `1` finding (`0` retained, violations `excluded_or_hallucinated_evidence_id:FND-BAD-1`, `all_synthesis_content_rejected_downgraded_to_insufficient`), and `strict_reject_on_violation=True` raised `AgentOutputValidationError` | PASS |
| `DEP-T18` / `DEP-T19` | Strict Pydantic schema & immutability | — | — | `extra="forbid"` rejected unknown fields on `CanonicalAgentInput`, `CanonicalAgentOutput`, `SpecialistDraftOutput`; `frozen=True` blocked mutation on `CanonicalAgentInput`, `CanonicalAgentOutput`, `SpecialistProfile` | PASS |
