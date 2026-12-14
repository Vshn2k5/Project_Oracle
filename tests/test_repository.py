"""
Unit tests for the knowledge-graph repository.

These tests exercise validation, error handling, and structural logic
WITHOUT requiring a live Neo4j instance.
"""

from contextlib import contextmanager
from typing import Any

import pytest

from src.knowledge_graph.repository import (
    BATCH_MERGE_CHUNKS,
    BATCH_MERGE_ENTITY_QUERIES,
    DatabaseReadError,
    DatabaseWriteError,
    KnowledgeGraphRepository,
    KnowledgeGraphRepositoryError,
    NodeWriteResult,
    RelationshipWriteResult,
)


class _RecordingTransaction:
    """Minimal mock Neo4j transaction that records parameterized Cypher calls."""

    def __init__(self, calls: list[tuple[str, dict[str, Any]]]) -> None:
        self._calls = calls

    def run(self, cypher: str, parameters: dict[str, Any] | None = None):
        params = dict(parameters or {})
        self._calls.append((cypher, params))

        class _Result:
            def __init__(self) -> None:
                if "items" in params:
                    self._records = [
                        {
                            "node_id": item.get("id", "REL"),
                            "relationship_type": "LINKED",
                        }
                        for item in params["items"]
                    ]
                else:
                    self._records = [{"node_id": params.get("id", "NODE-1")}]

            def single(self):
                return self._records[0] if self._records else None

            def __iter__(self):
                return iter(self._records)

        return _Result()


