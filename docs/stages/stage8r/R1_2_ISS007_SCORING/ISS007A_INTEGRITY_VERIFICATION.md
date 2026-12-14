# Project Oracle — R1.2 Integrity, Non-Mutation & Security Verification (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** R1.2 | **Date:** `2026-12-10`

---

## 1. Repository & Git Preservation

- **Workspace Verified:** `D:\Project_new\Project` (`main` @ `2cf8ebe187634cade2614a403815c6330c2f9ee6`).
- **Alternate Repo Check:** `Oracle-Team-Repo/` left untouched (`Oracle-Team-Repo/src/retrieval/fusion.py` retains pre-R1.2 `SHA-256: 8d7e0566174e11291a4588d3857f04aef4508eff309929223e30a6344eddf1d0`).
- **Pre-Existing Working Tree Protection:** Zero `git commit`, `push`, `stash`, `reset`, or blanket `checkout` operations executed. Only authorized `ISS-007A` files were added/modified (8 `src/` files, `tests/test_retrieval.py`, `tests/test_iss007a_scoring.py`, and `docs/stages/stage8r/R1_2_ISS007_SCORING/`).
- **Previous Rectification & Blocker Preservation:**
  - `docs/stages/stage8r/R1_1_ISS006/` (`9` deliverables) preserved untouched; `tests/test_iss006_multi_evidence.py` (`20/20`) continues passing.
  - `docs/stages/stage8r/R1_3_ISS007_RELEVANCE/ISS007B_PREREQUISITE_VERIFICATION.md` preserved untouched as historical pre-R1.2 audit evidence.
  - `docs/audit/2026-12-06/` and Phase I documentation preserved untouched.

---

## 2. Dependency, Environment & Model Invariance

- **Python Environment:** `D:\Project_new\Project\.venv\Scripts\python.exe` (`Python 3.13.14`, `pytest 9.1.1`, `pydantic 2.13.4`, `fastapi 0.165.1`, `neo4j 6.2.0`).
- **Dependencies:** Zero packages installed, upgraded, or removed; `requirements.txt` and `pyproject.toml` unchanged.
- **Embedding & LLM Infrastructure:** Zero changes to `all-MiniLM-L6-v2` (384-dim CPU), Qwen, Colab, or vLLM; zero external model downloads or LLM calls executed.

---

## 3. Operational AuraDB `d6cee752` & External Dataset Safety

- **Confirmed Non-Mutating Operations:** Live checks executed ONLY read-only Cypher queries (`RETURN 1`, `RETURN 42`, read-only `RetrievalPipeline.retrieve`, `GraphReadService` reads) via `read_session()` / read-only `TestLiveAuraDBReadOnlyGraphRAG`.
- **Withheld Write/Schema Suites:** `tests/integration/test_neo4j_schema.py` (`2` schema tests calling `apply_schema`) and `tests/integration/test_neo4j_repository.py` (`11` CRUD write tests) were explicitly inspected and **withheld**.
- **Dataset Invariance:** `D:\Project_new\ORACLE-Dataset` completely untouched.
- **Live Limitation Retained Honest:** AuraDB `d6cee752` still reflects the `32`-node / `48`-relationship `Floods.pdf` controlled fixture (`max_evidence_per_claim = 1`); full `ISS-006` live multi-evidence validation and representative Kochi corpus validation (`ISS-003`) remain **PENDING**.

---

## 4. Secret Hygiene & Surgical Rollback

- Zero credentials, API keys, passwords, tokens, or connection URIs appear in any modified code, test file, or deliverable under `docs/stages/stage8r/R1_2_ISS007_SCORING/`.
- Complete byte-exact reverse unified diff patch (`rollback_r1_2.patch`, `24,530 bytes`) is verified and documented in `ISS007A_CHANGE_LEDGER.md`.
