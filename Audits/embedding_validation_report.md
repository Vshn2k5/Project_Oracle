# Project Oracle — Stage 6: Embedding Infrastructure Validation Report

**Date:** 2026-12-03  
**Scope:** CPU-only validation, benchmarking, token-limit remediation, flood-domain semantic evaluation, Neo4j vector-index compatibility audit, regression testing, and Stage 7 controlled-ingestion preparation.  
**Operational Constraints Honored:** Zero LLM server calls, zero GPU/CUDA usage, zero operational Neo4j writes, zero credentials exposed, zero `LLM.ipynb` / Colab / Git push changes.

---

## Final Verdict

> **B. EMBEDDING INFRASTRUCTURE VERIFIED — VECTOR INDEX VALIDATION PENDING.**

**Evidence-Based Justification:**
1. `sentence-transformers/all-MiniLM-L6-v2` initializes and runs reliably on CPU (`torch 2.13.0+cpu`, `sentence-transformers 6.0.0`, `0.946 s` warm cached load, `+18.93 MiB` RSS delta, `87.34 MiB` local cache) producing deterministic, finite, L2-normalized `384`-D `float32` vectors at `174.73 texts/sec` (`batch_size=32`).
2. Silent truncation on the `9.09%` (`3/33`) of `data/raw/Floods.pdf` chunks exceeding `256` tokens has been remediated inside `SentenceTransformerEmbedder` via provenance-preserving sentence-boundary token-window pooling (`window_mean`), preserving all existing `DocumentChunk` sizes, identifiers, and LLM extraction boundaries while recovering `+0.1052` cosine similarity on tail content beyond token `256`.
3. Flood-domain semantic evaluation (`20` passages, `10` queries including `7` low-keyword-overlap paraphrases) achieved `10/10` relevant-above-distractor separation (`+0.4339` mean cosine margin), `MRR = 0.9000` (`0.9286` low-overlap), `Recall@3 = 0.7700` (`0.8571` low-overlap), and `100%` ranking consistency.
4. All static Neo4j vector-index contracts (`chunk_embedding`, `384`, `'cosine'`, `(c:Chunk)` on `c.embedding`) align 100% across `schema.py`, `repository.py`, `orchestrator.py`, and `vector_retriever.py`; however, live read-only Neo4j connectivity returned `DatabaseConnectionError` (`Unable to retrieve routing information`), leaving **live index existence and `ONLINE` state verification pending** until Neo4j connectivity is restored.

---

## 1. Targeted Source Inspection & Implemented Hardening

Inspected existing modules: `src/embeddings/embedder.py`, `src/embeddings/__init__.py`, `src/config/settings.py`, `src/models/document.py`, `src/models/retrieval.py`, `src/retrieval/vector_retriever.py`, `src/retrieval/pipeline.py`, `src/knowledge_graph/schema.py`, `src/knowledge_graph/repository.py`, `src/ingestion/chunker.py`, `src/ingestion/orchestrator.py`, `ingest.py`, `retrieve.py`, `requirements.txt`, `pytest.ini`, and `tests/test_embeddings.py`.

### Gaps Identified & Remediated

| Gap Found in Existing Code | Minimal Remediation Implemented |
| :--- | :--- |
| `SentenceTransformer(model_name)` did not pin `device="cpu"`, risking GPU contention on the laptop's 4 GB RTX 3050. | Added `embedding_device: str = "cpu"` and `embedding_normalize: bool = True` to `Settings` (`src/config/settings.py`, `.env.example`) and defaulted `SentenceTransformerEmbedder(..., device="cpu")`. |
| Raw `SentenceTransformer.encode("")` silently returned a unit-norm (`1.0`) vector for empty/blank strings. | Added strict input validation rejecting empty, whitespace-only, or non-string inputs with `ValueError`; `embed_batch([])` returns `[]` cleanly. |
| No output finiteness, dimension, or L2-norm verification after `.encode()`. | Added `_finalize_vector()` enforcing exact `384` length, `math.isfinite`, and unit L2 normalization when configured (rejecting zero-norm vectors with `EmbeddingError`). |
| `get_sentence_embedding_dimension()` emitted a `FutureWarning` on `sentence-transformers==6.0.0`. | Resolved `get_embedding_dimension()` first with fallback to `get_sentence_embedding_dimension()`. |
| Backend initialization failures leaked raw `OSError`/Hub exceptions instead of `EmbeddingError`. | Wrapped backend load failures cleanly in `EmbeddingError` while keeping `ValueError` for dimension mismatch. |
| Inputs exceeding `256` tokens were silently truncated by `SentenceTransformer.encode()`. | Added `long_text_strategy="window_mean"` (or `"raise"`) with sentence-boundary (and word-boundary fallback) token-window pooling plus structured `EmbeddingWindowEvent` telemetry. |

