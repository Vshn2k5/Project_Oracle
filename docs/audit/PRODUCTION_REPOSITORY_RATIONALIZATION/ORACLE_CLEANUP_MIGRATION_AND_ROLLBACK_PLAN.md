# Project Oracle — Safe Cleanup, Migration, and Rollback Plan

> [!CAUTION]
> **DO NOT EXECUTE ANY CLEANUP PACKAGE AUTOMATICALLY.** This plan is a controlled post-audit roadmap. Execute physical cleanups **only** after resolving the Pre-Cleanup Security Gate, completing remaining Stage 9–14 development/integration milestones (where indicated), and obtaining explicit user authorization.

---

## Pre-Cleanup Security Gate (`WRK-01` — Mandatory Before Any Git Commit/Push/Cleanup)

- **Preconditions:** Direct access to Neo4j AuraDB console and local backup of untracked `.env` / `frontend/.env.local`.
- **Exact Affected Paths:** `D:\Project_new\Project\.env` (in `Project_Oracle.git` commit `8ddcb16`), `D:\Project_new\Project-working\.env` (tracked in `Project-working-.git` HEAD `89529e2`), `D:\Project_new\Neo4j-b56a0597-Created-2026-12-03.txt`.
- **Recommended Action:** (1) Rotate Neo4j AuraDB credentials immediately; (2) scrub `.env` from `Project` and `Project-working` Git history (`git filter-repo --path .env --invert-paths` on isolated mirror backups); (3) move `Neo4j-b56a0597-Created-2026-12-03.txt` to an encrypted vault and remove the plaintext file; (4) verify `.gitignore` blocks `.env`, `.env.*` (except `.env.example`), and `*.log`.
- **Supporting Evidence:** Phase L Git audit (`8ddcb16` & `89529e2`); `Oracle-Team-Repo` verified clean.
- **Expected Benefits:** Eliminates credential leakage across local and remote Git histories.
- **Potential Breakage:** Old `.env` credentials stop authenticating after rotation until updated locally.
- **Required Backups:** Mirror clone (`git clone --mirror`) of both repos before history rewrite.
- **Rollback Procedure:** Restore `.git` mirror backup locally (never push un-scrubbed mirror).
- **Verification Commands:** `git log --all -- .env` (empty output); `D:\Project_new\Project\.venv\Scripts\python.exe launch_oracle.py --validate-only` (or env check).
- **Required Approval:** Explicit owner & security sign-off.

---

## Package 1 — Safe Generated & Rebuildable Artifact Cleanup (`281.76 MB` immediate; `2,063.12 MB` total rebuildable)

