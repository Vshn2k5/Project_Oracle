"""FastAPI dependency providers for Project Oracle backend routes."""

from __future__ import annotations

from fastapi import HTTPException, Request, status

from src.api.lifespan import OracleAppState
from src.ingestion.controlled import GraphReadService
from src.retrieval.pipeline import RetrievalPipeline


def get_oracle_state(request: Request) -> OracleAppState:
    oracle = getattr(request.app.state, "oracle", None)
    if oracle is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Backend application state is not initialized.",
        )
    return oracle


def get_graph_read_service(request: Request) -> GraphReadService:
    oracle = get_oracle_state(request)
    if oracle.graph_read_service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Graph read service is unavailable.",
        )
    return oracle.graph_read_service


def get_retrieval_pipeline(request: Request) -> RetrievalPipeline:
    oracle = get_oracle_state(request)
    if oracle.retrieval_pipeline is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Retrieval pipeline is unavailable (check Neo4j and embedding components).",
        )
    return oracle.retrieval_pipeline
