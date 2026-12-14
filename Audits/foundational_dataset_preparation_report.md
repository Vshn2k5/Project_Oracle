# Project Oracle — Foundational Dataset Preparation Report

**Date:** 2026-12-04  
**External Preparation Workspace:** `D:\Project_new\ORACLE-Dataset`  
**Preparation Virtual Environment:** `D:\Project_new\ORACLE-Dataset\.venv` (`Python 3.13.14`, `pymupdf 2.2`, `pandas 3.1.2`, `openpyxl 3.1.5`, `pytest 9.2.0`)  
**Architectural Boundary:** Strict separation from Project Oracle runtime (`d:\Project_new\Project\.venv`), Neo4j AuraDB Free (`d6cee752`), and `.env` credentials (`ORACLE-Dataset` contains zero Neo4j/LLM secrets).

---

## 1. Executive Summary

An external, non-destructive foundational corpus preparation workspace was built and executed inside `D:\Project_new\ORACLE-Dataset` to curate authoritative Indian national, Kerala state, Ernakulam district, and Kochi urban flood governance documents without bloating `d:\Project_new\Project` or mutating the verified Neo4j AuraDB Free baseline (`32` nodes, `48` relationships, `1` real `Document`).

Key directly observed outcomes:
- **Source acquisition catalog:** `20` authoritative Indian / Kerala / Ernakulam / Kochi entries cataloged (`10 downloaded_available`, `4 portal_check_or_manual_download_required`, `6 manual_portal_acquisition_required`), with `0` fabricated documents.
- **Verified raw PDFs registered:** `10` unique PDFs (`97,135,579` bytes / `92.64 MiB`, `1,683` total pages, `0` exact duplicates) registered via SHA-256 content hashes in `10_manifests/document_manifest.{csv,json}`.
- **Full page-level PyMuPDF audit:** All `10` PDFs (`1,683` pages) audited non-destructively in `55.86s` across multi-label flags `A`–`F` (`02_document_audit/`).
- **Conservative Kochi/Ernakulam curation:** `1,683` pages classified (`668 Essential`, `401 Supporting`, `7 Out of scope`, `607 Requires review`, `846 pilot_candidate` flags) with definitions, cross-references, legal exceptions, and financial units preserved (`10_manifests/curation_manifest.json`).
- **Multi-batch splitting & 67-page clean English pilot corpus:** Dry-run batch validation verified at `25` (`27` batches), `50` (`15` batches), `100` (`9` batches), and `200` (`6` batches) pages per batch across `573` pages (`ernakulam_ddmp.pdf` + `kerala_orange_book_2026.pdf`), followed by creation of `10` clean native-English verbatim split PDFs (`67` pages across `5` official sources).
- **Human-gated export verified:** Automated pre-approval validation promoted `0` artifacts (`09_oracle_ready` remained empty); selective reviewer sign-off (`oracle_researcher_pilot_review`) exported only the `10` verified verbatim pilot PDFs + `10` `.provenance.json` sidecars (`20` files, `2.72 MiB`), while keeping derived table companion `DOC-3379d8ba474b29d4` isolated in `requires_review`.
- **Preparation suite verification:** `D:\Project_new\ORACLE-Dataset\.venv\Scripts\python.exe -m pytest tests/ -v` passed `3/3` in `33.54s` after all script edits.

---

## 2. External Workspace Architecture & Environment Isolation

### 2.1 Directory Layout (`D:\Project_new\ORACLE-Dataset`)

