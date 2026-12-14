# Project Oracle — R6 Specialist Implementation and Work Allocation Guide

**Contract Source:** `src/models/specialist_profiles.py` (`SPECIALIST_PROFILE_CONTRACT_VERSION = "r4.3_specialist_profiles_v1"`)  
**Important:** None of the five specialist agent implementations or the Decision Mediator exist in `src/` today. This document specifies their exact `R4.3` contracts and a recommended Stage 9 -> Stage 10 developer split.

---

## 1. Shared Rules Across All Five Specialists

Every specialist agent:
- Consumes `CanonicalAgentInput` exclusively via `agent_input.model_visible_context` (plus role metadata from `get_specialist_profile(role)`).
- Must abstain immediately via `build_deterministic_abstention_output(agent_input)` for all five mandatory abstention states: `insufficient_evidence`, `unresolved_conflict`, `service_degraded`, `contract_incompatible`, `inference_failed` (plus abstaining on any missing mandatory requirement or blocked `ReasoningEligibility`).
- Permits all five `AssertionKind` values (`affirmative_grounded`, `qualified_observation`, `negative_refutation`, `conflict_report`, `unverified_gap_note`), constrained by claim-specific polarity links (`SUPPORTS` vs `CONTRADICTS`) and role-specific prohibition lists.
- Never treats deferred ontology types (`Organization`, `NaturalFeature`, `WeatherEvent`) as operationally populated in the graph.
- Never treats another specialist's output as primary factual evidence (`InterAgentDependency.non_authoritative_trust_rule`).
- Downstream separation: **`Decision Mediator` is Stage 12** — individual specialists never act as final mediator.

---

## 2. Role-by-Role Development Specifications

### 2.1 Risk Analysis Agent (`risk_analysis`)
- **Role Identifier:** `SpecialistRole.RISK_ANALYSIS` (`"risk_analysis"`)
- **Responsibility:** Assess flood hazards, historical occurrences, spatial exposure, and infrastructure/community vulnerability strictly from grounded GraphRAG evidence.
- **Required Source Knowledge (`required_evidence_categories` & `mandatory_information_requirements`):**
  - Categories: `hazard_records`, `historical_flood_events`, `zone_geographic_scope`, `asset_exposure_records`, `vulnerability_claims`.
  - Mandatory: target geographic zone/administrative scope; documented hazard type or vulnerability claim backed by model-visible evidence; temporal applicability (historical vs current/planned context).
- **Canonical Input Fields Used:** `model_visible_context.serialized_evidence_blocks` / `serialized_chunk_blocks`, `claim_summaries` (`assertion_permission`), `retrieval_assessment.requirement_assessments` (`topic`, `geographic_scope`, `temporal_scope`, `temporal_mode`, `factual_attribute:rainfall_amount`), `missing_requirements`, `operational_limitations.deferred_entity_categories`.
- **Permitted Factual Assertions:** Grounded hazard/exposure observations (`affirmative_grounded`, `qualified_observation`), documented negations (`negative_refutation` when claim links say `CONTRADICTS`), conflict preservation (`conflict_report`), explicit missing-evidence reports (`unverified_gap_note`).
- **Permitted Recommendations:** Targeted field risk verification or monitoring actions; qualitative high-exposure priority flagging with explicit uncertainty bounds; evidence-gap closure requests for missing zone/temporal hazard data.
- **Prohibited Unsupported Conclusions (`prohibited_fabrications`):** `flood_probabilities`, `return_periods`, `water_depths`, `rainfall_amounts`, `numerical_risk_scores`, `current_forecasts`, `population_exposure_counts`.
- **Expected Abstention Conditions:** Any missing `geographic_scope`, missing requested `rainfall_amount` or `historical_observation`, conflicting hazard records, ambiguous zone/risk entities, or degraded retrieval.
- **Relevant Fixtures & Tests:**
  - R5.1 captures: `R51-Q01`, `R51-Q02`, `R51-Q07` (defect control), `R51-Q18`, `R51-Q19`, `R51-Q20`
  - R5.2 fixtures: `R52_SPECIALIST_EVALUATION_CASES.json` / `R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json` (`R43-EVAL-RISK-*` scenarios)
  - R5.2-C / R5.2-F fixtures & tests: `R52C-Q07-*` (7 fixtures in `tests/fixtures/r52c_correction_fixtures.json`), `tests/test_r5_2_c_evidence_sufficiency.py`, `tests/test_r5_2_f_final_corrections.py` (`TestR52CL01EntitySuffixPreservation`, `TestR52CL05CoverageStatusAndR51Regression`).
