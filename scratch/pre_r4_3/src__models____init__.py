"""
Shared domain models for Project Oracle.

This package provides the data contracts used across layers of the
application.  Models are organised into submodules by concern:

- ``document``       — source data (documents, pages, chunks, embeddings)
- ``knowledge_graph`` — extracted knowledge (entities, relationships, claims)
- ``retrieval``      — retrieval results and query analysis
- ``agent``          — agent reasoning outputs
- ``verification``   — fact-checking results
"""

from src.models.document import (
    CleanedDocument,
    CleanedPage,
    DocumentChunk,
    EmbeddedChunk,
    ExtractedDocument,
    ExtractedPage,
)
from src.models.knowledge_graph import (
    Claim,
    Entity,
    Evidence,
    ExtractedRelationship,
)
from src.models.retrieval import (
    QueryAnalysis,
    RetrievedChunk,
    RetrievedContext,
)
from src.models.agent import (
    AGENT_INPUT_CONTRACT_VERSION,
    AGENT_OUTPUT_CONTRACT_VERSION,
    AgentChunkRecord,
    AgentClaimRecord,
    AgentEntityRecord,
    AgentEvidenceRecord,
    AgentInputContractError,
    AgentOutputValidationError,
    AgentRelationshipRecord,
    AgentRequestContext,
    AgentResponseStatus,
    AgentResult,
    AgentSourceRecord,
    AssertionKind,
    CanonicalAgentInput,
    CanonicalAgentOutput,
    ClaimAssertionPermission,
    ClaimEvidenceLink,
    DraftConflictNote,
    DraftFinding,
    DraftInformationGap,
    DraftRecommendation,
    DraftSourceCitation,
    EvidencePolarity,
    FinancialAssertionStatus,
    GapType,
    KnownOperationalLimitations,
    ModelVisibleContext,
    NormalizedPageReference,
    OutputValidationMetadata,
    PageStatus,
    PolicyAssertionStatus,
    ReasoningEligibility,
    ReasoningEligibilityDecision,
    Recommendation,
    RequirementCoverageItem,
    ResourceBudgetSummary,
    RetrievalAssessmentSummary,
    SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS,
    SUPPORTED_AGENT_OUTPUT_CONTRACT_VERSIONS,
    SpecialistDraftOutput,
    SpecialistRole,
    UncalibratedModelConfidence,
    ValidatedConflictNote,
    ValidatedFinding,
    ValidatedInformationGap,
    ValidatedRecommendation,
    ValidatedSourceCitation,
)
from src.models.verification import VerificationResult

__all__ = [
    # document
    "ExtractedPage",
    "ExtractedDocument",
    "CleanedPage",
    "CleanedDocument",
    "DocumentChunk",
    "EmbeddedChunk",
    # knowledge graph
    "Entity",
    "ExtractedRelationship",
    "Claim",
    "Evidence",
    # retrieval
    "QueryAnalysis",
    "RetrievedChunk",
    "RetrievedContext",
    # agent
    "Recommendation",
    "AgentResult",
    "AGENT_INPUT_CONTRACT_VERSION",
    "SUPPORTED_AGENT_INPUT_CONTRACT_VERSIONS",
    "SpecialistRole",
    "ReasoningEligibility",
    "PageStatus",
    "EvidencePolarity",
    "ClaimAssertionPermission",
    "AgentInputContractError",
    "AgentRequestContext",
    "NormalizedPageReference",
    "AgentChunkRecord",
    "AgentEntityRecord",
    "AgentRelationshipRecord",
    "ClaimEvidenceLink",
    "AgentClaimRecord",
    "AgentEvidenceRecord",
    "AgentSourceRecord",
    "RequirementCoverageItem",
    "RetrievalAssessmentSummary",
    "ReasoningEligibilityDecision",
    "ResourceBudgetSummary",
    "ModelVisibleContext",
    "KnownOperationalLimitations",
    "CanonicalAgentInput",
    # agent output (R4.2)
    "AGENT_OUTPUT_CONTRACT_VERSION",
    "SUPPORTED_AGENT_OUTPUT_CONTRACT_VERSIONS",
    "AgentResponseStatus",
    "AssertionKind",
    "FinancialAssertionStatus",
    "PolicyAssertionStatus",
    "GapType",
    "AgentOutputValidationError",
    "DraftSourceCitation",
    "DraftFinding",
    "DraftRecommendation",
    "DraftInformationGap",
    "DraftConflictNote",
    "SpecialistDraftOutput",
    "UncalibratedModelConfidence",
    "ValidatedSourceCitation",
    "ValidatedFinding",
    "ValidatedRecommendation",
    "ValidatedInformationGap",
    "ValidatedConflictNote",
    "OutputValidationMetadata",
    "CanonicalAgentOutput",
    # verification
    "VerificationResult",
]