| Folder | Role | Current Measured State |
| :--- | :--- | :--- |
| `01_raw/` | Immutable official downloads grouped by domain (`budgets`, `district_plans`, `engineering`, `gis`, `historical_floods`, `infrastructure`, `legislation`, `local_plans`, `master_plan`, `national_plans`, `state_plans`) | `10` files, `92.64 MiB` |
| `02_document_audit/` | PyMuPDF page-level quality, script, table, visual, spatial & encoding audits | `4` files, `2.81 MiB` |
| `03_searchable_pdfs/` | Selective OCR manifest (`ocr_manifest.csv`, `ocr_manifest.json`) & missing-tool tracking | `2` files, `4,034` bytes |
| `04_extracted_tables/` | Structured CSV/JSON tables + reviewable table evidence companion PDF | `64` files, `0.25 MiB` |
| `05_visual_evidence/` | Exported page PNG renders (`150 DPI`), visual captions/categories manifest (`requires_review`) | `49` files, `61.80 MiB` |
| `06_spatial_analysis/` | External QGIS instructions (`QGIS_WORKFLOW.md`), spatial dataset registry | `3` files, `4,708` bytes |
| `07_prepared_documents/` | Logically split batch PDFs & original-to-prepared page mappings | `24` files, `2.75 MiB` |
| `08_validated/` | Artifacts passing automated integrity/provenance checks prior to export | `15` files, `7.43 MiB` |
| `09_oracle_ready/` | Human-approved ingestion-ready PDFs + mandatory `.provenance.json` sidecars | `20` files (`10` PDFs + `10` sidecars), `2.72 MiB` |
| `10_manifests/` | Source catalog, document/curation/provenance/approval manifests, resumable state (`preparation_state.json`) | `14` files, `1.67 MiB` |
| `11_benchmarks/` | Scalability & CPU embedding benchmark workloads, caches & results | `1,311` files, `34.35 MiB` |
| `12_extraction_cache/` | Persistent chunk extraction cache (`live/` vs `fixture_isolated/`) | `0` files (`0` bytes; live LLM deferred) |
| `13_embedding_cache/` | Persistent validated 384-D `all-MiniLM-L6-v2` cache entries | `142` files, `1.15 MiB` |
| `14_ingestion_checkpoints/` | Atomic per-doc/per-chunk state checkpoints & ingestion lock | `0` files (`0` bytes; no live writes executed) |
| `15_rejected/` | Quarantined artifacts failing automated or human review checks | `0` files (`0` bytes) |
| `scripts/` & `tests/` | Standalone CLI pipeline modules + automated pytest suite | `31` script files + `2` test files |

### 2.2 Strict Virtual Environment Isolation Verified

| Environment | Purpose | Verified Key Package Versions | Heavy/UI Overlap Check |
| :--- | :--- | :--- | :--- |
| `D:\Project_new\ORACLE-Dataset\.venv` | External PDF/tabular/manifest preparation | `pymupdf 2.2`, `pandas 3.1.2`, `openpyxl 3.1.5`, `pytest 9.2.0` | `sentence_transformers`: **`False`** |
| `d:\Project_new\Project\.venv` | Project Oracle runtime, embeddings, API, AuraDB writes | `pymupdf 1.28.2`, `neo4j 6.2.0`, `fastapi 0.165.1` | Untouched by dataset preparation installs |

---

## 3. Source Acquisition Catalog & Registered Raw Corpus

`scripts/acquisition_catalog.py` tracks all `20` prioritized authoritative documents in `10_manifests/source_acquisition_catalog.{csv,json}`:
- **`downloaded_available` (`10` items):** Downloaded over verified public HTTPS (`HTTP 200`) into `01_raw/`.
- **`portal_check_or_manual_download_required` (`4` items):** `CAT-002` (NDMA Urban Flooding Guidelines 2010), `CAT-005` (Kerala SDMP Annexures), `CAT-011` (Kerala PDNA August 2018), `CAT-015` (CPHEEO / MoHUA Urban Flooding SOP 2017) — failed automated download (`404`/`302`/SSL chain constraints on `mohua.gov.in` & portal redirects) and recorded honestly without substitution.
- **`manual_portal_acquisition_required` (`6` items):** `CAT-012` (Kochi Master Plan 2040), `CAT-013` (Kochi Municipal Budgets), `CAT-014` (AMRUT/CSML Infrastructure Records), `CAT-017` (Operation Breakthrough Records), `CAT-018` (KMRL IURWTS Canal Records), `CAT-019` (Kerala Municipality Act 1994 / Town & Country Planning Act 2016) — marked explicitly for authenticated/portal acquisition.

