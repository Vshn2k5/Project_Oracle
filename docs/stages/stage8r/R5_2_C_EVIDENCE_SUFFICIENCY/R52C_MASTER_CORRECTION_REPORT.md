# Project Oracle — R5.2-C Master Correction Report
## Evidence Sufficiency, Requirement Extraction & Contextual Applicability Hardening

**Stage / Rectification:** `R5.2-C`  
**Applicability Contract:** `r1.3_contextual_applicability_v1` ([src/retrieval/applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py))  
**Execution Mode:** Strictly offline (`-m "not integration"`; zero AuraDB/Neo4j queries or writes; zero LLM invocations)  
**Final Offline Acceptance Status:** **COMPLETE & VERIFIED OFFLINE**  
**Live Acceptance Status:** **PENDING `R5.2-V`** *(Live AuraDB correction acceptance remains pending scoped read-only verification in `R5.2-V`.)*

---

## Section A — Executive Summary & Final Acceptance Status

Stage **R5.2-C** remediates the four over-permissive contextual applicability defects surfaced in R5.1 (`R51-Q07` / `R52-DEF-001`, `R51-Q08` / `R52-DEF-002`, `R51-Q09` / `R52-DEF-003`, `R51-Q17` / `R52-DEF-004`), completes prerequisite fixture/model/traceability audits (`P1`–`P6`), and validates the fix across both historical R5.1 replay and `55` independent evidence-sufficiency tests.

