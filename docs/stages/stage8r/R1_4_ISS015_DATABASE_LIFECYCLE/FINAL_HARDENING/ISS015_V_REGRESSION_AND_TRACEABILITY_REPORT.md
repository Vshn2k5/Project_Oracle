# PROJECT ORACLE — R1.4-V REGRESSION & ORIGINAL TRACEABILITY REPORT

## 1. Distinct Post-Final-Edit Verification Totals (No Double-Counting)

Each test execution below reports exact post-final-edit pass counts for its distinct scope:

| Run Scope | Command | Passed | Failed | Deselected / Withheld | Duration |
|---|---|---:|---:|---:|---:|
| R1.4-V Hardening + R1.4 Core (`tests/test_iss015_v_lifecycle_hardening.py` + `tests/test_iss015_database_lifecycle.py`) | `.\.venv\Scripts\python.exe -m pytest tests/test_iss015_v_lifecycle_hardening.py tests/test_iss015_database_lifecycle.py -v` | **43** (`21` R1.4-V + `22` R1.4) | 0 | 0 | `15.15s` |
| Targeted Lifecycle / Settings / Stage 8 & 8.1 API Suite (6 files) | `.\.venv\Scripts\python.exe -m pytest tests/test_iss015_v_lifecycle_hardening.py tests/test_iss015_database_lifecycle.py tests/test_connection_lifecycle.py tests/test_settings.py tests/test_stage8_retrieval_and_api.py tests/test_stage8_1_backend_and_launcher.py -q` | **80** | 0 | 0 | `21.92s` |
| Stage 8R Retrieval / Scoring / Applicability / Closure Suite (5 files) | `.\.venv\Scripts\python.exe -m pytest tests/test_iss006_multi_evidence.py tests/test_iss007a_scoring.py tests/test_iss007b_relevance_applicability.py tests/test_final_retrieval_acceptance.py tests/test_supplementary_closure.py -q` | **108** | 0 | 0 | `6.25s` |
| **Full Confirmed-Safe Offline Suite** (`562` discovered tests) | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **544** | 0 | `18` integration tests deselected | `42.78s` |
| **Live Read-Only AuraDB `d6cee752` Integration Suite** | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_neo4j_connection.py tests/integration/test_aura_retrieval_readonly.py -v` | **5** | 0 | **13** schema/mutating tests withheld (`11` repository + `2` schema) | `35.42s` |
| Frontend Retrieval Status Utility | `node --test frontend/src/utils/evidenceCoverage.test.mjs` | **16** | 0 | 0 | `0.27s` |
| Frontend TypeScript Check | `.\frontend\node_modules\.bin\tsc.cmd -p frontend\tsconfig.app.json --noEmit` | **Exit 0** | 0 | 0 | — |

---

## 2. Genuine Phase L Defective-Variant Fault-Detection Experiments (`DBL-R09`)

`test_phase_l_defective_variants_reliably_detected` executes the independent invariant checker `_verify_lifecycle_invariants_against_double` against:
- **Control (Actual R1.4-V Production Code):** **PASS**
- **6 Isolated Defective Variants (`AssertionError` confirmed raised for all 6 without modifying production source):**
  1. `refresh_on_failed_startup` (`EntityResolver.refresh()` invoked during failed startup) -> **CAUGHT (`AssertionError`)**
  2. `excessive_retries` (connect verification attempts exceeding `neo4j_connect_retries + 1`) -> **CAUGHT (`AssertionError`)**
  3. `duplicate_startup_driver` (>1 driver created on degraded startup) -> **CAUGHT (`AssertionError`)**
  4. `leaked_driver` (no-op `shutdown()` leaving drivers open) -> **CAUGHT (`AssertionError`)**
  5. `false_ready_on_outage` (health check returning `ready=True` while DB is unreachable) -> **CAUGHT (`AssertionError`)**
  6. `empty_instead_of_db_unavailable` (retrieval masking DB outage as `no_relevant_context` / `insufficient_evidence`) -> **CAUGHT (`AssertionError`)**

Note: Unpromoted health probe leak detection (`DBL-R05`) is also directly proven via `test_dbl_r05_exceptional_health_probe_cleanup_across_all_failure_modes`.

---

## 3. Original R1.4 `DBL-T01`–`DBL-T44` Traceability Mapping

Note on ID Reconciliation (`DBL-R09`): Original prompt scenario IDs `DBL-T01`–`DBL-T44` are mapped cleanly below to actual executed test functions across `tests/test_iss015_database_lifecycle.py`, `tests/test_iss015_v_lifecycle_hardening.py`, `tests/test_connection_lifecycle.py`, `tests/test_settings.py`, `tests/test_stage8_retrieval_and_api.py`, `tests/test_iss006_multi_evidence.py`, `tests/integration/test_aura_retrieval_readonly.py`, and frontend tests.

| Original Scenario ID | Original Prompt Requirement | Actual Verified Test Function(s) | Status |
|---|---|---|---|
| DBL-T01 | Healthy database startup | `test_dbl_t08_healthy_startup_warms_entity_catalog_once`, `test_dbl_r02_healthy_startup_uses_managed_proxy_and_original_consumers_recover` | PASS |
| DBL-T02 | Connection-refused startup | `test_dbl_t07_s16_reproduction_real_unbound_port_degraded_startup_bounded` | PASS |
| DBL-T03 | Controlled slow or non-responsive endpoint | `test_dbl_r04_controlled_non_responsive_tcp_endpoint_bounded_and_cleaned` | PASS |
| DBL-T04 | Database driver construction failure | `test_dbl_t03_partial_driver_init_closes_leaked_driver_on_later_error`, `test_dbl_r05_exceptional_health_probe_cleanup_across_all_failure_modes` | PASS |
| DBL-T05 | Connectivity verification failure | `test_dbl_t14_t15_degraded_startup_no_duplicate_driver_and_sanitized_errors` | PASS |
| DBL-T06 | Authentication or permanent configuration failure | `test_dbl_t06_auth_error_fails_fast_and_scrubs_secrets`, `test_dbl_r06_connectivity_and_auth_errors_degrade_and_classify_accurately` | PASS |
| DBL-T07 | Resolver refresh skipped after failed startup | `test_dbl_t07_s16_reproduction_real_unbound_port_degraded_startup_bounded`, `test_phase_l_fault_detection_catches_six_defect_classes` | PASS |
| DBL-T08 | Resolver refresh executed appropriately after healthy startup | `test_dbl_t08_healthy_startup_warms_entity_catalog_once` | PASS |
| DBL-T09 | Bounded connection retry count | `test_verify_connectivity_retries_transient_error_then_succeeds` (`test_connection_lifecycle.py`), `test_phase_l_defective_variants_reliably_detected` | PASS |
| DBL-T10 | Bounded backoff behavior | `test_verify_connectivity_retries_transient_error_then_succeeds`, `test_dbl_t05_verify_connectivity_respects_startup_deadline` | PASS |
| DBL-T11 | Supported timeout configuration | `test_dbl_t01_driver_receives_bounded_max_transaction_retry_time`, `test_driver_configured_with_pool_and_timeouts` | PASS |
| DBL-T12 | Invalid timeout configuration | `test_dbl_t04_settings_validation_and_env_overrides`, `test_invalid_llm_timeout_raises_configuration_error` | PASS |
| DBL-T13 | No unintended nested retry multiplication | `test_dbl_t07_s16_reproduction_real_unbound_port_degraded_startup_bounded`, `test_dbl_t25_t26_t28_t29_t30_t31_outage_cooldown_and_transparent_recovery` | PASS |
| DBL-T14 | Transaction retry behavior independently verified | `test_dbl_t02_real_socket_execute_read_bounded_by_max_transaction_retry_time` | PASS |
| DBL-T15 | Startup deadline behavior | `test_dbl_t05_verify_connectivity_respects_startup_deadline`, `test_dbl_r04_controlled_non_responsive_tcp_endpoint_bounded_and_cleaned` | PASS |
| DBL-T16 | No orphaned worker or connection after timeout handling | `test_dbl_r04_controlled_non_responsive_tcp_endpoint_bounded_and_cleaned` (`assert not worker.is_alive()`), `test_dbl_t14_t15_degraded_startup_no_duplicate_driver_and_sanitized_errors` | PASS |
| DBL-T17 | Healthy readiness response | `test_dbl_t17_to_t24_endpoints_across_health_states` | PASS |
| DBL-T18 | Degraded readiness returns HTTP 503 | `test_dbl_t17_to_t24_endpoints_across_health_states`, `test_degraded_database_returns_503_without_leaking_credentials` | PASS |
| DBL-T19 | Liveness remains responsive under database failure | `test_dbl_t17_to_t24_endpoints_across_health_states`, `test_dbl_r03_cooldown_coalescing_concurrent_single_flight_and_nonblocking_overlap` | PASS |
| DBL-T20 | System-status diagnostics accurately represent degradation | `test_dbl_t17_to_t24_endpoints_across_health_states`, `test_dbl_t10_both_neo4j_and_embedder_fail_degrades_cleanly` | PASS |
| DBL-T21 | Partial initialization failure | `test_dbl_t09_embedder_failure_returns_503_ready_and_cleans_up_db`, `test_dbl_t17_to_t24_endpoints_across_health_states` (`DBL-T24`) | PASS |
| DBL-T22 | Database disconnect after healthy startup | `test_dbl_t27_t29_t32_mid_run_outage_and_cooldown_expiry_auto_recovery`, `test_dbl_r02_healthy_startup_uses_managed_proxy_and_original_consumers_recover` | PASS |
| DBL-T23 | Recovery succeeds | `test_dbl_r02_healthy_startup_uses_managed_proxy_and_original_consumers_recover`, `test_dbl_t25_t26_t28_t29_t30_t31_outage_cooldown_and_transparent_recovery` | PASS |
| DBL-T24 | Recovery fails within bounded policy | `test_dbl_r03_cooldown_coalescing_concurrent_single_flight_and_nonblocking_overlap`, `test_dbl_t25_t26_t28_t29_t30_t31_outage_cooldown_and_transparent_recovery` | PASS |
| DBL-T25 | Resolver refresh failure during recovery | `test_dbl_r07_resolver_freshness_across_outage_and_epoch_recovery` | PASS |
| DBL-T26 | Concurrent degraded requests | `test_dbl_t35_t36_concurrent_degraded_requests_and_ready_probes_leak_zero_drivers` | PASS |
| DBL-T27 | Concurrent recovery attempts | `test_dbl_r03_cooldown_coalescing_concurrent_single_flight_and_nonblocking_overlap`, `test_dbl_r01_overlapping_threads_stale_failure_does_not_degrade_recovered_manager` | PASS |
| DBL-T28 | Single valid driver ownership | `test_dbl_t34_concurrent_healthy_startup_single_driver`, `test_lifecycle_manager_reuses_single_driver_and_reports_readiness` | PASS |
| DBL-T29 | Cleanup after failed initialization | `test_dbl_t03_partial_driver_init_closes_leaked_driver_on_later_error`, `test_dbl_r05_exceptional_health_probe_cleanup_across_all_failure_modes` | PASS |
| DBL-T30 | Healthy shutdown | `test_dbl_t08_healthy_startup_warms_entity_catalog_once`, `test_endpoints_happy_path_and_cors` | PASS |
| DBL-T31 | Degraded shutdown | `test_dbl_t07_s16_reproduction_real_unbound_port_degraded_startup_bounded` | PASS |
| DBL-T32 | Shutdown during recovery | `test_dbl_t37_to_t43_shutdown_race_restart_and_error_classification`, `test_dbl_r05_exceptional_health_probe_cleanup_across_all_failure_modes` | PASS |
| DBL-T33 | Repeated startup and shutdown cycles | `test_dbl_t37_to_t43_shutdown_race_restart_and_error_classification` | PASS |
| DBL-T34 | Database-unavailable retrieval outcome | `test_dbl_t25_t26_t28_t29_t30_t31_outage_cooldown_and_transparent_recovery`, `test_database_unavailable_status_when_all_retrievers_fail` | PASS |
| DBL-T35 | Failed retrieval distinguished from successful empty retrieval | `test_dbl_t25_t26_t28_t29_t30_t31_outage_cooldown_and_transparent_recovery`, `test_phase_l_defective_variants_reliably_detected` | PASS |
| DBL-T36 | Conservative conclusion-readiness behavior | `test_dbl_t44_degraded_search_response_contract_compatibility` | PASS |
| DBL-T37 | Existing healthy retrieval regression preservation | `test_iss007a_scoring.py`, `test_iss007b_relevance_applicability.py`, `test_final_retrieval_acceptance.py` (`108` Stage 8R tests pass) | PASS |
| DBL-T38 | Existing multi-evidence and provenance preservation | `test_iss006_multi_evidence.py`, `test_supplementary_closure.py` | PASS |
| DBL-T39 | Existing frontend status-contract compatibility | `frontend/src/utils/evidenceCoverage.test.mjs` (`16` passed) + `test_dbl_t44_degraded_search_response_contract_compatibility` | PASS |
| DBL-T40 | Sanitized failure messages without credential exposure | `test_dbl_t06`, `test_dbl_t11_t12_t13`, `test_dbl_t14_t15`, `test_dbl_t33`, `test_degraded_database_returns_503_without_leaking_credentials` | PASS |
| DBL-T41 | Confirmed safe live read-only compatibility | `tests/integration/test_neo4j_connection.py`, `tests/integration/test_aura_retrieval_readonly.py` (`5` passed) | PASS |
| DBL-T42 | No schema initialization or unauthorized database mutation | `test_dbl_t16_schema_mutations_never_invoked_on_startup_or_ready` + live AuraDB `32` nodes / `48` rels invariance check | PASS |
| DBL-T43 | Surgical rollback verification | Isolated sandbox `git apply --check` + `git apply` on `rollback_r1_4_v.patch` (and original `rollback_r1_4.patch`) | PASS |
| DBL-T44 | Existing developer work and dependency preservation | Zero added packages, untouched `Oracle-Team-Repo` / `ORACLE-Dataset` / Stage 8R docs / original R1.4 deliverables; `544` offline tests pass | PASS |
