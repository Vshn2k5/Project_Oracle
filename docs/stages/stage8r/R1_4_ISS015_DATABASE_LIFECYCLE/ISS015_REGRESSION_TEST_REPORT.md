# PROJECT ORACLE — ISS-015 REGRESSION TEST REPORT

## 1. Execution Summary (Post-Final Edit)

| Suite / Command | Scope | Result | Timing | Withheld / Notes |
|---|---|---|---|---|
| `.\.venv\Scripts\python.exe -m pytest tests/test_iss015_database_lifecycle.py tests/test_connection_lifecycle.py tests/test_settings.py tests/test_stage8_retrieval_and_api.py tests/test_stage8_1_backend_and_launcher.py -v` | R1.4 `DBL-T01..T44`, Phase L fault traps, lifecycle, settings, Stage 8/8.1 API & launcher | **59 passed, 0 failed** | `18.59s` | Includes real unbound local TCP socket tests (`test_dbl_t02`, `test_dbl_t07`) |
| `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | Complete confirmed-safe offline backend suite | **523 passed, 18 deselected** | `61.85s` | Zero failures, zero skipped |
| `.\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_aura_retrieval_readonly.py -v` | Live read-only connectivity & GraphRAG retrieval against AuraDB `d6cee752` | **5 passed, 0 failed** | `57.78s` | Zero mutations; 13 schema/mutating integration tests explicitly withheld |
| `node --test frontend/src/utils/evidenceCoverage.test.mjs` | Frontend conservative status & page sentinel utility | **16 passed, 0 failed** | `0.70s` | Preserved intact |
| `.\frontend\node_modules\.bin\tsc.cmd -p frontend\tsconfig.app.json --noEmit` | Frontend TypeScript compilation | **Exit 0 (`TSC_OK`)** | `18s` | Zero type errors |

## 2. Phase L Defective Test-Double Fault Detection (`test_phase_l_fault_detection_catches_six_defect_classes`)

Verified six explicit regression traps in `tests/test_iss015_database_lifecycle.py`:
1. Unwanted `EntityResolver.refresh()` call during failed startup (`assert calls["refresh"] == 0`).
2. False `ready=True` on failed DB (`/api/v1/ready` must return HTTP `503` and `ready=False`).
3. Startup retries exceeding `neo4j_connect_retries + 1` (`assert startup_verifies <= neo4j_connect_retries + 1`).
4. Duplicate driver creation on degraded startup (`assert state["drivers_created"] == 2` across 1 degraded `build_app_state` + 1 `/ready` probe).
5. Unclosed/leaked driver handles (`assert state["drivers_closed"] == state["drivers_created"]`).
6. Misclassifying database outages as `no_relevant_context` instead of `database_unavailable` and `service_degraded_do_not_conclude`.
