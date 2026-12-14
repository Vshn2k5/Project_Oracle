# Project Oracle — Comprehensive Production Repository Master Audit

**Audit Date:** 2026-12-14  
**Auditor Role:** Principal Software Architect, Senior Repository Maintenance Engineer, Python/TS Integration Specialist, DevOps & Quality Auditor  
**Execution Mode:** Strictly read-only, evidence-based inspection & offline verification (zero deletions, zero source edits, zero live Neo4j/Qwen calls).

---

## 1. Executive Summary

Project Oracle's authoritative production backend, hybrid GraphRAG retrieval, canonical Stage 8R agent contracts (`r4.1`/`r4.2`/`r4.3`), React/TypeScript frontend (`106` files), and `1,005`-test verification suite reside in **`D:\Project_new\Project`**, and are **already synchronized (`516` SHA-256 identical files)** with the shared team clone **`D:\Project_new\Project\Oracle-Team-Repo`** (`5714a22`). However, workspace hygiene, security posture, and end-to-end integration exhibit four urgent structural issues:

1. **Workspace Split & Duplication:** A second mirror repository (`D:\Project_new\Project-working`, `775.72 MB`) holds an identical copy of the code plus the entire `ORACLE-Dataset` (`540.29 MB`), leaving `D:\Project_new\ORACLE-Dataset` with only an orphaned `.venv` (`252.41 MB`). Meanwhile, `Project/` embeds `Oracle-Team-Repo/` as a nested Git clone (`26.59 MB`), a `48.97 MB` `oracleFrontend (2).zip`, a stale `venv/` (`24.85 MB`), and `137` uncommitted/untracked/modified Git entries.
2. **Critical Credential Exposure (`WRK-01`):** `.env` was committed in `D:\Project_new\Project` (`8ddcb16`, currently staged `D .env` while remaining in Git history) and is tracked at `HEAD` (`89529e2`) in `D:\Project_new\Project-working`; additionally, plaintext `D:\Project_new\Neo4j-b56a0597-Created-2026-12-03.txt` sits outside `.gitignore`. (`Oracle-Team-Repo` is clean.)
3. **Operational Integration Gaps:** Live AuraDB `d6cee752` still contains only the 3-chunk `Floods.pdf` pilot (`ISS-003`), while `10` approved Kochi pilot batches (`67` pages) sit un-ingested in `ORACLE-Dataset/09_oracle_ready/`, `135` Class B pages lack OCR (`ISS-012`), `12_extraction_cache/` is empty, and remote Colab Qwen3.5-9B-AWQ (`LLM.ipynb`) remains offline/localhost-only (`ISS-004`).
4. **Delegated Agent & Core Remaining Work (`22` items):** Specialist agent runtime (`Stage 9–13`) is delegated to the team (R6 handover complete), while core non-agent obligations—security remediation, Kochi ingestion, live Qwen bridge, `PERF-1` startup/WAN latency, OCR/tables/spatial, Stage 8.2 upload APIs, auth/rate-limiting, frontend completion, and CI/lockfiles—remain open in [ORACLE_CORE_SYSTEM_REMAINING_WORK_REGISTER.csv](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_CORE_SYSTEM_REMAINING_WORK_REGISTER.csv).

---

## 2. Deliverable Index