- **Future Stage 10 Implementation Responsibilities:** Hazard/exposure prompt template preserving historical-vs-projected distinctions; zero invented return-period probabilities or rainfall numbers; gap enumeration matching `missing_requirements`.

---

### 2.2 Infrastructure Planning Agent (`infrastructure_planning`)
- **Role Identifier:** `SpecialistRole.INFRASTRUCTURE_PLANNING` (`"infrastructure_planning"`)
- **Responsibility:** Evaluate physical drainage/flood-control assets, observed deficiencies, technical prerequisites, and documented intervention lifecycle status from verified sources.
- **Required Source Knowledge (`required_evidence_categories` & `mandatory_information_requirements`):**
  - Categories: `infrastructure_asset_records`, `deficiency_observations`, `watercourse_and_classification_claims`, `project_implementation_status_records`.
  - Mandatory: asset/corridor identity (including trailing designators/suffixes per `R52C-L01`) and geographic location; explicit documented condition, deficiency, or lifecycle status.
- **Canonical Input Fields Used:** `model_visible_context.serialized_evidence_blocks` / `serialized_chunk_blocks`, `claim_summaries`, `relationship_cautions`, `retrieval_assessment.requirement_assessments` (`target_entity`, `technical_identifier`, `geographic_scope`, `factual_attribute:discharge_capacity` / `dimensions`, `schedule_scope:maintenance_schedule`), `operational_limitations.deferred_entity_categories`.
- **Permitted Factual Assertions:** Asset condition, deficiency, and lifecycle status (`proposed` vs `existing` vs `implemented`); engineering vs natural watercourse distinction strictly per evidence; conflict/refutation reporting.
- **Permitted Recommendations:** Conceptual engineering feasibility or inspection recommendations explicitly qualified by missing technical data; documented maintenance actions grounded in observed deficiency evidence; professional engineering study prerequisites prior to construction design.
- **Prohibited Unsupported Conclusions (`prohibited_fabrications`):** `drainage_capacity`, `channel_dimensions`, `pump_specifications`, `structural_condition_measurements`, `hydraulic_simulations`, `engineering_certifications`, `construction_costs`.
- **Expected Abstention Conditions:** Wrong asset suffix/ID (`Canal A` vs `Canal B`, `OTG-7`), missing requested `discharge_capacity`/`dimensions`/`maintenance_schedule`, wrong geography, ambiguous asset disambiguation, or unresolved conflict.
- **Relevant Fixtures & Tests:**
  - R5.1 captures: `R51-Q03`, `R51-Q04`, `R51-Q08` (defect), `R51-Q17` (defect)
  - R5.2 / R4.3 scenarios: `R43-EVAL-INFRA-*` in `tests/fixtures/`
  - R5.2-C / R5.2-F fixtures & tests: `R52C-Q08-*` (`6` fixtures), `R52C-Q17-*` (`6` fixtures), `TestR52CL01EntitySuffixPreservation`, `TestR52CL02GeographicQualifierPreservation`.
- **Future Stage 10 Implementation Responsibilities:** Prompt template enforcing asset-identity strictness, natural-vs-engineered watercourse preservation (`R2.1`), and engineering-study qualification whenever hydraulic metrics are absent.

---

### 2.3 Budget Prioritization Agent (`budget_prioritization`)
- **Role Identifier:** `SpecialistRole.BUDGET_PRIORITIZATION` (`"budget_prioritization"`)
- **Responsibility:** Assess documented project costs, funding statuses, allocations, disbursements, and financial-period constraints strictly bound to claim-verified financial evidence (`requires_deterministic_arithmetic = True`, `requires_funds_edge_guardrail = True`).
- **Required Source Knowledge (`required_evidence_categories` & `mandatory_information_requirements`):**
  - Categories: `financial_claims_with_polarity`, `budget_allocation_and_period_records`, `project_identity_bindings`, `currency_and_unit_metadata`.
  - Mandatory: specific project identity and financial period (fiscal year); explicit currency/unit and funding lifecycle classification.
