# PROJECT ORACLE — LIFECYCLE CONTRACT & BENCHMARK REPORT (R1.4-V)

## 1. Timeout, Retry-Scheduling Budget & Wall-Clock Contract

| Setting | Default | Driver/Lifecycle Semantics |
|---|---:|---|
| `neo4j_connection_timeout_seconds` | `10.0s` | Per-attempt TCP/Bolt socket timeout inside `GraphDatabase.driver(...)` |
| `neo4j_connection_acquisition_timeout_seconds` | `15.0s` | Pool checkout deadline |
| `neo4j_max_transaction_retry_time_seconds` | `2.0s` | Managed `execute_read`/`execute_write` cap (replaces Neo4j default `30.0s`) |
| `neo4j_connect_retries`, `neo4j_retry_backoff_seconds` | `2`, `0.5s` | Exponential retry sleeps between connectivity attempts (`0.5s`, `1.0s`) |
| `neo4j_startup_deadline_seconds` | `15.0s` | **Retry-scheduling budget**: caps whether another retry/backoff starts; in-flight attempts stay bounded at `<= deadline + neo4j_connection_timeout_seconds` (`0` orphan worker threads spawned) |
| `neo4j_recovery_cooldown_seconds` | `2.0s` | Fast-fail window for data sessions, `EntityResolver.refresh(force=False)`, and routine `/ready` coalescing |

## 2. Single-Flight Coalescing & Forced Probe Contract (`DatabaseLifecycleManager`)

- `health(force=False)` / `/api/v1/ready`:
  - Returns `CONNECTION_CLOSED` when `lifecycle_state == "closed"` (`0` probes).
  - Reuses cached degraded status (`0` probes, `latency_ms=0.0`) while `lifecycle_state == "degraded"` and `is_in_recovery_cooldown` is `True`.
  - Coalesces concurrent callers via `threading.Condition(self._lock)` (`_probe_in_flight`) outside the mutex during network I/O, guaranteeing `max_overlapping_probes == 1` and allowing unrelated liveness (`/health`) to remain non-blocking.
- `health(force=True)` / `recover(force=True)` / `/api/v1/ready?force=true`:
  - Bypasses cooldown coalescing to run a bounded single-flight live probe immediately.
- `_ManagedLifecycleConnection` + `mark_degraded()`:
  - Long-lived services always hold `_ManagedLifecycleConnection`, resolving current connection epoch transparently after recovery.
  - Stale/superseded failures (`failed_connection is not self._connection`, stale `expected_epoch`, or stale `expected_generation`) return `False` without altering active `"healthy"` state.

## 3. Error Taxonomy & Shared Driver Preservation (`DBL-R06`)

| Exception Group | `_is_connection_degrading_error()` | Lifecycle Impact | Category Recorded |
|---|---|---|---|
| `ServiceUnavailable`, `SessionExpired`, `OSError` | `True` | Closes driver, enters degraded cooldown | `CONNECTION_REFUSED_OR_STOPPED` / `ROUTING_UNAVAILABLE` / `TIMEOUT` / `DRIVER_ERROR` |
| `DatabaseUnavailable` | `True` | Closes driver, enters degraded cooldown | `DATABASE_UNAVAILABLE` |
| `ConnectionAcquisitionTimeoutError` | `True` | Closes driver, enters degraded cooldown | `TIMEOUT` |
| `AuthError`, `AuthConfigurationError` | `True` | Closes driver (fail-fast) | `AUTHENTICATION_FAILED` |
| `CertificateConfigurationError` | `True` | Closes driver (fail-fast) | `TLS_HANDSHAKE_ERROR` |
| `CypherSyntaxError`, `CypherTypeError`, `ConstraintError`, `Forbidden`, `TransactionError`, `ResultConsumedError`, app `ValueError` | **`False`** | **Preserves healthy shared driver (`is_closed=False`) and propagates raw exception cleanly** | Unchanged (`healthy`) |