1. [ORACLE_PRODUCTION_REPOSITORY_MASTER_AUDIT.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_PRODUCTION_REPOSITORY_MASTER_AUDIT.md) — Executive synthesis & Q&A A–O
2. [ORACLE_FILE_AND_DIRECTORY_REGISTER.csv](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_FILE_AND_DIRECTORY_REGISTER.csv) — `569`-entry inventory & 13-class classification register (exact 20 columns)
3. [ORACLE_COMPONENT_INTEGRATION_MATRIX.csv](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_COMPONENT_INTEGRATION_MATRIX.csv) — `23`-component end-to-end integration matrix
4. [ORACLE_DEPENDENCY_AND_REFERENCE_MAP.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_DEPENDENCY_AND_REFERENCE_MAP.md) — Entry points, AST/TS imports, test->doc refs, Phase I dependencies
5. [ORACLE_REQUIRED_AND_UNWANTED_ARTIFACTS.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_REQUIRED_AND_UNWANTED_ARTIFACTS.md) — Phases D, F (Dataset), G (LLM), H (Backend/FE), J (Docs)
6. [ORACLE_CURRENT_AND_PROPOSED_DIRECTORY_TREE.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_CURRENT_AND_PROPOSED_DIRECTORY_TREE.md) — Actual vs proposed tree & relocation impact
7. [ORACLE_CORE_SYSTEM_REMAINING_WORK_REGISTER.csv](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_CORE_SYSTEM_REMAINING_WORK_REGISTER.csv) — `22` remaining non-agent & boundary work items
8. [ORACLE_CLEANUP_MIGRATION_AND_ROLLBACK_PLAN.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_CLEANUP_MIGRATION_AND_ROLLBACK_PLAN.md) — Pre-cleanup security gate + Packages 1–7 with rollback
9. [ORACLE_GIT_AND_TEAM_SYNC_REPORT.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_GIT_AND_TEAM_SYNC_REPORT.md) — Git audit, secret exposure, `Project` vs `Oracle-Team-Repo` diff
10. [ORACLE_STORAGE_AND_DUPLICATION_REPORT.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_STORAGE_AND_DUPLICATION_REPORT.md) — Measured storage & SHA-256 duplicates across `2,580.91 MB`
11. [ORACLE_FINAL_AUDIT_ACCEPTANCE_REPORT.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_FINAL_AUDIT_ACCEPTANCE_REPORT.md) — Verification logs, baseline reconciliation, readiness verdict

---

## 3. Master Audit Acceptance Answers (Section 21: Questions A through O)

### A. What is the authoritative production repository?
**`D:\Project_new\Project`** (`https://github.com/Vshn2k5/Project_Oracle.git`, branch `main`, `HEAD 2cf8ebe`) is the authoritative production workspace (`1,551.06 MB`, active `.venv` Python `3.13.14`, `129` `src/` files, `106` `frontend/src/` files, `1,005` pytest tests). `D:\Project_new\Project-working` is a mirror snapshot containing an identical copy of the code plus `ORACLE-Dataset/` and a mistakenly committed `.env`. `D:\Project_new\Project\Oracle-Team-Repo` is the shared team Git clone synchronized with `Project` on all `516` shared files plus `ai_agents/README.md`.

### B. What is genuinely required to run the application?
`src/` (`129` Python modules across `api`, `config`, `embeddings`, `extraction`, `ingestion`, `knowledge_graph`, `models`, `retrieval`, `agents`), `launch_oracle.py`, `start_oracle.bat`, `frontend/src/` + `frontend/public/` + `frontend/package*.json` (built via Vite), `pyproject.toml`, local untracked `.env` & `frontend/.env.local`, active `.venv` (`1,257.57 MB`) & `frontend/node_modules` (`157.40 MB`), plus Neo4j AuraDB (`d6cee752`) and (for LLM extraction/future agents) Qwen/Gemini credentials.

### C. What is required for continued development?
All runtime assets plus: `pyproject.toml` (`[dev]`/`[dataset]`), `pytest.ini`, `.env.example`, `.gitignore`, `src/evaluation/__init__.py` (Stage 15 placeholder), `LLM.ipynb` (Colab Qwen notebook), `frontend/src/data/mock/*` (preview mode), `.git/`, and `docs/stages/stage8r/R6_AGENT_DEVELOPMENT_HANDOVER/` + `R5_3_DEPENDENCY_COMPATIBILITY/`.

### D. What is required for testing and academic evidence?
- **Testing (`94` items):** `tests/` (`1,005` collected tests + `tests/fixtures/`), `src/extraction/fixture_provider.py`, `data/raw/Floods.pdf` (`3.33 MB`, required by `tests/conftest.py`), `docs/stages/stage8r/R5_1_*/*.json` & `R5_2_*/*.json` (loaded by `tests/fixtures/agent_evaluation_loader.py`), and test-asserted `docs/audit/2026-12-06/ORACLE_MASTER_AUDIT_REPORT.md`, `R1_1`/`R1_2`/`R1_3` reports, `rollback_r1_2.patch`, and `rollback_r1_3.patch`.
- **Academic Evidence (`190` items):** `Audits/` (`14` milestone reports + `8` PNG screenshots), `docs/Stage2_Final_Report.md`, `docs/Stage3_Final_Report.md`, `docs/query_workload.md`, `docs/audit/2026-12-06/*`, and Stage 8R `R1.1–R6` reports/JSON evidence.

