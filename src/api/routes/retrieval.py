"""Evidence-aware hybrid retrieval routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends

from src.api.dependencies import get_retrieval_pipeline
from src.api.schemas import RetrievedChunkDTO, SearchRequest, SearchResponse
from src.retrieval.pipeline import RetrievalPipeline

router = APIRouter(tags=["retrieval"])


@router.post("/retrieval/search", response_model=SearchResponse)
def search_knowledge_graph(
    payload: SearchRequest,
    pipeline: RetrievalPipeline = Depends(get_retrieval_pipeline),
) -> SearchResponse:
    """Execute threshold-filtered hybrid GraphRAG retrieval without live LLM inference."""
    request_id = f"req-{uuid.uuid4().hex[:12]}"
    if payload.refresh_entity_catalog:
        pipeline.invalidate_entity_cache()

    ctx = pipeline.retrieve(
        payload.query,
        top_k=payload.top_k,
        vector_threshold=payload.vector_threshold,
        keyword_threshold=payload.keyword_threshold,
    )

    chunks_dto = [
        RetrievedChunkDTO(
            chunk_id=c.chunk_id,
            text=c.text,
            page_number=c.page_number,
            document_id=c.document_id,
            source_path=c.source_path,
            source_title=c.source_title,
            source_origin=c.source_origin,
            review_status=c.review_status,
            entity_ids=list(c.entity_ids),
            vector_score_raw=c.vector_score_raw,
            keyword_score_raw=c.keyword_score_raw,
            graph_score_raw=c.graph_score_raw,
            vector_score_normalized=c.vector_score_normalized,
            keyword_score_normalized=c.keyword_score_normalized,
            graph_score_normalized=c.graph_score_normalized,
            final_score=c.final_score,
            retrieval_sources=list(c.retrieval_sources),
        )
        for c in ctx.chunks
    ]

    return SearchResponse(
        request_id=request_id,
        query=ctx.query,
        retrieval_status=ctx.retrieval_status,
        score_calibration=ctx.score_calibration,
        scoring_metadata=dict(ctx.scoring_metadata),
        evidence_coverage=dict(ctx.evidence_coverage),
        chunks=chunks_dto,
        matched_entities=list(ctx.matched_entities),
        ambiguous_entities=list(ctx.ambiguous_entities),
        entities=list(ctx.entities),
        relationships=list(ctx.relationships),
        claims=list(ctx.claims),
        evidence=list(ctx.evidence),
        sources=list(ctx.sources),
        component_latencies_ms=dict(ctx.component_latencies_ms),
        component_statuses=dict(ctx.component_statuses),
        warnings=list(ctx.warnings),
        limitations=list(ctx.limitations),
        context_metadata=dict(ctx.context_metadata),
    )
