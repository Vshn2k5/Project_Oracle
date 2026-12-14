# Project Oracle — R1.2 Agent-Facing Score Contract Note (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** R1.2 | **Contract Version:** `r1.2_bounded_channel_fusion_v1`

---

## 1. Public Score Contract (`RetrievedChunk`, `RetrievedContext`, `SearchResponse`)

Downstream consumers (FastAPI clients, future Stage 9 specialist agents, Mediator, and Verification Engine) receive:

### Per-Chunk Score Fields (`RetrievedChunk` / `RetrievedChunkDTO`)

| Field | Scale | Meaning | Permitted Downstream Use | Prohibited Interpretation |
|---|---|---|---|---|
| `vector_score_raw` | `[0.0, 1.0]` | Neo4j cosine similarity `(1 + cos) / 2` (`0.50` = orthogonal; `0.0` if absent) | Inspect semantic proximity signal relative to configured `vector_score_threshold = 0.62` | **Never** treat as factual accuracy, legal validity, or calibrated probability |
| `keyword_score_raw` | `[0.0, +inf)` | Neo4j Lucene full-text score (`0.0` if absent) | Inspect lexical exact-term strength relative to `keyword_score_threshold = 0.60` | **Never** compare raw value directly against vector cosine scale or `[0,1]` probability |
| `graph_score_raw` | `[0.0, +inf)` | `GraphRetriever` structural coverage + entity IDF specificity (`0.0` if absent) | Inspect multi-entity graph connectivity strength | **Never** treat as causal certainty |
| `vector_score_normalized` | `[0.0, 1.0]` | Bounded identity `clamp(vector_score_raw, 0, 1)` | Inspect monotonic bounded vector component used in fusion | **Never** treat singleton/tie magnitude as relative rank guarantee |
| `keyword_score_normalized` | `[0.0, 1.0)` | Rational saturation `raw / (1 + raw)` | Inspect bounded monotonic keyword contribution in fusion | **Never** claim `1.0` equivalence with vector `1.0` |
| `graph_score_normalized` | `[0.0, 1.0)` | Rational saturation `raw / (1 + raw)` | Inspect bounded monotonic graph contribution in fusion | **Never** interpret as probabilistic confidence |
| `final_score` | `[0.0, 1.0]` *(weights sum `1.0`)* | Fixed-weight sum `0.5*v_norm + 0.2*k_norm + 0.3*g_norm` | Primary deterministic **relative ranking** signal across retrieved chunks | **Never** use alone as evidence sufficiency or truth confidence |
| `retrieval_sources` | `tuple[str, ...]` | Sorted contributing channels (`"graph"`, `"keyword"`, `"vector"`) | Check channel agreement vs single-channel hit | Multi-channel overlap != verified truth |

### Response-Level Contract Fields (`RetrievedContext` / `SearchResponse`)

- `score_calibration`: `"uncalibrated_heuristic_fusion"` *(invariant)*.
- `scoring_metadata`: Full R1.2 machine-readable contract descriptor (`scoring_contract_version="r1.2_bounded_channel_fusion_v1"`, `is_calibrated_probability=False`, `weighting_mode="fixed_configured_weights_no_redistribution"`, channel formulas, `threshold_application="pre_fusion_raw_score"`, `invalid_scores_filtered`).
- `warnings` / `limitations`: Includes invalid-score filtering warnings (`"Ignored N invalid or out-of-domain retrieval score(s) during fusion."`), channel degradation notices, and non-probability limitations.
- `context_metadata`: Unchanged R1.1 multi-evidence budget/omission/conflict contract (`input_evidence_count`, `retained_evidence_count`, `omitted_evidence_ids`, `conflicting_evidence_ids`, `evidence_truncated`).

---

## 2. Sanitized Real Response Samples

### 2.1 Live Read-Only AuraDB `d6cee752` Response — Grounded Flood Query (`Floods.pdf`)

```json
{
  "query": "Why do densely populated urban areas and storm drains suffer flash floods?",
  "retrieval_status": "success",
  "score_calibration": "uncalibrated_heuristic_fusion",
  "scoring_metadata": {
    "scoring_contract_version": "r1.2_bounded_channel_fusion_v1",
    "is_calibrated_probability": false,
    "weighting_mode": "fixed_configured_weights_no_redistribution",
    "weights": {"vector": 0.5, "keyword": 0.2, "graph": 0.3},
    "invalid_scores_filtered": 0
  },
  "top_chunk": {
    "chunk_id": "DOC-47556119c8318226-P04-C0006",
    "vector_score_raw": 0.8401584625244141,
    "keyword_score_raw": 2.2385306358337402,
    "graph_score_raw": 1.75,
    "vector_score_normalized": 0.8401584625244141,
    "keyword_score_normalized": 0.6912179897465889,
    "graph_score_normalized": 0.6363636363636364,
    "final_score": 0.7492319201206157,
    "retrieval_sources": ["graph", "keyword", "vector"]
  },
  "claims_count": 6,
  "evidence_count": 6
}
```

### 2.2 Important Restriction Demonstrated on Live AuraDB (`Kochi Perandoor Budget` Query)

```json
{
  "query": "What budget allocations are approved for Kochi Perandoor canal drainage?",
  "retrieval_status": "success",
  "chunk_id": "DOC-47556119c8318226-P10-C0017",
  "vector_score_raw": 0.6349973678588867,
  "vector_score_normalized": 0.6349973678588867,
  "final_score": 0.31749868392944336,
  "retrieval_sources": ["vector"]
}
```

**Why future agents must NOT treat `final_score` or `retrieval_status="success"` alone as sufficiency (handoff to R1.3):** Even with accurate R1.2 magnitude preservation (`0.3175` vs pre-R1.2 inflated `0.5000`), a general flood insurance brochure scored `0.6350 > 0.62` and carried linked `Claim`/`Evidence` nodes, so pre-R1.3 `RetrievalPipeline` still reports `retrieval_status="success"`. Agents must wait for **R1.3 (`ISS-007B`)** contextual applicability and evidence-coverage diagnostics before assuming an answerable factual basis exists.
