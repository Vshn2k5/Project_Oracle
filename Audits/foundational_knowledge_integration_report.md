# Project Oracle — Foundational Knowledge Integration Report

**Date:** 2026-12-04  
**Project Workspace:** `d:\Project_new\Project`  
**External Preparation Workspace:** `D:\Project_new\ORACLE-Dataset`  
**Target Live Graph:** Neo4j AuraDB Free `d6cee752` (`encrypted neo4j+s://`, `Neo4j Kernel 5.27-aura`)

---

## 1. Verified Baseline & Architectural Preservations

All existing Stage 7.1, Stage 8, and Stage 8.1 production components and data invariants were preserved without modification:
- **Neo4j AuraDB Free (`d6cee752`):** Maintained strictly unmutated at **`32` nodes**, **`48` relationships**, **`1` real `Document`** (`DOC-47556119c8318226`), `3` chunks, `16` domain entities, `5` domain relationships, `6` claims, `6` evidence records, **`0` synthetic documents**, and `15` schema objects (`11` constraints, `2` range indexes, `1` full-text index `chunk_text_index`, `1` vector index `chunk_embedding` 384-D cosine).
- **Retained Stack:** PyMuPDF PDF reading, CPU `all-MiniLM-L6-v2` (384-D normalized embeddings), fixed municipal ontology, hybrid GraphRAG retrieval, FastAPI backend, React 19 + TypeScript + Vite frontend (`frontend/`), and Windows launcher scripts.
- **Deferred Remote LLM & Untouched External Services:** Remote LLM extraction (Colab/vLLM/Gemini), Neo4j Desktop (`neo4j://127.0.0.1:7687`), and paid tiers were neither started nor altered.

---

## 2. External Workspace Architecture & Environment Isolation

`D:\Project_new\ORACLE-Dataset` establishes a self-contained `15`-stage preparation layout (`01_raw/` through `15_rejected/`, plus `scripts/` and `tests/`), holding **zero** `.env` files or Neo4j/LLM secrets.
- **`D:\Project_new\ORACLE-Dataset\.venv`:** Python `3.13.14` with lightweight packages only (`pymupdf 2.2`, `pandas 3.1.2`, `openpyxl 3.1.5`, `pytest 9.2.0`; `sentence_transformers` verified **absent**).
- **`d:\Project_new\Project\.venv`:** Preserved untouched (`pymupdf 1.28.2`, `neo4j 6.2.0`, `fastapi 0.165.1`). Cross-environment batch ingestion automatically delegates from `ORACLE-Dataset` into `Project\.venv`.

---

## 3. Source Acquisition Catalog & Corpus Status

`10_manifests/source_acquisition_catalog.{csv,json}` tracks `20` authoritative flood-governance items (`CAT-001`–`CAT-020`):
- **`10 downloaded_available`** (`97,135,579` bytes / `92.64 MiB`, `1,683` PDF pages, `0` exact duplicates): DM Act `2005`, NDMP `2019`, Kerala SDMP `2016`, Kerala Orange Book `2026`, KSDMA Malayalam Preparedness Booklet, Ernakulam DDMP `2015`, KSDMA LSGDM Report `2019`, Kerala Floods `2018` Memorandum 1, MHA SDRF/NDRF Norms, KSDMA Flood Probability Report `2022`.
- **`4 portal_check_or_manual_download_required`:** NDMA Urban Flooding Guidelines (`CAT-002`), Kerala SDMP Annexures (`CAT-005`), Kerala PDNA 2018 (`CAT-011`), CPHEEO/MoHUA Urban Flooding SOP (`CAT-015`).
- **`6 manual_portal_acquisition_required`:** Kochi Master Plan 2040 (`CAT-012`), Municipal Budgets (`CAT-013`), AMRUT/CSML Infrastructure (`CAT-014`), Operation Breakthrough (`CAT-017`), KMRL IURWTS (`CAT-018`), Kerala Municipality & Town Planning Acts (`CAT-019`).

---

## 4. Page-Level Document Audit & Kochi/Ernakulam Curation

