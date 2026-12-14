# Project Oracle — R5.2-C Regression and Performance Report

**Stage:** `R5.2-C` — Evidence Sufficiency & Applicability Hardening  
**Contract:** `r1.3_contextual_applicability_v1` ([applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py))  
**Execution Mode:** Strictly offline (`-m "not integration"`; zero live Neo4j AuraDB queries/writes; zero live LLM invocations)  
**Live Acceptance Status:** **Offline remediation verified; live correction acceptance remains PENDING R5.2-V.**

---

## 1. Sequential Disjoint Regression Counts (`-m "not integration"`)

All post-fix verification commands were executed sequentially by the independent read-only verifier (`verifier`) using `.\.venv\Scripts\python.exe` (Python 3.13.14, pytest 9.1.1) and reported with disjoint outcome counts (`passed`, `failed`, `skipped`, `xfailed`, `xpassed`, `deselected`, elapsed seconds):

| Verification Scope | Command / Target | Passed | Failed | Skipped | XFailed | XPassed | Deselected | Elapsed |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **(a) 4 Former Defect Tests (Isolated)** | `pytest tests/test_r5_2_controlled_agent_fixtures.py -k test_r51_over_permissive_applicability_defects_remediated` | `4` | `0` | `0` | `0` | `0` | `116` | `2.95s` |
| **(b) New R5.2-C Evidence Sufficiency Suite** | `pytest tests/test_r5_2_c_evidence_sufficiency.py -m "not integration"` | `55` | `0` | `0` | `0` | `0` | `0` | `1.86s` |
| **(c) Full R5.2 Controlled Agent Suite (Phase H)** | `pytest tests/test_r5_2_controlled_agent_fixtures.py -m "not integration"` | `120` | `0` | `0` | `0` | `0` | `0` | `2.40s` |
| **(d) Existing Retrieval, Applicability, Agent, Ontology, Provider & Lifecycle Suites** | `22` existing unit/contract test files (`-m "not integration"`) | `565` | `0` | `0` | `0` | `0` | `0` | `15.78s` |
| **(e) Full Offline Regression Suite** | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **`941`** | **`0`** | **`0`** | **`0`** | **`0`** | **`18`** | **`56.22s`** |

### Baseline Comparison (R5.2 Pre-Fix vs. R5.2-C Post-Fix)

- **R5.2 Baseline (`-m "not integration"`):** `882 passed, 4 xfailed, 18 deselected` (`96.51s`), where the `4 xfailed` items were `R52-DEF-001`..`R52-DEF-004` (`R51-Q07`, `Q08`, `Q09`, `Q17`).
- **R5.2-C Pre-Fix `test_r5_2_c_evidence_sufficiency.py` Baseline:** `18 passed, 37 failed (55 total)` in `3.66s` (captured by `tests` prior to production edits).
- **R5.2-C Post-Fix Full Offline Suite:** **`941 passed, 0 failed, 0 skipped, 0 xfailed, 0 xpassed, 18 deselected`** in `56.22s` (`882 + 55 new R5.2-C tests + 4 remediated strict-xfail defects = 941`).
- **Deselected Integration Tests (`18`):** `5` read-only AuraDB/Neo4j connectivity & retrieval checks (`tests/integration/test_aura_retrieval_readonly.py` + `tests/integration/test_neo4j_connection.py`) and `13` mutating Neo4j repository/schema tests (`tests/integration/test_neo4j_repository.py` + `tests/integration/test_neo4j_schema.py`), preserved untouched.

---

## 2. Independent Performance Benchmark (Pre vs. Post)

Benchmarks were measured by `verifier` on comparable controlled inputs using an isolated import of the pre-change snapshot (`scratch\r5_2_c\pre\src\retrieval\applicability.py`) versus the hardened `src/retrieval/applicability.py`, strictly excluding agent inference and live DB/LLM calls.

### 2.1 Cold Initialization (Separated from Steady-State Latency)

| Measurement | Elapsed (ms) |
|---|---:|
| Cold isolated import (`pre_applicability_isolated`) | `51.406 ms` |
| Cold `QueryAnalyzer()` instantiation | `0.0044 ms` |

### 2.2 Steady-State `assess_evidence_coverage` Micro-Benchmark (`150` Calls = `25` Rounds × `6` Controlled Queries, Post-Warmup)

| Version | Median (ms) | Min (ms) | Max (ms) | Mean (ms) |
|---|---:|---:|---:|---:|
| **Pre-Change Snapshot (`scratch\r5_2_c\pre\`)** | `0.2256 ms` | `0.1886 ms` | `1.7495 ms` | `0.3857 ms` |
| **Post-Fix (`src/retrieval/applicability.py`)** | `0.4655 ms` | `0.2536 ms` | `2.4914 ms` | `0.6697 ms` |
| **Absolute Delta (Post − Pre)** | `+0.2399 ms` | `+0.0650 ms` | `+0.7419 ms` | `+0.2840 ms` |

### 2.3 Offline Full-Pipeline Replay Latency (Separated from Micro-Benchmark)

- **Workload:** `replay_r51_capture_offline` across all `18` genuine `R5.1` captures (post-warmup, including `QueryAnalyzer`, `extract_query_requirements`, `assess_evidence_coverage`, and `adapt_retrieval_to_agent_input`):
  - **Median:** `7.7478 ms`
  - **Min:** `0.8187 ms`
  - **Max:** `18.0914 ms`
  - **Mean:** `8.1257 ms`

**Performance Assessment:** The hardened requirement extraction, clause-safe attribute/schedule checking, and chunk-scoped graph binding add `< 0.25 ms` at the median (`0.4655 ms` total per `assess_evidence_coverage` call) and remain sub-millisecond in steady state—negligible relative to offline full-pipeline processing (`7.75 ms` median) and orders of magnitude below live GraphRAG/LLM latency.

---

## 3. Standalone Synthetic Fixture Audit Note (`r52c_correction_fixtures.json`)

In addition to the `55` passing tests in [test_r5_2_c_evidence_sufficiency.py](file:///D:/Project_new/Project/tests/test_r5_2_c_evidence_sufficiency.py) and `120` passing tests in [test_r5_2_controlled_agent_fixtures.py](file:///D:/Project_new/Project/tests/test_r5_2_controlled_agent_fixtures.py), the `33` standalone fixtures in [r52c_correction_fixtures.json](file:///D:/Project_new/Project/tests/fixtures/r52c_correction_fixtures.json) (authored during P2/P4/P5 prior to production code edits) were evaluated directly and recorded verbatim in [R52C_POSITIVE_NEGATIVE_AND_PARAPHRASE_RESULTS.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_POSITIVE_NEGATIVE_AND_PARAPHRASE_RESULTS.json). Three narrow phrasing edge cases outside the `55`-test suite (`"Synthetic Canal Corridor Alpha"` ending in `"Alpha"`, `"Synthetic Basin East"` ending in compass token `"East"`, and P4 multi-FY fixtures embedding two periods in a single chunk without per-period distinct claim objects) are transparently documented as non-blocking follow-on observations.

---

## 4. Live Acceptance Boundary

All regression and performance checks in this report are **strictly offline**. Live AuraDB retrieval confirmation for `R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17`, and positive controls was **not** executed in R5.2-C and **remains pending R5.2-V** (see [R52C_R5_2_V_LIVE_VERIFICATION_PLAN.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/R52C_R5_2_V_LIVE_VERIFICATION_PLAN.md)).
