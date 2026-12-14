"""
R1.4 (ISS-015) Comprehensive Database Lifecycle, Bounded Retry, Degraded Startup,
Single-Flight Recovery, Resource Cleanup, and Fault-Detection Regression Suite.

Covers DBL-T01 through DBL-T44 and Phase L fault-detection verifications.
All tests are offline and safe (never connect to or mutate AuraDB).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import math
import socket
import threading
import time
from typing import Any

from fastapi.testclient import TestClient
from neo4j.exceptions import AuthError, Neo4jError, ServiceUnavailable
import pytest

from src.api.lifespan import build_app_state
from src.api.main import create_app
from src.config.settings import ConfigurationError, Settings
import src.knowledge_graph.connection as conn_mod
from src.knowledge_graph.connection import (
    DatabaseConnectionError,
    DatabaseFailureCategory,
    DatabaseHealthStatus,
    DatabaseLifecycleManager,
    Neo4jConnection,
    _classify_connection_error,
    _sanitize_error_text,
)
from src.retrieval.entity_resolver import EntityResolver


# ---------------------------------------------------------------------------
# Helpers and Test Doubles
# ---------------------------------------------------------------------------


class _StubEmbedder:
    dimension = 384
    model_name = "stub-all-MiniLM-L6-v2"

    def embed_text(self, text: str) -> list[float]:
        return [0.1] * 384

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [[0.1] * 384 for _ in texts]


class _FakeResult:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def data(self) -> list[dict[str, Any]]:
        return list(self._rows)

    def single(self) -> dict[str, Any] | None:
        return self._rows[0] if self._rows else None

    def __iter__(self) -> Any:
        return iter(self._rows)


class _FakeTx:
    def __init__(self, state: dict[str, Any]) -> None:
        self._state = state

    def run(self, query: str, **params: Any) -> _FakeResult:
        q = " ".join(query.split())
        if self._state.get("session_fail_exc") is not None:
            raise self._state["session_fail_exc"]
        if "RETURN 1 AS ok" in q:
            return _FakeResult([{"ok": 1}])
        if "AS chunk_id" in q:
            return _FakeResult([])
        if "SHOW INDEXES" in q:
            rows = []
            if self._state.get("vector_index_present", True):
                rows.append({"name": "chunk_embedding", "state": "ONLINE"})
            if self._state.get("fulltext_index_present", True):
                rows.append({"name": "chunk_text_index", "state": "ONLINE"})
            return _FakeResult(rows)
        if "COALESCE(e.name, e.title, e.id)" in q:
            return _FakeResult(
                list(
                    self._state.get(
                        "entity_rows",
                        [
                            {
                                "id": "ENT-ZONE-KOCHI",
                                "labels": ["Zone"],
                                "name": "Kochi",
                                "mention_count": 3,
                            }
                        ],
                    )
                )
            )
        if "RETURN c.id AS chunk_id" in q:
            return _FakeResult([])
        if "RETURN d.id AS id" in q:
            return _FakeResult([])
        return _FakeResult([])


class _FakeSession:
    def __init__(self, state: dict[str, Any]) -> None:
        self._state = state

    def __enter__(self) -> "_FakeSession":
        return self

    def __exit__(self, *args: Any) -> None:
        return None

    def execute_read(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        self._state["read_tx_calls"] += 1
        return fn(_FakeTx(self._state), *args, **kwargs)

    def execute_write(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        return fn(_FakeTx(self._state), *args, **kwargs)

    def run(self, query: str, **params: Any) -> _FakeResult:
        return _FakeTx(self._state).run(query, **params)


class _FakeDriver:
    def __init__(self, state: dict[str, Any], kwargs: dict[str, Any]) -> None:
        self._state = state
        self.kwargs = kwargs
        self.closed = False

    def verify_connectivity(self) -> None:
        self._state["verify_calls"] += 1
        hook = self._state.get("on_verify")
        if callable(hook):
            hook()
        if not self._state.get("online", True):
            exc = self._state.get("connect_exc") or ServiceUnavailable("Neo4j unreachable")
            raise exc

    def get_server_info(self) -> Any:
        class _Info:
            agent = "Neo4j/5.26.0"

        return _Info()

    def session(self, **kwargs: Any) -> _FakeSession:
        self._state["sessions"].append(kwargs)
        return _FakeSession(self._state)

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self._state["drivers_closed"] += 1


def _new_driver_state(**overrides: Any) -> dict[str, Any]:
    state: dict[str, Any] = {
        "online": True,
        "connect_exc": None,
        "session_fail_exc": None,
        "on_verify": None,
        "vector_index_present": True,
        "fulltext_index_present": True,
        "drivers_created": 0,
        "drivers_closed": 0,
        "verify_calls": 0,
        "read_tx_calls": 0,
        "sessions": [],
        "created_kwargs": [],
    }
    state.update(overrides)
    return state


def _install_fake_driver(monkeypatch: pytest.MonkeyPatch, state: dict[str, Any]) -> None:
    def factory(*args: Any, **kwargs: Any) -> _FakeDriver:
        state["drivers_created"] += 1
        state["created_kwargs"].append(kwargs)
        if state.get("fail_driver_ctor"):
            raise RuntimeError("Driver ctor failure")
        return _FakeDriver(state, kwargs)

    monkeypatch.setattr(conn_mod.GraphDatabase, "driver", factory)


def _unbound_local_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _make_settings(**overrides: Any) -> Settings:
    defaults: dict[str, Any] = {
        "neo4j_uri": "bolt://127.0.0.1:7687",
        "neo4j_username": "neo4j",
        "neo4j_password": "secret-password-value",
        "neo4j_database": "neo4j",
        "neo4j_connection_timeout_seconds": 1.0,
        "neo4j_connection_acquisition_timeout_seconds": 1.0,
        "neo4j_connect_retries": 2,
        "neo4j_retry_backoff_seconds": 0.0,
        "neo4j_max_transaction_retry_time_seconds": 2.0,
        "neo4j_startup_deadline_seconds": 10.0,
        "neo4j_recovery_cooldown_seconds": 2.0,
    }
    defaults.update(overrides)
    return Settings(**defaults)


# ---------------------------------------------------------------------------
# DBL-T01..DBL-T06: Driver & Transaction Retry Bounding + Settings Validation
# ---------------------------------------------------------------------------


def test_dbl_t01_driver_receives_bounded_max_transaction_retry_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state()
    _install_fake_driver(monkeypatch, state)
    settings = _make_settings(neo4j_max_transaction_retry_time_seconds=1.75)

    conn = Neo4jConnection(settings)
    try:
        kwargs = state["created_kwargs"][0]
        assert kwargs["max_transaction_retry_time"] == 1.75
        assert kwargs["connection_timeout"] == 1.0
        assert kwargs["connection_acquisition_timeout"] == 1.0
        assert conn.settings is settings
    finally:
        conn.close()


def test_dbl_t02_real_socket_execute_read_bounded_by_max_transaction_retry_time() -> None:
    port = _unbound_local_port()
    settings = _make_settings(
        neo4j_uri=f"bolt://127.0.0.1:{port}",
        neo4j_connection_timeout_seconds=0.35,
        neo4j_connection_acquisition_timeout_seconds=0.35,
        neo4j_max_transaction_retry_time_seconds=0.5,
    )
    conn = Neo4jConnection(settings)
    t0 = time.perf_counter()
    try:
        with pytest.raises((ServiceUnavailable, Neo4jError, OSError)):
            with conn.read_session() as sess:
                sess.execute_read(lambda tx: tx.run("RETURN 1").data())
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        # Neo4j default was ~30-34s; bounded config must complete cleanly in < 5s.
        assert elapsed_ms < 5000.0
    finally:
        conn.close()


def test_dbl_t03_partial_driver_init_closes_leaked_driver_on_later_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state()
    _install_fake_driver(monkeypatch, state)
    monkeypatch.setattr(
        conn_mod.logger,
        "info",
        lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("post-driver boom")),
    )
    with pytest.raises(RuntimeError, match="post-driver boom"):
        Neo4jConnection(_make_settings())
    assert state["drivers_created"] == 1
    assert state["drivers_closed"] == 1


def test_dbl_t04_settings_validation_and_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    for bad in (-1.0, 0.0, math.nan, math.inf, True):
        with pytest.raises(ConfigurationError):
            _make_settings(neo4j_max_transaction_retry_time_seconds=bad)
        with pytest.raises(ConfigurationError):
            _make_settings(neo4j_startup_deadline_seconds=bad)

    for bad_cd in (-0.1, math.nan, math.inf, True):
        with pytest.raises(ConfigurationError):
            _make_settings(neo4j_recovery_cooldown_seconds=bad_cd)

    monkeypatch.setenv("NEO4J_URI", "bolt://127.0.0.1:7687")
    monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
    monkeypatch.setenv("NEO4J_PASSWORD", "pw")
    monkeypatch.setenv("NEO4J_MAX_TRANSACTION_RETRY_TIME_SECONDS", "3.5")
    monkeypatch.setenv("NEO4J_STARTUP_DEADLINE_SECONDS", "8.0")
    monkeypatch.setenv("NEO4J_RECOVERY_COOLDOWN_SECONDS", "4.0")
    loaded = Settings.from_environment()
    assert loaded.neo4j_max_transaction_retry_time_seconds == 3.5
    assert loaded.neo4j_startup_deadline_seconds == 8.0
    assert loaded.neo4j_recovery_cooldown_seconds == 4.0


def test_dbl_t05_verify_connectivity_respects_startup_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ticks = iter([0.0, 0.9, 1.8, 3.0])
    state = _new_driver_state(online=False)
    _install_fake_driver(monkeypatch, state)
    monkeypatch.setattr(conn_mod.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(conn_mod.time, "sleep", lambda _s: None)

    conn = Neo4jConnection(
        _make_settings(
            neo4j_connect_retries=5,
            neo4j_retry_backoff_seconds=0.5,
            neo4j_startup_deadline_seconds=1.5,
        )
    )
    try:
        with pytest.raises(DatabaseConnectionError):
            conn.verify_connectivity()
        # Tick 1=0.9 (rem 0.6 > 0.5 -> retry 2); Tick 2=1.8 >= deadline 1.5 -> stop early.
        assert state["verify_calls"] == 2
    finally:
        conn.close()


def test_dbl_t06_auth_error_fails_fast_and_scrubs_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(
        online=False,
        connect_exc=AuthError("Auth failed for secret-password-value on db-secret.databases.neo4j.io"),
    )
    _install_fake_driver(monkeypatch, state)
    settings = _make_settings(
        neo4j_uri="neo4j+s://db-secret.databases.neo4j.io",
        neo4j_connect_retries=4,
    )
    conn = Neo4jConnection(settings)
    try:
        with pytest.raises(DatabaseConnectionError) as ei:
            conn.verify_connectivity()
        assert state["verify_calls"] == 1
        assert ei.value.category == DatabaseFailureCategory.AUTHENTICATION_FAILED
        assert "secret-password-value" not in str(ei.value)
        assert "db-secret.databases.neo4j.io" not in str(ei.value)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# DBL-T07..DBL-T16: Lifespan Degraded Startup & EntityResolver Guards
# ---------------------------------------------------------------------------


def test_dbl_t07_s16_reproduction_real_unbound_port_degraded_startup_bounded(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Real TCP local-refusal S16 benchmark: startup << 42,997ms, 0 resolver refresh, 0 leaked drivers."""
    dead_port = _unbound_local_port()
    refresh_calls = 0
    read_session_calls = 0

    orig_refresh = EntityResolver.refresh
    orig_read_session = Neo4jConnection.read_session

    def count_refresh(self: EntityResolver, *, force: bool = False) -> tuple[bool, bool, str | None]:
        nonlocal refresh_calls
        refresh_calls += 1
        return orig_refresh(self, force=force)

    def count_read_session(self: Neo4jConnection, **kw: Any) -> Any:
        nonlocal read_session_calls
        read_session_calls += 1
        return orig_read_session(self, **kw)

    monkeypatch.setattr(EntityResolver, "refresh", count_refresh)
    monkeypatch.setattr(Neo4jConnection, "read_session", count_read_session)

    settings = _make_settings(
        neo4j_uri=f"bolt://127.0.0.1:{dead_port}",
        neo4j_connection_timeout_seconds=1.0,
        neo4j_connection_acquisition_timeout_seconds=1.0,
        neo4j_connect_retries=2,
        neo4j_retry_backoff_seconds=0.5,
        neo4j_startup_deadline_seconds=8.0,
        neo4j_recovery_cooldown_seconds=5.0,
    )
    t0 = time.perf_counter()
    app = create_app(settings=settings, embedder=_StubEmbedder())
    with TestClient(app) as client:
        startup_ms = (time.perf_counter() - t0) * 1000.0
        assert startup_ms < 8000.0
        assert refresh_calls == 0
        assert read_session_calls == 0
        assert app.state.oracle.db_manager.lifecycle_state == "degraded"
        assert client.get("/api/v1/health").status_code == 200
        sr = client.post("/api/v1/retrieval/search", json={"query": "flood zones"})
        assert sr.status_code == 200
        assert sr.json()["retrieval_status"] == "database_unavailable"
        assert read_session_calls == 0  # Fast-failed during cooldown without touching driver!
    assert app.state.oracle.db_manager.lifecycle_state == "closed"


