"""Tests for the shared domain models."""

import pytest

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
from src.models.agent import AgentResult, Recommendation
from src.models.verification import VerificationResult


class TestDocumentModels:
    """Document-layer models are frozen and well-typed."""

    def test_embedded_chunk(self) -> None:
        chunk = DocumentChunk(
            chunk_id="C-001",
            document_id="DOC-abc",
            source_path="/tmp/test.pdf",
            page_number=1,
            chunk_index=0,
            text="sample",
        )
        embedded = EmbeddedChunk(
            chunk=chunk,
            embedding=(0.1, 0.2, 0.3),
        )
        assert embedded.chunk.chunk_id == "C-001"
        assert len(embedded.embedding) == 3

    def test_embedded_chunk_is_frozen(self) -> None:
        chunk = DocumentChunk(
            chunk_id="C-001",
            document_id="DOC-abc",
            source_path="/tmp/test.pdf",
            page_number=1,
            chunk_index=0,
            text="sample",
        )
        embedded = EmbeddedChunk(chunk=chunk, embedding=(0.1,))
        with pytest.raises(AttributeError):
            embedded.embedding = (0.9,)  # type: ignore[misc]


class TestKnowledgeGraphModels:
    """Knowledge-graph layer models."""

    def test_entity(self) -> None:
        entity = Entity(
            entity_id="ENT-001",
            label="Zone",
            name="Kochi",
            entity_type="city",
            description="Coastal city in Kerala",
            source_chunk_id="C-001",
        )
        assert entity.label == "Zone"
        assert entity.entity_id == "ENT-001"

    def test_extracted_relationship(self) -> None:
        rel = ExtractedRelationship(
            source_entity_id="ENT-001",
            target_entity_id="ENT-002",
            relationship_type="HAS_RISK",
            description="Zone has flood risk",
            source_chunk_id="C-001",
        )
        assert rel.relationship_type == "HAS_RISK"

    def test_claim(self) -> None:
        claim = Claim(
            claim_id="CLM-001",
            statement="Kochi experiences annual flooding.",
            subject_entity_id="ENT-001",
            source_chunk_id="C-001",
            confidence=0.85,
        )
        assert claim.confidence == 0.85

    def test_evidence(self) -> None:
        evidence = Evidence(
            evidence_id="EV-001",
            claim_id="CLM-001",
            chunk_id="C-001",
            text="Kochi floods occur every monsoon season.",
            supports=True,
        )
        assert evidence.supports is True

    def test_entity_is_frozen(self) -> None:
        entity = Entity(
            entity_id="ENT-001",
            label="Zone",
            name="Test",
            entity_type="test",
            description="",
            source_chunk_id="C-001",
        )
        with pytest.raises(AttributeError):
            entity.name = "Changed"  # type: ignore[misc]


class TestRetrievalModels:
    """Retrieval-layer models."""

    def test_query_analysis(self) -> None:
        analysis = QueryAnalysis(
            original_query="What infrastructure is at flood risk in Zone A?",
            normalized_query="what infrastructure is at flood risk in zone a",
            query_type="natural_language",
            entities=("zone a",),
            keywords=("infrastructure", "flood", "risk", "zone"),
            retrieval_intent="risk",
        )
        assert analysis.retrieval_intent == "risk"
        assert "zone a" in analysis.entities

    def test_retrieved_context(self) -> None:
        chunk = RetrievedChunk(
            chunk_id="C-001",
            text="sample",
            page_number=1,
            document_id="DOC-abc",
            source_path="data/raw/Floods.pdf",
            vector_score_raw=0.92,
            keyword_score_raw=0.5,
            graph_score_raw=1.0,
            vector_score_normalized=1.0,
            keyword_score_normalized=0.5,
            graph_score_normalized=1.0,
            final_score=0.9,
            retrieval_sources=("graph", "keyword", "vector"),
        )
        context = RetrievedContext(
            query="flood risk",
            chunks=(chunk,),
            entities=({"id": "ENT-001", "name": "zone a"},),
            relationships=(),
            claims=(),
            evidence=(),
            sources=({"id": "DOC-abc", "title": "Floods"},),
            retrieval_status="success",
        )
        assert context.query == "flood risk"
        assert len(context.chunks) == 1
        assert context.retrieval_status == "success"
        assert context.chunks[0].final_score == 0.9


class TestAgentModels:
    """Agent-layer models."""

    def test_agent_result(self) -> None:
        rec = Recommendation(
            recommendation_id="REC-001",
            title="Build flood barriers",
            description="Install concrete barriers along the coast.",
            priority="high",
            supporting_claim_ids=("CLM-001",),
        )
        result = AgentResult(
            agent_name="risk_analysis",
            analysis="Flood risk is critical in Zone A.",
            recommendations=(rec,),
            confidence=0.88,
            claim_ids=("CLM-001",),
            evidence_chunk_ids=("C-001",),
        )
        assert result.agent_name == "risk_analysis"
        assert len(result.recommendations) == 1


class TestVerificationModels:
    """Verification-layer models."""

    def test_verification_result(self) -> None:
        vr = VerificationResult(
            claim_id="CLM-001",
            verdict="verified",
            explanation="Claim supported by 3 evidence nodes.",
            supporting_node_ids=("EV-001", "EV-002", "EV-003"),
            supporting_relationship_types=("SUPPORTED_BY",),
        )
        assert vr.verdict == "verified"
        assert len(vr.supporting_node_ids) == 3


class TestModelImports:
    """Verify models can be imported from the package root."""

    def test_imports_from_package(self) -> None:
        import src.models as models_pkg
        from src.models import (
            AgentResult,
            Claim,
            CleanedDocument,
            CleanedPage,
            DocumentChunk,
            EmbeddedChunk,
            Entity,
            Evidence,
            ExtractedDocument,
            ExtractedPage,
            ExtractedRelationship,
            QueryAnalysis,
            Recommendation,
            RetrievedChunk,
            RetrievedContext,
            VerificationResult,
        )
        assert Entity is not None
        assert QueryAnalysis is not None
        assert VerificationResult is not None
        # Ensure every name declared in __all__ is actually exported
        for exported_name in models_pkg.__all__:
            assert hasattr(models_pkg, exported_name), (
                f"src.models.__all__ exports missing attribute '{exported_name}'"
            )