## 4. EntityResolver Epoch Freshness Contract (`DBL-R07`)

- `EntityResolver` stores `_loaded_connection_epoch` whenever `lifecycle_manager` is supplied.
- On database outage recovery to a new `connection_epoch`, `is_catalog_stale` immediately becomes `True` (`ReadyResponse.entity_catalog_stale = True`) even before TTL (`300s`) expires.
- Next `refresh(force=False)` sees `_loaded_connection_epoch != lifecycle_manager.connection_epoch` and reloads the updated catalog; if refresh fails or DB is in cooldown, previously loaded stale entities remain safely usable while `is_catalog_stale=True` and sanitized `last_error` are preserved.

## 5. Complete R1.4-V Benchmark Measurements

| Group / Workload | Configuration | n | Median (ms) | Mean (ms) | Max (ms) | Notes / Invariants |
|---|---|---:|---:|---:|---:|---|
| 1A. Local connection refused (`S16`, `_StubEmb`) | `timeout=1.0, retries=2, backoff=0.5, deadline=8.0` | 10 | **4530.22** | 4530.27 | 4536.68 | vs `38,649.07 ms` pre-R1.4 (`< 5000 ms` MET) |
| 1B. Local connection refused (tight budget) | `timeout=0.35, retries=2, backoff=0.2, deadline=1.5` | 5 | **1674.82** | 1675.39 | 1687.41 | Deadline-scheduled exit |
| 1C. Local connection refused (defaults) | `timeout=10.0, retries=2, backoff=0.5, deadline=15.0` | 2 | **7621.21** | 7621.21 | 7625.86 | Bounded default retry scheduling |
| 2A. Controlled hanging TCP server (`S16`) | `timeout=1.0, retries=2, backoff=0.5, deadline=8.0` | 5 | **4529.68** | 4531.41 | 4542.04 | `15` accepted sockets; `worker_alive_after_cleanup=False` |
| 2B. Controlled hanging TCP server (tight) | `timeout=0.35, retries=2, backoff=0.2, deadline=1.5` | 5 | **1677.33** | 1678.94 | 1685.99 | `15` accepted sockets; `worker_alive_after_cleanup=False` |
| 3A. Healthy establishment (double) | `neo4j_connect_retries=2` | 10 | **0.11** | 0.14 | 0.36 | Single driver retained |
| 3B. Live read-only AuraDB `d6cee752` (single check) | `.env` `neo4j+s://` | 1 | `747.73` startup / `525.73` health | — | — | `connected=True, ready=True` |
| 4. Disconnect & stale rejection | `mark_degraded` / stale A | 10 | **0.02** active / **0.00** stale | 0.03 / 0.00 | 0.05 / 0.01 | Stale returns `False` cleanly |
| 5. Recovery coalesced vs forced | Cooldown vs `?force=true` | 10 | **0.01** coalesced / **0.06** forced | 0.01 / 0.06 | 0.02 / 0.10 | `0` probes inside cooldown |
| 6. Concurrent 8-thread `/ready` burst (150ms slow probe) | Expired cooldown | 8 | **214.65** (`/health` overlap **4.74 ms**) | 207.41 | 218.15 | **`1` probe driver created & `1` closed (`max_overlap=1`)** |
| 7. Degraded HTTP requests (cooldown) | `/health`, `/retrieval/search`, `/documents` | 10 | **3.68** / **5.18** / **4.52** | 4.49 / 7.05 / 4.38 | 10.85 / 24.62 / 5.44 | `200`, `200 database_unavailable`, `503` |
| 8. Shutdown cleanup | `shutdown()` | 10 | **0.00** | 0.00 | 0.01 | `drivers_created == drivers_closed` |
| Separate Full Cold App Startup (Real CPU Embedder) | Unreachable `S16` + `embedder_override=None` | 1 | **50,544.86** | — | 50,544.86 | End-to-end measured (`~4.53s` DB + `~46s` `ISS-014` HF/PyTorch cold load) |
