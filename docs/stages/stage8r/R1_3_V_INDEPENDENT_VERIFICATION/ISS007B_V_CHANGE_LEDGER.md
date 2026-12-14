# Project Oracle — Change Ledger and Hash Inventory (`R1.3-V`)

**Repository:** `D:\Project_new\Project`  
**Branch / HEAD:** `main` @ `2cf8ebe187634cade2614a403815c6330c2f9ee6`

---

## 1. Files Modified or Added in `R1.3-V` Production & Test Scope

| File | Action | Pre-R1.3-V SHA-256 | Post-R1.3-V SHA-256 | Summary of Change |
|---|---|---|---|---|
| [`src/retrieval/applicability.py`](file:///d:/Project_new/Project/src/retrieval/applicability.py) | Modified (Hardened) | `80887268c3295fafbbecacabcecdbf131316ccf30b1e53572dfa29153f7842f9` | `3d5cbe5f893524fc5be0a438f3063c48f663e108afebe422d95935cde2ff47cb` | Hardened `"united states"` substring handling, approval negation/hypothetical patterns, monetary unit normalization + clause-scoped budget categories, text-first temporal precedence, per-place multi-geo checks, cross-document `joint_consistency`, disjoint applicable/background sets + `evidence_role_map`, topical distractor exclusion, and `retrieval_execution_status`/`conclusion_readiness`. |
| [`frontend/src/types/oracleApi.ts`](file:///d:/Project_new/Project/frontend/src/types/oracleApi.ts) | Modified (Additive DTOs) | `72dd669bf53b1782667948994da5a2220a52bc9597002606babb46a077506409` | `70c4824c798fe992aad10206d5a04cb6995371a4f4c25df6076f05782e1a83ba` | Added `BackendRequirementAssessment`, `BackendEvidenceCoverage`, and optional `scoring_metadata`/`evidence_coverage` fields on `BackendSearchResponse`. |
| [`frontend/src/pages/AskOraclePage.tsx`](file:///d:/Project_new/Project/frontend/src/pages/AskOraclePage.tsx) | Modified (Consumer Safety) | `2d5c5cacc3206ba3c98f514579c0c108b6dec7c44d343f2de6254e645115cf1a` | `bf34d77cbd591978864a9b8e5c528614db04dab066f3e42b82f1f3313204692c` | Added Evidence Coverage panel, conflict alert banner, missing-requirements list, conservative missing-coverage fallback (`RV-T06`), and `"Supporting"` / `"Background Only"` pills. |
| [`tests/test_iss007b_v_independent_verification.py`](file:///d:/Project_new/Project/tests/test_iss007b_v_independent_verification.py) | Created | *(new file)* | `55b9066ae54c86f1cea291599c5d564feedcc9ce369f30fa1cf0955454762a8d` | Added 32 verification tests covering `RV-T01`–`RV-T54` and 9-mode Phase E fault-detection doubles. |

---

## 2. Preserved Out-of-Scope / Upstream / Dependency Baselines (Unchanged)

| File | Expected Status | Verified SHA-256 |
|---|---|---|
| [`src/retrieval/fusion.py`](file:///d:/Project_new/Project/src/retrieval/fusion.py) | Unchanged (R1.2 / R1.2-V boundary intact) | `4b87df2a5d8734ce86633baff8dcce0fd2d796503c8fd892553fc833bbc6c98a` |
| [`src/retrieval/context_builder.py`](file:///d:/Project_new/Project/src/retrieval/context_builder.py) | Unchanged (R1.1 multi-evidence boundary intact) | `33c4d69dbdf91136761105422df8b7f44dee031ddc8ecc347b937353f38678e7` |
| [`src/config/settings.py`](file:///d:/Project_new/Project/src/config/settings.py) | Unchanged | `c3477053304c536cc43482dcd827c55d9df99356db51210a16bba84a573760c4` |
| [`requirements.txt`](file:///d:/Project_new/Project/requirements.txt) | Unchanged (no dependency additions) | `c901a90936adcbc9daab0e6ee9c92126183aeb89bc42b31a69442c2abb154723` |
| [`pyproject.toml`](file:///d:/Project_new/Project/pyproject.toml) | Unchanged (no dependency additions) | `204271f8f61fbaf6355a323b461ee9dcdcc8d27e16df80eb9a6b5044edb43025` |
| [`docs/stages/stage8r/R1_3_ISS007_RELEVANCE/rollback_r1_3.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_3_ISS007_RELEVANCE/rollback_r1_3.patch) | Preserved untouched as historical evidence (`R13-F09`) | `44db2afc437fcbeff213b13d8a927547c94eaced553f292490cb348262c4c511` |

---

## 3. Rollback & Verification Artifacts Created under `docs/stages/stage8r/R1_3_V_INDEPENDENT_VERIFICATION/`

- `rollback_r1_3_corrected.patch` (`SHA-256: 415e44ca276bec2aa82ee5cefc334d1143150d31a7a196ceb79fa929d14734dd`)
- `rollback_r1_3_v.patch` (`SHA-256: 679c8b8c1f09ce15b65e14c4c29eb8b8b41ec7428fc4dcbcb1f711ba2ea862f0`)
- Plus the 10 mandatory `ISS007B_V_*` verification deliverables listed in [`ISS007B_V_MASTER_VERIFICATION_REPORT.md`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_3_V_INDEPENDENT_VERIFICATION/ISS007B_V_MASTER_VERIFICATION_REPORT.md).