- **Page-level audit (`02_document_audit/`, `55.8581s`):** Inspected all `1,683` pages across `10` PDFs (`A=1,531`, `B=135`, `C=1,025`, `D=1,172`, `E=220`, `F=591` non-exclusive flags; `classification_basis = heuristic_automated`). Identified `3` fully scanned PDFs (`0` native text chars: `mha_sdrf_ndrf_norms.pdf`, `disaster_management_act_2005.pdf`, `ksdma_lsgdm_plan_report_2019.pdf`) and legacy Malayalam glyph encoding in `kerala_orange_book_2026.pdf` pp. `1–82`.
- **Conservative curation (`10_manifests/curation_manifest.json`, `23.6509s`):** Classified all `1,683` pages into `668 Essential`, `401 Supporting`, `7 Out of scope`, `0 Duplicate`, and `607 Requires review` (`846` `pilot_candidate` pages), explicitly preserving legal definitions, cross-references, statutory exceptions, amendments, and financial/engineering units.

---

## 5. Preparation Sub-Workflows: Splitting, OCR, Tables, Visual & Spatial

- **Logical batch splitting (`split_documents.py`):** Dry-runs across `ernakulam_ddmp.pdf` + `kerala_orange_book_2026.pdf` (`573` pages) verified non-overlapping splitting at `--max-pages 25` (`27` batches), `50` (`15` batches), `100` (`9` batches), and `200` (`6` batches). A clean native-English multi-domain pilot split (`67` pages across `10` batch PDFs from `5` official documents, using `--doc-range`) executed in `5.0606s`.
- **Selective OCR (`prepare_ocr.py`):** Dry-run logged all `135` `B`-flagged pages in `03_searchable_pdfs/ocr_manifest.csv` with `status = blocked_missing_ocr_tools` (`ocrmypdf or tesseract not installed`).
- **Tables & Visual Evidence:** Scoped execution on `DOC-49e4190f4271620b` (`kerala_floods_2018_memorandum_1.pdf`) + `DOC-3586e30c88620e80` extracted **`30` structured CSV/JSON financial/damage tables** (`table_manifest.json` + companion `DOC-3379d8ba474b29d4` marked `requires_review`) and registered/exported **`47` visual figures** (`05_visual_evidence/`, `validated_companion_pdfs_created = 0`).
- **Spatial Evidence (`prepare_spatial_evidence.py`):** Emitted external `06_spatial_analysis/QGIS_WORKFLOW.md`, registered `DOC-11976ae741ff3e6a` (`ksdma_flood_probability_report_2022.pdf`), recorded `qgis_process = null` / `geopandas = false`, and enforced rejection of non-georeferenced images.

---

## 6. Provenance, Human Approval Gate & Ready Corpus Export

- **`10_manifests/provenance_manifest.json` (`2.6301s`):** Linked all `11` prepared artifacts (`10` split PDFs + `1` table companion) with hashes, page mappings, publishers, transformations, and `evidence_nature` (`verbatim_original_text` vs `structured_table_derived_evidence`).
- **Gate Enforcement Verified:** Before human approval, `validate --export-ready --force` left `09_oracle_ready/` strictly empty (`approved_or_ready_count = 0`). After reviewing the `10` native-English verbatim pilot batches (`67` pages) and persisting reviewer decisions (`oracle_researcher_pilot_review`), `export-ready` copied only the `10` approved verbatim PDFs + `10` `.provenance.json` sidecars (`20` files, `2.72 MiB`) into `09_oracle_ready/`, keeping the unapproved derived table companion `DOC-3379d8ba474b29d4` blocked in `requires_review`.

---

## 7. Targeted Pipeline Optimizations (`d:\Project_new\Project\src\`)

