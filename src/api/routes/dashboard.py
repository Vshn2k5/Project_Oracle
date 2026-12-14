"""Read-only dashboard summary routes derived from actual AuraDB counts."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from src.api.dependencies import get_graph_read_service
from src.api.schemas import DashboardSummaryResponse, DocumentItem
from src.ingestion.controlled import GraphReadService

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> DashboardSummaryResponse:
    """Return full-database counts and explicit capability limitations for the dashboard."""
    try:
        summary = read_service.get_dashboard_summary()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to compute dashboard summary from knowledge graph.",
        ) from exc

    latest = summary.get("latest_document")
    latest_item = DocumentItem(**latest) if isinstance(latest, dict) else None
    return DashboardSummaryResponse(
        documents_count=summary["documents_count"],
        chunks_count=summary["chunks_count"],
        domain_entities_count=summary["domain_entities_count"],
        claims_count=summary["claims_count"],
        evidence_count=summary["evidence_count"],
        domain_relationships_count=summary["domain_relationships_count"],
        total_nodes_count=summary["total_nodes_count"],
        total_relationships_count=summary["total_relationships_count"],
        entity_types_count=summary["entity_types_count"],
        relationship_types_count=summary["relationship_types_count"],
        latest_document=latest_item,
        coverage_preview=summary.get("coverage_preview"),
        analyses_available=bool(summary.get("analyses_available", False)),
        recent_analyses_count=summary.get("recent_analyses_count"),
        flood_risk_map_available=bool(summary.get("flood_risk_map_available", False)),
        limitations=list(summary.get("limitations") or []),
    )
