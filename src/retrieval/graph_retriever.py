"""
Query-Aware Bounded Graph Retriever for Project Oracle (Stage 8).

Replaces flat 1.0 tie-scoring with specificity- and entity-coverage-weighted
ranking over bounded 1..2-hop traversals while capping candidate node/edge volume.
"""

from __future__ import annotations

import logging
import math
from typing import Any

from src.extraction.ontology import ENTITY_TYPES
from src.knowledge_graph.connection import Neo4jConnection
from src.models.retrieval import QueryAnalysis

from ._thread_state import ThreadLocalField

logger = logging.getLogger(__name__)

_DOMAIN_LABELS_PREDICATE = " OR ".join(f"e:{lbl}" for lbl in ENTITY_TYPES)


class GraphRetriever:
    """Retrieves and scores chunks using bounded graph traversal from query entities."""

    last_error = ThreadLocalField(None)
    last_invalid_score_count = ThreadLocalField(0)

    def __init__(
        self,
        connection: Neo4jConnection,
        *,
        max_hops: int = 1,
        max_nodes: int = 50,
    ) -> None:
        if max_hops not in (1, 2):
            raise ValueError(f"max_hops must be 1 or 2, got {max_hops}.")
        if max_nodes <= 0:
            raise ValueError(f"max_nodes must be positive, got {max_nodes}.")
        self._connection = connection
        self._max_hops = max_hops
        self._max_nodes = max_nodes
        self.last_error = None
        self.last_invalid_score_count = 0

    def retrieve(
        self,
        query: QueryAnalysis,
        top_k: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Traverse direct ``MENTIONS`` and bounded 1-hop/2-hop domain relationships
        from query entities, scoring chunks by matched distinct entity specificity
        and query coverage rather than assigning an identical score to all hits.
        """
        self.last_error = None
        self.last_invalid_score_count = 0
        if not query.entities:
            logger.debug("No entities resolved in query. Skipping graph retrieval.")
            return []

        entity_names = list(dict.fromkeys(query.entities))

        # Depth-1 vs Depth-2 bounded traversal returning per-chunk match provenance
        hop_clause = (
            "OPTIONAL MATCH (e)-[r*1..2]-(e2)"
            if self._max_hops == 2
            else "OPTIONAL MATCH (e)-[r]-(e2)"
        )
        hop_where = (
            "WHERE ALL(rel IN r WHERE NOT type(rel) IN ['MENTIONS', 'ABOUT', 'SUPPORTED_BY', 'DERIVED_FROM', 'CONTAINS'])"
            if self._max_hops == 2
            else "WHERE NOT type(r) IN ['MENTIONS', 'ABOUT', 'SUPPORTED_BY', 'DERIVED_FROM', 'CONTAINS']"
        )

        cypher = f"""
        UNWIND $entity_names AS entity_name
        MATCH (e)
        WHERE ({_DOMAIN_LABELS_PREDICATE})
          AND toLower(COALESCE(e.name, e.title, e.id)) = toLower(entity_name)
        WITH collect(DISTINCT e)[0..$max_nodes] AS seed_entities

        // Compute inverse-document-frequency style specificity per seed entity
        UNWIND seed_entities AS e
        OPTIONAL MATCH (c_all:Chunk)-[:MENTIONS]->(e)
        WITH e, count(DISTINCT c_all) AS entity_chunk_freq

        // 1. Direct chunk mentions
        OPTIONAL MATCH (chunk1:Chunk)-[:MENTIONS]->(e)
        WITH e, entity_chunk_freq, collect(DISTINCT chunk1)[0..$max_nodes] AS direct_chunks

        // 2. Bounded related domain entities (1 or 2 hops)
        {hop_clause}
        {hop_where}
        OPTIONAL MATCH (chunk2:Chunk)-[:MENTIONS]->(e2)
        WITH
            e,
            entity_chunk_freq,
            direct_chunks,
            [c IN collect(DISTINCT chunk2)[0..$max_nodes] WHERE c IS NOT NULL AND NOT c IN direct_chunks] AS related_chunks

        WITH
            [c IN direct_chunks WHERE c IS NOT NULL | {{chunk: c, eid: e.id, ename: e.name, freq: entity_chunk_freq, weight: 1.0}}] +
            [c IN related_chunks WHERE c IS NOT NULL | {{chunk: c, eid: e.id, ename: e.name, freq: entity_chunk_freq, weight: 0.55}}] AS hits
        UNWIND hits AS h
        WITH h.chunk AS chunk,
             collect(DISTINCT h.eid) AS matched_entity_ids,
             collect(DISTINCT h.ename) AS matched_entity_names,
             sum(h.weight * (1.0 / (1.0 + toFloat(h.freq)))) AS specificity_score
        OPTIONAL MATCH (d:Document {{id: chunk.document_id}})
        WITH
            chunk,
            matched_entity_ids,
            matched_entity_names,
            specificity_score,
            size(matched_entity_ids) AS distinct_entity_hits,
            d
        RETURN
            chunk.id AS chunk_id,
            chunk.text AS text,
            chunk.page AS page_number,
            chunk.document_id AS document_id,
            chunk.source_path AS source_path,
            d.title AS source_title,
            d.document_type AS source_origin,
            matched_entity_ids,
            matched_entity_names,
            distinct_entity_hits,
            specificity_score
        ORDER BY distinct_entity_hits DESC, specificity_score DESC, chunk.id ASC
        LIMIT $top_k
        """

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    lambda tx: list(
                        tx.run(
                            cypher,
                            entity_names=entity_names,
                            max_nodes=self._max_nodes,
                            top_k=top_k,
                        )
                    )
                )
        except Exception as exc:
            self.last_error = f"database_error: {exc}"
            logger.error("Graph retrieval query failed: %s", exc)
            return []

        results: list[dict[str, Any]] = []
        invalid_count = 0
        total_query_entities = max(1, len(entity_names))
        for r in records:
            hits_raw = r.get("distinct_entity_hits")
            spec_raw = r.get("specificity_score")
            hits_val = 0.0 if hits_raw is None else hits_raw
            spec_val = 0.0 if spec_raw is None else spec_raw
            if (
                isinstance(hits_val, bool)
                or not isinstance(hits_val, (int, float))
                or isinstance(spec_val, bool)
                or not isinstance(spec_val, (int, float))
            ):
                invalid_count += 1
                logger.warning(
                    "Ignoring non-numeric graph score components (hits=%r, specificity=%r).",
                    hits_raw,
                    spec_raw,
                )
                continue
            hits_f = float(hits_val)
            spec_f = float(spec_val)
            if (
                not math.isfinite(hits_f)
                or not math.isfinite(spec_f)
                or hits_f < 0.0
                or spec_f < 0.0
            ):
                invalid_count += 1
                logger.warning(
                    "Ignoring invalid graph score components (hits=%r, specificity=%r).",
                    hits_raw,
                    spec_raw,
                )
                continue
            coverage = hits_f / total_query_entities
            raw_score = round(coverage + spec_f, 6)
            if not math.isfinite(raw_score) or raw_score < 0.0:
                invalid_count += 1
                logger.warning("Ignoring non-finite computed graph score %r.", raw_score)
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
                    "entity_ids": tuple(r.get("matched_entity_ids") or ()),
                    "matched_entity_names": tuple(r.get("matched_entity_names") or ()),
                    "raw_score": raw_score,
                }
            )

        self.last_invalid_score_count = invalid_count
        logger.debug("Graph retrieval returned %d results", len(results))
        return results