Implemented directly inside `d:\Project_new\Project\src\`:
1. `src/ingestion/deduplication.py` — hash/version/edition deduplication (`EXACT_DUPLICATE_SKIP` vs `AMENDMENT_OR_NEW_VERSION` vs `NEW_DOCUMENT`).
2. `src/ingestion/text_cleaner.py` & `src/ingestion/chunker.py` — opt-in repeated margin stripping (`>=45%` frequency across `>=3` pages) + boilerplate chunk filtering (`skip_boilerplate_fragments=False` preserved as default for existing `DOC-47556119c8318226`).
3. `src/knowledge_graph/canonical.py` & `src/knowledge_graph/repository.py` — jurisdiction-guarded cross-document entity resolution, polarity/qualifier-safe claim identities, conditional `FOREACH` `:Document` provenance storage, and `source_chunk_ids` multi-source list merging.
4. `src/extraction/cache.py`, `src/extraction/pipeline.py`, & `src/embeddings/cache.py` — schema/model-versioned atomic extraction cache (`live` vs `fixture_isolated` separated; provenance rebound on hit) and finite `384`-D L2=1.0 validated embedding cache.
5. `src/knowledge_graph/capacity.py`, `src/ingestion/recovery.py`, & `src/ingestion/orchestrator.py` — AuraDB `70%` quota guard, chunk-batch cap (`50`), exclusive ingestion lock, and read-only corpus reconstruction planner.
6. `src/ingestion/controlled.py` & `src/api/schemas.py` — API provenance exposure (`DocumentItem`, `EvidenceDetailResponse`) + backward-compatible `list_documents()` projection fallback.

---

## 8. AuraDB Free Storage & Capacity Guardrail Validation

- **Quotas:** `200,000` nodes (`70%` budget: `140,000`), `400,000` relationships (`70%` budget: `280,000`), `1 GiB` physical limit (`70%` logical budget: `751,619,276` bytes).
- **Physical disk opacity over Bolt:** `AuraDBCapacityGuard.inspect_current_usage()` explicitly reports `physical_storage_available = false` (`physical_storage_bytes = null`) on AuraDB Free instead of guessing OS disk size.
- **Live Read-Only Preview Verification:**
  - `10`-batch preview (`142` chunks, `--batch-size 25`) was automatically **`blocked`** (`BATCH_CHUNK_LIMIT_EXCEEDED: batch has 142 chunks (> max 50)`) with `writes_executed = false`.
  - `2`-batch preview (`DOC-27947c0134900a9f` + `DOC-c46fb761b8701794`, `10` chunks) was **`approved`** (`safe_to_proceed = true`, projecting `32 -> 44` nodes = `0.00022` utilization, `~25,544` logical batch bytes), with `writes_executed = false`.

---

## 9. Scalability & Storage Efficiency Benchmarks (`11_benchmarks/benchmark_results.json`)

Measured on real `01_raw/state_plans/kerala_orange_book_2026.pdf` (`358` pages) using `Project\.venv`:

| Pages | Audit (s) | Audit Peak MiB | Baseline Chunks | Optimized Chunks | Chunks Reduced | Chars Saved | Opt. Chunk Peak MiB | CPU Embed Cold (s) | CPU Embed Cached (s) | Hit Rate |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `10` | `0.212` | `0.178` | `21` | `12` | `-42.9%` | `3,373` | `2.023` | `1.2447` | `0.0143` | `1.0` |
| `25` | `0.7117` | `1.191` | `55` | `32` | `-41.8%` | `9,563` | `2.054` | `3.0584` | `0.0365` | `1.0` |
| `50` | `1.3025` | `0.989` | `112` | `75` | `-33.0%` | `9,635` | `2.119` | `6.4119` | `0.0984` | `1.0` |
| `100` | `3.2395` | `1.343` | `231` | `165` | `-28.6%` | `9,778` | `2.237` | `23.4098` | `0.1739` | `1.0` |
| `200` | `6.0961` | `3.086` | `516` | `371` | `-28.1%` | `10,120` | `2.537` | `38.8645` | `0.507` | `1.0` |
| `358` | `9.8232` | `5.18` | `893` (`238` `<80`ch) | `649` (`4` `<80`ch) | `-27.3%` | `10,930` | `2.904` | `52.829` | `1.0546` | `1.0` |

---

## 10. Caching, Resumability & Corpus Reconstruction Mechanics

- **`12_extraction_cache/`:** `0` entries (`live` LLM deferred; mocked recovery/corruption/provenance-rebinding verified via offline tests).
- **`13_embedding_cache/`:** `142` validated float32 files (`1.15 MiB`) written during 10-batch preview and verified at `10/10` hits (`0` misses) during the 2-batch rerun.
- **`14_ingestion_checkpoints/` & Recovery:** `BatchCheckpointStore` tracks `13` states (`pending` -> `parsed` -> `extraction_pending` -> `extracted` -> `validation_required` -> `validated` -> `embedded` -> `persistence_pending` -> `persisted` -> `verified`, plus `failed`, `blocked_capacity`, `blocked_provider_unavailable`). `--mode reconcile` and `--mode reconstruct --expected-database d6cee752` verified read-only (`checkpoints_count = 0`, `missing_from_db_count = 10`, `authorization_required = true`).

---

## 11. Final Regression, Live Read-Only Integration & Frontend Verification

All checks ran **after** the final code edits and exited cleanly with `0` failures:

| Suite / Check | Environment / Command | Result |
| :--- | :--- | :--- |
| External Dataset Preparation Suite | `D:\Project_new\ORACLE-Dataset\.venv\Scripts\python.exe -m pytest tests/ -v` | **`3 passed in 33.54s`** |
| Project Oracle Offline Test Suite | `d:\Project_new\Project\.venv\Scripts\python.exe -m pytest -m "not integration" -v` | **`245 passed, 18 deselected, 1 warning in 97.22s`** (includes `9` new tests in `tests/test_foundational_storage_and_ingestion.py` and fixed `TestFastAPIBackend::test_endpoints_happy_path_and_cors`) |
| Live AuraDB Read-Only Integration Suite | `d:\Project_new\Project\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_neo4j_schema.py tests/integration/test_aura_retrieval_readonly.py -v` | **`7 passed in 73.96s`** (11 mutating repository integration tests intentionally withheld) |
| Frontend Production Build | `d:\Project_new\Project\frontend`: `npm run build` (`tsc -b && vite build`) | **Exit `0`** — `2201` modules transformed in `11.15s` |
| Post-Verification AuraDB Baseline | Direct read-only query on `d6cee752` | **`32` nodes, `48` rels, `1` Doc (`DOC-47556119c8318226`), `0` unauthorized mutations** |

---

## 12. Tool & Dependency Inventory

- **Available & Verified:** `Python 3.13.14`, `PyMuPDF 1.28.2` (`Project`) & `2.2` (`ORACLE-Dataset`), `pandas 3.1.2`, `openpyxl 3.1.5`, `pytest 9.1.1`/`9.2.0`, `sentence-transformers` local `all-MiniLM-L6-v2`, `neo4j 6.2.0`, `fastapi 0.165.1`, `Node` / `Vite 8.3.1`.
- **Absent / Not Executed:** `tesseract`, `ocrmypdf`, `docling`, `qgis_process`, `geopandas`, `pyogrio`, `rasterio`, `google-genai` / live remote vLLM/Colab extraction server.

---

## 13. Reproducible Windows PowerShell Operational Runbook (18 Commands)

```powershell
# 1. Open External Preparation Workspace
Set-Location D:\Project_new\ORACLE-Dataset