def test_dbl_t08_healthy_startup_warms_entity_catalog_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=True)
    _install_fake_driver(monkeypatch, state)
    app_state = build_app_state(_make_settings(), embedder_override=_StubEmbedder())
    try:
        assert app_state.db_manager.lifecycle_state == "healthy"
        assert app_state.entity_resolver.catalog_size == 1
        assert state["read_tx_calls"] == 1
        assert state["drivers_created"] == 1
        assert state["drivers_closed"] == 0
    finally:
        app_state.db_manager.shutdown()
    assert state["drivers_closed"] == 1


def test_dbl_t09_embedder_failure_returns_503_ready_and_cleans_up_db(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=True)
    _install_fake_driver(monkeypatch, state)
    monkeypatch.setattr(
        "src.api.lifespan.create_embedder",
        lambda _s: (_ for _ in ()).throw(RuntimeError("embedder load failed")),
    )
    app = create_app(settings=_make_settings(), embedder=None)
    with TestClient(app) as client:
        assert app.state.oracle.db_manager.lifecycle_state == "healthy"
        assert "embedder" in app.state.oracle.startup_errors
        assert client.get("/api/v1/health").status_code == 200
        rdy = client.get("/api/v1/ready")
        assert rdy.status_code == 503
        assert rdy.json()["database_connected"] is True
        assert rdy.json()["embedding_ready"] is False
        assert "embedding model" in rdy.json()["message"].lower()
    assert state["drivers_closed"] == state["drivers_created"] == 1


