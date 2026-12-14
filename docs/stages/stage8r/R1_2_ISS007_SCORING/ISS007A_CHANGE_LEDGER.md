# Project Oracle — R1.2 Change Ledger & Surgical Rollback Guide (`ISS-007A`)

> **Issue ID:** `ISS-007A` | **Rectification Stage:** R1.2 | **Date:** `2026-12-10`

---

## 1. Complete File & Symbol Inventory

| File | Modification Type | Symbols Added / Modified | Pre-R1.2 SHA-256 | Post-R1.2 SHA-256 | Contract Impact |
|---|---|---|---|---|---|
| `src/retrieval/fusion.py` | Modified (prod) | `SCORING_CONTRACT_VERSION`, `ResultFusionEngine.__init__`, `last_invalid_score_count`, `_sanitize_score`, `_transform_score`, `describe_scoring_contract`, `_normalize_scores`, `fuse` | `8d7e0566174e11291a4588d3857f04aef4508eff309929223e30a6344eddf1d0` | `b58ca195ceedb38670b7c111105ec4f86a0747d30598f5f57982efeaa3e1e606` | Non-breaking behavior fix (`fuse` signature unchanged, inputs unmutated) |
| `src/retrieval/vector_retriever.py` | Modified (prod) | `VectorRetriever.retrieve` (`NaN`/`inf`/`bool` raw guard) | `5c530904ad4a01aa3734cdd8596a010cce9d423d635720be70f0c7ec609175b6` | `53da995ca179d66f071a39f31df9e84f2212d418bb28f92f7ca55e6ab36a5c08` | Preserves raw `[0,1]` & `0.62` threshold cleanly |
| `src/retrieval/keyword_retriever.py` | Modified (prod) | `KeywordRetriever.retrieve` (`NaN`/`inf`/`<0`/`bool` raw guard) | `b203ba6ce0f29eec5b8dbbf23ae5647a01215f823f407218b317e68539d09544` | `0efff7ae9aecea4fd20d00907e1c93e55881f8e52a4b007779f41a7dc4585713` | Preserves raw `[0,+inf)` & `0.60` threshold cleanly |
| `src/config/settings.py` | Modified (prod) | `Settings.__post_init__` (finite weight & positive-sum checks) | `a88f48b9b57d9b969b51e1def727873040ba4b9ae0d3a2b02c02c1e3018862ce` | `0e3a18c59b25211a10997d21ee9e540b84bbfce3bd3cf315092605fd95b8532a` | Rejects invalid weights with `ConfigurationError`; defaults unchanged |
| `src/models/retrieval.py` | Modified (prod) | `RetrievedContext.scoring_metadata` | `f2a8d2a31e1e93058ae172e99e3a3b39e28ca12ab4deb819018714b25f6c1f1d` | `62ca6952c9e79a5de4a40d142124a7657f89401a5f644e5a51b61fe2cb105e3b` | Additive optional dict field (`default_factory=dict`) |
| `src/retrieval/pipeline.py` | Modified (prod) | `RetrievalPipeline.retrieve` (populates `scoring_metadata`, invalid score warning) | `2e54822f93742f00fcfec816b6705c4493354e67783feb01164ecc1b7c20f0e7` | `77f25823e3cf0ea53a6245b70ad452ecfeb505ba3279e31e69e4392e5268b316` | Preserves all existing `RetrievedContext` semantics |
| `src/api/schemas.py` | Modified (prod) | `SearchResponse.scoring_metadata` | `b31a8274ad05f559b6e577f174acebfe1604bb4076611fdfccc29ad7d3bafa82` | `b3d4e74c14f3ff456a3ef952bc6274d081812889a13dd36553f3f7f67cf3fe04` | Additive optional FastAPI Pydantic field |
| `src/api/routes/retrieval.py` | Modified (prod) | `search_knowledge_graph` | `071564d21cefa42cdcfb54f8dce87125e2572901759456266ba635e99c931750` | `3f1c436834bc192cafd355e920ed2ced0d436096e84517d68bb98a40ac1de062` | Passes `ctx.scoring_metadata` to `SearchResponse` |
| `tests/test_retrieval.py` | Modified (test) | `TestFusionEngine.test_min_max_normalization_fallback_zero_variance`, `test_fuse_deduplication_and_weighting` | `90c57426260ef1b531204db1d0eb94564cf431e120f9e3971c8891db347cbce9` | `fa3b5f118da97e43bb6763841dd69a28bece952b5c112f9e5f418f3afdf6d176` | Updates 2 obsolete assertions encoding `1.0` defect |
| `tests/test_iss007a_scoring.py` | Added (test) | `TestISS007AScoringAndNormalization` (`43` methods/cases) | *(new file)* | `480f98848498a5a0d9e15ad2e97649c65d83421b5a8636cfafb4a8dcafc57401` | Covers `FUSE-T01`..`FUSE-T40` offline & API |

---

## 2. Exact Pre-R1.2 SHA-256 Checksums *(from `scratch/baseline_meta.json`)*

Let `pre_r1_2` Hashes be recorded cleanly in the rollback section below:

| File | Pre-R1.2 SHA-256 | Post-R1.2 SHA-256 |
|---|---|---|
| `src/retrieval/fusion.py` | `8d7e0566174e11291a4588d3857f04aef4508eff309929223e30a6344eddf1d0` | `b58ca195ceedb38670b7c111105ec4f86a0747d30598f5f57982efeaa3e1e606` |

*(Full 9-file exact reverse unified diff is saved directly as `D:\Project_new\Project\docs\stages\stage8r\R1_2_ISS007_SCORING\rollback_r1_2.patch` (`24,530 bytes`), allowing byte-exact restoration of all Stage 8 + R1.1 uncommitted state without touching unrelated modifications.)*

---

## 3. Surgical R1.2-Only Rollback Procedure

> **WARNING:** Never run `git reset --hard` or `git checkout -- .` — the working tree contains uncommitted Stage 8 and R1.1 developer work.

To cleanly revert **only R1.2 (`ISS-007A`)** while preserving Stage 8, R1.1 (`ISS-006`), and the R1.3 blocker report:

```powershell
Set-Location D:\Project_new\Project
# 1. Apply the exact R1.2 reverse unified diff patch
git -c safe.directory=D:/Project_new/Project apply docs/stages/stage8r/R1_2_ISS007_SCORING/rollback_r1_2.patch

# 2. Remove the new R1.2-only test file (keep Stage 8 and R1.1 test files untouched)
Remove-Item tests/test_iss007a_scoring.py

# 3. Verify pre-R1.2 fusion.py checksum & R1.1 test suite
(Get-FileHash src\retrieval\fusion.py -Algorithm SHA256).Hash.ToLower()
# Expected: 8d7e0566174e11291a4588d3857f04aef4508eff309929223e30a6344eddf1d0
.\.venv\Scripts\python.exe -m pytest tests\test_iss006_multi_evidence.py tests\test_retrieval.py tests\test_stage8_retrieval_and_api.py -v
```
