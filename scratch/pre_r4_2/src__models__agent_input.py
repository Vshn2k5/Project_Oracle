"""
Canonical Agent Input Contract Models for Project Oracle (Rectification R4.1).

Defines a single, shared, immutable Pydantic v2 input boundary between
Project Oracle's GraphRAG retrieval layer and future specialist AI agents
(Risk Analysis, Infrastructure Planning, Budget Prioritization, Policy and
Compliance, and Mitigation and Preparedness) without implementing specialist
reasoning, orchestration, or Decision Mediator outputs.
"""

from __future__ import annotations

from enum import Enum
import math
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.models.knowledge_graph import SUPPORTED_BY_POLARITY_VALUES

AGENT_INPUT_CONTRACT_VERSION: Final[str] = "r4.1_canonical_agent_input_v1"

DEFERRED_ENTITY_TYPES: Final[tuple[str, ...]] = (
    "Organization",
    "NaturalFeature",
    "WeatherEvent",
)

KNOWN_COVERAGE_STATUSES: Final[frozenset[str]] = frozenset(
    {
        "empty_query",
        "unavailable_database",
        "degraded_no_candidates",
        "no_relevant_candidates",
        "conflicting_evidence",
        "uncertain_applicability",
        "adequate_with_qualifications",
        "adequate",
        "partial",
        "scope_mismatch",
        "insufficient",
    }
)

KNOWN_EXECUTION_STATUSES: Final[frozenset[str]] = frozenset(
    {"completed", "degraded", "failed", "rejected_empty"}
)

KNOWN_CONCLUSION_READINESS: Final[frozenset[str]] = frozenset(
    {
        "ready_for_synthesis",
        "qualified_for_synthesis",
        "conflict_unresolved_do_not_conclude",
        "service_degraded_do_not_conclude",
        "insufficient_do_not_conclude",
    }
)

KNOWN_RETRIEVAL_STATUSES: Final[frozenset[str]] = frozenset(
    {
        "success",
        "insufficient_evidence",
        "no_relevant_context",
        "retrieval_component_unavailable",
        "database_unavailable",
    }
)


class SpecialistRole(str, Enum):
    """Exactly the five domain specialist roles (Decision Mediator intentionally excluded)."""

    RISK_ANALYSIS = "risk_analysis"
    INFRASTRUCTURE_PLANNING = "infrastructure_planning"
    BUDGET_PRIORITIZATION = "budget_prioritization"
    POLICY_COMPLIANCE = "policy_compliance"
    MITIGATION_PREPAREDNESS = "mitigation_preparedness"


class ReasoningEligibility(str, Enum):
    """Conservative typed eligibility governing downstream specialist reasoning."""

    GROUNDED_SYNTHESIS = "grounded_synthesis"
    QUALIFIED_SYNTHESIS_ONLY = "qualified_synthesis_only"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    UNRESOLVED_CONFLICT = "unresolved_conflict"
    SERVICE_DEGRADED = "service_degraded"
    CONTRACT_INCOMPATIBLE = "contract_incompatible"


class PageStatus(str, Enum):
    """Normalized physical page provenance states distinguishing sentinels from valid pages."""

    KNOWN = "known"
    UNKNOWN_SENTINEL_INGESTION = "unknown_sentinel_ingestion"
    UNKNOWN_SENTINEL_RETRIEVAL = "unknown_sentinel_retrieval"
    MISSING = "missing"
    INVALID = "invalid"


class EvidencePolarity(str, Enum):
    """Canonical R2.2 claim-specific evidence stance values."""

    SUPPORTS = "supports"
    CONTRADICTS = "contradicts"
    UNCERTAIN = "uncertain"
    MISSING = "missing"


