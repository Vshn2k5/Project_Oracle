# Project Oracle — R1.3 Root Cause, Lifecycle Trace & Relevance Design (`ISS-007B`)

> **Issue ID:** `ISS-007B` | **Contract Version:** `r1.3_contextual_applicability_v1` | **Date:** `2026-12-10`

---

## 1. End-to-End Retrieval & Coverage Lifecycle (20-Stage Trace)

```mermaid
flowchart TD
    U[1. User Query] --> QN[2-4. QueryAnalyzer Normalization & Keywords]
    QN --> ER[5-6. EntityResolver Catalog Lookup & Ambiguity Preservation]
    ER --> VR[7. VectorRetriever >= 0.62]
    ER --> KR[8. KeywordRetriever >= 0.60]
    ER --> GR[9. GraphRetriever 1-2 Hop Entities]
    VR & KR & GR --> FUS[10-12. R1.2 Bounded Fusion r1.2_bounded_channel_fusion_v1]
    FUS --> CB[13-15. ContextBuilder R1.1 Multi-Evidence, Quarantine & Budget]
    CB --> REQ["15b. R1.3 extract_query_requirements()
    Topic / Geo / Entity / ID / Finance / Temporal / Policy"]
    REQ --> COV["15c. R1.3 assess_evidence_coverage()
    Retained Clean Evidence + Chunk Text ONLY"]
    COV --> ST[16-17. Compatible retrieval_status + Warnings + Epistemic Limits]
    ST --> RET[18-20. RetrievedContext -> SearchResponse -> Frontend AskOracle]
```

### Exact Defect Location in Pre-R1.3 Code
In pre-R1.3 `src/retrieval/pipeline.py` (L268–279), once `ContextBuilder` returned >= 1 linked `Evidence` record, `RetrievalPipeline.retrieve()` unconditionally assigned `retrieval_status = "success"`. It performed **zero** checks on:
1. Whether retrieved documents matched the requested geography, project entity, financial status, period, or policy scope.
2. Whether multi-part query needs were only partially covered or omitted under R1.1 context limits (`omitted_evidence_ids`).
3. Whether valid text-only chunks lacking graph `Claim` nodes actually answered the query (`not evidence` unconditionally forced `insufficient_evidence` even for clear text answers).

---

## 2. Alternatives Evaluated

| Alternative | Singleton & Synonym Safe | Handles Geo/Finance/Time/Policy | Multi-Part & Omission Aware | Dependencies / Cost | Selected |
|---|---|---|---|---|---|
| **A. Threshold-Only Filtering** | Hurts valid low-keyword singletons | Fails completely | No | Zero | Rejected |
| **B. Query-Requirement Matching** | Partial without source checks | Partial | Needs retained context | Low deterministic | Combined into Solution |
| **C. Source-Aware Contextual Applicability** | Misses un-tagged metadata without text | Needs multi-part aggregation | Partial | Low deterministic | Combined into Solution |
| **D. Post-Context Evidence-Coverage Assessment** | Yes | With B+C | Yes (`omitted`, `quarantined`, conflicts) | **Zero extra DB/LLM cost** | **SELECTED (B+C+D Hybrid)** |
| **E. LLM Relevance / Entailment Judge** | — | — | — | Blocked (Qwen offline, 13-29s/call) | Prohibited / Deferred |
| **F. Learned Reranker / Calibrated Classifier** | — | — | — | No labeled Kochi dataset; no new models | Prohibited / Deferred |

---

## 3. False-Positive & False-Negative Analysis (Phase J)

Running `evaluate_controlled_fp_fn()` (`tests/test_iss007b_relevance_applicability.py`) over 10 isolated unseen evaluation scenarios (`EVAL-01`..`EVAL-10`):
- **True Negatives (`6/6`, `0` FP):** Rejected FEMA brochure on Kochi Perandoor budget (`EVAL-01`), draft proposed Rs 30 cr for Surat (`EVAL-02`), DPR estimate Rs 11 cr for Coimbatore (`EVAL-03`), FY 2019-20 figure for FY 2025-26 query (`EVAL-04`), Vyttila hub budget for Perandoor query (`EVAL-05`), and CRZ rules for project clearance confirmation (`EVAL-06`).
- **True Positives (`4/4`, `0` FN):** Accepted general urban permeable pavement guidance (`EVAL-07`), national NDMA preparedness guidelines for Kochi (`EVAL-08`), text-only floodwall chunk lacking graph Claims (`EVAL-09`), and positively sanctioned Patna Kankarbagh budget (`EVAL-10`).
- **Measured Controlled Accuracy:** `10 / 10` (`FP = 0`, `FN = 0`). *Caveat: Controlled synthetic metrics evaluate rule logic only and must NOT be cited as representative real-world Kochi corpus accuracy.*

### Known Deterministic Limitations
- Relies on surface capitalization/prepositions and EntityResolver catalogs when geographic/project entities lack Neo4j catalog nodes.
- Cannot verify true semantic contradiction across unlinked prose if neither structured polarity (`supports=False`) nor competing monetary figures appear.
- Does not establish legal precedence, semantic entailment, or factual truth (`epistemic_limitations` always surfaced).
