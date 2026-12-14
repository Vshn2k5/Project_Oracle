"""Document listing routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path as ApiPath, status

from src.api.dependencies import get_graph_read_service
from src.api.schemas import (
    DocumentChunksResponse,
    DocumentDetailResponse,
    DocumentItem,
    DocumentListResponse,
)
from src.ingestion.controlled import GraphReadService

router = APIRouter(tags=["documents"])


@router.get("/documents", response_model=DocumentListResponse)
def list_documents(
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> DocumentListResponse:
    """List persisted documents with chunk counts."""
    try:
        rows = read_service.list_documents()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to list documents from knowledge graph.",
        ) from exc

    items = [DocumentItem(**row) for row in rows]
    return DocumentListResponse(count=len(items), documents=items)


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
def get_document_detail(
    document_id: str = ApiPath(..., min_length=2, max_length=128),
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> DocumentDetailResponse:
    """Return persisted document metadata and indexed knowledge coverage counts."""
    try:
        detail = read_service.get_document_detail(document_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to retrieve document details from knowledge graph.",
        ) from exc

    if detail is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id!r} not found.",
        )
    return DocumentDetailResponse(**detail)


@router.get("/documents/{document_id}/chunks", response_model=DocumentChunksResponse)
def get_document_chunks(
    document_id: str = ApiPath(..., min_length=2, max_length=128),
    read_service: GraphReadService = Depends(get_graph_read_service),
) -> DocumentChunksResponse:
    """Return persisted chunks and linked entities/claims/evidence for one document."""
    try:
        payload = read_service.get_document_chunks(document_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to retrieve document chunks from knowledge graph.",
        ) from exc

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id!r} not found.",
        )
    return DocumentChunksResponse(**payload)
