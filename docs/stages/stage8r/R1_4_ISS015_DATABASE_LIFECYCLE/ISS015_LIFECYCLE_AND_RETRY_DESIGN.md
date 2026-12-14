# PROJECT ORACLE — ISS-015 LIFECYCLE, BOUNDED RETRY & CONCURRENCY DESIGN

## 1. Lifecycle State Machine (`DatabaseLifecycleManager`)

States tracked under `threading.RLock()` on `DatabaseLifecycleManager._state`:

```mermaid
stateDiagram-v2
    [*] --> uninitialized
    uninitialized --> recovering: startup(verify=True)
    recovering --> healthy: verify_connectivity() succeeds (gen unchanged)
    recovering --> degraded: verify_connectivity() fails (driver closed)
    healthy --> degraded: health() fails OR mark_degraded() on session outage
    degraded --> recovering: recover(force=True) / health() / post-cooldown access
    healthy --> closed: shutdown() (gen += 1, driver closed)
    degraded --> closed: shutdown() (gen += 1)
    uninitialized --> closed: shutdown() (gen += 1)
    closed --> recovering: explicit startup(verify=True)
```

### Key Concurrency & Safety Invariants
1. **Single-Flight Mutual Exclusion (`self._lock`)**: Concurrent calls to `startup()`, `health()`, `recover()`, `shutdown()`, or `_ManagedLifecycleConnection._acquire_connection()` serialize cleanly, preventing duplicate driver storms.
2. **Generation Epoch Fencing (`self._generation`)**: Calling `shutdown()` increments `_generation` and transitions `_state` to `"closed"`. Any in-flight verification whose captured generation is superseded closes its newly opened driver immediately instead of mutating `self._connection` or overriding `"closed"`.
3. **Zero Leaked Failed Probes**: Whenever `Neo4jConnection.__init__` fails after driver creation, `startup(verify=True)` fails connectivity, or `health()` detects `connected=False`, `.close()` executes immediately and `self._connection` is cleared (`None`).

## 2. Three-Layer Retry & Timeout Bounding

| Layer | Configuration Parameter | Default | Role |
|---|---|---:|---|
| TCP/Driver Connect | `neo4j_connection_timeout_seconds` | `10.0s` | Per-attempt socket connect budget |
| Pool Acquisition | `neo4j_connection_acquisition_timeout_seconds` | `15.0s` | Max wait for free pooled socket |
| Application Connect Retries | `neo4j_connect_retries`, `neo4j_retry_backoff_seconds` | `2`, `0.5s` | Exponential backoff (`backoff * 2^(attempt-1)`) |
| Startup Wall-Clock Deadline | `neo4j_startup_deadline_seconds` | `15.0s` | Caps retry + backoff wall-clock duration in `verify_connectivity()` |
| Driver Managed Tx Retry | `neo4j_max_transaction_retry_time_seconds` | `2.0s` | Passed as `max_transaction_retry_time` to `GraphDatabase.driver(...)` (replaces Neo4j 30.0s default) |
| Degraded Cooldown | `neo4j_recovery_cooldown_seconds` | `2.0s` | Fast-fails data & background refresh paths (`EntityResolver.refresh()`, `_ManagedLifecycleConnection`) during outages |

## 3. Degraded Startup & `_ManagedLifecycleConnection` Coordination

- On `build_app_state()` in `src/api/lifespan.py`:
  - `db_manager.startup(verify=True)` attempts bounded verification.
  - On failure, `db_startup_failed=True` prevents calling `EntityResolver.refresh(force=False)` at startup and uses `db_manager.get_managed_connection()` (creating zero duplicate drivers while wiring `GraphReadService`, `KnowledgeGraphRepository`, `EntityResolver(..., lifecycle_manager=db_manager)`, and `RetrievalPipeline`).
  - Existing unit-test monkeypatches overriding `DatabaseLifecycleManager.get_connection` remain respected via `type(db_manager).get_connection is not DatabaseLifecycleManager.get_connection`.
- During active outage cooldown:
  - `EntityResolver.refresh(force=False)` detects `lifecycle_manager.is_in_recovery_cooldown` or `connection.is_closed`, skips querying Neo4j, retains any stale catalog safely without resetting `_last_loaded_monotonic`, and emits sanitized warnings.
  - `_ManagedLifecycleConnection.read_session()` / `session()` raise `DatabaseConnectionError` in `<1 ms`, causing `RetrievalPipeline` to return `retrieval_status="database_unavailable"` with `conclusion_readiness="service_degraded_do_not_conclude"` and data routes (`/documents`, `/graph/*`, `/dashboard/summary`, `/evidence/*`) to return `HTTP 503`.
- After cooldown expiration (or via `GET /api/v1/ready` / `recover()`), a single verified connection is probed; upon success, `DatabaseLifecycleManager` heals back to `"healthy"` transparently without API restart.
