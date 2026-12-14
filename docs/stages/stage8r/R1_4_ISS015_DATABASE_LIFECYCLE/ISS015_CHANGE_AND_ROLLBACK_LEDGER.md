# PROJECT ORACLE — R1.4 CHANGE AND ROLLBACK LEDGER

## 1. File Inventory & Exact SHA-256 Digests

| Relative Path | Change Type | Pre-R1.4 SHA-256 | Post-R1.4 SHA-256 | Isolated Rollback Verified SHA-256 | Purpose |
|---|---|---|---|---|---|
| `src/config/settings.py` | Modified | `c3477053304c536cc43482dcd827c55d9df99356db51210a16bba84a573760c4` | `7c3c539a934f2dcb77c454ce7f096af0af5ff645138d39613132f21974f32e9e` | `c3477053304c536cc43482dcd827c55d9df99356db51210a16bba84a573760c4` | Bounded retry, startup deadline, cooldown settings + finite validation |
| `src/knowledge_graph/connection.py` | Modified | `1d29c66c4a70dab3b04232b4b3bf8d0ba8ff0c0615998df7fab1f69793880a7c` | `aa878b695d1fc74103c58b603f02cc49de4f5fb9a88da08bc9851271447857ee` | `1d29c66c4a70dab3b04232b4b3bf8d0ba8ff0c0615998df7fab1f69793880a7c` | `max_transaction_retry_time`, startup deadline, `RLock` state machine, `_ManagedLifecycleConnection`, `recover()`, zero probe leaks |
| `src/retrieval/entity_resolver.py` | Modified | `93a9dc0090eb220f84cf488380b54e855073ef35e2b906b52c0d3e36e0b59a18` | `b3da35a120e1451b1adb0c936a3e300cd68d8f6420d5ecd9f28b9484ce467fe0` | `93a9dc0090eb220f84cf488380b54e855073ef35e2b906b52c0d3e36e0b59a18` | Closed/cooldown guards on `refresh()`, sanitized exception logging |
| `src/api/lifespan.py` | Modified | `7e993fb947fc693d49ce0fb2c890a977abe25ca4e024a2ffe258411e6188808e` | `90a7fd9e8107d5bc7bf49cd94cdd951c8dbdbd77c60cd171c3789a38a8744617` | `7e993fb947fc693d49ce0fb2c890a977abe25ca4e024a2ffe258411e6188808e` | Skip `EntityResolver.refresh()` when DB startup failed; lazy managed connection without duplicate driver |
| `src/api/schemas.py` | Modified | `bc226adea7422e7ba71c8f69be8929931accdcbb57df1642a33ef74a9245c7e1` | `61f97813d7aab0962ebb8190c14097a7e431b5cc2497863db12194c37a99ba78` | `bc226adea7422e7ba71c8f69be8929931accdcbb57df1642a33ef74a9245c7e1` | Optional `lifecycle_state` field on `ReadyResponse` |
| `src/api/routes/health.py` | Modified | `e18aaedee3176b178810a55421b5f2950bc7032851c9defd21d35cb515986c8c` | `d27f94f6505408fb04d79e282382a4bb4ac1e66e4ef17318420ba5327dc5a5ab` | `e18aaedee3176b178810a55421b5f2950bc7032851c9defd21d35cb515986c8c` | Populate `lifecycle_state` and explicit missing-embedder message on `/ready` |
| `tests/test_iss015_database_lifecycle.py` | Created | `ABSENT` | `c102a63f1f0ecbd0554718be3878ace749a2d26d1eedf93e008364e23580147c` | `DELETED` | R1.4 `DBL-T01..T44` + Phase L test suite (`22` test functions) |

## 2. Rollback Artifact & Verification Command

- **Reverse Patch:** `docs/stages/stage8r/R1_4_ISS015_DATABASE_LIFECYCLE/rollback_r1_4.patch`
- **Size / Digest:** `70,183` bytes | SHA-256: `994ab0915cc960aebc527fab8516690228061367af6cf50410809a1911975296`
- **Isolated Sandbox Check (`core.autocrlf=false`):** `git apply --check` passed; `git apply` restored all `6` pre-existing files to exact pre-R1.4 SHA-256 hashes and deleted `tests/test_iss015_database_lifecycle.py`.
- **Untouched Areas:** All prior `docs/audit/`, `docs/stages/stage8r/R1_*`, `FINAL_RETRIEVAL_ACCEPTANCE/`, `Oracle-Team-Repo/`, `D:\Project_new\ORACLE-Dataset`, and `.env` remained untouched.
