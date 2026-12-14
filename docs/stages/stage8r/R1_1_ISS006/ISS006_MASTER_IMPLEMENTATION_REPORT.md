# Project Oracle — R1.1 Master Implementation Report: ISS-006 (Multi-Evidence Preservation)

> **Issue ID:** `ISS-006` | **Rectification Stage:** R1.1 | **Date:** `2026-12-09`  
> **Final Classification:** **PARTIALLY RESOLVED** *(Source-level correction, `20/20` offline multi-evidence regression tests, `265/265` Project offline regression suite, FastAPI serialization compatibility, frontend `tsc` compatibility, and `7/7` live read-only AuraDB backward-compatibility tests ALL PASSED. Live multi-evidence graph validation remains **PENDING** solely because operational AuraDB `d6cee752` contains `6` single-evidence claims (`max_evidence_per_claim = 1`) and writes are prohibited in R1.1.)*

---

## 1. Executive Summary & Historical Finding

The December 6, 2026 audit (`ISS-006`) identified that `ContextBuilder.build_context()` silently discarded all secondary `Evidence` records linked to any `Claim`, losing cross-document corroboration and contradicting sources before reaching `RetrievedContext` or `/api/v1/retrieval/search`.

During R1.1:
1. We reproduced the defect deterministically against a synthetic fixture (`C001` with `E001`/`D001`, `E002`/`D002`, `E003`/`D003`), observing `1 / 3` retained (`E001`) and `2 / 3` dropped (`E002`, `E003` — `66.7%` loss).
2. We confirmed that `src/api/routes/retrieval.py` and `frontend/src/pages/AskOraclePage.tsx` already iterate all `evidence` items without discarding per claim — isolating the true root cause to `src/retrieval/context_builder.py` (with an additive metadata propagation gap in `pipeline.py` and `schemas.py`).
3. We implemented **Canonical Evidence Identity Indexing + Read-Only Cypher `SUPPORTED_BY` Edge Projection** (`Alternative B`), preserving 1..N evidence per claim, M:N shared evidence, contradictory passages (`supports=True` and `supports=False`), deterministic ordering, exact duplicate deduplication, identity-conflict quarantine, and bounded budget omission reporting (`context_metadata`).

---

## 2. Modified Files, Functions & Architectural Compatibility

| Component | Symbol(s) Modified | Change Summary |
|---|---|---|
| `src/retrieval/context_builder.py` | `_evidence_content_signature`, `_extract_claim_refs`, `_empty_limits`, `_empty_result`, `ContextBuilder.build_context` | Added `claim_evidence_links` Cypher projection; indexed clean evidence by `evidence_id`; detected duplicate vs conflicting identities; sorted per-claim eligible evidence deterministically; tracked `evidence_ids`, `claim_ids`, `omitted_evidence_ids`, and `context_metadata` under budget bounds |
| `src/models/retrieval.py` | `RetrievedContext` | Added optional backward-compatible `context_metadata: dict[str, Any]` |
| `src/retrieval/pipeline.py` | `RetrievalPipeline.retrieve` | Forwarded `graph_context["warnings"]` and `context_metadata` into `RetrievedContext` |
| `src/api/schemas.py` | `SearchResponse` | Added optional backward-compatible `context_metadata: dict[str, Any]` |
| `src/api/routes/retrieval.py` | `search_knowledge_graph` | Passed `ctx.context_metadata` to `SearchResponse` |
| `tests/test_iss006_multi_evidence.py` | `TestISS006MultiEvidenceScenarios` (`20` methods) | Added full `EVID-T01`–`EVID-T20` verification suite |

**Public Contract Compatibility:** Zero breaking changes. All pre-existing scalar keys (`ev["claim_id"]`, `ev["id"]`, `ev["text"]`, `ev["evidence_span"]`, `claim["id"]`, `claim["statement"]`) and `/api/v1/retrieval/search` schemas remain intact; frontend `npx tsc -b --noEmit` passes with exit code `0`.