class AgentInputContractError(ValueError):
    """Raised when an incoming retrieval payload or request violates R4.1 contract rules."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "CONTRACT_VALIDATION_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.details: dict[str, Any] = dict(details or {})


class _StrictContractModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class NormalizedPageReference(_StrictContractModel):
    """Physical page reference preserving positive pages and never fabricating unknown pages."""

    page_number: int | None = None
    page_status: PageStatus
    citation_label: str

    @field_validator("page_number")
    @classmethod
    def _validate_positive_or_none(cls, value: int | None) -> int | None:
        if value is not None and (isinstance(value, bool) or value < 1):
            raise ValueError("page_number must be >= 1 when known or None when unknown/missing.")
        return value


class AgentRequestContext(_StrictContractModel):
    """Normalized request identity, user query, and specialist target role."""

    request_id: str = Field(min_length=1)
    query: str = Field(min_length=1)
    specialist_role: SpecialistRole
    contract_version: str = AGENT_INPUT_CONTRACT_VERSION
    mandatory_evidence_ids: tuple[str, ...] = ()
    role_focus_parameters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("request_id", "query")
    @classmethod
    def _require_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must contain non-whitespace characters.")
        return stripped


class AgentChunkRecord(_StrictContractModel):
    """Validated retrieved chunk preserving exact source text and uncalibrated scores."""

    chunk_id: str = Field(min_length=1)
    text: str
    document_id: str = Field(min_length=1)
    source_title: str | None = None
    source_origin: str | None = None
    page: NormalizedPageReference
    retrieval_sources: tuple[str, ...] = ()
    entity_ids: tuple[str, ...] = ()
    review_status: str | None = None
    final_score: float
    score_components: dict[str, float] = Field(default_factory=dict)
    score_calibration: str = "uncalibrated_heuristic_fusion"

    @field_validator("final_score")
    @classmethod
    def _require_finite_score(cls, value: float) -> float:
        if isinstance(value, bool) or not math.isfinite(float(value)):
            raise ValueError("final_score must be a finite numeric value.")
        return float(value)


class AgentEntityRecord(_StrictContractModel):
    """Domain entity surfaced from GraphRAG context."""

    entity_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    name: str = Field(min_length=1)
    entity_type: str | None = None
    description: str | None = None
    source_chunk_id: str | None = None
    properties: dict[str, Any] = Field(default_factory=dict)


class AgentRelationshipRecord(_StrictContractModel):
    """Domain relationship surfaced from GraphRAG context with semantic cautions."""

    relationship_type: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    description: str | None = None
    source_chunk_id: str | None = None
    semantic_caution: str | None = None


class ClaimEvidenceLink(_StrictContractModel):
    """Claim-specific polarity edge linking one Claim and one Evidence record."""

    claim_id: str = Field(min_length=1)
    evidence_id: str = Field(min_length=1)
    supports: bool | None = None
    polarity: EvidencePolarity


class AgentClaimRecord(_StrictContractModel):
    """Retained claim with verified evidence references and per-evidence polarities."""

    claim_id: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    confidence: float | None = None
    subject_entity_id: str | None = None
    source_chunk_id: str | None = None
    document_id: str | None = None
    source_title: str | None = None
    page: NormalizedPageReference
    evidence_ids: tuple[str, ...] = ()
    evidence_links: tuple[ClaimEvidenceLink, ...] = ()
    evidence_polarities: dict[str, EvidencePolarity] = Field(default_factory=dict)
    omitted_evidence_count: int = Field(default=0, ge=0)


class AgentEvidenceRecord(_StrictContractModel):
    """Retained evidence with exact verbatim quotation, provenance, and claim-specific links."""

    evidence_id: str = Field(min_length=1)
    text: str
    chunk_id: str | None = None
    document_id: str | None = None
    source_title: str | None = None
    source_origin: str | None = None
    page: NormalizedPageReference
    evidence_span: tuple[int, int] | None = None
    claim_ids: tuple[str, ...] = ()
    claim_links: tuple[ClaimEvidenceLink, ...] = ()
    claim_polarities: dict[str, EvidencePolarity] = Field(default_factory=dict)
    review_status: str | None = None
    is_quarantined: bool = False
    applicability_role: str | None = None


class AgentSourceRecord(_StrictContractModel):
    """Source document metadata safe for downstream reasoning (filesystem paths excluded)."""

    document_id: str = Field(min_length=1)
    title: str | None = None
    document_type: str | None = None
    publication_date: str | None = None
    jurisdiction: str | None = None
    edition_or_version: str | None = None
    original_document_id: str | None = None


class RequirementCoverageItem(_StrictContractModel):
    """Normalized per-requirement assessment from GraphRAG contextual applicability."""

    dimension: str
    requirement: str
    mandatory: bool = True
    status: str
    reason: str = ""
    supporting_evidence_ids: tuple[str, ...] = ()
    supporting_chunk_ids: tuple[str, ...] = ()


class RetrievalAssessmentSummary(_StrictContractModel):
    """Authoritative upstream GraphRAG status, applicability, and quarantine summary."""

    retrieval_status: str
    retrieval_execution_status: str
    coverage_status: str
    conclusion_readiness: str
    recommended_retrieval_status: str
    applicability_contract_version: str | None = None
    evidence_basis: str | None = None
    applicability_summary: str = ""
    requirement_assessments: tuple[RequirementCoverageItem, ...] = ()
    missing_requirements: tuple[str, ...] = ()
    potential_conflict_detected: bool = False
    ambiguity_preserved: bool = False
    component_degraded: bool = False
    component_statuses: dict[str, str] = Field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    quarantined_chunk_ids: tuple[str, ...] = ()
    conflicting_evidence_ids: tuple[str, ...] = ()
    upstream_omitted_evidence_ids: tuple[str, ...] = ()


class ReasoningEligibilityDecision(_StrictContractModel):
    """Conservative typed consumer decision separating allowed synthesis from blocked states."""

    eligibility: ReasoningEligibility
    permits_grounded_synthesis: bool
    permits_qualified_synthesis: bool
    requires_explicit_qualification: bool
    diagnostic_only: bool
    status_contract_consistent: bool
    downgrade_reasons: tuple[str, ...] = ()
    summary: str


class ResourceBudgetSummary(_StrictContractModel):
    """Token-budget accounting integrating R3.1 whole-item evidence packing."""

    max_evidence_tokens: int = Field(ge=1)
    estimated_tokens_used: int = Field(ge=0)
    retained_evidence_ids: tuple[str, ...] = ()
    omitted_evidence_ids: tuple[str, ...] = ()
    missing_mandatory_evidence_ids: tuple[str, ...] = ()
    omitted_mandatory_evidence_ids: tuple[str, ...] = ()
    truncated_any_item: bool = False
    metadata_included_in_prompt: bool = False
    estimation_mode: str = "heuristic_estimate_not_upper_bound"
    exact_tokenization_required: bool = True
    mandatory_prioritization_policy: str = "mandatory_first_preserving_relative_order"


class ModelVisibleContext(_StrictContractModel):
    """
    Prompt-safe subset of the agent input strictly excluding credentials, env vars,
    auth headers, internal filesystem paths, and unbudgeted metadata.
    """

    contract_version: str = AGENT_INPUT_CONTRACT_VERSION
    specialist_role: SpecialistRole
    query: str
    evidence_data_notice: str
    serialized_evidence_blocks: tuple[str, ...] = ()
    claim_summaries: tuple[dict[str, Any], ...] = ()
    relationship_cautions: tuple[str, ...] = ()
    eligibility: ReasoningEligibility
    required_qualifications: tuple[str, ...] = ()
    missing_requirements: tuple[str, ...] = ()
    omitted_evidence_notice: str | None = None


class KnownOperationalLimitations(_StrictContractModel):
    """Phase J unresolved project-wide knowledge and deployment obligations."""

    financial_funds_caution: str = (
        "Aggregated FUNDS edges do not independently establish approved allocations, "
        "disbursements, or exact financial-period bindings without claim and evidence verification."
    )
    policy_compliance_caution: str = (
        "REGULATES and APPLIES_TO edges indicate policy relevance only and do not "
        "independently establish regulatory compliance or approval."
    )
    deferred_entity_categories: tuple[str, ...] = DEFERRED_ENTITY_TYPES
    polarity_backfill_pending: bool = True
    corpus_and_cardinality_pending: bool = True
    live_qwen_inference_pending: bool = True


class CanonicalAgentInput(_StrictContractModel):
    """Authoritative canonical input object passed to future Project Oracle specialist agents."""

    request: AgentRequestContext
    chunks: tuple[AgentChunkRecord, ...] = ()
    entities: tuple[AgentEntityRecord, ...] = ()
    relationships: tuple[AgentRelationshipRecord, ...] = ()
    claims: tuple[AgentClaimRecord, ...] = ()
    evidence: tuple[AgentEvidenceRecord, ...] = ()
    sources: tuple[AgentSourceRecord, ...] = ()
    retrieval_assessment: RetrievalAssessmentSummary
    eligibility_decision: ReasoningEligibilityDecision
    resource_budget: ResourceBudgetSummary
    model_visible_context: ModelVisibleContext
    operational_limitations: KnownOperationalLimitations = Field(
        default_factory=KnownOperationalLimitations
    )
    internal_diagnostics: dict[str, Any] = Field(default_factory=dict)


assert tuple(e.value for e in EvidencePolarity) == SUPPORTED_BY_POLARITY_VALUES
