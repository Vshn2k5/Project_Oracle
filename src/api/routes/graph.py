"""Bounded graph visualization routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path as ApiPath, Query, status

from src.api.dependencies import get_graph_read_service
from src.api.schemas import (
    GraphEntityDetailResponse,
    GraphSearchResponse,
    GraphSearchResultDTO,
    GraphSnapshotResponse,
    GraphSummaryResponse,
)
from src.ingestion.controlled import GraphReadService

router = APIRouter(tags=["graph"])


@router.get("/graph", response_model=GraphSnapshotResponse)
def get_graph_snapshot(
    limit: int = Query(default=100, ge=1, le=500),
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> GraphSnapshotResponse:
    """Return a bounded subgraph snapshot suitable for frontend rendering."""
    try:
        snap = read_service.get_graph_snapshot(limit=limit)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to query knowledge graph snapshot.",
        ) from exc

    nodes = snap.get("nodes", [])
    edges = snap.get("edges", [])
    return GraphSnapshotResponse(
        limit=limit,
        node_count=len(nodes),
        edge_count=len(edges),
        bounded=True,
        nodes=nodes,
        edges=edges,
    )


@router.get("/graph/summary", response_model=GraphSummaryResponse)
def get_graph_summary(
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> GraphSummaryResponse:
    """Return exact database-wide node, label, and relationship counts."""
    try:
        summary = read_service.get_graph_summary()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to compute knowledge graph summary.",
        ) from exc
    return GraphSummaryResponse(**summary)


@router.get("/graph/search", response_model=GraphSearchResponse)
def search_graph(
    q: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(default=25, ge=1, le=50),
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> GraphSearchResponse:
    """Search knowledge graph nodes across the full persisted database."""
    cleaned = q.strip()
    if not cleaned:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="q must contain non-whitespace characters.",
        )
    try:
        rows = read_service.search_graph_entities(cleaned, limit=limit)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to search knowledge graph.",
        ) from exc
    results = [GraphSearchResultDTO(**row) for row in rows]
    return GraphSearchResponse(
        query=cleaned,
        count=len(results),
        bounded_limit=limit,
        results=results,
    )


@router.get("/graph/entity/{entity_id}", response_model=GraphEntityDetailResponse)
def get_graph_entity(
    entity_id: str = ApiPath(..., min_length=2, max_length=128),
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> GraphEntityDetailResponse:
    """Return detailed properties, directed relationships, and evidence for a graph node."""
    try:
        detail = read_service.get_graph_entity_details(entity_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to retrieve graph entity details.",
        ) from exc

    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Graph entity {entity_id!r} not found.",
        )
    return GraphEntityDetailResponse(**detail)


@router.get("/graph/entity/{entity_id}/neighbors", response_model=GraphSnapshotResponse)
def get_graph_entity_neighbors(
    entity_id: str = ApiPath(..., min_length=2, max_length=128),
    hops: int = Query(default=1, ge=1, le=2),
    limit: int = Query(default=100, ge=1, le=250),
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> GraphSnapshotResponse:
    """Return a bounded 1..2-hop subgraph neighborhood around a node."""
    try:
        snap = read_service.get_entity_neighbors(entity_id, hops=hops, limit=limit)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to query node neighborhood.",
        ) from exc

    nodes = snap.get("nodes", [])
    edges = snap.get("edges", [])
    return GraphSnapshotResponse(
        limit=limit,
        node_count=len(nodes),
        edge_count=len(edges),
        bounded=True,
        nodes=nodes,
        edges=edges,
    )