### Registered Official Documents (`10_manifests/document_manifest.json`)

| Document ID | Filename (`01_raw/...`) | Category | Pages | Size (Bytes) | Publisher (Observed / Sidecar) | Jurisdiction |
| :--- | :--- | :--- | ---: | ---: | :--- | :--- |
| `DOC-e726b3baf41a624f` | `legislation/disaster_management_act_2005.pdf` | `legislation` | 29 | 2,391,007 | Legislative Dept., Ministry of Law and Justice / MHA | India (National, applies to Kerala & Ernakulam) |
| `DOC-32b34c66222187a3` | `national_plans/ndmp_2019.pdf` | `national_plans` | 384 | 20,743,176 | National Disaster Management Authority (NDMA) | India (National) |
| `DOC-a86344108039e891` | `state_plans/kerala_sdmp_2016.pdf` | `state_plans` | 164 | 9,358,361 | Kerala State Disaster Management Authority (KSDMA) | Kerala State |
| `DOC-45ea695b0523bfaf` | `state_plans/kerala_orange_book_2026.pdf` | `state_plans` | 358 | 10,445,128 | Kerala State Disaster Management Authority (KSDMA) | Kerala State (incl. Ernakulam DEOC/IRS) |
| `DOC-00c52029e568d4a9` | `state_plans/kerala_preparedness_malayalam.pdf` | `state_plans` | 44 | 2,886,751 | Kerala State Disaster Management Authority (KSDMA) | Kerala State |
| `DOC-e0f6bf43b9108642` | `district_plans/ernakulam_ddmp.pdf` | `district_plans` | 215 | 20,919,517 | Ernakulam District Disaster Management Authority (DDMA) | Ernakulam District (includes Kochi) |
| `DOC-3586e30c88620e80` | `local_plans/ksdma_lsgdm_plan_report_2019.pdf` | `local_plans` | 5 | 1,632,972 | Kochi Municipal Corporation / KILA / KSDMA / LSGD | Kerala LSGDs / Kochi Municipal Corporation |
| `DOC-49e4190f4271620b` | `historical_floods/kerala_floods_2018_memorandum_1.pdf` | `historical_floods` | 46 | 6,567,054 | Revenue & Disaster Management Dept., Govt. of Kerala | Kerala State |
| `DOC-2eda1343e7bde1df` | `budgets/mha_sdrf_ndrf_norms.pdf` | `budgets` | 11 | 199,237 | Ministry of Home Affairs / KSDMA | India (National & Kerala State Relief Funds) |
| `DOC-11976ae741ff3e6a` | `gis/ksdma_flood_probability_report_2022.pdf` | `gis` | 427 | 21,992,376 | KSDMA / Open GIS Portals | Ernakulam / Kochi Municipal Wards |
| **Total** | **10 Unique PDFs (`0` exact duplicates)** | **9 Categories** | **1,683** | **97,135,579** | — | — |

Unknown metadata fields remain explicitly `unknown` in `register_documents.py` when unverified; none are guessed.

---

## 4. Page-Level Audit, Performance Optimization & Curation Results

### 4.1 Audit Performance Optimization (`audit_documents.py`)

Initial testing against dense 215–427 page vector/map PDFs (`pymupdf 2.2` bundling `pymupdf-layout` + `onnxruntime`) stalled for >3 minutes because per-xref `page.get_image_rects(xref)` loops and unconditional `page.find_tables(strategy="lines")` executed hundreds of times per document (`7.141s` for just `10` sample pages of `ernakulam_ddmp.pdf` and `5.611s` for `10` pages of `kerala_sdmp_2016.pdf`). Replacing those with `page.get_image_info(xrefs=False)` (single C pass) and a pure-Python rectilinear grid detector over pre-fetched `page.get_cdrawings()` reduced the complete **10-PDF, 1,683-page audit to `55.8581s`**.

### 4.2 Observed Page-Level Classification (`02_document_audit/audit_summary.md`)

All flags carry `classification_basis = heuristic_automated` so automated detections remain distinct from human decisions:

| Doc ID | File | Pages | A (Native) | B (OCR) | C (Tables) | D (Visual) | E (Spatial) | F (Review) | Recommended Actions |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
| `DOC-2eda1343e7bde1df` | `mha_sdrf_ndrf_norms.pdf` | 11 | 0 | 11 | 0 | 11 | 0 | 0 | `selective_ocr\|visual_evidence_review` |
| `DOC-e0f6bf43b9108642` | `ernakulam_ddmp.pdf` | 215 | 198 | 16 | 211 | 214 | 157 | 111 | `selective_ocr\|table_preparation\|visual_evidence_review\|spatial_gis_review\|logical_batch_splitting` |
| `DOC-11976ae741ff3e6a` | `ksdma_flood_probability_report_2022.pdf` | 427 | 425 | 0 | 408 | 420 | 6 | 112 | `table_preparation\|visual_evidence_review\|spatial_gis_review\|logical_batch_splitting` |
| `DOC-49e4190f4271620b` | `kerala_floods_2018_memorandum_1.pdf` | 46 | 22 | 23 | 19 | 43 | 1 | 9 | `selective_ocr\|table_preparation\|visual_evidence_review\|spatial_gis_review` |
| `DOC-e726b3baf41a624f` | `disaster_management_act_2005.pdf` | 29 | 0 | 29 | 0 | 29 | 0 | 0 | `selective_ocr\|visual_evidence_review` |
| `DOC-3586e30c88620e80` | `ksdma_lsgdm_plan_report_2019.pdf` | 5 | 0 | 5 | 0 | 5 | 0 | 0 | `selective_ocr\|visual_evidence_review` |
| `DOC-32b34c66222187a3` | `ndmp_2019.pdf` | 384 | 367 | 11 | 230 | 237 | 18 | 279 | `selective_ocr\|table_preparation\|visual_evidence_review\|spatial_gis_review\|logical_batch_splitting` |
| `DOC-45ea695b0523bfaf` | `kerala_orange_book_2026.pdf` | 358 | 345 | 13 | 79 | 106 | 7 | 56 | `selective_ocr\|table_preparation\|visual_evidence_review\|spatial_gis_review\|logical_batch_splitting` |
| `DOC-00c52029e568d4a9` | `kerala_preparedness_malayalam.pdf` | 44 | 38 | 5 | 7 | 9 | 0 | 8 | `selective_ocr\|table_preparation\|visual_evidence_review` |
| `DOC-a86344108039e891` | `kerala_sdmp_2016.pdf` | 164 | 136 | 22 | 71 | 98 | 31 | 16 | `selective_ocr\|table_preparation\|visual_evidence_review\|spatial_gis_review\|logical_batch_splitting` |
| **Total** | **10 Official PDFs** | **1,683** | **1,531** | **135** | **1,025** | **1,172** | **220** | **591** | **Completed in `55.86s`** |

**Critical Document-Intelligence Findings:**
- `mha_sdrf_ndrf_norms.pdf` (`11p`), `disaster_management_act_2005.pdf` (`29p`), and `ksdma_lsgdm_plan_report_2019.pdf` (`5p`) contain **0 native characters** and are 100% scanned image PDFs requiring external OCR (`tesseract` + `ocrmypdf`) before ingestion.
- Manual inspection of `kerala_orange_book_2026.pdf` (`358p`) revealed that pages `1–82` contain Malayalam / legacy custom-font glyph encodings, whereas pages `83–88` (`Section 4 Central Agencies`, NDRF, SEOC coordination SOPs) contain clean native English prose. Unreviewed Malayalam/legacy-font pages were excluded from automated English pilot promotion.

### 4.3 Conservative Kochi/Ernakulam Curation (`10_manifests/curation_manifest.json`)