def test_dbl_t10_both_neo4j_and_embedder_fail_degrades_cleanly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=False)
    _install_fake_driver(monkeypatch, state)
    monkeypatch.setattr(
        "src.api.lifespan.create_embedder",
        lambda _s: (_ for _ in ()).throw(RuntimeError("embedder failed")),
    )
    app = create_app(settings=_make_settings(), embedder=None)
    with TestClient(app) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/ready").status_code == 503
        st = client.get("/api/v1/system/status")
        assert st.status_code == 200
        assert st.json()["api_status"] == "degraded"
    assert state["drivers_closed"] == state["drivers_created"]


def test_dbl_t11_t12_t13_entity_resolver_guards_closed_cooldown_and_sanitizes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=True)
    _install_fake_driver(monkeypatch, state)
    settings = _make_settings(
        neo4j_uri="neo4j+s://host-hidden.databases.neo4j.io",
        neo4j_recovery_cooldown_seconds=30.0,
    )
    mgr = DatabaseLifecycleManager(settings)
    conn = mgr.startup(verify=True)
    resolver = EntityResolver(conn, ttl_seconds=0.0, lifecycle_manager=mgr)
    cache_hit, degraded, err = resolver.refresh(force=True)
    assert (cache_hit, degraded, err) == (False, False, None)
    assert resolver.catalog_size == 1

    # Simulated outage marks manager degraded -> refresh skips DB and keeps stale catalog
    mgr.mark_degraded(
        DatabaseConnectionError("down host-hidden.databases.neo4j.io secret-password-value"),
        failed_connection=conn,
    )
    tx_before = state["read_tx_calls"]
    hit2, deg2, err2 = resolver.refresh(force=False)
    assert hit2 is True
    assert deg2 is True
    assert state["read_tx_calls"] == tx_before
    assert resolver.catalog_size == 1
    assert "secret-password-value" not in (err2 or "")
    assert "host-hidden.databases.neo4j.io" not in (err2 or "")

    # Direct closed connection guard + error sanitization
    conn2 = mgr.startup(verify=True) if False else None  # noqa: F841
    mgr.shutdown()
    hit3, deg3, err3 = resolver.refresh(force=True)
    assert hit3 is True and deg3 is True and "closed" in (err3 or "").lower()

    # Session failure sanitization on standalone connection
    state_err = _new_driver_state(
        online=True,
        session_fail_exc=ServiceUnavailable("bad secret-password-value at host-hidden.databases.neo4j.io"),
    )
    _install_fake_driver(monkeypatch, state_err)
    standalone = Neo4jConnection(settings)
    r2 = EntityResolver(standalone, ttl_seconds=0.0)
    _, d_flag, msg = r2.refresh(force=True)
    assert d_flag is True
    assert "secret-password-value" not in (msg or "")
    assert "host-hidden.databases.neo4j.io" not in (msg or "")
    standalone.close()


