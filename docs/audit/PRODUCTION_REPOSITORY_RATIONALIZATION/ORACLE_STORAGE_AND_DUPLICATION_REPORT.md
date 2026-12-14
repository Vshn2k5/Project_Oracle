# Project Oracle — Storage and Duplication Report

**Audit Date:** 2026-12-14  
**Phase:** K — Storage Measurement & SHA-256 Duplication Analysis  
**Measurement Basis:** Direct filesystem walk + streaming SHA-256 hashing across `D:\Project_new\Project`, `D:\Project_new\Project-working`, `D:\Project_new\ORACLE-Dataset`, `D:\Project_new\Project\Oracle-Team-Repo`, and `D:\Project_new\` sibling artifacts. Zero unmeasured savings are claimed.

---

## 1. Measured Storage Distribution Across Workspaces

### 1A. Primary Production Workspace (`D:\Project_new\Project`)
| Category / Directory | Measured Size (MB) | Measured Bytes | File Count | Classification Summary |
|---|---:|---:|---:|---|
| `.venv/` (Python 3.13.14 active venv) | 1,257.57 | 1,318,658,644 | 51,187 | `GENERATED_REBUILDABLE` |
| `frontend/node_modules/` | 157.40 | 165,043,721 | 10,403 | `GENERATED_REBUILDABLE` |
| `oracleFrontend (2).zip` (root archive) | 48.97 | 51,347,058 | 1 | `DELETE_CANDIDATE` |
| `Oracle-Team-Repo/` (nested clone incl. `.git`) | 26.59 | 27,881,968 | 1,230 | `KEEP_INTEGRATION` (relocate outside) |
| `venv/` (stale Python 3.11.9 venv) | 24.85 | 26,053,273 | 1,819 | `GENERATED_REBUILDABLE` (delete candidate) |
| `.git/` | 8.28 | 8,686,257 | 883 | `KEEP_DEVELOPMENT` |
| `docs/` (incl. `stage8r/` 6.11 MB, `audit/` 0.21 MB) | 6.34 | 6,645,088 | 240 | `KEEP_TESTING` / `KEEP_DOCUMENTATION` / `KEEP_ACADEMIC_EVIDENCE` |
| `tests/` (incl. `fixtures/` 0.26 MB) | 4.21 | 4,414,496 | 115 | `KEEP_TESTING` |
| `data/` (`data/raw/Floods.pdf`) | 3.33 | 3,496,880 | 1 | `KEEP_TESTING` |
| `frontend/build/` | 2.88 | 3,017,255 | 6 | `GENERATED_REBUILDABLE` |
| `src/` (production Python backend) | 2.32 | 2,431,148 | 129 | `KEEP_PRODUCTION` |
| `Audits/` (14 reports + 8 PNG screenshots) | 2.19 | 2,299,615 | 22 | `KEEP_ACADEMIC_EVIDENCE` |
| `.gemini/` (IDE tool config) | 2.17 | 2,272,621 | 64 | `KEEP_DEVELOPMENT` |
| `frontend/public/` | 1.81 | 1,895,024 | 3 | `KEEP_PRODUCTION` |
| `scratch/` (`pre_r4_2`, `pre_r4_3`, `r5_1`) | 0.91 | 954,845 | 21 | `DELETE_CANDIDATE` / `ARCHIVE_HISTORICAL` |
| `frontend/src/` | 0.67 | 705,050 | 106 | `KEEP_PRODUCTION` / `KEEP_DEVELOPMENT` |
| `LLM.ipynb` + root scripts/configs | 0.25 | 265,672 | 15 | `KEEP_PRODUCTION` / `KEEP_INTEGRATION` / `KEEP_DEVELOPMENT` |
| `.pytest_cache/` | 0.13 | 139,340 | 5 | `GENERATED_REBUILDABLE` |
| `artifacts/oracle_extraction_bundle_v3.zip` | 0.04 | 47,102 | 1 | `ARCHIVE_HISTORICAL` |
| `reports/`, `.impeccable/`, root logs | 0.01 | 6,833 | 12 | `DELETE_CANDIDATE` / `KEEP_DEVELOPMENT` |
| **Total `D:\Project_new\Project`** | **1,551.06** | **1,626,401,190** | **66,269** | |

### 1B. Sibling Workspaces & External Dataset (`D:\Project_new\`)
| Workspace / Artifact | Measured Size (MB) | Measured Bytes | File Count | Notes |
|---|---:|---:|---:|---|
| `D:\Project_new\Project-working` (Total) | **775.72** | 813,402,911 | 12,723 | Contains `Project` snapshot + `ORACLE-Dataset` + `168.46 MB` `.git` |
| `└─ Project-working/.git` | 168.46 | 176,641,696 | 35 | Bloated by committed `ORACLE-Dataset` binary PDFs/images |
| `└─ Project-working/ORACLE-Dataset` (Total) | 540.29 | 566,533,737 | 12,146 | `332.09 MB` `.venv` + `208.20 MB` dataset assets |
| `   ├─ 01_raw/` (10 source PDFs) | 92.64 | 97,140,864 | 10 | Raw flood corpus |
| `   ├─ 05_visual_evidence/` | 61.80 | 64,798,087 | 49 | Rendered page PNGs + manifests |
| `   ├─ 11_benchmarks/` (incl. `_bench_emb_cache`) | 34.35 | 36,017,050 | 1,311 | Synthetic scaling benchmark cache + reports |
| `   ├─ 08_validated/` + `09_oracle_ready/` + `07_prepared_documents/` | 12.90 | 13,522,043 | 59 | Split batch PDFs + provenance JSONs (3x copies across stages) |
| `   ├─ 02_document_audit/` + `10_manifests/` + `13_embedding_cache/` + `04_extracted_tables/` + `scripts/` + `tests/` | 6.51 | 6,831,693 | 272 | Manifests, 142 embedding cache shards (`1.15 MB`), 62 tables, scripts |
| `D:\Project_new\ORACLE-Dataset` (Original root) | **252.41** | 264,670,920 | 6,163 | Orphaned `.venv` (`252.41 MB`) + `.pytest_cache` only |
| `D:\Project_new\venv` (Stray root venv) | **1.49** | 1,562,676 | 62 | Partial/unused root venv |
| `D:\Project_new\LLM-before-reset.ipynb` | **0.23** | 238,250 | 1 | Exact SHA-256 duplicate of `Project/LLM.ipynb` |
| `D:\Project_new\Neo4j-b56a0597-Created-2026-12-03.txt` | **<0.01** | ~150 | 1 | Plaintext credential export (`SECURITY_REMEDIATION`) |
| **Combined Footprint (`D:\Project_new\*`)** | **2,580.91** | **2,706,275,947** | **85,156** | Across `Project`, `Project-working`, `ORACLE-Dataset`, `venv`, sibling files |

---

## 2. Exact SHA-256 Verified Duplication Findings

1. **Exact Duplicates Inside `Project/` + `D:\Project_new\` (`2.03 MB` excess / `2,133,274 B`):**
   - `Project/LLM.ipynb` == `D:\Project_new\LLM-before-reset.ipynb` (`238,250 B`, SHA-256 `5ae364641611...`) -> `238,250 B` excess.
   - `frontend/build/images/documents-header-bg.jpg` == `frontend/public/images/documents-header-bg.jpg` (`888,728 B`) -> `888,728 B` excess (build artifact copy).
   - `frontend/build/images/oracle-login-bg.png` == `frontend/public/images/oracle-login-bg.png` (`885,414 B`) -> `885,414 B` excess (build artifact copy).
   - `frontend/build/oracle-logo.png` == `frontend/public/oracle-logo.png` (`120,882 B`) -> `120,882 B` excess (build artifact copy).
   - `0`-byte files (`mockOracleData.ts` + 3 empty `__init__.py` files) -> `0 B`.
2. **Exact Workspace Mirror Duplication (`Project` vs `Project-working` vs `Oracle-Team-Repo`):**
   - `528` files (`src/`, `tests/`, `docs/`, `Audits/`, `frontend/src/`, `scratch/`, `artifacts/`, root files + `oracleFrontend (2).zip` `48.97 MB`) are duplicated byte-for-byte between `Project/` and `Project-working/` (~`67.0 MB` working tree mirror + `168.46 MB` `.git`).
   - `516` files are duplicated between `Project/` and nested `Oracle-Team-Repo/` (`26.59 MB` incl. `.git`).
3. **Exact Duplicates Inside `ORACLE-Dataset/` (`9.35 MB` excess / `9,803,463 B`):**
   - Stage promotion copies identical split batch PDFs and `.provenance.json` files across `07_prepared_documents/`, `08_validated/`, and `09_oracle_ready/` (3 copies each, e.g. `DOC-a86344108039e891_B002_p028-035.pdf` `712,510 B x3`), plus identical embedding cache vectors replicated across `11_benchmarks/_bench_emb_cache/w_*` (`w_10p`..`w_358p`). Note: stage folder separation is intentional pipeline staging, not accidental waste, though `11_benchmarks/_bench_emb_cache` (`~34 MB`) can be pruned/regenerated if needed.
4. **Virtual Environment Proliferation (`1,867.41 MB` across 5 venvs):**
   - `Project/.venv` (`1,257.57 MB`) — **Authoritative**.
   - `Project-working/ORACLE-Dataset/.venv` (`332.09 MB`) — Active dataset venv.
   - `D:\Project_new\ORACLE-Dataset\.venv` (`252.41 MB`) — **Orphaned** duplicate dataset venv.
   - `Project/venv` (`24.85 MB`) — **Stale** Python 3.11.9 venv.
   - `D:\Project_new\venv` (`1.49 MB`) — **Stray** partial venv.

---

## 3. Recoverable Storage Breakdown (Strictly Measured Buckets)

| Recovery Category | Exact Candidate Artifacts | Measured Recoverable Size | Notes / Preconditions |
|---|---|---:|---|
| **1. Recoverable Without Information Loss (Exact Duplicates / Superseded Bundles)** | `../LLM-before-reset.ipynb` (`0.23 MB`), `Project/oracleFrontend (2).zip` (`48.97 MB`), `Project-working` duplicate working-tree code mirror (`~67.0 MB`, excl. `ORACLE-Dataset` & `.git`) | **~116.20 MB** *(or `49.20 MB` inside `Project` + `D:\Project_new` only)* | `oracleFrontend (2).zip` contains git history of teammate frontend; verify parity before deletion. |
| **2. Recoverable Through Archival (Move off active branch)** | `Project/scratch/` (`0.91 MB`), `Project/artifacts/oracle_extraction_bundle_v3.zip` (`0.04 MB`), unreferenced `stage8r` patches (`~0.35 MB`) | **~1.30 MB** | Only unreferenced patches; `rollback_r1_2.patch` & `rollback_r1_3.patch` must stay for tests. |
| **3. Recoverable Through External Storage Relocation** | `ORACLE-Dataset/` (`208.20 MB` data/scripts outside `.venv`) + `Project-working/.git` dataset object bloat (`~160 MB` vs `Project/.git`) + `Oracle-Team-Repo` relocated (`26.59 MB`) | **~234.79 MB** *(from code repo)* | Dataset stays on disk in external `D:\Project_new\ORACLE-Dataset\`, removed from Git history. |
| **4. Recoverable by Deleting Safely Reproducible Artifacts** | `Project/.venv` (`1,257.57 MB`), `Project/venv` (`24.85 MB`), `D:\Project_new\venv` (`1.49 MB`), `D:\Project_new\ORACLE-Dataset\.venv` (`252.41 MB`), `Project-working/ORACLE-Dataset/.venv` (`332.09 MB`), `frontend/node_modules` (`157.40 MB`), `frontend/build` (`2.88 MB`), `.pytest_cache` (`0.13 MB`), `oracle_*.log` (`<0.01 MB`), `11_benchmarks/_bench_emb_cache` (`~34.3 MB`) | **2,063.12 MB** *(Immediate zero-impact subset: `Project/venv` + `D:\Project_new\venv` + orphaned `ORACLE-Dataset/.venv` + `frontend/build` + `.pytest_cache` + logs = **281.76 MB**)* | Deleting active `.venv` / `node_modules` is only done for clean-packaging/Git archival and requires lockfile/install rebuild. |
| **5. Must Remain Occupied (Authoritative Repo & Active Dataset)** | `Project/src/` (`2.32 MB`), `Project/tests/` (`4.21 MB`), `Project/data/` (`3.33 MB`), `Project/docs/` (`6.34 MB`), `Project/Audits/` (`2.19 MB`), `Project/frontend/src+public` (`2.48 MB`), `Project/.git` (`8.28 MB`), root configs/notebooks (`0.25 MB`) + external `ORACLE-Dataset` data (`208.20 MB`) | **29.40 MB** *(Core Git repo)* + **208.20 MB** *(External Dataset)* | Plus active `Project/.venv` (`1,257.57 MB`) & `node_modules` (`157.40 MB`) while actively developing. |
