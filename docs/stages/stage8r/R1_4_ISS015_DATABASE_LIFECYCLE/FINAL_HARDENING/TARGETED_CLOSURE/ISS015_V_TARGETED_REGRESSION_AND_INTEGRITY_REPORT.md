# PROJECT ORACLE — TARGETED CLOSURE REGRESSION & INTEGRITY REPORT

## 1. Distinct Post-Final-Edit Test Counts (No Double-Counting)

| Verification Suite | Command | Passed | Failed | Withheld / Deselected | Duration |
|---|---|---:|---:|---:|---:|
| R1.4-V + Targeted + R1.4 Suites (`25` R1.4-V incl. `4` VR tests + `22` R1.4) | `.\.venv\Scripts\python.exe -m pytest tests/test_iss015_v_lifecycle_hardening.py tests/test_iss015_database_lifecycle.py -v` | **47** | 0 | 0 | `14.56s` |
| Connection / Settings / Stage 8 & 8.1 API Suites (4 files) | `.\.venv\Scripts\python.exe -m pytest tests/test_connection_lifecycle.py tests/test_settings.py tests/test_stage8_retrieval_and_api.py tests/test_stage8_1_backend_and_launcher.py -q` | **37** | 0 | 0 | `12.88s` |
| Stage 8R Retrieval & Closure Suites (5 files) | `.\.venv\Scripts\python.exe -m pytest tests/test_iss006_multi_evidence.py tests/test_iss007a_scoring.py tests/test_iss007b_relevance_applicability.py tests/test_final_retrieval_acceptance.py tests/test_supplementary_closure.py -q` | **108** | 0 | 0 | `5.07s` |
| **Full Confirmed-Safe Offline Suite** | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **548** | 0 | `18` integration deselected (`566` collected) | `57.65s` |
| **Live Read-Only AuraDB `d6cee752` Integration Suite** | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_aura_retrieval_readonly.py -v` | **5** | 0 | **13** schema/mutating repository tests withheld | `65.98s` |
| Frontend Retrieval Status Utility | `node --test frontend/src/utils/evidenceCoverage.test.mjs` | **16** | 0 | 0 | `0.42s` |
| Frontend TypeScript Compilation | `.\frontend\node_modules\.bin\tsc.cmd -p frontend\tsconfig.app.json --noEmit` | **Exit 0** | 0 | 0 | — |

## 2. S16 Latency Reconfirmation (`n=5`, Local Unbound Refusal, `_StubEmbedder`)

- **Settings:** `connection_timeout=1.0s`, `neo4j_connect_retries=2`, `retry_backoff=0.5s`, `max_transaction_retry_time=2.0s`, `startup_deadline=8.0s`
- **Samples (ms):** `[4530.81, 4528.51, 4531.85, 4520.95, 4529.83]`
- **Summary:** `min=4520.95 ms`, **`median=4529.83 ms`**, `mean=4528.39 ms`, **`max=4531.85 ms`** (`< 5,000 ms` DB-phase target preserved).

## 3. Integrity, AuraDB Invariance & Supplementary Rollback Ledger

- **AuraDB `d6cee752` Invariance:** `connected=true`, `ready=true`, `uri_scheme="neo4j+s"`, `vector_index_state="ONLINE"`, `fulltext_index_present=true`, `nodes=32`, `relationships=48`, `index_count=17` (zero writes).
- **Modified Files & Exact SHA-256 Digests:**
  - `src/knowledge_graph/connection.py`: pre `080105b7f54b40d908603350bdcf0ec73ed00cec8e194f3b3937324a85bd2de3` -> post `dcbb3988cbe47be139eed198e14862d9dc9a94b669768b395bed9975716fb222` (restored exact pre-hash in sandbox).
  - `tests/test_iss015_v_lifecycle_hardening.py`: pre `ae9b80de7370f8a2ef4f40d42b1555aab619f654a2d5009817d487811f61401b` -> post `767619f9da27358fe3c5442f3f8769898d79a53fae92079e6687143c6a8e49bc` (restored exact pre-hash in sandbox).
- **Rollback Artifact:** `docs/stages/stage8r/R1_4_ISS015_DATABASE_LIFECYCLE/FINAL_HARDENING/TARGETED_CLOSURE/rollback_r1_4_v_targeted.patch` (`38,749` bytes, SHA-256 `258d0f9f518344f209f266b5289e33d2b89fbaa27905826d31ab95095f293d54`), verified via `git apply --check` and `git apply` in isolated sandbox.
- **Preserved Artifacts & Environment:** All R1.4 (`10` files) and R1.4-V (`7` files) artifacts preserved untouched; zero dependency additions; zero LLM calls; zero credential leakage.
