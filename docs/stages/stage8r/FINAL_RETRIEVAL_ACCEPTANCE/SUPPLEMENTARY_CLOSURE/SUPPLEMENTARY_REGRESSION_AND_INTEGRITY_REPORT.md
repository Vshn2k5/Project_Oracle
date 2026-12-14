# Project Oracle — Supplementary Regression and Integrity Report

---

## 1. Non-Double-Counted Execution Results (Latest Verified Run)

| Suite / Command | Discovered | Executed | Passed | Failed | Deselected / Withheld | Duration | Exit |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Supplementary Closure Suite** (`pytest tests\test_supplementary_closure.py -v`) | 2 | 2 | 2 | 0 | 0 | 3.27s | 0 |
| **Combined 10-File Retrieval Regression Suite** (`test_supplementary_closure.py` [2] + `test_final_retrieval_acceptance.py` [9] + `test_iss007a_v_final_hardening.py` [44] + `test_iss007a_v_independent_verification.py` [72] + `test_iss007a_scoring.py` [43] + `test_iss006_multi_evidence.py` [20] + `test_iss007b_relevance_applicability.py` [34] + `test_iss007b_v_independent_verification.py` [32] + `test_retrieval.py` [6] + `test_stage8_retrieval_and_api.py` [10]) | 272 | 272 | 272 | 0 | 0 | 3.49s | 0 |
| **Full Confirmed-Safe Offline Suite** (`pytest -m "not integration" -q`) *(includes all 272 retrieval tests above — NOT summed twice)* | 519 | 501 | 501 | 0 | 18 deselected (13 schema/mutating withheld) | 71.22s | 0 |
| **Frontend Runtime Status & Sentinel Tests** (`node --test src/utils/evidenceCoverage.test.mjs`) | 16 | 16 | 16 | 0 | 0 | 592.15ms | 0 |
| **Frontend TypeScript Check** (`frontend\node_modules\.bin\tsc.cmd -b --noEmit`) | — | 1 build | 1 | 0 | 0 | — | 0 |
| **Frontend Lint Check** (`frontend\node_modules\.bin\oxlint.cmd AskOraclePage.tsx oracleApi.ts evidenceCoverage.ts`) | — | 3 files / 116 rules | 3 | 0 | 0 | 45ms | 0 |
| **Frontend Vite Production Build** (`frontend\node_modules\.bin\vite.cmd build`) | — | 2202 modules | 1 | 0 | 0 | 4.61s | 0 |

*Live DB Note: No database files, schema, or AuraDB connectivity modules were altered during Supplementary Closure; the 5 confirmed read-only live AuraDB `d6cee752` checks last passed in Final Combined Retrieval Acceptance (`42.38s`) and were not needed for this pure logic/UI closure, while all 13 schema/mutating tests remained withheld.*

---

## 2. File Change Hashes (`SHA-256`) & Surgical Rollback Verification

| File | Role | Post-Closure SHA-256 |
|---|---|---|
| [`frontend/src/utils/evidenceCoverage.ts`](file:///d:/Project_new/Project/frontend/src/utils/evidenceCoverage.ts) | Modified | `42c00581a8acda1068d9efca1e88117dca2fcfcaae346752df4c2599ec62e12c` |
| [`frontend/src/utils/evidenceCoverage.test.mjs`](file:///d:/Project_new/Project/frontend/src/utils/evidenceCoverage.test.mjs) | Modified | `e3091c67e81b95caa8fe0a059f5906ae170f271626f2a23de343d15e155c5d35` |
| [`frontend/src/pages/AskOraclePage.tsx`](file:///d:/Project_new/Project/frontend/src/pages/AskOraclePage.tsx) | Modified | `aa5d4dfba5c2d481a867a52bcac6b8ce61a1fa81c8e51c6ac900f39db20fde49` |
| [`src/retrieval/pipeline.py`](file:///d:/Project_new/Project/src/retrieval/pipeline.py) | Modified | `b7047a5f45fdc89db65b050d08e6fd0436fbd68ba2b75238cbc99ca27b292ba6` |
| [`src/retrieval/context_builder.py`](file:///d:/Project_new/Project/src/retrieval/context_builder.py) | Modified | `c0b0ba786b09ca3012faf43b6c9fa9b2f3f3ce3915e533ffe7026bc6df1634d1` |
| [`src/models/retrieval.py`](file:///d:/Project_new/Project/src/models/retrieval.py) | Modified | `ad63d022031ab7e48dfd88b0ceb1b9ce59d9dd065885844cc1b9f2fb3d35313f` |
| [`src/api/schemas.py`](file:///d:/Project_new/Project/src/api/schemas.py) | Modified | `bc226adea7422e7ba71c8f69be8929931accdcbb57df1642a33ef74a9245c7e1` |
| [`tests/test_supplementary_closure.py`](file:///d:/Project_new/Project/tests/test_supplementary_closure.py) | Created | `0c8cdaf666395f3bbdd6924739a00cb7d88c1fd230ccc583a3ae14bbcb3c7445` |
| `rollback_supplementary_closure.patch` | Surgical rollback (`45,696 B`) | `38da2b791e0c904c2782cf5fcead6fe60a0e66637b087d8de90de6d0d32c9b09` |

### Preserved Baselines (Verified Unchanged)
- `src/retrieval/fusion.py`: `115e6711bfbf9ce6f8b64357c55f4b28f2a21a2728468efa3d2ca134f013b128`
- `src/retrieval/applicability.py`: `192791cc575334dea3fb654360098521248a004487886ab675f773a3ee3d3b22`
- `requirements.txt`: `c901a90936adcbc9daab0e6ee9c92126183aeb89bc42b31a69442c2abb154723`
- `pyproject.toml`: `204271f8f61fbaf6355a323b461ee9dcdcc8d27e16df80eb9a6b5044edb43025`
- All prior Stage 8R reports and rollback artifacts remain untouched.

### Isolated Rollback Result
Verified [`rollback_supplementary_closure.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/SUPPLEMENTARY_CLOSURE/rollback_supplementary_closure.patch) inside an isolated temporary Git repository: `git apply --check` returned **`rc=0`**, all **7/7** modified files restored **byte-exact** to `scratch/pre_supp_closure/` SHA-256 hashes, and `tests/test_supplementary_closure.py` deleted cleanly (`1/1`).
