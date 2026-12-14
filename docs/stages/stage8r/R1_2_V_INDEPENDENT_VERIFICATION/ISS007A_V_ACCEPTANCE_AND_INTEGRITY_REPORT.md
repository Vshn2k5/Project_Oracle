# Project Oracle — R1.2-V Acceptance Criteria & Integrity Verification (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** `R1.2-V` | **Date:** `2026-12-10`  
> **Final Acceptance Classification:** **`VERIFIED — HARDENED`** *(for `ISS-007A` scoring, boundary validation, provenance integrity, API serialization, and UI label accuracy. Overall `ISS-007` remains constrained by representative corpus availability pending `ISS-003` ingestion.)*

---

## 1. Mandatory Acceptance Criteria Evaluation (`VFY-AC01` through `VFY-AC38`)

| ID | Requirement | Verification Evidence | Result | Remaining Limitation |
|---|---|---|---|---|
| `VFY-AC01` | Current R1.2 implementation independently verified | Pass 1 inspection + Pass 2 hardening in `D:\Project_new\Project` | **PASS** | Post-R1.3 tree verified honestly |
| `VFY-AC02` | Production scoring call path established | `ISS007A_V_CONTRACT_AND_INTEGRATION_REPORT.md` + Mermaid flow | **PASS** | None |
| `VFY-AC03` | Obsolete defective normalization not active in production path | `VFY-T08` AST walk (`0` calls to `_normalize_scores` in `src/`) | **PASS** | None |
| `VFY-AC04` | Independent reference calculations agree with production | `VFY-T01`..`T04` (`max_abs_diff = 0.0 < 1e-12`) | **PASS** | Uncalibrated blend |
| `VFY-AC05` | Singleton and homogeneous-score behavior remains correct | `VFY-T01`..`T03`, `VFY-T38`, `FUSE-T02`..`T05` | **PASS** | None |
| `VFY-AC06` | Numerical boundaries are handled appropriately | `VFY-T09`, `VFY-T11`, `VFY-T16`, `VFY-T17` | **PASS** | Float64 saturates `>=~1e16` |
| `VFY-AC07` | Invalid scores cannot become misleading maximum scores | `VFY-T10`, `VFY-T12`..`T15` (`100.0`, `NaN`, `inf`, `bool` rejected before clamp) | **PASS** | None |
| `VFY-AC08` | Non-finite score outputs are prevented | `VFY-T12`..`T13`, `VFY-T18` (`allow_inf_nan=False` on `RetrievedChunkDTO`) | **PASS** | None |
| `VFY-AC09` | Weight validation is consistent with documented contract | `VFY-T22`..`T24` (`sum == 1.0 ± 1e-6` in `ResultFusionEngine` & `Settings`) | **PASS** | Optimal weights uncalibrated |
| `VFY-AC10` | Duplicate contributions are controlled | `VFY-T25`, `VFY-T26`, `VFY-T39` (order-invariant max per channel) | **PASS** | None |
| `VFY-AC11` | Candidate identity & source provenance remain consistent | `VFY-T27`..`T31` (malformed `chunk_id` rejected; conflicting metadata quarantined) | **PASS** | Quarantine drops whole conflicting ID |
| `VFY-AC12` | Equivalent inputs produce deterministic results | `VFY-T33`..`T35` (`50/50` seeded random permutations identical) | **PASS** | Seeded sample vs exhaustive `15!` |
| `VFY-AC13` | Caller-owned input data remains protected | `VFY-T32` (deep-copy equality including nested `entity_ids`) | **PASS** | None |
| `VFY-AC14` | Raw threshold semantics remain correct | `VFY-T36`, `VFY-T37` (`nextafter` checks at `0.62`, `0.60`) | **PASS** | Thresholds await corpus calibration |
| `VFY-AC15` | Valid singleton retrieval remains functional | `VFY-T38`, `FUSE-T10`..`T12` | **PASS** | None |
| `VFY-AC16` | Missing-channel behavior remains consistent | `VFY-T40`..`T42` (zero contribution, no weight redistribution) | **PASS** | None |
| `VFY-AC17` | Existing retrieval warnings remain available | `VFY-T43` (retriever + fusion invalid counts + conflicts propagated) | **PASS** | None |
| `VFY-AC18` | Score metadata is accurately serialized | `VFY-T44` (`TestClient` strict `json.dumps(..., allow_nan=False)`) | **PASS** | None |
| `VFY-AC19` | Public API compatibility is maintained | `VFY-T45` + Stage 8 + R1.1 + R1.3 tests passing | **PASS** | None |
| `VFY-AC20` | Frontend score presentation does not falsely claim confidence | `VFY-T46` + `AskOraclePage.tsx:584` fix + `tsc` exit `0` | **PASS** | Runtime Playwright UI not executed |
| `VFY-AC21` | R1.1 evidence preservation remains functional | `VFY-T47` + `tests/test_iss006_multi_evidence.py` (`20/20`) | **PASS** | Live DB still single-evidence per claim |
| `VFY-AC22` | New verification scenarios have traceable results | `ISS007A_V_REGRESSION_AND_TEST_EFFECTIVENESS_REPORT.md` (`VFY-T01`..`T56`) | **PASS** | None |
| `VFY-AC23` | Tests use appropriate independent expectations | Pure-Python `_indep_vec` / `_indep_sat` / `_indep_fuse` | **PASS** | None |
| `VFY-AC24` | Tests demonstrate fault detection on defective behavior | `VFY-T48`..`T52` (`pytest.raises(AssertionError)` on isolated doubles) | **PASS** | Isolated doubles (not full repo mutation) |
| `VFY-AC25` | All applicable R1.2 regression tests pass | `49/49` (`tests/test_iss007a_scoring.py` + `tests/test_retrieval.py`) | **PASS** | None |
| `VFY-AC26` | All applicable R1.1 regression tests pass | `20/20` (`tests/test_iss006_multi_evidence.py`) | **PASS** | Live multi-evidence DB pending |
| `VFY-AC27` | Full safe regression results are documented | `414/414` offline, `5/5` live RO AuraDB, `tsc=0`, `13` withheld | **PASS** | None |
| `VFY-AC28` | Confirmed residual in-scope defects corrected or blocking | `VFY-F01`..`VFY-F06` fixed; `VFY-F07` isolated & mitigated via `rollback_r1_2_v.patch` | **PASS** | None |
| `VFY-AC29` | Performance impact is measured and explained | `ISS007A_V_BENCHMARK_RESULTS.json` (`8` workloads, `100` iters before vs after) | **PASS** | Excludes AuraDB WAN & embedder inference |
| `VFY-AC30` | Rollback capability verified to extent supported by baselines | `rollback_r1_2_v.patch` `8/8` byte-exact; historical `rollback_r1_2.patch` limitations recorded (`VFY-F07`) | **PASS** | Historical patch requires header/CRLF normalization |
| `VFY-AC31` | Existing developer work remains protected | Zero `git commit`/`push`/`stash`/`reset`; Stage 8 + R1.1 + R1.3 preserved | **PASS** | None |
| `VFY-AC32` | No unauthorized database mutation occurs | `test_neo4j_schema.py` (`2`) & `test_neo4j_repository.py` (`11`) withheld; AuraDB counts `32/48` intact | **PASS** | Write/schema suite withheld by constraint |
| `VFY-AC33` | No unauthorized dependency or architecture change occurs | Zero packages installed; `requirements.txt`, `pyproject.toml`, embedder, LLM untouched | **PASS** | None |
| `VFY-AC34` | Historical reports remain unchanged | Audit, R1.1, R1.2, and R1.3 blocker SHA-256 preserved | **PASS** | None |
| `VFY-AC35` | Known scientific limitations remain explicitly documented | Section 2 below (`ISS-003`, `ISS-005`, `ISS-002`, `ISS-023`) | **PASS** | Deferred outside R1.2-V scope |
| `VFY-AC36` | Required verification artifacts are valid and traceable | Programmatic validator (`json.loads` strict, `csv.reader`, path existence) | **PASS** | None |
| `VFY-AC37` | No out-of-scope issue is implemented | Zero edits to R1.3, R1.4 (`ISS-015`), ontology (`ISS-009`), agents, or `ORACLE-Dataset` | **PASS** | None |
| `VFY-AC38` | R1.3 readiness supported by evidence | R1.2-V verified intact; existing R1.3 passes `75/75` related & `414/414` offline | **PASS** | Empirical corpus calibration remains deferred |

