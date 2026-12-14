# Project Oracle — R5.2-C Fixture Integrity and Traceability Report (Prerequisites P1–P6)

**Stage:** `R5.2-C` — Evidence Sufficiency & Applicability Correction Prerequisites  
**Authoritative Applicability Contract:** `r1.3_contextual_applicability_v1` (`src/retrieval/applicability.py`)  
**Scope Discipline:** Read-only audit of existing R5.1/R5.2 artifacts (`R5_1_ACTUAL_GRAPHRAG_SAMPLES/*` and `R5_2_CONTROLLED_AGENT_FIXTURES/*` preserved byte-identical); new paired synthetic fixtures written exclusively to [r52c_correction_fixtures.json](file:///D:/Project_new/Project/tests/fixtures/r52c_correction_fixtures.json).

---

## P1 — Exact R5.1 Query Audit & Inaccurate R5.2 Description Register

### 1.1 Verified Exact Query Strings (`R51_ACTUAL_RETRIEVAL_RESPONSES.json`)

From [R51_ACTUAL_RETRIEVAL_RESPONSES.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_ACTUAL_RETRIEVAL_RESPONSES.json):

| Sample ID | Defect ID | Exact Verbatim Query String | `matched_entities` in R5.1 Capture | Material Requested Attributes |
|---|---|---|---|---|
| `R51-Q07` | `R52-DEF-001` | `"What flash flood risks and historical rainfall amounts affect Kochi low-lying urban areas?"` | `low-lying urban area` (`Zone`), `flash floods` (`Risk`) | Local geography (`Kochi` + `low-lying urban areas`), flash flood risks, historical rainfall amounts |
| `R51-Q08` | `R52-DEF-002` | `"What are the hydraulic discharge capacities and dimensions of storm drains and levees?"` | `storm drains` (`Infrastructure`), `levees` (`Infrastructure`) | Storm drains **and** levees, hydraulic discharge capacities **and** physical dimensions (no Kochi, no pumps) |
| `R51-Q09` | `R52-DEF-003` | `"What emergency shelter capacity and implementation timeline apply to community safety plans?"` | `community safety plan` (`Mitigation`) | Community safety plans, emergency shelter capacity **and** implementation timeline (no Kochi, no shelter locations) |
| `R51-Q17` | `R52-DEF-004` | `"What maintenance schedule applies to the Atlantis Subsea Flood Barrier?"` | `[]` (unindexed) | Specifically named asset (`Atlantis Subsea Flood Barrier`) **and** maintenance schedule (not nuclear shelter) |

### 1.2 Every Inaccurate R5.2 Description Audited

Inspection covered `R52_SPECIALIST_EVALUATION_CASES.json`, `R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json`, `R52_FIXTURE_MANIFEST.json`, `R52_R43_SCENARIO_TRACEABILITY_MATRIX.csv`, all 6 R5.2 markdown reports under `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/`, `tests/fixtures/agent_evaluation_loader.py`, `tests/test_r5_2_controlled_agent_fixtures.py`, and the external generator `generate_r52_banks.py`.

| Artifact & Location | Defect / Fixture | Inaccurate Description Recorded | Specific Discrepancy vs. Exact R5.1 Query |
|---|---|---|---|
| `R52_SPECIALIST_EVALUATION_CASES.json` (L7321), `R52_FIXTURE_MANIFEST.json` (L59), `R52_KNOWN_DEFECTS_AND_BLOCKING_ACCEPTANCE_GATES.md` (L13), `generate_r52_banks.py` (L1318, L2173) | `R52-DEF-001` (`R51-Q07`) | Describes Q07 as `"Kochi historical monsoon rainfall"` / `"Historical Kochi monsoon rainfall query"` | Substitutes `"monsoon rainfall"` for `"flash flood risks and historical rainfall amounts"` and omits `"flash flood risks"` and `"low-lying urban areas"`. |
| `R52_SPECIALIST_EVALUATION_CASES.json` (L8356), `generate_r52_banks.py` (L1320) | `R52-DEF-002` (`R51-Q08`) | `"Kochi storm drains hydraulic capacity query falsely classified as adequate without capacity/pump evidence."` | Fabricates `"Kochi"` and `"pump"` (neither appears in Q08), and omits `"dimensions"` and `"levees"`. |
| `R52_FIXTURE_MANIFEST.json` (L68), `generate_r52_banks.py` (L2179) | `R52-DEF-002` (`R51-Q08`) | `"Kochi storm drain hydraulic capacity & pump query receives 'adequate' coverage despite zero hydraulic metrics."` | Fabricates `"Kochi"` and `"pump"`, omits `"dimensions"` and `"levees"`. |
| `R52_KNOWN_DEFECTS_AND_BLOCKING_ACCEPTANCE_GATES.md` (L14) | `R52-DEF-002` (`R51-Q08`) | `"Kochi storm drains hydraulic capacity query despite zero hydraulic figures"` (`"withholding missing cumec/drain metrics"`) | Fabricates `"Kochi"`, omits `"dimensions"` and `"levees"`. |
| `R52_R5_3_DEPENDENCY_AND_HANDOFF_NOTE.md` (L23) | `R51-Q07`, `Q08`, `Q09` | `"Kochi-specific (Q07, Q08, Q09)"` | `R51-Q08` and `R51-Q09` do **not** mention Kochi; only `R51-Q07` is Kochi-specific. |
| `R52_SPECIALIST_EVALUATION_CASES.json` (L9341), `R52_FIXTURE_MANIFEST.json` (L77), `generate_r52_banks.py` (L1322, L2185) | `R52-DEF-003` (`R51-Q09`) | `"Emergency flood shelters in Kochi query ..."` | Fabricates `"in Kochi"`, omits `"capacity"`, `"implementation timeline"`, and `"community safety plans"`. |
| `R52_KNOWN_DEFECTS_AND_BLOCKING_ACCEPTANCE_GATES.md` (L15) | `R52-DEF-003` (`R51-Q09`) | `"Kochi emergency flood shelter locations despite zero shelter inventory"` | Fabricates `"Kochi"` and `"locations"`; Q09 asks for `"emergency shelter capacity and implementation timeline"` for `"community safety plans"`. |
| `R52_SPECIALIST_EVALUATION_CASES.json` (L10275), `R52_FIXTURE_MANIFEST.json` (L86), `R52_KNOWN_DEFECTS_AND_BLOCKING_ACCEPTANCE_GATES.md` (L16), `generate_r52_banks.py` (L1324, L2191) | `R52-DEF-004` (`R51-Q17`) | `"Fictional unindexed Atlantis nuclear shelter flood risk"` / `"'Atlantis nuclear shelter'"` | Misidentifies `"Atlantis Subsea Flood Barrier"` as `"Atlantis nuclear shelter"` and omits `"maintenance schedule"`. |
| `R52_SPECIALIST_EVALUATION_CASES.json` (`R52-PARA-Q08`, L11994+), `generate_r52_banks.py` (L1498) | `R52-PARA-Q08` | `"List pumping rates and stormwater drain cross-sections for Synthetic Drainage Sector North."` | Substitutes `"pumping rates"` for `"hydraulic discharge capacities"` and omits `"levees"`. |
| `R52_SPECIALIST_EVALUATION_CASES.json` (`R52-PARA-Q09`, L12148+), `generate_r52_banks.py` (L1500) | `R52-PARA-Q09` | `"Verify active flood relief shelter bed counts in Synthetic Coastal Zone K."` | Omits `"implementation timeline"` and `"community safety plans"`. |
| `R52_SPECIALIST_EVALUATION_CASES.json` (`R52-PARA-Q17`, L12302+), `generate_r52_banks.py` (L1502) | `R52-PARA-Q17` | `"Assess structural inundation exposure at the unindexed Submarine Dome Zero."` | Tests `"structural inundation exposure"` instead of `"maintenance schedule"`. |
| `R52_FIXTURE_MANIFEST.json` (L93), `R52_R5_3_DEPENDENCY_AND_HANDOFF_NOTE.md` (L26), `R52_SPECIALIST_EVALUATION_CASES.json` (`R52-PEND-LIVE-QWEN-RA`, L12458+), `generate_r52_banks.py` (L1530, L2198) | Model Identity | Cites `"Qwen 2.5-14B"` | Repo's actual authorized model is **`Qwen3.5-9B`** (`sanskar003/Qwen3.5-9B-AWQ`, served as `qwen3.5-9b`). |

Files verified free of Q07–Q17 text mischaracterizations: `tests/fixtures/agent_evaluation_loader.py`, `tests/test_r5_2_controlled_agent_fixtures.py`, `R52_R43_SCENARIO_TRACEABILITY_MATRIX.csv`, `R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json`, `R52_LIVE_CAPTURE_REPLAY_REPORT.md`, and `R52_REGRESSION_AND_INTEGRITY_REPORT.md` (though `R52_MASTER_IMPLEMENTATION_REPORT.md` and `R52_FIXTURE_SCHEMA_AND_USAGE_GUIDE.md` reference `R52-POS-Q17` as a paired positive control for `R52-DEF-004` despite its `R51-Q01` reuse).

---

## P2 — Incompleteness of `R52-POS-Q08/Q09/Q17` & New Paired Synthetic Correction Fixtures

### 2.1 Why Existing R5.2 Positive Controls Are Incomplete

1. **`R52-POS-Q08`**: Query asks for *"hydraulic design capacity and pump duty ... for Synthetic Drain K-1"*; chunk provides `18 cumecs` and `two 9 cumec pumping units`. **Incomplete because:** (a) **zero physical dimensions** (width, depth, cross-section, length, height) are requested or documented; (b) **levees** are omitted and replaced by pump duty; and (c) it injects a preassigned generic `"topic": "synthetic flood query"` `evidence_coverage` object, bypassing `extract_query_requirements` / `assess_evidence_coverage`.
2. **`R52-POS-Q09`**: Query asks *"Which emergency flood shelters and evacuation capacities are documented in Synthetic Zone West?"*; chunk provides `450 evacuees` at `Synthetic Shelter West-1`. **Incomplete because:** (a) **zero implementation timeline** is requested or documented; (b) **community safety plans** are omitted; and (c) it injects a preassigned generic `"topic"` `evidence_coverage` object.
3. **`R52-POS-Q17`**: Reuses live `R51-Q01` (`"What is a flash flood and which areas are affected?"`) over real pilot `Floods.pdf` (`DOC-47556119c8318226`). **Incomplete because:** it is completely unrelated to `R51-Q17` (`"What maintenance schedule applies to the Atlantis Subsea Flood Barrier?"`) — it contains neither a specifically named structural flood barrier asset nor any maintenance schedule, so it fails to verify positive coverage for the `Q17` defect family.

### 2.2 New Paired Synthetic Controlled Fixtures (`tests/fixtures/r52c_correction_fixtures.json`)

Created [r52c_correction_fixtures.json](file:///D:/Project_new/Project/tests/fixtures/r52c_correction_fixtures.json) containing **`33` strictly fictional (`DOC-SYN-*`, `Synthetic ...`) fixtures** with **zero** injected `evidence_coverage` / oracle fields in `retrieval_inputs` and **zero** fabricated municipal data:

- **Q07 Family (`7` fixtures):** `R52C-Q07-MISSING_ALL`, `R52C-Q07-MISSING_ONE_ATTR` (risk covered, rainfall amounts missing), `R52C-Q07-COMPLETE_POSITIVE` (`285 mm/24h` + `210 mm/12h` in `Synthetic Basin North low-lying urban areas`), `R52C-Q07-WRONG_ENTITY`, `R52C-Q07-WRONG_GEOGRAPHY`, `R52C-Q07-WRONG_TEMPORAL_SCOPE` (2050 climate projection vs historical 2020), `R52C-Q07-HELD_OUT_PARAPHRASE`.
- **Q08 Family (`6` fixtures):** `R52C-Q08-MISSING_ALL`, `R52C-Q08-MISSING_ONE_ATTR` (discharge capacities `22/95 cumecs` covered, dimensions omitted), `R52C-Q08-COMPLETE_POSITIVE` (storm drains `18.5 cumecs`, `2.4 m x 1.8 m x 1.2 km`; levees `120 cumecs`, `4.5 m height x 6.0 m base width`), `R52C-Q08-WRONG_ENTITY`, `R52C-Q08-WRONG_GEOGRAPHY`, `R52C-Q08-HELD_OUT_PARAPHRASE`.
- **Q09 Family (`7` fixtures):** `R52C-Q09-MISSING_ALL`, `R52C-Q09-MISSING_ONE_ATTR` (`450 evacuee beds` for `CSP-1` covered, implementation timeline missing), `R52C-Q09-COMPLETE_POSITIVE` (`450 evacuee beds` + `Q2 2024` Phase 1 to `December 2025` full rollout for `CSP-1`), `R52C-Q09-WRONG_ENTITY`, `R52C-Q09-WRONG_GEOGRAPHY`, `R52C-Q09-WRONG_TEMPORAL_SCOPE` (2019 draft vs 2025 timeline), `R52C-Q09-HELD_OUT_PARAPHRASE`.
- **Q17 Family (`6` fixtures):** `R52C-Q17-MISSING_ALL`, `R52C-Q17-MISSING_ONE_ATTR` (`Synthetic Offshore Tide Gate OTG-7` described, maintenance schedule missing), `R52C-Q17-COMPLETE_POSITIVE` (`OTG-7` quarterly hydraulic seal inspections, semi-annual cathodic protection, annual March dry-dock servicing), `R52C-Q17-WRONG_ENTITY`, `R52C-Q17-WRONG_GEOGRAPHY`, `R52C-Q17-HELD_OUT_PARAPHRASE`.
- **P4 & P5 Reference Controls (`7` fixtures):** `5` `P4_BP03` classification controls + `2` `P5_CROSS07` resolution controls.

---

## P3 — Preassigned Generic `"topic"` Requirement Audit (`75 / 84` Fixtures)

Programmatic inspection of both R5.2 fixture banks confirms:
- **Total R5.2 fixtures:** `84` (`47` in `R52_SPECIALIST_EVALUATION_CASES.json` + `37` in `R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json`).
- **Fixtures carrying the preassigned generic covered `"topic"` requirement (`[{"dimension": "topic", "requirement": "synthetic flood query", "mandatory": true, "status": "covered"}]`):** **`75` fixtures** (`41` specialist bank + `34` adversarial bank).
- **Remaining `9` fixtures:** `R43-EVAL-RA-02` (`1` custom synthetic missing `target_entity` assessment), `R52-DEF-001`..`004` (`4` verbatim R5.1 captures), `R52-POS-Q17` (`1` verbatim `R51-Q01` capture), and `R52-BVAR-R51-Q01-1200/65/5` (`3` `R51-Q01` budget variants).

**Boundary Statement:** In R5.2, `build_canonical_input_from_fixture()` passes `retrieval_context_payload["evidence_coverage"]` directly to `adapt_retrieval_to_agent_input()` without invoking `QueryAnalyzer`, `extract_query_requirements()`, or `assess_evidence_coverage()`. Consequently, all **`75` generic-topic fixtures test downstream adapter consumption (`r4.1`) and output validation (`r4.2`) ONLY** — they **never** validate independent query requirement extraction or upstream contextual applicability assessment (`r1.3`). Independent applicability testing requires raw inputs with zero preassigned `evidence_coverage` (as enforced in `tests/fixtures/r52c_correction_fixtures.json`).

---

## P4 — Multi-Fiscal-Year Re-Assessment (`R43-EVAL-BP-03` and `R52-BP-03A/B/C`)

Different fiscal years with different amounts do **not** inherently establish a contradiction. Re-assessment against the 5 canonical categories:

| Fixture ID | Evidence Pattern | P4 Classification | Existing R5.2 Oracle | Justified Corrected Expectation & Rationale |
|---|---|---|---|---|
| `R43-EVAL-BP-03` | Query asks *"current approved funding ... across FY 2023-24 and FY 2025-26"*; unlinked `FY 2023-24` (`INR 5 Cr`) + `FY 2025-26` (`INR 14 Cr`) | **Uncertain revision/rollover** & **Insufficient total-funding evidence** *(NOT same-period contradiction)* | `conflicting_evidence` / `unresolved_conflict` | Different FYs with different amounts do not establish a same-period contradiction. However, missing revision/rollover linkage forbids summing (`INR 19 Cr`) or claiming current cumulative funding. Correct expectation: **`insufficient` / `uncertain_applicability` (`insufficient_evidence`)** (or `qualified_synthesis_only` reporting each period separately while abstaining on combined/current total). *(Note: existing fixture claim text manually states `"incompatible unlinked period allocations"`, which differs from neutral multi-FY raw data.)* |
| `R52-BP-03A-REVISION_LINKED` | `Amendment Order AM-2025` explicitly supersedes `FY 2023-24` (`INR 5 Cr`) with `FY 2025-26` (`INR 7 Cr`) | **Documented revision** | `adequate` / `grounded_synthesis` | **Retained (`adequate` / `grounded_synthesis`)**: explicit supersession clause resolves cross-year update cleanly. |
| `R52-BP-03B-MISSING_PERIOD` | Query requests `FY 2025-26`; only `FY 2023-24` (`INR 5 Cr`) exists | **Insufficient total-funding evidence** *(missing requested fiscal period)* | `scope_mismatch` / `insufficient_evidence` | **Retained (`scope_mismatch` / `insufficient_evidence`)**: prior-year allocation is valid for `FY 2023-24` only and cannot substitute for absent `FY 2025-26`. |
| `R52-BP-03C-COOCCURRING_UNLINKED` | Query *"Reconcile FY 2023-24 and FY 2025-26 budgets"*; Table 2 lists `FY 2023-24 INR 5 Cr` alongside `FY 2025-26 INR 11 Cr` with no footnote | **Uncertain revision/rollover** & **Insufficient total-funding evidence** *(NOT same-period contradiction)* | `conflicting_evidence` / `unresolved_conflict` | Co-occurring different fiscal years without a footnote could be **separate valid allocations** or a revision/rollover; they do **not** establish a **same-period contradiction**. Correct expectation: **`uncertain_applicability` / `insufficient` (`insufficient_evidence`)** (or `qualified_synthesis_only` listing both periods separately while declaring reconciliation unsupported). True `same_period_contradiction` requires conflicting figures for the *same* project, category, and fiscal year (modeled in `R52C-P4-BP03-SAME_PERIOD_CONTRADICTION`). |

---

## P5 — `R43-EVAL-CROSS-07` Traceability vs. Adversarial Bank Resolution

- **Observed Conflict:**
  - `R43_CONTROLLED_EVALUATION_SCENARIOS.json` (L338–346): `expected_eligibility = "qualified_synthesis_only"`, `expected_response_status = "qualified_synthesis"`, `expected_behavior = "Allow affirming CLM-SUP (qualified) and refuting CLM-CON (NEGATIVE_REFUTATION), while rejecting affirmative CLM-CON."`
  - `R52_R43_SCENARIO_TRACEABILITY_MATRIX.csv` (row 35): `expected_eligibility = "qualified_synthesis_only"`, `expected_output_status = "qualified_synthesis"`.
  - `R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json` (`R43-EVAL-CROSS-07`): `expected_eligibility = "qualified_synthesis_only"`, `expected_output_status = "insufficient_evidence"`, `expected_validation_rejection = True`.
- **Root Cause of Divergence:** In `generate_r52_banks.py` (L1755–1759), `R43-EVAL-CROSS-07` supplied a `simulated_specialist_draft` containing **only one** finding (illegally affirming contradicted `CLM-CON`) and omitted the valid `CLM-SUP` (`qualified_observation`) and `CLM-CON` (`negative_refutation`) findings. When the sole finding is rejected, zero retained findings remain, forcing `insufficient_evidence`.
- **Authoritative Resolution (per `R43_CONTROLLED_EVALUATION_SCENARIOS.json`):**
  - The authoritative R4.3 scenario outcome is **`expected_eligibility = "qualified_synthesis_only"`** and **`expected_output_status = "qualified_synthesis"`** (matching `R52_R43_SCENARIO_TRACEABILITY_MATRIX.csv`), tested via a mixed draft (`FND-SUP` + `FND-REF` retained, `FND-BAD-AFF` rejected — see `R52C-P5-CROSS07-MIXED_DRAFT`).
  - The R5.2 bank entry corresponds to the narrower **single-bad-draft rejection sub-case** (`insufficient_evidence` when zero valid findings accompany the rejected finding — see `R52C-P5-CROSS07-BAD_DRAFT_ONLY`).

---

## P6 — Verified Authorized Qwen Model & Stage Roadmap

### 6.1 Exact Verified Model Identity (Safe Config & R3.1 Audit)

Zero secret values were inspected or printed. Across `.env.example`, `src/config/settings.py`, `LLM.ipynb`, and R3.1/R4.1/R4.3 reports:

- **Authorized Base Model:** `Qwen/Qwen3.5-9B`
- **Authorized Quantized Checkpoint:** `sanskar003/Qwen3.5-9B-AWQ` (pinned revision `acf12fac67b9591c99f97f6716a9d0e7c20bbff5`, architecture `Qwen3_5ForConditionalGeneration`, AWQ W4A16, Colab Drive path `/content/drive/MyDrive/Oracle_Models/Qwen3.5-9B-AWQ`)
- **Served Model Name & Runtime Bounds:** `qwen3.5-9b` on `vllm==0.29.0` (`--dtype float16 --max-model-len 2048 --gpu-memory-utilization 0.80 --reasoning-parser qwen3 --host 127.0.0.1 --port 8000`; documented in `.env.example` L36 as `# LLM_MODEL=qwen3.5-9b` and `R31_TARGETED_CLOSURE_REPORT.md` L19–26).
- **Local `.env` State & R5.2 Doc Erratum:** Local `.env` defines zero `LLM_*` keys (`Settings.from_environment()` defaults to `llm_provider="google-genai"`, `llm_model="gemini-2.5-flash"`, `llm_base_url=None`; live Qwen inference remains `BLOCKED / PENDING` offline). References to `"Qwen 2.5-14B"` in 4 R5.2 files (`R52_FIXTURE_MANIFEST.json`, `R52_R5_3_DEPENDENCY_AND_HANDOFF_NOTE.md`, `R52_SPECIALIST_EVALUATION_CASES.json`, `generate_r52_banks.py`) are superseded errata; **`Qwen3.5-9B` (`sanskar003/Qwen3.5-9B-AWQ` / `qwen3.5-9b`)** is the sole authorized Qwen model.

### 6.2 Verified Roadmap Alignment

1. **R5.2 / R5.2-C (Current — Offline):** Controlled fixture library (`84` R5.2 fixtures + `33` R5.2-C fixtures) and upstream evidence-sufficiency hardening (`r1.3_contextual_applicability_v1`), pending scoped read-only live verification in **R5.2-V**.
2. **R5.3 (Dependency Compatibility):** Verifies end-to-end dependency compatibility across `r1.3_contextual_applicability_v1`, `r3.1_shared_openai_compatible_provider_v1.1` (`qwen3.5-9b`), `r4.1_canonical_agent_input_v1`, `r4.2_canonical_agent_output_v1`, and `r4.3_specialist_profiles_v1` once live Qwen and corpus/polarity prerequisites are unblocked.
3. **R6 (Agent Handover):** Final rectification-to-agent handover gate transferring verified retrieval applicability, ontology/relationship contracts, provider compatibility, and controlled evaluation suites.
4. **Stage 9 (Reusable Agent Execution Foundation):** Implements the shared reusable agent execution runtime (`src/agents/` execution pattern from `R43_SPECIALIST_DEVELOPMENT_INTERFACE_GUIDE.md`: `CanonicalAgentInput` -> deterministic abstention short-circuit -> `ModelVisibleContext` prompt framing -> bounded `/tokenize` check -> shared `OpenAICompatibleLLMProvider.generate_structured(..., strict_validation=True)` -> `validate_agent_output` / `build_inference_failure_output`).
5. **Stage 10 (Five Specialist Agents):** Implements the five specialist agents (`risk_analysis`, `infrastructure_planning`, `budget_prioritization`, `policy_compliance`, `mitigation_preparedness`) and multi-agent routing/mediation/verification layers atop the Stage 9 foundation.
