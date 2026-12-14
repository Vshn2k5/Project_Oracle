# PROJECT ORACLE — HEALTH, READINESS & RECOVERY CONTRACT (R1.4)

## 1. Endpoint HTTP Semantics Across Runtime States

| Endpoint | Healthy DB + Embedder | Connected DB, Missing/Offline Indexes | Connected DB, Missing Embedder | Degraded / Unreachable DB | Closed Lifecycle Manager |
|---|---|---|---|---|---|
| `GET /api/v1/health` | `200` (`status="ok"`) | `200` (`status="ok"`) | `200` (`status="ok"`) | `200` (`status="ok"`) | `200` (`status="ok"`) |
| `GET /api/v1/ready` | `200` (`ready=true`, `lifecycle_state="healthy"`) | `503` (`ready=false`, `database_connected=true`) | `503` (`ready=false`, `embedding_ready=false`) | `503` (`ready=false`, `database_connected=false`, `lifecycle_state="degraded"`) | `503` (`failure_category="CONNECTION_CLOSED"`, `lifecycle_state="closed"`) |
| `GET /api/v1/system/status` | `200` (`api_status="ok"`) | `200` (`api_status="degraded"`) | `200` (`api_status="degraded"`) | `200` (`api_status="degraded"`) | `200` (`api_status="degraded"`) |
| `GET /api/v1/documents`, `/graph/*`, `/dashboard/summary`, `/evidence/{id}` | `200` / `404` | `200` / `404` (if nodes exist) | `200` / `404` | `503` (fail-fast in cooldown; sanitized detail) | `503` |
| `POST /api/v1/retrieval/search` | `200` (`success` / `partial_evidence` / `insufficient_evidence` / `no_relevant_context` / `empty_query`) | `200` (`database_unavailable` if vector/ft queries fail) | `503` (`retrieval_pipeline is None`) | `200` (`retrieval_status="database_unavailable"`, `evidence_coverage.conclusion_readiness="service_degraded_do_not_conclude"`) | `200` (`database_unavailable`) |

## 2. Readiness Schema Additions (`src/api/schemas.py`)

`ReadyResponse` retains all prior required fields unchanged and adds backward-compatible optional field:
- `lifecycle_state: str | None = None` (`"uninitialized" | "healthy" | "degraded" | "recovering" | "closed" | None`)

## 3. Security & Provenance Guarantees

- `settings.neo4j_password` and non-localhost hostnames (`*.databases.neo4j.io`) are scrubbed by `_sanitize_error_text()` across `DatabaseLifecycleManager.health()`, `DatabaseLifecycleManager._record_failure_locked()`, `EntityResolver.refresh()`, and `build_app_state()` (`startup_errors["neo4j"]`).
- `apply_schema()` is never executed during FastAPI startup, `/ready`, `/system/status`, or retrieval paths.
- Degraded retrieval responses preserve `coverage_status="unavailable_database"`, `recommended_retrieval_status="database_unavailable"`, and `conclusion_readiness="service_degraded_do_not_conclude"`, consumed conservatively by `frontend/src/utils/evidenceCoverage.ts`.