---

## 3. Verification, Integration & Performance Highlights

- **Targeted Regression (`EVID-T01`..`T20`):** **`20 / 20` passed in `3.08 s`** (retaining `3/3` in `EVID-T03`, preserving identical quotes across `DOC-A`/`DOC-B` in `EVID-T07`, preserving shared M:N evidence in `EVID-T09`, keeping `supports=True`/`False` in `EVID-T11`, quarantining conflicting identity in `EVID-T12`, invariant ordering across all 6 permutations in `EVID-T14`, budget boundary/truncation metadata in `EVID-T16`/`T17`, FastAPI serialization in `EVID-T18`).
- **Full Regression & Cross-Repo Parity:**
  - `Project` offline suite: **`265 passed, 18 deselected in 118.05 s`**
  - `Project` live read-only AuraDB `d6cee752`: **`7 passed in 64.12 s`** (`11` mutating repository tests withheld)
  - `ORACLE-Dataset` suite: **`3 passed in 33.52 s`**
  - Frontend `npx tsc -b --noEmit`: **`0` errors**
- **Micro-Benchmark Comparison (`50` iterations each, in-memory):**
  - `W1` (`1c x 1ev`): median `0.0867 ms` -> `0.1215 ms` (`1` -> `1` retained)
  - `W2` (`1c x 10ev`): median `0.0907 ms` -> `0.1536 ms` (`1` -> **`10`** retained, `+3,117` JSON chars)
  - `W3` (`1c x 100ev`): median `0.1154 ms` -> `0.8710 ms` (`p95 1.2929 ms`, `1` -> **`100`** retained, `+28,645` JSON chars)
  - `W5` (`1c x 10ev x 5 duplicates`): median `0.1284 ms` -> `0.2299 ms` (`40` duplicates removed, `10/10` distinct retained)
  - `W6` (`3c x 5 shared ev`): median `0.1580 ms` -> `0.1975 ms` (`5/5` unique shared evidence preserved)
  - `W7` (`1c x 30ev, max_evidence=10`): median `0.0981 ms` -> `0.4070 ms` (`10` retained, `20` intentionally omitted & reported)

---

## 4. Remaining Limitations, Rollback & Final Classification

- **Remaining Limitations Relevant to ISS-006 / Future Agents:**
  1. **Live Graph Corpus Limitation:** AuraDB `d6cee752` has `max_evidence_per_claim = 1` across its `6` claims (`Floods.pdf`). True multi-evidence behavior against a live Neo4j AuraDB instance remains **pending** corpus expansion in a later authorized stage (`ISS-003`).
  2. **Out-of-Scope Issues Intentionally Left Untouched:** `ISS-007` (fusion single-hit `1.0` normalization), `ISS-009` (`ALLOCATES`/`FUNDS` ontology), `ISS-015` (DB startup stall), `ISS-023` (claim confidence calibration), and `src/agents/` / `src/verification/` remain untouched per strict R1.1 scope.
- **Rollback Procedure:** See `ISS006_CHANGE_LEDGER.md` (surgical per-file revert preserving Stage 8 working-tree work; never run `git reset --hard`).
- **Final Classification Matrix:**
  - Source-level correction: **VERIFIED**
  - Offline regression verification (`20/20` targeted + `265/265` suite): **VERIFIED**
  - API & Frontend TypeScript compatibility: **VERIFIED**
  - Live read-only compatibility (`7/7` AuraDB): **VERIFIED**
  - Live multi-evidence graph validation: **PENDING (blocked by read-only DB rule & 1-evidence/claim fixture corpus)**
  - **Overall ISS-006 Verdict:** **`PARTIALLY RESOLVED`** (complete for offline/API/read-only contracts; ready to proceed to **R1.2 — ISS-007 Retrieval Scoring & Normalization**).
