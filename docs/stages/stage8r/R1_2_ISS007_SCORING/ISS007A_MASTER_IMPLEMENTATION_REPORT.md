# Project Oracle — R1.2 Master Implementation Report: `ISS-007A` (Retrieval Scoring, Normalization and Fusion Correctness)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** R1.2 | **Date:** `2026-12-10`  
> **Classification:** **`CLOSED — VERIFIED`** *(for R1.2 source-level scoring, offline mathematical correctness, threshold compatibility, API compatibility, `308/308` offline regression suite, frontend `tsc`, and `5/5` live read-only AuraDB checks. Representative corpus retrieval quality remains **PENDING**; overall **`ISS-007`** remains **`PARTIALLY RESOLVED` / `OPEN`** until **R1.3 (`ISS-007B`)** contextual applicability is implemented. Ready for **R1.3**.)*

---

## 1. Executive Summary & Reconciliation

Following the December 10, 2026 R1.3 prerequisite gate (`ISS007B_PREREQUISITE_VERIFICATION.md` -> `FAIL`), this task implemented and validated **R1.2 (`ISS-007A`)**:

1. **Workspace Reconciliation:** Confirmed `D:\Project_new\Project` (`main` @ `2cf8ebe187634cade2614a403815c6330c2f9ee6`, Python `3.13.14`) had **zero** prior R1.2 deliverables (`docs/stages/stage8r/R1_2_ISS007_SCORING/` absent) and pre-correction `src/retrieval/fusion.py` (`SHA-256: 8d7e0566174e11291a4588d3857f04aef4508eff309929223e30a6344eddf1d0`). `Oracle-Team-Repo/src/retrieval/fusion.py` had the exact same pre-R1.2 SHA-256 and was left untouched. Earlier log references in the R1.3 prerequisite inspection were speculative file reads checking whether R1.2 files existed; they failed cleanly and triggered the prerequisite stop.
2. **Reproduction & Root Cause:** Confirmed `ResultFusionEngine._normalize_scores()` (`src/retrieval/fusion.py`) mapped singleton and equal-score candidate lists (`max == min > 0`) to `1.0`, inflated weak singletons (`0.01 -> 1.0`, `final_score = 0.5`), collapsed minimum heterogeneous candidates to `0.0`, suffered order-dependent within-channel duplicate overwrite (`[0.40, 0.90] -> 0.90` vs `[0.90, 0.40] -> 0.40`), and allowed `NaN` values to pass `raw_score < threshold` comparisons (`False` in IEEE 754) and reach fusion.
3. **Selected Mathematical Fix:** Replaced relative per-query min-max normalization with **channel-aware fixed-domain bounded monotonic transforms** (`vector`: bounded identity `clamp(raw, 0.0, 1.0)`; `keyword`/`graph`: rational saturation `raw / (1.0 + raw)`), added deterministic max-per-channel deduplication (immutable inputs), finite/domain validation (`ValueError` / `ConfigurationError` on invalid weights; zero-credit skipping + warning on invalid scores), deterministic permutation-invariant tie-breaking, and additive `scoring_metadata` versioning (`r1.2_bounded_channel_fusion_v1`).
4. **Verification Results:**
   - Targeted R1.2 suite + updated `test_retrieval.py`: **`49 / 49` passed in `3.99 s`** (`FUSE-T01`..`FUSE-T40`).
   - Full confirmed-safe Project offline suite: **`308 / 308` passed, `18` integration deselected in `83.26 s`** (includes `20/20` R1.1 `ISS-006` tests, `0` skipped, `0` failed).
   - Live confirmed read-only AuraDB `d6cee752`: **`5 / 5` passed in `37.74 s`** (`test_neo4j_connection.py` + `test_aura_retrieval_readonly.py`; `2` schema init tests + `11` mutating repo tests withheld).
   - Independent pure-Python math check: **`max_abs_diff = 0.0 < 1e-12`** across all verified cases.
   - Frontend TypeScript check (`tsc.cmd -b --noEmit`): **exit code `0`** (`0` errors).

---

## 2. Mandatory Before-and-After Summary (`ResultFusionEngine(0.5, 0.2, 0.3)`)

| Scenario | Raw Score(s) | Before Norm | After Norm | Before Fused | After Fused |
|---|---|---:|---:|---:|---:|
| Weak singleton `C1` (vector) | `v=0.01` | `1.0000` | `0.0100` | `0.5000` | `0.0050` |
| Strong singleton `C2` (vector) | `v=0.95` | `1.0000` | `0.9500` | `0.5000` | `0.4750` |
| Weak homogeneous `C3, C4` (vector) | `v=0.15, 0.15` | `1.0000` | `0.1500` | `0.5000` | `0.0750` |
| Strong homogeneous `C5, C6` (vector) | `v=0.90, 0.90` | `1.0000` | `0.9000` | `0.5000` | `0.4500` |
| Multi-channel `C1` (single) | `v=0.80, k=2.0, g=1.5` | `1.0, 1.0, 1.0` | `0.8000, 0.6667, 0.6000` | `1.0000` | `0.7133` |
| Within-channel duplicate (`[0.90, 0.40]`) | `v=[0.90, 0.40]` | `0.0000` (overwritten!) | `0.9000` (order-invariant max) | `0.0000` | `0.4500` |
| Live AuraDB Kochi distractor (`P10-C0017`) | `v=0.6350` | `1.0000` | `0.6350` | `0.5000` | `0.3175` |