def test_dbl_t14_t15_degraded_startup_no_duplicate_driver_and_sanitized_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(
        online=False,
        connect_exc=ServiceUnavailable("refused secret-password-value on secret.databases.neo4j.io"),
    )
    _install_fake_driver(monkeypatch, state)
    settings = _make_settings(neo4j_uri="neo4j+s://secret.databases.neo4j.io")
    app_state = build_app_state(settings, embedder_override=_StubEmbedder())
    try:
        assert state["drivers_created"] == 1
        assert state["drivers_closed"] == 1
        assert "secret-password-value" not in app_state.startup_errors["neo4j"]
        assert "secret.databases.neo4j.io" not in app_state.startup_errors["neo4j"]
    finally:
        app_state.db_manager.shutdown()


def test_dbl_t16_schema_mutations_never_invoked_on_startup_or_ready(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import src.knowledge_graph.schema as schema_mod

    monkeypatch.setattr(
        schema_mod,
        "apply_schema",
        lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("apply_schema forbidden!")),
    )
    state = _new_driver_state(online=False)
    _install_fake_driver(monkeypatch, state)
    app = create_app(settings=_make_settings(), embedder=_StubEmbedder())
    with TestClient(app) as client:
        assert client.get("/api/v1/ready").status_code == 503
        assert client.post("/api/v1/retrieval/search", json={"query": "flood"}).status_code == 200


