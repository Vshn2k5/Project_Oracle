# R5.3 Regression and Integrity Report

**Phase Scope:** R5.3 Section 15 (Regression & Integrity Verification)  
**Test Runner:** `.\.venv\Scripts\python.exe -m pytest -m "not integration"` (`pytest 9.1.1`, `Python 3.13.14`)  
**Hash Manifest:** [pre_r53_hashes.json](file:///C:/Users/Vishnu%20R/.gemini/antigravity/brain/73544a3c-4899-49f0-9c91-0381bc99f15a/scratch/r5_3/pre_r53_hashes.json)  

---

## 1. Pytest Hook and Integration Marker Inspection

Before executing any tests, pytest configuration and fixtures were inspected:
- [pytest.ini](file:///d:/Project_new/Project/pytest.ini): sets `testpaths = tests` and defines markers `integration` (requires a live Neo4j instance) and `embedding_integration` (requires local cached sentence-transformers model on CPU).
- [tests/conftest.py](file:///d:/Project_new/Project/tests/conftest.py): defines `DATA_DIR`, `FLOODS_PDF`, `requires_floods_pdf`, and `test_settings` with dummy `bolt://localhost:7687` credentials; contains zero live DB or LLM startup hooks.
- [tests/integration/conftest.py](file:///d:/Project_new/Project/tests/integration/conftest.py): session-scoped `neo4j_settings` and `neo4j_connection` fixtures used exclusively by `tests/integration/`.
- Marker collection check (`pytest -m "integration" --collect-only -q`): confirmed **18/959** tests are marked `integration` (across `tests/integration/`), leaving **941** offline tests under `-m "not integration"`.

---

## 2. Offline Regression Test Results (`-m "not integration"`)

### 2.1 Targeted Agent, Fixture, Evidence-Sufficiency, and Provider Suites

| Test File | Passed | Failed | Skipped | XFailed | XPassed | Elapsed |
|---|---:|---:|---:|---:|---:|---:|
| [test_r4_1_agent_input_contract.py](file:///d:/Project_new/Project/tests/test_r4_1_agent_input_contract.py) | 26 | 0 | 0 | 0 | 0 | 2.59s |
| [test_r4_2_agent_output_contract.py](file:///d:/Project_new/Project/tests/test_r4_2_agent_output_contract.py) | 30 | 0 | 0 | 0 | 0 | 2.23s |
| [test_r4_3_specialist_responsibilities.py](file:///d:/Project_new/Project/tests/test_r4_3_specialist_responsibilities.py) | 13 | 0 | 0 | 0 | 0 | 2.03s |
| [test_r5_2_controlled_agent_fixtures.py](file:///d:/Project_new/Project/tests/test_r5_2_controlled_agent_fixtures.py) | 120 | 0 | 0 | 0 | 0 | 3.83s |
| [test_r5_2_c_evidence_sufficiency.py](file:///d:/Project_new/Project/tests/test_r5_2_c_evidence_sufficiency.py) | 55 | 0 | 0 | 0 | 0 | 3.15s |
| [test_openai_compatible_llm.py](file:///d:/Project_new/Project/tests/test_openai_compatible_llm.py) | 20 | 0 | 0 | 0 | 0 | 2.67s |
| [test_r3_1_llm_provider_compatibility.py](file:///d:/Project_new/Project/tests/test_r3_1_llm_provider_compatibility.py) | 35 | 0 | 0 | 0 | 0 | 4.07s |
| [test_r3_1_targeted_provider_closure.py](file:///d:/Project_new/Project/tests/test_r3_1_targeted_provider_closure.py) | 20 | 0 | 0 | 0 | 0 | 2.45s |
| **Combined 8-file run** (`pytest -m "not integration" <8 files> -q`) | **319** | **0** | **0** | **0** | **0** | **8.83s** |

### 2.2 Full Offline Pytest Suite

Command: `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q`

| Metric | Count |
|---|---:|
| Total collected | 959 |
| Passed | 941 |
| Failed | 0 |
| Skipped | 0 |
| XFailed | 0 |
| XPassed | 0 |
| Deselected (`integration`) | 18 |
| Elapsed | 90.39s (`0:01:30`) |

---

## 3. Read-Only & File Integrity Verification

- **SHA-256 Digest Verification:** All `203` files tracked in [pre_r53_hashes.json](file:///C:/Users/Vishnu%20R/.gemini/antigravity/brain/73544a3c-4899-49f0-9c91-0381bc99f15a/scratch/r5_3/pre_r53_hashes.json) (`src/`, `tests/`, [pyproject.toml](file:///d:/Project_new/Project/pyproject.toml), and `docs/stages/stage8r/` artifacts under `R5_1*`, `R5_2*`, `R3_1*`, `R4_*`) were re-hashed after all smoke and pytest executions: **`203/203` matched (`0` mismatches, `0` missing)**.
- **Forbidden Mutation Check:**
  - `0` edits to `src/`, existing `tests/`, `pyproject.toml`, historical `docs/stages/stage8r/` files, `Oracle-Team-Repo`, or `D:\Project_new\ORACLE-Dataset`.
  - `0` `pip install`, upgrade, or downgrade commands executed.
  - `0` live Neo4j/AuraDB queries or writes executed (`18` integration tests deselected).
  - `0` live LLM calls (no Qwen, Gemini, or Colab execution).
  - `0` git mutations (no commit, push, reset, stash, or checkout).
  - `0` credentials, tokens, or `.env` secrets inspected or exposed.