### E. What components have been developed but remain disconnected?
Of `23` audited components ([ORACLE_COMPONENT_INTEGRATION_MATRIX.csv](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_COMPONENT_INTEGRATION_MATRIX.csv)):
- **`ORACLE-Dataset` (`09_oracle_ready/` `10` batches / `67` pages) -> AuraDB:** Split workspace path + un-executed batch ingestion (`ISS-003`).
- **Extracted Tables (`04_extracted_tables/`, `62` files) & Visual Evidence (`49` files) -> Ingestion:** Prepared on disk, not wired into `ControlledIngestionService`.
- **`PersistentExtractionCache` (`src/extraction/cache.py`) <-> `12_extraction_cache/`:** Code implemented & unit-tested; dataset cache folder empty (`0` files).
- **Qwen3.5-9B-AWQ (`LLM.ipynb`) <-> Backend (`OpenAICompatibleLLMProvider`):** Offline/localhost-only (`127.0.0.1:8000`), zero `LLM_*` keys in `.env`, `Settings` defaults to Gemini (`ISS-004`).
- **Canonical Agent Contracts (`r4.1`/`r4.2`/`r4.3`) <-> Team Agents & API:** Frozen & verified, but `Stage 9–13` execution/agents/debate/mediator/verifier and `/decisions/query` remain unimplemented (team-delegated); `DEP-T12` eager `neo4j` import blocks minimal `[agent]` venvs.
- **Frontend AskOracle/History/Path UI <-> Backend:** Live for read-only/search (`14` routes); disabled/mocked for synthesis, history, upload, auth, and shortest-path.

