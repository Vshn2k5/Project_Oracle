# Project Oracle — Final Combined Retrieval Regression Report

---

## 1. Non-Double-Counted Execution Summary (Latest Verified Run)

| Verification Suite / Command | Discovered | Executed | Passed | Failed | Deselected / Withheld | Duration | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Final Combined Acceptance Suite** (`pytest tests\test_final_retrieval_acceptance.py -v`) | 9 | 9 | 9 | 0 | 0 | 2.03s | 0 |
| **Combined Targeted Retrieval Regression Suite** (`test_final_retrieval_acceptance.py` [9] + `test_iss007a_v_final_hardening.py` [44] + `test_iss007a_v_independent_verification.py` [72] + `test_iss007a_scoring.py` [43] + `test_iss006_multi_evidence.py` [20] + `test_iss007b_relevance_applicability.py` [34] + `test_iss007b_v_independent_verification.py` [32] + `test_retrieval.py` [6] + `test_stage8_retrieval_and_api.py` [10]) | 270 | 270 | 270 | 0 | 0 | 3.54s | 0 |
| **Full Confirmed-Safe Offline Suite** (`pytest -m "not integration" -q`) *(includes all 270 tests above — NOT summed twice)* | 517 | 499 | 499 | 0 | 18 deselected (13 schema/mutating withheld) | 68.36s | 0 |
| **Confirmed Read-Only Live AuraDB `d6cee752`** (`tests/integration/test_neo4j_connection.py` [2] + `tests/integration/test_aura_retrieval_readonly.py` [3]) | 5 | 5 | 5 | 0 | 13 (`test_neo4j_schema.py` [2] + `test_neo4j_repository.py` [11]) | 42.38s | 0 |
| **Frontend Runtime Normalizer Tests** (`node --test src/utils/evidenceCoverage.test.mjs`) | 10 | 10 | 10 | 0 | 0 | 218.0ms | 0 |
| **Frontend TypeScript Check** (`frontend\node_modules\.bin\tsc.cmd -b --noEmit`) | — | 1 build | 1 | 0 | 0 | — | 0 |
| **Frontend Lint Check** (`frontend\node_modules\.bin\oxlint.cmd AskOraclePage.tsx oracleApi.ts evidenceCoverage.ts`) | — | 3 files / 116 rules | 3 | 0 | 0 | 37ms | 0 |
| **Frontend Vite Production Build** (`frontend\node_modules\.bin\vite.cmd build`) | — | 2202 modules | 1 | 0 | 0 | 3.39s | 0 |

---

## 2. Isolated Before/After Benchmark Overhead (`10` warmup + `100` measured iterations)

Measured cleanly on isolated in-memory `assess_evidence_coverage()` calls (recorded in [`FINAL_RETRIEVAL_BEFORE_AFTER_EVIDENCE.json`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/FINAL_RETRIEVAL_BEFORE_AFTER_EVIDENCE.json)):
- `B1_same_doc_unrelated`: `0.5607 ms` → `0.6820 ms` (`+0.1213 ms`)
- `B2_hist_plus_fy25`: `0.6189 ms` → `0.4909 ms` (`-0.1280 ms`)
- `B3_multi_clause_single`: `0.5836 ms` → `0.5990 ms` (`+0.0154 ms`)
- `B4_linked_cross_doc`: `0.7322 ms` → `1.2138 ms` (`+0.4816 ms`)

*(These in-memory timings exclude Neo4j network latency, CPU embedding inference, and live LLM inference.)*