# 2. Activate Preparation Environment & Inspect Tooling Status
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m scripts.prepare_dataset status

# 3. Build Source Catalog & Register Raw PDFs (SHA-256 + Metadata)
.\.venv\Scripts\python.exe -m scripts.prepare_dataset catalog --download
.\.venv\Scripts\python.exe -m scripts.prepare_dataset register

# 4. Run Non-Destructive Page-Level PyMuPDF Audit (A-F Multi-Flags)
.\.venv\Scripts\python.exe -m scripts.prepare_dataset audit

# 5. Run Conservative Kochi/Ernakulam Curation
.\.venv\Scripts\python.exe -m scripts.prepare_dataset curate

# 6. Split Large PDFs Into Bounded Logical Batches (Dry-Run & Curated Pilot Split)
.\.venv\Scripts\python.exe -m scripts.prepare_dataset split --max-pages 50 --dry-run
.\.venv\Scripts\python.exe -m scripts.prepare_dataset split --doc-range DOC-e0f6bf43b9108642=18-20,26-34,36-40 --doc-range DOC-49e4190f4271620b=3-4,14-19,45-46 --doc-range DOC-a86344108039e891=16-26,28-35 --doc-range DOC-45ea695b0523bfaf=83-88 --doc-range DOC-32b34c66222187a3=31-45

# 7. Run Selective OCR (Requires External Tesseract + OCRmyPDF Installed; Use --dry-run Until Installed)
.\.venv\Scripts\python.exe -m scripts.prepare_dataset ocr --languages eng+mal --dry-run

# 8. Extract Structured Financial/Damage Tables & Visual Review Assets
.\.venv\Scripts\python.exe -m scripts.prepare_dataset tables --doc-id DOC-49e4190f4271620b
.\.venv\Scripts\python.exe -m scripts.prepare_dataset visual --doc-id DOC-49e4190f4271620b --doc-id DOC-3586e30c88620e80

# 9. Generate Spatial QGIS Preparation Contract (or Import Reviewed QGIS CSV)
.\.venv\Scripts\python.exe -m scripts.prepare_dataset spatial

# 10. Build Mandatory Original-Source Provenance Manifest & Sidecars
.\.venv\Scripts\python.exe -m scripts.prepare_dataset provenance

# 11. Run Automated Pre-Approval Validation (Must Export 0 Before Human Approval)
.\.venv\Scripts\python.exe -m scripts.prepare_dataset validate