---

## 2. Phase T Integrity & Security Verification

- **Repository & Alternate Workspaces:** `D:\Project_new\Project` verified (`main` @ `2cf8ebe187634cade2614a403815c6330c2f9ee6`); `Oracle-Team-Repo` and `D:\Project_new\ORACLE-Dataset` completely untouched.
- **Preserved Prior Deliverables:** `docs/audit/2026-12-06/`, `docs/stages/stage8r/R1_1_ISS006/`, `docs/stages/stage8r/R1_2_ISS007_SCORING/`, `docs/stages/stage8r/R1_3_ISS007_RELEVANCE/` preserved with zero alterations.
- **Operational Database Safety (`d6cee752`):** Executed strictly `read_session()` queries in `tests/integration/test_neo4j_connection.py` + `tests/integration/test_aura_retrieval_readonly.py` (`5/5` passed; `32` nodes, `48` relationships unchanged); `13` mutating/schema tests withheld.
- **Secret Hygiene & Dependency Invariance:** Zero credentials/URIs leaked into code, tests, logs, or reports; `requirements.txt`, `pyproject.toml`, `all-MiniLM-L6-v2` (CPU, 384-dim), and remote Qwen/Colab configuration unchanged.

---

## 3. Deferred Scientific & Operational Limitations *(Not Claimed Resolved)*

1. **Empirical retrieval-quality calibration & optimal channel weighting:** Heuristic transforms and fixed `(0.5, 0.2, 0.3)` weights await labeled ground-truth Kochi/Ernakulam queries following corpus ingestion (`ISS-003`, `ISS-005`).
2. **Comparative fusion evaluation (RRF vs rational saturation vs learned rankers):** Deferred until multi-document corpus evaluation.
3. **Representative Kochi corpus performance, geographic/financial/policy applicability, semantic entailment, claim truth verification, and specialist-agent quality:** Outside `ISS-007A` scoring verification (handled separately in R1.3 `ISS-007B`, `ISS-002`, `ISS-023`, and Stage 9).
4. **End-to-end 3-second query SLA:** In-memory fusion takes `< 1.5 ms` (`W4_hundred_across_channels` = `1.3876 ms`), which does NOT establish full E2E latency across AuraDB WAN round-trips, CPU embeddings, and future LLM agent deliberation.
