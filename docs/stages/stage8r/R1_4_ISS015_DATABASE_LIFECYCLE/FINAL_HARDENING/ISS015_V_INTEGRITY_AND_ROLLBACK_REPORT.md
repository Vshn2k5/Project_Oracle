# PROJECT ORACLE — R1.4-V INTEGRITY & ROLLBACK REPORT

## 1. File-by-File Modification & SHA-256 Digest Ledger

| File Path | Action | Pre-R1.4-V SHA-256 | Post-R1.4-V SHA-256 | Isolated Rollback Verified SHA-256 |
|---|---|---|---|---|
| `src/knowledge_graph/connection.py` | Modified | `aa878b695d1fc74103c58b603f02cc49de4f5fb9a88da08bc9851271447857ee` | `080105b7f54b40d908603350bdcf0ec73ed00cec8e194f3b3937324a85bd2de3` | `aa878b695d1fc74103c58b603f02cc49de4f5fb9a88da08bc9851271447857ee` |
| `src/api/lifespan.py` | Modified | `90a7fd9e8107d5bc7bf49cd94cdd951c8dbdbd77c60cd171c3789a38a8744617` | `d76cdcf909ef624f2805ea4c1d5f4b924c8f29d15eb5e1a763e5cc021ee07cd6` | `90a7fd9e8107d5bc7bf49cd94cdd951c8dbdbd77c60cd171c3789a38a8744617` |
| `src/retrieval/entity_resolver.py` | Modified | `b3da35a120e1451b1adb0c936a3e300cd68d8f6420d5ecd9f28b9484ce467fe0` | `96d8962013ad3127fb63b2b7a82e62b484cdf6f9daaf76bbf35d349d21b5b50c` | `b3da35a120e1451b1adb0c936a3e300cd68d8f6420d5ecd9f28b9484ce467fe0` |
| `src/api/routes/health.py` | Modified | `d27f94f6505408fb04d79e282382a4bb4ac1e66e4ef17318420ba5327dc5a5ab` | `3cfe8f792cd314e10e9d83d1abee1f91322082eba825e6885b15d334874fb0da` | `d27f94f6505408fb04d79e282382a4bb4ac1e66e4ef17318420ba5327dc5a5ab` |
| `src/api/schemas.py` | Modified | `61f97813d7aab0962ebb8190c14097a7e431b5cc2497863db12194c37a99ba78` | `028bf0684782532f30d2748c16a51f8220cedc76ab1b4c2e5f7e27808f97e17b` | `61f97813d7aab0962ebb8190c14097a7e431b5cc2497863db12194c37a99ba78` |
| `tests/test_iss015_database_lifecycle.py` | Modified (2 coalescing test alignments) | `c102a63f1f0ecbd0554718be3878ace749a2d26d1eedf93e008364e23580147c` | `d536a9e75672755b3eb47bc53219060891da6775fbeb428f7eb099c40a51d910` | `c102a63f1f0ecbd0554718be3878ace749a2d26d1eedf93e008364e23580147c` |
| `tests/test_iss015_v_lifecycle_hardening.py` | Created | `ABSENT` | `ae9b80de7370f8a2ef4f40d42b1555aab619f654a2d5009817d487811f61401b` | `DELETED` |

## 2. Supplementary Rollback Patch Verification

- **Artifact:** `docs/stages/stage8r/R1_4_ISS015_DATABASE_LIFECYCLE/FINAL_HARDENING/rollback_r1_4_v.patch`
- **Size / Digest:** `125,018` bytes | SHA-256: `b636ef97685c4207024c44425cbc4233babec8023529e38c4c268d3665184115`
- **Isolated Verification (`core.autocrlf=false`):** `git apply --check` and `git apply` succeeded in `scratch/rollback_v_verify`, restoring all 6 pre-R1.4-V files byte-for-byte and deleting `tests/test_iss015_v_lifecycle_hardening.py`.

## 3. Environment & Database Invariance Verification

- **Live AuraDB (`d6cee752`):** `connected=True`, `ready=True`, `uri_scheme="neo4j+s"`, `vector_index_present=True`, `vector_index_state="ONLINE"`, `fulltext_index_present=True`, `nodes=32`, `relationships=48`, `index_count=17` (zero mutations; `13` schema/mutating integration tests withheld).
- **Preserved Artifacts:** All 10 original R1.4 files under `docs/stages/stage8r/R1_4_ISS015_DATABASE_LIFECYCLE/`, all R1.1–R1.3 & `FINAL_RETRIEVAL_ACCEPTANCE/` docs, `docs/audit/`, `Oracle-Team-Repo/`, `D:\Project_new\ORACLE-Dataset`, and `.env` remain untouched.
- **Dependencies & Credentials:** `0` packages installed/upgraded; `0` credentials or `.env` passwords emitted in any deliverable, log, or API error payload.