- **Preconditions:** Confirm `uvicorn`, Vite, and `pytest` processes are stopped; verify `Project/.venv` (`1,257.57 MB`) is active and NOT deleted during active development unless performing a clean lockfile rebuild.
- **Exact Affected Paths:**
  - Immediate safe deletes (`281.76 MB`): `D:\Project_new\Project\venv\` (`24.85 MB`), `D:\Project_new\venv\` (`1.49 MB`), `D:\Project_new\ORACLE-Dataset\.venv\` (`252.41 MB` orphaned duplicate), `D:\Project_new\ORACLE-Dataset\.pytest_cache\`, `Project/frontend/build/` (`2.88 MB`), `Project/frontend/dist/` (`0 B`), `Project/reports/` (`0 B`), `Project/frontend/.kilo/.gitignore`, `Project/.pytest_cache/` (`0.13 MB`), `Project/**/__pycache__/`, `Project/oracle_backend.log`, `Project/oracle_frontend.log`.
  - Gitignore-only during active dev (rebuildable on clean setup): `Project/.venv/` (`1,257.57 MB`), `Project/frontend/node_modules/` (`157.40 MB`), `Project-working/ORACLE-Dataset/.venv/` (`332.09 MB`).
- **Recommended Action:** Remove stale/orphaned venvs (`Project/venv`, `D:\Project_new\venv`, orphaned `D:\Project_new\ORACLE-Dataset\.venv`), ephemeral logs, empty directories, `.pytest_cache`, `__pycache__`, and `frontend/build/` (rebuilt via `npm run build` at deploy).
- **Supporting Evidence:** Phase K storage measurements (`Project/venv` points to `E:\`, `D:\Project_new\ORACLE-Dataset\.venv` is orphaned from dataset payload); `launch_oracle.py` uses `Project/.venv`.
- **Expected Benefits:** Immediately recovers **`281.76 MB`** with zero source loss and eliminates interpreter confusion across 5 venvs.
- **Potential Breakage:** `vite preview` requires running `npm run build` to recreate `frontend/build/`. Deleting active `Project/.venv` before Package 4 lockfile exists would break reproducibility.
- **Required Backups:** Snapshot `pip list --format=json` from `Project/.venv` and `ORACLE-Dataset/.venv` before touching any environment.
- **Rollback Procedure:** Re-run `pytest`, `npm run build`, or recreate venvs from `pyproject.toml`/`requirements.txt`.
- **Verification Commands:** `D:\Project_new\Project\.venv\Scripts\python.exe -m pip check`; `D:\Project_new\Project\.venv\Scripts\python.exe -m pytest -m "not integration and not embedding_integration" -q`; `npx --prefix D:\Project_new\Project\frontend tsc --noEmit`.
- **Required Approval:** Repository maintainer approval.

---

## Package 2 — Historical Archival & Duplicate Removal (`50.16 MB` direct)

- **Preconditions:** Confirm `frontend/` builds cleanly (`npm run build`), `LLM.ipynb` matches `../LLM-before-reset.ipynb` (`5ae36464...`), and `stage8r` R5.1 JSONs are intact.
- **Exact Affected Paths:**
  - Delete exact duplicates/redundant zips (`49.20 MB`): `D:\Project_new\LLM-before-reset.ipynb` (`0.23 MB`), `D:\Project_new\Project\oracleFrontend (2).zip` (`48.97 MB`), `Project/scratch/pre_r4_2/*`, `Project/scratch/pre_r4_3/*`, `Project/scratch/r5_1/pre_r51_tree_hashes.json`.
  - Move to `archive/historical/` (`~0.96 MB`): `Project/artifacts/oracle_extraction_bundle_v3.zip` (`47 KB`), `Project/scratch/r5_1/raw_captures.json` (`654 KB`), `Project/ingest_smoke_test.py`, and unreferenced `docs/stages/stage8r/**/rollback_*.patch` (excluding `rollback_r1_2.patch` & `rollback_r1_3.patch`).
- **Recommended Action:** Delete verified SHA-256 duplicates and temporary `scratch/pre_r4_*` copies; archive remaining historical artifacts under `archive/historical/`.
- **Supporting Evidence:** Phase C reference scan (`0` incoming imports to `scratch/`, `artifacts/`, or `oracleFrontend (2).zip`); Phase K SHA-256 match (`LLM.ipynb` == `LLM-before-reset.ipynb`).
- **Expected Benefits:** Recovers `49.20 MB` permanently and clears cluttered root/scratch directories.
- **Potential Breakage:** Moving `rollback_r1_2.patch` or `rollback_r1_3.patch` would break `test_iss007a_v_independent_verification.py` / `test_iss007b_v_independent_verification.py`—both MUST remain in place.
- **Required Backups:** Offline zip archive of `oracleFrontend (2).zip` and `scratch/` stored outside repo for 30 days.
- **Rollback Procedure:** Restore files from offline backup archive.
- **Verification Commands:** `D:\Project_new\Project\.venv\Scripts\python.exe -m pytest tests/test_iss007a_v_independent_verification.py tests/test_iss007b_v_independent_verification.py -q`.
- **Required Approval:** Maintainer + academic lead approval (for `oracleFrontend (2).zip` & `scratch/`).

---

## Package 3 — Documentation Consolidation

- **Preconditions:** Confirm which `docs/` paths are asserted by `tests/fixtures/agent_evaluation_loader.py` and `tests/test_iss007*`.
- **Exact Affected Paths:** `Project/README.md`, `Project/Audits/*` (`2.19 MB`, 14 reports + 8 PNGs), `Project/docs/Stage2_Final_Report.md`, `Project/docs/Stage3_Final_Report.md`, `Project/docs/query_workload.md`, `Project/docs/stages/stage8r/` (preserve test-loaded JSONs & test-asserted reports/patches in place).
- **Recommended Action:** Rewrite root `README.md` (`ISS-022`) to reflect Stage 8.1/R6 actual status; move `Audits/` into `docs/evidence/audits/` and `docs/evidence/screenshots/stage8_1/`; organize `docs/` into the 7-tier hierarchy (`architecture/`, `api/`, `handover/`, `audit/`, `evidence/`, `stages/stage8r/`).
- **Supporting Evidence:** Phase J & `ISS-022` confirm `README.md` is stuck at Stage 1 and `Audits/` duplicates `docs/` as a top-level reporting folder.
- **Expected Benefits:** Accurate onboarding entry point and unified documentation tree without breaking test path assertions.
- **Potential Breakage:** Moving `docs/stages/stage8r/R5_1_*/*.json`, `R5_2_*/*.json`, `docs/audit/2026-12-06/ORACLE_MASTER_AUDIT_REPORT.md`, or `R1_1`/`R1_2`/`R1_3` reports/patches would fail existing tests.
- **Required Backups:** Git commit of docs tree prior to reorganization.
- **Rollback Procedure:** `git checkout -- docs/ Audits/ README.md`.
- **Verification Commands:** `D:\Project_new\Project\.venv\Scripts\python.exe -m pytest tests/test_r5_2_controlled_agent_fixtures.py tests/test_iss007a_v_independent_verification.py tests/test_iss007b_v_independent_verification.py -q`.
- **Required Approval:** Maintainer & team documentation sign-off.

---

## Package 4 — Dependency and Configuration Rationalization

- **Preconditions:** Complete Package 1; capture clean baseline of `Project/.venv` (`pip list --format=json`) and R5.3 `R53_DECLARED_AND_INSTALLED_DEPENDENCIES.csv`.
- **Exact Affected Paths:** `Project/pyproject.toml`, `Project/requirements.txt`, `Project/.gitignore`, `Project/.env.example`, `Project-working/ORACLE-Dataset/pyproject.toml`.
- **Recommended Action:** (1) Split `pyproject.toml` optional extras cleanly (`[agent]` minimal runtime, `[dev]` with `pytest` + `pytest-cov`, `[gemini]`, `[dataset]`); (2) evaluate removing 5–6 unused core packages (`networkx`, `PyYAML`, `requests`, `scikit-learn`, `scipy`; move `pandas` to `[dataset]`); (3) replace raw `pip freeze` `requirements.txt` with a generated lockfile (`uv.lock` / `pip-compile`) and upper-bound constraints; (4) resolve 44 Pyrefly strict diagnostics so `preset = "default"` passes (`ISS-020`); (5) expand `.gitignore` for `*.log`, `scratch/`, `artifacts/`, `*.zip`, `frontend/build/`.
- **Supporting Evidence:** Phase I (`requirements.txt` omits `pytest`, 6 core packages unused in `src/`/`tests/`, `R5.3` `DEP-T02/T22`).
- **Expected Benefits:** Reproducible clean installs, smaller minimal agent environments, and clean `git status`.
- **Potential Breakage:** Removing `pandas`/`requests` before verifying all transitive or notebook assumptions could break helper scripts; upgrading/pinning must be verified in a fresh disposable venv.
- **Required Backups:** Copy original `pyproject.toml`, `requirements.txt`, and `pip freeze` output.
- **Rollback Procedure:** Restore `pyproject.toml` and `requirements.txt` from Git.
- **Verification Commands:** Fresh venv `pip install -e ".[dev]"` -> `pip check` -> `pytest -m "not integration and not embedding_integration"`.
- **Required Approval:** Lead engineer approval.

---

## Package 5 — Production Source, Frontend & External Dataset Organization

- **Preconditions:** Execute **after** Stage 9–14 development or in coordinated sprint; ensure Pre-Cleanup Security Gate & Package 4 complete.
- **Exact Affected Paths:**
  - `Project/src/extraction/__init__.py`, `src/knowledge_graph/__init__.py`, `src/models/__init__.py` (`DEP-T12` lazy `__getattr__` exports).
  - `Project/frontend/src/` 6 dead files (`authApi.ts`, `documentApi.ts`, `mockOracleData.ts`, `PlaceholderPage.tsx`, `types/document.ts`, `types/evidence.ts`) + `12` `oxlint` warnings (`ISS-021`).
  - `Project/LLM.ipynb` -> `Project/notebooks/LLM_Qwen35_Colab_vLLM.ipynb`; `Project/ingest.py` & `retrieve.py` -> `Project/scripts/cli/`.
  - `Project-working/ORACLE-Dataset/` (`540.29 MB`) -> re-unify at `D:\Project_new\ORACLE-Dataset\` (and update `Project/.venv` editable `.pth` + `ORACLE_PROJECT_ROOT`), removing `Project-working/` redundant Git mirror once reconciled.
- **Recommended Action:** Apply `DEP-T12` lazy imports; remove 6 dead frontend files; move root notebook/CLIs into `notebooks/` and `scripts/cli/`; re-unify `ORACLE-Dataset/` outside any Git repo.
- **Supporting Evidence:** Phase C (`0` imports on 6 dead FE files), Phase I (`DEP-T12`), Phase F (`preparation_state.json` references `D:\Project_new\ORACLE-Dataset`).
- **Expected Benefits:** Clean root directory, working minimal `[agent]` venv, zero dead frontend modules, and proper separation of 208 MB binary dataset from code Git.
- **Potential Breakage:** Moving `ORACLE-Dataset` breaks `Project/.venv`'s `oracle-dataset.pth` until `pip install -e D:\Project_new\ORACLE-Dataset --no-deps` is re-run; moving `ingest.py`/`retrieve.py` changes CLI invocation path.
- **Required Backups:** Tag Git milestone before structural moves; backup `10_manifests/` & `13_embedding_cache/`.
- **Rollback Procedure:** `git reset --hard <pre-package-5-tag>` and restore paths.
- **Verification Commands:** Isolated minimal-env `python -c "import src.agents"` (no `neo4j`); `npx --prefix frontend tsc --noEmit`; `npm --prefix frontend run lint`; `npm --prefix frontend run build`; `pytest` in both `Project` and `ORACLE-Dataset`.
- **Required Approval:** Explicit owner + team lead approval.

---

## Package 6 — Final Team Synchronization

- **Preconditions:** Packages 1–5 committed cleanly on `Project` (`Vshn2k5/Project_Oracle.git`) with zero `.env` in history.
- **Exact Affected Paths:** `D:\Project_new\Project\Oracle-Team-Repo\` (relocate to `D:\Project_new\Oracle-Team-Repo\`), `README.md`, `.gitignore`, `ai_agents/`, `src/`, `tests/`, `docs/`.
- **Recommended Action:** Move `Oracle-Team-Repo` out of `Project/` to `D:\Project_new\Oracle-Team-Repo`; merge/sync updated `README.md`, `.gitignore`, `DEP-T12` fixes, Stage 8.2+ updates, and audit docs while preserving team `ai_agents/` contributions.
- **Supporting Evidence:** Phase L (`516` files already identical; `Oracle-Team-Repo` holds `ai_agents/README.md` and clean history).
- **Expected Benefits:** Eliminates nested `.git` repository inside `Project/` and establishes one clean team sync workflow.
- **Potential Breakage:** Overwriting `ai_agents/` if synced carelessly—always pull/merge `Oracle-Team-Repo` rather than force-pushing.
- **Required Backups:** Bundle/mirror clone of `Oracle-Team-Repo` before merge.
- **Rollback Procedure:** `git -C ../Oracle-Team-Repo reset --hard <pre-sync-sha>`.
- **Verification Commands:** `git status`; `diff`/SHA-256 parity check across `src/`, `tests/`, `frontend/src/`, `docs/stages/stage8r/`.
- **Required Approval:** Team lead + all active contributors.

---

## Package 7 — Final Post-Cleanup Verification

- **Preconditions:** Packages 1–6 completed.
- **Exact Affected Paths:** Entire `D:\Project_new\Project`, `D:\Project_new\ORACLE-Dataset`, `D:\Project_new\Oracle-Team-Repo`.
- **Recommended Action:** Execute full offline + frontend + dataset + security verification suite and archive clean baseline evidence.
- **Supporting Evidence:** Phase N offline verification baseline (`1,005` Python tests + `3` dataset tests + frontend `tsc`/`oxlint`/`build`/`node --test`).
- **Expected Benefits:** Confirms zero regressions, clean `git status`, reproducible environment, and zero leaked secrets.
- **Potential Breakage:** Any un-updated path reference in tests/scripts will surface here before release.
- **Required Backups:** Tagged release commit on clean tree.
- **Rollback Procedure:** Revert to pre-cleanup Git tag if any verification gate fails.
- **Verification Commands:**
  - `D:\Project_new\Project\.venv\Scripts\python.exe -m pip check`
  - `D:\Project_new\Project\.venv\Scripts\python.exe -m pytest -m "not integration" -q`
  - `D:\Project_new\ORACLE-Dataset\.venv\Scripts\python.exe -m pytest -q`
  - `npm --prefix D:\Project_new\Project\frontend run lint && npx --prefix D:\Project_new\Project\frontend tsc --noEmit && npm --prefix D:\Project_new\Project\frontend run build && node --test D:\Project_new\Project\frontend\src\utils\evidenceCoverage.test.mjs`
  - `git -C D:\Project_new\Project log --all -- .env` (must return empty)
- **Required Approval:** Final sign-off by project lead.
