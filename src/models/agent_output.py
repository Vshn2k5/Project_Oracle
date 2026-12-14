"""
Canonical Specialist Agent Output Contract Models for Project Oracle (Rectification R4.2).

Defines:
1. Untrusted structured draft schemas (`SpecialistDraftOutput` and nested draft models)
   strictly compatible with `OpenAICompatibleLLMProvider.generate_structured(..., strict_validation=True)`.
2. Validated, deeply immutable, evidence-bound canonical output models (`CanonicalAgentOutput`)
   consumed by downstream orchestration, Decision Mediator, and symbolic verification layers.

This module intentionally imports only from `src.models.*` to preserve leaf-module layering
and prevent circular imports with extraction or retrieval modules.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import Enum
import math
from types import MappingProxyType
from typing import Annotated, Any, Final, TypeVar

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from src.models.agent_input import (
    AGENT_INPUT_CONTRACT_VERSION,
    KnownOperationalLimitations,
    NormalizedPageReference,
    ReasoningEligibility,
    SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS,
    SpecialistRole,
    _StrictContractModel,
    _freeze_value,
    _thaw_value,
)

AGENT_OUTPUT_CONTRACT_VERSION: Final[str] = "r4.2_canonical_agent_output_v1"
SUPPORTED_AGENT_OUTPUT_CONTRACT_VERSIONS: Final[tuple[str, ...]] = (
    AGENT_OUTPUT_CONTRACT_VERSION,
)


class AgentResponseStatus(str, Enum):
    """Canonical specialist response status ceiling-bounded by ReasoningEligibility."""

    GROUNDED_SYNTHESIS = "grounded_synthesis"
    QUALIFIED_SYNTHESIS = "qualified_synthesis"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    UNRESOLVED_CONFLICT = "unresolved_conflict"
    SERVICE_DEGRADED = "service_degraded"
    CONTRACT_INCOMPATIBLE = "contract_incompatible"
    INFERENCE_FAILED = "inference_failed"


class AssertionKind(str, Enum):
    """Distinguishes affirmative synthesis from refutations, conflicts, and gap notes."""

    AFFIRMATIVE_GROUNDED = "affirmative_grounded"
    QUALIFIED_OBSERVATION = "qualified_observation"
    NEGATIVE_REFUTATION = "negative_refutation"
    CONFLICT_REPORT = "conflict_report"
    UNVERIFIED_GAP_NOTE = "unverified_gap_note"


class FinancialAssertionStatus(str, Enum):
    """Phase J guardrail distinguishing bare FUNDS edges from verified approvals."""

    NOT_APPLICABLE = "not_applicable"
    VERIFIED_APPROVED = "verified_approved"
    PROPOSED_OR_ESTIMATED_ONLY = "proposed_or_estimated_only"
    UNVERIFIED_FROM_FUNDS_EDGE = "unverified_from_funds_edge"
    CONTRADICTED_OR_DISPUTED = "contradicted_or_disputed"
    INSUFFICIENT_FINANCIAL_EVIDENCE = "insufficient_financial_evidence"


class PolicyAssertionStatus(str, Enum):
    """Phase J guardrail distinguishing bare REGULATES/APPLIES_TO edges from verified compliance."""

    NOT_APPLICABLE = "not_applicable"
    VERIFIED_COMPLIANT = "verified_compliant"
    CONDITIONALLY_APPLICABLE = "conditionally_applicable"
    UNVERIFIED_FROM_POLICY_EDGE = "unverified_from_policy_edge"
    NON_COMPLIANT_OR_CONFLICTED = "non_compliant_or_conflicted"
    INSUFFICIENT_POLICY_EVIDENCE = "insufficient_policy_evidence"


class GapType(str, Enum):
    """Typed structured categories for identified evidence or applicability gaps."""

    MISSING_MANDATORY_REQUIREMENT = "missing_mandatory_requirement"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    OMITTED_BY_TOKEN_BUDGET = "omitted_by_token_budget"
    SCOPE_OR_TEMPORAL_MISMATCH = "scope_or_temporal_mismatch"
    UNRESOLVED_CONFLICT = "unresolved_conflict"
    SERVICE_OR_RETRIEVAL_DEGRADATION = "service_or_retrieval_degradation"
    POLICY_OR_FINANCIAL_UNVERIFIED = "policy_or_financial_unverified"
    DEFERRED_ONTOLOGY_ENTITY = "deferred_ontology_entity"


class AgentOutputValidationError(ValueError):
    """Raised when specialist output violates deterministic R4.2 contract rules."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "OUTPUT_VALIDATION_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.details: dict[str, Any] = dict(details or {})


