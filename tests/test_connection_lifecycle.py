"""
Unit tests for Neo4j connection lifecycle, pooling, bounded retries,
sanitized diagnostics, and readiness health checks (mocked driver, zero live DB).
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from neo4j import READ_ACCESS
from neo4j.exceptions import AuthError, ServiceUnavailable
import pytest

from src.config.settings import Settings
from src.knowledge_graph.connection import (
    DatabaseConnectionError,
    DatabaseFailureCategory,
    DatabaseHealthStatus,
    DatabaseLifecycleManager,
    Neo4jConnection,
    create_neo4j_connection,
)


def _make_settings(**overrides: Any) -> Settings:
    base = {
        "neo4j_uri": "neo4j://127.0.0.1:7687",
        "neo4j_username": "neo4j",
        "neo4j_password": "top-secret-db-password",
        "neo4j_database": "neo4j",
        "neo4j_connect_retries": 2,
        "neo4j_retry_backoff_seconds": 0.0,
    }
    base.update(overrides)
    return Settings(**base)


class _StubTx:
    def __init__(self, *, indexes: list[dict[str, Any]] | None = None) -> None:
        self._indexes = indexes if indexes is not None else []

    def run(self, cypher: str, **params: Any):
        if "RETURN 1 AS ok" in cypher:
            res = MagicMock()
            res.single.return_value = {"ok": 1}
            return res
        if "SHOW INDEXES" in cypher:
            return list(self._indexes)
        return []


class _StubSession:
    def __init__(self, *, indexes: list[dict[str, Any]] | None = None) -> None:
        self._tx = _StubTx(indexes=indexes)

    def execute_read(self, fn, *args, **kwargs):
        return fn(self._tx, *args, **kwargs)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None


class _StubDriver:
    def __init__(
        self,
        *,
        verify_side_effects: list[Any] | None = None,
        indexes: list[dict[str, Any]] | None = None,
    ) -> None:
        self.verify_side_effects = list(verify_side_effects or [None])
        self.verify_calls = 0
        self.session_calls: list[dict[str, Any]] = []
        self.closed = False
        self.indexes = indexes if indexes is not None else []

    def verify_connectivity(self) -> None:
        self.verify_calls += 1
        idx = min(self.verify_calls - 1, len(self.verify_side_effects) - 1)
        effect = self.verify_side_effects[idx]
        if isinstance(effect, BaseException):
            raise effect

    def get_server_info(self):
        info = MagicMock()
        info.agent = "Neo4j/2026.07.1"
        return info

    def session(self, **kwargs: Any) -> _StubSession:
        self.session_calls.append(kwargs)
        return _StubSession(indexes=self.indexes)

    def close(self) -> None:
        self.closed = True


class TestNeo4jConnectionLifecycle:
    def test_driver_configured_with_pool_and_timeouts(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, Any] = {}
        stub = _StubDriver()

        def _fake_driver(uri: str, **kwargs: Any):
            captured["uri"] = uri
            captured["kwargs"] = kwargs
            return stub

        monkeypatch.setattr("src.knowledge_graph.connection.GraphDatabase.driver", _fake_driver)

        settings = _make_settings(
            neo4j_connection_timeout_seconds=12.0,
            neo4j_connection_acquisition_timeout_seconds=18.0,
            neo4j_max_connection_pool_size=25,
            neo4j_max_connection_lifetime_seconds=1800,
        )
        conn = Neo4jConnection(settings)
        assert captured["uri"] == "neo4j://127.0.0.1:7687"
        assert captured["kwargs"]["connection_timeout"] == 12.0
        assert captured["kwargs"]["connection_acquisition_timeout"] == 18.0
        assert captured["kwargs"]["max_connection_pool_size"] == 25
        assert captured["kwargs"]["max_connection_lifetime"] == 1800
        conn.close()
        assert stub.closed is True

    def test_verify_connectivity_retries_transient_error_then_succeeds(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        stub = _StubDriver(
            verify_side_effects=[
                ServiceUnavailable("Unable to retrieve routing information"),
                None,
            ]
        )
        monkeypatch.setattr(
            "src.knowledge_graph.connection.GraphDatabase.driver",
            lambda *a, **kw: stub,
        )
        conn = create_neo4j_connection(_make_settings(neo4j_connect_retries=2))
        assert stub.verify_calls == 2
        conn.close()

    def test_verify_connectivity_auth_error_fails_fast_and_scrubs_secret(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        stub = _StubDriver(
            verify_side_effects=[
                AuthError("authentication failed for top-secret-db-password")
            ]
        )
        monkeypatch.setattr(
            "src.knowledge_graph.connection.GraphDatabase.driver",
            lambda *a, **kw: stub,
        )
        with pytest.raises(DatabaseConnectionError) as exc_info:
            create_neo4j_connection(_make_settings(neo4j_connect_retries=3))
        assert stub.verify_calls == 1
        assert exc_info.value.category == DatabaseFailureCategory.AUTHENTICATION_FAILED
        assert "top-secret-db-password" not in str(exc_info.value)

    def test_verify_connectivity_classifies_routing_failure(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        stub = _StubDriver(
            verify_side_effects=[
                ServiceUnavailable("Unable to retrieve routing information")
            ]
        )
        monkeypatch.setattr(
            "src.knowledge_graph.connection.GraphDatabase.driver",
            lambda *a, **kw: stub,
        )
        with pytest.raises(DatabaseConnectionError) as exc_info:
            create_neo4j_connection(_make_settings(neo4j_connect_retries=1))
        assert stub.verify_calls == 2
        assert exc_info.value.category == DatabaseFailureCategory.ROUTING_UNAVAILABLE
        assert "7687" in exc_info.value.diagnostic_hint

    def test_explicit_database_selection_and_read_mode(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        stub = _StubDriver()
        monkeypatch.setattr(
            "src.knowledge_graph.connection.GraphDatabase.driver",
            lambda *a, **kw: stub,
        )
        conn = Neo4jConnection(_make_settings(neo4j_database="oracle_stage7_test"))
        with conn.session():
            pass
        with conn.read_session(database="system"):
            pass

        assert stub.session_calls[0]["database"] == "oracle_stage7_test"
        assert stub.session_calls[1]["database"] == "system"
        assert stub.session_calls[1]["default_access_mode"] == READ_ACCESS

        with pytest.raises(ValueError, match="cannot be empty"):
            with conn.session(database="  "):
                pass

    def test_lifecycle_manager_reuses_single_driver_and_reports_readiness(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        created: list[_StubDriver] = []

        def _make_driver(*a, **kw):
            d = _StubDriver(
                indexes=[
                    {"name": "chunk_embedding", "type": "VECTOR", "state": "ONLINE"},
                    {"name": "chunk_text_index", "type": "FULLTEXT", "state": "ONLINE"},
                ]
            )
            created.append(d)
            return d

        monkeypatch.setattr(
            "src.knowledge_graph.connection.GraphDatabase.driver",
            _make_driver,
        )
        mgr = DatabaseLifecycleManager(_make_settings())
        c1 = mgr.startup(verify=True)
        c2 = mgr.get_connection()
        assert c1 is c2
        assert len(created) == 1

        health = mgr.health(verify_schema_indexes=True)
        assert isinstance(health, DatabaseHealthStatus)
        assert health.connected is True
        assert health.ready is True
        assert health.vector_index_present is True
        assert health.vector_index_state == "ONLINE"
        assert health.fulltext_index_present is True

        mgr.shutdown()
        assert created[0].closed is True

    def test_health_reports_not_ready_when_vector_index_missing(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        stub = _StubDriver(indexes=[])
        monkeypatch.setattr(
            "src.knowledge_graph.connection.GraphDatabase.driver",
            lambda *a, **kw: stub,
        )
        mgr = DatabaseLifecycleManager(_make_settings())
        health = mgr.health(verify_schema_indexes=True)
        assert health.connected is True
        assert health.ready is False
        assert health.vector_index_present is False
        assert "chunk_embedding" in health.message
        mgr.shutdown()

    def test_health_never_raises_on_down_database(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        stub = _StubDriver(
            verify_side_effects=[
                ServiceUnavailable(
                    "WinError 10061 target machine actively refused top-secret-db-password"
                )
            ]
        )
        monkeypatch.setattr(
            "src.knowledge_graph.connection.GraphDatabase.driver",
            lambda *a, **kw: stub,
        )
        mgr = DatabaseLifecycleManager(_make_settings())
        health = mgr.health()
        assert health.connected is False
        assert health.ready is False
        assert health.failure_category == DatabaseFailureCategory.CONNECTION_REFUSED_OR_STOPPED
        assert "top-secret-db-password" not in health.message
        mgr.shutdown()