### F. Which implementations are obsolete or duplicated?
- **Exact SHA-256 duplicates:** `D:\Project_new\LLM-before-reset.ipynb` (identical to `Project/LLM.ipynb`, `238,250 B`), `Project-working/` code mirror (`528` files identical to `Project/`), `frontend/build/` asset copies (`1.81 MB`).
- **Superseded / dead artifacts:** `oracleFrontend (2).zip` (`48.97 MB`), `artifacts/oracle_extraction_bundle_v3.zip` (`47 KB`), `src/models/agent.py` (legacy dataclass stub kept only for `DEP-T20`), legacy root CLIs (`ingest.py`, `ingest_smoke_test.py`, `retrieve.py`), `6` dead `frontend/src/` files (`authApi.ts`, `documentApi.ts`, `mockOracleData.ts`, `PlaceholderPage.tsx`, `types/document.ts`, `types/evidence.ts`), stale `Project/venv/` (`24.85 MB`), stray `D:\Project_new\venv\` (`1.49 MB`), and orphaned `D:\Project_new\ORACLE-Dataset\.venv\` (`252.41 MB`).

### G. What should eventually be archived?
Move to `archive/historical/` (Package 2): `artifacts/oracle_extraction_bundle_v3.zip`, `scratch/r5_1/raw_captures.json`, `ingest_smoke_test.py`, and unreferenced `stage8r` `rollback_*.patch` files (**preserving** `rollback_r1_2.patch` & `rollback_r1_3.patch` in place for tests); deprecate `src/models/agent.py` after Stage 9–10 completion.

### H. What can safely be removed after approval?
- **Package 1 (`281.76 MB` immediate, zero info loss):** `Project/venv/` (`24.85 MB`), `D:\Project_new\venv/` (`1.49 MB`), orphaned `D:\Project_new\ORACLE-Dataset\.venv/` (`252.41 MB`) + `.pytest_cache/`, `frontend/build/` (`2.88 MB`), `frontend/dist/` (`0 B`), `reports/` (`0 B`), `frontend/.kilo/.gitignore`, `.pytest_cache/`, `__pycache__/`, `oracle_backend.log`, `oracle_frontend.log`.
- **Package 2 (`49.20 MB` duplicates/scratch):** `../LLM-before-reset.ipynb`, `oracleFrontend (2).zip`, `scratch/pre_r4_2/*`, `scratch/pre_r4_3/*`, `scratch/r5_1/pre_r51_tree_hashes.json`.
- **Package 5 (post-validation):** `6` dead `frontend/src/` files.

### I. What should remain outside the production repository?
- **`ORACLE-Dataset/` (`208.20 MB` corpus/manifests/caches + single `.venv`)** — must be re-unified at `D:\Project_new\ORACLE-Dataset\` outside any Git repo (only `data/raw/Floods.pdf` stays in `Project/` for tests).
- **`Oracle-Team-Repo/` (`26.59 MB`)** — relocate outside `Project/` to `D:\Project_new\Oracle-Team-Repo\`.
- **Secrets (`.env`, `frontend/.env.local`) & `LLM.ipynb` Drive weights (`/content/drive/MyDrive/Oracle_Models/...`)** — never committed to Git.

### J. What problems remain unresolved?
`22` tracked items in [ORACLE_CORE_SYSTEM_REMAINING_WORK_REGISTER.csv](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_CORE_SYSTEM_REMAINING_WORK_REGISTER.csv), topped by: **`WRK-01` (P0 Critical)** `.env` in Git history/`Project-working` HEAD + plaintext `Neo4j-*.txt`; **`ISS-003` (P0)** Kochi corpus ingestion; **`ISS-004` (P0)** live Qwen server & tunnel; **`ISS-014`/`PERF-1`** startup (`37.6–102.3s`) & AuraDB WAN latency (`3.27s` median); **`ISS-012`/`013`** OCR (`135` pages), tables (`62`), spatial (`0`), missing municipal acquisitions (`10`); **`Stage 8.2`** upload/job APIs; **`ISS-011`** auth/rate-limiting; **frontend completion**, **claim polarity backfill**, **ALLOCATES/FUNDS mismatch (`ISS-009`)**, **Neo4j `01N01`/`01N52` warnings**, **CI/Docker (`ISS-018`)**, **lockfile & Pyrefly (`ISS-020`)**, **`DEP-T12` lazy imports**, and **team-delegated Stage 9–13/15 (`WRK-22`)**.

### K. What should the final directory structure look like?
See [ORACLE_CURRENT_AND_PROPOSED_DIRECTORY_TREE.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_CURRENT_AND_PROPOSED_DIRECTORY_TREE.md): clean `Project/` separating `src/`, `frontend/`, `scripts/cli/`, `notebooks/`, `data/`, `tests/`, `docs/` (7-tier), and `archive/historical/`, with `ORACLE-Dataset/` and `Oracle-Team-Repo/` as sibling directories under `D:\Project_new\`.

### L. How much storage can potentially be recovered?
Measured across `2,580.91 MB` (`D:\Project_new\*`):
- **Immediate zero-risk delete (`Package 1`):** **`281.76 MB`** (stale/orphaned venvs, caches, logs, `frontend/build/`).
- **Duplicate & superseded archive removal (`Package 2` + `Project-working` mirror reconciliation):** **`~116.20 MB`** (`49.20 MB` in `Project` + `../LLM-before-reset.ipynb`, plus `~67 MB` duplicate working-tree code in `Project-working` and `~160 MB` bloated `Project-working/.git` once dataset is un-tracked).
- **Externalized from `Project/` (`Oracle-Team-Repo`):** **`26.59 MB`**.
- **All rebuildable artifacts (if cleaning active `.venv`/`node_modules` for cold archival):** **`2,063.12 MB`**.

### M. What must be completed before physical cleanup?
1. **`WRK-01` Security Remediation:** Rotate AuraDB credentials, purge `.env` from `Project` & `Project-working` Git history, and remove `Neo4j-b56a0597-Created-2026-12-03.txt`.
2. **Environment Snapshot:** Export `pip list` / lockfile before altering any `.venv` (Package 4).
3. **`WRK-16` (`DEP-T12`) & Reference Preservation:** Ensure test-loaded `docs/stages/stage8r/` JSONs/patches and `data/raw/Floods.pdf` remain path-valid.
4. **Explicit User Authorization** for each cleanup package (Package 5/6 after Stage 9–14 milestones).

### N. What is the safest migration and rollback procedure?
Execute [ORACLE_CLEANUP_MIGRATION_AND_ROLLBACK_PLAN.md](file:///D:/Project_new/Project/docs/audit/PRODUCTION_REPOSITORY_RATIONALIZATION/ORACLE_CLEANUP_MIGRATION_AND_ROLLBACK_PLAN.md) sequentially: Security Gate -> Package 1 (rebuildable caches/stale venvs) -> Package 2 (duplicates/archive) -> Package 3 (docs) -> Package 4 (deps/lockfile) -> Package 5 (post-dev `src`/`frontend`/dataset structure) -> Package 6 (team sync) -> Package 7 (full verification), taking mirror Git backups and verifying after each step.

### O. Is the shared team repository synchronized with the authoritative development baseline?
**YES for source, contracts, fixtures, and frontend (`516` SHA-256 identical files)**; `Oracle-Team-Repo` (`5714a22`) differs only in having `ai_agents/README.md` (`347 B`), a `240 B` `README.md`, and a `1,217 B` `.gitignore`, while cleanly excluding `Project`'s `34` local scratch/build/zip/log/env files.