Executed across all `1,683` pages in `23.6509s`:
- `Essential`: **`668`** pages (Kochi/Ernakulam/Kerala flood hazard, drainage/canals, budgets, definitions, cross-references, legal exceptions, statutory amendments)
- `Supporting`: **`401`** pages
- `Out of scope`: **`7`** pages (never deleted silently)
- `Duplicate`: **`0`** pages
- `Requires review`: **`607`** pages (non-text scanned, Malayalam/mixed script, or broken-encoding pages preserved for OCR/visual review)
- `pilot_candidate`: **`846`** flagged candidate pages; **human curation narrowed selection to `67` verified clean English pages**.

---

## 5. Preparation Sub-Workflows: Split Batches, OCR, Tables, Visual & Spatial

### 5.1 Multi-Batch Logical Splitting Tests & Pilot Corpus Construction

Dry-run split scalability across `ernakulam_ddmp.pdf` (`215p`) + `kerala_orange_book_2026.pdf` (`358p`) = `573` pages confirmed non-overlapping batch boundaries:
- `--max-pages 25`: `27` batches, `573` mapped pages
- `--max-pages 50`: `15` batches, `573` mapped pages
- `--max-pages 100`: `9` batches, `573` mapped pages
- `--max-pages 200`: `6` batches, `573` mapped pages

Using `--doc-range` selection (`duration: 5.0606s`), **10 clean verbatim native-English pilot PDFs (`67` pages total, 0 encoding errors)** were produced in `07_prepared_documents/` covering Risk, Infrastructure, Budget, Policy/Compliance, and Mitigation domains:

| Prepared Doc ID | Original Doc ID | Source PDF | Original Pages | Batch Pages | Evidence Nature |
| :--- | :--- | :--- | :--- | ---: | :--- |
| `DOC-27947c0134900a9f` | `DOC-e0f6bf43b9108642` | `ernakulam_ddmp.pdf` | `18–20` | 3 | `verbatim_original_text` |
| `DOC-ade7fd994bb70a5e` | `DOC-e0f6bf43b9108642` | `ernakulam_ddmp.pdf` | `26–34` | 9 | `verbatim_original_text` |
| `DOC-55e034aa66507f5d` | `DOC-e0f6bf43b9108642` | `ernakulam_ddmp.pdf` | `36–40` | 5 | `verbatim_original_text` |
| `DOC-c46fb761b8701794` | `DOC-49e4190f4271620b` | `kerala_floods_2018_memorandum_1.pdf` | `3–4` | 2 | `verbatim_original_text` |
| `DOC-2c889a09678da1ce` | `DOC-49e4190f4271620b` | `kerala_floods_2018_memorandum_1.pdf` | `14–19` | 6 | `verbatim_original_text` |
| `DOC-522aeeb89ddb3bc7` | `DOC-49e4190f4271620b` | `kerala_floods_2018_memorandum_1.pdf` | `45–46` | 2 | `verbatim_original_text` |
| `DOC-6f2b8435a4938ba1` | `DOC-32b34c66222187a3` | `ndmp_2019.pdf` | `31–45` | 15 | `verbatim_original_text` |
| `DOC-ca9921d2f2a525bd` | `DOC-45ea695b0523bfaf` | `kerala_orange_book_2026.pdf` | `83–88` | 6 | `verbatim_original_text` |
| `DOC-36e3ccab4c1ef851` | `DOC-a86344108039e891` | `kerala_sdmp_2016.pdf` | `16–26` | 11 | `verbatim_original_text` |
| `DOC-7399b3f70dad5f95` | `DOC-a86344108039e891` | `kerala_sdmp_2016.pdf` | `28–35` | 8 | `verbatim_original_text` |
| **Total Verbatim Pilot** | **5 Official Sources** | — | **10 Batches** | **67 Pages** | **All Approved & Exported** |

### 5.2 Selective OCR Dry-Run, Tables, Visual & Spatial Workflows

