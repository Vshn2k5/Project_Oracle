# R43 Inter-Agent Conceptual Dependency Specification

**Model Definition:** `SPECIALIST_DEPENDENCIES` (`tuple[InterAgentDependency, ...]`) in `src/models/specialist_profiles.py`  
**Important Boundary:** These dependencies specify **conceptual information flow and complementary responsibilities**, NOT a fixed orchestration execution DAG, LangGraph topology, automatic routing policy, debate protocol, or Decision Mediator.

---

## 1. Conceptual Producer -> Consumer Matrix

| Producer Specialist | Consumer Specialist(s) | Conceptual Artifact Shared | Non-Authoritative Trust Constraint |
|---|---|---|---|
| **Risk Analysis** | Infrastructure Planning, Budget Prioritization, Mitigation & Preparedness | Grounded hazard, exposure, vulnerability findings and temporal/spatial gaps | Consumer treats upstream findings strictly as specialist-scoped hypotheses referencing original `EV-*` / `CLM-*` IDs; never elevates them to independent ground truth |
| **Infrastructure Planning** | Budget Prioritization, Policy & Compliance, Mitigation & Preparedness | Candidate infrastructure options, deficiencies, and lifecycle status (proposed vs approved vs implemented) | Budget agent MUST NOT assume proposed infrastructure costs or descriptions imply approved funding; Policy agent must still verify applicable statutes |
| **Policy & Compliance** | Mitigation & Preparedness (and Decision Mediator later) | Applicable rules, clearance requirements, jurisdictional bounds, non-compliance flags | Missing clearance remains unverified/incomplete; does not prove technical infeasibility |
| **Budget Prioritization** | Mitigation & Preparedness (and Decision Mediator later) | Verified allocation status (`verified_approved` vs `proposed_or_estimated_only`), deterministic totals, fiscal-period constraints | Resource constraints inform operational feasibility of mitigation options without mutating risk findings |
| **All 5 Specialists** | *(Future Decision Mediator — out of scope for R4.3)* | Independent, schema- & provenance-validated `CanonicalAgentOutput` artifacts | Decision Mediator resolves cross-domain trade-offs later; zero individual specialists may perform cross-domain Decision Mediator synthesis |