class _FakeNeo4jConnection:
    """In-memory connection mock for testing repository Cypher contracts."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    @contextmanager
    def session(self):
        tx = _RecordingTransaction(self.calls)

        class _Session:
            def execute_write(self, fn, *args, **kwargs):
                return fn(tx, *args, **kwargs)

        yield _Session()


class TestRepositoryValidation:
    """ID validation and lifecycle checks."""

    def test_validate_id_strips_whitespace(self) -> None:
        result = KnowledgeGraphRepository._validate_id("  DOC-001  ")
        assert result == "DOC-001"

    def test_validate_id_empty_raises(self) -> None:
        with pytest.raises(ValueError, match="cannot be empty"):
            KnowledgeGraphRepository._validate_id("   ")

    def test_validate_id_non_string_raises(self) -> None:
        with pytest.raises(TypeError, match="must be a string"):
            KnowledgeGraphRepository._validate_id(42)  # type: ignore[arg-type]


class TestResultTypes:
    """Write result dataclasses are correct."""

    def test_node_write_result(self) -> None:
        result = NodeWriteResult(node_id="DOC-001", label="Document")
        assert result.node_id == "DOC-001"
        assert result.label == "Document"

    def test_relationship_write_result(self) -> None:
        result = RelationshipWriteResult(relationship_type="CONTAINS")
        assert result.relationship_type == "CONTAINS"

    def test_node_write_result_frozen(self) -> None:
        result = NodeWriteResult(node_id="DOC-001", label="Document")
        with pytest.raises(AttributeError):
            result.node_id = "DOC-002"  # type: ignore[misc]


class TestExceptionHierarchy:
    """Exception hierarchy is correct."""

    def test_write_error_is_repo_error(self) -> None:
        assert issubclass(DatabaseWriteError, KnowledgeGraphRepositoryError)

    def test_read_error_is_repo_error(self) -> None:
        assert issubclass(DatabaseReadError, KnowledgeGraphRepositoryError)

    def test_repo_error_is_runtime_error(self) -> None:
        assert issubclass(KnowledgeGraphRepositoryError, RuntimeError)


class TestRepositoryEntityContracts:
    """Regression tests ensuring individual and batch entity upserts share one contract."""

    def _make_repo(self) -> tuple[KnowledgeGraphRepository, _FakeNeo4jConnection]:
        conn = _FakeNeo4jConnection()
        return KnowledgeGraphRepository(conn), conn  # type: ignore[arg-type]

    def test_zone_single_and_batch_produce_identical_payload(self) -> None:
        repo, conn = self._make_repo()
        repo.upsert_zone(
            node_id="ZONE-1",
            name="ernakulam",
            description="Coastal district",
            entity_type="district",
            source_chunk_id="DOC-1-P01-C0000",
        )
        repo.batch_upsert_entities(
            "Zone",
            [{
                "id": "ZONE-1",
                "name": "ernakulam",
                "entity_type": "district",
                "description": "Coastal district",
                "source_chunk_id": "DOC-1-P01-C0000",
            }],
        )
        single_params = conn.calls[0][1]
        batch_item = conn.calls[1][1]["items"][0]
        assert single_params == batch_item

    def test_risk_single_and_batch_produce_identical_payload(self) -> None:
        repo, conn = self._make_repo()
        repo.upsert_risk(
            node_id="RISK-1",
            name="urban flood",
            risk_type="urban_flood",
            severity="high",
            description="Monsoon inundation",
            source_chunk_id="DOC-1-P01-C0000",
        )
        repo.batch_upsert_entities(
            "Risk",
            [{
                "id": "RISK-1",
                "name": "urban flood",
                "entity_type": "urban_flood",
                "severity": "high",
                "description": "Monsoon inundation",
                "source_chunk_id": "DOC-1-P01-C0000",
            }],
        )
        single_params = conn.calls[0][1]
        batch_item = conn.calls[1][1]["items"][0]
        assert single_params == batch_item
        assert "n.name = item.name" in BATCH_MERGE_ENTITY_QUERIES["Risk"]
        assert "n.type = item.risk_type" in BATCH_MERGE_ENTITY_QUERIES["Risk"]
        assert "n.severity = COALESCE" in BATCH_MERGE_ENTITY_QUERIES["Risk"]

    def test_infrastructure_single_and_batch_produce_identical_payload(self) -> None:
        repo, conn = self._make_repo()
        repo.upsert_infrastructure(
            node_id="INF-1",
            name="main pump station",
            infrastructure_type="pump_station",
            description="Stormwater pump",
            source_chunk_id="DOC-1-P02-C0001",
        )
        repo.batch_upsert_entities(
            "Infrastructure",
            [{
                "id": "INF-1",
                "name": "main pump station",
                "entity_type": "pump_station",
                "description": "Stormwater pump",
                "source_chunk_id": "DOC-1-P02-C0001",
            }],
        )
        assert conn.calls[0][1] == conn.calls[1][1]["items"][0]

    def test_mitigation_single_and_batch_produce_identical_payload(self) -> None:
        repo, conn = self._make_repo()
        repo.upsert_mitigation(
            node_id="MIT-1",
            name="canal widening",
            mitigation_type="structural",
            description="Increase discharge capacity",
            source_chunk_id="DOC-1-P03-C0002",
        )
        repo.batch_upsert_entities(
            "Mitigation",
            [{
                "id": "MIT-1",
                "name": "canal widening",
                "entity_type": "structural",
                "description": "Increase discharge capacity",
                "source_chunk_id": "DOC-1-P03-C0002",
            }],
        )
        assert conn.calls[0][1] == conn.calls[1][1]["items"][0]

    def test_budget_single_and_batch_preserve_structured_and_name_fields(self) -> None:
        repo, conn = self._make_repo()
        repo.upsert_budget(
            node_id="BUD-1",
            amount=10.5,
            currency="INR_CRORE",
            fiscal_year="2025-2026",
            name="Drainage Capital Fund",
            description="Stormwater allocation",
            source_chunk_id="DOC-1-P04-C0003",
        )
        repo.batch_upsert_entities(
            "Budget",
            [{
                "id": "BUD-1",
                "name": "Drainage Capital Fund",
                "amount": 10.5,
                "currency": "INR_CRORE",
                "fiscal_year": "2025-2026",
                "description": "Stormwater allocation",
                "source_chunk_id": "DOC-1-P04-C0003",
            }],
        )
        assert conn.calls[0][1] == conn.calls[1][1]["items"][0]
        assert "n.amount = COALESCE" in BATCH_MERGE_ENTITY_QUERIES["Budget"]

    def test_policy_single_and_batch_sync_name_and_title(self) -> None:
        repo, conn = self._make_repo()
        repo.upsert_policy(
            node_id="POL-1",
            title="Urban Flood Zoning Act",
            policy_type="regulation",
            description="Restricts floodplain construction",
            source_chunk_id="DOC-1-P05-C0004",
        )
        repo.batch_upsert_entities(
            "Policy",
            [{
                "id": "POL-1",
                "name": "Urban Flood Zoning Act",
                "entity_type": "regulation",
                "description": "Restricts floodplain construction",
                "source_chunk_id": "DOC-1-P05-C0004",
            }],
        )
        assert conn.calls[0][1] == conn.calls[1][1]["items"][0]
        assert conn.calls[0][1]["name"] == "Urban Flood Zoning Act"
        assert conn.calls[0][1]["title"] == "Urban Flood Zoning Act"

    def test_project_single_and_batch_produce_identical_payload(self) -> None:
        repo, conn = self._make_repo()
        repo.upsert_project(
            node_id="PRJ-1",
            name="Canal Expansion Phase 2",
            description="Widen outfall canal",
            status="approved",
            source_chunk_id="DOC-1-P06-C0005",
        )
        repo.batch_upsert_entities(
            "Project",
            [{
                "id": "PRJ-1",
                "name": "Canal Expansion Phase 2",
                "description": "Widen outfall canal",
                "status": "approved",
                "source_chunk_id": "DOC-1-P06-C0005",
            }],
        )
        assert conn.calls[0][1] == conn.calls[1][1]["items"][0]

    def test_batch_upsert_rejects_unconstrained_or_non_entity_labels(self) -> None:
        repo, _ = self._make_repo()
        for invalid_label in ("Entity", "Claim", "Evidence", "Unknown"):
            with pytest.raises(ValueError, match="not a recognized entity node type"):
                repo.batch_upsert_entities(invalid_label, [])

    def test_batch_upsert_validates_entity_ids(self) -> None:
        repo, _ = self._make_repo()
        with pytest.raises(ValueError, match="cannot be empty"):
            repo.batch_upsert_entities(
                "Zone",
                [{"id": "   ", "name": "Zone A", "entity_type": "zone", "description": ""}],
            )

    def test_batch_merge_chunks_avoids_deprecated_importing_with(self) -> None:
        assert "CALL {" not in BATCH_MERGE_CHUNKS
        assert "FOREACH" in BATCH_MERGE_CHUNKS
