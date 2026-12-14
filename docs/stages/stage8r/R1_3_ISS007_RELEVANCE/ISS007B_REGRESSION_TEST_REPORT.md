# Project Oracle — R1.3 Regression & Verification Report (`ISS-007B`)

> **Issue ID:** `ISS-007B` | **Date:** `2026-12-10`

---

## 1. Regression Suites Executed After Final Edit

| Suite / Check | Exact Command | Discovered | Selected | Executed | Passed | Failed | Skipped | Deselected / Withheld | Duration |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **New R1.3 Suite (`REL-T01`–`T45` + FP/FN)** | `.\.venv\Scripts\python.exe -m pytest tests\test_iss007b_relevance_applicability.py -v` | 34 | 34 | 34 | **34** | 0 | 0 | 0 | `3.87 s` |
| **Prerequisite R1.1 & R1.2 Suites** | `.\.venv\Scripts\python.exe -m pytest tests\test_iss006_multi_evidence.py tests\test_iss007a_scoring.py tests\test_retrieval.py -q` | 69 | 69 | 69 | **69** | 0 | 0 | 0 | `9.40 s` *(prior to R1.3)*; included in full suite below |
| **Full Safe Project Offline Suite** *(includes all 34 R1.3 + all 69 R1.1/R1.2 once)* | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -v` | 360 | 342 | 342 | **342** | 0 | 0 | 18 deselected | `92.71 s` |
| **Live Confirmed Read-Only AuraDB `d6cee752`** | `.\.venv\Scripts\python.exe -m pytest tests\integration\test_neo4j_connection.py tests\integration\test_aura_retrieval_readonly.py -v` | 5 | 5 | 5 | **5** | 0 | 0 | 13 withheld (`2` schema + `11` mutating repo) | `167.63 s` |
| **Frontend TypeScript Check** | `Set-Location D:\Project_new\Project\frontend; .\node_modules\.bin\tsc.cmd -b --noEmit` | — | — | 1 | **1 (`exit 0`)** | 0 | 0 | — | `~18 s` |

---

## 2. All 45 Scenario Outcomes (`REL-T01` through `REL-T45`)

Every scenario in `tests/test_iss007b_relevance_applicability.py` passed cleanly on isolated synthetic fixtures; `REL-T06` & `REL-T01` were additionally verified live read-only against AuraDB `d6cee752`.

- **Group A (`REL-T01`–`T05` General Relevance):** `REL-T01` relevant flood query (`success`/`adequate`), `REL-T02` OOD & weak distractor (`no_relevant_context` & `insufficient_evidence`), `REL-T03` semantic synonym (`0.81` vector, `0` keyword -> `success`), `REL-T04` technical ID `KMC-DRN-204` (`success` on match, `insufficient_evidence` on `KMC-DRN-999`), `REL-T05` valid singleton (`success`).
- **Group B (`REL-T06`–`T14` Geography & Entities):** `REL-T06` FEMA US brochure on Kochi Perandoor budget -> **`insufficient_evidence`** (offline + live AuraDB `d6cee752` verified!), `REL-T07` counterfactual Kochi budget -> **`success`**, `REL-T08` Mumbai vs Aluva -> `geographic_scope_mismatch`, `REL-T09` NDMA national guidance -> `success` (`broader_guidance_qualified_not_local_fact`), `REL-T10` Dutch research -> `success` for technical query / `background_evidence_ids` for local Ernakulam query, `REL-T11` alias `Cochin -> Kochi` -> `success`, `REL-T12` ambiguous `Zone A` -> preserved + `uncertain_applicability`, `REL-T13` missing metadata -> `uncertain_applicability` (no fabricated metadata or mismatch), `REL-T14` no geo scope -> `geographic_scope=[]` (`success`).
- **Group C (`REL-T15`–`T22` Financial & Temporal):** `REL-T15` approved -> `success`, `REL-T16` proposed only -> `approval_status_not_established_proposed_only`, `REL-T17` estimate only -> `approval_status_not_established_estimate_only`, `REL-T18` `Edappally canal` vs `Perandoor canal` -> `insufficient_evidence`, `REL-T19` `FY 2025-26` match -> `success`, `REL-T20` `FY 2020-21` vs `FY 2025-26` -> `temporal_scope_mismatch`, `REL-T21` current status with missing date -> `requested_temporal_scope_not_established`, `REL-T22` risk-only on budget query -> `requested_financial_information_missing`.
- **Group D (`REL-T23`–`T27` Policy):** `REL-T23` CRZ rules -> `success`, `REL-T24` Texas vs Kochi -> `geographic_scope_mismatch`, `REL-T25` NDMA national policy -> `success`, `REL-T26` CRZ clearance obligation without project approval -> `policy_obligation_does_not_establish_project_approval`, `REL-T27` permitting memo without jurisdiction -> `unknown_policy_applicability`.
- **Group E (`REL-T28`–`T35` Coverage & Integrity):** `REL-T28` complete multi-part -> `success`, `REL-T29` partial multi-part (`EV-I` kept, financial missing -> `partial`/`insufficient_evidence`), `REL-T30` text-only chunk (`evidence_basis="chunk_text_only"` -> `success`), `REL-T31` multi-evidence preserved, `REL-T32` conflicting polarity + monetary sums -> preserved & `conflicting_evidence`, `REL-T33` missing nonessential metadata -> `success`, `REL-T34` omitted `EV-2` under `max_evidence=1` -> excluded from coverage (`evidence_omitted_under_context_limits`), `REL-T35` quarantined `EV-CONF` -> excluded (`evidence_identity_conflict_quarantined`).
- **Group F (`REL-T36`–`T45` Runtime & Determinism):** `REL-T36` empty -> `no_relevant_context`, `REL-T37` failed vector keeps keyword (`component_degraded=True`), `REL-T38` all DB fail -> `database_unavailable`, `REL-T39` permutation invariance across all evidence orderings, `REL-T40`/`T41` FastAPI & TypeScript contract checks, `REL-T42` R1.1+R1.2 parity, `REL-T43`/`T44` unseen `Madurai Vaigai canal` counterfactual & paraphrases, `REL-T45` adversarial negated co-occurrence disclaimer rejected (`insufficient_evidence`) + explicit epistemic non-entailment limits surfaced.
