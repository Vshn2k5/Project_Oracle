# Project Oracle — R1.3 Change Ledger & Surgical Rollback Guide (`ISS-007B`)

> **Issue ID:** `ISS-007B` | **Date:** `2026-12-10`

---

## 1. File & Symbol Inventory

| File | Action | Key Symbols | Pre-R1.3 SHA-256 | Post-R1.3 SHA-256 |
|---|---|---|---|---|
| `src/retrieval/applicability.py` | Created | `APPLICABILITY_CONTRACT_VERSION`, `QueryRequirement`, `QueryRequirements`, `RequirementAssessment`, `EvidenceCoverageAssessment`, `extract_query_requirements`, `assess_evidence_coverage` | *(new)* | `80887268c3295fafbbecacabcecdbf131316ccf30b1e53572dfa29153f7842f9` |
| `src/retrieval/__init__.py` | Modified | Exports R1.3 applicability classes & functions | `9483e6f8a83a0c39416fbd999cea31a68a2e8fcbbac2163508d015da01893d7b` | `d54bc68aa81fb6130ed3101be5f41ff65de0623507bde7677dce550cf52ef3f3` |
| `src/models/retrieval.py` | Modified | `RetrievedContext.evidence_coverage` | `62ca6952c9e79a5de4a40d142124a7657f89401a5f644e5a51b61fe2cb105e3b` | `82c46758193d6edf5bd14380d459aa834d9d185c69aa775097e7cfd48d6d943d` |
| `src/retrieval/pipeline.py` | Modified | `RetrievalPipeline.retrieve` (runs `assess_evidence_coverage`, updates status, warnings, limits, `evidence_coverage`) | `77f25823e3cf0ea53a6245b70ad452ecfeb505ba3279e31e69e4392e5268b316` | `f7c17cfb3b601a140bd3b95babc778001f97256fbd47d2d78e7d7bd13ad6b0f3` |
| `src/api/schemas.py` | Modified | `SearchResponse.evidence_coverage` | `b3d4e74c14f3ff456a3ef952bc6274d081812889a13dd36553f3f7f67cf3fe04` | `4f5cc4ce6126c76c448434c2a043026ceb3f1e7e370c12dbf1a2415afdcd7a3e` |
| `src/api/routes/retrieval.py` | Modified | `search_knowledge_graph` forwards `ctx.evidence_coverage` | `3f1c436834bc192cafd355e920ed2ced0d436096e84517d68bb98a40ac1de062` | `3b143fb8b81c0b7ac8f78b279a07c83d67a83ec994534d3531da9bab3f5e0294` |
| `tests/test_iss007b_relevance_applicability.py` | Created | `REL-T01`–`REL-T45` (`33` methods) + `test_controlled_fp_fn_evaluation_zero_errors` | *(new)* | `f437d85acc43491a326f682b3e268a6ff154bf4455e2469655ed6841c5b7f9d2` |

**Preserved Unchanged Checksums:**
- `src/retrieval/fusion.py` (`R1.2`): `b58ca195ceedb38670b7c111105ec4f86a0747d30598f5f57982efeaa3e1e606`
- `src/retrieval/context_builder.py` (`R1.1`): `33c4d69dbdf91136761105422df8b7f44dee031ddc8ecc347b937353f38678e7`
- `docs/stages/stage8r/R1_3_ISS007_RELEVANCE/ISS007B_PREREQUISITE_VERIFICATION.md`: `be09f9a988b445f7c57b6167d78caf01b18b8c5c5b348324aaf5414bcb822c0a`

---

## 2. Surgical R1.3-Only Rollback Procedure

> **Do NOT use `git reset --hard` or `git checkout -- .`** — preserves Stage 8, R1.1, and R1.2 changes cleanly.

```powershell
Set-Location D:\Project_new\Project
git -c safe.directory=D:/Project_new/Project apply docs/stages/stage8r/R1_3_ISS007_RELEVANCE/rollback_r1_3.patch
Remove-Item src\retrieval\applicability.py, tests\test_iss007b_relevance_applicability.py
.\.venv\Scripts\python.exe -m pytest tests\test_iss006_multi_evidence.py tests\test_iss007a_scoring.py tests\test_retrieval.py tests\test_stage8_retrieval_and_api.py -q
```
