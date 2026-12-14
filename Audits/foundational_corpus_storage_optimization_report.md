# Project Oracle — Foundational Corpus Storage & Ingestion Optimization Report

**Date:** 2026-12-04  
**Project Workspace:** `d:\Project_new\Project`  
**External Preparation Workspace:** `D:\Project_new\ORACLE-Dataset`  
**Target Graph Instance:** Neo4j AuraDB Free `d6cee752` (`Neo4j Kernel 5.27-aura`, encrypted `neo4j+s://`)

---

## 1. Executive Summary

Targeted storage-efficiency, deduplication, caching, capacity protection, and crash-recovery extensions were implemented directly inside `d:\Project_new\Project\src\` and paired with an external checkpointed batch runner (`D:\Project_new\ORACLE-Dataset\scripts\ingest_approved_corpus.py`), without creating any parallel database, altering the Stage 7.1 schema (`15` objects), or mutating the verified AuraDB baseline.

Key verified outcomes:
- **AuraDB Free quota & telemetry verified read-only:** Confirmed live baseline (`32` nodes, `48` relationships, `1` real `Document` `DOC-47556119c8318226`, `3` chunks totaling `3,479` chars / `1,152` float32 dims = `~16,809` logical bytes + `~10,135` index overhead bytes), AuraDB Free limits (`200,000` nodes, `400,000` relationships, `1 GiB` storage), and documented that the Bolt driver cannot query physical disk bytes on AuraDB Free (`physical_storage_available = false`).
- **Measured scalability across `10`–`358` pages (`kerala_orange_book_2026.pdf`):** Conservative margin/boilerplate filtering reduced `358`-page chunk output from `893` chunks (`238` short fragments `<80` chars) down to `649` chunks (`4` short fragments), saving `244` noisy chunks (`-27.3%`), `10,930` repetitive characters, and cutting peak traced chunking memory from `3.894 MiB` to `2.904 MiB` while maintaining `100.0%` page-to-chunk provenance coverage.
- **Persistent CPU embedding cache (`13_embedding_cache/`):** Warm rerun over `358` pages (`649` chunks) dropped CPU embedding time from **`52.829s`** to **`1.0546s`** (`50.1x` speedup, `1.0` cache hit rate). Scoped approved-batch preview reused **`10/10` (`0` misses)** validated 384-D `float32` L2-normalized vectors from disk.
- **Capacity guard & approval gates verified live (read-only):** Previewing all `10` approved pilot batches together (`142` chunks) triggered fail-closed `BATCH_CHUNK_LIMIT_EXCEEDED (>50)`, whereas scoping to `2` batches (`10` chunks) approved safely (`32 -> 44` projected nodes, `0.00022` utilization, `writes_executed = false`).
- **Offline, live integration & UI checks passed after final code edits:** `245 passed, 18 deselected` offline tests (including `9` new storage/ingestion tests in `tests/test_foundational_storage_and_ingestion.py`), `7 passed` live read-only AuraDB tests, `frontend npm run build` (`2201` modules in `11.15s`), and confirmed live AuraDB unchanged (`32` nodes, `48` relationships).

---

## 2. Read-Only AuraDB Free Quota & Storage Verification

Official Neo4j AuraDB Free tier limits and live read-only inspection on database `d6cee752`:

| Metric | Current Live Baseline (`d6cee752`) | Official AuraDB Free Quota | Configured `70%` Foundational Budget |
| :--- | ---: | ---: | ---: |
| Nodes | `32` (`Document: 1`, `Chunk: 3`, `Infrastructure: 8`, `Claim: 6`, `Evidence: 6`, `Zone: 4`, `Risk: 2`, `Mitigation: 1`, `Policy: 1`, `Budget: 0`, `Project: 0`) | `200,000` | `140,000` (Remaining: `139,968`) |
| Relationships | `48` (`MENTIONS: 22`, `ABOUT: 6`, `DERIVED_FROM: 6`, `SUPPORTED_BY: 6`, `CONTAINS: 3`, `HAS_RISK: 3`, `AFFECTS: 2`) | `400,000` | `280,000` (Remaining: `279,952`) |
| Schema Constraints & Indexes | `11` uniqueness constraints, `2` range indexes, `1` full-text (`chunk_text_index`), `1` vector (`chunk_embedding`, 384-D COSINE `BINARY` quantization) — all `ONLINE` | — | Preserved unchanged |
| Logical Chunk & Property Telemetry | `3` chunks, `3,479` chars, `1,152` floats (`~16,809` bytes logical, `~10,135` bytes index estimate) | — | Estimated growth checked per batch |
| Physical Disk Consumption | **`null` (`physical_storage_available = false`)** — Bolt JMX `CALL dbms.queryJmx('org.neo4j:*')` returned `0` mbeans; `SHOW DATABASES YIELD storeSize` rejected | `1 GiB` (`1,073,741,824` B) | `751,619,276` B logical ceiling + explicit `PHYSICAL_STORAGE_UNKNOWN_VIA_DRIVER` warning |

> **Honesty & Guardrail Policy:** Because Neo4j AuraDB Free does not expose physical store bytes over the Bolt driver, `AuraDBCapacityGuard` never fabricates physical disk byte readings. Instead, it combines exact node/relationship quota counts, logical text+float32 estimates, configurable `capacity_unknown_storage_policy` (`"warn"` default / `"block"` strict), `capacity_max_batch_chunks=50`, `capacity_max_projected_batch_growth_nodes=2000`, and an exclusive file lock (`acquire_ingestion_lock`).

---

## 3. Pipeline Storage, Deduplication & Caching Implementations (`d:\Project_new\Project\src\`)

### 3.1 Summary of Implemented Modules & Extensions

| Component / File | Implemented Behavior & Safeguard |
| :--- | :--- |
| `src/config/settings.py` | Added external cache directories (`12_extraction_cache`, `13_embedding_cache`, `14_ingestion_checkpoints`), AuraDB quota defaults, `capacity_budget_utilization=0.70`, `capacity_max_batch_chunks=50`, `capacity_max_projected_batch_growth_nodes=2000`, `capacity_unknown_storage_policy`. |
| `src/ingestion/deduplication.py` | Content SHA-256 + prepared/original provenance identity (`build_document_identity`), distinguishing `EXACT_DUPLICATE_SKIP` vs `AMENDMENT_OR_NEW_VERSION` vs `NEW_DOCUMENT` against live `:Document` nodes. |
| `src/ingestion/text_cleaner.py` & `src/ingestion/chunker.py` | Opt-in conservative normalization (`remove_repeated_margins=True` removes repeated running headers/footers detected on >=45% of pages with >=3 pages; `normalize_ocr_artifacts=True`) and `skip_boilerplate_fragments=True` while preserving backward-compatible defaults (`False`) for existing `DOC-47556119c8318226` chunk IDs. Added `analyze_chunk_efficiency()`. |
| `src/knowledge_graph/canonical.py` | Conservative cross-document entity resolution (`CanonicalEntityResolver`) blocking merges across incompatible labels or incompatible jurisdictions (e.g., `"Ernakulam District"` vs `"Kochi Corporation"` vs `"Kerala State"`). Qualifier/polarity-safe claim identity (`compute_canonical_claim_identity`) incorporating predicate/claim polarity, dates/FY, currency, amounts, and units so contradicting or multi-year budget claims are never collapsed. |
| `src/knowledge_graph/repository.py` | Added optional `:Document` provenance properties (`content_sha256`, `original_document_id`, `original_document_hash`, `edition_or_version`, `jurisdiction` written conditionally via Cypher `FOREACH` without `null` bloat), `source_chunk_ids` multi-source `COALESCE` list accumulation on entities/relationships/claims, and per-batch deduplication. |
| `src/extraction/cache.py` & `src/extraction/pipeline.py` | `PersistentExtractionCache` strictly partitions `live/` from `fixture_isolated/`, verifies SHA-256 payload checksums, strips credential keys, never caches `FAILED`/`REJECTED` outcomes, and rebinds chunk/document provenance (`source_chunk_id`, `chunk_id`, deterministic claim/evidence IDs) upon cache hits across matching model/prompt/schema versions. |
| `src/embeddings/cache.py` | `PersistentEmbeddingCache` + `CachedEmbeddingModel` validates finite `384`-D L2-normalized (`||v|| ~= 1.0`) vectors on read and write and rejects corrupted files cleanly. |
| `src/knowledge_graph/capacity.py` | `AuraDBCapacityGuard` pre-flights net-new vs reused node/relationship deltas before persistence using read-only queries (`UNWIND`), enforces `70%` budget & chunk caps, and acquires `acquire_ingestion_lock()` to serialize writers. |
| `src/ingestion/recovery.py` | `build_reconstruction_plan()` inspects approved `09_oracle_ready/` artifacts, local caches (`12_extraction_cache/`, `13_embedding_cache/`), checkpoints (`14_ingestion_checkpoints/`), and live Neo4j counts read-only without provisioning any secondary database. |
| `src/ingestion/controlled.py` & `src/api/schemas.py` | Exposed optional provenance fields cleanly across `GraphReadService.list_documents()` (with backward-compatible flat/map fallback verified by Stage 8 API tests) and `get_evidence_by_id()`. |

---

## 4. Measured Scalability & Storage-Efficiency Benchmarks (`11_benchmarks/benchmark_results.json`)

Executed via `d:\Project_new\Project\.venv\Scripts\python.exe D:\Project_new\ORACLE-Dataset\scripts\run_benchmarks.py` against genuine `01_raw/state_plans/kerala_orange_book_2026.pdf` (`358` total pages) with isolated cold Pass 1 vs warm Pass 2 CPU `all-MiniLM-L6-v2` embedding caches:

| Workload Pages | PDF Audit (s) | Audit Peak RAM (MiB) | Baseline Chunks (Short Frag `<80`ch) | Optimized Chunks (Short Frag `<80`ch) | Chunks Saved (`%`) | Chars Saved | Opt. Chunk Peak RAM (MiB) | Embed Cold Pass 1 (s) | Embed Cached Pass 2 (s) | Cache Hit Rate |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `10` | `0.212` | `0.178` | `21` (`8`) | `12` (`1`) | `9` (`42.9%`) | `3,373` | `2.023` | `1.2447` | `0.0143` | `1.00` |
| `25` | `0.7117` | `1.191` | `55` (`15`) | `32` (`1`) | `23` (`41.8%`) | `9,563` | `2.054` | `3.0584` | `0.0365` | `1.00` |
| `50` | `1.3025` | `0.989` | `112` (`29`) | `75` (`1`) | `37` (`33.0%`) | `9,635` | `2.119` | `6.4119` | `0.0984` | `1.00` |
| `100` | `3.2395` | `1.343` | `231` (`58`) | `165` (`1`) | `66` (`28.6%`) | `9,778` | `2.237` | `23.4098` | `0.1739` | `1.00` |
| `200` | `6.0961` | `3.086` | `516` (`138`) | `371` (`2`) | `145` (`28.1%`) | `10,120` | `2.537` | `38.8645` | `0.507` | `1.00` |
| `358` | `9.8232` | `5.18` | `893` (`238`) | `649` (`4`) | `244` (`27.3%`) | `10,930` | `2.904` | `52.829` | `1.0546` | `1.00` |

**Un-executed Benchmark Stages (Explicitly Marked):** Live LLM Extraction (`remote LLM deferred`), Live AuraDB Persistence (`authorization boundary`), and External OCR (`tesseract`/`ocrmypdf` not installed). All `100.0%` of non-empty pages preserved valid chunk provenance across all workloads (`provenance_pages_mapped_pct = 100.0`).

---

## 5. Approved-Batch Preview, Capacity Guardrail & Non-Mutation Verification

1. **Full Approved Pilot Corpus Preview (`--mode preview --batch-size 25`, all 10 approved batches):**
   - `approved_documents_count`: `10` (`DOC-27947c0134900a9f` ... `DOC-7399b3f70dad5f95`)
   - `duplicate_check`: All `10` classified `NEW_DOCUMENT` against live `DOC-47556119c8318226`
   - `total_chunks`: `142` (`142` new CPU embeddings computed and stored in `13_embedding_cache/` = `1.15 MiB`)
   - `llm_provider_available`: `false` (`google-genai package is required` / live LLM deferred; `cached_extractions_available = 0`)
   - `capacity_check`: **`status = blocked` (`safe_to_proceed = false`)** — `BATCH_CHUNK_LIMIT_EXCEEDED: batch has 142 chunks (> max 50)` (`projected_nodes: 32 -> 184`, `estimated_batch_logical_bytes = 368,341`). `writes_executed = false`.
2. **Scoped 2-Batch Preview (`--doc-id DOC-27947c0134900a9f --doc-id DOC-c46fb761b8701794 --batch-size 25`):**
   - `approved_documents_count`: `2` (`10` total chunks)
   - **`embedding_cache_hits`: `10`, `embedding_cache_misses`: `0` (`100%` warm cache hit rate)**
   - `capacity_check`: **`status = approved` (`safe_to_proceed = true`)** — `current_nodes = 32 -> projected_nodes = 44`, `projected_node_utilization = 0.00022`, `estimated_batch_logical_bytes = 25,544`, explicit `PHYSICAL_STORAGE_UNKNOWN_VIA_DRIVER` warning retained. `writes_executed = false`.
3. **Resumable Recovery & Reconstruction Plan (`--mode reconstruct --expected-database d6cee752`):**
   - Confirmed `approved_files_count = 10`, `missing_from_db_count = 10`, `checkpoints_found_count = 0`, `authorization_required = true`, and zero database writes.
4. **Storage & Ingestion Unit Tests (`tests/test_foundational_storage_and_ingestion.py`):**
   - All `9` offline unit/recovery tests passed inside the `245 passed` offline suite (`test_document_duplicate_vs_version_and_prepared_derivative`, `test_chunk_optimization_strips_repeated_headers_preserves_provenance`, `test_cross_document_entity_resolution_preserves_jurisdiction_and_ambiguity`, `test_claim_deduplication_preserves_contradictions_dates_and_financial_qualifiers`, `test_extraction_cache_reuse_rebinds_provenance_and_rejects_corruption`, `test_embedding_cache_validation_hit_and_corruption_rejection`, `test_capacity_guard_enforces_70_percent_budget_and_unknown_storage_policy`, `test_batch_runner_interruption_reconciliation_and_recovery`, `test_evidence_inspection_resolves_original_provenance_sidecar`).