---

## 3. Modified Files & Contracts

| File | Key Symbols Modified | Compatibility Impact |
|---|---|---|
| `src/retrieval/fusion.py` | `SCORING_CONTRACT_VERSION`, `ResultFusionEngine.__init__`, `_sanitize_score`, `_transform_score`, `describe_scoring_contract`, `_normalize_scores`, `fuse` | Preserves constructor & `fuse()` signatures; non-mutating inputs; deterministic tie-breaking |
| `src/retrieval/vector_retriever.py` | `VectorRetriever.retrieve` | Rejects `bool`/non-numeric/non-finite (`NaN`/`inf`) raw scores safely |
| `src/retrieval/keyword_retriever.py` | `KeywordRetriever.retrieve` | Rejects `bool`/non-numeric/non-finite/negative raw scores safely |
| `src/config/settings.py` | `Settings.__post_init__` | Validates finite weights `>= 0` and positive sum; defaults unchanged |
| `src/models/retrieval.py` | `RetrievedContext` | Additive `scoring_metadata: dict[str, Any]` (`score_calibration` unchanged) |
| `src/retrieval/pipeline.py` | `RetrievalPipeline.retrieve` | Populates `scoring_metadata` + invalid-score warning propagation |
| `src/api/schemas.py` | `SearchResponse` | Additive `scoring_metadata: dict[str, Any]` |
| `src/api/routes/retrieval.py` | `search_knowledge_graph` | Serializes `ctx.scoring_metadata` into `SearchResponse` |
| `tests/test_retrieval.py` | `TestFusionEngine` (2 obsolete assertions updated) | Mathematically verified expected values (`FUSE-T39`) |
| `tests/test_iss007a_scoring.py` | `TestISS007AScoringAndNormalization` (`43` pytest items covering `FUSE-T01`..`T40`) | Isolated synthetic fixtures + FastAPI + R1.1 checks |

---

## 4. Performance & Limitations

- **Micro-Benchmark Overhead (`ResultFusionEngine.fuse`, `10` warm-up + `100` iters):**
  - `W1` (`1` candidate): median `0.0174 ms` -> `0.0200 ms` (`+0.0026 ms`).
  - `W5` (`30` candidates across 3 channels): median `0.4312 ms` -> `0.4656 ms` (`+0.0344 ms`).
  - `W6` (`100` candidates across 3 channels): median `1.3959 ms` -> `1.5829 ms` (`+0.1870 ms`).
  - Note: Measured in-memory; does not claim full E2E `< 3s` SLA compliance without AuraDB WAN and CPU embedding latency.
- **Explicit Non-R1.2 Boundaries & Limitations Remaining:**
  1. `score_calibration` remains `"uncalibrated_heuristic_fusion"` — scores are heuristic ranking signals, **not** calibrated probabilities or factual confidence.
  2. Live AuraDB `d6cee752` still returned `DOC-47556119c8318226-P10-C0017` (`vector_score_raw = 0.6350`) with `retrieval_status = "success"` for the Kochi Perandoor budget query because contextual applicability / insufficient-evidence gating belongs strictly to **R1.3 (`ISS-007B`)**.
  3. Representative Kochi corpus retrieval evaluation (`ISS-003`) and live multi-evidence DB validation (`ISS-006`) remain **PENDING**.

---

## 5. Closure Verdicts

| Dimension | Verdict |
|---|---|
| R1.2 source-level correction | **`CLOSED — VERIFIED`** |
| R1.2 offline numerical verification | **`CLOSED — VERIFIED`** |
| R1.2 threshold compatibility | **`CLOSED — VERIFIED`** |
| R1.2 API compatibility | **`CLOSED — VERIFIED`** |
| R1.2 regression verification | **`CLOSED — VERIFIED`** |
| R1.2 live read-only compatibility | **`CLOSED — VERIFIED`** |
| Representative retrieval-quality validation | **`PENDING`** *(awaiting Kochi corpus ingestion `ISS-003`)* |
| Overall `ISS-007` closure | **`PARTIALLY RESOLVED`** *(`ISS-007A` closed; `ISS-007B` / R1.3 still open)* |
| Readiness for R1.3 (`ISS-007B`) | **`CLOSED — VERIFIED`** *(unblocked and ready to execute next)* |