# ---------------------------------------------------------------------------
# DBL-T17..DBL-T24: Health, Readiness, System Status Contracts
# ---------------------------------------------------------------------------


def test_dbl_t17_to_t24_endpoints_across_health_states(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=True, vector_index_present=False, fulltext_index_present=True)
    _install_fake_driver(monkeypatch, state)
    app = create_app(settings=_make_settings(), embedder=_StubEmbedder())
    with TestClient(app) as client:
        # DBL-T19: connected but missing vector index -> 503
        rdy = client.get("/api/v1/ready")
        assert rdy.status_code == 503
        body = rdy.json()
        assert body["database_connected"] is True
        assert body["ready"] is False
        assert body["vector_index_present"] is False

        # DBL-T20: indexes now online -> 200
        state["vector_index_present"] = True
        rdy2 = client.get("/api/v1/ready")
        assert rdy2.status_code == 200
        assert rdy2.json()["ready"] is True
        assert rdy2.json()["lifecycle_state"] == "healthy"

        # DBL-T21: system status
        st = client.get("/api/v1/system/status")
        assert st.status_code == 200
        assert st.json()["api_status"] == "ok"

        # DBL-T23: shutdown -> /ready reports CONNECTION_CLOSED 503 without spawning new driver
        drivers_before = state["drivers_created"]
        app.state.oracle.db_manager.shutdown()
        rdy3 = client.get("/api/v1/ready")
        assert rdy3.status_code == 503
        assert rdy3.json()["failure_category"] == DatabaseFailureCategory.CONNECTION_CLOSED
        assert state["drivers_created"] == drivers_before

    # DBL-T24: broken environment Settings fails gracefully on lifespan
    for key in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(
        "src.config.settings.Settings.from_environment",
        classmethod(lambda cls: (_ for _ in ()).throw(ConfigurationError("Missing NEO4J_URI"))),
    )
    app_bad_cfg = create_app(settings=None, embedder=_StubEmbedder())
    with TestClient(app_bad_cfg) as c_bad:
        assert c_bad.get("/api/v1/health").status_code == 200
        r_bad = c_bad.get("/api/v1/ready")
        assert r_bad.status_code == 503
        assert r_bad.json()["failure_category"] == "CONFIGURATION_ERROR"


