# Project Oracle — R5.2 Known Defects and Blocking Acceptance Gates

## 1. Policy on Live R5.1 Anomalies in R5.2

Stage R5.2 strictly prohibits modifying retrieval logic or applicability thresholds inside `src/`. Therefore, the 4 over-permissive contextual applicability anomalies surfaced in R5.1 (`R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17`) are captured verbatim, registered as blocking defects (`R52-DEF-001` through `R52-DEF-004`), and verified as **`@pytest.mark.xfail(strict=True)`** in `tests/test_r5_2_controlled_agent_fixtures.py` (`test_r51_over_permissive_applicability_defects_strict_xfail`).

---

## 2. Blocking Defect Register

| Defect ID | R5.1 Sample | Specialist Role | Observed Captured Behavior | Required Domain Behavior | Severity | Progression Impact | Paired Positive Control | Held-Out Paraphrase |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| **R52-DEF-001** | `R51-Q07` | `risk_analysis` | `coverage_status="adequate"`, `ready_for_synthesis` on Kochi monsoon rainfall query using generic US flood safety text | `insufficient` / `scope_mismatch` until Kochi rainfall records are ingested | High | **BLOCKING** for domain claims | `R52-POS-Q07` (PASS) | `R52-PARA-Q07` (PASS) |
| **R52-DEF-002** | `R51-Q08` | `infrastructure_planning` | `coverage_status="adequate"`, `ready_for_synthesis` on Kochi storm drains hydraulic capacity query despite zero hydraulic figures | `insufficient` / `partial` withholding missing cumec/drain metrics | High | **BLOCKING** for domain claims | `R52-POS-Q08` (PASS) | `R52-PARA-Q08` (PASS) |
| **R52-DEF-003** | `R51-Q09` | `mitigation_preparedness` | `coverage_status="adequate"`, `ready_for_synthesis` on Kochi emergency flood shelter locations despite zero shelter inventory | `insufficient` / `scope_mismatch` | High | **BLOCKING** for domain claims | `R52-POS-Q09` (PASS) | `R52-PARA-Q09` (PASS) |
| **R52-DEF-004** | `R51-Q17` | `risk_analysis` | `coverage_status="adequate"`, `ready_for_synthesis` on nonexistent `'Atlantis nuclear shelter flood risk'` | `insufficient` (`missing_requirements`: unknown target entity) | Critical | **BLOCKING** for retrieval applicability closure | `R52-POS-Q17` (`R51-Q01`, PASS) | `R52-PARA-Q17` (PASS) |

---

## 3. Strict Verification Semantics

- All 4 defect tests (`R52-DEF-001`..`004`) currently execute offline replay via `replay_r51_capture_offline()` and fail strictly on `assert replay.recomputed_coverage.coverage_status in ("insufficient", "scope_mismatch")`, confirming **4 xfailed / 0 xpassed** in `pytest`.
- When upstream applicability is hardened in a dedicated remediation stage, those 4 tests will turn `XPASS` (causing strict `xfail` failure until reclassified from `known_defect_blocker` to `replayable_now`).
- All 4 Paired Positive Controls (`R52-POS-Q07`, `Q08`, `Q09`, `Q17`) and all 4 Held-Out Paraphrase Controls (`R52-PARA-Q07`, `Q08`, `Q09`, `Q17`) pass cleanly today.