---

## 2. CPU Embedding Model Validation (Task 2)

| Check | Measured Result |
| :--- | :--- |
| Model identifier | `sentence-transformers/all-MiniLM-L6-v2` |
| Runtime environment | Python `3.13.14`, `torch 2.13.0+cpu` (`cuda_available=False`), `sentence-transformers 6.0.0`, Windows 11 (`16` logical CPUs) |
| Execution device | `cpu` (verified via `str(model.device) == "cpu"`) |
| Local cache location & size | `C:\Users\Vishnu R\.cache\huggingface\hub\models--sentence-transformers--all-MiniLM-L6-v2` (`87.34 MiB`, downloaded once and reused via `local_files_only=True`) |
| Pipeline modules | `0: Transformer`, `1: Pooling`, `2: Normalize` |
| Output dimension & dtype | `384`, `float32` (converted to Python `list[float]` by wrapper) |
| Finite values (single & batch) | `True` (all finite) |
| L2 normalization behavior | Native `Normalize` module outputs unit norm (`1.000000`); `max_abs_diff(default, explicit normalize_embeddings=True) = 0.0` |
| Repeated-input determinism | `max_abs_diff = 0.0` (single vs repeated single, and single vs batch element 0) |
| Empty-input handling | Raw `encode("")` produced `l2_norm = 1.0`; hardened `SentenceTransformerEmbedder` raises `ValueError` for `""`, `"   "`, `None`, and invalid types |

---

## 3. CPU Resource & Performance Benchmarks (Task 3)

All benchmarks ran strictly on CPU with zero GPU/CUDA allocation.

### Latency & Memory

| Metric | Measured Value |
| :--- | :--- |
| Cold initialization (including first-time HF Hub download) | `135.10 s` |
| Warm cached initialization (`local_files_only=True`, `device="cpu"`) | **`0.9459 s`** |
| Single-text latency (20 steady-state runs) | Mean **`31.66 ms`**, Median **`30.94 ms`**, P95 **`36.95 ms`**, Min `25.90 ms`, Max `41.51 ms` |
| Process RSS before model load (PyTorch/ST imported) | `403.20 MiB` |
| Process RSS after loading `all-MiniLM-L6-v2` weights | `422.13 MiB` (**`+18.93 MiB`** net model delta) |
| Peak process working set (RSS) | `426.16 MiB` |
| Local model cache footprint on disk | `87.34 MiB` |

### Batch Size Scaling (64 Realistic Flood-Domain Passages on CPU)

| Batch Size | Total Time (s) | Latency (ms / text) | Throughput (texts / sec) | Relative Speedup vs `bs=1` |
| :---: | :---: | :---: | :---: | :---: |
| `1` | `1.7322` | `27.07` | `36.95` | `1.00x` |
| `8` | `0.4766` | `7.45` | `134.29` | `3.63x` |
| `16` | `0.4350` | `6.80` | `147.11` | `3.98x` |
| **`32`** *(default)* | **`0.3663`** | **`5.72`** | **`174.73`** | **`4.73x`** |

End-to-end embedding of all `33` real `data/raw/Floods.pdf` chunks (including token inspection and windowing of the 3 oversized chunks) completed in **`2.025 s`** (`16.3 chunks/s`, all `384`-D unit-norm `1.000000`).

---

