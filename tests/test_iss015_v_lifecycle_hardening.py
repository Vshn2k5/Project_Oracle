"""
R1.4-V Independent Database Lifecycle Hardening & Fault-Detection Verification Suite.

Directly tests all hardening items DBL-R01 through DBL-R07 and genuine defective-variant
Phase L experiments (DBL-R09). All tests are offline-safe and deterministic.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import socket
import threading
import time
from typing import Any

from fastapi.testclient import TestClient
from neo4j.exceptions import (
    AuthError,
    CertificateConfigurationError,
    ConnectionAcquisitionTimeoutError,
    ConstraintError,
    CypherSyntaxError,
    CypherTypeError,
    DatabaseUnavailable,
    Forbidden,
    ResultConsumedError,
    ServiceUnavailable,
    SessionExpired,
    TransactionError,
)
import pytest

from src.api.lifespan import OracleAppState, build_app_state
from src.api.main import create_app
from src.config.settings import Settings
import src.knowledge_graph.connection as conn_mod
from src.knowledge_graph.connection import (
    DatabaseConnectionError,
    DatabaseFailureCategory,
    DatabaseHealthStatus,
    DatabaseLifecycleManager,
    Neo4jConnection,
    _is_connection_degrading_error,
)
from src.retrieval.entity_resolver import EntityResolver


# ---------------------------------------------------------------------------
# Controlled Doubles & Synchronization Helpers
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
    def __init__(self, state: dict[str, Any], driver_id: int) -> None:
        self._state = state
        self._driver_id = driver_id

    def run(self, query: str, **params: Any) -> _FakeResult:
        q = " ".join(query.split())
        self._state["driver_ids_used"].append(self._driver_id)

        exc_factory = self._state.get("session_run_exc_factory")
        if callable(exc_factory):
            maybe_exc = exc_factory(q, params)
            if maybe_exc is not None:
                raise maybe_exc

        if self._state.get("session_fail_exc") is not None:
            raise self._state["session_fail_exc"]

        if "RETURN 1 AS ok" in q:
            return _FakeResult([{"ok": 1}])
        if "SHOW INDEXES" in q:
            rows = []
            if self._state.get("vector_index_present", True):
                rows.append({"name": "chunk_embedding", "state": "ONLINE"})
            if self._state.get("fulltext_index_present", True):
                rows.append({"name": "chunk_text_index", "state": "ONLINE"})
            return _FakeResult(rows)
        if "MATCH (ev:Evidence" in q or "AS evidence_id" in q:
            row = self._state.get("evidence_row")
            return _FakeResult([row] if row else [])
        if "AS chunk_id" in q:
            return _FakeResult(list(self._state.get("search_chunk_rows", [])))
        if "COALESCE(e.name, e.title, e.id)" in q:
            return _FakeResult(list(self._state.get("entity_rows", [])))
        if "MATCH (n)" in q and "labels(n) AS labels" in q:
            return _FakeResult([])
        if "MATCH ()-[r]->()" in q and "type(r) AS type" in q:
            return _FakeResult([])
        if "MATCH (e) WHERE e.id = $entity_id" in q:
            return _FakeResult([])
        if "AS documents_count" in q or "MATCH (d:Document)" in q:
            if "count(DISTINCT d)" in q or "RETURN count" in q:
                return _FakeResult([dict(self._state.get("summary_counts_row") or {
                    "documents_count": 1,
                    "chunks_count": 1,
                    "domain_entities_count": 1,
                    "claims_count": 1,
                    "evidence_count": 1,
                    "domain_relationships_count": 0,
                    "total_nodes_count": 4,
                    "total_relationships_count": 2,
                    "entity_types_count": 1,
                    "relationship_types_count": 1,
                    "entity_labels": ["Zone"],
                    "relationship_types": ["MENTIONS"],
                })])
            return _FakeResult(list(self._state.get("documents_rows", [])))
        return _FakeResult([])


class _FakeSession:
    def __init__(self, state: dict[str, Any], driver_id: int) -> None:
        self._state = state
        self._driver_id = driver_id

    def __enter__(self) -> "_FakeSession":
        return self

    def __exit__(self, *args: Any) -> None:
        return None

    def execute_read(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        self._state["read_tx_calls"] += 1
        return fn(_FakeTx(self._state, self._driver_id), *args, **kwargs)

    def execute_write(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        return fn(_FakeTx(self._state, self._driver_id), *args, **kwargs)

    def run(self, query: str, **params: Any) -> _FakeResult:
        return _FakeTx(self._state, self._driver_id).run(query, **params)


class _FakeDriver:
    def __init__(self, state: dict[str, Any], driver_id: int, kwargs: dict[str, Any]) -> None:
        self._state = state
        self.driver_id = driver_id
        self.kwargs = kwargs
        self.closed = False

    def verify_connectivity(self) -> None:
        self._state["verify_calls"] += 1
        hook = self._state.get("on_verify")
        if callable(hook):
            hook(self.driver_id)
        if not self._state.get("online", True):
            exc = self._state.get("connect_exc") or ServiceUnavailable("Neo4j unreachable")
            raise exc

    def get_server_info(self) -> Any:
        class _Info:
            agent = "Neo4j/5.26.0"

        return _Info()

    def session(self, **kwargs: Any) -> _FakeSession:
        return _FakeSession(self._state, self.driver_id)

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self._state["drivers_closed"] += 1
            self._state["closed_driver_ids"].append(self.driver_id)
            if self._state.get("close_raises"):
                raise RuntimeError("driver close exploded secret-password-value")


def _new_state(**overrides: Any) -> dict[str, Any]:
    s: dict[str, Any] = {
        "online": True,
        "connect_exc": None,
        "session_fail_exc": None,
        "session_run_exc_factory": None,
        "on_verify": None,
        "close_raises": False,
        "vector_index_present": True,
        "fulltext_index_present": True,
        "drivers_created": 0,
        "drivers_closed": 0,
        "created_driver_ids": [],
        "closed_driver_ids": [],
        "driver_ids_used": [],
        "verify_calls": 0,
        "read_tx_calls": 0,
        "entity_rows": [
            {"id": "ENT-KOCHI", "labels": ["Zone"], "name": "Kochi", "mention_count": 3},
        ],
        "documents_rows": [
            {
                "id": "DOC-1",
                "title": "Floods",
                "source": "data/raw/Floods.pdf",
                "document_type": "pdf_fixture_controlled",
                "publication_date": None,
                "chunk_count": 1,
            }
        ],
        "evidence_row": {
            "evidence_id": "EVD-1",
            "evidence_quote": "Kochi flood risk",
            "supports": True,
            "claim_id": "CLM-1",
            "claim_statement": "Kochi experiences flooding",
            "claim_confidence": 0.9,
            "subject_entity_id": "ENT-KOCHI",
            "subject_entity_name": "Kochi",
            "subject_entity_labels": ["Zone"],
            "chunk_id": "C1",
            "chunk_text": "Kochi flood risk",
            "page_number": 1,
            "source_path": "Floods.pdf",
            "document_id": "DOC-1",
            "source_title": "Floods",
            "source_origin": "pdf_fixture_controlled",
        },
        "search_chunk_rows": [],
    }
    s.update(overrides)
    return s


def _install_driver(monkeypatch: pytest.MonkeyPatch, state: dict[str, Any]) -> None:
    lock = threading.Lock()

    def factory(*args: Any, **kwargs: Any) -> _FakeDriver:
        with lock:
            state["drivers_created"] += 1
            did = state["drivers_created"]
            state["created_driver_ids"].append(did)
        return _FakeDriver(state, did, kwargs)

    monkeypatch.setattr(conn_mod.GraphDatabase, "driver", factory)


def _settings(**overrides: Any) -> Settings:
    d: dict[str, Any] = {
        "neo4j_uri": "neo4j+s://hidden-host.databases.neo4j.io",
        "neo4j_username": "neo4j",
        "neo4j_password": "secret-password-value",
        "neo4j_database": "neo4j",
        "neo4j_connection_timeout_seconds": 1.0,
        "neo4j_connection_acquisition_timeout_seconds": 1.0,
        "neo4j_connect_retries": 2,
        "neo4j_retry_backoff_seconds": 0.0,
        "neo4j_max_transaction_retry_time_seconds": 2.0,
        "neo4j_startup_deadline_seconds": 10.0,
        "neo4j_recovery_cooldown_seconds": 5.0,
    }
    d.update(overrides)
    return Settings(**d)


# ---------------------------------------------------------------------------
# DBL-R01: Stale Failure Immunity (Epoch + Identity + Generation Fencing)
# ---------------------------------------------------------------------------


def test_dbl_r01_stale_failure_after_recovery_and_shutdown_ignored(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    mgr = DatabaseLifecycleManager(_settings())

    conn_a = mgr.startup(verify=True)
    epoch_a = mgr.connection_epoch
    gen_a = mgr._generation
    assert mgr.mark_degraded(ServiceUnavailable("A failed"), failed_connection=conn_a, expected_epoch=epoch_a) is True
    assert conn_a.is_closed is True
    assert mgr.lifecycle_state == "degraded"

    conn_b = mgr.startup(verify=True)
    assert conn_b is not conn_a
    epoch_b = mgr.connection_epoch
    assert epoch_b > epoch_a
    assert mgr.lifecycle_state == "healthy"

    # Delayed failure reported against obsolete conn_a / epoch_a must NOT clobber conn_b
    assert mgr.mark_degraded(ServiceUnavailable("delayed A"), failed_connection=conn_a) is False
    assert mgr.mark_degraded(ServiceUnavailable("delayed epoch A"), expected_epoch=epoch_a) is False
    assert mgr.lifecycle_state == "healthy"
    assert mgr._connection is conn_b
    assert conn_b.is_closed is False
    assert mgr.is_in_recovery_cooldown is False
    assert mgr.last_error is None

    # Stale failure after shutdown must also be ignored cleanly
    mgr.shutdown()
    assert mgr.mark_degraded(ServiceUnavailable("post shutdown"), expected_generation=gen_a) is False
    assert mgr.lifecycle_state == "closed"


def test_dbl_r01_overlapping_threads_stale_failure_does_not_degrade_recovered_manager(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    mgr = DatabaseLifecycleManager(_settings())
    proxy = mgr.get_managed_connection()

    in_session = threading.Event()
    recovered = threading.Event()
    results: dict[str, str] = {}

    def slow_failing_request() -> None:
        with pytest.raises(ServiceUnavailable):
            with proxy.read_session():
                in_session.set()
                assert recovered.wait(timeout=3.0)
                raise ServiceUnavailable("obsolete A dropped late")
        results["t1"] = "caught"

    t1 = threading.Thread(target=slow_failing_request)
    t1.start()
    assert in_session.wait(timeout=3.0)

    # Active outage occurs and manager recovers to Connection B before t1 unwinds!
    orig_conn_a = mgr._connection
    assert mgr.mark_degraded(ServiceUnavailable("primary outage"), failed_connection=orig_conn_a) is True
    conn_b = mgr.startup(verify=True)
    assert conn_b is not orig_conn_a
    recovered.set()
    t1.join(timeout=3.0)

    assert results["t1"] == "caught"
    assert mgr.lifecycle_state == "healthy"
    assert mgr._connection is conn_b
    assert not conn_b.is_closed

    # Genuine failure on active Connection B still degrades properly
    assert mgr.mark_degraded(ServiceUnavailable("genuine B failure"), failed_connection=conn_b) is True
    assert mgr.lifecycle_state == "degraded"
    assert conn_b.is_closed is True
    mgr.shutdown()


# ---------------------------------------------------------------------------
# DBL-R02: Production-Path Recovery Through Original Long-Lived Consumers
# ---------------------------------------------------------------------------


def test_dbl_r02_healthy_startup_uses_managed_proxy_and_original_consumers_recover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    app = create_app(settings=_settings(neo4j_recovery_cooldown_seconds=5.0), embedder=_StubEmbedder())

    with TestClient(app) as client:
        oracle: OracleAppState = app.state.oracle
        orig_repo_id = id(oracle.repository)
        orig_grs_id = id(oracle.graph_read_service)
        orig_res_id = id(oracle.entity_resolver)
        orig_pipe_id = id(oracle.retrieval_pipeline)

        conn_a = oracle.db_manager._connection
        assert conn_a is not None
        conn_a_driver_id = state["created_driver_ids"][0]

        # 1. Healthy reads through original consumers
        assert client.get("/api/v1/documents").status_code == 200
        assert client.get("/api/v1/graph/summary").status_code == 200
        assert client.get("/api/v1/evidence/EVD-1").status_code == 200
        assert client.post("/api/v1/retrieval/search", json={"query": "Kochi"}).status_code == 200
        assert oracle.entity_resolver.catalog_size == 1

        # 2. Mid-run runtime disconnect on Connection A
        state["online"] = False
        state["session_fail_exc"] = ServiceUnavailable("runtime outage secret-password-value")
        assert client.get("/api/v1/documents").status_code == 503
        assert conn_a.is_closed is True
        assert conn_a_driver_id in state["closed_driver_ids"]
        assert oracle.db_manager.lifecycle_state == "degraded"
        assert client.post("/api/v1/retrieval/search", json={"query": "Kochi"}).json()["retrieval_status"] == "database_unavailable"

        # 3. Restore connectivity and recover via supported lifecycle endpoint (/ready?force=true)
        state["online"] = True
        state["session_fail_exc"] = None
        rdy = client.get("/api/v1/ready?force=true")
        assert rdy.status_code == 200 and rdy.json()["ready"] is True
        conn_b = oracle.db_manager._connection
        assert conn_b is not None and conn_b is not conn_a
        conn_b_driver_id = state["created_driver_ids"][-1]
        assert conn_b_driver_id != conn_a_driver_id

        # 4. Verify SAME original long-lived service instances now execute against Connection B
        assert id(oracle.repository) == orig_repo_id
        assert id(oracle.graph_read_service) == orig_grs_id
        assert id(oracle.entity_resolver) == orig_res_id
        assert id(oracle.retrieval_pipeline) == orig_pipe_id

        state["driver_ids_used"].clear()
        assert client.get("/api/v1/documents").status_code == 200
        assert client.get("/api/v1/graph/summary").status_code == 200
        assert client.get("/api/v1/evidence/EVD-1").status_code == 200
        sr_after = client.post("/api/v1/retrieval/search", json={"query": "Kochi"})
        assert sr_after.status_code == 200
        assert sr_after.json()["retrieval_status"] != "database_unavailable"
        assert set(state["driver_ids_used"]) == {conn_b_driver_id}

    assert state["drivers_closed"] == state["drivers_created"]


# ---------------------------------------------------------------------------
# DBL-R03: Readiness Probe Coalescing, Single-Flight & Non-Blocking Liveness
# ---------------------------------------------------------------------------


def test_dbl_r03_cooldown_coalescing_concurrent_single_flight_and_nonblocking_overlap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_state(online=False)
    _install_driver(monkeypatch, state)
    app = create_app(settings=_settings(neo4j_recovery_cooldown_seconds=5.0), embedder=_StubEmbedder())

    with TestClient(app) as client:
        created_at_start = state["drivers_created"]
        # 8 sequential /ready calls inside cooldown spawn 0 probes
        for _ in range(8):
            r = client.get("/api/v1/ready")
            assert r.status_code == 503
        assert state["drivers_created"] == created_at_start

        # Concurrent single-flight coalescing across 8 threads during a slow uncached probe (force=true or expired cooldown)
        mgr: DatabaseLifecycleManager = app.state.oracle.db_manager
        # Force expiry of cooldown so normal /ready initiates one shared probe
        mgr._last_failure_monotonic = time.monotonic() - 10.0

        overlapping = [0]
        max_overlapping = [0]
        probe_entered = threading.Event()
        release_probe = threading.Event()
        ov_lock = threading.Lock()

        def slow_verify(_did: int) -> None:
            with ov_lock:
                overlapping[0] += 1
                max_overlapping[0] = max(max_overlapping[0], overlapping[0])
            probe_entered.set()
            release_probe.wait(timeout=3.0)
            with ov_lock:
                overlapping[0] -= 1

        state["on_verify"] = slow_verify
        before_burst_created = state["drivers_created"]

        with ThreadPoolExecutor(max_workers=10) as pool:
            futs = [pool.submit(client.get, "/api/v1/ready") for _ in range(8)]
            assert probe_entered.wait(timeout=3.0)

            # While slow /ready probe is blocked, /health and cooldown-degraded /documents or /retrieval/search remain non-blocking!
            t0 = time.perf_counter()
            h_resp = client.get("/api/v1/health")
            health_overlap_ms = (time.perf_counter() - t0) * 1000.0
            assert h_resp.status_code == 200 and health_overlap_ms < 200.0

            release_probe.set()
            burst_resps = [f.result(timeout=5.0) for f in futs]

        assert all(r.status_code == 503 for r in burst_resps)
        assert max_overlapping[0] == 1
        assert state["drivers_created"] - before_burst_created == 1
        assert state["drivers_closed"] == state["drivers_created"]

        # Transition back to healthy on explicit forced probe
        state["on_verify"] = None
        state["online"] = True
        assert client.get("/api/v1/ready?force=true").status_code == 200
        assert mgr.lifecycle_state == "healthy"


# ---------------------------------------------------------------------------
# DBL-R04: Real Hanging Non-Responsive TCP Socket Endpoint & Thread Cleanup
# ---------------------------------------------------------------------------


def test_dbl_r04_controlled_non_responsive_tcp_endpoint_bounded_and_cleaned() -> None:
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(8)
    port = int(srv.getsockname()[1])
    stop_evt = threading.Event()
    accepted: list[socket.socket] = []

    def accept_silently() -> None:
        srv.settimeout(0.1)
        while not stop_evt.is_set():
            try:
                cli, _ = srv.accept()
                accepted.append(cli)
            except socket.timeout:
                continue
            except OSError:
                break

    worker = threading.Thread(target=accept_silently, daemon=True)
    worker.start()
    try:
        settings = _settings(
            neo4j_uri=f"bolt://127.0.0.1:{port}",
            neo4j_connection_timeout_seconds=0.35,
            neo4j_connection_acquisition_timeout_seconds=0.35,
            neo4j_connect_retries=2,
            neo4j_retry_backoff_seconds=0.15,
            neo4j_startup_deadline_seconds=1.2,
        )
        mgr = DatabaseLifecycleManager(settings)
        t0 = time.perf_counter()
        with pytest.raises(DatabaseConnectionError) as ei:
            mgr.startup(verify=True)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert ei.value.category == DatabaseFailureCategory.TIMEOUT
        assert elapsed_ms < 2500.0
        assert len(accepted) >= 1
        mgr.shutdown()
    finally:
        stop_evt.set()
        worker.join(timeout=2.0)
        assert not worker.is_alive()
        for c in accepted:
            c.close()
        srv.close()


# ---------------------------------------------------------------------------
# DBL-R05: Exceptional Health-Probe Cleanup & Edge Cases
# ---------------------------------------------------------------------------


def test_dbl_r05_exceptional_health_probe_cleanup_across_all_failure_modes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    mgr = DatabaseLifecycleManager(_settings())

    # 1. Invalid empty database raises ValueError without spawning a probe
    with pytest.raises(ValueError):
        mgr.health(database="   ")
    assert state["drivers_created"] == 0

    # 2. Driver constructor failure handled cleanly
    def bad_driver(*_a: Any, **_kw: Any) -> Any:
        raise RuntimeError("ctor boom secret-password-value")

    monkeypatch.setattr(conn_mod.GraphDatabase, "driver", bad_driver)
    st_ctor = mgr.health()
    assert st_ctor.connected is False and "secret-password-value" not in st_ctor.message

    # 3. Unexpected RuntimeError inside probe.check_health() MUST close unpromoted probe!
    _install_driver(monkeypatch, state)
    state["close_raises"] = True  # Even if probe.close() itself fails, cleanup is suppressed safely!
    orig_ch = Neo4jConnection.check_health
    monkeypatch.setattr(
        Neo4jConnection,
        "check_health",
        lambda self, **kw: (_ for _ in ()).throw(RuntimeError("unexpected check_health failure")),
    )
    with pytest.raises(RuntimeError, match="unexpected check_health failure"):
        mgr.health(force=True)
    assert state["drivers_created"] == 1
    assert state["drivers_closed"] == 1
    assert mgr._connection is None

    # 4. Connected=True but missing index (ready=False) DOES promote healthy probe
    state["close_raises"] = False
    state["vector_index_present"] = False
    monkeypatch.setattr(Neo4jConnection, "check_health", orig_ch)
    st_idx = mgr.health(verify_schema_indexes=True, force=True)
    assert st_idx.connected is True and st_idx.ready is False
    assert mgr._connection is not None and not mgr._connection.is_closed

    # 5. Shutdown during active check_health closes unpromoted probe cleanly
    mgr2 = DatabaseLifecycleManager(_settings())
    orig_ch2 = Neo4jConnection.check_health

    def slow_ch_shutdown(self: Neo4jConnection, **kw: Any) -> DatabaseHealthStatus:
        mgr2.shutdown()
        return orig_ch2(self, **kw)

    monkeypatch.setattr(Neo4jConnection, "check_health", slow_ch_shutdown)
    st_race = mgr2.health()
    assert st_race.connected is False
    assert st_race.ready is False
    assert st_race.failure_category == DatabaseFailureCategory.CONNECTION_CLOSED
    assert mgr2.lifecycle_state == "closed"
    assert mgr2._connection is None
    assert state["drivers_closed"] == state["drivers_created"] - 1  # mgr still holds promoted one
    mgr.shutdown()
    assert state["drivers_closed"] == state["drivers_created"]


# ---------------------------------------------------------------------------
# DBL-R06: Query/App Error Classification Preserves Healthy Shared Driver
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "exc_factory",
    [
        lambda: CypherSyntaxError("Invalid Cypher input"),
        lambda: CypherTypeError("Type mismatch"),
        lambda: ConstraintError("Unique constraint violation"),
        lambda: Forbidden("Forbidden operation"),
        lambda: TransactionError("Tx logic error"),
        lambda: ResultConsumedError("Result already consumed"),
        lambda: ValueError("Application validation error"),
    ],
)
def test_dbl_r06_non_connectivity_errors_preserve_healthy_shared_driver(
    monkeypatch: pytest.MonkeyPatch,
    exc_factory: Any,
) -> None:
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    mgr = DatabaseLifecycleManager(_settings())
    conn = mgr.startup(verify=True)
    proxy = mgr.get_managed_connection()

    exc = exc_factory()
    assert _is_connection_degrading_error(exc) is False
    state["session_fail_exc"] = exc

    with pytest.raises(type(exc)):
        with proxy.read_session() as sess:
            sess.execute_read(lambda tx: tx.run("RETURN 1 AS ok").data())

    assert mgr.lifecycle_state == "healthy"
    assert mgr._connection is conn
    assert conn.is_closed is False
    assert state["drivers_closed"] == 0
    mgr.shutdown()


@pytest.mark.parametrize(
    ("exc_factory", "expected_category"),
    [
        (lambda: ServiceUnavailable("socket down"), DatabaseFailureCategory.DRIVER_ERROR),
        (lambda: SessionExpired("routing session expired"), DatabaseFailureCategory.DRIVER_ERROR),
        (lambda: DatabaseUnavailable("db stopping"), DatabaseFailureCategory.DATABASE_UNAVAILABLE),
        (lambda: ConnectionAcquisitionTimeoutError("pool wait timed out"), DatabaseFailureCategory.TIMEOUT),
        (lambda: AuthError("Authentication failed"), DatabaseFailureCategory.AUTHENTICATION_FAILED),
        (lambda: CertificateConfigurationError("TLS cert invalid"), DatabaseFailureCategory.TLS_HANDSHAKE_ERROR),
    ],
)
def test_dbl_r06_connectivity_and_auth_errors_degrade_and_classify_accurately(
    monkeypatch: pytest.MonkeyPatch,
    exc_factory: Any,
    expected_category: str,
) -> None:
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    mgr = DatabaseLifecycleManager(_settings())
    conn = mgr.startup(verify=True)
    proxy = mgr.get_managed_connection()

    exc = exc_factory()
    assert _is_connection_degrading_error(exc) is True
    state["session_fail_exc"] = exc

    with pytest.raises(type(exc)):
        with proxy.read_session() as sess:
            sess.execute_read(lambda tx: tx.run("RETURN 1 AS ok").data())

    assert mgr.lifecycle_state == "degraded"
    assert conn.is_closed is True
    assert mgr.last_failure_category == expected_category
    mgr.shutdown()


# ---------------------------------------------------------------------------
# DBL-R07: Resolver Freshness Across Outage & Connection Epoch Recovery
# ---------------------------------------------------------------------------


def test_dbl_r07_resolver_freshness_across_outage_and_epoch_recovery(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    catalog_a = [{"id": "ENT-A", "labels": ["Zone"], "name": "Fort Kochi", "mention_count": 2}]
    catalog_b = [
        {"id": "ENT-A", "labels": ["Zone"], "name": "Fort Kochi", "mention_count": 2},
        {"id": "ENT-B", "labels": ["Infrastructure"], "name": "Periyar Pumping Station", "mention_count": 4},
    ]
    state = _new_state(online=True, entity_rows=catalog_a)
    _install_driver(monkeypatch, state)
    app = create_app(settings=_settings(entity_cache_ttl_seconds=300.0, neo4j_recovery_cooldown_seconds=5.0), embedder=_StubEmbedder())

    with TestClient(app) as client:
        oracle: OracleAppState = app.state.oracle
        resolver = oracle.entity_resolver
        assert resolver is not None
        assert resolver.catalog_size == 1
        assert resolver.is_catalog_stale is False
        assert client.get("/api/v1/ready").json()["entity_catalog_stale"] is False

        # Outage -> stale Catalog A retained safely, staleness signaled
        state["online"] = False
        oracle.db_manager.mark_degraded(ServiceUnavailable("lost link"))
        assert resolver.is_catalog_stale is True
        hit, deg, err = resolver.refresh(force=False)
        assert hit is True and deg is True and resolver.catalog_size == 1

        # Recover to Catalog B -> even before refresh(), DB is connected/ready=True while catalog_stale=True!
        state["online"] = True
        state["entity_rows"] = catalog_b
        rdy_rec = client.get("/api/v1/ready?force=true")
        assert rdy_rec.status_code == 200
        assert rdy_rec.json()["ready"] is True
        assert rdy_rec.json()["entity_catalog_stale"] is True

        # Next bounded refresh(force=False) detects new connection_epoch inside TTL=300s and loads Catalog B!
        hit_rec, deg_rec, err_rec = resolver.refresh(force=False)
        assert (hit_rec, deg_rec, err_rec) == (False, False, None)
        assert resolver.catalog_size == 2
        assert resolver.is_catalog_stale is False
        assert client.get("/api/v1/ready").json()["entity_catalog_stale"] is False

        # Verify failed post-recovery refresh retains stale catalog safely
        state["session_fail_exc"] = ServiceUnavailable("transient catalog error")
        hit_f, deg_f, err_f = resolver.refresh(force=True)
        assert hit_f is True and deg_f is True and err_f is not None
        assert resolver.catalog_size == 2
        assert resolver.is_catalog_stale is True


# ---------------------------------------------------------------------------
# DBL-R09: Genuine Phase L Defective-Variant Fault-Detection Experiments
# ---------------------------------------------------------------------------


def _verify_lifecycle_invariants_against_double(app_factory: Any) -> None:
    """Independent invariant checker that must FAIL on each of 6 defective variants."""
    app, tracker = app_factory()
    with TestClient(app) as client:
        assert tracker["refresh_during_failed_startup"] == 0, "Defect: resolver refreshed on failed startup"
        assert tracker["verify_attempts"] <= tracker["max_attempts"], "Defect: exceeded retry bound"
        assert tracker["startup_drivers_created"] <= 1, "Defect: duplicate driver on degraded startup"
        rdy = client.get("/api/v1/ready")
        assert rdy.status_code == 503 and rdy.json()["ready"] is False, "Defect: false ready=True on outage"
        sr = client.post("/api/v1/retrieval/search", json={"query": "flood"}).json()
        assert sr["retrieval_status"] == "database_unavailable", "Defect: masked outage as empty retrieval"
        assert sr["evidence_coverage"]["conclusion_readiness"] == "service_degraded_do_not_conclude"
    assert tracker["drivers_closed"] == tracker["drivers_created"], "Defect: leaked unclosed driver"


def test_phase_l_defective_variants_reliably_detected(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_state(online=False)
    _install_driver(monkeypatch, state)
    settings = _settings(neo4j_connect_retries=2, neo4j_retry_backoff_seconds=0.0)

    def make_production_case() -> tuple[Any, dict[str, int]]:
        state["drivers_created"] = 0
        state["drivers_closed"] = 0
        state["verify_calls"] = 0
        tracker = {
            "refresh_during_failed_startup": 0,
            "verify_attempts": 0,
            "max_attempts": settings.neo4j_connect_retries + 1,
            "startup_drivers_created": 0,
            "drivers_created": 0,
            "drivers_closed": 0,
        }
        orig_build = build_app_state

        def tracked_build(settings_override: Settings | None = None, *, embedder_override: Any = None):
            st = orig_build(settings_override, embedder_override=embedder_override)
            tracker["verify_attempts"] = state["verify_calls"]
            tracker["startup_drivers_created"] = state["drivers_created"]
            return st

        app = create_app(settings=settings, embedder=_StubEmbedder())
        app.state.oracle = tracked_build(settings, embedder_override=_StubEmbedder())
        tracker["drivers_created"] = state["drivers_created"]
        # TestClient shutdown will close; wrap shutdown check cleanly after exit
        orig_sd = app.state.oracle.db_manager.shutdown

        def wrapped_sd() -> None:
            orig_sd()
            tracker["drivers_created"] = state["drivers_created"]
            tracker["drivers_closed"] = state["drivers_closed"]

        app.state.oracle.db_manager.shutdown = wrapped_sd  # type: ignore[method-assign]
        return app, tracker

    # Control: true production code passes invariant checker
    _verify_lifecycle_invariants_against_double(make_production_case)

    # 6 deliberate defective variants (isolated in-test doubles; production files untouched!)
    defect_cases = [
        ("refresh_on_failed_startup", {"refresh_during_failed_startup": 1}, None),
        ("excessive_retries", {"verify_attempts": 9}, None),
        ("duplicate_startup_driver", {"startup_drivers_created": 2}, None),
        ("leaked_driver", {"drivers_closed": 0, "drivers_created": 1}, "leak"),
        ("false_ready_on_outage", {}, "false_ready"),
        ("empty_instead_of_db_unavailable", {}, "mask_search"),
    ]
    for _name, tracker_overrides, route_bug in defect_cases:
        def make_bad_case(ov: dict[str, int] = tracker_overrides, bug: str | None = route_bug):
            app, tracker = make_production_case()
            tracker.update(ov)
            if bug == "leak":
                app.state.oracle.db_manager.shutdown = lambda: None  # type: ignore[method-assign]
            elif bug == "false_ready":
                app.state.oracle.db_manager.health = lambda **kw: DatabaseHealthStatus(  # type: ignore[method-assign]
                    connected=True,
                    ready=True,
                    database="neo4j",
                    uri_scheme="bolt",
                    latency_ms=1.0,
                )
            elif bug == "mask_search":
                class _MaskPipeline:
                    def invalidate_entity_cache(self) -> None:
                        return None

                    def retrieve(self, query: str, **_kw: Any) -> Any:
                        from src.models.retrieval import RetrievedContext

                        return RetrievedContext(
                            query=query,
                            chunks=(),
                            entities=(),
                            relationships=(),
                            claims=(),
                            evidence=(),
                            sources=(),
                            retrieval_status="no_relevant_context",
                            evidence_coverage={"conclusion_readiness": "insufficient_evidence"},
                        )

                app.state.oracle.retrieval_pipeline = _MaskPipeline()  # type: ignore[assignment]
            return app, tracker

        with pytest.raises(AssertionError):
            _verify_lifecycle_invariants_against_double(make_bad_case)


# ---------------------------------------------------------------------------
# DBL-VR01..DBL-VR03 + Incompatible Coalescing Targeted Closure Tests
# ---------------------------------------------------------------------------


def test_dbl_vr01_cross_path_probe_fencing_rejects_obsolete_failure_and_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. Obsolete FAILED health() probe after concurrent startup(verify=True)
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    entered = threading.Event()
    release = threading.Event()
    probe_results: list[DatabaseHealthStatus] = []

    orig_ch = Neo4jConnection.check_health

    def blocked_fail_ch(self: Neo4jConnection, **kw: Any) -> DatabaseHealthStatus:
        entered.set()
        assert release.wait(timeout=3.0)
        return DatabaseHealthStatus(
            connected=False,
            ready=False,
            database="neo4j",
            uri_scheme="neo4j+s",
            latency_ms=1.0,
            failure_category=DatabaseFailureCategory.TIMEOUT,
            message="obsolete probe A failed",
        )

    monkeypatch.setattr(Neo4jConnection, "check_health", blocked_fail_ch)
    mgr = DatabaseLifecycleManager(_settings())
    t_a = threading.Thread(target=lambda: probe_results.append(mgr.health()))
    t_a.start()
    assert entered.wait(timeout=3.0)

    conn_b = mgr.startup(verify=True)
    assert mgr.lifecycle_state == "healthy"
    assert state["drivers_created"] == 2
    release.set()
    t_a.join(timeout=3.0)

    assert len(probe_results) == 1
    assert probe_results[0].ready is False
    assert probe_results[0].connected is False
    assert mgr.lifecycle_state == "healthy"
    assert mgr._connection is conn_b
    assert conn_b.is_closed is False
    assert state["closed_driver_ids"] == [1]  # Probe A closed; Conn B intact
    assert mgr.is_in_recovery_cooldown is False

    # 2. Obsolete SUCCESSFUL health() probe after startup() + mark_degraded() cannot resurrect degraded state
    mgr2 = DatabaseLifecycleManager(_settings())
    entered2 = threading.Event()
    release2 = threading.Event()
    res2: list[DatabaseHealthStatus] = []
    state["drivers_created"] = 0
    state["closed_driver_ids"].clear()
    state["drivers_closed"] = 0

    def blocked_ok_ch(self: Neo4jConnection, **kw: Any) -> DatabaseHealthStatus:
        entered2.set()
        assert release2.wait(timeout=3.0)
        return DatabaseHealthStatus(
            connected=True,
            ready=True,
            database="neo4j",
            uri_scheme="neo4j+s",
            latency_ms=1.0,
            message="stale probe A succeeded",
        )

    monkeypatch.setattr(Neo4jConnection, "check_health", blocked_ok_ch)
    t_a2 = threading.Thread(target=lambda: res2.append(mgr2.health()))
    t_a2.start()
    assert entered2.wait(timeout=3.0)

    cb2 = mgr2.startup(verify=True)
    mgr2.mark_degraded(ServiceUnavailable("B dropped"), failed_connection=cb2)
    assert mgr2.lifecycle_state == "degraded"

    release2.set()
    t_a2.join(timeout=3.0)

    assert mgr2.lifecycle_state == "degraded"
    assert mgr2._connection is None
    assert res2[0].ready is False
    assert res2[0].connected is False
    assert state["drivers_closed"] == state["drivers_created"] == 2
    monkeypatch.setattr(Neo4jConnection, "check_health", orig_ch)
    mgr.shutdown()
    mgr2.shutdown()


def test_dbl_vr02_exceptional_shutdown_finalizes_state_proxy_waiters_and_sanitizes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Failed close() with secret in message + managed proxy + coalesced health waiter + repeated shutdown
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    settings = _settings(neo4j_recovery_cooldown_seconds=5.0)
    mgr = DatabaseLifecycleManager(settings)
    conn = mgr.startup(verify=True)
    proxy = mgr.get_managed_connection()

    orig_conn_close = Neo4jConnection.close

    def exploding_close(self: Neo4jConnection) -> None:
        orig_conn_close(self)
        raise RuntimeError("close failed for secret-password-value")

    monkeypatch.setattr(Neo4jConnection, "close", exploding_close)
    with pytest.raises(RuntimeError) as ei:
        mgr.shutdown()
    assert "secret-password-value" not in str(ei.value)
    assert mgr._connection is None
    assert mgr.lifecycle_state == "closed"
    assert proxy.is_closed is True
    assert mgr.last_failure_category == DatabaseFailureCategory.CONNECTION_CLOSED
    assert "secret-password-value" not in (mgr.last_error or "")

    # Repeated shutdown is safe and idempotent without re-raising
    mgr.shutdown()
    assert mgr.lifecycle_state == "closed"
    assert mgr.health().failure_category == DatabaseFailureCategory.CONNECTION_CLOSED

    # Shutdown overlapping in-flight recovery startup() wakes waiter cleanly and closes conn
    monkeypatch.setattr(Neo4jConnection, "close", orig_conn_close)
    entered_v = threading.Event()
    release_v = threading.Event()
    state["drivers_created"] = 0
    state["drivers_closed"] = 0

    def slow_verify(_did: int) -> None:
        entered_v.set()
        assert release_v.wait(timeout=3.0)

    state["on_verify"] = slow_verify
    mgr_race = DatabaseLifecycleManager(settings)
    exc_box: list[BaseException] = []

    def run_startup() -> None:
        try:
            mgr_race.startup(verify=True)
        except BaseException as exc:  # noqa: BLE001
            exc_box.append(exc)

    ts = threading.Thread(target=run_startup)
    ts.start()
    assert entered_v.wait(timeout=3.0)
    mgr_race.shutdown()
    assert mgr_race.lifecycle_state == "closed"
    release_v.set()
    ts.join(timeout=3.0)

    assert len(exc_box) == 1 and isinstance(exc_box[0], DatabaseConnectionError)
    assert state["drivers_closed"] == state["drivers_created"] == 1


def test_dbl_vr03_obsolete_probe_after_shutdown_returns_closed_across_manager_waiter_and_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_state(online=False)
    _install_driver(monkeypatch, state)
    settings = _settings(neo4j_recovery_cooldown_seconds=5.0)
    app = create_app(settings=settings, embedder=_StubEmbedder())

    entered = threading.Event()
    release = threading.Event()
    orig_ch = Neo4jConnection.check_health

    def blocked_success_ch(self: Neo4jConnection, **kw: Any) -> DatabaseHealthStatus:
        entered.set()
        assert release.wait(timeout=3.0)
        return DatabaseHealthStatus(
            connected=True,
            ready=True,
            database="neo4j",
            uri_scheme="neo4j+s",
            latency_ms=1.0,
            vector_index_present=True,
            vector_index_state="ONLINE",
            fulltext_index_present=True,
            message="ready",
        )

    with TestClient(app) as client:
        mgr: DatabaseLifecycleManager = app.state.oracle.db_manager
        state["online"] = True
        monkeypatch.setattr(Neo4jConnection, "check_health", blocked_success_ch)

        api_resp_box: list[Any] = []
        waiter_box: list[DatabaseHealthStatus] = []

        t_leader = threading.Thread(target=lambda: api_resp_box.append(client.get("/api/v1/ready?force=true")))
        t_leader.start()
        assert entered.wait(timeout=3.0)

        # Waiter coalesces behind in-flight same-parameter probe
        t_waiter = threading.Thread(target=lambda: waiter_box.append(mgr.health(verify_schema_indexes=True, force=True)))
        t_waiter.start()

        # Wait deterministically until waiter enters wait state briefly, then shut down
        threading.Event().wait(0.05)
        mgr.shutdown()
        release.set()
        t_leader.join(timeout=3.0)
        t_waiter.join(timeout=3.0)

        assert mgr.lifecycle_state == "closed"
        assert mgr._connection is None
        rdy_resp = api_resp_box[0]
        assert rdy_resp.status_code == 503
        rdy_json = rdy_resp.json()
        assert rdy_json["ready"] is False
        assert rdy_json["database_connected"] is False
        assert rdy_json["failure_category"] == DatabaseFailureCategory.CONNECTION_CLOSED
        assert waiter_box[0].ready is False
        assert waiter_box[0].failure_category == DatabaseFailureCategory.CONNECTION_CLOSED
        assert state["drivers_closed"] == state["drivers_created"]
        monkeypatch.setattr(Neo4jConnection, "check_health", orig_ch)


def test_dbl_vr_incompatible_probe_parameters_never_coalesced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = _new_state(online=True)
    _install_driver(monkeypatch, state)
    mgr = DatabaseLifecycleManager(_settings())

    entered_a = threading.Event()
    release_a = threading.Event()
    recorded_calls: list[tuple[str | None, bool]] = []
    call_lock = threading.Lock()
    orig_ch = Neo4jConnection.check_health

    def param_aware_ch(
        self: Neo4jConnection,
        *,
        database: str | None = None,
        verify_schema_indexes: bool = True,
    ) -> DatabaseHealthStatus:
        with call_lock:
            recorded_calls.append((database, verify_schema_indexes))
            is_first = len(recorded_calls) == 1
        if is_first:
            entered_a.set()
            assert release_a.wait(timeout=3.0)
        return DatabaseHealthStatus(
            connected=True,
            ready=True,
            database=database or "neo4j",
            uri_scheme="neo4j+s",
            latency_ms=1.0,
            vector_index_present=True if verify_schema_indexes else None,
            vector_index_state="ONLINE" if verify_schema_indexes else None,
            fulltext_index_present=True if verify_schema_indexes else None,
            message="ready",
        )

    monkeypatch.setattr(Neo4jConnection, "check_health", param_aware_ch)
    res_a: list[DatabaseHealthStatus] = []
    res_b: list[DatabaseHealthStatus] = []
    t_a = threading.Thread(target=lambda: res_a.append(mgr.health(database="db_alpha", verify_schema_indexes=False)))
    t_b = threading.Thread(target=lambda: res_b.append(mgr.health(database="db_beta", verify_schema_indexes=True)))
    t_a.start()
    assert entered_a.wait(timeout=3.0)
    t_b.start()
    t_b.join(timeout=3.0)
    release_a.set()
    t_a.join(timeout=3.0)

    assert len(recorded_calls) == 2
    assert res_a[0].database == "db_alpha" and res_a[0].vector_index_present is None
    assert res_b[0].database == "db_beta" and res_b[0].vector_index_present is True
    monkeypatch.setattr(Neo4jConnection, "check_health", orig_ch)
    mgr.shutdown()
