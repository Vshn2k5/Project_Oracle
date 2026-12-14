# Project Oracle — R1.2-V Production Scoring Contract & Integration Verification (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** `R1.2-V` | **Contract Version:** `r1.2_bounded_channel_fusion_v1`

---

## 1. Source-Backed Production Scoring Call Path

```mermaid
flowchart TD
    REQ["POST /api/v1/retrieval/search (SearchRequest)"] --> ROUTE["src/api/routes/retrieval.py: search_knowledge_graph()"]
    ROUTE --> PIPE["src/retrieval/pipeline.py: RetrievalPipeline.retrieve()"]
    PIPE --> QA["QueryAnalyzer.analyze() + EntityResolver"]
    QA --> VR["VectorRetriever.retrieve()
    Neo4j cosine (1+cos)/2 in [-1e-6, 1+1e-6]
    Reject bool/NaN/inf/out-of-domain -> invalid_count
    Clamp [0,1]; Filter raw < 0.62 -> filtered_out"]
    QA --> KR["KeywordRetriever.retrieve()
    Lucene fulltext in [0,+inf)
    Reject bool/NaN/inf/<0 -> invalid_count
    Filter raw < 0.60 -> filtered_out"]
    QA --> GR["GraphRetriever.retrieve()
    coverage + specificity in [0,+inf)
    Reject bool/NaN/inf/<0 hits/specificity"]
    VR --> FUSE["ResultFusionEngine.fuse() (src/retrieval/fusion.py)
    Validate chunk_id str.strip() & _sanitize_score()
    Quarantine conflicting provenance on identical chunk_id
    Order-invariant max per channel (_transform_score)
    Weighted sum: 0.5*v_norm + 0.2*k_norm + 0.3*g_norm, clamp [0,1]"]
    KR --> FUSE
    GR --> FUSE
    FUSE --> RANK["Deterministic sort:
    (-final_score, -vector_raw, -graph_raw, -keyword_raw, chunk_id)"]
    RANK --> CB["ContextBuilder.build_context() (R1.1 multi-evidence preserved)"]
    CB --> APP["assess_evidence_coverage() (R1.3 applicability preserved intact)"]
    APP --> WARN["Pipeline Warnings & scoring_metadata:
    aggregate retriever+fusion invalid_scores_filtered
    and metadata_conflicts_quarantined"]
    WARN --> DTO["SearchResponse & RetrievedChunkDTO
    Field(allow_inf_nan=False) on 7 score fields"]
    DTO --> UI["frontend/src/pages/AskOraclePage.tsx
    score_calibration + configured thresholds + (heuristic) rank_signal"]
```

---

## 2. Legacy `_normalize_scores` & `test_min_max_normalization_standard` Audit (Phase C)

- **AST & Call-Site Proof (`src/` vs `tests/`):**
  - Full AST scan across `src/**/*.py` (`VFY-T08`) found **zero** references to `ResultFusionEngine._normalize_scores`.
  - The only call sites across the entire repository are in `tests/test_retrieval.py` (`L52` and `L72`) for backward-compatibility testing of `ResultFusionEngine._normalize_scores`.
- **Why `test_min_max_normalization_standard` Still Passes Without Legacy Defect:**
  - Inside `src/retrieval/fusion.py:151-172`, `_normalize_scores` already delegates to `self._sanitize_score()` and `self._transform_score()` (`vector` bounded identity).
  - For the test vector inputs `[0.5, 1.0, 0.0]`, bounded identity `clamp(raw, 0.0, 1.0)` naturally maps `[0.5, 1.0, 0.0] -> [0.5, 1.0, 0.0]`, matching `[0.5, 1.0, 0.0]` as a fixed point of `[0, 1]` identity rather than min-max scaling!
  - Testing zero-variance homogeneous input `[0.12, 0.12]` via `_normalize_scores` yields `[0.12, 0.12]` (proving legacy `1.0` fallback cannot occur even on direct calls).

---

## 3. Channel Semantics, Thresholds & Weighting Contract