- **Selective OCR (`ocr --languages eng+mal --dry-run`):** Identified `135` `B`-flagged pages across all `10` PDFs (`03_searchable_pdfs/ocr_manifest.csv`) and explicitly logged `status = blocked_missing_ocr_tools` (`ocrmypdf or tesseract not installed`). Malayalam/scanned PDFs (`mha_sdrf_ndrf_norms.pdf`, `disaster_management_act_2005.pdf`, `ksdma_lsgdm_plan_report_2019.pdf`, `kerala_preparedness_malayalam.pdf`) remain un-OCRed until external tools are installed.
- **Complex Tables (`tables --doc-id DOC-49e4190f4271620b`):** Executed in `20.8534s` via PyMuPDF native `find_tables()` (`docling_available = false`), extracting **`30` structured tables** (`CSV` + `JSON` with currency, units, financial year, allocation/expenditure, and footnote qualifiers) plus companion PDF `DOC-3379d8ba474b29d4` (`DOC-49e4190f4271620b_table_evidence_companion.pdf`, marked `evidence_nature = structured_table_derived_evidence`, `approval_status = requires_review`).
- **Visual Evidence (`visual --doc-id DOC-49e4190f4271620b --doc-id DOC-3586e30c88620e80`):** Registered **`47` visual records** (`15 visual_diagram_or_figure`, `28 infrastructure_photograph_or_raster`, `4 statistical_graphic_or_chart`), exported PNG assets for human inspection (`05_visual_evidence/`), and emitted `0` unreviewed companion PDFs (`validated_companion_pdfs_created = 0`).
- **Spatial Evidence (`spatial`):** Recorded missing external GIS binaries (`qgis_process = null`, `geopandas = false`, `pyogrio = false`, `rasterio = false`), generated `06_spatial_analysis/QGIS_WORKFLOW.md`, and registered `1` catalog spatial report (`DOC-11976ae741ff3e6a`) in `06_spatial_analysis/spatial_registry.json`. Plain screenshot images are programmatically rejected by `validate_spatial_metadata()`.

---

## 6. Provenance, Human Approval Gate & Export Verification

1. **Unified Provenance Manifest (`10_manifests/provenance_manifest.json`):** Built in `2.6301s` across all `11` prepared artifacts (`10` split PDFs + `1` derived table companion PDF), embedding `.provenance.json` sidecars with `original_document_id`, `original_document_hash`, `prepared_document_id`, `prepared_document_hash`, `original_publisher`, `original_pdf_pages`, `prepared_page_indices`, `processing_method`, `transformation_history`, and `evidence_nature`.
2. **Pre-Approval Fail-Closed Check:** Executing `prepare_dataset validate --export-ready --force` prior to human review produced `approved_or_ready_count = 0`, `validated_awaiting_approval_count = 5`, `requires_review_count = 1`, and **`0` files inside `09_oracle_ready/`**.
3. **Selective Review & Export (`export-ready`, `3.2201s`):** After direct inspection confirmed native English readability and provenance on the `10` verbatim pilot batches (`67` pages), explicit reviewer decisions (`reviewer_ref = "oracle_researcher_pilot_review"`) were persisted in `10_manifests/human_approvals.json`. Re-running `export-ready` exported **strictly the `10` approved verbatim PDFs + `10` `.provenance.json` sidecars** (`20` files, `2.72 MiB`) into `09_oracle_ready/`, while retaining derived table companion `DOC-3379d8ba474b29d4` in `requires_review` (`FINANCIAL_OR_ENGINEERING_TABLE_VERIFICATION_REQUIRED`).

---

## 7. Automated Verification Results (`ORACLE-Dataset`)

| Check | Command | Result |
| :--- | :--- | :--- |
| Preparation unit & integration tests | `D:\Project_new\ORACLE-Dataset\.venv\Scripts\python.exe -m pytest tests/ -v` | **Passed: `3/3` in `33.54s`** (`test_registration_duplicates_and_unknown_metadata_preserved`, `test_audit_curation_splitting_tables_provenance_and_approval_gate`, `test_ocr_visual_and_spatial_contracts_and_cli_resumability`) |
| Resumable CLI state tracking | `10_manifests/preparation_state.json` | All executed stages (`register`, `audit`, `curate`, `split`, `tables`, `visual`, `spatial`, `provenance`, `validate`, `export-ready`) recorded `status = completed`, `errors = []` |
