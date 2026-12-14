# Project Oracle — R1.2 Channel Score Semantics, Root Cause & Threshold Compatibility (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** R1.2 | **Contract Version:** `r1.2_bounded_channel_fusion_v1`

---

## 1. Scoring Lifecycle Architecture (Source-Backed)

```mermaid
flowchart LR
    Q[User Query] --> QA[QueryAnalyzer & EntityResolver]
    QA --> VR["VectorRetriever.retrieve()
    Neo4j cosine: (1+cos)/2 in [0,1]
    Filter finite & >= 0.62"]
    QA --> KR["KeywordRetriever.retrieve()
    Lucene fulltext score in [0,+inf)
    Filter finite, >=0 & >= 0.60"]
    QA --> GR["GraphRetriever.retrieve()
    coverage + specificity in [0,+inf)"]
    VR --> SAN["_sanitize_score() + max-dedup per chunk_id
    vector: clamp(raw, 0, 1)"]
    KR --> SAN_K["_sanitize_score() + max-dedup per chunk_id
    keyword: raw / (1 + raw)"]
    GR --> SAN_G["_sanitize_score() + max-dedup per chunk_id
    graph: raw / (1 + raw)"]
    SAN --> FUSE["ResultFusionEngine.fuse()
    final = 0.5*v_norm + 0.2*k_norm + 0.3*g_norm"]
    SAN_K --> FUSE
    SAN_G --> FUSE
    FUSE --> RANK["Deterministic sort:
    (-final, -vec_raw, -graph_raw, -kw_raw, chunk_id)"]
    RANK --> CTX["RetrievedContext & SearchResponse
    score_calibration='uncalibrated_heuristic_fusion'
    scoring_metadata={contract_v1}"]
```

---

## 2. Verified Channel-Specific Score Semantics

| Channel | Index / Computation Source | Raw Mathematical Domain | Transformation Applied (`_transform_score`) | Normalized Output Domain | Interpretation Restriction |
|---|---|---|---|---|---|
| **Vector** | `chunk_embedding` (`vector.similarity_function: 'cosine'`, 384-dim `all-MiniLM-L6-v2`); Neo4j similarity mapped as `(1 + cos) / 2` | `[0.0, 1.0]` (`0.50` = orthogonal) | Bounded identity: `clamp(raw, 0.0, 1.0)` (jitter `±1e-6` tolerated; strictly out-of-range skipped) | `[0.0, 1.0]` | Heuristic semantic similarity rank signal only |
| **Keyword** | `chunk_text_index` Neo4j full-text Lucene index (`db.index.fulltext.queryNodes`) | `[0.0, +inf)` (unbounded BM25/TF-IDF-family Lucene score; not normalized TF-IDF probability) | Monotonic rational saturation: `raw / (1.0 + raw)` | `[0.0, 1.0)` | Monotonic saturation prevents values `> 1.0` from clipping identically to `1.0`; uncalibrated against vector scale |
| **Graph** | `GraphRetriever`: `distinct_entity_hits / total_query_entities + sum(w * 1/(1 + freq))` (w=`1.0` direct, `0.55` 1-2 hop) | `[0.0, +inf)` (`coverage + specificity`, unbounded as entities/hops vary) | Monotonic rational saturation: `raw / (1.0 + raw)` | `[0.0, 1.0)` | Reflects structural graph coverage & entity IDF specificity; not factual truth or calibrated confidence |
| **Fused** | `ResultFusionEngine.fuse()` with fixed configured weights `(0.5, 0.2, 0.3)` | Sum over `[0.0, 1.0)`/`[0.0, 1.0]` | Weighted sum with **no weight redistribution** for absent/empty/unavailable channels | `[0.0, 1.0]` *(for weights summing to `1.0`)* | `score_calibration = "uncalibrated_heuristic_fusion"`, `is_calibrated_probability = False` |

---

## 3. Root Cause of Pre-R1.2 `ISS-007A` Defects

Inspection of pre-R1.2 `src/retrieval/fusion.py` (`SHA-256: 8d7e0566...`) established four mathematical/reliability defects:

