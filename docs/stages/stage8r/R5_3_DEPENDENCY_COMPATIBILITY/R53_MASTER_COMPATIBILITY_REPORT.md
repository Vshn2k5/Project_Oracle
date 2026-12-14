# Project Oracle — R5.3 Master Compatibility Report
## Dependency Compatibility, Environment Reproducibility and R6 Handover Readiness

**Stage:** `R5.3`  
**Active Contracts:** `r3.1_shared_openai_compatible_provider_v1.1`, `r4.1_canonical_agent_input_v1`, `r4.2_canonical_agent_output_v1`, `r4.3_specialist_profiles_v1`, `r5.2_controlled_agent_fixture_v1`, `r1.3_contextual_applicability_v1`  
**Execution Boundary:** Strictly offline & read-only (`0` installs, `0` source/test/doc mutations, `0` live Neo4j/LLM calls, `0` git actions). **Stops strictly before R6.**

---

## Section A — Actual Dependency Inventory
Audited in [R53_DECLARED_AND_INSTALLED_DEPENDENCIES.csv](file:///D:/Project_new/Project/docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_DECLARED_AND_INSTALLED_DEPENDENCIES.csv) (`143` rows across core, optional extras, editable packages, transitive `.venv` distributions, frontend `package.json`/`package-lock.json`, Colab historical deps, and Stage 9/10 candidates):
- **Python Runtime:** `D:\Project_new\Project\.venv\Scripts\python.exe` running **`Python 3.13.14`** (Windows AMD64), `105` installed distributions, `torch==2.13.0+cpu` (`cuda_available=False`). A secondary stale `venv/` folder (`Python 3.11.9` referencing `E:\`) exists but was not executed.
- **Editable Packages (`.pth`):** `project-oracle==0.1.0` (`D:\Project_new\Project`, `setuptools` `include=["src*"]`) and external `oracle-dataset==0.1.0` (`D:\Project_new\ORACLE-Dataset`).
- **Declarations vs. Actual Usage:** All `17` core deps in `pyproject.toml` specify lower bounds only (no upper bounds); installed packages sit `1`–`3` majors above floors (`sentence-transformers 6.0.0` vs `>=3.0.0`, `google-genai 3.7.0` vs `>=1.0.0`, `neo4j 6.2.0` vs `>=5.0.0`, `transformers 5.15.1` vs `>=4.45.0`). `pytest>=8.0.0` is declared only in `[dev]` and omitted from `requirements.txt`. Six core packages (`networkx`, `pandas`, `PyYAML`, `requests`, `scikit-learn`, `scipy`) are unused in scanned `src/` and `tests/`.

## Section B — Current Installed-Environment Compatibility
- `.\.venv\Scripts\python.exe -m pip check`: **`No broken requirements found.`**
- Compatibility classes across [R53_ENVIRONMENT_COMPATIBILITY_MATRIX.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_ENVIRONMENT_COMPATIBILITY_MATRIX.md):
  - **Executed (`16` CSV rows in `.venv`):** `python 3.13.14`, `pydantic 2.13.4`, `fastapi 0.165.1`, `httpx 0.28.1` (offline double), `neo4j 6.2.0` (mocked offline only), `numpy 2.5.2`, `pymupdf 1.28.2`, `pytest 9.1.1`, `python-dotenv 1.2.3`, `project-oracle 0.1.0`, `oracle-dataset 0.1.0`, `sentence-transformers 6.0.0`, `torch 2.13.0+cpu`, `transformers 5.15.1` (via `4` offline CPU `embedding_integration` tests).
  - **Installed Only (`83` rows, incl. `google-genai 3.7.0`, `openpyxl 3.1.5`) / Declared+Installed Only (`6` rows):** Zero live calls.
  - **Unverified (`29` rows):** Clean fresh install from declared floors, `uvicorn 0.55.0` server startup, frontend `npm install`/`build`, CUDA/GPU, Linux/Colab, Python `3.11`/`3.12`.

## Section C — Independent Agent Development Requirements
- **Minimum Runtime (`Environment B`):** `python>=3.11`, `pydantic>=2.10.0`, `pytest>=8.0.0`, `httpx>=0.28.0` (lazy in provider), `python-dotenv>=1.0.0`. Zero requirement for AuraDB, Qwen, Gemini, `.env`, `torch`, `sentence_transformers`, `fastapi`, or GPU drivers.
- **Unapplied Packaging Finding (`DEP-T12`):** `src.agents` -> `src.extraction.llm` -> `src.extraction.__init__` -> `src.knowledge_graph.connection` currently performs an **unguarded eager `from neo4j import ...`** (pulling `numpy`). While harmless inside the shared `.venv`, a minimal R6 agent venv omitting `neo4j` requires lazy `__getattr__` exports in `src/extraction/__init__.py`, `src/knowledge_graph/__init__.py`, and `src/models/__init__.py`. Candidate libraries (`LangGraph`, `LiteLLM`, `Neo4j GraphRAG`, `Z3`, `OR-Tools`, `Ragas`, `DeepEval`, `openai`, `vllm`) remain uninstalled (`0` imports) and deferred.

## Section D — Import & Fixture Smoke-Test Results
Details in [R53_PUBLIC_IMPORT_AND_SMOKE_TEST_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_PUBLIC_IMPORT_AND_SMOKE_TEST_REPORT.md):
- Executed in isolated offline subprocesses (network sockets blocked, 14 DB/LLM env vars stripped) from both `D:\Project_new\Project` (`2801.566 ms`) and `%TEMP%` (`2870.291 ms`):
  - **`10/10` Public Modules Imported (`DEP-T04`..`T11`):** Zero circular imports, zero outbound network attempts (`[]`), `torch=False`, `sentence_transformers=False`, `google.genai=False`, `fastapi=False`.
  - **`DEP-T13`..`DEP-T19` (6/6 Cases Passed in Both CWDs):** Valid (`R43-EVAL-RA-01` -> `grounded_synthesis`), mandatory omitted (`R43-EVAL-CROSS-01` -> `insufficient_evidence`), conflict (`R43-EVAL-RA-04` -> `unresolved_conflict`), offline provider `TRANSPORT_ERROR` (`build_inference_failure_output` -> `inference_failed`, `0` secret leaks), invalid draft (`EV-FABRICATED-999` rejected), `extra="forbid"` / `frozen=True` + JSON round-trip exact equality, plus legacy `src.models.agent` & Windows path redaction checks (`DEP-T20`, `DEP-T21`).

## Section E — Windows & Colab Compatibility Boundaries
- Local Windows `.venv` runs `Python 3.13.14` with CPU-only PyTorch (`2.13.0+cpu`). Historical Colab inference (`LLM.ipynb`) targets Linux `Python 3.12`, NVIDIA T4 `float16`, `vllm==0.29.0`, serving `sanskar003/Qwen3.5-9B-AWQ` (`acf12fac67b9591c99f97f6716a9d0e7c20bbff5`) as `qwen3.5-9b` (`max_model_len=2048`). The two environments interact strictly over OpenAI-compatible HTTP JSON (`r3.1_shared_openai_compatible_provider_v1.1`).

## Section F — Live Inference Limitations (`ISS-004` / `KB2-01..14`)
Audited in [R53_COLAB_PROVIDER_COMPATIBILITY_REQUIREMENTS.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_COLAB_PROVIDER_COMPATIBILITY_REQUIREMENTS.md):
- Live `/v1/models`, `/v1/chat/completions`, `/tokenize` BPE alignment, structured output grammar enforcement, and `LLM_MODEL_REVISION` out-of-band server parity (`KB2-01..14`) were **NOT executed** in R5.3 (`live_llm_invoked=false`) and remain **BLOCKED / PENDING** until live Qwen validation.
- Default `Settings` routes to `google-genai` / `gemini-2.5-flash` unless `LLM_PROVIDER=openai_compatible` is explicitly set.

## Section G — Outstanding Integration & Performance Gates
Preserved in [R53_LIMITATION_AND_ACCEPTANCE_GATE_REGISTER.csv](file:///D:/Project_new/Project/docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_LIMITATION_AND_ACCEPTANCE_GATE_REGISTER.csv) & [R53_R6_HANDOVER_READINESS_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_R6_HANDOVER_READINESS_REPORT.md):
- Restored `R52C-L01..L05` (asset suffixes, directional qualifiers, multi-FY conflicts, `CROSS-07` mixed draft, conservative status gaps -> planned correction **`R5.2-F`**).
- Preserved `ISS-003` (Kochi corpus ingestion), `ISS-004` (live Qwen), `ISS-014` (planned **`PERF-1`**: historical matched median `1558.11 ms` vs R5.2-V `3269.66 ms`, `4/10 < 3000 ms`, cold init `42956.93 ms`, embedder load `37577.82 ms`), plus all 12 Phase I carry-forward gates.

## Section H — Regression & Repository Integrity
Recorded in [R53_REGRESSION_AND_INTEGRITY_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_REGRESSION_AND_INTEGRITY_REPORT.md):
- Combined 8-file offline agent/fixture/sufficiency/provider suite: `319 passed, 0 failed` (`8.83s`).
- Full confirmed-safe offline suite (`pytest -m "not integration" -q`): **`941 passed, 0 failed, 0 skipped, 0 xfailed, 0 xpassed, 18 deselected`** (`959` collected, `90.39s`).
- Post-run SHA-256 verification against `pre_r53_hashes.json`: **`203 / 203` files unchanged** (`0` mismatches, `0` missing, zero credentials exposed).

## Section I — Reproducible Setup Instructions
Documented completely in [R53_INDEPENDENT_AGENT_SETUP_GUIDE.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_INDEPENDENT_AGENT_SETUP_GUIDE.md).

## Section J — Readiness for `R6` & Verification Matrix (`DEP-T01`–`DEP-T28`)
**Offline R6 Handover Status:** **READY within the verified `.venv` (`Python 3.13.14`)**; clean stripped venv (`without neo4j`), live Qwen (`ISS-004`), and expanded corpus (`ISS-003`) remain pending. **R6 has NOT been started.**

| Scenario | Description | Status | Observed Evidence |
|---|---|---|---|
| `DEP-T01` | Actual Python runtime identified | **PASS** | `D:\Project_new\Project\.venv\Scripts\python.exe` (`3.13.14`, Windows AMD64) |
| `DEP-T02` | Declared dependencies inventoried | **PASS** | `17` core, `4` optional across 3 extras (`pyproject.toml`), `61` `requirements.txt`, `19` frontend |
| `DEP-T03` | Installed dependency consistency checked | **PASS** | `pip check`: `"No broken requirements found."` (`105` distributions) |
| `DEP-T04`..`T10` | Canonical input/output, profiles, adapter, validator, provider, fixture loader imports | **PASS (`7/7`)** | `10/10` public modules imported cleanly offline in dual CWD |
| `DEP-T11` | No unauthorized import-time network activity | **PASS** | `socket.connect`/`create_connection` guarded; `0` attempts |
| `DEP-T12` | No unnecessary GPU dep for offline agents | **PASS_WITH_FINDING** | `torch=False`, `sentence_transformers=False`, `cuda=False`; eager `neo4j` import noted for stripped Env B |
| `DEP-T13`..`T19` | Offline fixture smoke (valid, missing, conflicting, provider failure, invalid draft, strict schema, JSON round-trip) | **PASS (`7/7`)** | `6/6` dual-CWD smoke workflows passed (`run_r53_smoke.py`) |
| `DEP-T20` | Existing legacy model compatibility | **PASS** | `src.models.agent.Recommendation` & `AgentResult` instantiate cleanly + re-exports intact |
| `DEP-T21` | Different working-directory behavior | **PASS** | `%TEMP%` CWD run loaded `84` R5.2, `18` R5.1, `33` R5.2-C fixtures with `0` path failures |
| `DEP-T22` | Dependency version conflicts & clean install | **PASS (Installed)** / **UNVERIFIED (Clean Install)** | `pip check` clean in `.venv`; fresh clean-machine `pip install` not run in read-only R5.3 |
| `DEP-T23` | Windows vs Colab environment separation | **PASS (Documented)** | CPU `Python 3.13.14` vs historical Colab `vLLM 0.29.0` / `Python 3.12` T4 documented; live Colab **UNVERIFIED** |
| `DEP-T24` | Historical model configuration preserved | **PASS** | `sanskar003/Qwen3.5-9B-AWQ` @ `acf12fac...`, `qwen3.5-9b`, `max_model_len=2048` |
| `DEP-T25` | No credential exposure | **PASS** | `.env` values untouched; zero secrets in 9 deliverables; Windows path redaction verified |
| `DEP-T26` | Remaining limitation traceability | **PASS** | `R52C-L01..L05` restored; `ISS-003/004/014`, `R5.2-F`, `PERF-1`, 12 Phase I gates in CSV |
| `DEP-T27` | Full confirmed-safe offline regression suite | **PASS** | `941 passed, 0 failed, 0 skipped, 0 xfailed, 0 xpassed, 18 deselected` (`90.39s`) |
| `DEP-T28` | Repository and artifact integrity | **PASS** | `203/203` pre-R5.3 SHA-256 hashes matched (`0` modified, `0` missing) |
