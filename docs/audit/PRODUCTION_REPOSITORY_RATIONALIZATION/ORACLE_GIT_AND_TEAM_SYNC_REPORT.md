# Project Oracle — Git Repository and Team Synchronization Report

**Audit Date:** 2026-12-14  
**Phase:** L — Non-Mutating Git Repository & Team Synchronization Assessment  
**Execution Mode:** Strictly read-only (`git status`, `git ls-files`, `git log`, redacted `git remote -v`, and SHA-256 content comparison). Zero Git mutations performed.

---

## 1. Repository Roots, Branches, Remotes, and Working Tree State

| Location | Git Root / Branch | HEAD Commit | Remotes (Credentials Redacted) | Tracked Files | Dirty / Working State | Notable Observations |
|---|---|---|---|---:|---|---|
| `D:\Project_new\Project` | Yes (`main`) | `2cf8ebe187634cade2614a403815c6330c2f9ee6` | `origin`: `https://github.com/Vshn2k5/Project_Oracle.git` | `80` | **Dirty:** `33` staged, `36` modified, `68` untracked | Authoritative development workspace. Stages `D .env` plus new `src/api/`, `frontend/`, `Audits/`, `docs/stages/stage8r/`, `scratch/`. |
| `D:\Project_new\Project-working` | Yes (`main`) | `89529e2acfd4c62ecca98e4d9284f47321441ffc` | `origin`: `https://github.com/Vshn2k5/Project-working-.git` | `2,218` | **Clean** | Mirror of `Project/` **plus** embedded `ORACLE-Dataset/` (`168.46 MB` `.git`) and **tracked `.env`** (`89529e2`). |
| `D:\Project_new\Project\Oracle-Team-Repo` | Yes (`main`) | `5714a22147f956dfb0521d97943d21fafe82e03e` | `origin`: `https://github.com/ProjectOracle-Team/Final-year-Project_Oracle.git` | `519` | **Clean** | Nested team repository inside `Project/`. Cleanly excludes `.env`, `scratch/`, `artifacts/`, `frontend/build/`, and zips. |
| `D:\Project_new\ORACLE-Dataset` | No | N/A | None | `0` | N/A | Holds only orphaned `.venv/` (`252.41 MB`) and `.pytest_cache/`; active dataset files reside under `Project-working/ORACLE-Dataset/`. |

---

## 2. Security & Credential Tracking Risks (`SECURITY_REMEDIATION`)

> [!CAUTION]
> **Critical Finding — Secret Values Never Printed:** `.env` files exist in Git history and/or `HEAD` across the development repositories. Credential rotation and Git history scrubbing are mandatory **before** any repository cleanup or remote push.

