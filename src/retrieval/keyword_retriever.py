"""
Keyword Retriever for Project Oracle (Stage 8).
"""

from __future__ import annotations

import logging
import math
from typing import Any

from src.knowledge_graph.connection import Neo4jConnection
from src.models.retrieval import QueryAnalysis

from ._thread_state import ThreadLocalField

logger = logging.getLogger(__name__)


class KeywordRetriever:
    """Retrieves chunks using Neo4j's native full-text index ``chunk_text_index``."""

    last_error = ThreadLocalField(None)
    last_filtered_out_count = ThreadLocalField(0)
    last_invalid_score_count = ThreadLocalField(0)

    def __init__(
        self,
        connection: Neo4jConnection,
        *,
        min_score: float = 0.0,
    ) -> None:
        self._connection = connection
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
        """Query the full-text index using extracted keywords with pre-fusion filtering."""
        self.last_error = None
        self.last_filtered_out_count = 0
        self.last_invalid_score_count = 0

        if not query.keywords:
            search_term = query.normalized_query
        else:
            search_term = " OR ".join(query.keywords)

        if not search_term.strip():
            return []

        threshold = self.min_score if min_score is None else float(min_score)

        cypher = """
        CALL db.index.fulltext.queryNodes('chunk_text_index', $search_term)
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
        LIMIT $top_k
        """

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    lambda tx: list(tx.run(cypher, search_term=search_term, top_k=top_k))
                )
        except Exception as exc:
            self.last_error = f"database_error: {exc}"
            logger.error("Keyword retrieval query failed: %s", exc)
            return []

        results: list[dict[str, Any]] = []
        filtered_out = 0
        invalid_count = 0
        for r in records:
            raw_val = r.get("score")
            if isinstance(raw_val, bool) or not isinstance(raw_val, (int, float)):
                filtered_out += 1
                invalid_count += 1
                logger.warning("Ignoring non-numeric keyword score %r.", raw_val)
                continue
            raw_score = float(raw_val)
            if not math.isfinite(raw_score) or raw_score < 0.0:
                filtered_out += 1
                invalid_count += 1
                logger.warning("Ignoring invalid keyword score %r.", raw_score)
                continue
            if raw_score < threshold:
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
                    "raw_score": raw_score,
                }
            )

        self.last_filtered_out_count = filtered_out
        self.last_invalid_score_count = invalid_count
        logger.debug(
            "Keyword retrieval returned %d results (filtered %d below threshold=%.3f)",
            len(results),
            filtered_out,
            threshold,
        )
        return results
