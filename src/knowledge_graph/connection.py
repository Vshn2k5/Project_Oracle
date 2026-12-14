"""
Neo4j connection lifecycle, readiness health checking, and diagnostics.

Provides a shared-driver connection manager suitable for both CLI scripts and
long-running FastAPI services:
  - Configuration-driven connection pooling and explicit database selection.
  - Bounded transient retries on connectivity verification with immediate
    fail-fast on authentication errors.
  - Sanitized diagnostics (credentials are never logged or exposed).
  - Lightweight read-only ``check_health()`` interface for API readiness probes.
"""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import logging
import threading
import time
from types import TracebackType
from typing import Any
import urllib.parse

from neo4j import Driver, GraphDatabase, READ_ACCESS, Session
from neo4j.exceptions import (
    AuthConfigurationError,
    AuthError,
    CertificateConfigurationError,
    ConfigurationError as Neo4jDriverConfigurationError,
    ConnectionAcquisitionTimeoutError,
    ConnectionPoolError,
    DatabaseUnavailable,
    Neo4jError,
    ServiceUnavailable,
    SessionExpired,
)

from src.config.settings import Settings

logger = logging.getLogger(__name__)


class DatabaseConnectionError(RuntimeError):
    """Raised when a Neo4j connection cannot be established or verified."""

    def __init__(
        self,
        message: str,
        *,
        category: str = "CONNECTION_FAILED",
        diagnostic_hint: str = "",
    ) -> None:
        super().__init__(message)
        self.category = category
        self.diagnostic_hint = diagnostic_hint


class DatabaseFailureCategory:
    """Sanitized classifications for Neo4j connection and readiness errors."""

    CONNECTION_REFUSED_OR_STOPPED = "CONNECTION_REFUSED_OR_STOPPED"
    ROUTING_UNAVAILABLE = "ROUTING_UNAVAILABLE"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    TLS_HANDSHAKE_ERROR = "TLS_HANDSHAKE_ERROR"
    TIMEOUT = "TIMEOUT"
    DATABASE_NOT_FOUND = "DATABASE_NOT_FOUND"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    CONNECTION_CLOSED = "CONNECTION_CLOSED"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    DRIVER_ERROR = "DRIVER_ERROR"


@dataclass(frozen=True, slots=True)
class DatabaseHealthStatus:
    """
    Lightweight, JSON-serializable database readiness status payload
    designed for reuse behind FastAPI ``/health`` and ``/ready`` endpoints.
    """

    connected: bool
    ready: bool
    database: str
    uri_scheme: str
    latency_ms: float
    server_agent: str | None = None
    vector_index_present: bool | None = None
    vector_index_state: str | None = None
    fulltext_index_present: bool | None = None
    failure_category: str | None = None
    message: str = "ok"
    diagnostic_hint: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _sanitize_error_text(exc: BaseException, settings: Settings) -> str:
    """Scrub passwords, usernames, and sensitive remote host strings from error text."""
    text = str(exc)
    if settings.neo4j_password:
        text = text.replace(settings.neo4j_password, "[REDACTED]")
    parsed = urllib.parse.urlparse(settings.neo4j_uri)
    host = parsed.hostname or ""
    if host and host not in ("localhost", "127.0.0.1", "::1"):
        text = text.replace(host, "<redacted-host>")
    return text


def _classify_connection_error(
    exc: BaseException,
    settings: Settings,
) -> tuple[str, str]:
    """Return ``(failure_category, actionable_diagnostic_hint)`` without leaking secrets."""
    lowered = str(exc).lower()
    if isinstance(exc, (AuthError, AuthConfigurationError)) or "authentication" in lowered or "unauthorized" in lowered:
        return (
            DatabaseFailureCategory.AUTHENTICATION_FAILED,
            "Verify NEO4J_USERNAME and NEO4J_PASSWORD in backend .env.",
        )
    if isinstance(exc, CertificateConfigurationError) or "ssl" in lowered or "tls" in lowered or "certificate" in lowered:
        return (
            DatabaseFailureCategory.TLS_HANDSHAKE_ERROR,
            "Verify whether the URI scheme (+s/+ssc vs neo4j:// or bolt://) matches server TLS settings.",
        )
    if isinstance(exc, Neo4jDriverConfigurationError):
        return (
            DatabaseFailureCategory.CONFIGURATION_ERROR,
            "Verify Neo4j driver URI, routing, and TLS configuration settings.",
        )
    if "database does not exist" in lowered:
        return (
            DatabaseFailureCategory.DATABASE_NOT_FOUND,
            f"Target database {settings.neo4j_database!r} does not exist on the connected Neo4j instance.",
        )
    if isinstance(exc, DatabaseUnavailable):
        return (
            DatabaseFailureCategory.DATABASE_UNAVAILABLE,
            f"Target database {settings.neo4j_database!r} is temporarily unavailable on the Neo4j server.",
        )
    if "10061" in lowered or "actively refused" in lowered or "connection refused" in lowered:
        return (
            DatabaseFailureCategory.CONNECTION_REFUSED_OR_STOPPED,
            "Database port is refusing TCP connections — ensure the local Neo4j DBMS or Windows service is started.",
        )
    if "unable to retrieve routing information" in lowered:
        return (
            DatabaseFailureCategory.ROUTING_UNAVAILABLE,
            "Routing table retrieval failed (often caused by a stopped Neo4j DBMS or unreachable routing port on 7687/7688).",
        )
    if isinstance(exc, ConnectionAcquisitionTimeoutError) or "timeout" in lowered or "timed out" in lowered:
        return (
            DatabaseFailureCategory.TIMEOUT,
            "Connection timed out waiting for Neo4j server response or pool acquisition.",
        )
    return (
        DatabaseFailureCategory.DRIVER_ERROR,
        f"Check Neo4j service state and configured URI scheme ({urllib.parse.urlparse(settings.neo4j_uri).scheme!r}).",
    )


