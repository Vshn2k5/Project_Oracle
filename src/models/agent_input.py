"""
Canonical Agent Input Contract Models for Project Oracle (Rectification R4.1).

Defines a single, shared, immutable Pydantic v2 input boundary between
Project Oracle's GraphRAG retrieval layer and future specialist AI agents
(Risk Analysis, Infrastructure Planning, Budget Prioritization, Policy and
Compliance, and Mitigation and Preparedness) without implementing specialist
reasoning, orchestration, or Decision Mediator outputs.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import Enum
import math
from types import MappingProxyType
from typing import Any, Final

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

from src.models.knowledge_graph import SUPPORTED_BY_POLARITY_VALUES

AGENT_INPUT_CONTRACT_VERSION: Final[str] = "r4.1_canonical_agent_input_v1"
SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS: Final[tuple[str, ...]] = (
    AGENT_INPUT_CONTRACT_VERSION,
    "r4.1_canonical_agent_input_v1.1",
)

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


class ClaimAssertionPermission(str, Enum):
    """Per-claim reasoning boundary separating grounded affirmation from negative refutation."""

    ASSERTABLE_GROUNDED = "assertable_grounded"
    ASSERTABLE_QUALIFIED = "assertable_qualified"
    NEGATIVE_REFUTABLE_ONLY = "negative_refutable_only"
    CONFLICTED_PRESERVE_BOTH = "conflicted_preserve_both"
    UNASSERTABLE_INSUFFICIENT = "unassertable_insufficient"


def _freeze_value(value: Any) -> Any:
    """Recursively freeze mutable mappings/lists into MappingProxyType and tuples."""
    if isinstance(value, Mapping):
        return MappingProxyType({k: _freeze_value(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_value(item) for item in value)
    return value


def _thaw_value(value: Any) -> Any:
    """Recursively convert frozen proxies/tuples back to JSON-compatible primitives."""
    if isinstance(value, Mapping):
        return {k: _thaw_value(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_thaw_value(item) for item in value]
    return value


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
    model_config = ConfigDict(frozen=True, extra="forbid", arbitrary_types_allowed=True)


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
    role_focus_parameters: Mapping[str, Any] = Field(default_factory=lambda: MappingProxyType({}))

    @field_validator("request_id", "query")
    @classmethod
    def _require_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must contain non-whitespace characters.")
        return stripped

    @field_validator("contract_version")
    @classmethod
    def _require_supported_contract_version(cls, value: str) -> str:
        if value not in SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS:
            raise ValueError(
                f"Unsupported contract_version {value!r}; expected one of {SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS}."
            )
        return value

    @field_validator("role_focus_parameters", mode="after")
    @classmethod
    def _freeze_role_params(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_value(value)

    @field_serializer("role_focus_parameters")
    def _serialize_role_params(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_value(value)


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
    score_components: Mapping[str, float] = Field(default_factory=lambda: MappingProxyType({}))
    score_calibration: str = "uncalibrated_heuristic_fusion"

    @field_validator("final_score")
    @classmethod
    def _require_finite_score(cls, value: float) -> float:
        if isinstance(value, bool) or not math.isfinite(float(value)):
            raise ValueError("final_score must be a finite numeric value.")
        return float(value)

    @field_validator("score_components", mode="after")
    @classmethod
    def _freeze_score_components(cls, value: Mapping[str, float]) -> Mapping[str, float]:
        return MappingProxyType({str(k): float(v) for k, v in value.items()})

    @field_serializer("score_components")
    def _serialize_score_components(self, value: Mapping[str, float]) -> dict[str, float]:
        return _thaw_value(value)


class AgentEntityRecord(_StrictContractModel):
    """Domain entity surfaced from GraphRAG context."""

    entity_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    name: str = Field(min_length=1)
    entity_type: str | None = None
    description: str | None = None
    source_chunk_id: str | None = None
    properties: Mapping[str, Any] = Field(default_factory=lambda: MappingProxyType({}))

    @field_validator("properties", mode="after")
    @classmethod
    def _freeze_properties(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_value(value)

    @field_serializer("properties")
    def _serialize_properties(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_value(value)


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
    evidence_polarities: Mapping[str, EvidencePolarity] = Field(default_factory=lambda: MappingProxyType({}))
    assertion_permission: ClaimAssertionPermission = ClaimAssertionPermission.ASSERTABLE_GROUNDED
    omitted_evidence_count: int = Field(default=0, ge=0)

    @field_validator("evidence_polarities", mode="after")
    @classmethod
    def _freeze_evidence_polarities(cls, value: Mapping[str, EvidencePolarity]) -> Mapping[str, EvidencePolarity]:
        return MappingProxyType({str(k): EvidencePolarity(v) for k, v in value.items()})

    @field_serializer("evidence_polarities")
    def _serialize_evidence_polarities(self, value: Mapping[str, EvidencePolarity]) -> dict[str, str]:
        return {k: v.value if isinstance(v, EvidencePolarity) else str(v) for k, v in value.items()}

    @model_validator(mode="after")
    def _validate_claim_assertion_permission(self) -> AgentClaimRecord:
        polarities = {lnk.polarity for lnk in self.evidence_links}
        if self.assertion_permission in (
            ClaimAssertionPermission.ASSERTABLE_GROUNDED,
            ClaimAssertionPermission.ASSERTABLE_QUALIFIED,
        ):
            if EvidencePolarity.SUPPORTS not in polarities:
                raise ValueError(
                    f"Claim {self.claim_id!r} cannot have assertion_permission={self.assertion_permission.value} "
                    "without at least one SUPPORTS evidence link."
                )
        elif self.assertion_permission == ClaimAssertionPermission.NEGATIVE_REFUTABLE_ONLY:
            if EvidencePolarity.CONTRADICTS not in polarities or EvidencePolarity.SUPPORTS in polarities:
                raise ValueError(
                    f"Claim {self.claim_id!r} with NEGATIVE_REFUTABLE_ONLY requires contradicting evidence and zero supporting links."
                )
        return self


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
    claim_polarities: Mapping[str, EvidencePolarity] = Field(default_factory=lambda: MappingProxyType({}))
    review_status: str | None = None
    is_quarantined: bool = False
    applicability_role: str | None = None

    @field_validator("claim_polarities", mode="after")
    @classmethod
    def _freeze_claim_polarities(cls, value: Mapping[str, EvidencePolarity]) -> Mapping[str, EvidencePolarity]:
        return MappingProxyType({str(k): EvidencePolarity(v) for k, v in value.items()})

    @field_serializer("claim_polarities")
    def _serialize_claim_polarities(self, value: Mapping[str, EvidencePolarity]) -> dict[str, str]:
        return {k: v.value if isinstance(v, EvidencePolarity) else str(v) for k, v in value.items()}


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
    component_statuses: Mapping[str, str] = Field(default_factory=lambda: MappingProxyType({}))
    effective_requirement_statuses: Mapping[str, str] = Field(default_factory=lambda: MappingProxyType({}))
    warnings: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    quarantined_chunk_ids: tuple[str, ...] = ()
    conflicting_evidence_ids: tuple[str, ...] = ()
    upstream_omitted_evidence_ids: tuple[str, ...] = ()

    @field_validator("component_statuses", "effective_requirement_statuses", mode="after")
    @classmethod
    def _freeze_status_maps(cls, value: Mapping[str, str]) -> Mapping[str, str]:
        return MappingProxyType({str(k): str(v) for k, v in value.items()})

    @field_serializer("component_statuses", "effective_requirement_statuses")
    def _serialize_status_maps(self, value: Mapping[str, str]) -> dict[str, str]:
        return _thaw_value(value)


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

    @model_validator(mode="after")
    def _validate_decision_matrix(self) -> ReasoningEligibilityDecision:
        expected_matrix = {
            ReasoningEligibility.GROUNDED_SYNTHESIS: (True, True, False, False, True),
            ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY: (False, True, True, False, True),
            ReasoningEligibility.INSUFFICIENT_EVIDENCE: (False, False, True, True, True),
            ReasoningEligibility.UNRESOLVED_CONFLICT: (False, False, True, True, True),
            ReasoningEligibility.SERVICE_DEGRADED: (False, False, True, True, True),
            ReasoningEligibility.CONTRACT_INCOMPATIBLE: (False, False, True, True, False),
        }
        expected = expected_matrix[self.eligibility]
        actual = (
            self.permits_grounded_synthesis,
            self.permits_qualified_synthesis,
            self.requires_explicit_qualification,
            self.diagnostic_only,
            self.status_contract_consistent,
        )
        if actual != expected:
            raise ValueError(
                f"Contradictory ReasoningEligibilityDecision flags for {self.eligibility.value}: "
                f"got {actual}, expected {expected}."
            )
        return self


class ResourceBudgetSummary(_StrictContractModel):
    """Token-budget accounting integrating R3.1 whole-item evidence packing."""

    max_evidence_tokens: int = Field(ge=1)
    estimated_tokens_used: int = Field(ge=0)
    retained_evidence_ids: tuple[str, ...] = ()
    omitted_evidence_ids: tuple[str, ...] = ()
    missing_mandatory_evidence_ids: tuple[str, ...] = ()
    omitted_mandatory_evidence_ids: tuple[str, ...] = ()
    omitted_chunk_ids: tuple[str, ...] = ()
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
    serialized_chunk_blocks: tuple[str, ...] = ()
    model_visible_chunk_ids: tuple[str, ...] = ()
    model_visible_support_count: int = Field(default=0, ge=0)
    model_visible_support_basis: str = "none"
    claim_summaries: tuple[Mapping[str, Any], ...] = ()
    relationship_cautions: tuple[str, ...] = ()
    eligibility: ReasoningEligibility
    required_qualifications: tuple[str, ...] = ()
    missing_requirements: tuple[str, ...] = ()
    omitted_evidence_notice: str | None = None
    redacted_evidence_ids: tuple[str, ...] = ()
    redacted_claim_ids: tuple[str, ...] = ()
    redacted_chunk_ids: tuple[str, ...] = ()
    estimated_total_model_visible_tokens: int = Field(default=0, ge=0)

    @field_validator("claim_summaries", mode="after")
    @classmethod
    def _freeze_claim_summaries(cls, value: tuple[Mapping[str, Any], ...]) -> tuple[Mapping[str, Any], ...]:
        return tuple(_freeze_value(item) for item in value)

    @field_serializer("claim_summaries")
    def _serialize_claim_summaries(self, value: tuple[Mapping[str, Any], ...]) -> list[dict[str, Any]]:
        return [_thaw_value(item) for item in value]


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
    constructed_via_adapter: bool = False
    internal_diagnostics: Mapping[str, Any] = Field(default_factory=lambda: MappingProxyType({}))

    @field_validator("internal_diagnostics", mode="after")
    @classmethod
    def _freeze_diagnostics(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_value(value)

    @field_serializer("internal_diagnostics")
    def _serialize_diagnostics(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_value(value)

    def isolated_copy(self) -> CanonicalAgentInput:
        """Return a fresh, validated, deep-isolated immutable copy of this canonical input."""
        return type(self).model_validate(self.model_dump(mode="python"))


assert tuple(e.value for e in EvidencePolarity) == SUPPORTED_BY_POLARITY_VALUES