1. **`D:\Project_new\Project-working\.env` (Tracked at `HEAD`):** Commit `89529e2` (`Add shared environment configuration`) added `.env` (`4` lines, `157` bytes, SHA-256 identical to `Project/.env`). `git ls-files .env` confirms it is actively tracked on `main`.
2. **`D:\Project_new\Project\.env` (Tracked in Git History):** Commit `8ddcb16` (`Add initial project structure with configuration and connection setup for Neo4j`) committed `.env` (`4` lines) into `Project_Oracle.git`. Although `.env` is currently staged for deletion (`D .env`) and listed in `.gitignore`, the commit object remains reachable in `.git` history until purged with `git filter-repo`.
3. **`D:\Project_new\Neo4j-b56a0597-Created-2026-12-03.txt`:** Plaintext Neo4j AuraDB credential export sits outside `.gitignore` in the parent `D:\Project_new\` folder.
4. **`D:\Project_new\Project\Oracle-Team-Repo` (Verified Clean):** `git log --all --oneline --stat -- .env frontend/.env.local` returned empty (`""`). Zero secret files exist in the shared team repo history.
5. **`D:\Project_new\Project\frontend\.env.local` (`105` bytes):** Untracked and gitignored (`!!` in `git status`); must remain excluded from Git.

---

## 3. Large Tracked Artifacts

- **`D:\Project_new\Project`:** `data/raw/Floods.pdf` (`3,496,880` bytes / `3.33 MB`) — tracked and required by `tests/conftest.py` and 6 test files.
- **`D:\Project_new\Project\Oracle-Team-Repo`:** Largest tracked files are `data/raw/Floods.pdf` (`3.33 MB`), `frontend/public/images/documents-header-bg.jpg` (`888,728 B`), `frontend/public/images/oracle-login-bg.png` (`885,414 B`), `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_ACTUAL_RETRIEVAL_RESPONSES.json` (`620,747 B`), and `R51_CANONICAL_AGENT_INPUT_SAMPLES.json` (`599,241 B`).
- **`D:\Project_new\Project-working`:** Tracks the entire `ORACLE-Dataset/` (`10` raw PDFs totaling `92.64 MB`, `05_visual_evidence` `61.80 MB`, `11_benchmarks` `34.35 MB`, etc.), inflating `Project-working/.git` to `168.46 MB` (vs `8.28 MB` in `Project/.git`).

---

## 4. Authoritative Production (`Project`) vs. Shared Team Repository (`Oracle-Team-Repo`)

Direct SHA-256 comparison across all non-venv, non-`node_modules`, non-`.git` files (`551` files in `Project` vs `519` files in `Oracle-Team-Repo`):

- **SHA-256 Identical Files:** **`516` files** — 100% of `src/`, `tests/` (including `tests/fixtures/`), `frontend/src/`, `frontend/public/`, `frontend/package*.json`, `docs/` (all Stage 2/3, 2026-12-06 audit, and Stage 8R R1.1–R6 deliverables), `Audits/` (14 reports + 8 PNG screenshots), `data/raw/Floods.pdf`, `LLM.ipynb`, `pyproject.toml`, `requirements.txt`, `pytest.ini`, `.env.example`, `launch_oracle.py`, `start_oracle.bat`, `ingest.py`, `ingest_smoke_test.py`, and `retrieve.py`.
- **Only in `Oracle-Team-Repo` (`1` file):**
  - `ai_agents/README.md` (`347` bytes) — placeholder directory for the delegated specialist agent team.
- **Content Differences (`2` files):**
  - `README.md`: `Project` holds the `6,262`-byte Stage 1 README; `Oracle-Team-Repo` holds a `240`-byte minimal stub.
  - `.gitignore`: `Project` is `1,001` bytes; `Oracle-Team-Repo` is `1,217` bytes.
- **Only in `Project` (`34` files — none required by the agent team):**
  - `scratch/` (`21` temporary backups and `raw_captures.json`, `954,845 B` / `0.91 MB`)
  - `oracleFrontend (2).zip` (`48.97 MB`, ignored)
  - `artifacts/oracle_extraction_bundle_v3.zip` (`47,102 B`, ignored)
  - `frontend/build/` (`6` compiled bundle files, `2.88 MB`, ignored)
  - `frontend/.env.local` (`105 B`, ignored), `frontend/.kilo/.gitignore` (`107 B`), `.env` (`157 B`, ignored/staged-delete)
  - `oracle_backend.log` (`1,250 B`, ignored), `oracle_frontend.log` (`291 B`, ignored)

---

## 5. Synchronization Verdict

1. **Are R6 Contracts & Core Source Synchronized for the Agent Team?** **YES.** `Oracle-Team-Repo` (`5714a22`) is **100% SHA-256 identical** to `D:\Project_new\Project` across all `src/` backend modules, R4.1/R4.2/R4.3 contracts, `tests/fixtures/agent_evaluation_loader.py`, R5.1/R5.2 fixture banks, R6 handover docs, and `frontend/src/`.
2. **Workspace Split Anomaly:** `Project` has `68` untracked and `69` staged/modified entries, while `Project-working` created a second Git repo bundling `ORACLE-Dataset` and `.env`. Development must standardize on **one** clean code repo (`Project`) with `ORACLE-Dataset` externalized (`D:\Project_new\ORACLE-Dataset`) and `Oracle-Team-Repo` relocated to a sibling directory (`../Oracle-Team-Repo`).
3. **Required Future Synchronization (Package 6):**
   - After rotating credentials and purging `.env` from Git history, commit clean `Project` milestone to `Vshn2k5/Project_Oracle.git`.
   - Unify `README.md` (updated to Stage 8.1/R6) and `.gitignore` across `Project` and `Oracle-Team-Repo`.
   - Preserve `ai_agents/` from `Oracle-Team-Repo` when integrating Stage 9–13 agent implementations.
   - Sync post-R6 core changes (e.g., `DEP-T12` lazy `__init__.py` exports, Stage 8.2 APIs, and these audit deliverables) to `Oracle-Team-Repo`.
