# Project Oracle — R1.2-V Final Targeted Hardening Report

**Date:** 2026-12-11  
**Stage:** `R1.2-V Final Targeted Hardening` (Residual Provenance Determinism & Metadata Validation)  
**Repository:** `D:\Project_new\Project`  
**Status Verdict:** **`VERIFIED — HARDENED`** *(R1.2-V is ready for final acceptance; R1.3-V progression is authorized under documented standalone-interface scope)*

---

## 1. Authoritative Finding Investigation & Reproduction vs Production Path

### `VFY-R01` — Order-Dependent Provenance Representation
- **Source Reference:** [`src/retrieval/fusion.py`](file:///d:/Project_new/Project/src/retrieval/fusion.py) (`_EXACT_PROVENANCE_FIELDS`, `_CANONICAL_METADATA_FIELDS`, `_check_and_merge_provenance`)
- **Reproduction Commands:**
  - *Function-level:* `ResultFusionEngine(0.5, 0.2, 0.3).fuse([record_a, record_b], [], [], top_k=5)` vs `[record_b, record_a]`
  - *Full production path:* `RetrievalPipeline(...).retrieve("Text Alpha", top_k=5)` with `"Text Alpha"` vs `" Text Alpha "` across `vector` and `keyword` channels
- **Pre-Hardening Observed Behavior:** Comparing `.strip()` values while storing the unstripped `first-seen` value allowed `A -> B` to retain `"Text Alpha"` / `"Doc Title"` whereas `B -> A` retained `" Text Alpha "` / `" Doc Title "` with `conflicts = 0`.
- **Expected & Corrected Behavior:**
  - **`text` (`_EXACT_PROVENANCE_FIELDS`):** Exact `str` comparison with zero stripping. Conflicting whitespace variants (`"Text Alpha"` vs `" Text Alpha "`) are quarantined deterministically (`conflicts=1`, `conflicting_chunk_ids=["C1"]`) in both orders; single candidates preserve exact text (`" Text Alpha "`) so `ContextBuilder._resolve_quote_span` offsets remain intact.
  - **Metadata (`_CANONICAL_METADATA_FIELDS`: `document_id`, `source_path`, `source_title`, `source_origin`, `review_status`):** Non-empty `str` values are canonicalized via `.strip()` into BOTH the comparison key and the stored `RetrievedChunk` field, yielding identical output across all candidate permutations while allowing sparse/missing fields (`None` / `""`) to merge safely. Malformed non-`str` values quarantine `chunk_id`.

### `VFY-R02` — Fractional Page-Number Coercion
- **Source Reference:** [`src/retrieval/fusion.py`](file:///d:/Project_new/Project/src/retrieval/fusion.py) (`_validate_page_number`)
- **Reproduction Command:** `ResultFusionEngine(0.5, 0.2, 0.3).fuse([{**record_a, "page_number": 1.9}], [], [], top_k=5)` and `RetrievalPipeline.retrieve()` with `vector` row `page_number=1.9`
- **Pre-Hardening Observed Behavior:** `int(1.9)` silently truncated to `page_number=1` (`retained=1`, `conflicts=0`).
- **Expected & Corrected Behavior:** Authoritative `DocumentChunk`, `ExtractedPage`, `RetrievedChunk`, and `RetrievedChunkDTO` specify `page_number: int` (1-based positive integers from `PDFReader` `page_index + 1`). `_validate_page_number` permits only `None` (sparse) or `int` (excluding `bool`) `>= 1`. Any `float` (`1.9`, `1.0`, `0.5`) is rejected/quarantined (`retained=0`, `conflicts=1`, `conflicting_chunk_ids=["C1"]`) in both `fuse()` and `RetrievalPipeline.retrieve()`.

### `VFY-R03` — Infinite Page-Number Unhandled Exception & Domain Validation
- **Source Reference:** [`src/retrieval/fusion.py`](file:///d:/Project_new/Project/src/retrieval/fusion.py) (`_validate_page_number`)
- **Reproduction Command:** `ResultFusionEngine(0.5, 0.2, 0.3).fuse([{**record_a, "page_number": float("inf")}], [], [], top_k=5)` and `RetrievalPipeline.retrieve()` with `page_number=float("inf")`
- **Pre-Hardening Observed Behavior:** Upstream Neo4j vector/keyword/graph retrievers pass `r["page_number"]` directly without validation; `fuse()` and `RetrievalPipeline.retrieve()` crashed with unhandled `OverflowError: cannot convert float infinity to integer`. (`"3"` also silently coerced to `3` while `nan` and `bool` triggered `ValueError` / explicit branch quarantine.)
- **Expected & Corrected Behavior:** `_validate_page_number` validates type/domain strictly before conversion (`None` or positive non-bool `int >= 1` only). `float("inf")`, `float("-inf")`, `float("nan")`, `bool`, non-positive `int` (`0`, `-1`), numeric/text `str` (`"3"`, `"1.9"`), and containers are cleanly quarantined (`conflicts=1`, zero unhandled exceptions, zero fabricated pages) in both `fuse()` and `RetrievalPipeline.retrieve()`.

---

## 2. Cross-Stage Integrity Verification (Section 7)

- **Finding Investigated:** Pre-hardening execution of `RetrievalPipeline.retrieve()` showed that when chunk `C-CONF` was quarantined by `ResultFusionEngine`, secondary `ContextBuilder` expansion rows referencing `C-CONF` (`EV-Q`, `CLM-Q`, `ENT-Q`) still passed into `ctx.evidence`, `ctx.claims`, and R1.3 `evidence_coverage.applicable_evidence_ids = ["EV-Q"]`.
- **Minimal Targeted Fix in [`src/retrieval/pipeline.py`](file:///d:/Project_new/Project/src/retrieval/pipeline.py):** When `conflict_ids` is non-empty, `RetrievalPipeline` populates `ctx_meta["quarantined_chunk_ids"] = list(conflict_ids)` and strips secondary `evidence`, orphaned `claims`, `entities`, and `relationships` tied to any quarantined `chunk_id` before invoking `assess_evidence_coverage()`. `ctx.evidence`, `ctx.claims`, and `cov["applicable_evidence_ids"]` become `[]`.
- **Cross-Stage Observation Recorded for R1.3-V:** [`src/retrieval/applicability.py`](file:///d:/Project_new/Project/src/retrieval/applicability.py) was intentionally **not** modified here per Section 7 restrictions. Its standalone `assess_evidence_coverage()` honors `context_metadata["conflicting_evidence_ids"]`, not `quarantined_chunk_ids` when called directly outside `RetrievalPipeline` — recorded explicitly for standalone-caller awareness.

---

## 3. Performance, Regression & Rollback Summary

- **Benchmarks (`10` warmup + `200` measured iterations, [`R12V_RESIDUAL_BEFORE_AFTER_EVIDENCE.json`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/FINAL_HARDENING/R12V_RESIDUAL_BEFORE_AFTER_EVIDENCE.json)):** Median `fuse()` overhead changed by `+0.0075 ms` (singleton) to `-0.0272 ms` (bad-page quarantine) and `+0.6629 ms` on a `100`-candidate multi-channel pool (`1.5059 ms -> 2.1688 ms`).
- **Verification Suites:** `44/44` new regression tests pass ([`tests/test_iss007a_v_final_hardening.py`](file:///d:/Project_new/Project/tests/test_iss007a_v_final_hardening.py)); `261/261` combined retrieval tests pass; `490/490` offline tests pass (`18` integration tests deselected out of `508` discovered; `13` schema/repository tests withheld); `tsc.cmd -b --noEmit` exits `0`.
- **Rollback:** [`rollback_r1_2_v_final_hardening.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/FINAL_HARDENING/rollback_r1_2_v_final_hardening.patch) verified under `git apply --check=0` and byte-exact restoration in an isolated temporary clone ([`R12V_FINAL_ROLLBACK_VERIFICATION.md`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/FINAL_HARDENING/R12V_FINAL_ROLLBACK_VERIFICATION.md)).

---

## 4. Final Acceptance & Progression Statement

- **R1.2-V Final Acceptance:** **READY FOR FINAL ACCEPTANCE (`VERIFIED — HARDENED`)**. All three residual findings (`VFY-R01`, `VFY-R02`, `VFY-R03`) are reproduced, corrected across both `ResultFusionEngine.fuse()` and full `RetrievalPipeline.retrieve()` / API paths, regression-tested, and rollback-verified without altering prior R1.1, R1.2, R1.2-V, or R1.3 artifacts.
- **R1.3-V Progression:** **YES — R1.3-V may proceed.** Do not automatically execute R1.3-V from this session.
