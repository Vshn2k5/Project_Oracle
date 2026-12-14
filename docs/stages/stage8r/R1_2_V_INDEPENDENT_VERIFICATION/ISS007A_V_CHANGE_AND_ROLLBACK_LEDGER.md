# Project Oracle — R1.2-V Change & Surgical Rollback Ledger (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** `R1.2-V` | **Date:** `2026-12-10`  
> **Backup Snapshots:** `C:\Users\Vishnu R\.gemini\antigravity\brain\73544a3c-4899-49f0-9c91-0381bc99f15a\scratch\pre_r1_2_v\`  
> **Rollback Artifact:** `D:\Project_new\Project\docs\stages\stage8r\R1_2_V_INDEPENDENT_VERIFICATION\rollback_r1_2_v.patch` (`27,338 bytes`)

---

## 1. File Modification Ledger (Pre-R1.2-V vs Post-R1.2-V SHA-256)

| File | Scope / Action | Finding Addressed | Modified Symbols | Pre-R1.2-V SHA-256 | Post-R1.2-V SHA-256 |
|---|---|---|---|---|---|
| `src/retrieval/fusion.py` | Modified (prod) | `VFY-F01`, `VFY-F02`, `VFY-F04` | `ResultFusionEngine.__init__`, `describe_scoring_contract`, `fuse`, `last_metadata_conflict_count`, `last_metadata_conflict_chunk_ids` | `b58ca195ceedb38670b7c111105ec4f86a0747d30598f5f57982efeaa3e1e606` | `4b87df2a5d8734ce86633baff8dcce0fd2d796503c8fd892553fc833bbc6c98a` |
| `src/config/settings.py` | Modified (prod) | `VFY-F04` | `Settings.__post_init__` (weight sum `1.0 ± 1e-6`) | `0e3a18c59b25211a10997d21ee9e540b84bbfce3bd3cf315092605fd95b8532a` | `c3477053304c536cc43482dcd827c55d9df99356db51210a16bba84a573760c4` |
| `src/retrieval/vector_retriever.py` | Modified (prod) | `VFY-F03` | `VectorRetriever`, `last_invalid_score_count`, `retrieve` (`[-1e-6, 1+1e-6]` guard + clamp) | `53da995ca179d66f071a39f31df9e84f2212d418bb28f92f7ca55e6ab36a5c08` | `dfbb5fc76d2d75d0c4d961ff2ea316a20694c22c31ad5e178bd92e95feb0076f` |
| `src/retrieval/keyword_retriever.py` | Modified (prod) | `VFY-F03` | `KeywordRetriever`, `last_invalid_score_count`, `retrieve` | `0efff7ae9aecea4fd20d00907e1c93e55881f8e52a4b007779f41a7dc4585713` | `42eafa6a4252aa8b6738c109c03e57e66e9608d3dd63b1aa5df82786c6a6e451` |
| `src/retrieval/graph_retriever.py` | Modified (prod) | `VFY-F03` | `GraphRetriever`, `last_invalid_score_count`, `retrieve` | `bfe52db19ff173214d36b87395383b5841c8e51e298daa9605fc8c8c072d0df5` | `7065f16386ae8fa3f52dabce5261124f83dc859fad07c368c0f003901b734705` |
| `src/retrieval/pipeline.py` | Modified (prod) | `VFY-F01`, `VFY-F03` | `RetrievalPipeline.retrieve` (aggregates invalid retriever+fusion scores & conflict quarantine warnings) | `f7c17cfb3b601a140bd3b95babc778001f97256fbd47d2d78e7d7bd13ad6b0f3` | `13a49a6e4c0e732b3eb51d07ff5326b656667e32854ff6a89846e8b6849930c0` |
| `src/api/schemas.py` | Modified (prod) | `VFY-F05` | `RetrievedChunkDTO` (`Field(..., allow_inf_nan=False)`) | `4f5cc4ce6126c76c448434c2a043026ceb3f1e7e370c12dbf1a2415afdcd7a3e` | `caf8a52a43bbb34ad79c9dd568a412e6ff0461c24dea446fa05bbb0d6405524c` |
| `frontend/src/pages/AskOraclePage.tsx` | Modified (frontend) | `VFY-F06` | Empty chunk threshold text (`L584` `"calibrated"` -> `"configured"`) | `6a9d7b5d29ce857b72d53edb4b4358936b855974a585aa23dd7641625d82fba5` | `2d5c5cacc3206ba3c98f514579c0c108b6dec7c44d343f2de6254e645115cf1a` |
| `tests/test_iss007a_v_independent_verification.py` | Added (test) | `VFY-T01`..`T56` | `TestGroup1..TestGroup8` (`72` pytest items) | *(new file)* | `d11576a8efcecf5eeb26b60a929b59853d09d9da13c1617b93142a984a973dcd` |

---

## 2. Independent Verification of Historical `rollback_r1_2.patch` (Phase S)

Testing `docs/stages/stage8r/R1_2_ISS007_SCORING/rollback_r1_2.patch` (`24,530 bytes`, SHA-256 `d1865cf07ef6fc05328fa477025577e62bba4c0647a37defb7ee94c7894c1bff`) inside isolated temporary Git copies produced:

1. **Raw `git apply --check` (both post-R1.2 snapshot and current tree):** **FAILED (`rc=1`)** — header lines append literal `" (post-R1.2)"` and `" (pre-R1.2)"` strings onto `--- a/...` / `+++ b/...` paths, causing Git to look for non-existent paths containing `" (pre-R1.2)"`.
2. **Normalized-header + `--ignore-whitespace` test against `scratch/pre_r1_3/` (actual post-R1.2 baseline):** **PASSED (`rc=0`)**, restoring **`9 / 9` LF-normalized text-exact files** (`0 / 9` raw byte-exact only due to CRLF line endings inside `rollback_r1_2.patch`).
3. **Normalized-header + `--ignore-whitespace` test against current post-R1.3 workspace:** **FAILED (`rc=1`)** — 5/9 files (`fusion.py`, `vector_retriever.py`, `keyword_retriever.py`, `settings.py`, `test_retrieval.py`) matched post-R1.2 hunks before R1.2-V hardening, while **4/9 files diverged because R1.3 (`ISS-007B`) legitimately modified them afterwards**: `src/models/retrieval.py`, `src/retrieval/pipeline.py`, `src/api/schemas.py`, `src/api/routes/retrieval.py`.
4. Historical `rollback_r1_2.patch` was left completely untouched per constraint, and this discrepancy is logged as **`VFY-F07`**.

---

## 3. Isolated Verification of New `rollback_r1_2_v.patch`

- Generated `rollback_r1_2_v.patch` inside an isolated temporary Git repository with `core.autocrlf=false` so exact line endings and standard `a/...` / `b/...` headers are preserved.
- Tested `git -c core.autocrlf=false apply --check` and `git -c core.autocrlf=false apply` in a fresh isolated folder containing all 8 post-R1.2-V modified files:
  - **`git apply --check`: exit `0` (clean)**
  - **Restored SHA-256 verification: `8 / 8` byte-exact match against pre-R1.2-V backups** (`fusion.py` -> `b58ca195ceed...`, `AskOraclePage.tsx` -> `6a9d7b5d29ce...`, etc.).

### Surgical R1.2-V Rollback Commands *(reverts ONLY R1.2-V hardening, preserving Stage 8, R1.1, R1.2, and R1.3)*

```powershell
Set-Location D:\Project_new\Project
git -c safe.directory=D:/Project_new/Project -c core.autocrlf=false apply docs\stages\stage8r\R1_2_V_INDEPENDENT_VERIFICATION\rollback_r1_2_v.patch
Remove-Item tests\test_iss007a_v_independent_verification.py
(Get-FileHash src\retrieval\fusion.py -Algorithm SHA256).Hash.ToLower()
# Expected: b58ca195ceedb38670b7c111105ec4f86a0747d30598f5f57982efeaa3e1e606
```