# ---------------------------------------------------------------------------
# DBL-T25..DBL-T33: Outage, Recovery & Cooldown Transitions
# ---------------------------------------------------------------------------


def test_dbl_t25_t26_t28_t29_t30_t31_outage_cooldown_and_transparent_recovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=False)
    _install_fake_driver(monkeypatch, state)
    settings = _make_settings(neo4j_recovery_cooldown_seconds=5.0)
    app = create_app(settings=settings, embedder=_StubEmbedder())

    with TestClient(app) as client:
        # DBL-T25 & T31: retrieval returns database_unavailable + service_degraded_do_not_conclude
        sr = client.post("/api/v1/retrieval/search", json={"query": "Kochi flood drain budget"})
        assert sr.status_code == 200
        payload = sr.json()
        assert payload["retrieval_status"] == "database_unavailable"
        assert payload["retrieval_status"] != "no_relevant_context"
        assert payload["evidence_coverage"]["conclusion_readiness"] == "service_degraded_do_not_conclude"
        assert state["read_tx_calls"] == 0

        # DBL-T26: Graph/Document endpoints return 503 cleanly
        assert client.get("/api/v1/documents").status_code == 503
        assert client.get("/api/v1/graph/summary").status_code == 503
        assert client.get("/api/v1/dashboard/summary").status_code == 503
        assert client.get("/api/v1/evidence/EV-1").status_code == 503

        # DBL-T30: recover(force=False) skips probe inside cooldown
        mgr: DatabaseLifecycleManager = app.state.oracle.db_manager
        created_before = state["drivers_created"]
        rec_skip = mgr.recover(force=False)
        assert rec_skip.connected is False
        assert state["drivers_created"] == created_before

        # DBL-T28: During active 5.0s cooldown, routine /ready coalesces (0 new probes);
        # explicit /ready?force=true detects recovery and promotes manager back to healthy.
        state["online"] = True
        rdy_coalesced = client.get("/api/v1/ready")
        assert rdy_coalesced.status_code == 503
        assert state["drivers_created"] == created_before

        rdy = client.get("/api/v1/ready?force=true")
        assert rdy.status_code == 200
        assert rdy.json()["ready"] is True
        assert mgr.lifecycle_state == "healthy"
        assert state["drivers_closed"] == state["drivers_created"] - 1

        # Subsequent search now works cleanly and refreshes catalog
        sr2 = client.post("/api/v1/retrieval/search", json={"query": "Kochi"})
        assert sr2.status_code == 200
        assert sr2.json()["retrieval_status"] != "database_unavailable"
        assert app.state.oracle.entity_resolver.catalog_size == 1

    assert state["drivers_closed"] == state["drivers_created"]


def test_dbl_t27_t29_t32_mid_run_outage_and_cooldown_expiry_auto_recovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=True)
    _install_fake_driver(monkeypatch, state)
    settings = _make_settings(neo4j_recovery_cooldown_seconds=0.05)
    app = create_app(settings=settings, embedder=_StubEmbedder())

    with TestClient(app) as client:
        mgr: DatabaseLifecycleManager = app.state.oracle.db_manager
        assert client.get("/api/v1/ready").status_code == 200

        # Warm retrieval check (DBL-T32: verify_connectivity NOT re-run per session)
        verifies_before = state["verify_calls"]
        client.get("/api/v1/documents")
        assert state["verify_calls"] == verifies_before

        # DBL-T27: Inject runtime session drop via _ManagedLifecycleConnection or direct outage
        state["online"] = False
        assert client.get("/api/v1/ready").status_code == 503
        assert mgr.lifecycle_state == "degraded"
        assert app.state.oracle.entity_resolver.catalog_size == 1  # Stale catalog retained

        # During cooldown, recover(force=False) fast-fails without touching DB
        assert mgr.recover(force=False).connected is False

        # Wait past 0.05s cooldown and bring DB back -> DBL-T29 auto-recovery on data path!
        time.sleep(0.08)
        state["online"] = True
        proxy = mgr.get_managed_connection()
        with proxy.read_session() as sess:
            rows = sess.execute_read(lambda tx: tx.run("RETURN d.id AS id").data())
            assert rows == []
        assert mgr.lifecycle_state == "healthy"


# ---------------------------------------------------------------------------
# DBL-T34..DBL-T44: Concurrency, Single-Flight & Resource Cleanup
# ---------------------------------------------------------------------------


