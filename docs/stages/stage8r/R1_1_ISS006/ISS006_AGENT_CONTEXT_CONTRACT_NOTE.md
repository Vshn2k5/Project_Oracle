# ISS-006 — Agent Context Contract Note

> **Status:** Read-only assessment of corrected retrieval context (`RetrievedContext` & `SearchResponse`) for future Stage 9 agent development.  
> **Important:** Future specialist agents, debate, mediator, and symbolic verification are **NOT implemented** yet; this document specifies the verified retrieval boundary only.

---

## 1. Corrected Retrieval Context Contract

### 1.1 Dataclass (`src/models/retrieval.py` -> `RetrievedContext`)
- `query: str`
- `chunks: tuple[RetrievedChunk, ...]` — Fused chunks retaining raw & normalized scores + `retrieval_sources`.
- `entities: tuple[dict[str, Any], ...]` — Ranked entities prioritized by query match & chunk rank.
- `relationships: tuple[dict[str, Any], ...]` — Domain relationships between retained entities.
- `claims: tuple[dict[str, Any], ...]` — Ordered claims (`id`, `statement`, `subject_entity_id`, `source_chunk_id`, `confidence`, source provenance, plus **multi-evidence fields**: `evidence_ids: list[str]`, `evidence_count: int`, `omitted_evidence_count: int`).
- `evidence: tuple[dict[str, Any], ...]` — Unique canonical evidence records (`id`, `text`, `chunk_id`, `supports`, provenance `document_id`, `page_number`, `source_path`, `source_title`, `evidence_span`, scalar backward-compatible `claim_id`, plus **`claim_ids: list[str]`**).
- `sources: tuple[dict[str, Any], ...]`
- `retrieval_status: str` (`success`, `insufficient_evidence`, `no_relevant_context`, `database_unavailable`, `retrieval_component_unavailable`)
- `matched_entities`, `ambiguous_entities`, `score_calibration` (`"uncalibrated_heuristic_fusion"`), `component_latencies_ms`, `warnings`, `limitations`, `component_statuses`
- **`context_metadata: dict[str, Any]` (NEW additive):** `input_evidence_count`, `distinct_evidence_count`, `retained_evidence_count`, `deduplicated_evidence_count`, `omitted_evidence_count`, `omitted_evidence_ids`, `conflicting_evidence_ids`, `malformed_evidence_count`, `claims_omitted_count`, `evidence_truncated`, `truncation_reasons`, `limits`.

### 1.2 Association & Provenance Guarantees
- **One-to-many Claim -> Evidence:** `claim["evidence_ids"]` preserves an ordered list of every eligible retained `evidence_id` (spanning multiple documents, multiple chunks, corroborating `supports=True`, and conflicting `supports=False` passages).
- **Many-to-many / Shared Evidence -> Claims:** `ev["claim_ids"]` lists all retained claims supported or refuted by that Evidence without repeating the Evidence record in `context.evidence`.
- **No Dangling Claims or Fabricated Fields:** Every claim in `context.claims` resolves all IDs in `claim["evidence_ids"]` inside `context.evidence`. Missing source fields (`page_number`, `document_id`) remain omitted/`None` rather than synthesized.
- **Configured Limits:** Enforced via `Settings`: `context_max_entities=25`, `context_max_relationships=25`, `context_max_claims=15`, `context_max_evidence=15`, `context_max_chars=12000`. Omissions set `evidence_truncated=True` and list exact omitted IDs + reasons (`max_claims`, `max_evidence`, `max_total_chars`).

---

## 2. Sanitized Real Output Example (Synthetic Controlled Fixture via `POST /api/v1/retrieval/search`)