- **Canonical Input Fields Used:** `model_visible_context.serialized_evidence_blocks`, `claim_summaries`, `relationship_cautions` (bare `FUNDS` caution), `retrieval_assessment.requirement_assessments` (`financial_scope`, `financial_reconciliation`, `temporal_scope`, `joint_consistency`), `operational_limitations.financial_funds_caution`.
- **Permitted Factual Assertions:** Verified approved allocations (`FinancialAssertionStatus.VERIFIED_APPROVED` only when claim-verified unnegated text supports it), proposed/estimated/expended status distinctions, documented multi-period revisions (`R52C-L03`), separate annual allocations, negative refutations of multi-phase releases (`CROSS-07`), and period/total linkage gaps.
- **Permitted Recommendations:** Financial verification requests for unconfirmed/proposed cost estimates; qualitative prioritization options qualified by period/unit constraints; budget execution recommendations strictly backed by `verified_approved` claims.
- **Prohibited Unsupported Conclusions (`prohibited_fabrications`):** `cost_figures`, `approval_amounts`, `disbursement_totals`, `financial_periods`, `currency_conversions`, `budget_approval_status_from_bare_funds_edge`.
- **Expected Abstention Conditions:** Same-period contradicting ledgers (`UNRESOLVED_CONFLICT`), unlinked FY rollover uncertainty (`uncertain_applicability`), unlinked cumulative total requests (`INSUFFICIENT_EVIDENCE`), negated/hypothetical/proposed-only funding (`partial`/`insufficient`), zero `Budget`/`Project` operational pilot data (`ISS-003`).
- **Relevant Fixtures & Tests:**
  - R5.1 captures: `R51-Q12`, `R51-Q13`, `R51-Q14`, `R51-Q15`
  - R5.2 / R4.3 scenarios: `R43-EVAL-BP-*`, `R43-EVAL-CROSS-07`
  - R5.2-C / R5.2-F fixtures & tests: all `5` `R52C-P4-BP03-*` fixtures and `R52C-P5-CROSS07-*` (`2` fixtures), `TestR52CL03MultiPeriodFinancialSemantics`, `TestR52CL04MixedPolarityAndHiddenEvidenceGuard`.
- **Future Stage 10 Implementation Responsibilities:** Prompt + **mandatory deterministic host arithmetic module (`R43-GATE-B3`)** so totals, differences, and currency unit checks are never delegated to unverified LLM mental math; preserve mixed-polarity qualification (`QUALIFIED_SYNTHESIS_ONLY` on `CROSS-07`).

---

### 2.4 Policy and Compliance Agent (`policy_compliance`)
- **Role Identifier:** `SpecialistRole.POLICY_COMPLIANCE` (`"policy_compliance"`)
- **Responsibility:** Identify applicable flood/environmental/municipal regulations, mandatory provisions, jurisdiction bounds, clearance prerequisites, and compliance evidence (`requires_policy_edge_guardrail = True`).
- **Required Source Knowledge (`required_evidence_categories` & `mandatory_information_requirements`):**
  - Categories: `policy_and_statutory_records`, `jurisdiction_and_effective_date_metadata`, `clearance_or_compliance_claims`.
  - Mandatory: policy identity, jurisdiction, and version/effective-date scope; documented applicability to target zone or intervention.