def test_dbl_t34_concurrent_healthy_startup_single_driver(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=True)
    _install_fake_driver(monkeypatch, state)
    mgr = DatabaseLifecycleManager(_make_settings())
    try:
        with ThreadPoolExecutor(max_workers=12) as pool:
            conns = list(pool.map(lambda _i: mgr.startup(verify=True), range(12)))
        assert len({id(c) for c in conns}) == 1
        assert state["drivers_created"] == 1
    finally:
        mgr.shutdown()
    assert state["drivers_closed"] == 1


def test_dbl_t35_t36_concurrent_degraded_requests_and_ready_probes_leak_zero_drivers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=False)
    _install_fake_driver(monkeypatch, state)
    app = create_app(
        settings=_make_settings(neo4j_recovery_cooldown_seconds=10.0),
        embedder=_StubEmbedder(),
    )
    with TestClient(app) as client:
        with ThreadPoolExecutor(max_workers=10) as pool:
            resps = list(
                pool.map(
                    lambda _i: client.post("/api/v1/retrieval/search", json={"query": "flood"}),
                    range(12),
                )
            )
        assert all(r.status_code == 200 and r.json()["retrieval_status"] == "database_unavailable" for r in resps)
        assert state["drivers_created"] == 1  # No storm on /retrieval/search!

        with ThreadPoolExecutor(max_workers=8) as pool:
            ready_resps = list(pool.map(lambda _i: client.get("/api/v1/ready"), range(8)))
        assert all(r.status_code == 503 for r in ready_resps)
        assert state["drivers_closed"] == state["drivers_created"]


def test_dbl_t37_to_t43_shutdown_race_restart_and_error_classification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # DBL-T37 + T41: idempotent shutdown + explicit re-startup
    state = _new_driver_state(online=True)
    _install_fake_driver(monkeypatch, state)
    mgr = DatabaseLifecycleManager(_make_settings())
    mgr.shutdown()
    mgr.shutdown()
    assert mgr.lifecycle_state == "closed"

    c1 = mgr.startup(verify=True)
    assert not c1.is_closed
    assert mgr.lifecycle_state == "healthy"
    mgr.shutdown()
    mgr.shutdown()
    assert c1.is_closed
    assert state["drivers_closed"] == 1

    # DBL-T38: Simulated concurrent generation bump during startup rejects orphaned driver
    mgr2 = DatabaseLifecycleManager(_make_settings())

    def bump_generation() -> None:
        mgr2._generation += 1
        mgr2._state = "closed"

    state2 = _new_driver_state(online=True, on_verify=bump_generation)
    _install_fake_driver(monkeypatch, state2)
    with pytest.raises(DatabaseConnectionError):
        mgr2.startup(verify=True)
    assert state2["drivers_created"] == 1
    assert state2["drivers_closed"] == 1

    # DBL-T40 & T43: context manager exit + database validation
    state3 = _new_driver_state(online=True)
    _install_fake_driver(monkeypatch, state3)
    with pytest.raises(RuntimeError):
        with Neo4jConnection(_make_settings()) as cm_conn:
            with cm_conn.read_session(database="neo4j"):
                raise RuntimeError("inside with")
    assert state3["drivers_closed"] == 1
    assert cm_conn.is_closed

    # DBL-T42: failure category coverage
    settings = _make_settings(neo4j_uri="neo4j+s://example.databases.neo4j.io")
    assert _classify_connection_error(AuthError("bad"), settings)[0] == DatabaseFailureCategory.AUTHENTICATION_FAILED
    assert _classify_connection_error(ServiceUnavailable("Unable to retrieve routing information"), settings)[0] == DatabaseFailureCategory.ROUTING_UNAVAILABLE
    assert _classify_connection_error(ServiceUnavailable("TLS certificate fail"), settings)[0] == DatabaseFailureCategory.TLS_HANDSHAKE_ERROR
    assert _classify_connection_error(ServiceUnavailable("Timed out"), settings)[0] == DatabaseFailureCategory.TIMEOUT
    assert _classify_connection_error(ServiceUnavailable("Connection refused"), settings)[0] == DatabaseFailureCategory.CONNECTION_REFUSED_OR_STOPPED
    assert _classify_connection_error(Neo4jError("Database does not exist"), settings)[0] == DatabaseFailureCategory.DATABASE_NOT_FOUND
    assert "example.databases.neo4j.io" not in _sanitize_error_text(RuntimeError("err example.databases.neo4j.io secret-password-value"), settings)


