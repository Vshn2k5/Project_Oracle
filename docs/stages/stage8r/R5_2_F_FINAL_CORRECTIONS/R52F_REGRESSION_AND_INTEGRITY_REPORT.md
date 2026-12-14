# R5.2-F Regression Testing and Integrity Report

**Workspace:** `D:\Project_new\Project`  
**Interpreter:** `D:\Project_new\Project\.venv\Scripts\python.exe` (Python `3.13.14`, `pytest 9.1.1`)  
**Execution Scope:** Strictly offline — zero live AuraDB/Neo4j queries, zero live LLM calls, zero dependency edits, zero edits to historical artifacts or external datasets.

---

## 1. Exact Disjoint Test Suite Counts

### A. Focused R5.2-F Regression Suite (`tests/test_r5_2_f_final_corrections.py`)

Command:
```powershell
D:\Project_new\Project\.venv\Scripts\python.exe -m pytest tests/test_r5_2_f_final_corrections.py -v
```

Result (`46 collected`):
- **passed:** `46`
- **failed:** `0`
- **skipped:** `0`
- **xfailed:** `0`
- **xpassed:** `0`
- **deselected:** `0`
- **duration:** `3.54s`

Coverage breakdown:
- `33/33` standalone fixtures from `tests/fixtures/r52c_correction_fixtures.json` executed end-to-end without injecting expected statuses (`0` coverage mismatches, `0` eligibility mismatches).
- `13` unseen generalized regression tests across `R52C-L01..L05` (Greek/letter/numeric entity suffixes, `and`-isolated multi-asset conjunctions, `Ward`/`Zone`/`Sector` directional qualifiers, single-chunk multi-FY separate allocations & documented supersessions vs cumulative total gaps, mixed-polarity/hidden-evidence fallback/chunk-fallback guards, and R5.1 live-capture offline replay controls including `R51-Q01..Q09, Q17, Q18`).

### B. Full Offline Regression Suite

Command:
```powershell
D:\Project_new\Project\.venv\Scripts\python.exe -m pytest -m "not integration" -rsxXfE --tb=short -q
```

Result (`1005` total collected = `941` existing offline baseline + `46` new R5.2-F tests + `18` deselected integration tests):
- **passed:** `987`
- **failed:** `0`
- **skipped:** `0`
- **xfailed:** `0`
- **xpassed:** `0`
- **deselected:** `18` (`-m "not integration"`)
- **duration:** `103.43s`

---

## 2. Isolated Pre/Post Latency Micro-Benchmark

Measured in `scratch/r5_2_f/bench_r52f.py` (`7` timed batch iterations after warm-up across all `33` standalone fixtures running `extract_query_requirements` + `assess_evidence_coverage` offline):

| Metric | Pre-Fix Snapshot | Post-Fix Production | Delta / Ratio |
|---|---:|---:|---:|
| Median batch time (33 fixtures) | `79.724 ms` | `91.589 ms` | `+11.865 ms` (`1.1488x`) |
| Mean per-fixture latency | `2.4159 ms` | `2.7754 ms` | `+0.3595 ms/fixture` |

Sub-millisecond (`+0.36 ms/fixture`) incremental cost introduces zero material runtime regression (PERF-1 cold embedding/retrieval startup remains a separate activity).

---

## 3. Historical Artifact Invariance & Isolated Rollback Integrity

### Historical Artifacts (`46` files across `R5_1`, `R5_2`, `R5_2_C`, `R5_2_V`, `R5_3`)
- Pre-R5.2-F SHA-256 baseline recorded in `pre_r52f_hashes.json`.
- Post-R5.2-F verification: **`46 / 46` unchanged (`historical_artifact_drift_count = 0`)**.

### Surgical Reverse Patch Verification (`rollback_r5_2_f.patch`)
- Patch size: `63,751 bytes`, `1,304 lines`, SHA-256 `65b21626e6f7ab66b8297aee561e5b2f308c6493f9c03451fa3e4909ce875975`.
- Executed `git -c core.autocrlf=false apply --check` (`exit_code = 0`) and `git -c core.autocrlf=false apply` (`exit_code = 0`) against an isolated temporary directory containing post-R5.2-F copies of all 4 paths:

| File | Pre-Fix SHA-256 | Post-Fix SHA-256 | Restored SHA-256 | Verified |
|---|---|---|---|---|
| `src/retrieval/applicability.py` | `768ca8c2a53b38a2299e66867d824d37b20ca94f36f931d5d6a9434e94d75871` | `749840b12d5a9096670e15b5cb4cea2b0a25f0a687d6da7f49a7e45dd280f0dc` | `768ca8c2a53b38a2299e66867d824d37b20ca94f36f931d5d6a9434e94d75871` | `100% MATCH` |
| `src/agents/input_adapter.py` | `c4dc54cdaac19872222b53bfea60e2c75a7fb9edd148c7443945711e2a713d43` | `ff879390473a780e453676bff85d387e42cdc429a3820fac949e916ad6bf70db` | `c4dc54cdaac19872222b53bfea60e2c75a7fb9edd148c7443945711e2a713d43` | `100% MATCH` |
| `src/agents/output_validator.py` | `086eafa0bd5828b6d40ac767a4eec1ce4df443887e4e8d26034c8fff9c981826` | `4de57548e202fd0bc660b9cc2e3a0eec38215e5cc278bf17c01079c16bf0bd6b` | `086eafa0bd5828b6d40ac767a4eec1ce4df443887e4e8d26034c8fff9c981826` | `100% MATCH` |
| `tests/test_r5_2_f_final_corrections.py` | *(absent)* | `b52efc279f9a35bc824da8c2580141b06c24bc22cb122ddb9ce3729235b1b57e` | *(deleted cleanly)* | `100% MATCH` |