1. **Zero-Variance `1.0` Inflation (`_normalize_scores` L37–L41):** Whenever `max_score == min_score` (true for every singleton hit list and every equal-score homogeneous list), `fallback = 1.0 if max_score > 0 else 0.0` forced `normalized_score = 1.0`, making `raw = 0.01` and `raw = 0.95` produce identical `vector_score_normalized = 1.0` and `final_score = 0.50`.
2. **Candidate-Set Distortion & Minimum Collapse:** Relative min-max `(s - min)/(max - min)` depended arbitrarily on competitor spread: a lone candidate with `0.75` scored `1.0` (`final=0.5`), whereas adding a single `0.95` candidate dropped the exact same `0.75` evidence to `normalized_score = 0.0` (`final=0.0`).
3. **Order-Dependent Duplicate Overwrite (`_merge_results` L92):** Repeated occurrences of the same `chunk_id` inside one channel unconditionally executed `fm[f"{source}_score_raw"] = r["raw_score"]`, meaning `[0.90, 0.40]` yielded `0.40 -> 0.0` while `[0.40, 0.90]` yielded `0.90 -> 1.0`. Additionally `_normalize_scores` mutated caller dictionaries in-place.
4. **IEEE 754 `NaN` / Out-of-Domain Bypass:** Neither `VectorRetriever` nor `KeywordRetriever` checked `math.isfinite`, so `NaN < threshold` evaluated `False` in Python and allowed invalid scores straight into fusion, where unvalidated `max_score == min_score` or arithmetic could propagate `NaN` or `1.0`.

---

## 4. Alternatives Evaluated & Mathematical Justification

| Alternative | Singleton Correctness | Homogeneous Preservation | Candidate Independence | Unbounded Channel Safe | API & Threshold Impact | Decision |
|---|---|---|---|---|---|---|
| **A. Bounded Identity everywhere** | Preserved for vector | Preserved for vector | Yes | **Fails** for keyword/graph `> 1.0` | Breaks fused scale when keyword `= 5.0` | Partial (vector only) |
| **B. Channel-Specific Bounded Monotonic Transforms (Vector Identity + Keyword/Graph `x/(1+x)`)** | **Yes** | **Yes** | **Yes** | **Yes** (`[0, 1)`) | **100% compatible** (`0` breaking changes) | **SELECTED** |
| **C. Min-Max + Auxiliary Magnitude Field** | Fixes UI only if consumer re-reads; `normalized` & `final` still `1.0` | Still `1.0` | No | Saturated only per batch | Pollutes `final_score` | Rejected |
| **D. Reciprocal Rank Fusion (RRF)** | Ignores raw magnitude (`1/(k+1)` constant for all singletons!) | Ties lose gap | Partial | Yes | Loses raw score magnitude | Rejected |
| **E. Empirical Logistic/Platt Calibration** | Requires representative labeled Kochi QA corpus (currently `3` chunks from `Floods.pdf`) | Same | Yes | Yes | Statistically invalid without labeled data | Deferred (`ISS-005`) |

---

## 5. Mandatory Phase G — Threshold Compatibility Assessment

| Threshold Setting | Config Source | Consumer Function | Original Stage 8 Scale & Stage | Corrected Scale & Stage | Compatibility Impact | Residual FP / FN Risk |
|---|---|---|---|---|---|---|
| `vector_score_threshold = 0.62` | `Settings` (`VECTOR_SCORE_THRESHOLD`) | `VectorRetriever.retrieve()` (`L103`) | Neo4j cosine `(1+cos)/2` `[0,1]`, **pre-fusion raw** (`raw < 0.62`) | Unchanged (`[0,1]`, pre-fusion raw; now also rejects non-finite `NaN`/`inf` & `bool`) | **Zero breaking impact** — operates on raw score prior to `ResultFusionEngine` | FP: topically broad chunks with cosine >= `0.62` still pass pre-fusion (e.g. FEMA `P10-C0017 = 0.635` on Kochi budget query — addressed by R1.3 applicability); FN: low-keyword paraphrases `< 0.62` still dropped unless rescued by keyword/graph |
| `keyword_score_threshold = 0.60` | `Settings` (`KEYWORD_SCORE_THRESHOLD`) | `KeywordRetriever.retrieve()` (`L92`) | Neo4j Lucene full-text score `[0,+inf)`, **pre-fusion raw** (`raw < 0.60`) | Unchanged (`[0,+inf)`, pre-fusion raw; now also rejects negative & non-finite `NaN`/`inf`) | **Zero breaking impact** — raw threshold evaluated strictly before `raw/(1+raw)` saturation | Unbounded Lucene scores depend on corpus IDF; large-corpus calibration remains pending Kochi ingestion (`ISS-003`) |

---

## 6. Distinction Between Score Concepts

- **Raw channel signal (`*_score_raw`):** Unmodified finite domain score emitted by Neo4j/GraphRetriever.
- **Transformed signal (`*_score_normalized`):** Monotonically bounded `[0, 1]` or `[0, 1)` transform for fusion; **not** a probability and **not** statistically equated across vector, keyword, and graph channels.
- **Fused ranking score (`final_score`):** Fixed-weight linear combination for relative ordering (`-final_score, -vector_score_raw, -graph_score_raw, -keyword_score_raw, chunk_id`).
- **Contextual applicability / Sufficiency / Claim confidence / Calibrated truth probability:** **Not** established by R1.2 (`ISS-007B` handles applicability; `ISS-002` + `ISS-023` handle verification/confidence).