| Component | Source Symbol | Domain / Rule | Pre-R1.2-V Defect | Post-R1.2-V Hardened Guarantee |
|---|---|---|---|---|
| Weights | `ResultFusionEngine.__init__`, `Settings.__post_init__` | Finite float `>= 0` (non-`bool`), `sum == 1.0 ± 1e-6`, no absent-channel redistribution | Accepted `sum = 2.4` (`final_score = 2.25`) | Fails explicitly with `ValueError` / `ConfigurationError`; `final_score` strictly bounded in `[0.0, 1.0]` |
| Vector Score | `VectorRetriever.retrieve`, `_sanitize_score` | `[-1e-6, 1.0 + 1e-6]` accepted & clamped `[0.0, 1.0]`; strictly `< 0.62` filtered pre-fusion | `VectorRetriever` accepted `score = 100.0`; `invalid_count` lost before fusion | Rejects `bool`, `NaN`, `±inf`, and `< -1e-6` or `> 1.0 + 1e-6` BEFORE clamping in both `VectorRetriever` & `fuse()` |
| Keyword Score | `KeywordRetriever.retrieve`, `_sanitize_score`, `_transform_score` | Finite `[0.0, +inf)`; `< 0.60` filtered pre-fusion; transformed via `raw / (1 + raw)` in `[0, 1]` (float64 saturates `1.0` above `~1e16`) | Invalid retriever scores didn't reach pipeline `warnings` | Rejects `bool`/`NaN`/`±inf`/`<0` in both layers and propagates `invalid_scores_filtered` to pipeline |
| Graph Score | `GraphRetriever.retrieve`, `_sanitize_score`, `_transform_score` | Finite `[0.0, +inf)`; transformed via `raw / (1 + raw)` in `[0, 1]` | Unchecked `distinct_entity_hits`/`specificity_score` | Rejects `bool`/`NaN`/`±inf`/`<0` hits or specificity and propagates invalid count |
| Candidate ID & Provenance | `ResultFusionEngine.fuse` | Non-blank `str` `chunk_id`; identical provenance across duplicates/channels; sparse optional `None` merges | Accepted `"   "` / `123`; silently merged conflicting metadata (`G3,G4,G5`) | Rejects blank/non-string `chunk_id`; quarantines conflicting `chunk_id` order-invariantly & logs warning into `RetrievedContext.warnings` |

---

## 4. API & Frontend Semantic Audit (Phase K)

- **API Serialization (`src/api/schemas.py` & `src/api/routes/retrieval.py`):**
  - `RetrievedChunkDTO` now enforces `Field(..., allow_inf_nan=False)` on all 7 float fields (`vector_score_raw`, `keyword_score_raw`, `graph_score_raw`, `vector_score_normalized`, `keyword_score_normalized`, `graph_score_normalized`, `final_score`), raising `pydantic.ValidationError` instead of silently emitting JSON `null`.
  - `SearchResponse` preserves all required keys (`score_calibration`, additive `scoring_metadata` with `conflicting_chunk_ids` / `metadata_conflicts_quarantined`, `evidence_coverage`, `context_metadata`, `evidence`, `claims`, `warnings`, `limitations`).
- **Frontend Semantic Copy Audit (`frontend/src/`):**
  - Inspected all TypeScript/TSX consumers (`AskOraclePage.tsx`, `adapters.ts`, `oracleApi.ts`).
  - `AskOraclePage.tsx:444` displays `Calibration: {searchResult.score_calibration}` (`uncalibrated_heuristic_fusion`), and line `577` renders `rank_signal={chunk.final_score.toFixed(3)} (heuristic)`.
  - Fixed misleading copy at `AskOraclePage.tsx:584` from `"No chunks cleared the calibrated relevance thresholds."` to `"No chunks cleared the configured relevance thresholds."` (matches backend `pipeline.py:295`).
  - Verified frontend build cleanly with `tsc.cmd -b --noEmit` (exit code `0`). Runtime headless browser execution was not performed during R1.2-V and is explicitly recorded as not executed.

---

## 5. R1.1 Multi-Evidence & R1.3 Compatibility Preservation

- `ContextBuilder` (`src/retrieval/context_builder.py`, SHA-256 `33c4d69d...`) and `assess_evidence_coverage` (`src/retrieval/applicability.py`, SHA-256 `80887268...`) were **unmodified**.
- All `20/20` R1.1 multi-evidence scenarios (`tests/test_iss006_multi_evidence.py`) and all `75/75` combined Stage 8 + R1.3 + settings + model tests pass without modification.