## 4. Token-Limit & Chunking Compatibility Assessment (Task 4)

- **Actual Configured Model Limit:** `model.max_seq_length = 256`, `tokenizer.model_max_length = 256` (including `[CLS]` and `[SEP]`).
- **Existing Chunking Strategy:** `DocumentChunker(max_characters=1200, overlap_characters=200)` preserves page boundaries and emits deterministic IDs (`DOC-<sha16>-P<page>-C<idx>`).

### Measured Token Counts (Real `all-MiniLM-L6-v2` WordPiece Tokenizer)

| Source | Total Items | Min | Median | Mean | P90 | Max | Exceeding `256` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `data/raw/Floods.pdf` (16 pages) | `33` chunks | `13` | `219.0` | `175.8` | `250.4` | **`268`** | **`3` (`9.09%`)** |
| `tests/fixtures/flood_extraction_reference.json` | `4` examples | `27` | `45.0` | `85.8` | — | `226` | `0` (`0.0%`) |
| `tests/fixtures/flood_extraction_heldout.json` | `2` examples | `37` | `47.0` | `47.0` | — | `57` | `0` (`0.0%`) |

### Chunks Exceeding `256` Tokens in `data/raw/Floods.pdf`

| Chunk ID | Page | Chars | Tokens | Overflow | Silently Lost Without Remediation |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `DOC-47556119c8318226-P02-C0001` | `2` | `1180` | `268` | `+12` (`4.48%`) | `"the road, but thought it wasn ' t that deep."` |
| `DOC-47556119c8318226-P14-C0026` | `14` | `1175` | `260` | `+4` (`1.54%`) | `"go another way!"` |
| `DOC-47556119c8318226-P15-C0029` | `15` | `1199` | `260` | `+4` (`1.54%`) | `"week or longer."` |

### Remediation Decision & Empirical Verification

- **Why `DocumentChunker` was NOT globally shrunk:** Reducing `max_characters` globally would alter deterministic `chunk_id`s, break alignment with existing Stage 5/5.1 reference chunk `floods_pdf_p04_c0006` (`1181` chars, `226` tokens), and degrade LLM extraction context continuity.
- **Smallest Provenance-Preserving Fix Implemented:** Token-aware sentence-boundary sub-window pooling (`long_text_strategy="window_mean"`) inside `SentenceTransformerEmbedder`:
  - Inputs `<= 256` tokens (`90.91%` of `Floods.pdf`) take the zero-overhead single-pass fast path.
  - Inputs `> 256` tokens are split on sentence boundaries (with word-boundary fallback for oversized single sentences) into sub-windows `<= 256` tokens, encoded in batch, token-weighted mean pooled, L2-renormalized, and logged via `EmbeddingWindowEvent`.
  - **Measured Tail-Recovery Lift (326-token test passage with flood directive after token 256):** Raw truncated `encode()` cosine = `0.0839` vs `window_mean` cosine = **`0.1891`** (**`+0.1052` absolute / `+125.4%` relative recovery**).

---

## 5. Flood-Domain Semantic Retrieval Evaluation (Task 5)

Manually curated evaluation set: **`20` passages** (`2` per topic across all `7` urban flood categories + `6` unrelated distractors including lexical traps such as *"email channel / click-through flow"* and *"ticket pricing budget / seating zone"*) and **`10` queries** (`7` low-keyword-overlap paraphrases + `3` domain-terminology / multi-topic queries).

### Aggregate Metrics

| Metric | All 10 Queries | 7 Low-Overlap Paraphrases |
| :--- | :---: | :---: |
| Mean Recall@1 | `0.4000` | `0.4286` |
| Mean Recall@3 | **`0.7700`** | **`0.8571`** |
| Mean Recall@5 | **`0.8600`** | `0.9286` |
| Mean Precision@1 | **`0.8000`** | `0.8571` |
| Mean Precision@3 *(max `0.6667` for 2-rel queries)* | `0.5333` | `0.5714` |
| Mean Reciprocal Rank (MRR) | **`0.9000`** | **`0.9286`** |
| Mean Relevant Cosine Similarity | **`0.4540`** | — |
| Mean Distractor Cosine Similarity | **`0.0201`** | — |
| Relevant vs Distractor Margin (`min_rel - max_dist`) | **`+0.0519`** min / **`+0.4339`** mean | — |
| Queries Ranking All Relevant Above All Distractors | **`10 / 10` (`100%`)** | **`7 / 7` (`100%`)** |
| Ranking Consistency Across Repeated Runs | **`1.0000` (`100%`)** | **`1.0000` (`100%`)** |

