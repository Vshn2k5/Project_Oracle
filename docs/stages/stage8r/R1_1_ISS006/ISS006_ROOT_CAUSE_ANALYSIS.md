# ISS-006 — Root Cause Analysis

> **Issue ID:** `ISS-006` | **Severity:** P1 — High | **Status:** Corrected & Verified Offline / Read-Only Live Compatibility Verified  
> **Primary Defect File:** `src/retrieval/context_builder.py` (`ContextBuilder.build_context`)

---

## 1. Exact Source Locations Involved in Evidence Lifecycle

| Stage | File & Symbol | Line Range (Pre-Fix) | Role / Behaviour Observed |
|---|---|---:|---|
| 1–2. Neo4j Storage & Schema | `src/knowledge_graph/repository.py` (`batch_upsert_evidence`, `LINK_CLAIM_EVIDENCE`, `LINK_EVIDENCE_CHUNK`) | `298–310`, `1950–2015` | Supports multiple `(Claim)-[:SUPPORTED_BY]->(Evidence)` edges per Claim; canonical claim merging (`src/knowledge_graph/canonical.py`) preserves independent Evidence records. *(Live AuraDB `d6cee752` currently has `6` claims with `1` evidence each).* |
| 3. Cypher Context Query | `src/retrieval/context_builder.py` (`ContextBuilder.build_context`) | `85–108` | Previously returned distinct `claims` and `evidences`, relying purely on scalar `ev.claim_id` in Python (omitting explicit `claim_evidence_links` projection for M:N shared evidence). |
| 4. Evidence Grouping (**ROOT CAUSE #1**) | `src/retrieval/context_builder.py` (`ContextBuilder.build_context`) | `168–172` | Created a 1-to-1 dict `ev_by_claim: dict[str, dict[str, Any]] = {}` with `if cid_ref and cid_ref not in ev_by_claim: ev_by_claim[cid_ref] = dict(ev)`. Every subsequent Evidence row with the same `claim_id` was **silently discarded**. |
| 5. Context Budget Loop (**ROOT CAUSE #2**) | `src/retrieval/context_builder.py` (`ContextBuilder.build_context`) | `206–227` | Iterated `scored_claims` and performed a single scalar lookup `ev_dict = dict(ev_by_claim[str(cl_dict["id"])])`, enforcing a strict 1-claim-to-1-evidence cardinality and duplicating/re-counting shared evidence if referenced by multiple claims. No `omitted_evidence_ids` or conflict tracking existed. |
| 6. Pipeline Assembly | `src/retrieval/pipeline.py` (`RetrievalPipeline.retrieve`) | `243–288` | Wrapped `graph_context["claims"]` and `graph_context["evidence"]` into `RetrievedContext` cleanly; previously lacked forwarding of `context_metadata` and `ContextBuilder` warnings. |
| 7. API Serialization | `src/api/routes/retrieval.py` (`search_knowledge_graph`) & `src/api/schemas.py` (`SearchResponse`) | `56–73`, `187–204` | Serialized `claims: list[dict]` and `evidence: list[dict]` intact when multi-evidence lists were present (did **not** re-truncate per claim, confirming loss happened upstream in `ContextBuilder`). |
| 8. Frontend Consumption | `frontend/src/pages/AskOraclePage.tsx` & `EvidenceInspectionModal.tsx` | `504–538` | `AskOraclePage` renders every item in `searchResult.evidence` (`searchResult.evidence.map(...)`) and links to `EvidenceInspectionModal` via `ev.id`. Frontend did **not** discard secondary evidence once received from the backend. |

---

## 2. Complete Evidence Lifecycle Data-Flow Diagram (Mermaid)

```mermaid
flowchart TB
    DB[("Neo4j Knowledge Graph: (Claim)-[:SUPPORTED_BY]->(Evidence)-[:DERIVED_FROM]->(Chunk)")]
    CYP["ContextBuilder Cypher Read Query (collect DISTINCT claims, evidences, claim_evidence_links)"]
    RAW["Raw Python Lists: raw_claims, raw_evidence, raw_ce_links"]

    subgraph Before["BEFORE FIX (Defective 1:1 Mapping)"]
        B1["ev_by_claim[cid_ref] = dict(ev) IF cid_ref NOT IN ev_by_claim"]
        B2["Silently Drops E002, E003 for same Claim C001 (66.7% data loss)"]
        B3["Budget Loop picks 1 scalar Evidence per Claim"]
        B1 --> B2 --> B3
    end

    subgraph After["AFTER FIX (Canonical Evidence Identity Indexing)"]
        A1["Index clean canonical_evidence by stable evidence_id"]
        A2["Detect exact duplicates (dedupe + merge claim_ids) vs conflicting identity (quarantine + warn)"]
        A3["Build ordered claim_to_ev_ids[cl_id] (chunk_rank, document_id, page, chunk_id, ev_id)"]
        A4["Budget Loop admits 1..N eligible evidence per claim; tracks shared evidence & omitted_evidence_ids"]
        A5["Return claims (with evidence_ids), unique evidence (with claim_ids), context_metadata, warnings"]
        A1 --> A2 --> A3 --> A4 --> A5
    end

    PIPE["RetrievalPipeline.retrieve -> RetrievedContext"]
    API["FastAPI POST /api/v1/retrieval/search -> SearchResponse"]
    UI["React AskOraclePage (renders all searchResult.evidence cards) & EvidenceInspectionModal"]

    DB --> CYP --> RAW
    RAW -. prior defect .-> Before
    RAW --> After
    After --> PIPE --> API --> UI
```

---

## 3. Causal Chain Explanation

1. **Why it occurred:** When Stage 3 introduced `ContextBuilder`, claims were implicitly assumed to originate from a single chunk and carry a single supporting `Evidence` node. The author indexed raw evidence rows by `claim_id` (`ev_by_claim[cid_ref] = dict(ev)`), guarding insertion with `if cid_ref not in ev_by_claim`.
2. **Under which conditions:** Whenever any `Claim` was associated with two or more distinct `Evidence` records (multi-document corroboration, multiple chunks in one document, or contradictory `supports=True` vs `supports=False` sources) — as designed for Stage 5/8 canonical claim merging in `src/knowledge_graph/canonical.py` — the first `Evidence` encountered won arbitrarily while all subsequent `Evidence` records for that `claim_id` were dropped **before** budget enforcement even began. Furthermore, when two claims shared one `Evidence` node, iterating `for cl in scored_claims` emitted redundant duplicates or failed if only one link was stored on `ev.claim_id`.
3. **Determinism & Scope:** The bug was **100% deterministic**, affected **all claims with >1 evidence** across both graph-only and hybrid retrieval paths (since both converge into `ContextBuilder.build_context`), and occurred prior to context-budget evaluation. Downstream FastAPI serialization and React `AskOraclePage` did **not** perform per-claim truncation.

---

## 4. Reproduction Evidence (Before Correction)

- **Scenario:** Synthetic Phase C fixture: Claim `C001` (*Perandoor Canal widening budget*) linked to 3 distinct Evidence records: `E001` (`D001` p.5, `supports=True`), `E002` (`D002` p.12, `supports=True`), and `E003` (`D003` p.3, `supports=False` contradictory audit note revising budget to INR 9 crore), all comfortably within budget (`max_claims=15`, `max_evidence=15`, `max_total_chars=12000`).
- **Observed Before Fix:**
  - Input evidence count: `3` (`["E001", "E002", "E003"]`)
  - Retained evidence count: **`1`** (`["E001"]`)
  - Dropped evidence IDs: **`["E002", "E003"]`** (dropped silently with zero warning or truncation metadata).
- **Observed After Fix (`pytest tests/test_iss006_multi_evidence.py -v`):**
  - Retained evidence IDs: **`["E001", "E002", "E003"]`** (`3 / 3` retained, `0` dropped, `evidence_ids=["E001", "E002", "E003"]`, both `supports=True` and `supports=False` preserved with intact document/chunk/page/span provenance).

---

## 5. Why the Selected Solution (Alternative B + Read-Only Edge Projection) Addresses the Root Cause

Alternative B indexes clean `Evidence` records by authoritative **`evidence_id`** and maintains explicit bidirectional associations (`claim_to_ev_ids` and `ev_to_claim_ids`, enriched from Cypher `SUPPORTED_BY` projections `claim_evidence_links`). Compared to a naive `dict[claim_id, list[ev]]` grouping alone (Alternative A), indexing by `evidence_id`:
1. Retains 1-to-many Evidence per Claim **and** M:N shared Evidence across multiple Claims without repeating Evidence nodes or double-counting character budgets;
2. Never deduplicates distinct records by text equality (`EVID-T07`);
3. Explicitly detects and quarantines conflicting evidence identities (`id` collision with mismatched text/source, `EVID-T12`);
4. Enforces `max_claims`, `max_evidence`, and `max_total_chars` cleanly without leaving dangling claims (`0` claims with empty evidence) while surfacing `omitted_evidence_ids` and `truncation_reasons` in additive `context_metadata` without breaking existing API schemas.