# ---------------------------------------------------------------------------
# 1. Untrusted LLM Structured Draft Schemas (strictly JSON-Schema friendly)
# ---------------------------------------------------------------------------


class _StrictDraftModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


_EnumT = TypeVar("_EnumT", bound=Enum)


def _strict_enum_str(enum_cls: type[_EnumT]) -> BeforeValidator:
    """
    Validate exact enum instance or exact valid enum string under Pydantic ``strict=True``.

    ``OpenAICompatibleLLMProvider.generate_structured(..., strict_validation=True)`` invokes
    ``model_validate(json.loads(content), strict=True)``, where raw JSON strings require an
    explicit string-to-Enum conversion while still rejecting non-string types and unknown values.
    """

    def _validate(value: Any) -> _EnumT:
        if isinstance(value, enum_cls):
            return value
        if isinstance(value, str):
            try:
                return enum_cls(value)
            except ValueError as exc:
                raise ValueError(
                    f"Invalid {enum_cls.__name__} value {value!r}; expected one of {[e.value for e in enum_cls]}."
                ) from exc
        raise ValueError(f"Expected {enum_cls.__name__} or str, got {type(value).__name__}.")

    return BeforeValidator(_validate)


StrictAgentResponseStatus = Annotated[AgentResponseStatus, _strict_enum_str(AgentResponseStatus)]
StrictAssertionKind = Annotated[AssertionKind, _strict_enum_str(AssertionKind)]
StrictFinancialAssertionStatus = Annotated[
    FinancialAssertionStatus, _strict_enum_str(FinancialAssertionStatus)
]
StrictPolicyAssertionStatus = Annotated[
    PolicyAssertionStatus, _strict_enum_str(PolicyAssertionStatus)
]
StrictGapType = Annotated[GapType, _strict_enum_str(GapType)]


class DraftSourceCitation(_StrictDraftModel):
    """Untrusted source citation emitted by an LLM before provenance validation."""

    evidence_id: str | None = None
    chunk_id: str | None = None
    document_id: str | None = None
    page_number: int | None = None
    quote_reference: str | None = None

    @field_validator("page_number", mode="before")
    @classmethod
    def _reject_bool_page(cls, value: Any) -> int | None:
        if isinstance(value, bool):
            raise ValueError("page_number cannot be boolean.")
        return value


class DraftFinding(_StrictDraftModel):
    """Untrusted specialist finding draft awaiting deterministic R4.2 validation."""

    finding_id: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    assertion_kind: StrictAssertionKind
    cited_evidence_ids: list[str] = Field(default_factory=list)
    cited_chunk_ids: list[str] = Field(default_factory=list)
    cited_claim_ids: list[str] = Field(default_factory=list)
    citations: list[DraftSourceCitation] = Field(default_factory=list)
    financial_status: StrictFinancialAssertionStatus = FinancialAssertionStatus.NOT_APPLICABLE
    policy_status: StrictPolicyAssertionStatus = PolicyAssertionStatus.NOT_APPLICABLE
    qualifications: list[str] = Field(default_factory=list)

    @field_validator("finding_id", "statement")
    @classmethod
    def _require_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must contain non-whitespace characters.")
        return stripped


class DraftRecommendation(_StrictDraftModel):
    """Untrusted recommendation draft awaiting deterministic R4.2 validation."""

    recommendation_id: str = Field(min_length=1)
    action: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    cited_evidence_ids: list[str] = Field(default_factory=list)
    cited_chunk_ids: list[str] = Field(default_factory=list)
    cited_claim_ids: list[str] = Field(default_factory=list)
    financial_status: StrictFinancialAssertionStatus = FinancialAssertionStatus.NOT_APPLICABLE
    policy_status: StrictPolicyAssertionStatus = PolicyAssertionStatus.NOT_APPLICABLE
    prerequisites_or_qualifications: list[str] = Field(default_factory=list)

    @field_validator("recommendation_id", "action", "rationale")
    @classmethod
    def _require_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must contain non-whitespace characters.")
        return stripped