# 12. Record Explicit Reviewer Decision & Export Only Approved Artifacts to 09_oracle_ready\
.\.venv\Scripts\python.exe -m scripts.validate_dataset --approve <PREPARED_DOC_ID> --reviewer "<reviewer_id>" --notes "Verified source" --export-ready

# 13. Preview Approved Batch Ingestion Without DB Writes (Auto-Switches to Project\.venv)
Set-Location d:\Project_new\Project
.\.venv\Scripts\python.exe D:\Project_new\ORACLE-Dataset\scripts\ingest_approved_corpus.py --mode preview --batch-size 25

# 14. Check Live AuraDB Free Capacity & 70% Budget Headroom (Read-Only)
.\.venv\Scripts\python.exe D:\Project_new\ORACLE-Dataset\scripts\ingest_approved_corpus.py --mode check-capacity

# 15. Execute Explicitly Authorized Batch Against Verified Target Database (Requires Online Live LLM Provider)
.\.venv\Scripts\python.exe D:\Project_new\ORACLE-Dataset\scripts\ingest_approved_corpus.py --mode execute --approve-batch --expected-database d6cee752 --batch-size 25 --doc-id <APPROVED_DOC_ID>

# 16. Reconcile Commit-Before-Checkpoint State & Retry Interrupted/Failed Items
.\.venv\Scripts\python.exe D:\Project_new\ORACLE-Dataset\scripts\ingest_approved_corpus.py --mode reconcile
.\.venv\Scripts\python.exe D:\Project_new\ORACLE-Dataset\scripts\ingest_approved_corpus.py --mode execute --approve-batch --expected-database d6cee752 --retry-failed

# 17. Inspect Per-Document & Per-Chunk Checkpoints
.\.venv\Scripts\python.exe D:\Project_new\ORACLE-Dataset\scripts\ingest_approved_corpus.py --mode status

# 18. Generate Corpus Reconstruction Plan From Cached Extractions & Embeddings
.\.venv\Scripts\python.exe D:\Project_new\ORACLE-Dataset\scripts\ingest_approved_corpus.py --mode reconstruct --expected-database d6cee752
```

---

## 14. Known Gaps, Limitations & Explicit Safety Boundaries

1. **Deferred Live LLM Extraction:** Remote LLM infrastructure (Colab/vLLM or configured cloud Gemini key/`google-genai`) was kept offline per constraints; `12_extraction_cache/` has `0` live extractions and live corpus ingestion into AuraDB `d6cee752` remains un-executed pending LLM readiness and explicit authorization.
2. **Missing External OCR & GIS Binaries:** `tesseract`/`ocrmypdf` (`eng`+`mal`) and `qgis_process`/`geopandas` are not installed on this machine; consequently `135` OCR-flagged pages (including `mha_sdrf_ndrf_norms.pdf` and `disaster_management_act_2005.pdf`), Malayalam/legacy-font pages (`kerala_orange_book_2026.pdf` pp. `1–82`), and QGIS polygon joins remain un-processed locally.
3. **10 Portal-Blocked / Municipal Source Gaps:** Master Plan 2040, Kochi Municipal Budgets, AMRUT/CSML, Operation Breakthrough, KMRL IURWTS, Kerala Municipality Act, Kerala SDMP Annexures, PDNA 2018, and CPHEEO/NDMA Urban Flooding guidelines require manual browser download before registration.
4. **AuraDB Free Bolt Physical Disk Opacity:** Exact physical MiB used inside Neo4j Aura Console cannot be queried via Python Bolt driver and must be checked periodically inside the Aura Console UI.

---

## 15. Final Readiness Verdict

**Verdict B — Ready with Explicitly Scoped Infrastructure Prerequisites:**  
Project Oracle's external dataset preparation workspace (`D:\Project_new\ORACLE-Dataset`), verified `67`-page approved multi-domain pilot corpus (`09_oracle_ready/`), storage/deduplication/canonicalization optimizations (`d:\Project_new\Project\src\`), persistent extraction & 384-D embedding caches, `70%` AuraDB Free capacity guardrails, resumable `13`-state checkpoint recovery, benchmarks, regression tests (`3` external + `245` offline + `7` live read-only + React/Vite build), and operational runbook are **complete, tested, and verified without mutating AuraDB `d6cee752`**. Live LLM knowledge extraction into AuraDB, `eng+mal` OCR execution, QGIS spatial joins, and ingestion of the remaining `10` manual portal documents await provisioning of those external tools/services and explicit batch execution approval.
