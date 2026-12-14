"""
Vector Retriever for Project Oracle (Stage 8).

Queries Neo4j's cosine vector index ``chunk_embedding``. Note that Neo4j 5
returns cosine similarity mapped to ``[0.0, 1.0]`` as ``(1 + cosine) / 2``,
so ``0.50`` corresponds to orthogonal vectors (``cosine = 0.0``).
"""

from __future__ import annotations

import logging
import math
from typing import Any

from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import Neo4jConnection
from src.models.retrieval import QueryAnalysis

from ._thread_state import ThreadLocalField

logger = logging.getLogger(__name__)
_VECTOR_EPSILON = 1e-6


class VectorRetriever:
    """Retrieves chunks using Neo4j's native vector index with relevance filtering."""

    last_error = ThreadLocalField(None)
    last_filtered_out_count = ThreadLocalField(0)
    last_invalid_score_count = ThreadLocalField(0)

    def __init__(
        self,
        connection: Neo4jConnection,
        embedder: EmbeddingModel,
        *,
        min_score: float = 0.0,
    ) -> None:
        self._connection = connection
        self._embedder = embedder
        self.min_score = float(min_score)
        self.last_error = None
        self.last_filtered_out_count = 0
        self.last_invalid_score_count = 0

    def retrieve(
        self,
        query: QueryAnalysis,
        top_k: int = 10,
        *,
        min_score: float | None = None,
    ) -> list[dict[str, Any]]:
        """
        Query the vector index and filter candidates below ``min_score`` BEFORE fusion.
        """
        self.last_error = None
        self.last_filtered_out_count = 0
        self.last_invalid_score_count = 0

        if not query.original_query or not query.original_query.strip():
            return []

        threshold = self.min_score if min_score is None else float(min_score)

        try:
            query_vector = self._embedder.embed_text(query.original_query)
        except Exception as exc:
            self.last_error = f"embedding_error: {exc}"
            logger.error("Failed to embed query for vector retrieval: %s", exc)
            return []

        cypher = """
        CALL db.index.vector.queryNodes('chunk_embedding', $top_k, $query_vector)
        YIELD node, score
        OPTIONAL MATCH (d:Document {id: node.document_id})
        RETURN
            node.id AS chunk_id,
            node.text AS text,
            node.page AS page_number,
            node.document_id AS document_id,
            node.source_path AS source_path,
            d.title AS source_title,
            d.document_type AS source_origin,
            score
        """

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    lambda tx: list(tx.run(cypher, top_k=top_k, query_vector=query_vector))
                )
        except Exception as exc:
            self.last_error = f"database_error: {exc}"
            logger.error("Vector retrieval query failed: %s", exc)
            return []

        results: list[dict[str, Any]] = []
        filtered_out = 0
        invalid_count = 0
        for r in records:
            raw_val = r.get("score")
            if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float)):
                filtered_out += 1
                invalid_count += 1
                logger.warning("Ignoring non-numeric vector score %r.", raw_val)
                continue
            raw_score = float(raw_val)
            if (
                not math.isfinite(raw_score)
                or raw_score < -_VECTOR_EPSILON
                or raw_score > 1.0 + _VECTOR_EPSILON
            ):
                filtered_out += 1
                invalid_count += 1
                logger.warning("Ignoring invalid or out-of-domain vector score %r.", raw_score)
                continue
            clamped_score = min(1.0, max(0.0, raw_score))
            if clamped_score < threshold:
                filtered_out += 1
                continue
            results.append(
                {
                    "chunk_id": r["chunk_id"],
                    "text": r["text"],
                    "page_number": r["page_number"],
                    "document_id": r["document_id"],
                    "source_path": r["source_path"],
                    "source_title": r.get("source_title"),
                    "source_origin": r.get("source_origin"),
                    "raw_score": clamped_score,
                }
            )

        self.last_filtered_out_count = filtered_out
        self.last_invalid_score_count = invalid_count
        logger.debug(
            "Vector retrieval returned %d results (filtered %d below threshold=%.3f)",
            len(results),
            filtered_out,
            threshold,
        )
        return results
