"""
Agent output models for Project Oracle.

These models define the contracts produced by domain specialist agents
and the Decision Mediator.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Recommendation:
    """
    A single actionable recommendation produced by an agent.

    Attributes:
        recommendation_id: Stable identifier.
        title: Short summary of the recommendation.
        description: Detailed explanation.
        priority: Priority level (``critical``, ``high``, ``medium``, ``low``).
        supporting_claim_ids: IDs of claims that support this recommendation.
    """

    recommendation_id: str
    title: str
    description: str
    priority: str
    supporting_claim_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AgentResult:
    """
    The output produced by a single domain specialist agent.

    Attributes:
        agent_name: Identifier of the agent that produced this result.
        analysis: Free-text analysis narrative.
        recommendations: Actionable recommendations.
        confidence: Overall confidence (0.0–1.0).
        claim_ids: IDs of claims made during analysis.
        evidence_chunk_ids: IDs of evidence chunks consulted.
    """

    agent_name: str
    analysis: str
    recommendations: tuple[Recommendation, ...]
    confidence: float
    claim_ids: tuple[str, ...]
    evidence_chunk_ids: tuple[str, ...]


from src.models.agent_input import (  # noqa: E402, F401
    AGENT_INPUT_CONTRACT_VERSION,
    AgentChunkRecord,
    AgentClaimRecord,
    AgentEntityRecord,
    AgentEvidenceRecord,
    AgentInputContractError,
    AgentRelationshipRecord,
    AgentRequestContext,
    AgentSourceRecord,
    CanonicalAgentInput,
    ClaimAssertionPermission,
    ClaimEvidenceLink,
    EvidencePolarity,
    KnownOperationalLimitations,
    ModelVisibleContext,
    NormalizedPageReference,
    PageStatus,
    ReasoningEligibility,
    ReasoningEligibilityDecision,
    RequirementCoverageItem,
    ResourceBudgetSummary,
    RetrievalAssessmentSummary,
    SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS,
    SpecialistRole,
)
from src.models.agent_output import (  # noqa: E402, F401
    AGENT_OUTPUT_CONTRACT_VERSION,
    SUPPORTED_AGENT_OUTPUT_CONTRACT_VERSIONS,
    AgentOutputValidationError,
    AgentResponseStatus,
    AssertionKind,
    CanonicalAgentOutput,
    DraftConflictNote,
    DraftFinding,
    DraftInformationGap,
    DraftRecommendation,
    DraftSourceCitation,
    FinancialAssertionStatus,
    GapType,
    OutputValidationMetadata,
    PolicyAssertionStatus,
    SpecialistDraftOutput,
    UncalibratedModelConfidence,
    ValidatedConflictNote,
    ValidatedFinding,
    ValidatedInformationGap,
    ValidatedRecommendation,
    ValidatedSourceCitation,
)
from src.models.specialist_profiles import (  # noqa: E402, F401
    DETERMINISTIC_ACCEPTANCE_GATES,
    SPECIALIST_DEPENDENCIES,
    SPECIALIST_PROFILE_CONTRACT_VERSION,
    SPECIALIST_PROFILES,
    SUPPORTED_SPECIALIST_PROFILE_VERSIONS,
    DeterministicAcceptanceGate,
    InterAgentDependency,
    SpecialistProfile,
    get_specialist_profile,
    list_specialist_profiles,
)