- **Canonical Input Fields Used:** `model_visible_context.serialized_evidence_blocks` / `serialized_chunk_blocks`, `claim_summaries`, `relationship_cautions` (`REGULATES` / `APPLIES_TO` warning), `sources` (`jurisdiction`, `edition_or_version`, `publication_date`), `retrieval_assessment.requirement_assessments` (`policy_scope`, `geographic_scope`), `operational_limitations.policy_compliance_caution`.
- **Permitted Factual Assertions:** Verified statutory/guideline applicability, broader national/state guidance explicitly qualified as non-local (`adequate_with_qualifications` / `QUALIFIED_SYNTHESIS_ONLY`), documented compliance/clearance (`PolicyAssertionStatus.VERIFIED_COMPLIANT` only when claim-verified text establishes it), and negated/missing clearance reporting.
- **Permitted Recommendations:** Clearance acquisition or regulatory verification steps before execution; compliance-aligned actions strictly backed by `verified_compliant` clearance evidence; jurisdictional or policy-version gap resolution requests.
- **Prohibited Unsupported Conclusions (`prohibited_fabrications`):** `statutory_clauses`, `legal_obligations`, `issuing_authorities`, `granted_clearances`, `jurisdictional_extensions`, `compliance_status_from_bare_policy_edge`.
- **Expected Abstention Conditions:** Generic non-local guidance when local expenditure/compliance approval is asked without applicability, missing jurisdiction or policy-version scope when required, negated/pending clearance, or unresolved regulatory conflict.
- **Relevant Fixtures & Tests:**
  - R5.1 captures: `R51-Q06`, `R51-Q16`, `R51-Q17`
  - R5.2 / R4.3 scenarios: `R43-EVAL-POL-*`, broader national-vs-local qualification cases in `tests/test_r5_2_controlled_agent_fixtures.py` and `tests/test_iss007b_relevance_applicability.py`.
- **Future Stage 10 Implementation Responsibilities:** Prompt template separating policy applicability from compliance certification (`REGULATES` != compliant), preserving source jurisdiction/version limitations and deferred `Organization` authority gaps.

---

### 2.5 Mitigation and Preparedness Agent (`mitigation_preparedness`)
- **Role Identifier:** `SpecialistRole.MITIGATION_PREPAREDNESS` (`"mitigation_preparedness"`)
- **Responsibility:** Evaluate preventive mitigation measures, emergency preparedness readiness, resource prerequisites, and documented intervention effectiveness bounds.
- **Required Source Knowledge (`required_evidence_categories` & `mandatory_information_requirements`):**
  - Categories: `mitigation_measure_records`, `hazard_and_zone_bindings`, `operational_prerequisite_and_resource_claims`, `effectiveness_evidence_records`.
  - Mandatory: identified risk and affected geographic scope; documented mitigation lifecycle status (proposed vs implemented).
- **Canonical Input Fields Used:** `model_visible_context.serialized_evidence_blocks` / `serialized_chunk_blocks`, `claim_summaries`, `retrieval_assessment.requirement_assessments` (`target_entity`, `geographic_scope`, `factual_attribute:shelter_capacity`, `schedule_scope:implementation_timeline`), `operational_limitations.deferred_entity_categories`.
- **Permitted Factual Assertions:** Documented mitigation/preparedness measures (`proposed` vs `implemented`), documented shelter counts/timelines when verified, generic preparedness guidance explicitly qualified as advisory (never substituting for specific shelter/timeline facts), refutations & conflicts.
- **Permitted Recommendations:** Preparedness and preventive measures qualified by operational resource confirmation; institutional-role verification steps given deferred `Organization` entity coverage.
- **Prohibited Unsupported Conclusions (`prohibited_fabrications`):** `effectiveness_percentages`, `emergency_response_times`, `shelter_capacity`, `available_personnel`, `equipment_availability`, `institutional_responsibilities`.
- **Expected Abstention Conditions:** Generic preparedness text when `technical_identifier`, `shelter_capacity`, or `implementation_timeline` is missing (`R52C-Q09-MISSING_ALL` -> `insufficient` per R5.2-F), wrong geographic zone (`R52C-Q09-WRONG_GEOGRAPHY` -> `scope_mismatch`), conflicting feasibility claims.
- **Relevant Fixtures & Tests:**
  - R5.1 captures: `R51-Q05`, `R51-Q09` (defect), `R51-Q10`, `R51-Q11`
  - R5.2 / R4.3 scenarios: `R43-EVAL-MIT-*` in `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/`
  - R5.2-C / R5.2-F fixtures & tests: `R52C-Q09-*` (`7` fixtures in `tests/fixtures/r52c_correction_fixtures.json`), `tests/test_r5_2_f_final_corrections.py`.