def _is_connection_degrading_error(exc: BaseException) -> bool:
    """
    Return True only for transport, pool, routing, auth, or database-unavailability
    failures that justify invalidating and closing the shared driver connection.

    Query syntax errors, constraint violations, authorization/forbidden Cypher
    errors, transaction logic errors, and unrelated application exceptions do NOT
    indicate a broken driver pool and must propagate without tearing down the
    shared connection.
    """
    if isinstance(exc, DatabaseConnectionError):
        return exc.category != DatabaseFailureCategory.CONNECTION_CLOSED
    if isinstance(
        exc,
        (
            ServiceUnavailable,
            SessionExpired,
            DatabaseUnavailable,
            ConnectionPoolError,
            AuthError,
            Neo4jDriverConfigurationError,
            OSError,
        ),
    ):
        return True
    return False


class Neo4jConnection:
    """
    Manages a shared Neo4j Driver lifecycle and connection pool for Project Oracle.

    Designed to be held as an application-wide singleton (or injected via FastAPI
    application state) rather than recreated per query.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._closed = False
        parsed = urllib.parse.urlparse(settings.neo4j_uri)
        self._uri_scheme = parsed.scheme or "unknown"
        driver: Driver | None = None
        try:
            driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(
                    settings.neo4j_username,
                    settings.neo4j_password,
                ),
                connection_timeout=settings.neo4j_connection_timeout_seconds,
                connection_acquisition_timeout=settings.neo4j_connection_acquisition_timeout_seconds,
                max_connection_pool_size=settings.neo4j_max_connection_pool_size,
                max_connection_lifetime=settings.neo4j_max_connection_lifetime_seconds,
                max_transaction_retry_time=settings.neo4j_max_transaction_retry_time_seconds,
            )
            self._driver: Driver = driver
            logger.info(
                "Neo4j driver created (scheme=%s, database=%s, pool_size=%d, max_tx_retry=%.2fs).",
                self._uri_scheme,
                settings.neo4j_database,
                settings.neo4j_max_connection_pool_size,
                settings.neo4j_max_transaction_retry_time_seconds,
            )
        except Exception:
            if driver is not None:
                try:
                    driver.close()
                except Exception:
                    pass
            raise

    @property
    def settings(self) -> Settings:
        """Settings associated with this connection."""
        return self._settings

    @property
    def database(self) -> str:
        """Configured default target database name."""
        return self._settings.neo4j_database

    @property
    def is_closed(self) -> bool:
        return self._closed

    def verify_connectivity(self) -> None:
        """
        Verify Neo4j reachability with bounded retries for transient unavailability.

        ``neo4j_startup_deadline_seconds`` acts as a retry-scheduling budget controlling
        whether additional retry sleeps or attempts begin; individual driver calls
        still obey Neo4j driver timeout settings (``connection_timeout``,
        ``connection_acquisition_timeout``, routing, DNS, and TLS handshakes) without
        spawning orphan background cancellation threads.
        Authentication, TLS config, and missing-database errors fail fast.
        """
        self._ensure_open()
        max_attempts = max(1, int(self._settings.neo4j_connect_retries) + 1)
        backoff = float(self._settings.neo4j_retry_backoff_seconds)
        deadline = time.monotonic() + float(self._settings.neo4j_startup_deadline_seconds)
        last_exc: BaseException | None = None

        for attempt in range(1, max_attempts + 1):
            try:
                self._driver.verify_connectivity()
                logger.info("Neo4j connectivity verified (attempt %d/%d).", attempt, max_attempts)
                return
            except (
                AuthError,
                AuthConfigurationError,
                CertificateConfigurationError,
                Neo4jDriverConfigurationError,
            ) as exc:
                category, hint = _classify_connection_error(exc, self._settings)
                sanitized = _sanitize_error_text(exc, self._settings)
                raise DatabaseConnectionError(
                    f"Neo4j connection configuration/authentication failed for database "
                    f"'{self._settings.neo4j_database}': {sanitized}",
                    category=category,
                    diagnostic_hint=hint,
                ) from exc
            except (ServiceUnavailable, SessionExpired, OSError, Neo4jError) as exc:
                if "database does not exist" in str(exc).lower():
                    category, hint = _classify_connection_error(exc, self._settings)
                    sanitized = _sanitize_error_text(exc, self._settings)
                    raise DatabaseConnectionError(
                        f"Neo4j target database unavailable: {sanitized}",
                        category=category,
                        diagnostic_hint=hint,
                    ) from exc
                last_exc = exc
                if attempt < max_attempts:
                    remaining = deadline - time.monotonic()
                    sleep_for = backoff * (2 ** (attempt - 1))
                    if remaining <= 0.0 or (sleep_for > 0.0 and sleep_for >= remaining):
                        logger.warning(
                            "Neo4j connectivity attempt %d/%d failed (%s); startup deadline reached, aborting further retries.",
                            attempt,
                            max_attempts,
                            type(exc).__name__,
                        )
                        break
                    logger.warning(
                        "Neo4j connectivity attempt %d/%d failed (%s); retrying in %.2fs.",
                        attempt,
                        max_attempts,
                        type(exc).__name__,
                        sleep_for,
                    )
                    if sleep_for > 0:
                        time.sleep(sleep_for)
                else:
                    break
            except Exception as exc:
                last_exc = exc
                break

        assert last_exc is not None
        category, hint = _classify_connection_error(last_exc, self._settings)
        sanitized = _sanitize_error_text(last_exc, self._settings)
        raise DatabaseConnectionError(
            f"Cannot connect to Neo4j (scheme={self._uri_scheme}, "
            f"database={self._settings.neo4j_database}, category={category}): {sanitized}",
            category=category,
            diagnostic_hint=hint,
        ) from last_exc

    def check_health(
        self,
        *,
        database: str | None = None,
        verify_schema_indexes: bool = True,
    ) -> DatabaseHealthStatus:
        """
        Execute a non-mutating readiness check against Neo4j.

        Returns a ``DatabaseHealthStatus`` object without raising connection exceptions,
        making it suitable for API ``/health`` and ``/ready`` routes.
        """
        target_db = (database or self._settings.neo4j_database).strip()
        if not target_db:
            raise ValueError("Target database name cannot be empty.")

        if self._closed:
            return DatabaseHealthStatus(
                connected=False,
                ready=False,
                database=target_db,
                uri_scheme=self._uri_scheme,
                latency_ms=0.0,
                failure_category=DatabaseFailureCategory.CONNECTION_CLOSED,
                message="Neo4j connection is closed.",
                diagnostic_hint="Initialize or restart DatabaseLifecycleManager.",
            )

        t0 = time.perf_counter()
        try:
            self._driver.verify_connectivity()
            server_info = self._driver.get_server_info()
            server_agent = getattr(server_info, "agent", None)

            vector_present: bool | None = None
            vector_state: str | None = None
            fulltext_present: bool | None = None

            with self.read_session(database=target_db) as session:
                ping_row = session.execute_read(lambda tx: tx.run("RETURN 1 AS ok").single())
                if not ping_row or ping_row["ok"] != 1:
                    raise RuntimeError("Unexpected ping response from Neo4j.")
                if verify_schema_indexes:
                    idx_rows = session.execute_read(
                        lambda tx: list(
                            tx.run(
                                "SHOW INDEXES YIELD name, type, state "
                                "WHERE name IN ['chunk_embedding', 'chunk_text_index']"
                            )
                        )
                    )
                    by_name = {row["name"]: row for row in idx_rows}
                    vec = by_name.get("chunk_embedding")
                    ft = by_name.get("chunk_text_index")
                    vector_present = vec is not None
                    vector_state = vec["state"] if vec is not None else None
                    fulltext_present = ft is not None

            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            ready = (
                vector_present is True and vector_state == "ONLINE"
                if verify_schema_indexes
                else True
            )
            msg = (
                "ready"
                if ready
                else "connected, but required vector index 'chunk_embedding' is missing or offline"
            )
            return DatabaseHealthStatus(
                connected=True,
                ready=ready,
                database=target_db,
                uri_scheme=self._uri_scheme,
                latency_ms=latency_ms,
                server_agent=server_agent,
                vector_index_present=vector_present,
                vector_index_state=vector_state,
                fulltext_index_present=fulltext_present,
                failure_category=None,
                message=msg,
                diagnostic_hint=(
                    ""
                    if ready
                    else "Run schema verification / approved apply_schema migration to create chunk_embedding."
                ),
            )
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            category, hint = _classify_connection_error(exc, self._settings)
            return DatabaseHealthStatus(
                connected=False,
                ready=False,
                database=target_db,
                uri_scheme=self._uri_scheme,
                latency_ms=latency_ms,
                failure_category=category,
                message=_sanitize_error_text(exc, self._settings),
                diagnostic_hint=hint,
            )

    @contextmanager
    def session(self, *, database: str | None = None) -> Generator[Session, None, None]:
        """Provide a Neo4j session bound to the configured (or explicit) database."""
        self._ensure_open()
        target_db = (database if database is not None else self._settings.neo4j_database).strip()
        if not target_db:
            raise ValueError("Target database name cannot be empty.")
        logger.debug("Opening Neo4j session (database=%s).", target_db)
        with self._driver.session(database=target_db) as session:
            yield session

    @contextmanager
    def read_session(self, *, database: str | None = None) -> Generator[Session, None, None]:
        """Provide a Neo4j read-only session with ``READ_ACCESS`` routing."""
        self._ensure_open()
        target_db = (database if database is not None else self._settings.neo4j_database).strip()
        if not target_db:
            raise ValueError("Target database name cannot be empty.")
        logger.debug("Opening Neo4j read session (database=%s).", target_db)
        with self._driver.session(
            database=target_db,
            default_access_mode=READ_ACCESS,
        ) as session:
            yield session

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("Neo4j connection is closed.")

    def close(self) -> None:
        """Close the Neo4j driver and release pooled connections gracefully."""
        if self._closed:
            return
        try:
            self._driver.close()
        finally:
            self._closed = True
            logger.info("Neo4j connection closed.")

    def __enter__(self) -> "Neo4jConnection":
        self._ensure_open()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()


class _ManagedLifecycleConnection:
    """
    Lifecycle-aware lazy adapter around ``DatabaseLifecycleManager``.

    Avoids creating duplicate unverified drivers at startup when Neo4j is
    unavailable, enforces recovery cooldown during outages so request paths fail
    fast without retry storms, and supports transparent single-flight recovery.
    """

    def __init__(self, manager: "DatabaseLifecycleManager") -> None:
        self._manager = manager
        self._closed = False

    @property
    def settings(self) -> Settings:
        return self._manager._settings

    @property
    def database(self) -> str:
        return self._manager._settings.neo4j_database

    @property
    def is_closed(self) -> bool:
        return self._closed or self._manager.lifecycle_state == "closed"

    @property
    def is_in_recovery_cooldown(self) -> bool:
        return self._manager.is_in_recovery_cooldown

    def _acquire_connection_with_epoch(self) -> tuple[Neo4jConnection, int, int]:
        with self._manager._lock:
            if self.is_closed:
                raise DatabaseConnectionError(
                    "Neo4j connection is closed.",
                    category=DatabaseFailureCategory.CONNECTION_CLOSED,
                    diagnostic_hint="Restart the application lifecycle manager.",
                )
            existing = self._manager._connection
            if (
                existing is not None
                and not existing.is_closed
                and self._manager._state == "healthy"
            ):
                return (existing, self._manager._connection_epoch, self._manager._generation)
            if self._manager.is_in_recovery_cooldown:
                raise DatabaseConnectionError(
                    self._manager.last_error
                    or "Neo4j database temporarily unavailable (recovery cooldown active).",
                    category=(
                        self._manager.last_failure_category
                        or DatabaseFailureCategory.CONNECTION_REFUSED_OR_STOPPED
                    ),
                    diagnostic_hint="Verify Neo4j availability via GET /api/v1/ready.",
                )
        conn = self._manager.startup(verify=True)
        with self._manager._lock:
            return (conn, self._manager._connection_epoch, self._manager._generation)

    def _acquire_connection(self) -> Neo4jConnection:
        conn, _epoch, _gen = self._acquire_connection_with_epoch()
        return conn

    @contextmanager
    def session(self, *, database: str | None = None) -> Generator[Session, None, None]:
        conn, epoch, gen = self._acquire_connection_with_epoch()
        ctx = conn.session(database=database) if database is not None else conn.session()
        try:
            with ctx as sess:
                yield sess
        except Exception as exc:
            if _is_connection_degrading_error(exc):
                self._manager.mark_degraded(
                    exc,
                    failed_connection=conn,
                    expected_generation=gen,
                    expected_epoch=epoch,
                )
            raise

    @contextmanager
    def read_session(self, *, database: str | None = None) -> Generator[Session, None, None]:
        conn, epoch, gen = self._acquire_connection_with_epoch()
        ctx = conn.read_session(database=database) if database is not None else conn.read_session()
        try:
            with ctx as sess:
                yield sess
        except Exception as exc:
            if _is_connection_degrading_error(exc):
                self._manager.mark_degraded(
                    exc,
                    failed_connection=conn,
                    expected_generation=gen,
                    expected_epoch=epoch,
                )
            raise

    def verify_connectivity(self) -> None:
        self._acquire_connection()

    def check_health(
        self,
        *,
        database: str | None = None,
        verify_schema_indexes: bool = True,
    ) -> DatabaseHealthStatus:
        return self._manager.health(
            database=database,
            verify_schema_indexes=verify_schema_indexes,
        )

    def close(self) -> None:
        self._closed = True


class DatabaseLifecycleManager:
    """
    Application-level shared Neo4j driver manager.

    Intended for backend lifespan management (FastAPI startup/shutdown or
    a one-click launcher): creates at most one ``Neo4jConnection`` and reuses
    its driver/connection pool across all queries with thread-safe state,
    bounded retries, degraded cooldown protection, and single-flight recovery.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._lock = threading.RLock()
        self._probe_condition = threading.Condition(self._lock)
        self._startup_in_flight: bool = False
        self._active_probes: dict[tuple[str, bool], dict[str, Any]] = {}
        self._connection: Neo4jConnection | None = None
        self._managed_proxy: _ManagedLifecycleConnection | None = None
        self._state: str = "uninitialized"
        self._generation: int = 0
        self._connection_epoch: int = 0
        self._last_error: str | None = None
        self._last_failure_category: str | None = None
        self._last_failure_monotonic: float | None = None
        self._last_health_status: DatabaseHealthStatus | None = None
        self._last_health_monotonic: float | None = None

    @property
    def connection_epoch(self) -> int:
        """Monotonically incremented whenever the underlying active connection changes or closes."""
        with self._lock:
            return self._connection_epoch

    @property
    def lifecycle_state(self) -> str:
        """Current lifecycle state: uninitialized, healthy, degraded, recovering, or closed."""
        with self._lock:
            return self._state

    @property
    def is_degraded(self) -> bool:
        with self._lock:
            return self._state == "degraded"

    @property
    def is_in_recovery_cooldown(self) -> bool:
        with self._lock:
            if self._state != "degraded" or self._last_failure_monotonic is None:
                return False
            cooldown = float(self._settings.neo4j_recovery_cooldown_seconds)
            if cooldown <= 0.0:
                return False
            return (time.monotonic() - self._last_failure_monotonic) < cooldown

    @property
    def last_error(self) -> str | None:
        with self._lock:
            return self._last_error

    @property
    def last_failure_category(self) -> str | None:
        with self._lock:
            return self._last_failure_category

    def _uri_scheme(self) -> str:
        return urllib.parse.urlparse(self._settings.neo4j_uri).scheme or "unknown"

    def _record_failure_locked(
        self,
        exc: BaseException,
        *,
        expected_generation: int,
    ) -> None:
        if isinstance(exc, DatabaseConnectionError) and exc.category:
            category = exc.category
        else:
            category, _ = _classify_connection_error(exc, self._settings)
        self._last_failure_category = str(category)
        self._last_error = _sanitize_error_text(exc, self._settings)
        self._last_failure_monotonic = time.monotonic()
        if self._generation == expected_generation and self._state != "closed":
            self._state = "degraded"

    def _clear_failure_locked(self, *, expected_generation: int) -> None:
        self._last_error = None
        self._last_failure_category = None
        self._last_failure_monotonic = None
        if self._generation == expected_generation and self._state != "closed":
            self._state = "healthy"

    def _safe_close_connection(self, conn: Neo4jConnection) -> None:
        try:
            conn.close()
        except Exception as exc:
            logger.warning(
                "Suppressed exception closing Neo4j connection: %s",
                _sanitize_error_text(exc, self._settings),
            )

    def mark_degraded(
        self,
        exc: BaseException,
        *,
        failed_connection: Neo4jConnection | None = None,
        expected_generation: int | None = None,
        expected_epoch: int | None = None,
    ) -> bool:
        """
        Mark the manager degraded after an active runtime outage and close stale drivers.

        Returns True if the current active lifecycle connection/state was transitioned
        to degraded; returns False (no-op on shared state) for stale connections,
        superseded epochs, or closed generations.
        """
        with self._lock:
            if self._state == "closed":
                return False
            if expected_generation is not None and expected_generation != self._generation:
                return False
            if expected_epoch is not None and expected_epoch != self._connection_epoch:
                return False

            if failed_connection is not None:
                if self._connection is not failed_connection:
                    if not failed_connection.is_closed:
                        self._safe_close_connection(failed_connection)
                    return False
                self._safe_close_connection(self._connection)
                self._connection = None
                self._connection_epoch += 1
            elif self._connection is not None:
                if not self._connection.is_closed:
                    self._safe_close_connection(self._connection)
                self._connection = None
                self._connection_epoch += 1
            else:
                self._connection_epoch += 1

            self._last_health_status = None
            self._record_failure_locked(exc, expected_generation=self._generation)
            return True

    def startup(self, *, verify: bool = True) -> Neo4jConnection:
        """
        Initialize (or reuse) the shared connection and optionally verify readiness.

        Performs blocking driver creation and connectivity verification outside the
        lifecycle mutex while coordinating concurrent callers via ``_startup_in_flight``
        so unrelated operations (``shutdown``, state reads) are never starved.
        """
        with self._probe_condition:
            while self._startup_in_flight:
                self._probe_condition.wait()
            if self._state == "closed":
                self._generation += 1
                self._connection_epoch += 1
                self._state = "uninitialized"
            gen = self._generation
            existing = (
                self._connection
                if (self._connection is not None and not self._connection.is_closed)
                else None
            )
            if existing is not None and not verify:
                return existing
            self._startup_in_flight = True
            if verify:
                self._state = "recovering"

        try:
            if existing is None:
                try:
                    conn = Neo4jConnection(self._settings)
                except Exception as exc:
                    with self._probe_condition:
                        if self._generation == gen and self._state != "closed":
                            self._last_health_status = None
                            self._record_failure_locked(exc, expected_generation=gen)
                    raise
                if verify:
                    try:
                        conn.verify_connectivity()
                    except Exception as exc:
                        self._safe_close_connection(conn)
                        with self._probe_condition:
                            if self._generation == gen and self._state != "closed":
                                self._last_health_status = None
                                self._record_failure_locked(exc, expected_generation=gen)
                        raise
                with self._probe_condition:
                    if self._generation != gen or self._state == "closed":
                        self._safe_close_connection(conn)
                        raise DatabaseConnectionError(
                            "Database lifecycle manager was shut down during startup.",
                            category=DatabaseFailureCategory.CONNECTION_CLOSED,
                        )
                    if self._connection is None or self._connection.is_closed:
                        self._connection = conn
                        self._connection_epoch += 1
                    else:
                        # A concurrent verified connection won while unverified conn was created
                        self._safe_close_connection(conn)
                    if verify:
                        self._clear_failure_locked(expected_generation=gen)
                        self._last_health_status = None
                    return self._connection

            # Verify existing unclosed connection outside mutex
            try:
                existing.verify_connectivity()
            except Exception as exc:
                self._safe_close_connection(existing)
                with self._probe_condition:
                    if (
                        self._generation == gen
                        and self._state != "closed"
                        and self._connection is existing
                    ):
                        self._connection = None
                        self._connection_epoch += 1
                        self._last_health_status = None
                        self._record_failure_locked(exc, expected_generation=gen)
                raise

            with self._probe_condition:
                if self._generation != gen or self._state == "closed":
                    self._safe_close_connection(existing)
                    if self._connection is existing:
                        self._connection = None
                        self._connection_epoch += 1
                    raise DatabaseConnectionError(
                        "Database lifecycle manager was shut down during startup.",
                        category=DatabaseFailureCategory.CONNECTION_CLOSED,
                    )
                if self._connection is existing:
                    self._clear_failure_locked(expected_generation=gen)
                    self._last_health_status = None
                    return existing
                if self._connection is not None and not self._connection.is_closed:
                    self._safe_close_connection(existing)
                    self._clear_failure_locked(expected_generation=gen)
                    self._last_health_status = None
                    return self._connection
                self._connection = existing
                self._connection_epoch += 1
                self._clear_failure_locked(expected_generation=gen)
                self._last_health_status = None
                return existing
        finally:
            with self._probe_condition:
                self._startup_in_flight = False
                self._probe_condition.notify_all()

    def get_connection(self) -> Neo4jConnection:
        """Return the active shared connection, initializing lazily if needed."""
        with self._lock:
            if self._connection is None or self._connection.is_closed:
                return self.startup(verify=False)
            return self._connection

    def get_managed_connection(self) -> _ManagedLifecycleConnection:
        """Return a lazy, cooldown-aware connection adapter bound to this lifecycle manager."""
        with self._lock:
            if self._managed_proxy is None or self._managed_proxy.is_closed:
                self._managed_proxy = _ManagedLifecycleConnection(self)
            return self._managed_proxy

    def _cached_degraded_status_locked(self, target_db: str) -> DatabaseHealthStatus:
        cached = self._last_health_status
        if cached is not None and not cached.connected and cached.database == target_db:
            return DatabaseHealthStatus(
                connected=False,
                ready=False,
                database=target_db,
                uri_scheme=cached.uri_scheme,
                latency_ms=0.0,
                failure_category=cached.failure_category,
                message=cached.message,
                diagnostic_hint=cached.diagnostic_hint,
            )
        return DatabaseHealthStatus(
            connected=False,
            ready=False,
            database=target_db,
            uri_scheme=self._uri_scheme(),
            latency_ms=0.0,
            failure_category=(
                self._last_failure_category
                or DatabaseFailureCategory.CONNECTION_REFUSED_OR_STOPPED
            ),
            message=self._last_error
            or "Neo4j database unavailable (degraded recovery cooldown active).",
            diagnostic_hint="Wait for cooldown expiry or call /api/v1/ready?force=true to re-probe.",
        )

    def _closed_status(self, target_db: str, message: str) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            connected=False,
            ready=False,
            database=target_db,
            uri_scheme=self._uri_scheme(),
            latency_ms=0.0,
            failure_category=DatabaseFailureCategory.CONNECTION_CLOSED,
            message=message,
            diagnostic_hint="Restart or reinitialize DatabaseLifecycleManager.",
        )

    def _superseded_status(self, target_db: str, latency_ms: float = 0.0) -> DatabaseHealthStatus:
        if self._state == "closed":
            return self._closed_status(target_db, "Neo4j lifecycle manager was closed during health probe.")
        if self._state == "degraded":
            return self._cached_degraded_status_locked(target_db)
        return DatabaseHealthStatus(
            connected=False,
            ready=False,
            database=target_db,
            uri_scheme=self._uri_scheme(),
            latency_ms=latency_ms,
            failure_category=DatabaseFailureCategory.DRIVER_ERROR,
            message="Transient health probe was superseded by a concurrent lifecycle transition.",
            diagnostic_hint="Retry /api/v1/ready to inspect the active database connection.",
        )

    def health(
        self,
        *,
        database: str | None = None,
        verify_schema_indexes: bool = True,
        force: bool = False,
    ) -> DatabaseHealthStatus:
        """
        Run a non-mutating health check with parameter-keyed single-flight coalescing,
        cooldown reuse, generation/epoch fencing against obsolete probes and shutdown,
        non-blocking lock discipline during network I/O, and guaranteed probe cleanup.
        """
        target_db = (database if database is not None else self._settings.neo4j_database).strip()
        if not target_db:
            raise ValueError("Target database name cannot be empty.")
        probe_key = (target_db, bool(verify_schema_indexes))

        with self._probe_condition:
            if self._state == "closed":
                return self._closed_status(target_db, "Neo4j lifecycle manager is closed.")

            if not force and self._state == "degraded" and self.is_in_recovery_cooldown:
                return self._cached_degraded_status_locked(target_db)

            existing_entry = self._active_probes.get(probe_key)
            if existing_entry is not None:
                while not existing_entry["done"]:
                    self._probe_condition.wait()
                if self._state == "closed" or self._generation != existing_entry["gen"]:
                    return self._closed_status(
                        target_db,
                        "Neo4j lifecycle manager was closed during health probe.",
                    )
                if existing_entry["superseded"]:
                    return self._superseded_status(target_db)
                if existing_entry["exc"] is not None:
                    raise existing_entry["exc"]
                return existing_entry["result"]

            gen = self._generation
            start_epoch = self._connection_epoch
            active_conn = (
                self._connection
                if (self._connection is not None and not self._connection.is_closed)
                else None
            )
            entry: dict[str, Any] = {
                "gen": gen,
                "start_epoch": start_epoch,
                "done": False,
                "result": None,
                "exc": None,
                "superseded": False,
            }
            self._active_probes[probe_key] = entry

        try:
            if active_conn is not None:
                try:
                    status = active_conn.check_health(
                        database=target_db,
                        verify_schema_indexes=verify_schema_indexes,
                    )
                except Exception as exc:
                    self.mark_degraded(
                        exc,
                        failed_connection=active_conn,
                        expected_generation=gen,
                        expected_epoch=start_epoch,
                    )
                    with self._probe_condition:
                        entry["exc"] = exc
                    raise

                with self._probe_condition:
                    if self._state == "closed" or self._generation != gen:
                        res = self._closed_status(
                            target_db,
                            "Neo4j lifecycle manager was closed during health probe.",
                        )
                        entry["superseded"] = True
                        entry["result"] = res
                        return res
                    if self._connection is not active_conn or self._connection_epoch != start_epoch:
                        res = self._superseded_status(target_db, status.latency_ms)
                        entry["superseded"] = True
                        entry["result"] = res
                        return res
                    if status.connected:
                        self._clear_failure_locked(expected_generation=gen)
                        self._last_health_status = status
                        self._last_health_monotonic = time.monotonic()
                    else:
                        self._safe_close_connection(active_conn)
                        self._connection = None
                        self._connection_epoch += 1
                        self._last_failure_category = status.failure_category
                        self._last_error = status.message
                        self._last_failure_monotonic = time.monotonic()
                        self._last_health_status = status
                        self._last_health_monotonic = time.monotonic()
                        self._state = "degraded"
                    entry["result"] = status
                    return status

            try:
                probe = Neo4jConnection(self._settings)
            except Exception as exc:
                with self._probe_condition:
                    if self._state == "closed" or self._generation != gen:
                        res = self._closed_status(
                            target_db,
                            "Neo4j lifecycle manager was closed during health probe.",
                        )
                        entry["superseded"] = True
                        entry["result"] = res
                        return res
                    if self._connection_epoch != start_epoch or self._startup_in_flight:
                        res = self._superseded_status(target_db)
                        entry["superseded"] = True
                        entry["result"] = res
                        return res
                    self._record_failure_locked(exc, expected_generation=gen)
                    res = self._cached_degraded_status_locked(target_db)
                    self._last_health_status = res
                    self._last_health_monotonic = time.monotonic()
                    entry["result"] = res
                    return res

            promoted = False
            try:
                status = probe.check_health(
                    database=target_db,
                    verify_schema_indexes=verify_schema_indexes,
                )
                with self._probe_condition:
                    if self._state == "closed" or self._generation != gen:
                        res = self._closed_status(
                            target_db,
                            "Neo4j lifecycle manager was closed during health probe.",
                        )
                        entry["superseded"] = True
                        entry["result"] = res
                        return res

                    if (
                        self._connection_epoch != start_epoch
                        or (self._connection is not None and not self._connection.is_closed)
                        or self._startup_in_flight
                    ):
                        # Obsolete probe result (success OR failure): reject without altering active state.
                        res = self._superseded_status(target_db, status.latency_ms)
                        entry["superseded"] = True
                        entry["result"] = res
                        return res

                    if status.connected:
                        self._connection = probe
                        self._connection_epoch += 1
                        self._clear_failure_locked(expected_generation=gen)
                        self._last_health_status = status
                        self._last_health_monotonic = time.monotonic()
                        promoted = True
                    else:
                        self._last_failure_category = status.failure_category
                        self._last_error = status.message
                        self._last_failure_monotonic = time.monotonic()
                        self._last_health_status = status
                        self._last_health_monotonic = time.monotonic()
                        self._state = "degraded"
                    entry["result"] = status
                    return status
            except Exception as exc:
                with self._probe_condition:
                    if (
                        self._generation == gen
                        and self._state != "closed"
                        and self._connection_epoch == start_epoch
                        and self._connection is None
                        and not self._startup_in_flight
                    ):
                        self._record_failure_locked(exc, expected_generation=gen)
                        self._last_health_status = None
                    entry["exc"] = exc
                raise
            finally:
                if not promoted:
                    self._safe_close_connection(probe)
        finally:
            with self._probe_condition:
                entry["done"] = True
                if self._active_probes.get(probe_key) is entry:
                    self._active_probes.pop(probe_key, None)
                self._probe_condition.notify_all()

    def recover(self, *, force: bool = False) -> DatabaseHealthStatus:
        """
        Attempt bounded single-flight recovery after a degraded startup or outage.

        When ``force=False`` and the recovery cooldown window has not elapsed,
        returns the sanitized coalesced degraded status without probing Neo4j.
        """
        return self.health(verify_schema_indexes=True, force=force)

    def shutdown(self) -> None:
        """
        Close the shared connection gracefully during backend shutdown (idempotent).

        Always finalizes manager state (``"closed"``), invalidates the managed proxy,
        clears cached health results, and wakes waiting callers before closing the driver,
        preserving sanitized diagnostics and propagating genuine close failures.
        """
        with self._probe_condition:
            self._generation += 1
            conn = self._connection
            self._connection = None
            self._connection_epoch += 1
            proxy = self._managed_proxy
            self._managed_proxy = None
            if proxy is not None:
                try:
                    proxy.close()
                except Exception as exc:
                    logger.warning(
                        "Suppressed exception closing managed connection proxy during shutdown: %s",
                        _sanitize_error_text(exc, self._settings),
                    )
            self._last_health_status = None
            self._active_probes.clear()
            self._state = "closed"
            self._probe_condition.notify_all()

        if conn is not None:
            try:
                conn.close()
            except Exception as exc:
                sanitized = _sanitize_error_text(exc, self._settings)
                with self._lock:
                    self._last_failure_category = DatabaseFailureCategory.CONNECTION_CLOSED
                    self._last_error = f"Database driver close failed during shutdown: {sanitized}"
                logger.warning("Neo4j driver close failed during shutdown: %s", sanitized)
                if sanitized != str(exc):
                    raise RuntimeError(sanitized) from exc
                raise

def create_neo4j_connection(settings: Settings) -> Neo4jConnection:
    """Create and verify a Neo4j connection for Project Oracle."""
    connection = Neo4jConnection(settings)
    try:
        connection.verify_connectivity()
    except Exception:
        connection.close()
        raise

    return connection
