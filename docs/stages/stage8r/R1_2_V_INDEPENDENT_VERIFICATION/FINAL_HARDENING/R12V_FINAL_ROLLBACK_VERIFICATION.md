# Project Oracle — R1.2-V Final Targeted Hardening Rollback Verification

**Supplementary Rollback Artifact:** [`rollback_r1_2_v_final_hardening.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/FINAL_HARDENING/rollback_r1_2_v_final_hardening.patch)  
**Format:** Standard Git unified diff (`git diff -p --binary` under `core.autocrlf=false`)  
**Historical Preservation:** Prior [`rollback_r1_2_v.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/rollback_r1_2_v.patch) (`SHA-256: 4d834eae278a08752e680355c2a7f5aa2ed1362ac37bb031927bf5f23007ff0d`) remains untouched.

---

## 1. Pre-Change & Post-Change File Hashes (SHA-256)

| File | Action in Final Hardening | Pre-Hardening SHA-256 | Post-Hardening SHA-256 |
|---|---|---|---|
| [`src/retrieval/fusion.py`](file:///d:/Project_new/Project/src/retrieval/fusion.py) | Modified (Hardened) | `4b87df2a5d8734ce86633baff8dcce0fd2d796503c8fd892553fc833bbc6c98a` | `115e6711bfbf9ce6f8b64357c55f4b28f2a21a2728468efa3d2ca134f013b128` |
| [`src/retrieval/pipeline.py`](file:///d:/Project_new/Project/src/retrieval/pipeline.py) | Modified (Cross-stage guard) | `13a49a6e4c0e732b3eb51d07ff5326b656667e32854ff6a89846e8b6849930c0` | `20b94078d0454e57b139fc3fedba4110e44db3189a8f2827ebb239ffb812ae1f` |
| [`tests/test_iss007a_v_final_hardening.py`](file:///d:/Project_new/Project/tests/test_iss007a_v_final_hardening.py) | Created (`44` tests) | *(not present)* | `28afa54d8f0bde63ea5c72e405a8e4948fcb20c73a60633f07b96fa1a6b97037` |
| `rollback_r1_2_v_final_hardening.patch` | Created (`34,189` bytes) | — | `2f52a62f783f193120e1425f10c5deaa7cdc9ceb9357782eda143961e62fb0d0` |

---

## 2. Isolated Temporary Rollback Verification

Executed strictly inside an isolated temporary Git repository without modifying the operational working tree:

1. `git apply --check rollback_r1_2_v_final_hardening.patch` -> **`rc = 0`** (clean exit, zero stderr).
2. `git apply rollback_r1_2_v_final_hardening.patch`:
   - `src/retrieval/fusion.py` restored SHA-256: `4b87df2a5d8734ce86633baff8dcce0fd2d796503c8fd892553fc833bbc6c98a` → **Byte-Exact Match (`True`)**.
   - `src/retrieval/pipeline.py` restored SHA-256: `13a49a6e4c0e732b3eb51d07ff5326b656667e32854ff6a89846e8b6849930c0` → **Byte-Exact Match (`True`)**.
   - `tests/test_iss007a_v_final_hardening.py` deleted → **`True`**.