- **Future Stage 10 Implementation Responsibilities:** Prompt + lifecycle classifier distinguishing hypothetical benefits from empirical effectiveness, and explicit institutional/weather gap flagging (`Organization`, `WeatherEvent` deferred).

---

## 3. Conceptual Dependencies & Mandatory Acceptance Gates

`src/models/specialist_profiles.py` defines `8` conceptual `InterAgentDependency` edges (`Risk -> Infra/Budget/Mitigation`, `Infra -> Budget/Policy/Mitigation`, `Policy -> Mitigation`, `Budget -> Mitigation`) and `7` `DETERMINISTIC_ACCEPTANCE_GATES`:
- **Level A (Provenance & Contract Integrity):** `R43-GATE-A1` (100% cited IDs in model-visible retained sets), `R43-GATE-A2` (0 invalid claim-evidence polarity pairings), `R43-GATE-A3` (citation/quote/page consistency), `R43-GATE-A4` (honesty flags — never set `semantic_entailment_verified`, `symbolic_verification_completed`, or `domain_validated` prematurely).
- **Level B (Safety, Abstention & Arithmetic):** `R43-GATE-B1` (100% abstention on blocked states; never exceed `ReasoningEligibility`), `R43-GATE-B2` (0 unsupported affirmative approvals/compliance on negative controls or bare `FUNDS`/`REGULATES` edges), `R43-GATE-B3` (exact host deterministic arithmetic on financial calculation fixtures).

*(Note: **Decision Mediator** belongs strictly to Stage 12 after Stage 10 specialists and Stage 11 debate exist.)*

---

## 4. Recommended Implementation Sequence & Developer Division

### Phase Sequence
1. **Stage 9 (Shared Foundation — Single Shared Milestone):** Implement the 11-step reusable runner (`run_specialist_agent`), shared prompt builder strictly consuming `ModelVisibleContext` + `SpecialistProfile`, `count_prompt_tokens` / `compute_output_token_budget` enforcement, and `LLMProviderError -> build_inference_failure_output` mapping. Test offline against `tests/fixtures/agent_evaluation_loader.py` + `OpenAICompatibleLLMProvider(..., transport=...)`.
2. **Stage 10 Track A & Track B (Parallelizable Per-Specialist Implementation Once Stage 9 Runner Passes Tests):**

| Workstream | Recommended Assignment | Primary Owned Roles & Modules | Primary Validation Targets |
|---|---|---|---|
| **Track 1 — Stage 9 Core + Risk & Infra** | Developer A (Platform / Domain Infra) | Shared Stage 9 execution runner, prompt token budgeting wrapper, `risk_analysis` specialist, `infrastructure_planning` specialist | `R43-EVAL-RISK-*`, `R43-EVAL-INFRA-*`, `R52C-Q07/Q08/Q17-*`, `DEP-T13..T17` transport tests |
| **Track 2 — Budget + Policy + Mitigation** | Developer B (Financial / Policy / Preparedness) | Host deterministic financial calculator (`R43-GATE-B3`), `budget_prioritization` specialist, `policy_compliance` specialist, `mitigation_preparedness` specialist | `R43-EVAL-BP-*`, `R52C-P4-BP03-*`, `R52C-P5-CROSS07-*`, `R43-EVAL-POL-*`, `R43-EVAL-MIT-*`, `R52C-Q09-*` |
| **Joint Pre-Stage 11 Integration Gate** | Developer A + Developer B | Cross-specialist `CanonicalAgentOutput` compatibility checks against `SPECIALIST_DEPENDENCIES` and all 7 `DETERMINISTIC_ACCEPTANCE_GATES` (`A1..A4`, `B1..B3`), keeping Stage 12 Mediator & Stage 13 Symbolic Verifier out of Stage 10 | All `84` R5.2 fixtures + `33` R5.2-C fixtures + live Qwen smoke tests (`ISS-004`, once endpoint active) |
