"""
Typed Pydantic v2 request/response contracts for Project Oracle API (Stage 8).
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class HealthResponse(BaseModel):
    status: str
    service: str = "project-oracle-api"
    version: str = "0.8.0"


class ReadyResponse(BaseModel):
    ready: bool
    database_connected: bool
    database: str
    uri_scheme: str
    vector_index_present: bool | None = None
    vector_index_state: str | None = None
    fulltext_index_present: bool | None = None
    embedding_ready: bool
    entity_catalog_size: int
    latency_ms: float
    failure_category: str | None = None
    lifecycle_state: str | None = None
    entity_catalog_stale: bool | None = None
    message: str


class ComponentStatusItem(BaseModel):
    status: str
    details: str
    required_for_retrieval: bool = True


class SystemStatusResponse(BaseModel):
    api_status: str
    database: ReadyResponse
    components: dict[str, ComponentStatusItem]
    future_endpoints_not_implemented: list[str]


class DocumentItem(BaseModel):
    id: str
    title: str | None = None
    source: str | None = None
    document_type: str | None = None
    publication_date: str | None = None
    chunk_count: int = 0
    original_document_id: str | None = None
    original_document_hash: str | None = None
    edition_or_version: str | None = None
    jurisdiction: str | None = None


class DocumentListResponse(BaseModel):
    count: int
    documents: list[DocumentItem]


class DocumentDetailResponse(DocumentItem):
    entities_count: int = 0
    claims_count: int = 0
    evidence_count: int = 0
    relationships_count: int = 0
    coverage_preview: dict[str, Any] | None = None


class DocumentChunksResponse(BaseModel):
    document: dict[str, Any]
    chunk_count: int
    chunks: list[dict[str, Any]]
    coverage_preview: dict[str, Any] | None = None
    limitations: list[str] = Field(default_factory=list)


class GraphSnapshotResponse(BaseModel):
    limit: int
    node_count: int
    edge_count: int
    bounded: bool = True
    nodes: list[dict[str, Any]]
    edges: list[dict[str, Any]]


class GraphSummaryResponse(BaseModel):
    entities: int
    relationships: int
    total_nodes: int
    total_relationships: int
    documents: int
    chunks: int
    claims: int
    evidence: int
    entity_types: int
    relationship_types: int
    domain_entity_labels: list[str] = Field(default_factory=list)
    relationship_type_names: list[str] = Field(default_factory=list)
    bounded: bool = False


class GraphSearchResultDTO(BaseModel):
    id: str
    label: str
    type: str
    labels: list[str] = Field(default_factory=list)
    score: float


class GraphSearchResponse(BaseModel):
    query: str
    count: int
    bounded_limit: int
    results: list[GraphSearchResultDTO]


class GraphEntityDetailResponse(BaseModel):
    id: str
    name: str
    type: str
    labels: list[str] = Field(default_factory=list)
    description: str | None = None
    properties: dict[str, Any] = Field(default_factory=dict)
    relationships: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    source_documents: list[dict[str, Any]] = Field(default_factory=list)


class DashboardSummaryResponse(BaseModel):
    documents_count: int
    chunks_count: int
    domain_entities_count: int
    claims_count: int
    evidence_count: int
    domain_relationships_count: int
    total_nodes_count: int
    total_relationships_count: int
    entity_types_count: int
    relationship_types_count: int
    latest_document: DocumentItem | None = None
    coverage_preview: dict[str, Any] | None = None
    analyses_available: bool = False
    recent_analyses_count: int | None = None
    flood_risk_map_available: bool = False
    limitations: list[str] = Field(default_factory=list)


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)
    vector_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    keyword_threshold: float | None = Field(default=None, ge=0.0, le=20.0)
    refresh_entity_catalog: bool = Field(default=False)

    @field_validator("query")
    @classmethod
    def _reject_blank_query(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("query must contain non-whitespace characters.")
        return stripped


class RetrievedChunkDTO(BaseModel):
    chunk_id: str
    text: str
    page_number: int = Field(
        ...,
        description="1-based page number (>= 1 when known); 0 is an unknown-page output sentinel when missing on input.",
    )
    document_id: str
    source_path: str
    source_title: str | None = None
    source_origin: str | None = None
    review_status: str | None = None
    entity_ids: list[str] = Field(default_factory=list)
    vector_score_raw: float = Field(..., allow_inf_nan=False)
    keyword_score_raw: float = Field(..., allow_inf_nan=False)
    graph_score_raw: float = Field(..., allow_inf_nan=False)
    vector_score_normalized: float = Field(..., allow_inf_nan=False)
    keyword_score_normalized: float = Field(..., allow_inf_nan=False)
    graph_score_normalized: float = Field(..., allow_inf_nan=False)
    final_score: float = Field(..., allow_inf_nan=False)
    retrieval_sources: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    request_id: str
    query: str
    retrieval_status: str
    score_calibration: str
    scoring_metadata: dict[str, Any] = Field(default_factory=dict)
    evidence_coverage: dict[str, Any] = Field(default_factory=dict)
    chunks: list[RetrievedChunkDTO]
    matched_entities: list[dict[str, Any]]
    ambiguous_entities: list[dict[str, Any]]
    entities: list[dict[str, Any]]
    relationships: list[dict[str, Any]]
    claims: list[dict[str, Any]]
    evidence: list[dict[str, Any]]
    sources: list[dict[str, Any]]
    component_latencies_ms: dict[str, float]
    component_statuses: dict[str, str]
    warnings: list[str]
    limitations: list[str]
    context_metadata: dict[str, Any] = Field(default_factory=dict)


class EvidenceDetailResponse(BaseModel):
    evidence_id: str
    evidence_quote: str | None = None
    evidence_span: list[int] | None = None
    supports: bool | None = None
    claim_id: str | None = None
    claim_statement: str | None = None
    claim_confidence: float | None = None
    subject_entity_id: str | None = None
    subject_entity_name: str | None = None
    subject_entity_labels: list[str] = Field(default_factory=list)
    chunk_id: str | None = None
    chunk_preview: str | None = None
    page_number: int | None = None
    source_path: str | None = None
    document_id: str | None = None
    source_title: str | None = None
    source_origin: str | None = None
    original_document_id: str | None = None
    original_document_hash: str | None = None
    original_pdf_pages: str | None = None
    evidence_nature: str | None = None
    edition_or_version: str | None = None
    jurisdiction: str | None = None
