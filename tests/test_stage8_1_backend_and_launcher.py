"""
Stage 8.1 Offline Unit Tests: Thread-Local Retriever Safety, Read-Only API Extensions, and Launcher Checks.
"""

from __future__ import annotations

import threading
from typing import Any
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

import launch_oracle
from src.api.dependencies import get_graph_read_service
from src.api.main import create_app
from src.config.settings import Settings
from src.retrieval._thread_state import ThreadLocalField


class _DummySharedRetriever:
    last_error = ThreadLocalField(None)
    last_filtered_out_count = ThreadLocalField(0)


class _StubReadService:
    def get_dashboard_summary(self) -> dict[str, Any]:
        return {
            "documents_count": 1,
            "chunks_count": 3,
            "domain_entities_count": 16,
            "claims_count": 6,
            "evidence_count": 6,
            "domain_relationships_count": 5,
            "total_nodes_count": 32,
            "total_relationships_count": 48,
            "entity_types_count": 6,
            "relationship_types_count": 9,
            "latest_document": {
                "id": "DOC-1",
                "title": "Floods",
                "source": "data/raw/Floods.pdf",
                "document_type": "pdf_fixture_controlled",
                "publication_date": None,
                "chunk_count": 3,
            },
            "coverage_preview": {"total_pages": 16, "total_pdf_chunks": 33, "ingested_chunks": 3, "human_approved_for_ingestion": False},
            "analyses_available": False,
            "recent_analyses_count": None,
            "flood_risk_map_available": False,
            "limitations": ["Multi-agent analyses frozen."],
        }

    def get_graph_summary(self) -> dict[str, Any]:
        return {
            "entities": 16,
            "relationships": 5,
            "total_nodes": 32,
            "total_relationships": 48,
            "documents": 1,
            "chunks": 3,
            "claims": 6,
            "evidence": 6,
            "entity_types": 6,
            "relationship_types": 9,
            "domain_entity_labels": ["Zone", "Risk"],
            "relationship_type_names": ["HAS_RISK"],
            "bounded": False,
        }

    def search_graph_entities(self, query: str, *, limit: int = 25) -> list[dict[str, Any]]:
        return [{"id": "ENT-1", "label": "storm drains", "type": "Infrastructure", "labels": ["Infrastructure"], "score": 1.0}]

    def get_graph_entity_details(self, entity_id: str) -> dict[str, Any] | None:
        if entity_id == "MISSING":
            return None
        return {
            "id": entity_id,
            "name": "storm drains",
            "type": "Infrastructure",
            "labels": ["Infrastructure"],
            "description": "Drainage inlets",
            "properties": {"id": entity_id, "name": "storm drains"},
            "relationships": [],
            "evidence": [],
            "source_documents": [],
        }

    def get_entity_neighbors(self, entity_id: str, *, hops: int = 1, limit: int = 100) -> dict[str, Any]:
        return {"nodes": [{"id": entity_id, "labels": ["Infrastructure"], "properties": {"id": entity_id}}], "edges": []}

    def get_document_detail(self, document_id: str) -> dict[str, Any] | None:
        if document_id == "MISSING":
            return None
        return {
            "id": document_id,
            "title": "Floods",
            "source": "data/raw/Floods.pdf",
            "document_type": "pdf_fixture_controlled",
            "publication_date": None,
            "chunk_count": 3,
            "entities_count": 16,
            "claims_count": 6,
            "evidence_count": 6,
            "relationships_count": 5,
            "coverage_preview": None,
        }

    def get_document_chunks(self, document_id: str) -> dict[str, Any] | None:
        if document_id == "MISSING":
            return None
        return {
            "document": {"id": document_id, "title": "Floods"},
            "chunk_count": 1,
            "chunks": [{"id": "C1", "page": 4, "chunk_index": 0, "text": "Storm drains overflow.", "entities": [], "claims": [], "evidence": []}],
            "coverage_preview": None,
            "limitations": ["Persisted chunks only."],
        }


def test_thread_local_field_isolates_concurrent_threads() -> None:
    shared = _DummySharedRetriever()
    results: dict[str, tuple[str | None, int]] = {}
    barrier = threading.Barrier(2)

    def worker(name: str, err: str | None, count: int) -> None:
        shared.last_error = err
        shared.last_filtered_out_count = count
        barrier.wait(timeout=3.0)
        results[name] = (shared.last_error, shared.last_filtered_out_count)

    t1 = threading.Thread(target=worker, args=("a", "database_error: timeout", 2))
    t2 = threading.Thread(target=worker, args=("b", None, 7))
    t1.start()
    t2.start()
    t1.join(timeout=3.0)
    t2.join(timeout=3.0)

    assert results["a"] == ("database_error: timeout", 2)
    assert results["b"] == (None, 7)


def test_stage8_1_readonly_endpoints() -> None:
    settings = Settings(
        neo4j_uri="bolt://127.0.0.1:7687",
        neo4j_username="neo4j",
        neo4j_password="local-test-password",
    )
    app = create_app(settings=settings, embedder=MagicMock())
    app.dependency_overrides[get_graph_read_service] = lambda: _StubReadService()

    with TestClient(app) as client:
        dash = client.get("/api/v1/dashboard/summary")
        assert dash.status_code == 200
        assert dash.json()["total_nodes_count"] == 32
        assert dash.json()["analyses_available"] is False

        gs = client.get("/api/v1/graph/summary")
        assert gs.status_code == 200
        assert gs.json()["bounded"] is False

        search = client.get("/api/v1/graph/search?q=storm")
        assert search.status_code == 200
        assert search.json()["count"] == 1

        assert client.get("/api/v1/graph/entity/ENT-1").status_code == 200
        assert client.get("/api/v1/graph/entity/MISSING").status_code == 404
        assert client.get("/api/v1/graph/entity/ENT-1/neighbors?hops=1").status_code == 200

        assert client.get("/api/v1/documents/DOC-1").status_code == 200
        assert client.get("/api/v1/documents/MISSING").status_code == 404
        chunks = client.get("/api/v1/documents/DOC-1/chunks")
        assert chunks.status_code == 200
        assert chunks.json()["chunk_count"] == 1


def test_launcher_env_validation_redacts_secrets(capsys: Any) -> None:
    assert launch_oracle.validate_environment() is True
    captured = capsys.readouterr().out
    assert "d6cee752" not in captured
    assert "NEO4J_PASSWORD=" not in captured
