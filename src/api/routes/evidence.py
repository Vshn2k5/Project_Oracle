"""Evidence provenance lookup routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path as ApiPath, status

from src.api.dependencies import get_graph_read_service
from src.api.schemas import EvidenceDetailResponse
from src.ingestion.controlled import GraphReadService

router = APIRouter(tags=["evidence"])


@router.get("/evidence/{evidence_id}", response_model=EvidenceDetailResponse)
def get_evidence(
    evidence_id: str = ApiPath(..., min_length=3, max_length=128),
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> EvidenceDetailResponse:
    """Retrieve supporting Evidence together with its linked Claim, Chunk, and Document provenance."""
    try:
        record = read_service.get_evidence_by_id(evidence_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to retrieve evidence from knowledge graph.",
        ) from exc

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence record {evidence_id!r} not found.",
        )
    return EvidenceDetailResponse(**record)
