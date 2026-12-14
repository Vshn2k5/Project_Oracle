# Project Oracle — Final Retrieval Integrity and Rollback Report (`CAV-F05`)

---

## 1. Complete Rollback Coverage Inventory & Isolated Verification

Historical rollback artifacts (`rollback_r1_2_v.patch`, `rollback_r1_2_v_final_hardening.patch`, `rollback_r1_3.patch`, `rollback_r1_3_corrected.patch`, `rollback_r1_3_v.patch`) remain **100% preserved untouched**. Three complete standard Git patches generated under `core.autocrlf=false` are provided here and verified strictly inside isolated temporary Git clones:

| Rollback Artifact | Scope & Complete Target Accounting | `git apply --check` | Restoration / Deletion Verification |
|---|---|---|---|
| [`rollback_final_acceptance.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/rollback_final_acceptance.patch) (`70,931 B`, `SHA-256: 0a0ee292...`) | **6/6 paths:** restores `src/retrieval/applicability.py`, `frontend/src/types/oracleApi.ts`, `frontend/src/pages/AskOraclePage.tsx` to exact pre-acceptance snapshots; deletes `frontend/src/utils/evidenceCoverage.ts`, `frontend/src/utils/evidenceCoverage.test.mjs`, `tests/test_final_retrieval_acceptance.py` | **0** | **Restored `3/3` byte-exact; deleted `3/3`** |
| [`rollback_r1_3_v_complete.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/rollback_r1_3_v_complete.patch) (`111,032 B`, `SHA-256: 0384ed27...`) | **4/4 paths (resolving `CAV-F05`):** restores `src/retrieval/applicability.py`, `frontend/src/types/oracleApi.ts`, `frontend/src/pages/AskOraclePage.tsx` to exact `scratch/pre_r1_3_v/` snapshots; deletes `tests/test_iss007b_v_independent_verification.py` *(requires `rollback_final_acceptance.patch` applied first)* | **0** | **Restored `3/3` byte-exact; deleted `1/1`** |
| [`rollback_r1_3_complete.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/FINAL_RETRIEVAL_ACCEPTANCE/rollback_r1_3_complete.patch) (`165,073 B`, `SHA-256: aef03f9a...`) | **7/7 paths (resolving `CAV-F05`):** restores `src/api/routes/retrieval.py`, `src/api/schemas.py`, `src/models/retrieval.py`, `src/retrieval/__init__.py`, `src/retrieval/pipeline.py` to exact `scratch/pre_r1_3/` snapshots; deletes `src/retrieval/applicability.py` and `tests/test_iss007b_relevance_applicability.py` *(requires `rollback_r1_2_v_final_hardening.patch`, `rollback_final_acceptance.patch`, and `rollback_r1_3_v_complete.patch` applied first so `pipeline.py` stack ordering matches)* | **0** | **Restored `5/5` byte-exact; deleted `2/2`** |

---

## 2. Modified, Created & Invariant Artifact Hashes (`SHA-256`)

- **Modified in Final Combined Acceptance:**
  - `src/retrieval/applicability.py`: `192791cc575334dea3fb654360098521248a004487886ab675f773a3ee3d3b22`
  - `frontend/src/types/oracleApi.ts`: `de589ece583a18e00e11cc51539932394871f51835b7ff41f71ba0bc9db4d94a`
  - `frontend/src/pages/AskOraclePage.tsx`: `725f76156ca162a7940f600caa8e28c51f1c486c3434d1963e215661abc06994`
- **Created in Final Combined Acceptance:**
  - `frontend/src/utils/evidenceCoverage.ts`: `a8a924be152432cc90bd63190fab4015348a16e0132a1ab1a53b80a0e728a83d`
  - `frontend/src/utils/evidenceCoverage.test.mjs`: `b39cfbcda46881382ab438efe99770c6650b0bad90bb89493d0df34a98bfeac5`
  - `tests/test_final_retrieval_acceptance.py`: `144181e9dc2d6547356f24c2c92c6e225ff87d663c23c4d4985862276cd52a12`
- **Preserved Invariant Files (Verified Unchanged):**
  - `src/retrieval/fusion.py`: `115e6711bfbf9ce6f8b64357c55f4b28f2a21a2728468efa3d2ca134f013b128`
  - `src/retrieval/pipeline.py`: `20b94078d0454e57b139fc3fedba4110e44db3189a8f2827ebb239ffb812ae1f`
  - `src/retrieval/context_builder.py`: `33c4d69dbdf91136761105422df8b7f44dee031ddc8ecc347b937353f38678e7`
  - `requirements.txt`: `c901a90936adcbc9daab0e6ee9c92126183aeb89bc42b31a69442c2abb154723`
  - `pyproject.toml`: `204271f8f61fbaf6355a323b461ee9dcdcc8d27e16df80eb9a6b5044edb43025`