```json
{
  "request_id": "req-08b4cae0ece7",
  "query": "perandoor canal budget",
  "retrieval_status": "success",
  "claims": [
    {
      "id": "C001",
      "statement": "Perandoor Canal widening budget status is documented across official records.",
      "subject_entity_id": "ENT-CANAL",
      "source_chunk_id": "CHK-D001-P05",
      "document_id": "D001",
      "page_number": 5,
      "evidence_ids": ["E001", "E002", "E003"],
      "evidence_count": 3,
      "omitted_evidence_count": 0
    }
  ],
  "evidence": [
    {
      "id": "E001",
      "claim_id": "C001",
      "claim_ids": ["C001"],
      "chunk_id": "CHK-D001-P05",
      "text": "Perandoor Canal widening received approved budget of INR 12 crore in FY 2024-25.",
      "supports": true,
      "document_id": "D001",
      "page_number": 5,
      "source_title": "Synthetic Doc D001",
      "evidence_span": [16, 96]
    },
    {
      "id": "E002",
      "claim_id": "C001",
      "claim_ids": ["C001"],
      "chunk_id": "CHK-D002-P12",
      "text": "State review confirms Perandoor Canal widening received approved budget of INR 12 crore.",
      "supports": true,
      "document_id": "D002",
      "page_number": 12,
      "source_title": "Synthetic Doc D002",
      "evidence_span": [16, 104]
    },
    {
      "id": "E003",
      "claim_id": "C001",
      "claim_ids": ["C001"],
      "chunk_id": "CHK-D003-P03",
      "text": "Audit note states Perandoor Canal widening funds remain pending approval and revised to INR 9 crore.",
      "supports": false,
      "document_id": "D003",
      "page_number": 3,
      "source_title": "Synthetic Doc D003",
      "evidence_span": [16, 116]
    }
  ],
  "context_metadata": {
    "input_evidence_count": 3,
    "distinct_evidence_count": 3,
    "retained_evidence_count": 3,
    "deduplicated_evidence_count": 0,
    "omitted_evidence_count": 0,
    "omitted_evidence_ids": [],
    "conflicting_evidence_ids": [],
    "malformed_evidence_count": 0,
    "claims_omitted_count": 0,
    "evidence_truncated": false,
    "truncation_reasons": []
  }
}
```

---

## 3. Future Python Agent Integration Example *(Integration Pattern Only — Not Implemented)*

```python
# ILLUSTRATIVE CONSUMPTION EXAMPLE FOR FUTURE STAGE 9 AGENTS (NOT AN IMPLEMENTED AGENT)
def inspect_claim_evidence_bundle(context: "RetrievedContext") -> list[dict]:
    ev_by_id = {ev["id"]: ev for ev in context.evidence}
    bundled = []
    for claim in context.claims:
        associated_evidence = [
            ev_by_id[eid]
            for eid in claim.get("evidence_ids", ())
            if eid in ev_by_id
        ]
        bundled.append({
            "claim_id": claim["id"],
            "statement": claim["statement"],
            "supporting_sources": [e for e in associated_evidence if e.get("supports") is True],
            "refuting_sources": [e for e in associated_evidence if e.get("supports") is False],
            "omitted_under_budget": claim.get("omitted_evidence_count", 0),
        })
    return bundled
```

---

## 4. Readiness & Remaining Dependencies for Future Agent Tiers

- **Evidence Representation Readiness Across Future Components:** The multi-evidence contract is **structurally ready** for the Risk Analysis, Infrastructure Planning, Budget Prioritization, Policy & Compliance, Mitigation & Preparedness, Multi-Agent Debate, Decision Mediator, and Online Symbolic Verification consumers because contradictory (`supports=False`) and cross-document (`D001`/`D002`/`D003`) sources now survive end-to-end.
- **Explicit Remaining Blockers Outside ISS-006 Scope:**
  1. **`ISS-007` (R1.2):** Single-hit fusion score inflation (`1.0`) and location/budget applicability filtering remain unresolved.
  2. **`ISS-009`:** Ontology/repository `ALLOCATES` vs `FUNDS` and `Organization` omissions remain untouched.
  3. **Live Multi-Evidence Corpus (`ISS-003`):** AuraDB `d6cee752` still contains only `6` single-evidence claims from `Floods.pdf`.
  4. **Agent & Verifier Execution (`ISS-001`, `ISS-002`):** `src/agents/` and `src/verification/` remain unimplemented until Stage 9.
