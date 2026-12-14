"""Health, readiness, and component status routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status

from src.api.dependencies import get_oracle_state
from src.api.lifespan import OracleAppState
from src.api.schemas import (
    ComponentStatusItem,
    HealthResponse,
    ReadyResponse,
    SystemStatusResponse,
)

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Liveness probe returning application health without touching external dependencies."""
    return HealthResponse(status="ok")


@router.get("/ready", response_model=ReadyResponse)
def readiness_check(
    response: Response,
    force: bool = Query(default=False, description="Force an immediate live database probe even during degraded cooldown."),
    oracle: OracleAppState = Depends(get_oracle_state),
) -> ReadyResponse:
    """Readiness probe verifying Neo4j connectivity, vector/full-text indexes, and CPU embedder."""
    if oracle.db_manager is None:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadyResponse(
            ready=False,
            database_connected=False,
            database="unconfigured",
            uri_scheme="unknown",
            embedding_ready=oracle.embedder is not None,
            entity_catalog_size=0,
            entity_catalog_stale=True,
            latency_ms=0.0,
            failure_category="CONFIGURATION_ERROR",
            message="Database lifecycle manager not initialized.",
        )

    if force and hasattr(oracle.db_manager, "recover"):
        db_health = oracle.db_manager.recover(force=True)
    else:
        db_health = oracle.db_manager.health(verify_schema_indexes=True)
    emb_ready = oracle.embedder is not None
    catalog_size = (
        oracle.entity_resolver.catalog_size if oracle.entity_resolver is not None else 0
    )
    catalog_stale = (
        oracle.entity_resolver.is_catalog_stale if oracle.entity_resolver is not None else None
    )
    overall_ready = db_health.connected and db_health.ready and emb_ready
    if not overall_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    message = db_health.message
    if db_health.connected and db_health.ready and not emb_ready:
        message = "CPU embedding model is not initialized."

    return ReadyResponse(
        ready=overall_ready,
        database_connected=db_health.connected,
        database=db_health.database,
        uri_scheme=db_health.uri_scheme,
        vector_index_present=db_health.vector_index_present,
        vector_index_state=db_health.vector_index_state,
        fulltext_index_present=db_health.fulltext_index_present,
        embedding_ready=emb_ready,
        entity_catalog_size=catalog_size,
        entity_catalog_stale=catalog_stale,
        latency_ms=db_health.latency_ms,
        failure_category=db_health.failure_category,
        lifecycle_state=getattr(oracle.db_manager, "lifecycle_state", None),
        message=message,
    )


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status(
    response: Response,
    oracle: OracleAppState = Depends(get_oracle_state),
) -> SystemStatusResponse:
    """Report real runtime availability across retrieval, graph, embeddings, and frozen LLM tier."""
    ready_payload = readiness_check(response=response, force=False, oracle=oracle)
    # System status endpoint itself always returns 200 with structured component statuses
    response.status_code = status.HTTP_200_OK

    components = {
        "neo4j_auradb": ComponentStatusItem(
            status="online" if ready_payload.database_connected else "unavailable",
            details=(
                f"Connected to {ready_payload.database} ({ready_payload.uri_scheme}); "
                f"vector_index={ready_payload.vector_index_state}"
                if ready_payload.database_connected
                else f"Unavailable ({ready_payload.failure_category})"
            ),
            required_for_retrieval=True,
        ),
        "cpu_embeddings": ComponentStatusItem(
            status="online" if oracle.embedder is not None else "unavailable",
            details=(
                f"{oracle.settings.embedding_model} ({oracle.embedder.dimension}-D, device={oracle.settings.embedding_device})"
                if oracle.embedder is not None and oracle.settings is not None
                else "Embedding model unavailable"
            ),
            required_for_retrieval=True,
        ),
        "hybrid_retrieval": ComponentStatusItem(
            status="online" if oracle.retrieval_pipeline is not None and ready_payload.ready else "degraded",
            details="Vector + Full-Text Keyword + Bounded Entity Graph + ContextBuilder",
            required_for_retrieval=True,
        ),
        "llm_inference": ComponentStatusItem(
            status="frozen_unavailable_not_required",
            details="Remote LLM server work temporarily frozen; backend retrieval operates independently without Qwen/vLLM.",
            required_for_retrieval=False,
        ),
    }
    return SystemStatusResponse(
        api_status="ok" if ready_payload.ready else "degraded",
        database=ready_payload,
        components=components,
        future_endpoints_not_implemented=[
            "POST /api/v1/decisions/query (pending specialist agents)",
            "GET /api/v1/agents/runs/{run_id} (pending specialist agents)",
        ],
    )
