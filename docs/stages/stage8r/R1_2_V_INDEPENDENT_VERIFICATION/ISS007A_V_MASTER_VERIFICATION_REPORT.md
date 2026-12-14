# Project Oracle — R1.2-V Independent Verification & Hardening Master Report (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** `R1.2-V` *(Independent Technical Verification & Targeted Production Hardening)* | **Date:** `2026-12-10`  
> **Active Repository:** `D:\Project_new\Project` (`main` @ `2cf8ebe187634cade2614a403815c6330c2f9ee6`, Python `3.13.14`)  
> **Scoring Contract:** `r1.2_bounded_channel_fusion_v1` *(score_calibration = `uncalibrated_heuristic_fusion`)*  
> **Final Classification:** **`VERIFIED — HARDENED`**

---

## 1. Executive Verdict

Independent two-pass technical verification of Project Oracle's **R1.2 (`ISS-007A`)** retrieval scoring implementation confirmed that **the core R1.2 bounded monotonic transforms and fixed-weight fusion equations were mathematically sound**, **legacy relative min-max normalization was absent from all production paths**, and **all 7 independent reference calculations matched to `max_abs_diff = 0.0 < 1e-12`**.

However, adversarial inspection during **Pass 1 (read-only)** reproduced **six in-scope production/contract defects** (`VFY-F01` through `VFY-F06`) and **one historical rollback artifact defect** (`VFY-F07`):

1. **`VFY-F01` (High — Fixed in `src/retrieval/fusion.py`):** Candidate metadata conflicts on identical `chunk_id` were silently masked or combined into order-dependent / hybrid composite provenance (`G3` equal-score conflict was arrival-order-dependent; `G4` unequal-score conflict mixed `source_title` from record A with `text`/`document_id` from record B; `G5` cross-channel collision merged incompatible documents as corroborating evidence).
2. **`VFY-F02` (Medium — Fixed in `src/retrieval/fusion.py`):** Whitespace-only (`"   "`) and non-string (`123`, `True`, `["C1"]`) `chunk_id` values were accepted and string-coerced into synthetic identifiers with `last_invalid_score_count == 0`.
3. **`VFY-F03` (High — Fixed in `src/retrieval/vector_retriever.py`, `keyword_retriever.py`, `graph_retriever.py`, `pipeline.py`):** `VectorRetriever.retrieve()` lacked upper-bound `[0, 1 + 1e-6]` validation (accepting `raw_score = 100.0` before fusion), and invalid scores rejected by retrievers did not propagate into `RetrievalPipeline` `scoring_metadata["invalid_scores_filtered"]` or `warnings`.
4. **`VFY-F04` (Medium — Fixed in `src/retrieval/fusion.py`, `src/config/settings.py`):** Arbitrary positive weight sums (e.g., `(0.8, 0.8, 0.8) -> final_score = 2.254545`) were accepted despite the documented `[0.0, 1.0]` fused range.
5. **`VFY-F05` (Medium — Fixed in `src/api/schemas.py`):** `RetrievedChunkDTO` accepted `NaN`/`±inf` floats and serialized them silently as JSON `null`.
6. **`VFY-F06` (Medium — Fixed in `frontend/src/pages/AskOraclePage.tsx:584`):** Empty-result banner rendered `"No chunks cleared the calibrated relevance thresholds."` contrary to `score_calibration = "uncalibrated_heuristic_fusion"`.
7. **`VFY-F07` (Medium — Preserved Historical Artifact in `docs/stages/stage8r/R1_2_ISS007_SCORING/rollback_r1_2.patch`):** Historical `rollback_r1_2.patch` fails raw `git apply --check` (`rc=1`) due to non-standard `(post-R1.2)`/`(pre-R1.2)` suffix headers and CRLF diffs against LF sources, and has hunk drift on 4 files later modified by R1.3 (`ISS-007B`). Historical R1.2 artifacts were preserved untouched, and a new verified byte-exact **`rollback_r1_2_v.patch`** (`8/8` files exact SHA-256 restoration) was generated.

All six in-scope production/contract defects were surgically corrected during **Pass 2**, verified with **72 passing independent verification tests (`tests/test_iss007a_v_independent_verification.py` covering `VFY-T01`..`VFY-T56`)**, **`414/414` offline tests passing**, **`5/5` live read-only AuraDB `d6cee752` tests passing**, and **`0` frontend TypeScript errors**.

---

## 2. Repository Context Reconciliation (R1.2 -> R1.3 -> R1.2-V)