class DraftInformationGap(_StrictDraftModel):
    """Untrusted information gap entry emitted by a specialist draft."""

    gap_type: StrictGapType
    description: str = Field(min_length=1)
    related_requirement: str | None = None

    @field_validator("description")
    @classmethod
    def _require_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Gap description cannot be blank.")
        return stripped


class DraftConflictNote(_StrictDraftModel):
    """Untrusted conflict note documenting competing claims/evidence."""

    topic: str = Field(min_length=1)
    conflicting_claim_ids: list[str] = Field(default_factory=list)
    conflicting_evidence_ids: list[str] = Field(default_factory=list)
    summary: str = Field(min_length=1)

    @field_validator("topic", "summary")
    @classmethod
    def _require_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Conflict fields cannot be blank.")
        return stripped


class SpecialistDraftOutput(_StrictDraftModel):
    """
    Shared schema passed directly to ``OpenAICompatibleLLMProvider.generate_structured(...)``.

    Instances of this model are explicitly UNTRUSTED LLM drafts until validated against
    ``CanonicalAgentInput`` by ``AgentOutputValidator``.
    """

    proposed_status: StrictAgentResponseStatus
    summary: str = Field(min_length=1)
    findings: list[DraftFinding] = Field(default_factory=list)
    recommendations: list[DraftRecommendation] = Field(default_factory=list)
    qualifications: list[str] = Field(default_factory=list)
    information_gaps: list[DraftInformationGap] = Field(default_factory=list)
    conflicts: list[DraftConflictNote] = Field(default_factory=list)
    model_confidence: float | None = None
    confidence_rationale: str | None = None

    @field_validator("summary")
    @classmethod
    def _require_non_blank_summary(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Draft summary cannot be blank.")
        return stripped

    @field_validator("model_confidence", mode="before")
    @classmethod
    def _validate_unit_confidence(cls, value: Any) -> float | None:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("model_confidence must be numeric or None.")
        num = float(value)
        if not math.isfinite(num) or num < 0.0 or num > 1.0:
            raise ValueError("model_confidence must be finite and within [0.0, 1.0].")
        return num


# ---------------------------------------------------------------------------
# 2. Validated Immutable Canonical Output Contract Models
# ---------------------------------------------------------------------------


class UncalibratedModelConfidence(_StrictContractModel):
    """Raw LLM self-reported confidence explicitly marked uncalibrated."""

    raw_score: float | None = None
    calibration_status: str = "uncalibrated_llm_self_report"
    is_calibrated_probability: bool = False
    rationale: str | None = None

    @field_validator("raw_score", mode="before")
    @classmethod
    def _validate_raw_score(cls, value: Any) -> float | None:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("raw_score must be numeric or None.")
        num = float(value)
        if not math.isfinite(num) or num < 0.0 or num > 1.0:
            raise ValueError("raw_score must be finite and within [0.0, 1.0].")
        return num

    @model_validator(mode="after")
    def _require_uncalibrated_flag(self) -> UncalibratedModelConfidence:
        if self.is_calibrated_probability:
            raise ValueError("Specialist outputs must never mark LLM confidence as calibrated probability.")
        return self


class ValidatedSourceCitation(_StrictContractModel):
    """Provenance-verified citation strictly linked to CanonicalAgentInput."""

    evidence_id: str | None = None
    chunk_id: str | None = None
    document_id: str | None = None
    page: NormalizedPageReference
    source_title: str | None = None
    provenance_verified_against_input: bool = True
    verified_quote_reference: str | None = None
    quote_verification_mode: str = "not_supplied"

    @model_validator(mode="after")
    def _require_at_least_one_id(self) -> ValidatedSourceCitation:
        if not (self.evidence_id or self.chunk_id or self.document_id):
            raise ValueError("ValidatedSourceCitation must carry at least one verified identifier.")
        return self


class ValidatedFinding(_StrictContractModel):
    """Deterministic provenance- and polarity-validated specialist finding."""

    finding_id: str = Field(min_length=1)
    statement: str = Field(min_length=1)
    assertion_kind: AssertionKind
    cited_evidence_ids: tuple[str, ...] = ()
    cited_chunk_ids: tuple[str, ...] = ()
    cited_claim_ids: tuple[str, ...] = ()
    citations: tuple[ValidatedSourceCitation, ...] = ()
    financial_status: FinancialAssertionStatus = FinancialAssertionStatus.NOT_APPLICABLE
    policy_status: PolicyAssertionStatus = PolicyAssertionStatus.NOT_APPLICABLE
    qualifications: tuple[str, ...] = ()


class ValidatedRecommendation(_StrictContractModel):
    """Provenance-validated operational recommendation (empty unless grounded/qualified)."""

    recommendation_id: str = Field(min_length=1)
    action: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    cited_evidence_ids: tuple[str, ...] = ()
    cited_chunk_ids: tuple[str, ...] = ()
    cited_claim_ids: tuple[str, ...] = ()
    citations: tuple[ValidatedSourceCitation, ...] = ()
    financial_status: FinancialAssertionStatus = FinancialAssertionStatus.NOT_APPLICABLE
    policy_status: PolicyAssertionStatus = PolicyAssertionStatus.NOT_APPLICABLE
    prerequisites_or_qualifications: tuple[str, ...] = ()


class ValidatedInformationGap(_StrictContractModel):
    """Structured information gap preserved across retrieval, abstention, and synthesis."""

    gap_type: GapType
    description: str = Field(min_length=1)
    related_requirement: str | None = None


class ValidatedConflictNote(_StrictContractModel):
    """Structured factual conflict note preserving unresolved competing positions."""

    topic: str = Field(min_length=1)
    conflicting_claim_ids: tuple[str, ...] = ()
    conflicting_evidence_ids: tuple[str, ...] = ()
    summary: str = Field(min_length=1)


class OutputValidationMetadata(_StrictContractModel):
    """Honest accounting of deterministic validation checks and scope boundaries."""

    validator_version: str = AGENT_OUTPUT_CONTRACT_VERSION
    validated_against_input_contract: str = AGENT_INPUT_CONTRACT_VERSION
    constructed_via_validator: bool = False
    deterministic_validator_passed: bool
    semantic_entailment_verified: bool = False
    symbolic_verification_completed: bool = False
    domain_validated: bool = False
    status_downgraded: bool = False
    original_proposed_status: AgentResponseStatus | None = None
    violations_detected: tuple[str, ...] = ()
    validation_warnings: tuple[str, ...] = ()
    retained_finding_count: int = Field(default=0, ge=0)
    rejected_finding_count: int = Field(default=0, ge=0)
    retained_recommendation_count: int = Field(default=0, ge=0)
    rejected_recommendation_count: int = Field(default=0, ge=0)
    provider_verification: Mapping[str, Any] = Field(
        default_factory=lambda: MappingProxyType({})
    )

    @field_validator("provider_verification", mode="after")
    @classmethod
    def _freeze_provider_verif(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_value(value)

    @field_serializer("provider_verification")
    def _serialize_provider_verif(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_value(value)

    @model_validator(mode="after")
    def _enforce_honesty_boundaries(self) -> OutputValidationMetadata:
        if self.semantic_entailment_verified:
            raise ValueError("R4.2 deterministic validation cannot claim semantic_entailment_verified=True.")
        if self.symbolic_verification_completed:
            raise ValueError("R4.2 cannot claim symbolic_verification_completed=True prior to R4.3.")
        if self.domain_validated:
            raise ValueError("R4.2 schema/provenance check cannot claim domain_validated=True.")
        return self


class CanonicalAgentOutput(_StrictContractModel):
    """Authoritative deeply immutable canonical output emitted for downstream Oracle layers."""

    contract_version: str = AGENT_OUTPUT_CONTRACT_VERSION
    request_id: str = Field(min_length=1)
    input_contract_version: str = AGENT_INPUT_CONTRACT_VERSION
    specialist_role: SpecialistRole
    query: str = Field(min_length=1)
    input_eligibility: ReasoningEligibility
    response_status: AgentResponseStatus
    summary: str = Field(min_length=1)
    findings: tuple[ValidatedFinding, ...] = ()
    recommendations: tuple[ValidatedRecommendation, ...] = ()
    qualifications: tuple[str, ...] = ()
    information_gaps: tuple[ValidatedInformationGap, ...] = ()
    conflicts: tuple[ValidatedConflictNote, ...] = ()
    uncalibrated_confidence: UncalibratedModelConfidence = Field(
        default_factory=UncalibratedModelConfidence
    )
    validation_metadata: OutputValidationMetadata
    operational_limitations: KnownOperationalLimitations = Field(
        default_factory=KnownOperationalLimitations
    )
    internal_diagnostics: Mapping[str, Any] = Field(
        default_factory=lambda: MappingProxyType({})
    )

    @field_validator("contract_version")
    @classmethod
    def _validate_output_version(cls, value: str) -> str:
        if value not in SUPPORTED_AGENT_OUTPUT_CONTRACT_VERSIONS:
            raise ValueError(
                f"Unsupported output contract_version {value!r}; expected one of {SUPPORTED_AGENT_OUTPUT_CONTRACT_VERSIONS}."
            )
        return value

    @field_validator("input_contract_version")
    @classmethod
    def _validate_input_version(cls, value: str) -> str:
        if value not in SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS:
            raise ValueError(
                f"Unsupported input_contract_version {value!r}; expected one of {SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS}."
            )
        return value

    @field_validator("internal_diagnostics", mode="after")
    @classmethod
    def _freeze_diagnostics(cls, value: Mapping[str, Any]) -> Mapping[str, Any]:
        return _freeze_value(value)

    @field_serializer("internal_diagnostics")
    def _serialize_diagnostics(self, value: Mapping[str, Any]) -> dict[str, Any]:
        return _thaw_value(value)

    @model_validator(mode="after")
    def _validate_status_and_content_invariants(self) -> CanonicalAgentOutput:
        # 1. Ceiling enforcement: output status can NEVER exceed input eligibility
        blocked_eligibilities = {
            ReasoningEligibility.INSUFFICIENT_EVIDENCE,
            ReasoningEligibility.UNRESOLVED_CONFLICT,
            ReasoningEligibility.SERVICE_DEGRADED,
            ReasoningEligibility.CONTRACT_INCOMPATIBLE,
        }
        if self.response_status == AgentResponseStatus.GROUNDED_SYNTHESIS:
            if self.input_eligibility != ReasoningEligibility.GROUNDED_SYNTHESIS:
                raise ValueError(
                    f"response_status=grounded_synthesis forbidden under input_eligibility={self.input_eligibility.value}."
                )
        elif self.response_status == AgentResponseStatus.QUALIFIED_SYNTHESIS:
            if self.input_eligibility in blocked_eligibilities:
                raise ValueError(
                    f"response_status=qualified_synthesis forbidden under blocked input_eligibility={self.input_eligibility.value}."
                )
            if not self.qualifications:
                raise ValueError("QUALIFIED_SYNTHESIS output must declare non-empty qualifications.")

        # 2. Abstention / conflict / degraded / failed responses must never contain recommendations or affirmative synthesis findings
        non_synthesis_statuses = {
            AgentResponseStatus.INSUFFICIENT_EVIDENCE,
            AgentResponseStatus.UNRESOLVED_CONFLICT,
            AgentResponseStatus.SERVICE_DEGRADED,
            AgentResponseStatus.CONTRACT_INCOMPATIBLE,
            AgentResponseStatus.INFERENCE_FAILED,
        }
        if self.response_status in non_synthesis_statuses:
            if self.recommendations:
                raise ValueError(
                    f"Non-synthesis status {self.response_status.value!r} cannot emit recommendations."
                )
            forbidden_kinds = {AssertionKind.AFFIRMATIVE_GROUNDED}
            if self.response_status in (
                AgentResponseStatus.SERVICE_DEGRADED,
                AgentResponseStatus.CONTRACT_INCOMPATIBLE,
                AgentResponseStatus.INFERENCE_FAILED,
            ):
                forbidden_kinds.add(AssertionKind.QUALIFIED_OBSERVATION)
            for finding in self.findings:
                if finding.assertion_kind in forbidden_kinds:
                    raise ValueError(
                        f"Finding {finding.finding_id!r} with assertion_kind={finding.assertion_kind.value} "
                        f"is forbidden under response_status={self.response_status.value}."
                    )

        # 3. Any GROUNDED or QUALIFIED synthesis must retain at least one validated finding or recommendation
        if self.response_status in (
            AgentResponseStatus.GROUNDED_SYNTHESIS,
            AgentResponseStatus.QUALIFIED_SYNTHESIS,
        ):
            if not self.findings and not self.recommendations:
                raise ValueError(
                    f"Synthesis status {self.response_status.value!r} requires at least one validated finding or recommendation."
                )
        return self

    def isolated_copy(self) -> CanonicalAgentOutput:
        """Return a fresh, validated, deep-isolated immutable copy of this output."""
        return type(self).model_validate(self.model_dump(mode="python"))