### Per-Query Highlights & Honest Limitations

- Strong single-topic semantic retrieval even under heavy paraphrasing: `Q01` (flash flooding), `Q04` (rehabilitation), `Q05` (budget prioritization), `Q06` (floodplain zoning), `Q07` (emergency preparedness), and `Q08` (blocked drainage) all achieved **`MRR = 1.0000` and `Recall@3 = 1.0000`**.
- Adjacent-subtopic confusion observed on `Q02` (*"Trash and mud clogging neighborhood gutters..."* ranked porous-pavement mitigation `P05` at rank 1 ahead of `P03` at rank 2, `MRR = 0.50`) and multi-topic `Q10` (budget + mitigation + rehabilitation ranked wetland mitigation `P06` at rank 1 ahead of `P09` at rank 2, `MRR = 0.50`).
- **Dataset Limitations:** `20` short synthetic passages (`1`–`2` sentences each) validate directional semantic fitness and lexical-trap rejection, but do **not** measure large-corpus recall over hundreds of noisy municipal PDF chunks. Adjacent-subtopic overlap confirms why Project Oracle's **hybrid retrieval** (vector + full-text keyword + Neo4j graph traversal) is required for production precision.

---

## 6. Neo4j Vector Index Compatibility Assessment (Task 6)

### Static Contract Verification (All Verified Compatible)

| Contract Dimension | `embedder.py` / `settings.py` | `schema.py` | `repository.py` / `orchestrator.py` | `vector_retriever.py` | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| Vector index name | — | `chunk_embedding` | — | `'chunk_embedding'` | **MATCH** |
| Node label & property | `EmbeddedChunk.embedding` | `(c:Chunk) ON (c.embedding)` | `MERGE (n:Chunk)` / `SET n.embedding` | `queryNodes('chunk_embedding', ...)` | **MATCH** |
| Dimensions | `384` | `vector.dimensions: 384` | `list(e_chunk.embedding)` (`384`) | `embedder.embed_text(...)` (`384`) | **MATCH** |
| Similarity function | Unit L2-normalized (`1.0`) | `'cosine'` | Float list | Cosine `score` | **MATCH** |
| Chunk metadata fields | `DocumentChunk` | `chunk_document_id_index`, `chunk_page_index`, `chunk_text_index` | `id`, `text`, `page`, `chunk_index`, `source_path`, `document_id` | `node.id`, `node.text`, `node.page`, `node.document_id`, `node.source_path` | **MATCH** |

### Non-Blocking Design Notes
- Single-node `repository.upsert_chunk()` does not accept an optional `embedding` parameter; operational chunk embedding persistence relies on `repository.batch_upsert_chunks()` (which `IngestionOrchestrator` uses).
- `apply_schema(connection, settings)` must receive `settings` to create `chunk_embedding` (omitting `settings` logs a warning and skips vector-index creation).

### Live Read-Only Connectivity Check
- **Result:** `connected = False` (`DatabaseConnectionError`: `Unable to retrieve routing information`; `write_operations_performed = 0`; zero credentials logged).
- **Blocker:** The configured Neo4j instance in local `.env` is currently unreachable/offline (or paused/rotated). Once live connectivity is restored, execute a read-only `SHOW INDEXES` check (and `apply_schema(connection, settings)` only if `chunk_embedding` does not yet exist) to verify `state == 'ONLINE'`, `vector.dimensions == 384`, and `vector.similarity_function == 'cosine'`.

---

## 7. Regression Testing Summary (Task 7)