- The R1.2-V brief references R1.2's `308` offline test baseline. Between R1.2 and R1.2-V, **R1.3 (`ISS-007B`)** was implemented in the same workspace (`src/retrieval/applicability.py` + `34` tests in `tests/test_iss007b_relevance_applicability.py`), bringing the pre-R1.2-V offline baseline to **`342`** tests and modifying `src/models/retrieval.py`, `src/retrieval/pipeline.py`, `src/api/schemas.py`, and `src/api/routes/retrieval.py`.
- All R1.3 functionality and deliverables (`docs/stages/stage8r/R1_3_ISS007_RELEVANCE/`) were preserved completely intact (`75/75` combined Stage 8 / settings / models / R1.3 tests passing).
- Historical R1.1 (`20/20`), R1.2 (`49/49` targeted), Stage 8, and `docs/audit/2026-12-06/` artifacts remain unaltered.

---

## 3. Summary of Pass 2 Production Hardening

| Finding | Affected Files & Symbols | Root Cause | Hardening Change | Verification |
|---|---|---|---|---|
| `VFY-F01` | `src/retrieval/fusion.py` (`ResultFusionEngine.fuse`, `describe_scoring_contract`) | First-seen / cross-channel metadata merge had no conflict check | Enforce provenance consistency per `chunk_id`; quarantine conflicting candidates; record `last_metadata_conflict_count`, `last_metadata_conflict_chunk_ids`, and `scoring_metadata["conflicting_chunk_ids"]` | `VFY-T27`, `VFY-T28`, `VFY-T29`, `VFY-T43` |
| `VFY-F02` | `src/retrieval/fusion.py` (`ResultFusionEngine.fuse`) | Truthy `str(cid_raw)` accepted `"   "`, `123`, `True`, `[]`, `{}` | Require `isinstance(cid_raw, str) and cid_raw.strip()`; increment `last_invalid_score_count` | `VFY-T31` (8 parameterized cases) |
| `VFY-F03` | `vector_retriever.py`, `keyword_retriever.py`, `graph_retriever.py`, `pipeline.py` | Missing pre-fusion upper bound on vector scores & no retriever-to-pipeline invalid-score count | Validate `[-1e-6, 1 + 1e-6]` & clamp jitter in `VectorRetriever`; add `last_invalid_score_count` on all retrievers; propagate retriever + fusion counts & conflict warnings into `RetrievedContext.warnings` and `scoring_metadata` | `VFY-T10`, `VFY-T11`, `VFY-T43` |
| `VFY-F04` | `src/retrieval/fusion.py` (`__init__`), `src/config/settings.py` (`Settings.__post_init__`) | Checked only `sum > 0` | Enforce `math.isclose(weight_sum, 1.0, abs_tol=1e-6)` and clamp `final_score` in `[0.0, 1.0]` | `VFY-T24` |
| `VFY-F05` | `src/api/schemas.py` (`RetrievedChunkDTO`) | Default Pydantic float fields allow `NaN`/`inf` | Add `Field(..., allow_inf_nan=False)` to all 7 float score fields | `VFY-T18` |
| `VFY-F06` | `frontend/src/pages/AskOraclePage.tsx:584` | Empty-state copy said `"calibrated relevance thresholds"` | Updated label to `"configured relevance thresholds"` | `VFY-T46`, `tsc.cmd -b --noEmit` (`0` errors) |

---

## 4. Verification & Benchmark Highlights

- **Independent Verification Suite (`VFY-T01`..`VFY-T56`):** `72 / 72` passed (`tests/test_iss007a_v_independent_verification.py`).
- **R1.2 + Retrieval Regression:** `49 / 49` passed (`tests/test_iss007a_scoring.py`, `tests/test_retrieval.py`).
- **R1.1 Multi-Evidence Regression:** `20 / 20` passed (`tests/test_iss006_multi_evidence.py`).
- **Full Confirmed-Safe Offline Suite:** `414 / 414` passed, `18` integration deselected (`0` skipped, `0` failed, `118.97 s`).
- **Confirmed Live Read-Only AuraDB `d6cee752`:** `5 / 5` passed (`111.84 s`); `13` schema/mutating tests withheld (`test_neo4j_schema.py` [2], `test_neo4j_repository.py` [11]).
- **Frontend TypeScript Check:** `tsc.cmd -b --noEmit` exit `0`.
- **In-Memory Fusion Microbenchmark (`10` warm-up + `100` iters):** Overhead from provenance consistency checks stayed sub-millisecond (`+0.0131 ms` for singleton, `+0.0833 ms` for `100` candidates across `3` channels, `+0.0218 ms` for conflicting-metadata workload).

---

## 5. Readiness Decision

- **`ISS-007A` Independent Verification Status:** **`VERIFIED — HARDENED`**
- **Material Unresolved Blockers for R1.2:** None.
- **Note on Progression:** R1.3 (`ISS-007B`) is already present and passing (`75/75` related suite; `414/414` full offline) and remains preserved untouched; **overall `ISS-007` epistemic calibration and representative Kochi corpus evaluation (`ISS-003`, `ISS-005`) remain deferred until large-corpus ingestion**.