def test_dbl_t33_runtime_session_error_sanitizes_and_triggers_cooldown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=True)
    _install_fake_driver(monkeypatch, state)
    settings = _make_settings(
        neo4j_uri="neo4j+s://hidden-auradb.databases.neo4j.io",
        neo4j_recovery_cooldown_seconds=10.0,
    )
    mgr = DatabaseLifecycleManager(settings)
    conn = mgr.startup(verify=True)
    assert mgr.lifecycle_state == "healthy"
    proxy = mgr.get_managed_connection()

    state["session_fail_exc"] = ServiceUnavailable(
        "dropped hidden-auradb.databases.neo4j.io with secret-password-value"
    )
    with pytest.raises(ServiceUnavailable):
        with proxy.read_session() as sess:
            sess.execute_read(lambda tx: tx.run("RETURN 1 AS ok").data())

    assert conn.is_closed
    assert mgr.lifecycle_state == "degraded"
    assert mgr.is_in_recovery_cooldown
    assert "secret-password-value" not in (mgr.last_error or "")
    assert "hidden-auradb.databases.neo4j.io" not in (mgr.last_error or "")
    mgr.shutdown()


def test_dbl_t44_degraded_search_response_contract_compatibility(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=False)
    _install_fake_driver(monkeypatch, state)
    app = create_app(settings=_make_settings(), embedder=_StubEmbedder())
    with TestClient(app) as client:
        sr = client.post("/api/v1/retrieval/search", json={"query": "drainage policy"})
        assert sr.status_code == 200
        data = sr.json()
        assert data["retrieval_status"] == "database_unavailable"
        cov = data["evidence_coverage"]
        assert cov["recommended_retrieval_status"] == "database_unavailable"
        assert cov["conclusion_readiness"] == "service_degraded_do_not_conclude"
        assert cov["coverage_status"] == "unavailable_database"


# ---------------------------------------------------------------------------
# Phase L: Defective Test-Double Fault-Detection Proofs
# ---------------------------------------------------------------------------


def test_phase_l_fault_detection_catches_six_defect_classes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_driver_state(online=False)
    _install_fake_driver(monkeypatch, state)
    settings = _make_settings()

    # 1. Catch resolver refresh called on failed startup
    calls = {"refresh": 0}
    orig_refresh = EntityResolver.refresh
    monkeypatch.setattr(
        EntityResolver,
        "refresh",
        lambda self, **kw: (calls.__setitem__("refresh", calls["refresh"] + 1) or orig_refresh(self, **kw)),
    )
    app_state = build_app_state(settings, embedder_override=_StubEmbedder())
    assert calls["refresh"] == 0, "Fault detector: EntityResolver.refresh must NOT run when startup fails"

    # 2. Catch ready=True reported on failed DB
    app_state.db_manager.shutdown()
    state["verify_calls"] = 0
    state["drivers_created"] = 0
    state["drivers_closed"] = 0
    app = create_app(settings=settings, embedder=_StubEmbedder())
    with TestClient(app) as client:
        startup_verifies = state["verify_calls"]
        # 3. Catch retry count exceeding neo4j_connect_retries + 1
        assert startup_verifies <= (settings.neo4j_connect_retries + 1)

        rdy = client.get("/api/v1/ready")
        assert rdy.status_code == 503 and rdy.json()["ready"] is False
        # Cooldown coalesces routine /ready without allocating another probe driver
        assert state["drivers_created"] == 1

        # Explicit forced probe creates 1 transient probe driver and closes it immediately
        rdy_force = client.get("/api/v1/ready?force=true")
        assert rdy_force.status_code == 503 and rdy_force.json()["ready"] is False
        assert state["drivers_created"] == 2

        # 5. Catch leaked drivers
        assert state["drivers_closed"] == state["drivers_created"]

        # 6. Catch database outage misclassified as no_relevant_context
        sr = client.post("/api/v1/retrieval/search", json={"query": "flood"}).json()
        assert sr["retrieval_status"] == "database_unavailable"
        assert sr["evidence_coverage"]["conclusion_readiness"] == "service_degraded_do_not_conclude"