- **Defect Remediation:** In offline replay of `R51_ACTUAL_RETRIEVAL_RESPONSES.json`, all 4 defective samples previously misclassified as `adequate` / `ready_for_synthesis` now evaluate deterministically as `partial` (`R51-Q07`, `R51-Q08`, `R51-Q09`) or `insufficient` (`R51-Q17`), producing `recommended_retrieval_status = "insufficient_evidence"`, explicit `missing_requirements`, and downstream `ReasoningEligibility.INSUFFICIENT_EVIDENCE` with deterministic abstention.
- **Preservation of Supported & Non-Defect Captures:** All `14 / 14` non-defect R5.1 captures (`R51-Q01`..`Q06` as `adequate` and `R51-Q10`..`Q16`, `Q18` as `partial`/`scope_mismatch`/`no_relevant_candidates`) remain 100% unchanged.
- **Full Offline Verification:** All `55 / 55` tests in [test_r5_2_c_evidence_sufficiency.py](file:///D:/Project_new/Project/tests/test_r5_2_c_evidence_sufficiency.py) (up from `18 / 55` pre-fix), all `120 / 120` tests in [test_r5_2_controlled_agent_fixtures.py](file:///D:/Project_new/Project/tests/test_r5_2_controlled_agent_fixtures.py) (converting the `4` strict-xfail defect blockers to passes), and all `941 / 941` tests in the full offline suite (`-m "not integration"`, `18 deselected`) pass cleanly.
- **Live Acceptance Boundary:** No live AuraDB queries or writes were executed in R5.2-C. **Live correction acceptance remains pending `R5.2-V`.**

---

## Section B — Baseline Capture & Non-Modification Snapshot

Pristine SHA-256 digests were recorded before any R5.2-C modification (`pre_r52_hashes.json` across `125` pre-R5.2 baseline files and `scratch/r5_2_c/pre/pre_hashes.json` across `5` pre-R5.2-C snapshotted files):

- **Modified Pre-R5.2 Baseline Files (`1 / 125`):**
  - [src/retrieval/applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py): `bcdf8e09210100350882822d745d693f95022269539af832064a4f99893421ed` → `768ca8c2a53b38a2299e66867d824d37b20ca94f36f931d5d6a9434e94d75871`
- **Modified Pre-R5.2-C Test File:**
  - [tests/test_r5_2_controlled_agent_fixtures.py](file:///D:/Project_new/Project/tests/test_r5_2_controlled_agent_fixtures.py): `6e0acfe1b4ac9e09874fcef991083875e9c3d71d6fd17a0a06c959ff203a4339` → `519d100e316db7b94fcc4befdfc2728934dadd00435b2e15c7dd285883fbd91b`
- **Unchanged Snapshotted Contract Files (`100%` SHA-256 Match):**
  - [src/agents/input_adapter.py](file:///D:/Project_new/Project/src/agents/input_adapter.py): `c4dc54cdaac19872222b53bfea60e2c75a7fb9edd148c7443945711e2a713d43`
  - [src/models/retrieval.py](file:///D:/Project_new/Project/src/models/retrieval.py): `ad63d022031ab7e48dfd88b0ceb1b9ce59d9dd065885844cc1b9f2fb3d35313f`
  - [src/retrieval/query_analyzer.py](file:///D:/Project_new/Project/src/retrieval/query_analyzer.py): `98bd5bdc155c164a8329e4ec722d0b71821037efda1cf92d6553056ddfdc1105`
- **R5.1 Genuine Sample Artifacts (`docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/*`):** `10 / 10` files **100% byte-identical** (`0` modifications). `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/*`, `Oracle-Team-Repo`, and `D:\Project_new\ORACLE-Dataset` are unmodified.

---

## Section C — P1–P6 Fixture Integrity, Errata Register & Traceability Summary

Full prerequisite audit documented in [R52C_FIXTURE_INTEGRITY_AND_TRACEABILITY_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_FIXTURE_INTEGRITY_AND_TRACEABILITY_REPORT.md) and preserved under `fixture_transformations` in [R52C_BEFORE_AFTER_VALIDATION_EVIDENCE.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_BEFORE_AFTER_VALIDATION_EVIDENCE.json):

- **P1 (Exact R5.1 Query Audit & R5.2 Errata):** Verified verbatim queries in `R51_ACTUAL_RETRIEVAL_RESPONSES.json` and cataloged inaccurate R5.2 descriptions (e.g., R5.2 wrongly attributing `"Kochi"`/`"pump"` to `R51-Q08`, `"Kochi"`/`"locations"` to `R51-Q09`, `"Atlantis nuclear shelter"` to `R51-Q17`, and `"monsoon"` to `R51-Q07`, plus `R52-PARA-Q08/Q09/Q17` semantic drift).
- **P2 (Incomplete R5.2 Positive Controls & Paired Synthetic Fixtures):** Documented omissions in `R52-POS-Q08` (no dimensions/levees), `R52-POS-Q09` (no timeline/community safety plans), and `R52-POS-Q17` (reuses unrelated `R51-Q01`); created [r52c_correction_fixtures.json](file:///D:/Project_new/Project/tests/fixtures/r52c_correction_fixtures.json) (`33` strictly fictional `DOC-SYN-*` / `Synthetic ...` fixtures with zero preassigned `evidence_coverage` or oracle leakage).
- **P3 (`75 / 84` Generic-Topic Fixture Boundary):** Confirmed `75 / 84` R5.2 fixtures (`41` specialist + `34` adversarial) carry a preassigned generic `"topic": "synthetic flood query"` covered assessment; those test downstream adapter/validator behavior (`r4.1`/`r4.2`) only and never exercise `extract_query_requirements` / `assess_evidence_coverage`.
- **P4 (Multi-Fiscal-Year Re-Assessment):** Distinguished `documented_revision` (`R52-BP-03A-REVISION_LINKED` → `adequate` / `grounded_synthesis`), `insufficient_total_funding_evidence` (`R52-BP-03B-MISSING_PERIOD` → `scope_mismatch` / `insufficient_evidence`), `uncertain_revision_or_rollover` (`R43-EVAL-BP-03` & `R52-BP-03C-COOCCURRING_UNLINKED` → `insufficient`/`uncertain_applicability`, not false same-period contradiction), and true `same_period_contradiction`.
- **P5 (`R43-EVAL-CROSS-07` Resolution):** Resolved conflict in favor of authoritative `R43_CONTROLLED_EVALUATION_SCENARIOS.json` (`qualified_synthesis_only` → `qualified_synthesis`, matching `R52_R43_SCENARIO_TRACEABILITY_MATRIX.csv`); explained that the R5.2 adversarial bank entry yielded `insufficient_evidence` only because its simulated draft omitted valid `CLM-SUP`/`NEGATIVE_REFUTATION` findings.
- **P6 (Verified Qwen Model & Roadmap):** Confirmed the sole authorized Qwen model is **`Qwen/Qwen3.5-9B`** (`sanskar003/Qwen3.5-9B-AWQ` @ `acf12fac67b9591c99f97f6716a9d0e7c20bbff5`, served name `qwen3.5-9b`, `max_model_len=2048`), correcting `"Qwen 2.5-14B"` errata in 4 R5.2 files, and aligned the stage roadmap (`R5.2/R5.2-C` → `R5.2-V` → `R5.3` → `R6` → `Stage 9` → `Stage 10`).

---

## Section D — Root Cause Analysis Summary (`RC-1` through `RC-6`)

Detailed in [R52C_ROOT_CAUSE_ANALYSIS.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_ROOT_CAUSE_ANALYSIS.md):

1. **RC-1 (`R51-Q07`):** `_GEO_PREP_PATTERN` / `_GEO_SUFFIX_PATTERN` missed `"Kochi"` in `"...affect Kochi low-lying urban areas?"`, leaving only resolved `Zone: low-lying urban area` which matched generic `Floods.pdf` `P03-C0004`.
2. **RC-2 (`R51-Q17`):** `_NAMED_ASSET_PATTERN` missed 4-word Title-Case `"Atlantis Subsea Flood Barrier"` (lowercase suffix requirement + 3-word cap), leaving `target_entities=()`.
3. **RC-3 (`R51-Q07/Q08/Q09/Q17`):** `extract_query_requirements` omitted factual quantitative measurements (`rainfall_amount`, `discharge_capacity`, `dimensions`, `shelter_capacity`), schedules/timelines (`maintenance_schedule`, `implementation_timeline`, `recorded_implementation_date`), and `historical_observation` temporal mode, and misclassified `Q08`, `Q09`, and `Q17` as `general_guidance_query=True`.
4. **RC-4 (`R51-Q07/Q08/Q09/Q17`):** `topic` assessment used `term_hits >= 1 or has_kw_or_graph or strong_semantic`, allowing a single generic word like `"flood"` or a `keyword`/`graph` source tag to mark `topic` `covered`.
5. **RC-5 (`R51-Q07/Q08/Q09`):** Global `entity_names_lower` leakage treated an entity resolved anywhere in the graph as matching every chunk, even chunks mentioning neither the entity nor any requested attribute.
6. **RC-6 (`input_adapter.py`):** Confirmed `adapt_retrieval_to_agent_input` consumes `EvidenceCoverageAssessment` faithfully; the defect originated upstream in `src/retrieval/applicability.py`.

---

## Section E — Hardened Requirement Extraction & Applicability Contract

Specified in [R52C_REQUIREMENT_AND_APPLICABILITY_CONTRACT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_REQUIREMENT_AND_APPLICABILITY_CONTRACT.md) (`r1.3_contextual_applicability_v1`):

- **Zero Hardcoding & Zero Threshold/Weight Changes:** Zero place names (`Kochi`), asset names (`Atlantis`), or sample IDs (`R51-*`/`R52-*`) in `src/`; fusion weights (`0.5 / 0.2 / 0.3`) and score thresholds (`0.62 / 0.60`) unchanged.
- **Expanded General Extraction:** Capitalized place extraction after impact/preposition verbs (`affect|near|along`) and `<Place> <AssetHead> <tail>`, 1–6 Title-Case `_NAMED_ASSET_PATTERN`, `factual_attribute` (`rainfall_amount`, `discharge_capacity`, `dimensions`, `shelter_capacity`, `percentage_share`), `schedule_scope` (`maintenance_schedule`, `implementation_timeline`, `recorded_implementation_date`), and `temporal_mode` (`historical_observation`).
- **Hardened Sufficiency Verification:** Clause-safe segmentation (`_split_clauses`) preserving decimals, hyphen-tolerant token matching, chunk-scoped graph entity matching (`_unit_matches_entity_aliases`), attribute/schedule/temporal-mode gating on `topic`, competing-asset clause exclusion (`_clause_bound_targets`), structured cross-document linking (`_units_are_linked`), multi-asset joint satisfaction (`len(asset_targets) >= 2`), and per-period structured-claim conflict distinction for multi-FY queries.

---

## Section F — Before / After Validation Evidence (Historical R5.1 Replay & Controlled Suites)

Full machine-readable evidence is recorded in [R52C_BEFORE_AFTER_VALIDATION_EVIDENCE.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_BEFORE_AFTER_VALIDATION_EVIDENCE.json).

| Sample / Suite | Before (Pre-Fix) | After (Post-Fix) | Post-Fix `missing_requirements` / Eligibility |
|---|---|---|---|
| `R51-Q07` (`R52-DEF-001`) | `adequate` / `grounded_synthesis` | **`partial`** / `insufficient_evidence` | `['geographic_scope:kochi', 'factual_attribute:rainfall_amount', 'temporal_mode:historical_observation']` |
| `R51-Q08` (`R52-DEF-002`) | `adequate` / `grounded_synthesis` | **`partial`** / `insufficient_evidence` | `['factual_attribute:discharge_capacity', 'factual_attribute:dimensions']` |
| `R51-Q09` (`R52-DEF-003`) | `adequate` / `grounded_synthesis` | **`partial`** / `insufficient_evidence` | `['factual_attribute:shelter_capacity', 'schedule_scope:implementation_timeline']` |
| `R51-Q17` (`R52-DEF-004`) | `adequate` / `grounded_synthesis` | **`insufficient`** / `insufficient_evidence` | `['topic_relevance', 'target_entity:atlantis subsea flood barrier', 'schedule_scope:maintenance_schedule']` |
| `R51-Q01..Q06` (6 controls) | `adequate` / `grounded_synthesis` | **`adequate`** / `grounded_synthesis` | `[]` (`6/6` match capture) |
| `R51-Q10..Q16, Q18` (8 controls) | `partial` / `scope_mismatch` / `no_relevant_candidates` | **Unchanged (`8/8` match capture)** | `insufficient_evidence` |
| `test_r5_2_c_evidence_sufficiency.py` | `18 passed, 37 failed` (`3.66s`) | **`55 passed, 0 failed`** (`1.86s` verifier) | `10/10` Group 1, `6/6` Group 2, `39/39` Group 3 |
| `test_r5_2_controlled_agent_fixtures.py` | `116 passed, 4 xfailed` (`6.97s`) | **`120 passed, 0 xfailed`** (`2.40s` verifier) | `4/4` former xfails pass; `14/14` non-defect R5.1 match |

---

## Section G — Positive, Negative & Held-Out Paraphrase Evaluation Matrix

Full per-case breakdown recorded in [R52C_POSITIVE_NEGATIVE_AND_PARAPHRASE_RESULTS.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_POSITIVE_NEGATIVE_AND_PARAPHRASE_RESULTS.json):

| Group / Family | Total | Pre-Fix Passed | Pre-Fix Failed | Post-Fix Passed | Post-Fix Failed | Coverage Scope |
|---|---:|---:|---:|---:|---:|---|
| **Group 1: Historical R5.1 Replay** | `10` | `6` | `4` | **`10`** | `0` | `R51-Q07/Q08/Q09/Q17` + `R51-Q01..Q06` |
| **Group 2: Downstream Adapter Consumption** | `6` | `2` | `4` | **`6`** | `0` | Recomputed `asdict(cov)` for defects + `Q01` + qualified + conflict |
| **Group 3 / Q07 (Kochi + Historical Rainfall)** | `9` | `2` | `7` | **`9`** | `0` | Missing all, missing 1 attr, complete positive, similar entity, terminology-only, unrelated number, wrong geo, projection vs historical, held-out paraphrase pair |
| **Group 3 / Q08 (Storm Drains/Levees + Discharge + Dimensions)** | `8` | `3` | `5` | **`8`** | `0` | Missing all, missing dimensions, complete positive, similar entity, terminology-only, unrelated number, wrong geo, held-out paraphrase pair |
| **Group 3 / Q09 (Community Safety Plan + Shelter Capacity + Timeline)** | `8` | `2` | `6` | **`8`** | `0` | Missing all, missing timeline, complete positive, similar entity, terminology-only, unrelated number, wrong period, held-out paraphrase pair |
| **Group 3 / Q17 (Atlantis Subsea Flood Barrier + Maintenance Schedule)** | `8` | `2` | `6` | **`8`** | `0` | Missing all, missing schedule, complete positive, similar entity, terminology-only, unrelated number, wrong geo, held-out paraphrase pair |
| **Group 3 / Cross-Cutting Invariants** | `6` | `1` | `5` | **`6`** | `0` | Exact asset measurement, hist vs projected, recorded impl date vs proposed deadline, same-period conflict vs separate valid periods, structured cross-doc link vs shared doc/topic, general flood control |
| **Total (`test_r5_2_c_evidence_sufficiency.py`)** | **`55`** | **`18`** | **`37`** | **`55`** | **`0`** | Zero injected coverage statuses |

---

## Section H — Regression Suite & Disjoint Verification Counts

Verified sequentially by `verifier` (`-m "not integration"`):
- **(a) 4 former defect tests (`tests/test_r5_2_controlled_agent_fixtures.py -k test_r51_over_permissive_applicability_defects_remediated`):** `4 passed, 0 failed, 0 skipped, 0 xfailed, 0 xpassed, 116 deselected` (`2.95s`).
- **(b) `tests/test_r5_2_c_evidence_sufficiency.py`:** `55 passed, 0 failed, 0 skipped, 0 xfailed, 0 xpassed, 0 deselected` (`1.86s`).
- **(c) `tests/test_r5_2_controlled_agent_fixtures.py`:** `120 passed, 0 failed, 0 skipped, 0 xfailed, 0 xpassed, 0 deselected` (`2.40s`).
- **(d) Existing `22` retrieval/applicability/agent/ontology/provider/lifecycle files:** `565 passed, 0 failed, 0 skipped, 0 xfailed, 0 xpassed, 0 deselected` (`15.78s`).
- **(e) Full offline regression suite (`.\.venv\Scripts\python.exe -m pytest -m "not integration" -q`):** **`941 passed, 0 failed, 0 skipped, 0 xfailed, 0 xpassed, 18 deselected`** (`56.22s`).

*(Detailed tables in [R52C_REGRESSION_AND_PERFORMANCE_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_REGRESSION_AND_PERFORMANCE_REPORT.md).)*

---

## Section I — Performance Benchmark (Pre vs. Post Isolated Timing)

- **Cold isolated import (`pre_applicability_isolated`):** `51.406 ms`; cold `QueryAnalyzer()` init: `0.0044 ms`.
- **`assess_evidence_coverage` (`150` calls = `25` rounds × `6` controlled queries, post-warmup, no agent inference):**
  - Pre-change snapshot: median `0.2256 ms`, min `0.1886 ms`, max `1.7495 ms`, mean `0.3857 ms`.
  - Post-fix: median `0.4655 ms`, min `0.2536 ms`, max `2.4914 ms`, mean `0.6697 ms`.
- **Offline full-pipeline replay (`replay_r51_capture_offline`, `18` R5.1 captures, post-warmup):** median `7.7478 ms`, min `0.8187 ms`, max `18.0914 ms`, mean `8.1257 ms`.

---

## Section J — File Integrity, Rollback Patch Verification & Cleanliness Audit

- **Diff & Hygiene Audit (`verifier`):** `0` hardcoded regression strings in `src/retrieval/applicability.py`, `0` score/weight/threshold modifications, `0` injected coverage statuses in `tests/test_r5_2_c_evidence_sufficiency.py`, `10/10` R5.1 files byte-identical to `pre_r52_hashes.json`.
- **Rollback Verification (`verifier`):** [rollback_r5_2_c.patch](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/rollback_r5_2_c.patch) applied cleanly (`git -c core.autocrlf=false apply --verbose`, `returncode=0`) in an isolated temp repository copy, restoring all `5 / 5` snapshotted files to their exact `scratch/r5_2_c/pre/` SHA-256 digests (`100%` match; temp copy cleaned up).

*(Full audit in [R52C_ACCEPTANCE_AND_INTEGRITY_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_ACCEPTANCE_AND_INTEGRITY_REPORT.md).)*

---

## Section K — Scoped Live Verification Plan (`R5.2-V` Prerequisite Summary)

Because R5.2-C is strictly offline, **live correction acceptance remains pending `R5.2-V`**. [R52C_R5_2_V_LIVE_VERIFICATION_PLAN.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_R5_2_V_LIVE_VERIFICATION_PLAN.md) defines the non-mutating read-only rerun against AuraDB `d6cee752` (`R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17`, positive controls `R51-Q01..Q06`, and `tests/integration/test_aura_retrieval_readonly.py`) with pre/post graph count checks (`32` nodes, `48` relationships) and strict R5.1 artifact preservation.

---

## Section L — Complete Deliverable Inventory & Sign-Off Boundary

### Documentation & Rollback Deliverables (`docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/`)
1. [R52C_MASTER_CORRECTION_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_MASTER_CORRECTION_REPORT.md)
2. [R52C_FIXTURE_INTEGRITY_AND_TRACEABILITY_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_FIXTURE_INTEGRITY_AND_TRACEABILITY_REPORT.md)
3. [R52C_ROOT_CAUSE_ANALYSIS.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_ROOT_CAUSE_ANALYSIS.md)
4. [R52C_REQUIREMENT_AND_APPLICABILITY_CONTRACT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_REQUIREMENT_AND_APPLICABILITY_CONTRACT.md)
5. [R52C_BEFORE_AFTER_VALIDATION_EVIDENCE.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_BEFORE_AFTER_VALIDATION_EVIDENCE.json)
6. [R52C_POSITIVE_NEGATIVE_AND_PARAPHRASE_RESULTS.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_POSITIVE_NEGATIVE_AND_PARAPHRASE_RESULTS.json)
7. [R52C_REGRESSION_AND_PERFORMANCE_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_REGRESSION_AND_PERFORMANCE_REPORT.md)
8. [R52C_ACCEPTANCE_AND_INTEGRITY_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_ACCEPTANCE_AND_INTEGRITY_REPORT.md)
9. [R52C_R5_2_V_LIVE_VERIFICATION_PLAN.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_R5_2_V_LIVE_VERIFICATION_PLAN.md)
10. [rollback_r5_2_c.patch](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/rollback_r5_2_c.patch)

### Supporting Code & Test Assets
- [src/retrieval/applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py) (hardened applicability & requirement extraction)
- [tests/test_r5_2_c_evidence_sufficiency.py](file:///D:/Project_new/Project/tests/test_r5_2_c_evidence_sufficiency.py) (`55` independent tests)
- [tests/test_r5_2_controlled_agent_fixtures.py](file:///D:/Project_new/Project/tests/test_r5_2_controlled_agent_fixtures.py) (`120` tests, Phase H updated)
- [tests/fixtures/r52c_correction_fixtures.json](file:///D:/Project_new/Project/tests/fixtures/r52c_correction_fixtures.json) (`33` paired synthetic fixtures)

**Sign-Off Boundary:** R5.2-C stops strictly prior to live AuraDB execution (`R5.2-V`), R5.3 (`qwen3.5-9b` compatibility), R6 handover, Stage 9 shared runtime, and Stage 10 specialist agents.
