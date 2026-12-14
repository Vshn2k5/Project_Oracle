"""
Retrieval models for Project Oracle.

These models define the contracts that the hybrid retrieval system
produces for downstream consumers (agents, verification engine, FastAPI).
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class QueryAnalysis:
    """Structured representation of a parsed user query."""

    original_query: str
    normalized_query: str
    query_type: str
    entities: tuple[str, ...]
    keywords: tuple[str, ...]
    retrieval_intent: str
    resolved_entities: tuple[dict[str, Any], ...] = ()
    ambiguous_entities: tuple[dict[str, Any], ...] = ()


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """
    A single chunk returned by the retrieval system with provenance and ranking signals.

    Provenance contract: ``page_number >= 1`` denotes a 1-based physical document page;
    ``page_number == 0`` is strictly a legacy unknown-page output sentinel produced when
    all retained source candidates omitted page metadata (never an actual page 0).
    """

    chunk_id: str
    text: str
    page_number: int
    document_id: str
    source_path: str

    # Raw scores
    vector_score_raw: float
    keyword_score_raw: float
    graph_score_raw: float

    # Normalized scores
    vector_score_normalized: float
    keyword_score_normalized: float
    graph_score_normalized: float

    # Final heuristic fused score (NOT a calibrated probability)
    final_score: float

    # Explanation & provenance
    retrieval_sources: tuple[str, ...]
    source_title: str | None = None
    review_status: str | None = None
    source_origin: str | None = None
    entity_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class RetrievedContext:
    """The complete evidence-aware context package delivered to an agent or API."""

    query: str
    chunks: tuple[RetrievedChunk, ...]
    entities: tuple[dict[str, Any], ...]
    relationships: tuple[dict[str, Any], ...]
    claims: tuple[dict[str, Any], ...]
    evidence: tuple[dict[str, Any], ...]
    sources: tuple[dict[str, Any], ...]
    retrieval_status: str
    matched_entities: tuple[dict[str, Any], ...] = ()
    ambiguous_entities: tuple[dict[str, Any], ...] = ()
    score_calibration: str = "uncalibrated_heuristic_fusion"
    scoring_metadata: dict[str, Any] = field(default_factory=dict)
    evidence_coverage: dict[str, Any] = field(default_factory=dict)
    component_latencies_ms: dict[str, float] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()
    component_statuses: dict[str, str] = field(default_factory=dict)
    context_metadata: dict[str, Any] = field(default_factory=dict)
