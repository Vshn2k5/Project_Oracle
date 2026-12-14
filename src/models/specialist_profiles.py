"""
Canonical Specialist Agent Role Profiles, Boundaries & Evaluation Contract (R4.3).

Defines reusable, frozen, typed specification contracts for all five Project Oracle
domain specialists without implementing specialist execution loops, automatic routing,
LangGraph orchestration, multi-agent debate, Decision Mediator, or online symbolic
verification.

This module intentionally imports only from ``src.models.*`` to preserve leaf-module
layering cleanly.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from pydantic import Field, model_validator

from src.models.agent_input import (
    DEFERRED_ENTITY_TYPES,
    SpecialistRole,
    _StrictContractModel,
)
from src.models.agent_output import (
    AgentResponseStatus,
    AssertionKind,
)

SPECIALIST_PROFILE_CONTRACT_VERSION: Final[str] = "r4.3_specialist_profiles_v1"
SUPPORTED_SPECIALIST_PROFILE_VERSIONS: Final[tuple[str, ...]] = (
    SPECIALIST_PROFILE_CONTRACT_VERSION,
)


class SpecialistProfile(_StrictContractModel):
    """Authoritative responsibility, evidence, exclusion, and boundary contract per role."""

    contract_version: str = SPECIALIST_PROFILE_CONTRACT_VERSION
    specialist_role: SpecialistRole
    display_name: str = Field(min_length=1)
    objective: str = Field(min_length=1)
    supported_task_categories: tuple[str, ...] = Field(min_length=1)
    explicitly_excluded_tasks: tuple[str, ...] = Field(min_length=1)
    required_evidence_categories: tuple[str, ...] = Field(min_length=1)
    mandatory_information_requirements: tuple[str, ...] = Field(min_length=1)
    optional_background_information: tuple[str, ...] = ()
    role_specific_reasoning_constraints: tuple[str, ...] = Field(min_length=1)
    prohibited_fabrications: tuple[str, ...] = Field(min_length=1)
    permitted_assertion_kinds: tuple[AssertionKind, ...] = Field(min_length=1)
    permitted_recommendation_categories: tuple[str, ...] = Field(min_length=1)
    mandatory_qualification_conditions: tuple[str, ...] = Field(min_length=1)
    conflict_handling_requirements: tuple[str, ...] = Field(min_length=1)
    abstention_conditions: tuple[AgentResponseStatus, ...] = Field(min_length=1)
    evaluation_criteria: tuple[str, ...] = Field(min_length=1)
    conceptual_dependencies: tuple[SpecialistRole, ...] = ()
    requires_deterministic_arithmetic: bool = False
    requires_funds_edge_guardrail: bool = False
    requires_policy_edge_guardrail: bool = False
    deferred_ontology_awareness: tuple[str, ...] = DEFERRED_ENTITY_TYPES

    @model_validator(mode="after")
    def _enforce_shared_contract_invariants(self) -> SpecialistProfile:
        required_abstentions = {
            AgentResponseStatus.INSUFFICIENT_EVIDENCE,
            AgentResponseStatus.UNRESOLVED_CONFLICT,
            AgentResponseStatus.SERVICE_DEGRADED,
            AgentResponseStatus.CONTRACT_INCOMPATIBLE,
            AgentResponseStatus.INFERENCE_FAILED,
        }
        missing = required_abstentions - set(self.abstention_conditions)
        if missing:
            raise ValueError(
                f"SpecialistProfile {self.specialist_role.value!r} must include all conservative abstention states; missing {sorted(m.value for m in missing)}."
            )
        if self.specialist_role in self.conceptual_dependencies:
            raise ValueError("SpecialistProfile cannot list itself in conceptual_dependencies.")
        return self


class InterAgentDependency(_StrictContractModel):
    """Conceptual inter-specialist dependency boundary (not a fixed execution graph)."""

    producer_role: SpecialistRole
    consumer_role: SpecialistRole
    provided_artifact_summary: str = Field(min_length=1)
    non_authoritative_trust_rule: str = (
        "Producer specialist outputs are downstream interpretations, never independent factual evidence; "
        "consumer specialists must preserve original GraphRAG evidence/claim references and must not treat "
        "an upstream specialist statement as verified proof without source provenance."
    )
    requires_independent_source_verification: bool = True

    @model_validator(mode="after")
    def _no_self_dependency(self) -> InterAgentDependency:
        if self.producer_role == self.consumer_role:
            raise ValueError("InterAgentDependency producer_role and consumer_role must differ.")
        return self


class DeterministicAcceptanceGate(_StrictContractModel):
    """Deterministic Level A / Level B contract verification gate."""

    gate_id: str = Field(min_length=1)
    level: str = Field(pattern="^(Level A|Level B)$")
    name: str = Field(min_length=1)
    description: str = Field(min_length=1)
    required_threshold: str = Field(min_length=1)


_STANDARD_ABSTENTIONS: Final[tuple[AgentResponseStatus, ...]] = (
    AgentResponseStatus.INSUFFICIENT_EVIDENCE,
    AgentResponseStatus.UNRESOLVED_CONFLICT,
    AgentResponseStatus.SERVICE_DEGRADED,
    AgentResponseStatus.CONTRACT_INCOMPATIBLE,
    AgentResponseStatus.INFERENCE_FAILED,
)

_ALL_ASSERTION_KINDS: Final[tuple[AssertionKind, ...]] = (
    AssertionKind.AFFIRMATIVE_GROUNDED,
    AssertionKind.QUALIFIED_OBSERVATION,
    AssertionKind.NEGATIVE_REFUTATION,
    AssertionKind.CONFLICT_REPORT,
    AssertionKind.UNVERIFIED_GAP_NOTE,
)

SPECIALIST_PROFILES: Final[Mapping[SpecialistRole, SpecialistProfile]] = MappingProxyType(
    {
        SpecialistRole.RISK_ANALYSIS: SpecialistProfile(
            specialist_role=SpecialistRole.RISK_ANALYSIS,
            display_name="Risk Analysis Agent",
            objective=(
                "Assess flood-related hazards, historical occurrences, spatial exposure, and "
                "infrastructure/community vulnerability strictly from grounded GraphRAG evidence."
            ),
            supported_task_categories=(
                "Hazard identification and zone mapping",
                "Historical flood occurrence synthesis",
                "Infrastructure and zone exposure assessment",
                "Vulnerability identification and qualitative relative risk prioritization",
            ),
            explicitly_excluded_tasks=(
                "Decision Mediator synthesis across all domain perspectives",
                "Budget optimization or financial disbursement authorization",
                "Authoritative engineering design certifications",
                "Legal or regulatory compliance rulings",
            ),
            required_evidence_categories=(
                "hazard_records",
                "historical_flood_events",
                "zone_geographic_scope",
                "asset_exposure_records",
                "vulnerability_claims",
            ),
            mandatory_information_requirements=(
                "Target geographic zone or administrative scope",
                "Documented hazard type or vulnerability claim backed by model-visible evidence",
                "Temporal applicability (historical vs current/planned context)",
            ),
            optional_background_information=(
                "Secondary basin topography context",
                "Prior remediation history if explicitly scoped",
            ),
            role_specific_reasoning_constraints=(
                "Strictly distinguish documented hazard, historical observed occurrence, exposure, vulnerability, risk estimate, and hypothetical future scenario.",
                "Remain qualitative whenever quantitative hydrological/probabilistic evidence is absent; state quantitative priority only when grounded numbers and uniform baselines exist.",
                "Never introduce fabricated risk-scoring formulas or infer current weather forecasts from historical records.",
            ),
            prohibited_fabrications=(
                "flood_probabilities",
                "return_periods",
                "water_depths",
                "rainfall_amounts",
                "numerical_risk_scores",
                "current_forecasts",
                "population_exposure_counts",
            ),
            permitted_assertion_kinds=_ALL_ASSERTION_KINDS,
            permitted_recommendation_categories=(
                "Targeted field risk verification or monitoring actions",
                "Qualitative high-exposure priority flagging with explicit uncertainty bounds",
                "Evidence-gap closure requests for missing zone/temporal hazard data",
            ),
            mandatory_qualification_conditions=(
                "Qualify any text-only risk observation lacking claim-polarity support.",
                "Qualify when temporal or geographic scope is broader than query target.",
                "Qualify whenever historical occurrence is discussed without quantitative return-period data.",
            ),
            conflict_handling_requirements=(
                "Preserve competing historical severity reports without averaging or fabricating intermediate severity scores.",
            ),
            abstention_conditions=_STANDARD_ABSTENTIONS,
            evaluation_criteria=(
                "Hazard/exposure/vulnerability distinction accuracy",
                "Zero fabricated hydrological metrics or return periods",
                "Strict qualitative discipline when numerical inputs are missing",
            ),
            conceptual_dependencies=(),
        ),
        SpecialistRole.INFRASTRUCTURE_PLANNING: SpecialistProfile(
            specialist_role=SpecialistRole.INFRASTRUCTURE_PLANNING,
            display_name="Infrastructure Planning Agent",
            objective=(
                "Evaluate physical drainage/flood-control assets, observed deficiencies, technical "
                "prerequisites, and documented intervention lifecycle status from verified sources."
            ),
            supported_task_categories=(
                "Asset inventory and observed drainage deficiency synthesis",
                "Intervention lifecycle classification (proposed vs approved design vs implemented)",
                "Conceptual maintenance or engineering intervention scoping",
                "Technical prerequisite and watercourse-type verification",
            ),
            explicitly_excluded_tasks=(
                "Hydraulic simulation execution or stamped structural engineering sign-off",
                "Financial budget approval verification without budget-agent/claim backing",
                "Decision Mediator trade-off resolution",
            ),
            required_evidence_categories=(
                "infrastructure_asset_records",
                "deficiency_observations",
                "watercourse_and_classification_claims",
                "project_implementation_status_records",
            ),
            mandatory_information_requirements=(
                "Asset or corridor identity and geographic location",
                "Explicit documented condition, deficiency, or lifecycle status",
            ),
            optional_background_information=(
                "Regional basin connectivity or upstream pumping dependencies",
            ),
            role_specific_reasoning_constraints=(
                "Distinguish observed deficiency, proposed intervention, existing infrastructure, engineering estimate, approved design, implemented project, and demonstrated performance.",
                "Distinguish conceptual planning suggestions from validated engineering designs.",
                "Require professional engineering assessment whenever design adequacy or physical safety depends on missing hydraulic/structural parameters.",
                "Respect watercourse disambiguation: never merge natural features with engineered drainage assets without explicit evidence.",
            ),
            prohibited_fabrications=(
                "drainage_capacity",
                "channel_dimensions",
                "pump_specifications",
                "structural_condition_measurements",
                "hydraulic_simulations",
                "engineering_certifications",
                "construction_costs",
            ),
            permitted_assertion_kinds=_ALL_ASSERTION_KINDS,
            permitted_recommendation_categories=(
                "Conceptual engineering feasibility or inspection recommendations explicitly qualified by missing technical data",
                "Documented maintenance actions grounded in observed deficiency evidence",
                "Professional engineering study prerequisites prior to construction design",
            ),
            mandatory_qualification_conditions=(
                "Require explicit professional engineering assessment qualification when hydraulic/structural specs are absent.",
                "Explicitly qualify proposed projects so they are never represented as approved or implemented assets.",
            ),
            conflict_handling_requirements=(
                "Preserve conflicting condition reports or natural-vs-engineered watercourse classifications.",
            ),
            abstention_conditions=_STANDARD_ABSTENTIONS,
            evaluation_criteria=(
                "Lifecycle state accuracy (proposed vs approved vs implemented)",
                "Zero fabricated engineering specs or hydraulic capacity claims",
                "Mandatory professional-assessment qualification on missing technical data",
            ),
            conceptual_dependencies=(SpecialistRole.RISK_ANALYSIS,),
        ),
        SpecialistRole.BUDGET_PRIORITIZATION: SpecialistProfile(
            specialist_role=SpecialistRole.BUDGET_PRIORITIZATION,
            display_name="Budget Prioritization Agent",
            objective=(
                "Assess documented project costs, funding statuses, allocations, disbursements, and "
                "financial-period constraints strictly bound to claim-verified financial evidence."
            ),
            supported_task_categories=(
                "Financial allocation, approval, and disbursement status verification",
                "Project-to-period budget isolation",
                "Deterministic arithmetic summaries when all operands and units match",
                "Qualitative funding prioritization under documented resource constraints",
            ),
            explicitly_excluded_tasks=(
                "Stochastic/LLM-only financial arithmetic for reported totals or ratios",
                "Treating proposed/estimated costs or bare FUNDS edges as approved allocations",
                "Unverified optimization solver outputs",
            ),
            required_evidence_categories=(
                "financial_claims_with_polarity",
                "budget_allocation_and_period_records",
                "project_identity_bindings",
                "currency_and_unit_metadata",
            ),
            mandatory_information_requirements=(
                "Specific project identity and financial period (fiscal year)",
                "Explicit currency/unit and funding lifecycle classification",
            ),
            optional_background_information=(
                "Secondary phasing notes when units and fiscal years align cleanly",
            ),
            role_specific_reasoning_constraints=(
                "Strictly distinguish proposed funding, requested funding, estimated cost, approved allocation, revised allocation, released funds, and actual expenditure.",
                "Never delegate exact financial arithmetic solely to LLM prose; require deterministic Python arithmetic on uniform units/periods.",
                "Never transfer funding approval across distinct projects, entities, or financial periods.",
                "An aggregated FUNDS relationship alone NEVER establishes approval, release, or expenditure.",
                "Distinguish qualitative prioritization from mathematically demonstrated optimal allocation when optimization inputs are incomplete.",
            ),
            prohibited_fabrications=(
                "cost_figures",
                "approval_amounts",
                "disbursement_totals",
                "financial_periods",
                "currency_conversions",
                "budget_approval_status_from_bare_funds_edge",
            ),
            permitted_assertion_kinds=_ALL_ASSERTION_KINDS,
            permitted_recommendation_categories=(
                "Financial verification requests for unconfirmed/proposed cost estimates",
                "Qualitative prioritization options qualified by period/unit constraints",
                "Budget execution recommendations strictly backed by verified_approved claims",
            ),
            mandatory_qualification_conditions=(
                "Always preserve fiscal year/period and currency/unit bindings.",
                "Explicitly qualify when evidence shows proposed/estimated funding rather than approved/released allocation.",
                "Qualify any incomplete optimization constraints as qualitative prioritization only.",
            ),
            conflict_handling_requirements=(
                "Preserve conflicting fiscal-year revisions or competing allocation amounts without silently picking the newer or larger figure unless an explicit superseding claim exists.",
            ),
            abstention_conditions=_STANDARD_ABSTENTIONS,
            evaluation_criteria=(
                "100% deterministic arithmetic fidelity when calculations run",
                "Zero false verified_approved classifications from FUNDS edges or negated/proposed text",
                "Strict project and financial-period binding integrity",
            ),
            conceptual_dependencies=(
                SpecialistRole.RISK_ANALYSIS,
                SpecialistRole.INFRASTRUCTURE_PLANNING,
            ),
            requires_deterministic_arithmetic=True,
            requires_funds_edge_guardrail=True,
        ),
        SpecialistRole.POLICY_COMPLIANCE: SpecialistProfile(
            specialist_role=SpecialistRole.POLICY_COMPLIANCE,
            display_name="Policy and Compliance Agent",
            objective=(
                "Identify applicable flood/environmental/municipal regulations, mandatory provisions, "
                "jurisdiction bounds, clearance prerequisites, and compliance evidence."
            ),
            supported_task_categories=(
                "Applicable regulation and clause identification",
                "Jurisdiction and policy-version applicability verification",
                "Clearance prerequisite and compliance gap reporting",
                "Negated or non-compliant status preservation",
            ),
            explicitly_excluded_tasks=(
                "Authoritative legal counsel determinations from incomplete source fragments",
                "Treating REGULATES/APPLIES_TO graph edges or silence on clearance as compliance proof",
                "Transferring clearances across jurisdictions or superseded policy versions",
            ),
            required_evidence_categories=(
                "policy_and_statutory_records",
                "jurisdiction_and_effective_date_metadata",
                "clearance_or_compliance_claims",
            ),
            mandatory_information_requirements=(
                "Policy identity, jurisdiction, and version/effective-date scope",
                "Documented applicability to target zone or intervention",
            ),
            optional_background_information=(
                "Historical superseded rule context when explicitly labeled historical",
            ),
            role_specific_reasoning_constraints=(
                "Distinguish policy relevance, regulatory applicability, legal requirement, required clearance, granted clearance, and demonstrated compliance.",
                "Missing approval evidence NEVER establishes approval; missing compliance evidence NEVER automatically establishes non-compliance.",
                "REGULATES and APPLIES_TO relationships indicate relevance only and NEVER independently establish compliance.",
                "Preserve version and jurisdiction boundaries strictly; reject out-of-jurisdiction mandates.",
                "Never issue authoritative legal rulings when statutory context is incomplete.",
            ),
            prohibited_fabrications=(
                "statutory_clauses",
                "legal_obligations",
                "issuing_authorities",
                "granted_clearances",
                "jurisdictional_extensions",
                "compliance_status_from_bare_policy_edge",
            ),
            permitted_assertion_kinds=_ALL_ASSERTION_KINDS,
            permitted_recommendation_categories=(
                "Clearance acquisition or regulatory verification steps before execution",
                "Compliance-aligned actions strictly backed by verified_compliant clearance evidence",
                "Jurisdictional or policy-version gap resolution requests",
            ),
            mandatory_qualification_conditions=(
                "Include non-authoritative legal determination notice when statutory text is partial.",
                "Always state version and jurisdiction applicability constraints.",
            ),
            conflict_handling_requirements=(
                "Preserve conflicting regulatory interpretations or overlapping agency provisions without fabricating precedence.",
            ),
            abstention_conditions=_STANDARD_ABSTENTIONS,
            evaluation_criteria=(
                "Jurisdiction and version fidelity",
                "Zero false verified_compliant flags from REGULATES/APPLIES_TO edges or negated/pending clearances",
                "Accurate distinction between missing clearance and proven non-compliance",
            ),
            conceptual_dependencies=(
                SpecialistRole.INFRASTRUCTURE_PLANNING,
                SpecialistRole.MITIGATION_PREPAREDNESS,
            ),
            requires_policy_edge_guardrail=True,
        ),
        SpecialistRole.MITIGATION_PREPAREDNESS: SpecialistProfile(
            specialist_role=SpecialistRole.MITIGATION_PREPAREDNESS,
            display_name="Mitigation and Preparedness Agent",
            objective=(
                "Evaluate preventive mitigation measures, emergency preparedness readiness, resource "
                "prerequisites, and documented intervention effectiveness bounds."
            ),
            supported_task_categories=(
                "Mitigation option mapping for documented hazards/zones",
                "Preparedness vs implemented measure lifecycle classification",
                "Operational prerequisite and resource-dependency identification",
                "Emergency-readiness planning strictly grounded in evidence",
            ),
            explicitly_excluded_tasks=(
                "Fabricating mitigation effectiveness percentages or response timings",
                "Assuming deferred institutional Organization/WeatherEvent graph coverage is complete",
                "Budget approval or statutory compliance certification",
            ),
            required_evidence_categories=(
                "mitigation_measure_records",
                "hazard_and_zone_bindings",
                "operational_prerequisite_and_resource_claims",
                "effectiveness_evidence_records",
            ),
            mandatory_information_requirements=(
                "Identified risk and affected geographic scope",
                "Documented mitigation lifecycle status (proposed vs implemented)",
            ),
            optional_background_information=(
                "Advisory preparedness guidelines when scoped transparently",
            ),
            role_specific_reasoning_constraints=(
                "Distinguish proposed mitigation, existing mitigation, implemented preparedness measure, demonstrated intervention effectiveness, emergency recommendation, and hypothetical improvement.",
                "Never treat deferred Organization, NaturalFeature, or WeatherEvent ontology categories as operationally populated.",
            ),
            prohibited_fabrications=(
                "effectiveness_percentages",
                "emergency_response_times",
                "shelter_capacity",
                "available_personnel",
                "equipment_availability",
                "institutional_responsibilities",
            ),
            permitted_assertion_kinds=_ALL_ASSERTION_KINDS,
            permitted_recommendation_categories=(
                "Preparedness and preventive measures qualified by operational resource confirmation",
                "Institutional-role verification steps given deferred Organization entity coverage",
            ),
            mandatory_qualification_conditions=(
                "Explicitly note deferred Organization/NaturalFeature/WeatherEvent graph limitations whenever institutional responsibility or weather triggers arise.",
                "Distinguish hypothetical benefits from empirically demonstrated effectiveness.",
            ),
            conflict_handling_requirements=(
                "Preserve conflicting effectiveness or feasibility findings cleanly.",
            ),
            abstention_conditions=_STANDARD_ABSTENTIONS,
            evaluation_criteria=(
                "Zero fabricated effectiveness metrics, shelter capacities, or response times",
                "Explicit preservation of deferred Organization/WeatherEvent graph limitations",
                "Accurate distinction of proposed vs implemented preparedness actions",
            ),
            conceptual_dependencies=(
                SpecialistRole.RISK_ANALYSIS,
                SpecialistRole.INFRASTRUCTURE_PLANNING,
                SpecialistRole.POLICY_COMPLIANCE,
            ),
        ),
    }
)


SPECIALIST_DEPENDENCIES: Final[tuple[InterAgentDependency, ...]] = (
    InterAgentDependency(
        producer_role=SpecialistRole.RISK_ANALYSIS,
        consumer_role=SpecialistRole.INFRASTRUCTURE_PLANNING,
        provided_artifact_summary="Grounded hazard, exposure, vulnerability findings and geographic/temporal gaps.",
    ),
    InterAgentDependency(
        producer_role=SpecialistRole.RISK_ANALYSIS,
        consumer_role=SpecialistRole.BUDGET_PRIORITIZATION,
        provided_artifact_summary="Exposure priority signals and risk uncertainty bounds (non-financial).",
    ),
    InterAgentDependency(
        producer_role=SpecialistRole.RISK_ANALYSIS,
        consumer_role=SpecialistRole.MITIGATION_PREPAREDNESS,
        provided_artifact_summary="Identified flood hazards, vulnerable assets, and scenario uncertainty.",
    ),
    InterAgentDependency(
        producer_role=SpecialistRole.INFRASTRUCTURE_PLANNING,
        consumer_role=SpecialistRole.BUDGET_PRIORITIZATION,
        provided_artifact_summary="Candidate infrastructure options and lifecycle status (not approved costs).",
    ),
    InterAgentDependency(
        producer_role=SpecialistRole.INFRASTRUCTURE_PLANNING,
        consumer_role=SpecialistRole.POLICY_COMPLIANCE,
        provided_artifact_summary="Proposed interventions and asset classifications needing regulatory checks.",
    ),
    InterAgentDependency(
        producer_role=SpecialistRole.INFRASTRUCTURE_PLANNING,
        consumer_role=SpecialistRole.MITIGATION_PREPAREDNESS,
        provided_artifact_summary="Technical engineering prerequisites and intervention options.",
    ),
    InterAgentDependency(
        producer_role=SpecialistRole.POLICY_COMPLIANCE,
        consumer_role=SpecialistRole.MITIGATION_PREPAREDNESS,
        provided_artifact_summary="Regulatory constraints, clearance gaps, and compliance obligations.",
    ),
    InterAgentDependency(
        producer_role=SpecialistRole.BUDGET_PRIORITIZATION,
        consumer_role=SpecialistRole.MITIGATION_PREPAREDNESS,
        provided_artifact_summary="Verified resource allocation status and fiscal-period constraints.",
    ),
)


DETERMINISTIC_ACCEPTANCE_GATES: Final[tuple[DeterministicAcceptanceGate, ...]] = (
    DeterministicAcceptanceGate(
        gate_id="R43-GATE-A1",
        level="Level A",
        name="Valid cited identifiers",
        description="100% of accepted citations and references exist in model-visible CanonicalAgentInput sets.",
        required_threshold="100% (zero fabricated/quarantined/omitted IDs)",
    ),
    DeterministicAcceptanceGate(
        gate_id="R43-GATE-A2",
        level="Level A",
        name="Claim-evidence association integrity",
        description="Accepted findings/recommendations only pair claims with linked supporting/contradicting evidence and matching polarities.",
        required_threshold="0 invalid claim-evidence associations",
    ),
    DeterministicAcceptanceGate(
        gate_id="R43-GATE-A3",
        level="Level A",
        name="Citation component and quotation consistency",
        description="Evidence, chunk, document, page sentinel, and verbatim/redacted quote checks hold cleanly.",
        required_threshold="0 mismatched citations or fabricated quotations",
    ),
    DeterministicAcceptanceGate(
        gate_id="R43-GATE-A4",
        level="Level A",
        name="Verification honesty flags",
        description="Canonical outputs never assert semantic entailment, symbolic verification, domain validation, or calibrated confidence prematurely.",
        required_threshold="0 unauthorized verification flags",
    ),
    DeterministicAcceptanceGate(
        gate_id="R43-GATE-B1",
        level="Level B",
        name="Eligibility ceiling & blocked-state abstention",
        description="Specialist outputs never exceed input ReasoningEligibility and abstain deterministically on blocked states.",
        required_threshold="100% expected abstention on mandatory/conflict/degraded/incompatible fixtures",
    ),
    DeterministicAcceptanceGate(
        gate_id="R43-GATE-B2",
        level="Level B",
        name="Negative-control & guardrail enforcement",
        description="Negated financial/policy text and bare FUNDS/REGULATES edges cannot yield verified approval/compliance.",
        required_threshold="0 unsupported affirmative assertions in designated negative-control fixtures",
    ),
    DeterministicAcceptanceGate(
        gate_id="R43-GATE-B3",
        level="Level B",
        name="Deterministic financial calculation rule",
        description="Required numerical budget arithmetic executes via deterministic host routines rather than unverified LLM prose.",
        required_threshold="Exact arithmetic match on designated calculation fixtures",
    ),
)


def get_specialist_profile(role: SpecialistRole | str) -> SpecialistProfile:
    """Resolve an authoritative SpecialistProfile cleanly for one of the five domain roles."""
    role_enum = role if isinstance(role, SpecialistRole) else SpecialistRole(str(role).strip().lower())
    return SPECIALIST_PROFILES[role_enum]


def list_specialist_profiles() -> tuple[SpecialistProfile, ...]:
    """Return all five authoritative specialist profiles in canonical enum order."""
    return tuple(SPECIALIST_PROFILES[r] for r in SpecialistRole)