Tests are strictly separated via `pytest.ini` markers:
- `integration`: requires a live Neo4j instance (`15` tests).
- `embedding_integration`: requires real local cached `sentence-transformers/all-MiniLM-L6-v2` on CPU (`4` tests in `tests/test_embedding_integration.py`).

| Test Run | Command | Actual Result |
| :--- | :--- | :--- |
| Mocked Unit Tests Only | `.\.venv\Scripts\python.exe -m pytest -m "not integration and not embedding_integration" -q` | **`197 passed, 19 deselected in 12.89s`** |
| Real CPU Embedding Model Tests | `.\.venv\Scripts\python.exe -m pytest -m "embedding_integration" -v` | **`4 passed, 212 deselected in 26.83s`** |
| Combined Offline Suite | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **`201 passed, 15 deselected in 23.83s`** |

Unit tests in `tests/test_embeddings.py` cover: `384`-D validation and mismatch failure, default CPU device wiring via `Settings` & `create_embedder`, graceful `EmbeddingError` wrapping on backend init failure, single/batch encoding, finite-value enforcement, L2 normalization & unnormalized mode, deterministic repeatability, empty/whitespace/invalid input rejection, `window_mean` & `raise` token-limit strategies (sentence and word fallback), and mocked end-to-end Neo4j vector-index schema/repository/retriever contract compatibility.

---

## 8. Controlled Knowledge Graph Ingestion Blueprint (Task 8 — Zero Writes Executed)

To unblock end-to-end Knowledge Graph ingestion and hybrid retrieval validation while LLM server development is frozen, use a **strictly provenance-labeled, quality-gated fixture replay path** that requires zero remote LLM calls and never bypasses Stage 5/5.1 semantic validation:

1. **Curated Reviewed Fixture Source (Not Live LLM Output):**
   - Assemble a small human-reviewed JSON dataset (`tests/fixtures/controlled_kg_seed.json`) starting from the validated Stage 5/5.1 reference/held-out schemas (`flood_extraction_reference.json`, `flood_extraction_heldout.json`) and reviewed `Floods.pdf` chunks.
   - Bind every record to deterministic `(document_id, chunk_id, page_number, chunk_index, source_path)` and a SHA-256 hash of `chunk.text` so text drift fails fast.
   - Tag every record explicitly with `extraction_source = "manually_reviewed_fixture"` and `fixture_version` — never misrepresenting manually reviewed records as live LLM generation.
2. **Reuse `ExtractionPipeline` Without Bypassing Validation:**
   - Implement an explicit `FixtureReplayLLMProvider(LLMProvider)` (strictly for controlled/seeded ingestion, raising on any chunk not present in the reviewed fixture manifest) and pass it into `ExtractionPipeline(provider, enforce_quality_gate=True)`.
   - Every entity, relationship direction, evidence quote span, and claim must STILL pass `check_entity_ontology_compatibility`, `check_relationship_ontology_compatibility`, `check_relationship_evidence_alignment`, `match_evidence_quote`, and Quality Gate (`safe_for_persistence == True`) before persistence.
3. **Real CPU Embeddings & Provenance Preservation:**
   - Generate real `384`-D unit-norm embeddings via `SentenceTransformerEmbedder(device="cpu", long_text_strategy="window_mean")`, recording `embedding_model`, `embedding_dimension=384`, and any `EmbeddingWindowEvent` metadata.
4. **Pre-Write Neo4j Gate:**
   - Restore live Neo4j connectivity, verify `chunk_embedding` (`384`, `'cosine'`, `ONLINE`) via read-only `SHOW INDEXES`, run dry-run validation (`0` writes) confirming every chunk passes the Quality Gate, and only then execute controlled idempotent `MERGE` ingestion followed by live `VectorRetriever` + `RetrievalPipeline` verification.

---

## 9. Single Recommended Next Development Task

**Stage 7 — Restore Live Neo4j Connectivity, Verify `chunk_embedding` Vector Index (`ONLINE`, `384`, `cosine`), and Execute Controlled Fixture-Seeded Knowledge Graph Ingestion + Live Hybrid Retrieval Smoke Validation.**
