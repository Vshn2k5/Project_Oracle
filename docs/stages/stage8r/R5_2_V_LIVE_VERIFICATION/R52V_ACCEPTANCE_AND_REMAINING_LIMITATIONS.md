# Project Oracle — R5.2-V Acceptance Classification and Remaining Limitations

**Stage:** `R5.2-V` (Scoped Read-Only Live AuraDB Verification of `R5.2-C`)  
**Contracts Verified:** `r1.3_contextual_applicability_v1`, `r4.1_canonical_agent_input_v1`, `r4.2_canonical_agent_output_v1`  
**Execution Mode:** Read-only live AuraDB `d6cee752`; zero mutations; zero live LLM calls

---

## 1. Split Acceptance Classification

| Gate / Scope | Status | Evidence Summary |
|---|---|---|
| **R5.2-C Live Applicability Remediation (`10`-Query Scoped Set)** | **ACCEPTED (Scoped Live Verification)** | `4 / 4` R5.1 defect queries (`R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17`) evaluate as `partial`/`insufficient` -> `insufficient_evidence` + deterministic abstention (`0` recommendations); `6 / 6` positive controls (`R51-Q01`..`Q06`) stay `adequate` / `grounded_synthesis`; `10 / 10` match R5.2-C offline recomputation. |
| **Read-Only Execution & FastAPI API Compatibility** | **ACCEPTED** | `3 / 3` `test_aura_retrieval_readonly.py` tests pass; `3 / 3` `POST /api/v1/retrieval/search` `TestClient` checks return HTTP `200` with `100%` direct-retrieval parity; `0` AuraDB mutations; `16 / 16` SHA-256 hashes unchanged. |
| **Performance vs. 3-Second (`3,000 ms`) Pilot Target** | **PROVISIONAL (Small-Sample WAN Variance)** | `applicability_ms` median `10.36 ms` (`2.23`–`25.79 ms`), but `6 / 10` direct warm calls and `1 / 3` API calls exceeded `3,000 ms` (median `3,269.66 ms`, max `7,841.69 ms`) due to AuraDB Free WAN latency; zero LLM inference latency included. |
| **Complete Evidence-Sufficiency Reliability** | **NOT CLAIMED FROM 10-QUERY ACCEPTANCE** | Acceptance of these `10` queries on the `3`-chunk `Floods.pdf` corpus does **not** guarantee completeness across expanded corpora, unseen domains, or unmodeled linguistic structures. |
| **Unrestricted Specialist Agent Integration (`R5.3` / Stage 9–10)** | **BLOCKED** | Blocked by **`R52C-L01`** and **`R52C-L02`** below. |

---

## 2. Preserved Remaining Limitations (`R52C-L01` through `R52C-L05`)

All five carry-forward limitations identified across R5.2 / R5.2-C are explicitly preserved after R5.2-V:

| Limitation ID | Category & Blocking Status | Detailed Description & Verified Evidence |
|---|---|---|
| **`R52C-L01`** | **BLOCKING before unrestricted specialist integration** | **Live Qwen (`Qwen/Qwen3.5-9B` / `qwen3.5-9b`) Runtime & Tokenizer Compatibility Unverified:** The sole authorized Qwen model is `Qwen/Qwen3.5-9B` (`sanskar003/Qwen3.5-9B-AWQ` @ `acf12fac67b9591c99f97f6716a9d0e7c20bbff5`, `max_model_len=2048`), but local `.env` defines zero `LLM_*` keys (`live_llm_invoked = false` throughout R5.1, R5.2, R5.2-C, and R5.2-V). Live structured generation, `/tokenize` BPE budget alignment, and end-to-end specialist latency remain unverified and blocked prior to R5.3. |
| **`R52C-L02`** | **BLOCKING before unrestricted specialist integration** | **Minimal `3`-Chunk Live AuraDB Corpus & Missing Operational Graph Edges (`d6cee752`):** Live AuraDB `d6cee752` still contains only `1` document (`DOC-47556119c8318226`, `Floods.pdf`, `3 / 33` chunks), `32` nodes, `48` relationships, `16` domain entities, `0` `Budget` nodes, `0` `Project` nodes, `0` `FUNDS`/`REGULATES`/`APPLIES_TO` edges, `0` `CONTRADICTS`/`UNCERTAIN` claims, and un-backfilled `SUPPORTED_BY.polarity` edge properties. External `ORACLE-Dataset` (`10` PDFs / `1,683` audited pages) remains uningested, preventing live positive `budget_prioritization` or live multi-document/conflict testing. |
| **`R52C-L03`** | **Non-blocking for R5.2-V; Mandatory Budget Agent / Engineering Gate** | **Multi-Period Financial Representation & Standalone Fixture Phrasing Edge Cases:** As audited in `R52C_POSITIVE_NEGATIVE_AND_PARAPHRASE_RESULTS.json` (`standalone_synthetic_fixture_bank_audit`): (1) `R52C-P4-BP03-*` standalone fixtures embed multiple fiscal-year figures inside a single chunk without per-period distinct claim objects, whereas `test_same_period_financial_conflict_vs_separate_valid_financial_periods` verifies separate-period non-conflict via distinct per-period structured `clean_claims`. **Financial-period correctness remains a Budget Agent acceptance requirement** (different fiscal years with different amounts must not be misclassified as same-period contradiction, nor summed without explicit revision/rollover linkage). (2) Two narrow standalone synthetic phrasing edge cases outside the `55`-test suite remain open: `R52C-Q07-WRONG_ENTITY` (`"Synthetic Canal Corridor Alpha"` ending in `"Alpha"` outside `_NAMED_ASSET_PATTERN` suffix nouns) and `R52C-Q08-WRONG_GEOGRAPHY` (`"Synthetic Basin East"` ending in compass token `"East"` after `"Basin"`). |
| **`R52C-L04`** | **Structural Applicability & Legacy Fixture Scope Boundary** | **Deterministic Surface Pattern Scope & `75 / 84` Legacy Generic-Topic Fixtures:** `r1.3_contextual_applicability_v1` checks surface entities, source metadata, and bounded linguistic patterns; it does not establish semantic entailment, legal compliance, or factual truth (emitted in `RetrievedContext.limitations`). Additionally, `75 / 84` fixtures in `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/` carry a preassigned generic `"topic": "synthetic flood query"` `covered` payload and test downstream adapter/validator consumption (`r4.1`/`r4.2`) only, never independent requirement extraction or applicability assessment; `3` `R52-PEND-*` cases remain deferred to R5.3+. |
| **`R52C-L05`** | **Operational Calibration, DBMS Warnings & Small-Sample Latency** | **Uncalibrated Heuristic Scores, Neo4j Deprecation Notices & AuraDB WAN Variance:** Fusion scores (`0.5 / 0.2 / 0.3`) remain uncalibrated heuristic ranking signals (`is_calibrated_probability = false`). Live queries still encounter un-backfilled `sb.polarity` properties and deprecated `db.index.vector.queryNodes` / `db.index.fulltext.queryNodes` procedure notices on `Neo4j/5.27-aura`. Finally, `n=10` live warm retrieval latency (`1,705.93`–`7,841.69 ms`, median `3,269.66 ms`) shows AuraDB Free WAN variability above the `3,000 ms` pilot target even with `0 ms` LLM latency. |

---

## 3. Rollback Patch Scope & Reversibility Record

- **Rollback Artifact:** [rollback_r5_2_c.patch](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/rollback_r5_2_c.patch)
- **Exact Reversion Scope (Accurately Recorded):**
  - `rollback_r5_2_c.patch` reverts **only the `2` modified existing files**:
    1. [src/retrieval/applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py)
    2. [tests/test_r5_2_controlled_agent_fixtures.py](file:///D:/Project_new/Project/tests/test_r5_2_controlled_agent_fixtures.py)
  - `rollback_r5_2_c.patch` does **not** remove new R5.2-C test/fixture files ([tests/test_r5_2_c_evidence_sufficiency.py](file:///D:/Project_new/Project/tests/test_r5_2_c_evidence_sufficiency.py), [tests/fixtures/r52c_correction_fixtures.json](file:///D:/Project_new/Project/tests/fixtures/r52c_correction_fixtures.json)) or any documentation artifacts under `docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/` or `docs/stages/stage8r/R5_2_V_LIVE_VERIFICATION/`. If a full clean-slate revert is ever desired, those untracked new files must be removed separately after applying the patch.
