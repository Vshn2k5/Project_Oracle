"""
Extraction layer for Project Oracle.
Converts unstructured text chunks into ontology-validated knowledge-graph elements.
"""

from src.extraction.fixture_provider import (
    FixtureReplayEntry,
    FixtureReplayLLMProvider,
)
from src.extraction.llm import (
    GoogleGenAIProvider,
    LLMCompletionResult,
    LLMFailureCategory,
    LLMProvider,
    LLMProviderError,
    LLMUsage,
    ModelMetadata,
    OpenAICompatibleLLMProvider,
    create_llm_provider,
)
from src.extraction.ontology import (
    ENTITY_TYPES,
    KNOWN_ONTOLOGY_COVERAGE_GAPS,
    RELATIONSHIP_COMPATIBILITY_MATRIX,
    RELATIONSHIP_TYPES,
    CompletenessStatus,
    EvidenceMatchResult,
    EvidenceMatchType,
    ProvenanceReport,
    QualityGateDecision,
    QualityGateStatus,
    QuarantinedRecord,
    SourceRelevanceAssessment,
    assess_source_relevance,
    check_entity_ontology_compatibility,
    check_relationship_evidence_alignment,
    check_relationship_ontology_compatibility,
    match_evidence_quote,
)
from src.extraction.pipeline import (
    ExtractionPipeline,
    ExtractionValidationReport,
    segment_text_by_sentences,
)
from src.extraction.prompts import (
    PROMPT_VERSION,
    build_flood_extraction_messages,
    build_targeted_recovery_messages,
    inspect_prompt_construction,
)
from src.extraction.schemas import (
    DocumentExtractionSchema,
    ExtractedClaimSchema,
    ExtractedEntitySchema,
    ExtractedRelationshipSchema,
)

__all__ = [
    "FixtureReplayEntry",
    "FixtureReplayLLMProvider",
    "GoogleGenAIProvider",
    "LLMCompletionResult",
    "LLMFailureCategory",
    "LLMProvider",
    "LLMProviderError",
    "LLMUsage",
    "ModelMetadata",
    "OpenAICompatibleLLMProvider",
    "create_llm_provider",
    "ENTITY_TYPES",
    "RELATIONSHIP_TYPES",
    "RELATIONSHIP_COMPATIBILITY_MATRIX",
    "KNOWN_ONTOLOGY_COVERAGE_GAPS",
    "CompletenessStatus",
    "EvidenceMatchType",
    "EvidenceMatchResult",
    "ProvenanceReport",
    "QualityGateStatus",
    "QuarantinedRecord",
    "QualityGateDecision",
    "SourceRelevanceAssessment",
    "assess_source_relevance",
    "check_entity_ontology_compatibility",
    "check_relationship_evidence_alignment",
    "check_relationship_ontology_compatibility",
    "match_evidence_quote",
    "PROMPT_VERSION",
    "build_flood_extraction_messages",
    "build_targeted_recovery_messages",
    "inspect_prompt_construction",
    "ExtractionPipeline",
    "ExtractionValidationReport",
    "segment_text_by_sentences",
    "DocumentExtractionSchema",
    "ExtractedEntitySchema",
    "ExtractedRelationshipSchema",
    "ExtractedClaimSchema",
]
