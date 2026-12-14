"""
Read-only live integration tests against AuraDB Free instance d6cee752 (Stage 8).

Marked ``@pytest.mark.integration`` — runs ONLY non-mutating retrieval queries
against persisted DOC-47556119c8318226 chunks without writing any test nodes.
"""

from __future__ import annotations

import pytest

from src.config.settings import Settings
from src.embeddings.embedder import SentenceTransformerEmbedder
from src.ingestion.controlled import GraphReadService
from src.knowledge_graph.connection import Neo4jConnection
from src.retrieval.pipeline import RetrievalPipeline


@pytest.fixture(scope="module")
def stage8_embedder(neo4j_settings: Settings) -> SentenceTransformerEmbedder:
    return SentenceTransformerEmbedder(
        neo4j_settings.embedding_model,
        neo4j_settings.embedding_dimension,
        device=neo4j_settings.embedding_device,
        normalize_embeddings=neo4j_settings.embedding_normalize,
        local_files_only=True,
    )


@pytest.mark.integration
class TestLiveAuraDBReadOnlyGraphRAG:
    def test_default_pipeline_resolves_entities_and_retrieves_grounded_evidence(
        self,
        neo4j_connection: Neo4jConnection,
        neo4j_settings: Settings,
        stage8_embedder: SentenceTransformerEmbedder,
    ) -> None:
        pipeline = RetrievalPipeline(neo4j_connection, neo4j_settings, embedder=stage8_embedder)

        ctx = pipeline.retrieve(
            "Why do densely populated urban areas and storm drains suffer flash floods?",
            top_k=5,
        )
        assert pipeline.entity_resolver.catalog_size >= 1
        assert ctx.retrieval_status == "success"
        assert ctx.chunks[0].chunk_id == "DOC-47556119c8318226-P04-C0006"
        assert len(ctx.matched_entities) >= 1
        assert any("graph" in c.retrieval_sources for c in ctx.chunks)
        assert len(ctx.claims) >= 1
        assert len(ctx.evidence) >= 1
        assert all(ev.get("evidence_span") is not None for ev in ctx.evidence)

    def test_out_of_domain_and_empty_queries_rejected_cleanly(
        self,
        neo4j_connection: Neo4jConnection,
        neo4j_settings: Settings,
        stage8_embedder: SentenceTransformerEmbedder,
    ) -> None:
        pipeline = RetrievalPipeline(neo4j_connection, neo4j_settings, embedder=stage8_embedder)

        distractor = pipeline.retrieve(
            "Classical violin symphony orchestra concert repertoire schedule",
            top_k=5,
        )
        assert distractor.retrieval_status == "no_relevant_context"
        assert distractor.chunks == ()
        assert distractor.evidence == ()

        blank = pipeline.retrieve("   ", top_k=5)
        assert blank.retrieval_status == "no_relevant_context"
        assert blank.chunks == ()

    def test_graph_read_service_returns_real_document_and_evidence(
        self,
        neo4j_connection: Neo4jConnection,
    ) -> None:
        svc = GraphReadService(neo4j_connection)
        docs = svc.list_documents()
        assert any(d["id"] == "DOC-47556119c8318226" for d in docs)

        ev = svc.get_evidence_by_id("EVD-4ea089ecf97a")
        assert ev is not None
        assert ev["document_id"] == "DOC-47556119c8318226"
        assert ev["evidence_span"] == [23, 101]
        assert svc.get_evidence_by_id("EVD-DOES-NOT-EXIST") is None

        dash = svc.get_dashboard_summary()
        assert dash["total_nodes_count"] == 32
        assert dash["total_relationships_count"] == 48
        assert dash["documents_count"] == 1
        assert dash["chunks_count"] == 3

        gs = svc.get_graph_summary()
        assert gs["bounded"] is False
        assert gs["entities"] == 16

        hits = svc.search_graph_entities("storm drains")
        assert len(hits) >= 1

        detail = svc.get_graph_entity_details(hits[0]["id"])
        assert detail is not None
        assert detail["id"] == hits[0]["id"]

        doc_detail = svc.get_document_detail("DOC-47556119c8318226")
        assert doc_detail is not None
        assert doc_detail["chunk_count"] == 3

        chunks_res = svc.get_document_chunks("DOC-47556119c8318226")
        assert chunks_res is not None
        assert chunks_res["chunk_count"] == 3
