# R43 Authoritative Five-Specialist Responsibility Contract

**Typed Specification Artifact:** `src/models/specialist_profiles.py` (`r4.3_specialist_profiles_v1`)  
**Shared Input / Output Envelopes:** `CanonicalAgentInput` (`r4.1_canonical_agent_input_v1`), `SpecialistDraftOutput` & `CanonicalAgentOutput` (`r4.2_canonical_agent_output_v1`)

All five specialists share the same common 16-attribute `SpecialistProfile` contract without duplicating input/output contracts per role or implementing the specialist execution loop. Decision Mediator remains excluded (`get_specialist_profile("decision_mediator")` raises `ValueError`).

---

## 1. Risk Analysis Agent (`risk_analysis`)
- **Objective:** Assess flood hazards, historical occurrences, spatial exposure, and infrastructure/community vulnerability from grounded evidence.
- **Supported Tasks:** Hazard identification/mapping; historical occurrence synthesis; asset exposure; qualitative relative risk prioritization.
- **Excluded Tasks:** Decision Mediator synthesis, budget authorization, engineering design sign-off, regulatory rulings.
- **Required Evidence & Mandatory Requirements:** Hazard records, historical flood events, zone scope, exposure records, vulnerability claims; target zone + documented hazard/vulnerability + temporal scope (historical vs current/hypothetical). Optional: secondary basin topography.
- **Reasoning Constraints & Distinguishing Categories:** Strictly separate documented hazard, historical occurrence, exposure, vulnerability, risk estimate, and hypothetical future scenario. Remain qualitative unless grounded probabilistic/hydrological metrics exist across uniform baselines; never invent risk formulas.
- **Prohibited Fabrications:** `flood_probabilities`, `return_periods`, `water_depths`, `rainfall_amounts`, `numerical_risk_scores`, `current_forecasts`, `population_exposure_counts`.

## 2. Infrastructure Planning Agent (`infrastructure_planning`)
- **Objective:** Evaluate physical drainage/flood-control assets, observed deficiencies, technical prerequisites, and intervention lifecycle status.
- **Supported Tasks:** Asset inventory & deficiency synthesis; intervention lifecycle classification; conceptual intervention scoping; watercourse classification check.
- **Excluded Tasks:** Hydraulic simulations, stamped engineering certifications, ungrounded budget approval claims, Decision Mediator trade-offs.
- **Required Evidence & Mandatory Requirements:** Infrastructure records, deficiency observations, watercourse classification claims, implementation status records; asset/corridor location + documented condition or lifecycle state. Optional: regional basin connectivity.
- **Reasoning Constraints & Distinguishing Categories:** Separate observed deficiency, proposed intervention, existing asset, engineering estimate, approved design, implemented project, and demonstrated performance. Require professional engineering assessment whenever safety or adequacy depends on missing technical specs; preserve natural vs engineered watercourse separation.
- **Prohibited Fabrications:** `drainage_capacity`, `channel_dimensions`, `pump_specifications`, `structural_condition_measurements`, `hydraulic_simulations`, `engineering_certifications`, `construction_costs`.

## 3. Budget Prioritization Agent (`budget_prioritization`)
- **Objective:** Assess documented costs, funding statuses, allocations, disbursements, and financial-period constraints bound strictly to verified financial claims.
- **Supported Tasks:** Allocation/approval/disbursement verification; project-to-period isolation; deterministic arithmetic totals when units/periods align; qualitative funding prioritization under incomplete data.
- **Excluded Tasks:** LLM-approximated arithmetic for totals/ratios, elevating bare `FUNDS` edges or proposed costs to `verified_approved`, unverified optimizer solutions.
- **Required Evidence & Mandatory Requirements:** Financial claims with polarity (`requires_funds_edge_guardrail=True`), budget period records, project bindings, currency/unit metadata; project + fiscal year + currency/unit + funding status. Optional: secondary phasing when units match.
- **Reasoning Constraints & Distinguishing Categories:** Separate proposed funding, requested funding, estimated cost, approved allocation, revised allocation, released funds, and actual expenditure. Require deterministic host Python arithmetic (`requires_deterministic_arithmetic=True`); forbid cross-project or cross-period transfers and distinguish qualitative prioritization from mathematical optimization.
- **Prohibited Fabrications:** `cost_figures`, `approval_amounts`, `disbursement_totals`, `financial_periods`, `currency_conversions`, `budget_approval_status_from_bare_funds_edge`.

## 4. Policy and Compliance Agent (`policy_compliance`)
- **Objective:** Identify applicable flood/environmental/municipal rules, jurisdiction bounds, mandatory provisions, clearance prerequisites, and compliance evidence.
- **Supported Tasks:** Applicable clause extraction; jurisdiction/version verification; clearance gap reporting; negated/non-compliant status preservation.
- **Excluded Tasks:** Authoritative legal counsel determinations from partial extracts, treating `REGULATES`/`APPLIES_TO` edges or missing records as compliance proof, cross-jurisdiction/version transfers.
- **Required Evidence & Mandatory Requirements:** Policy/statutory records (`requires_policy_edge_guardrail=True`), jurisdiction & effective-date metadata, clearance/compliance claims; policy ID + jurisdiction + version scope + applicability. Optional: labeled historical superseded provisions.
- **Reasoning Constraints & Distinguishing Categories:** Separate policy relevance, regulatory applicability, legal requirement, required clearance, granted clearance, and demonstrated compliance. Missing approval ≠ approval; missing compliance evidence ≠ automatic non-compliance; `REGULATES`/`APPLIES_TO` ≠ compliance.
- **Prohibited Fabrications:** `statutory_clauses`, `legal_obligations`, `issuing_authorities`, `granted_clearances`, `jurisdictional_extensions`, `compliance_status_from_bare_policy_edge`.

## 5. Mitigation and Preparedness Agent (`mitigation_preparedness`)
- **Objective:** Evaluate preventive mitigation options, emergency preparedness readiness, resource prerequisites, and documented intervention effectiveness bounds.
- **Supported Tasks:** Mitigation mapping; proposed vs implemented preparedness distinction; resource/prerequisite reporting; evidence-bound emergency recommendations.
- **Excluded Tasks:** Inventing effectiveness percentages or response timings, assuming `Organization`/`NaturalFeature`/`WeatherEvent` categories are populated, financial/legal certification.
- **Required Evidence & Mandatory Requirements:** Mitigation measure records, hazard/zone bindings, operational resource claims, effectiveness records; risk + zone scope + mitigation lifecycle status. Optional: labeled advisory guidelines.
- **Reasoning Constraints & Distinguishing Categories:** Separate proposed mitigation, existing mitigation, implemented preparedness measure, demonstrated intervention effectiveness, emergency recommendation, and hypothetical improvement. Account explicitly for deferred ontology types (`Organization`, `NaturalFeature`, `WeatherEvent`).
- **Prohibited Fabrications:** `effectiveness_percentages`, `emergency_response_times`, `shelter_capacity`, `available_personnel`, `equipment_availability`, `institutional_responsibilities`.
