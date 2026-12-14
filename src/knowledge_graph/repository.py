"""
Knowledge-graph repository for Project Oracle.

Provides controlled write, read, batch, and query operations against the
Neo4j knowledge graph.  All Cypher is parameterized.  The repository
receives its connection explicitly — it does not access global state.
"""

import json
import logging
from dataclasses import dataclass
from typing import Any, Final

from neo4j import Transaction
from neo4j.exceptions import Neo4jError

from src.config.settings import Settings
from src.extraction.ontology import (
    ALL_NODE_LABELS,
    ALL_RELATIONSHIP_TYPES,
    LEGACY_RELATIONSHIP_TYPES,
    RELATIONSHIP_DEFINITIONS,
    RELATIONSHIP_TYPES,
    check_relationship_ontology_compatibility,
    resolve_relationship_type,
)
from src.knowledge_graph.connection import (
    Neo4jConnection,
    create_neo4j_connection,
)
from src.models.knowledge_graph import SUPPORTED_BY_POLARITY_VALUES

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class NodeWriteResult:
    """Result returned after creating or updating a graph node."""

    node_id: str
    label: str


@dataclass(frozen=True, slots=True)
class RelationshipWriteResult:
    """Result returned after creating or confirming a graph relationship."""

    relationship_type: str


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class KnowledgeGraphRepositoryError(RuntimeError):
    """Raised when a knowledge-graph repository operation fails."""


class DatabaseWriteError(KnowledgeGraphRepositoryError):
    """Raised when a write operation fails."""


class DatabaseReadError(KnowledgeGraphRepositoryError):
    """Raised when a read operation fails."""


# ---------------------------------------------------------------------------
# Cypher statements — Node MERGE (write)
# ---------------------------------------------------------------------------

MERGE_DOCUMENT: Final[str] = """
MERGE (n:Document {id: $id})
SET
    n.title = $title,
    n.source = $source,
    n.document_type = $document_type,
    n.publication_date = $publication_date
WITH n
FOREACH (_ IN CASE WHEN $content_sha256 IS NOT NULL THEN [1] ELSE [] END |
    SET n.content_sha256 = $content_sha256
)
FOREACH (_ IN CASE WHEN $original_document_id IS NOT NULL THEN [1] ELSE [] END |
    SET n.original_document_id = $original_document_id
)
FOREACH (_ IN CASE WHEN $original_document_hash IS NOT NULL THEN [1] ELSE [] END |
    SET n.original_document_hash = $original_document_hash
)
FOREACH (_ IN CASE WHEN $edition_or_version IS NOT NULL THEN [1] ELSE [] END |
    SET n.edition_or_version = $edition_or_version
)
FOREACH (_ IN CASE WHEN $jurisdiction IS NOT NULL THEN [1] ELSE [] END |
    SET n.jurisdiction = $jurisdiction
)
RETURN n.id AS node_id
"""


MERGE_CHUNK: Final[str] = """
MERGE (n:Chunk {id: $id})
SET
    n.text = $text,
    n.page = $page,
    n.chunk_index = $chunk_index,
    n.source_path = $source_path,
    n.document_id = $document_id
RETURN n.id AS node_id
"""


MERGE_ZONE: Final[str] = """
MERGE (n:Zone {id: $id})
SET
    n.name = $name,
    n.entity_type = $entity_type,
    n.description = $description,
    n.source_chunk_id = COALESCE($source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
"""


MERGE_RISK: Final[str] = """
MERGE (n:Risk {id: $id})
SET
    n.name = $name,
    n.type = $risk_type,
    n.entity_type = $entity_type,
    n.severity = COALESCE($severity, n.severity, ''),
    n.description = $description,
    n.source_chunk_id = COALESCE($source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
"""


MERGE_INFRASTRUCTURE: Final[str] = """
MERGE (n:Infrastructure {id: $id})
SET
    n.name = $name,
    n.type = $infrastructure_type,
    n.entity_type = $entity_type,
    n.description = $description,
    n.source_chunk_id = COALESCE($source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
"""


MERGE_MITIGATION: Final[str] = """
MERGE (n:Mitigation {id: $id})
SET
    n.name = $name,
    n.type = $mitigation_type,
    n.entity_type = $entity_type,
    n.description = $description,
    n.source_chunk_id = COALESCE($source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
"""


MERGE_BUDGET: Final[str] = """
MERGE (n:Budget {id: $id})
SET
    n.name = $name,
    n.entity_type = $entity_type,
    n.amount = COALESCE($amount, n.amount),
    n.currency = COALESCE($currency, n.currency),
    n.fiscal_year = COALESCE($fiscal_year, n.fiscal_year),
    n.description = $description,
    n.source_chunk_id = COALESCE($source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
"""


MERGE_POLICY: Final[str] = """
MERGE (n:Policy {id: $id})
SET
    n.name = $name,
    n.title = $title,
    n.policy_type = $policy_type,
    n.entity_type = $entity_type,
    n.description = $description,
    n.source_chunk_id = COALESCE($source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
"""


MERGE_CLAIM: Final[str] = """
MERGE (n:Claim {id: $id})
SET
    n.statement = $statement,
    n.subject_entity_id = $subject_entity_id,
    n.source_chunk_id = COALESCE(n.source_chunk_id, $source_chunk_id),
    n.confidence = $confidence
WITH n
FOREACH (_ IN CASE WHEN $source_chunk_id IS NOT NULL AND NOT $source_chunk_id IN COALESCE(n.source_chunk_ids, CASE WHEN n.source_chunk_id IS NOT NULL THEN [n.source_chunk_id] ELSE [] END) THEN [1] ELSE [] END |
    SET n.source_chunk_ids = COALESCE(n.source_chunk_ids, CASE WHEN n.source_chunk_id IS NOT NULL THEN [n.source_chunk_id] ELSE [] END) + [$source_chunk_id]
)
RETURN n.id AS node_id
"""


MERGE_EVIDENCE: Final[str] = """
MERGE (n:Evidence {id: $id})
SET
    n.claim_id = $claim_id,
    n.chunk_id = $chunk_id,
    n.text = $text,
    n.supports = $supports
RETURN n.id AS node_id
"""


MERGE_PROJECT: Final[str] = """
MERGE (n:Project {id: $id})
SET
    n.name = $name,
    n.entity_type = $entity_type,
    n.description = $description,
    n.status = COALESCE($status, n.status, 'planned'),
    n.source_chunk_id = COALESCE($source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
"""


# ---------------------------------------------------------------------------
# Cypher statements — Relationship MERGE (write)
# ---------------------------------------------------------------------------

LINK_DOCUMENT_CHUNK: Final[str] = """
MATCH (document:Document {id: $source_id})
MATCH (chunk:Chunk {id: $target_id})
MERGE (document)-[relationship:CONTAINS]->(chunk)
RETURN type(relationship) AS relationship_type
"""

LINK_CHUNK_ZONE: Final[str] = """
MATCH (chunk:Chunk {id: $source_id})
MATCH (zone:Zone {id: $target_id})
MERGE (chunk)-[relationship:MENTIONS]->(zone)
RETURN type(relationship) AS relationship_type
"""

LINK_CHUNK_RISK: Final[str] = """
MATCH (chunk:Chunk {id: $source_id})
MATCH (risk:Risk {id: $target_id})
MERGE (chunk)-[relationship:MENTIONS]->(risk)
RETURN type(relationship) AS relationship_type
"""

LINK_CHUNK_INFRASTRUCTURE: Final[str] = """
MATCH (chunk:Chunk {id: $source_id})
MATCH (infrastructure:Infrastructure {id: $target_id})
MERGE (chunk)-[relationship:MENTIONS]->(infrastructure)
RETURN type(relationship) AS relationship_type
"""

LINK_CHUNK_MITIGATION: Final[str] = """
MATCH (chunk:Chunk {id: $source_id})
MATCH (mitigation:Mitigation {id: $target_id})
MERGE (chunk)-[relationship:MENTIONS]->(mitigation)
RETURN type(relationship) AS relationship_type
"""

LINK_ZONE_RISK: Final[str] = """
MATCH (zone:Zone {id: $source_id})
MATCH (risk:Risk {id: $target_id})
MERGE (zone)-[relationship:HAS_RISK]->(risk)
RETURN type(relationship) AS relationship_type
"""

LINK_RISK_INFRASTRUCTURE: Final[str] = """
MATCH (risk:Risk {id: $source_id})
MATCH (infrastructure:Infrastructure {id: $target_id})
MERGE (risk)-[relationship:AFFECTS]->(infrastructure)
RETURN type(relationship) AS relationship_type
"""

LINK_INFRASTRUCTURE_MITIGATION: Final[str] = """
MATCH (infrastructure:Infrastructure {id: $source_id})
MATCH (mitigation:Mitigation {id: $target_id})
MERGE (infrastructure)-[relationship:REQUIRES]->(mitigation)
RETURN type(relationship) AS relationship_type
"""

LINK_BUDGET_MITIGATION: Final[str] = """
MATCH (budget:Budget {id: $source_id})
MATCH (mitigation:Mitigation {id: $target_id})
MERGE (budget)-[relationship:FUNDS]->(mitigation)
RETURN type(relationship) AS relationship_type
"""

LINK_POLICY_INFRASTRUCTURE: Final[str] = """
MATCH (policy:Policy {id: $source_id})
MATCH (infrastructure:Infrastructure {id: $target_id})
MERGE (policy)-[relationship:REGULATES]->(infrastructure)
RETURN type(relationship) AS relationship_type
"""

LINK_POLICY_MITIGATION: Final[str] = """
MATCH (policy:Policy {id: $source_id})
MATCH (mitigation:Mitigation {id: $target_id})
MERGE (policy)-[relationship:REQUIRES]->(mitigation)
RETURN type(relationship) AS relationship_type
"""

# Provenance / reasoning relationships
LINK_CLAIM_EVIDENCE: Final[str] = """
MATCH (claim:Claim {id: $source_id})
MATCH (evidence:Evidence {id: $target_id})
MERGE (claim)-[relationship:SUPPORTED_BY]->(evidence)
SET
    relationship.observed_polarities = CASE
        WHEN $polarity IN COALESCE(relationship.observed_polarities, [])
            THEN COALESCE(relationship.observed_polarities, [])
        WHEN $polarity IS NOT NULL
            THEN COALESCE(relationship.observed_polarities, []) + [$polarity]
        ELSE COALESCE(relationship.observed_polarities, [])
    END,
    relationship.stance_conflict = CASE
        WHEN $allow_overwrite THEN false
        WHEN COALESCE(relationship.stance_conflict, false) THEN true
        WHEN COALESCE(relationship.polarity, 'missing') IN ['supports', 'contradicts']
             AND $polarity IN ['supports', 'contradicts']
             AND relationship.polarity <> $polarity THEN true
        ELSE false
    END,
    relationship.polarity = CASE
        WHEN $allow_overwrite THEN $polarity
        WHEN COALESCE(relationship.stance_conflict, false) THEN 'uncertain'
        WHEN COALESCE(relationship.polarity, 'missing') IN ['supports', 'contradicts']
             AND $polarity IN ['supports', 'contradicts']
             AND relationship.polarity <> $polarity THEN 'uncertain'
        WHEN $polarity = 'missing' AND relationship.polarity IS NOT NULL THEN relationship.polarity
        WHEN COALESCE(relationship.polarity, 'missing') = 'missing' THEN $polarity
        ELSE relationship.polarity
    END,
    relationship.supports = CASE
        WHEN $allow_overwrite THEN $supports
        WHEN COALESCE(relationship.stance_conflict, false) THEN null
        WHEN COALESCE(relationship.polarity, 'missing') IN ['supports', 'contradicts']
             AND $polarity IN ['supports', 'contradicts']
             AND relationship.polarity <> $polarity THEN null
        WHEN $polarity = 'missing' AND relationship.polarity IS NOT NULL THEN relationship.supports
        WHEN COALESCE(relationship.polarity, 'missing') = 'missing' THEN $supports
        ELSE relationship.supports
    END
RETURN type(relationship) AS relationship_type
"""

LINK_EVIDENCE_CHUNK: Final[str] = """
MATCH (evidence:Evidence {id: $source_id})
MATCH (chunk:Chunk {id: $target_id})
MERGE (evidence)-[relationship:DERIVED_FROM]->(chunk)
RETURN type(relationship) AS relationship_type
"""

LINK_CLAIM_ENTITY: Final[str] = """
MATCH (claim:Claim {id: $source_id})
MATCH (entity {id: $target_id})
WHERE any(lbl IN labels(entity) WHERE lbl IN ['Zone', 'Risk', 'Infrastructure', 'Mitigation', 'Budget', 'Policy', 'Project'])
MERGE (claim)-[relationship:ABOUT]->(entity)
RETURN type(relationship) AS relationship_type
"""

LINK_PROJECT_ZONE: Final[str] = """
MATCH (project:Project {id: $source_id})
MATCH (zone:Zone {id: $target_id})
MERGE (project)-[relationship:LOCATED_IN]->(zone)
RETURN type(relationship) AS relationship_type
"""

LINK_PROJECT_RISK: Final[str] = """
MATCH (project:Project {id: $source_id})
MATCH (risk:Risk {id: $target_id})
MERGE (project)-[relationship:ADDRESSES]->(risk)
RETURN type(relationship) AS relationship_type
"""

LINK_BUDGET_PROJECT: Final[str] = """
MATCH (budget:Budget {id: $source_id})
MATCH (project:Project {id: $target_id})
MERGE (budget)-[relationship:FUNDS]->(project)
FOREACH (_ IN CASE WHEN $description IS NOT NULL THEN [1] ELSE [] END |
    SET relationship.description = COALESCE(relationship.description, $description)
)
FOREACH (_ IN CASE WHEN $source_chunk_id IS NOT NULL THEN [1] ELSE [] END |
    SET relationship.source_chunk_id = COALESCE(relationship.source_chunk_id, $source_chunk_id)
)
FOREACH (_ IN CASE WHEN $financial_period IS NOT NULL THEN [1] ELSE [] END |
    SET relationship.financial_period = COALESCE(relationship.financial_period, $financial_period)
)
RETURN type(relationship) AS relationship_type
"""

LINK_POLICY_PROJECT: Final[str] = """
MATCH (policy:Policy {id: $source_id})
MATCH (project:Project {id: $target_id})
MERGE (policy)-[relationship:APPLIES_TO]->(project)
RETURN type(relationship) AS relationship_type
"""


# ---------------------------------------------------------------------------
# Cypher statements — READ queries
# ---------------------------------------------------------------------------

GET_DOCUMENT: Final[str] = """
MATCH (n:Document {id: $id})
RETURN n {.*} AS document
"""

GET_CHUNK: Final[str] = """
MATCH (n:Chunk {id: $id})
RETURN n {.*} AS chunk
"""

GET_CHUNKS_FOR_DOCUMENT: Final[str] = """
MATCH (d:Document {id: $document_id})-[:CONTAINS]->(c:Chunk)
RETURN c {.*} AS chunk
ORDER BY c.chunk_index
"""

FIND_ENTITIES_BY_LABEL: Final[str] = """
MATCH (n:{label})
RETURN n {{.*}} AS entity
"""

FIND_ENTITY: Final[str] = """
MATCH (n {{id: $id}})
RETURN n {{.*}} AS entity, labels(n) AS labels
"""

FIND_RELATIONSHIPS: Final[str] = """
MATCH (source {id: $source_id})-[r]->(target)
RETURN
    source.id AS source_id,
    type(r) AS relationship_type,
    target.id AS target_id,
    labels(target) AS target_labels,
    target {.*} AS target_properties
"""

FIND_RELATIONSHIPS_TYPED: Final[str] = """
MATCH (source {{id: $source_id}})-[r:{relationship_type}]->(target)
RETURN
    source.id AS source_id,
    type(r) AS relationship_type,
    target.id AS target_id,
    labels(target) AS target_labels,
    target {{.*}} AS target_properties
"""

GET_GRAPH_CONTEXT: Final[str] = """
MATCH (c:Chunk)
WHERE c.id IN $chunk_ids
OPTIONAL MATCH (c)-[r1:MENTIONS]->(entity)
OPTIONAL MATCH (entity)-[r2]->(related)
RETURN
    collect(DISTINCT entity {.*, labels: labels(entity)}) AS entities,
    collect(DISTINCT {
        source_id: entity.id,
        relationship_type: type(r2),
        target_id: related.id,
        target_labels: labels(related)
    }) AS relationships
"""


# ---------------------------------------------------------------------------
# Cypher statements — BATCH write
# ---------------------------------------------------------------------------

BATCH_MERGE_CHUNKS: Final[str] = """
UNWIND $items AS item
MERGE (n:Chunk {id: item.id})
SET
    n.text = item.text,
    n.page = item.page,
    n.chunk_index = item.chunk_index,
    n.source_path = item.source_path,
    n.document_id = item.document_id
WITH n, item
FOREACH (_ IN CASE WHEN item.embedding IS NOT NULL THEN [1] ELSE [] END |
    SET n.embedding = item.embedding
)
RETURN n.id AS node_id
"""

BATCH_MERGE_ENTITY_QUERIES: Final[dict[str, str]] = {
    "Zone": """
UNWIND $items AS item
MERGE (n:Zone {id: item.id})
SET
    n.name = item.name,
    n.entity_type = item.entity_type,
    n.description = item.description,
    n.source_chunk_id = COALESCE(item.source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
""",
    "Risk": """
UNWIND $items AS item
MERGE (n:Risk {id: item.id})
SET
    n.name = item.name,
    n.type = item.risk_type,
    n.entity_type = item.entity_type,
    n.severity = COALESCE(item.severity, n.severity, ''),
    n.description = item.description,
    n.source_chunk_id = COALESCE(item.source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
""",
    "Infrastructure": """
UNWIND $items AS item
MERGE (n:Infrastructure {id: item.id})
SET
    n.name = item.name,
    n.type = item.infrastructure_type,
    n.entity_type = item.entity_type,
    n.description = item.description,
    n.source_chunk_id = COALESCE(item.source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
""",
    "Mitigation": """
UNWIND $items AS item
MERGE (n:Mitigation {id: item.id})
SET
    n.name = item.name,
    n.type = item.mitigation_type,
    n.entity_type = item.entity_type,
    n.description = item.description,
    n.source_chunk_id = COALESCE(item.source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
""",
    "Budget": """
UNWIND $items AS item
MERGE (n:Budget {id: item.id})
SET
    n.name = item.name,
    n.entity_type = item.entity_type,
    n.amount = COALESCE(item.amount, n.amount),
    n.currency = COALESCE(item.currency, n.currency),
    n.fiscal_year = COALESCE(item.fiscal_year, n.fiscal_year),
    n.description = item.description,
    n.source_chunk_id = COALESCE(item.source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
""",
    "Policy": """
UNWIND $items AS item
MERGE (n:Policy {id: item.id})
SET
    n.name = item.name,
    n.title = item.title,
    n.policy_type = item.policy_type,
    n.entity_type = item.entity_type,
    n.description = item.description,
    n.source_chunk_id = COALESCE(item.source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
""",
    "Project": """
UNWIND $items AS item
MERGE (n:Project {id: item.id})
SET
    n.name = item.name,
    n.entity_type = item.entity_type,
    n.description = item.description,
    n.status = COALESCE(item.status, n.status, 'planned'),
    n.source_chunk_id = COALESCE(item.source_chunk_id, n.source_chunk_id)
RETURN n.id AS node_id
""",
}

BATCH_LINK_DOCUMENT_CHUNKS: Final[str] = """
UNWIND $items AS item
MATCH (d:Document {id: item.document_id})
MATCH (c:Chunk {id: item.chunk_id})
MERGE (d)-[r:CONTAINS]->(c)
RETURN type(r) AS relationship_type
"""


# ---------------------------------------------------------------------------
# Repository
# ---------------------------------------------------------------------------

class KnowledgeGraphRepository:
    """
    Provides controlled database operations for Project Oracle's
    knowledge graph.

    The repository uses the Neo4jConnection abstraction supplied by the
    application. A repository created by ``create_repository`` owns its
    connection and must be closed when it is no longer needed.
    """

    def __init__(
        self,
        connection: Neo4jConnection,
        *,
        owns_connection: bool = False,
    ) -> None:
        self._connection = connection
        self._owns_connection = owns_connection
        self._closed = False

    def close(self) -> None:
        """Close the underlying connection when this repository owns it."""
        if self._closed:
            return

        if self._owns_connection:
            self._connection.close()

        self._closed = True

    def __enter__(self) -> "KnowledgeGraphRepository":
        return self

    def __exit__(self, exc_type: Any, exc_value: Any, traceback: Any) -> None:
        self.close()

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------

    def _ensure_open(self) -> None:
        """Ensure the repository has not been closed."""
        if self._closed:
            raise KnowledgeGraphRepositoryError(
                "Knowledge graph repository is closed."
            )

    @staticmethod
    def _validate_id(node_id: str) -> str:
        """
        Validate and normalize a graph node identifier.
        """
        if not isinstance(node_id, str):
            raise TypeError("Node id must be a string.")

        normalized_id = node_id.strip()

        if not normalized_id:
            raise ValueError("Node id cannot be empty.")

        if any(ord(ch) < 32 for ch in normalized_id):
            raise ValueError("Node id contains invalid control characters.")

        return normalized_id

    def _merge_node(
        self,
        *,
        label: str,
        cypher: str,
        parameters: dict[str, Any],
    ) -> NodeWriteResult:
        """
        Create or update one graph node using its stable identifier.
        """
        self._ensure_open()

        try:
            with self._connection.session() as session:
                record = session.execute_write(
                    self._execute_merge,
                    cypher,
                    parameters,
                )

        except Neo4jError as exc:
            logger.error("Failed to write %s node: %s", label, exc)
            raise DatabaseWriteError(
                f"Failed to write {label} node."
            ) from exc

        if record is None:
            raise DatabaseWriteError(
                f"Neo4j did not return the id of the {label} node."
            )

        try:
            node_id = record["node_id"]
        except (KeyError, TypeError) as exc:
            raise DatabaseWriteError(
                f"Neo4j returned an invalid response for the {label} node."
            ) from exc

        if not isinstance(node_id, str) or not node_id:
            raise DatabaseWriteError(
                f"Neo4j returned an invalid id for the {label} node."
            )

        logger.debug("Upserted %s node: %s", label, node_id)

        return NodeWriteResult(
            node_id=node_id,
            label=label,
        )

    @staticmethod
    def _execute_merge(
        transaction: Transaction,
        cypher: str,
        parameters: dict[str, Any],
    ):
        """
        Execute a single parameterized MERGE operation inside a transaction.
        """
        return transaction.run(cypher, parameters).single()

    @staticmethod
    def _normalize_chunk_page(page: Any) -> Any:
        """Normalize legacy unknown-page sentinel ``-1`` to ``None`` before Neo4j persistence."""
        if not isinstance(page, bool) and page == -1:
            return None
        return page

    @staticmethod
    def _normalize_supported_by_stance(
        *,
        supports: bool | None = None,
        polarity: str | None = None,
    ) -> tuple[bool | None, str]:
        """Validate and synchronize per-claim ``SUPPORTED_BY`` ``supports`` and ``polarity`` metadata conservatively."""
        if supports is not None and not isinstance(supports, bool):
            raise ValueError(f"SUPPORTED_BY supports flag must be bool or None, got {supports!r}.")

        if polarity is not None:
            norm_polarity = str(polarity).strip().lower()
            if norm_polarity not in SUPPORTED_BY_POLARITY_VALUES:
                raise ValueError(
                    f"SUPPORTED_BY polarity {polarity!r} must be in {SUPPORTED_BY_POLARITY_VALUES}."
                )
            if supports is True and norm_polarity != "supports":
                raise ValueError(
                    f"Conflicting SUPPORTED_BY stance: supports=True incompatible with polarity={norm_polarity!r}."
                )
            if supports is False and norm_polarity != "contradicts":
                raise ValueError(
                    f"Conflicting SUPPORTED_BY stance: supports=False incompatible with polarity={norm_polarity!r}."
                )
            if supports is None:
                if norm_polarity == "supports":
                    supports = True
                elif norm_polarity == "contradicts":
                    supports = False
            return supports, norm_polarity

        if supports is True:
            return True, "supports"
        if supports is False:
            return False, "contradicts"
        return None, "missing"

    @staticmethod
    def _build_endpoint_label_where_clause(relationship_type: str) -> str:
        """Build deterministic Cypher WHERE predicates enforcing allowed source/target node labels."""
        spec = RELATIONSHIP_DEFINITIONS[relationship_type]
        predicates = [
            f"(source:{src_lbl} AND target:{tgt_lbl})"
            for src_lbl, tgt_lbl in sorted(spec.allowed_pairs)
        ]
        return "WHERE " + " OR ".join(predicates)

    def _merge_relationship(
        self,
        *,
        relationship_type: str,
        cypher: str,
        source_id: str,
        target_id: str,
        extra_parameters: dict[str, Any] | None = None,
    ) -> RelationshipWriteResult:
        """Create or confirm one relationship between existing nodes."""
        self._ensure_open()

        clean_source = self._validate_id(source_id)
        clean_target = self._validate_id(target_id)
        if clean_source == clean_target:
            raise ValueError(
                f"Cannot create self-loop {relationship_type} relationship on '{clean_source}'."
            )

        parameters: dict[str, Any] = {
            "source_id": clean_source,
            "target_id": clean_target,
        }
        if extra_parameters:
            parameters.update(extra_parameters)

        try:
            with self._connection.session() as session:
                record = session.execute_write(
                    self._execute_merge,
                    cypher,
                    parameters,
                )
        except Neo4jError as exc:
            logger.error(
                "Failed to write %s relationship: %s",
                relationship_type,
                exc,
            )
            raise DatabaseWriteError(
                f"Failed to write {relationship_type} relationship."
            ) from exc

        if record is None:
            raise DatabaseWriteError(
                f"Cannot create {relationship_type} relationship: "
                "one or both endpoint nodes do not exist."
            )

        try:
            returned_type = record["relationship_type"]
        except (KeyError, TypeError) as exc:
            raise DatabaseWriteError(
                f"Neo4j returned an invalid response for the "
                f"{relationship_type} relationship."
            ) from exc

        if returned_type != relationship_type:
            raise DatabaseWriteError(
                f"Neo4j returned unexpected relationship type "
                f"'{returned_type}' for {relationship_type}."
            )

        logger.debug(
            "Upserted %s relationship: %s -> %s",
            relationship_type,
            source_id,
            target_id,
        )

        return RelationshipWriteResult(relationship_type=returned_type)

    # -----------------------------------------------------------------------
    # Internal read helper
    # -----------------------------------------------------------------------

    @staticmethod
    def _execute_read(
        transaction: Transaction,
        cypher: str,
        parameters: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Execute a parameterized read query inside a transaction."""
        result = transaction.run(cypher, parameters)
        return [dict(record) for record in result]

    # -----------------------------------------------------------------------
    # Document — write
    # -----------------------------------------------------------------------

    def upsert_document(
        self,
        *,
        node_id: str,
        title: str,
        source: str,
        document_type: str,
        publication_date: str | None,
        content_sha256: str | None = None,
        original_document_id: str | None = None,
        original_document_hash: str | None = None,
        edition_or_version: str | None = None,
        jurisdiction: str | None = None,
    ) -> NodeWriteResult:
        """Create or update a Document node while optionally preserving source provenance metadata."""
        return self._merge_node(
            label="Document",
            cypher=MERGE_DOCUMENT,
            parameters={
                "id": self._validate_id(node_id),
                "title": title,
                "source": source,
                "document_type": document_type,
                "publication_date": publication_date,
                "content_sha256": content_sha256,
                "original_document_id": original_document_id,
                "original_document_hash": original_document_hash,
                "edition_or_version": edition_or_version,
                "jurisdiction": jurisdiction,
            },
        )

    # -----------------------------------------------------------------------
    # Chunk — write
    # -----------------------------------------------------------------------

    def upsert_chunk(
        self,
        *,
        node_id: str,
        text: str,
        page: int | None,
        chunk_index: int,
        source_path: str = "",
        document_id: str = "",
    ) -> NodeWriteResult:
        """Create or update a Chunk node with provenance metadata."""
        return self._merge_node(
            label="Chunk",
            cypher=MERGE_CHUNK,
            parameters={
                "id": self._validate_id(node_id),
                "text": text,
                "page": self._normalize_chunk_page(page),
                "chunk_index": chunk_index,
                "source_path": source_path,
                "document_id": document_id,
            },
        )

    # -----------------------------------------------------------------------
    # Zone — write
    # -----------------------------------------------------------------------

    def upsert_zone(
        self,
        *,
        node_id: str,
        name: str,
        description: str,
        entity_type: str = "zone",
        source_chunk_id: str | None = None,
    ) -> NodeWriteResult:
        """Create or update a Zone node."""
        params = self._normalize_entity_item(
            "Zone",
            {
                "id": node_id,
                "name": name,
                "entity_type": entity_type,
                "description": description,
                "source_chunk_id": source_chunk_id,
            },
        )
        return self._merge_node(
            label="Zone",
            cypher=MERGE_ZONE,
            parameters=params,
        )

    # -----------------------------------------------------------------------
    # Risk — write
    # -----------------------------------------------------------------------

    def upsert_risk(
        self,
        *,
        node_id: str,
        risk_type: str,
        severity: str,
        description: str,
        name: str | None = None,
        source_chunk_id: str | None = None,
    ) -> NodeWriteResult:
        """Create or update a Risk node."""
        params = self._normalize_entity_item(
            "Risk",
            {
                "id": node_id,
                "name": name if name is not None else risk_type,
                "risk_type": risk_type,
                "entity_type": risk_type,
                "severity": severity,
                "description": description,
                "source_chunk_id": source_chunk_id,
            },
        )
        return self._merge_node(
            label="Risk",
            cypher=MERGE_RISK,
            parameters=params,
        )

    # -----------------------------------------------------------------------
    # Infrastructure — write
    # -----------------------------------------------------------------------

    def upsert_infrastructure(
        self,
        *,
        node_id: str,
        name: str,
        infrastructure_type: str,
        description: str,
        source_chunk_id: str | None = None,
    ) -> NodeWriteResult:
        """Create or update an Infrastructure node."""
        params = self._normalize_entity_item(
            "Infrastructure",
            {
                "id": node_id,
                "name": name,
                "infrastructure_type": infrastructure_type,
                "entity_type": infrastructure_type,
                "description": description,
                "source_chunk_id": source_chunk_id,
            },
        )
        return self._merge_node(
            label="Infrastructure",
            cypher=MERGE_INFRASTRUCTURE,
            parameters=params,
        )

    # -----------------------------------------------------------------------
    # Mitigation — write
    # -----------------------------------------------------------------------

    def upsert_mitigation(
        self,
        *,
        node_id: str,
        name: str,
        mitigation_type: str,
        description: str,
        source_chunk_id: str | None = None,
    ) -> NodeWriteResult:
        """Create or update a Mitigation node."""
        params = self._normalize_entity_item(
            "Mitigation",
            {
                "id": node_id,
                "name": name,
                "mitigation_type": mitigation_type,
                "entity_type": mitigation_type,
                "description": description,
                "source_chunk_id": source_chunk_id,
            },
        )
        return self._merge_node(
            label="Mitigation",
            cypher=MERGE_MITIGATION,
            parameters=params,
        )

    # -----------------------------------------------------------------------
    # Budget — write
    # -----------------------------------------------------------------------

    def upsert_budget(
        self,
        *,
        node_id: str,
        amount: float,
        currency: str,
        fiscal_year: str,
        name: str | None = None,
        description: str = "",
        source_chunk_id: str | None = None,
    ) -> NodeWriteResult:
        """Create or update a Budget node."""
        params = self._normalize_entity_item(
            "Budget",
            {
                "id": node_id,
                "name": name,
                "amount": amount,
                "currency": currency,
                "fiscal_year": fiscal_year,
                "entity_type": "budget",
                "description": description,
                "source_chunk_id": source_chunk_id,
            },
        )
        return self._merge_node(
            label="Budget",
            cypher=MERGE_BUDGET,
            parameters=params,
        )

    # -----------------------------------------------------------------------
    # Policy — write
    # -----------------------------------------------------------------------

    def upsert_policy(
        self,
        *,
        node_id: str,
        title: str,
        policy_type: str,
        description: str,
        name: str | None = None,
        source_chunk_id: str | None = None,
    ) -> NodeWriteResult:
        """Create or update a Policy node."""
        params = self._normalize_entity_item(
            "Policy",
            {
                "id": node_id,
                "name": name if name is not None else title,
                "title": title,
                "policy_type": policy_type,
                "entity_type": policy_type,
                "description": description,
                "source_chunk_id": source_chunk_id,
            },
        )
        return self._merge_node(
            label="Policy",
            cypher=MERGE_POLICY,
            parameters=params,
        )

    # -----------------------------------------------------------------------
    # Claim — write
    # -----------------------------------------------------------------------

    def upsert_claim(
        self,
        *,
        node_id: str,
        statement: str,
        subject_entity_id: str,
        source_chunk_id: str,
        confidence: float,
    ) -> NodeWriteResult:
        """Create or update a Claim node."""
        return self._merge_node(
            label="Claim",
            cypher=MERGE_CLAIM,
            parameters={
                "id": self._validate_id(node_id),
                "statement": statement,
                "subject_entity_id": subject_entity_id,
                "source_chunk_id": source_chunk_id,
                "confidence": confidence,
            },
        )

    # -----------------------------------------------------------------------
    # Evidence — write
    # -----------------------------------------------------------------------

    def upsert_evidence(
        self,
        *,
        node_id: str,
        claim_id: str,
        chunk_id: str,
        text: str,
        supports: bool,
    ) -> NodeWriteResult:
        """Create or update an Evidence node."""
        return self._merge_node(
            label="Evidence",
            cypher=MERGE_EVIDENCE,
            parameters={
                "id": self._validate_id(node_id),
                "claim_id": claim_id,
                "chunk_id": chunk_id,
                "text": text,
                "supports": supports,
            },
        )

    # -----------------------------------------------------------------------
    # Project — write
    # -----------------------------------------------------------------------

    def upsert_project(
        self,
        *,
        node_id: str,
        name: str,
        description: str,
        status: str = "planned",
        source_chunk_id: str | None = None,
    ) -> NodeWriteResult:
        """Create or update a Project node."""
        params = self._normalize_entity_item(
            "Project",
            {
                "id": node_id,
                "name": name,
                "entity_type": "project",
                "description": description,
                "status": status,
                "source_chunk_id": source_chunk_id,
            },
        )
        return self._merge_node(
            label="Project",
            cypher=MERGE_PROJECT,
            parameters=params,
        )

    # -----------------------------------------------------------------------
    # Relationships — write
    # -----------------------------------------------------------------------

    def link_document_to_chunk(
        self,
        *,
        document_id: str,
        chunk_id: str,
    ) -> RelationshipWriteResult:
        """Link a document to one of its chunks."""
        return self._merge_relationship(
            relationship_type="CONTAINS",
            cypher=LINK_DOCUMENT_CHUNK,
            source_id=document_id,
            target_id=chunk_id,
        )

    def link_chunk_to_zone(
        self,
        *,
        chunk_id: str,
        zone_id: str,
    ) -> RelationshipWriteResult:
        """Record that a chunk mentions a zone."""
        return self._merge_relationship(
            relationship_type="MENTIONS",
            cypher=LINK_CHUNK_ZONE,
            source_id=chunk_id,
            target_id=zone_id,
        )

    def link_chunk_to_risk(
        self,
        *,
        chunk_id: str,
        risk_id: str,
    ) -> RelationshipWriteResult:
        """Record that a chunk mentions a risk."""
        return self._merge_relationship(
            relationship_type="MENTIONS",
            cypher=LINK_CHUNK_RISK,
            source_id=chunk_id,
            target_id=risk_id,
        )

    def link_chunk_to_infrastructure(
        self,
        *,
        chunk_id: str,
        infrastructure_id: str,
    ) -> RelationshipWriteResult:
        """Record that a chunk mentions infrastructure."""
        return self._merge_relationship(
            relationship_type="MENTIONS",
            cypher=LINK_CHUNK_INFRASTRUCTURE,
            source_id=chunk_id,
            target_id=infrastructure_id,
        )

    def link_chunk_to_mitigation(
        self,
        *,
        chunk_id: str,
        mitigation_id: str,
    ) -> RelationshipWriteResult:
        """Record that a chunk mentions a mitigation."""
        return self._merge_relationship(
            relationship_type="MENTIONS",
            cypher=LINK_CHUNK_MITIGATION,
            source_id=chunk_id,
            target_id=mitigation_id,
        )

    def link_zone_to_risk(
        self,
        *,
        zone_id: str,
        risk_id: str,
    ) -> RelationshipWriteResult:
        """Link a zone to a risk affecting it."""
        return self._merge_relationship(
            relationship_type="HAS_RISK",
            cypher=LINK_ZONE_RISK,
            source_id=zone_id,
            target_id=risk_id,
        )

    def link_risk_to_infrastructure(
        self,
        *,
        risk_id: str,
        infrastructure_id: str,
    ) -> RelationshipWriteResult:
        """Link a risk to affected infrastructure."""
        return self._merge_relationship(
            relationship_type="AFFECTS",
            cypher=LINK_RISK_INFRASTRUCTURE,
            source_id=risk_id,
            target_id=infrastructure_id,
        )

    def link_infrastructure_to_mitigation(
        self,
        *,
        infrastructure_id: str,
        mitigation_id: str,
    ) -> RelationshipWriteResult:
        """Link infrastructure to a required mitigation."""
        return self._merge_relationship(
            relationship_type="REQUIRES",
            cypher=LINK_INFRASTRUCTURE_MITIGATION,
            source_id=infrastructure_id,
            target_id=mitigation_id,
        )

    def link_budget_to_mitigation(
        self,
        *,
        budget_id: str,
        mitigation_id: str,
    ) -> RelationshipWriteResult:
        """Link funding to a mitigation."""
        return self._merge_relationship(
            relationship_type="FUNDS",
            cypher=LINK_BUDGET_MITIGATION,
            source_id=budget_id,
            target_id=mitigation_id,
        )

    def link_policy_to_infrastructure(
        self,
        *,
        policy_id: str,
        infrastructure_id: str,
    ) -> RelationshipWriteResult:
        """Link a policy to infrastructure it regulates."""
        return self._merge_relationship(
            relationship_type="REGULATES",
            cypher=LINK_POLICY_INFRASTRUCTURE,
            source_id=policy_id,
            target_id=infrastructure_id,
        )

    def link_policy_to_mitigation(
        self,
        *,
        policy_id: str,
        mitigation_id: str,
    ) -> RelationshipWriteResult:
        """Link a policy to a required mitigation."""
        return self._merge_relationship(
            relationship_type="REQUIRES",
            cypher=LINK_POLICY_MITIGATION,
            source_id=policy_id,
            target_id=mitigation_id,
        )

    # Provenance / reasoning relationships

    def link_claim_to_evidence(
        self,
        *,
        claim_id: str,
        evidence_id: str,
        supports: bool | None = None,
        polarity: str | None = None,
        allow_overwrite: bool = False,
    ) -> RelationshipWriteResult:
        """Link a claim to evidence with explicit or conservative missing stance preservation."""
        norm_supports, norm_polarity = self._normalize_supported_by_stance(
            supports=supports,
            polarity=polarity,
        )
        return self._merge_relationship(
            relationship_type="SUPPORTED_BY",
            cypher=LINK_CLAIM_EVIDENCE,
            source_id=claim_id,
            target_id=evidence_id,
            extra_parameters={
                "supports": norm_supports,
                "polarity": norm_polarity,
                "allow_overwrite": bool(allow_overwrite),
            },
        )

    def link_evidence_to_chunk(
        self,
        *,
        evidence_id: str,
        chunk_id: str,
    ) -> RelationshipWriteResult:
        """Link evidence to the chunk it derives from."""
        return self._merge_relationship(
            relationship_type="DERIVED_FROM",
            cypher=LINK_EVIDENCE_CHUNK,
            source_id=evidence_id,
            target_id=chunk_id,
        )

    def link_claim_to_entity(
        self,
        *,
        claim_id: str,
        entity_id: str,
    ) -> RelationshipWriteResult:
        """Link a claim to the entity it is about."""
        return self._merge_relationship(
            relationship_type="ABOUT",
            cypher=LINK_CLAIM_ENTITY,
            source_id=claim_id,
            target_id=entity_id,
        )

    def link_project_to_zone(
        self,
        *,
        project_id: str,
        zone_id: str,
    ) -> RelationshipWriteResult:
        """Link a project to its zone."""
        return self._merge_relationship(
            relationship_type="LOCATED_IN",
            cypher=LINK_PROJECT_ZONE,
            source_id=project_id,
            target_id=zone_id,
        )

    def link_project_to_risk(
        self,
        *,
        project_id: str,
        risk_id: str,
    ) -> RelationshipWriteResult:
        """Link a project to a risk it addresses."""
        return self._merge_relationship(
            relationship_type="ADDRESSES",
            cypher=LINK_PROJECT_RISK,
            source_id=project_id,
            target_id=risk_id,
        )

    def link_budget_to_project(
        self,
        *,
        budget_id: str,
        project_id: str,
        description: str | None = None,
        source_chunk_id: str | None = None,
        financial_period: str | None = None,
    ) -> RelationshipWriteResult:
        """Link a budget allocation to a project via canonical FUNDS, checking approval wording if supplied."""
        clean_desc: str | None = None
        if description is not None:
            clean_desc = str(description).strip()
            if not clean_desc:
                raise ValueError("Budget-to-Project description cannot be blank when supplied.")
            violations = check_relationship_ontology_compatibility(
                source_name=budget_id,
                source_type="Budget",
                relationship_type="FUNDS",
                target_name=project_id,
                target_type="Project",
                evidence_quote=clean_desc,
            )
            if violations:
                raise ValueError("; ".join(violations))
        clean_chunk = str(source_chunk_id).strip() if source_chunk_id is not None and str(source_chunk_id).strip() else None
        clean_period = str(financial_period).strip() if financial_period is not None and str(financial_period).strip() else None
        return self._merge_relationship(
            relationship_type="FUNDS",
            cypher=LINK_BUDGET_PROJECT,
            source_id=budget_id,
            target_id=project_id,
            extra_parameters={
                "description": clean_desc,
                "source_chunk_id": clean_chunk,
                "financial_period": clean_period,
            },
        )

    def link_policy_to_project(
        self,
        *,
        policy_id: str,
        project_id: str,
    ) -> RelationshipWriteResult:
        """Link a policy to a project it applies to."""
        return self._merge_relationship(
            relationship_type="APPLIES_TO",
            cypher=LINK_POLICY_PROJECT,
            source_id=policy_id,
            target_id=project_id,
        )

    # -----------------------------------------------------------------------
    # READ operations
    # -----------------------------------------------------------------------

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        """
        Retrieve a single Document node by its identifier.

        Returns:
            A dictionary of node properties, or ``None`` if not found.
        """
        self._ensure_open()

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    self._execute_read,
                    GET_DOCUMENT,
                    {"id": self._validate_id(document_id)},
                )
        except Neo4jError as exc:
            logger.error("Failed to read Document %s: %s", document_id, exc)
            raise DatabaseReadError(
                f"Failed to read Document '{document_id}'."
            ) from exc

        if not records:
            return None

        return records[0].get("document")

    def get_chunk(self, chunk_id: str) -> dict[str, Any] | None:
        """
        Retrieve a single Chunk node by its identifier.

        Returns:
            A dictionary of node properties, or ``None`` if not found.
        """
        self._ensure_open()

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    self._execute_read,
                    GET_CHUNK,
                    {"id": self._validate_id(chunk_id)},
                )
        except Neo4jError as exc:
            logger.error("Failed to read Chunk %s: %s", chunk_id, exc)
            raise DatabaseReadError(
                f"Failed to read Chunk '{chunk_id}'."
            ) from exc

        if not records:
            return None

        return records[0].get("chunk")

    def get_chunks_for_document(
        self, document_id: str,
    ) -> list[dict[str, Any]]:
        """
        Retrieve all Chunk nodes belonging to a Document, ordered by index.
        """
        self._ensure_open()

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    self._execute_read,
                    GET_CHUNKS_FOR_DOCUMENT,
                    {"document_id": self._validate_id(document_id)},
                )
        except Neo4jError as exc:
            logger.error(
                "Failed to read chunks for Document %s: %s",
                document_id,
                exc,
            )
            raise DatabaseReadError(
                f"Failed to read chunks for Document '{document_id}'."
            ) from exc

        return [r["chunk"] for r in records if r.get("chunk")]

    def find_entities_by_label(
        self, label: str,
    ) -> list[dict[str, Any]]:
        """
        Find all nodes with the given Neo4j label.

        Args:
            label: A Neo4j node label (e.g. ``Zone``, ``Risk``).

        Returns:
            A list of node property dictionaries.
        """
        self._ensure_open()

        # Label is injected into the query template because Neo4j does not
        # support parameterized labels.  We whitelist to prevent injection.
        allowed_labels = set(ALL_NODE_LABELS)
        if label not in allowed_labels:
            raise ValueError(
                f"Label '{label}' is not a recognized node type."
            )

        cypher = f"MATCH (n:{label}) RETURN n {{.*}} AS entity"

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    self._execute_read,
                    cypher,
                    {},
                )
        except Neo4jError as exc:
            logger.error("Failed to find %s entities: %s", label, exc)
            raise DatabaseReadError(
                f"Failed to find entities with label '{label}'."
            ) from exc

        return [r["entity"] for r in records if r.get("entity")]

    def find_entity(self, entity_id: str) -> dict[str, Any] | None:
        """
        Find a single node by its ``id`` property regardless of label.

        Returns:
            A dictionary with ``entity`` (properties) and ``labels``,
            or ``None`` if not found.
        """
        self._ensure_open()

        cypher = (
            "MATCH (n {id: $id}) "
            "RETURN n {.*} AS entity, labels(n) AS labels"
        )

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    self._execute_read,
                    cypher,
                    {"id": self._validate_id(entity_id)},
                )
        except Neo4jError as exc:
            logger.error("Failed to find entity %s: %s", entity_id, exc)
            raise DatabaseReadError(
                f"Failed to find entity '{entity_id}'."
            ) from exc

        if not records:
            return None

        return {
            "entity": records[0].get("entity"),
            "labels": records[0].get("labels"),
        }

    def find_relationships(
        self,
        source_id: str,
        relationship_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Find outgoing relationships from a node.

        Args:
            source_id: The ``id`` of the source node.
            relationship_type: Optional filter for a specific relationship
                type.  When omitted, all outgoing relationships are returned.
        """
        self._ensure_open()

        if relationship_type is not None:
            # Whitelist canonical + legacy read relationship types to prevent injection.
            allowed_types = set(ALL_RELATIONSHIP_TYPES) | set(LEGACY_RELATIONSHIP_TYPES.keys())
            if relationship_type not in allowed_types:
                raise ValueError(
                    f"Relationship type '{relationship_type}' is not "
                    f"recognized."
                )
            cypher = (
                f"MATCH (source {{id: $source_id}})"
                f"-[r:{relationship_type}]->(target) "
                f"RETURN source.id AS source_id, "
                f"type(r) AS relationship_type, "
                f"target.id AS target_id, "
                f"labels(target) AS target_labels, "
                f"target {{.*}} AS target_properties"
            )
        else:
            cypher = FIND_RELATIONSHIPS

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    self._execute_read,
                    cypher,
                    {"source_id": self._validate_id(source_id)},
                )
        except Neo4jError as exc:
            logger.error(
                "Failed to find relationships for %s: %s", source_id, exc,
            )
            raise DatabaseReadError(
                f"Failed to find relationships for '{source_id}'."
            ) from exc

        return records

    def get_graph_context(
        self, chunk_ids: list[str],
    ) -> dict[str, Any]:
        """
        Retrieve the graph neighbourhood for a set of chunks.

        Returns entities mentioned by the chunks and the relationships
        between those entities.  This is the primary context provider
        for future GraphRAG retrieval.
        """
        self._ensure_open()

        if not chunk_ids:
            return {"entities": [], "relationships": []}

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    self._execute_read,
                    GET_GRAPH_CONTEXT,
                    {"chunk_ids": chunk_ids},
                )
        except Neo4jError as exc:
            logger.error(
                "Failed to get graph context for %d chunks: %s",
                len(chunk_ids),
                exc,
            )
            raise DatabaseReadError(
                "Failed to retrieve graph context."
            ) from exc

        if not records:
            return {"entities": [], "relationships": []}

        row = records[0]
        return {
            "entities": row.get("entities", []),
            "relationships": [
                rel for rel in row.get("relationships", [])
                if rel.get("relationship_type") is not None
            ],
        }

    def execute_read_query(
        self,
        cypher: str,
        parameters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Execute an arbitrary parameterized Cypher read query.

        This is an escape hatch for future retrieval queries that do not
        yet have dedicated repository methods.

        Args:
            cypher: A parameterized Cypher query string.
            parameters: Query parameters.

        Returns:
            A list of record dictionaries.
        """
        self._ensure_open()

        try:
            with self._connection.read_session() as session:
                records = session.execute_read(
                    self._execute_read,
                    cypher,
                    parameters or {},
                )
        except Neo4jError as exc:
            logger.error("Read query failed: %s", exc)
            raise DatabaseReadError("Read query failed.") from exc

        return records

    # -----------------------------------------------------------------------
    # BATCH operations
    # -----------------------------------------------------------------------

    def batch_upsert_chunks(
        self,
        chunks: list[dict[str, Any]],
    ) -> int:
        """
        Upsert multiple Chunk nodes in a single transaction.

        Each item in ``chunks`` must contain keys:
        ``id``, ``text``, ``page``, ``chunk_index``, ``source_path``,
        ``document_id``. Optional key: ``embedding`` (list of floats).

        Returns:
            The number of chunks upserted.
        """
        self._ensure_open()

        if not chunks:
            return 0

        normalized_chunks = [
            {
                **dict(chunk),
                "page": self._normalize_chunk_page(chunk.get("page")),
            }
            for chunk in chunks
        ]

        logger.info("Batch upserting %d chunks.", len(normalized_chunks))

        try:
            with self._connection.session() as session:
                records = session.execute_write(
                    self._execute_read,
                    BATCH_MERGE_CHUNKS,
                    {"items": normalized_chunks},
                )
        except Neo4jError as exc:
            logger.error("Batch chunk upsert failed: %s", exc)
            raise DatabaseWriteError(
                f"Batch chunk upsert failed for {len(normalized_chunks)} chunks."
            ) from exc

        count = len(records)
        logger.info("Batch upserted %d chunks.", count)
        return count

    def batch_link_document_chunks(
        self,
        links: list[dict[str, str]],
    ) -> int:
        """
        Create CONTAINS relationships between a document and chunks in
        a single transaction.

        Each item in ``links`` must contain keys:
        ``document_id``, ``chunk_id``.

        Returns:
            The number of relationships created.
        """
        self._ensure_open()

        if not links:
            return 0

        logger.info("Batch linking %d document-chunk relationships.", len(links))

        try:
            with self._connection.session() as session:
                records = session.execute_write(
                    self._execute_read,
                    BATCH_LINK_DOCUMENT_CHUNKS,
                    {"items": links},
                )
        except Neo4jError as exc:
            logger.error("Batch document-chunk linking failed: %s", exc)
            raise DatabaseWriteError(
                f"Batch document-chunk linking failed for {len(links)} links."
            ) from exc

        count = len(records)
        logger.info("Batch linked %d document-chunk relationships.", count)
        return count

    @classmethod
    def _normalize_entity_item(
        cls,
        label: str,
        item: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Normalize a domain entity dictionary into the canonical property
        contract shared by single-node and batch upsert operations.
        """
        if label not in BATCH_MERGE_ENTITY_QUERIES:
            raise ValueError(f"Label '{label}' is not a recognized entity node type.")

        node_id = cls._validate_id(item["id"])
        description = item.get("description")
        description = "" if description is None else str(description)

        raw_source_chunk_id = item.get("source_chunk_id")
        source_chunk_id: str | None = None
        if raw_source_chunk_id is not None:
            stripped_chunk_id = str(raw_source_chunk_id).strip()
            source_chunk_id = stripped_chunk_id or None

        if label == "Zone":
            name = str(item.get("name") or node_id).strip()
            entity_type = str(item.get("entity_type") or "zone").strip()
            return {
                "id": node_id,
                "name": name,
                "entity_type": entity_type,
                "description": description,
                "source_chunk_id": source_chunk_id,
            }

        if label == "Risk":
            risk_type = str(
                item.get("risk_type")
                or item.get("type")
                or item.get("entity_type")
                or "generic"
            ).strip()
            name = str(item.get("name") or risk_type).strip()
            severity = item.get("severity")
            return {
                "id": node_id,
                "name": name,
                "risk_type": risk_type,
                "entity_type": risk_type,
                "severity": None if severity is None else str(severity).strip(),
                "description": description,
                "source_chunk_id": source_chunk_id,
            }

        if label == "Infrastructure":
            infra_type = str(
                item.get("infrastructure_type")
                or item.get("type")
                or item.get("entity_type")
                or "generic"
            ).strip()
            name = str(item.get("name") or node_id).strip()
            return {
                "id": node_id,
                "name": name,
                "infrastructure_type": infra_type,
                "entity_type": infra_type,
                "description": description,
                "source_chunk_id": source_chunk_id,
            }

        if label == "Mitigation":
            mitigation_type = str(
                item.get("mitigation_type")
                or item.get("type")
                or item.get("entity_type")
                or "generic"
            ).strip()
            name = str(item.get("name") or node_id).strip()
            return {
                "id": node_id,
                "name": name,
                "mitigation_type": mitigation_type,
                "entity_type": mitigation_type,
                "description": description,
                "source_chunk_id": source_chunk_id,
            }

        if label == "Budget":
            amount = item.get("amount")
            currency = item.get("currency")
            fiscal_year = item.get("fiscal_year")
            raw_name = item.get("name")
            if raw_name is not None and str(raw_name).strip():
                name = str(raw_name).strip()
            elif amount is not None:
                parts = [p for p in [currency, str(amount), f"({fiscal_year})" if fiscal_year else None] if p]
                name = " ".join(str(p) for p in parts)
            else:
                name = node_id
            entity_type = str(item.get("entity_type") or "budget").strip()
            return {
                "id": node_id,
                "name": name,
                "entity_type": entity_type,
                "amount": amount,
                "currency": None if currency is None else str(currency).strip(),
                "fiscal_year": None if fiscal_year is None else str(fiscal_year).strip(),
                "description": description,
                "source_chunk_id": source_chunk_id,
            }

        if label == "Policy":
            title = str(item.get("title") or item.get("name") or node_id).strip()
            name = str(item.get("name") or title).strip()
            policy_type = str(
                item.get("policy_type")
                or item.get("entity_type")
                or "generic"
            ).strip()
            return {
                "id": node_id,
                "name": name,
                "title": title,
                "policy_type": policy_type,
                "entity_type": policy_type,
                "description": description,
                "source_chunk_id": source_chunk_id,
            }

        # Project
        name = str(item.get("name") or node_id).strip()
        entity_type = str(item.get("entity_type") or "project").strip()
        status = item.get("status")
        return {
            "id": node_id,
            "name": name,
            "entity_type": entity_type,
            "description": description,
            "status": None if status is None else str(status).strip(),
            "source_chunk_id": source_chunk_id,
        }

    def batch_upsert_entities(
        self,
        label: str,
        entities: list[dict[str, Any]],
    ) -> int:
        """
        Batch upsert domain entities of a specific label using the same
        canonical property schema as the individual ``upsert_*`` methods.

        Supported labels: ``Zone``, ``Risk``, ``Infrastructure``,
        ``Mitigation``, ``Budget``, ``Policy``, ``Project``.
        For ``Claim`` and ``Evidence`` nodes, use ``batch_upsert_claims``
        and ``batch_upsert_evidence``.
        """
        self._ensure_open()

        if label not in BATCH_MERGE_ENTITY_QUERIES:
            raise ValueError(f"Label '{label}' is not a recognized entity node type.")

        if not entities:
            return 0

        # Deduplicate exact identical entity rows while preserving distinct chunk provenance
        deduped_items: list[dict[str, Any]] = []
        seen_entity_keys: set[tuple[str, str | None]] = set()
        for item in entities:
            normalized = self._normalize_entity_item(label, item)
            k = (normalized["id"], normalized.get("source_chunk_id"))
            if k not in seen_entity_keys:
                seen_entity_keys.add(k)
                deduped_items.append(normalized)
        cypher = BATCH_MERGE_ENTITY_QUERIES[label]

        try:
            with self._connection.session() as session:
                records = session.execute_write(
                    self._execute_read, cypher, {"items": deduped_items},
                )
        except Neo4jError as exc:
            logger.error("Batch %s upsert failed: %s", label, exc)
            raise DatabaseWriteError(f"Batch {label} upsert failed.") from exc

        return len(records)

    def batch_link_relationships(
        self,
        relationship_type: str,
        links: list[dict[str, Any]],
    ) -> int:
        """
        Batch create canonical relationships of a specific type.

        Each item in ``links`` must contain keys:
        ``source_id``, ``target_id``, ``description``, ``source_chunk_id``.
        Optional keys: ``financial_period`` (on ``FUNDS``), ``supports`` and ``polarity`` (on ``SUPPORTED_BY``).
        """
        self._ensure_open()
        if not links:
            return 0

        rel_res = resolve_relationship_type(relationship_type)
        if rel_res.status == "legacy_alias":
            raise ValueError(
                f"Relationship type '{relationship_type}' is retired for writes; "
                f"use canonical '{rel_res.canonical_type}'."
            )
        if relationship_type not in ALL_RELATIONSHIP_TYPES:
            raise ValueError(f"Relationship type '{relationship_type}' is not recognized.")

        # Validate endpoints, labels, provenance, and prevent unsafe writes
        spec = RELATIONSHIP_DEFINITIONS[relationship_type]
        endpoint_where = self._build_endpoint_label_where_clause(relationship_type)
        unique_links: list[dict[str, Any]] = []
        seen_link_keys: set[tuple[str, str, str, str]] = set()
        supported_by_buckets: dict[tuple[str, str], dict[str, Any]] = {}

        for ln in links:
            src = self._validate_id(str(ln.get("source_id") or ""))
            tgt = self._validate_id(str(ln.get("target_id") or ""))
            if src == tgt:
                raise ValueError(
                    f"Self-loop {relationship_type} relationship on '{src}' is not permitted."
                )

            src_label = ln.get("source_label")
            tgt_label = ln.get("target_label")
            if src_label is not None or tgt_label is not None:
                s_lbl = str(src_label or "").strip()
                t_lbl = str(tgt_label or "").strip()
                if not s_lbl or not t_lbl:
                    raise ValueError(
                        f"{relationship_type} link supplying endpoint label metadata must provide both source_label and target_label."
                    )
                if (s_lbl, t_lbl) not in spec.allowed_pairs:
                    if (t_lbl, s_lbl) in spec.allowed_pairs:
                        raise ValueError(
                            f"REVERSED_RELATIONSHIP_DIRECTION: ({s_lbl} -[{relationship_type}]-> {t_lbl}) is reversed; "
                            f"allowed pairs: {sorted(spec.allowed_pairs)}."
                        )
                    raise ValueError(
                        f"INCOMPATIBLE_RELATIONSHIP_TYPES: ({s_lbl} -[{relationship_type}]-> {t_lbl}) is not permitted for {relationship_type}; "
                        f"allowed pairs: {sorted(spec.allowed_pairs)}."
                    )

            src_chunk_id = str(ln.get("source_chunk_id") or "").strip()
            desc = str(ln.get("description") or "").strip()
            if relationship_type in RELATIONSHIP_TYPES:
                if not src_chunk_id:
                    raise ValueError(
                        f"Domain relationship '{relationship_type}' requires non-empty source_chunk_id."
                    )
                if not desc:
                    raise ValueError(
                        f"Domain relationship '{relationship_type}' requires non-empty description/evidence quote."
                    )
                if relationship_type == "FUNDS":
                    violations = check_relationship_ontology_compatibility(
                        source_name=src,
                        source_type="Budget",
                        relationship_type="FUNDS",
                        target_name=tgt,
                        target_type=(str(tgt_label).strip() if tgt_label else "Project"),
                        evidence_quote=desc,
                    )
                    if violations:
                        raise ValueError("; ".join(violations))

            item: dict[str, Any] = dict(ln)
            item["source_id"] = src
            item["target_id"] = tgt
            item["source_chunk_id"] = src_chunk_id
            item["description"] = desc if desc else ln.get("description")
            raw_period = ln.get("financial_period")
            norm_period = str(raw_period).strip() if raw_period is not None and str(raw_period).strip() else None
            item["financial_period"] = norm_period
            item["period_record"] = (
                json.dumps(
                    {
                        "financial_period": norm_period,
                        "description": desc,
                        "source_chunk_id": src_chunk_id,
                    },
                    sort_keys=True,
                    ensure_ascii=False,
                )
                if norm_period is not None
                else None
            )

            if relationship_type == "SUPPORTED_BY":
                norm_supp, norm_pol = self._normalize_supported_by_stance(
                    supports=ln.get("supports"),
                    polarity=ln.get("polarity"),
                )
                pair_key = (src, tgt)
                bucket = supported_by_buckets.setdefault(
                    pair_key,
                    {
                        "source_id": src,
                        "target_id": tgt,
                        "description": desc or str(ln.get("description") or ""),
                        "source_chunk_id": src_chunk_id,
                        "source_chunk_ids": [],
                        "financial_period": None,
                        "period_record": None,
                        "non_missing_stances": [],
                        "observed_polarities": [],
                    },
                )
                if src_chunk_id and src_chunk_id not in bucket["source_chunk_ids"]:
                    bucket["source_chunk_ids"].append(src_chunk_id)
                if norm_pol not in bucket["observed_polarities"]:
                    bucket["observed_polarities"].append(norm_pol)
                if norm_pol != "missing":
                    bucket["non_missing_stances"].append((norm_supp, norm_pol))
                continue

            item["supports"] = None
            item["polarity"] = None
            item["stance_conflict"] = False
            item["observed_polarities"] = []

            lk = (src, tgt, src_chunk_id, norm_period or "")
            if lk not in seen_link_keys:
                seen_link_keys.add(lk)
                unique_links.append(item)

        if relationship_type == "SUPPORTED_BY":
            for pair_key, bucket in supported_by_buckets.items():
                non_missing = bucket["non_missing_stances"]
                distinct_non_missing = set(non_missing)
                if not distinct_non_missing:
                    agg_supp, agg_pol, conflict = None, "missing", False
                elif len(distinct_non_missing) == 1:
                    agg_supp, agg_pol = non_missing[0]
                    conflict = False
                else:
                    agg_supp, agg_pol, conflict = None, "uncertain", True
                unique_links.append(
                    {
                        "source_id": bucket["source_id"],
                        "target_id": bucket["target_id"],
                        "description": bucket["description"],
                        "source_chunk_id": bucket["source_chunk_id"],
                        "financial_period": None,
                        "period_record": None,
                        "supports": agg_supp,
                        "polarity": agg_pol,
                        "stance_conflict": conflict,
                        "observed_polarities": sorted(bucket["observed_polarities"]),
                    }
                )

        cypher = f"""
        UNWIND $items AS item
        MATCH (source {{id: item.source_id}})
        MATCH (target {{id: item.target_id}})
        {endpoint_where}
        MERGE (source)-[r:{relationship_type}]->(target)
        SET
            r.description = COALESCE(r.description, item.description),
            r.source_chunk_id = COALESCE(r.source_chunk_id, item.source_chunk_id)
        WITH r, item
        FOREACH (_ IN CASE WHEN item.source_chunk_id IS NOT NULL AND item.source_chunk_id <> '' AND NOT item.source_chunk_id IN COALESCE(r.source_chunk_ids, CASE WHEN r.source_chunk_id IS NOT NULL THEN [r.source_chunk_id] ELSE [] END) THEN [1] ELSE [] END |
            SET r.source_chunk_ids = COALESCE(r.source_chunk_ids, CASE WHEN r.source_chunk_id IS NOT NULL THEN [r.source_chunk_id] ELSE [] END) + [item.source_chunk_id]
        )
        FOREACH (_ IN CASE WHEN item.financial_period IS NOT NULL THEN [1] ELSE [] END |
            SET r.financial_period = COALESCE(r.financial_period, item.financial_period),
                r.financial_periods = CASE
                    WHEN item.financial_period IN COALESCE(r.financial_periods, []) THEN r.financial_periods
                    ELSE COALESCE(r.financial_periods, []) + [item.financial_period]
                END,
                r.multi_period_aggregated = (size(CASE
                    WHEN item.financial_period IN COALESCE(r.financial_periods, []) THEN COALESCE(r.financial_periods, [])
                    ELSE COALESCE(r.financial_periods, []) + [item.financial_period]
                END) > 1)
        )
        FOREACH (_ IN CASE WHEN item.period_record IS NOT NULL THEN [1] ELSE [] END |
            SET r.financial_period_records = CASE
                WHEN item.period_record IN COALESCE(r.financial_period_records, []) THEN COALESCE(r.financial_period_records, [])
                ELSE COALESCE(r.financial_period_records, []) + [item.period_record]
            END
        )
        FOREACH (_ IN CASE WHEN '{relationship_type}' = 'SUPPORTED_BY' THEN [1] ELSE [] END |
            SET r.observed_polarities = [p IN (
                    COALESCE(r.observed_polarities, []) +
                    [x IN COALESCE(item.observed_polarities, CASE WHEN item.polarity IS NOT NULL THEN [item.polarity] ELSE [] END)
                     WHERE NOT x IN COALESCE(r.observed_polarities, [])]
                )],
                r.stance_conflict = CASE
                    WHEN COALESCE(r.stance_conflict, false) OR COALESCE(item.stance_conflict, false) THEN true
                    WHEN COALESCE(r.polarity, 'missing') IN ['supports', 'contradicts']
                         AND item.polarity IN ['supports', 'contradicts']
                         AND r.polarity <> item.polarity THEN true
                    ELSE false
                END,
                r.polarity = CASE
                    WHEN COALESCE(r.stance_conflict, false) OR COALESCE(item.stance_conflict, false) THEN 'uncertain'
                    WHEN COALESCE(r.polarity, 'missing') IN ['supports', 'contradicts']
                         AND item.polarity IN ['supports', 'contradicts']
                         AND r.polarity <> item.polarity THEN 'uncertain'
                    WHEN item.polarity = 'missing' AND r.polarity IS NOT NULL THEN r.polarity
                    WHEN COALESCE(r.polarity, 'missing') = 'missing' THEN item.polarity
                    ELSE r.polarity
                END,
                r.supports = CASE
                    WHEN COALESCE(r.stance_conflict, false) OR COALESCE(item.stance_conflict, false) THEN null
                    WHEN COALESCE(r.polarity, 'missing') IN ['supports', 'contradicts']
                         AND item.polarity IN ['supports', 'contradicts']
                         AND r.polarity <> item.polarity THEN null
                    WHEN item.polarity = 'missing' AND r.polarity IS NOT NULL THEN r.supports
                    WHEN COALESCE(r.polarity, 'missing') = 'missing' THEN item.supports
                    ELSE r.supports
                END
        )
        RETURN type(r) AS relationship_type
        """
        try:
            with self._connection.session() as session:
                records = session.execute_write(
                    self._execute_read, cypher, {"items": unique_links},
                )
        except Neo4jError as exc:
            logger.error("Batch relationship linking failed: %s", exc)
            raise DatabaseWriteError("Batch relationship linking failed.") from exc

        return len(records)

    def batch_upsert_claims(self, claims: list[dict[str, Any]]) -> int:
        """Batch upsert Claim nodes while preserving multi-source provenance lists."""
        self._ensure_open()
        if not claims:
            return 0

        deduped_claims: list[dict[str, Any]] = []
        seen_claim_keys: set[tuple[str, str]] = set()
        for clm in claims:
            ck = (str(clm.get("id") or ""), str(clm.get("source_chunk_id") or ""))
            if ck not in seen_claim_keys:
                seen_claim_keys.add(ck)
                deduped_claims.append(clm)

        cypher = """
        UNWIND $items AS item
        MERGE (n:Claim {id: item.id})
        SET
            n.statement = item.statement,
            n.subject_entity_id = item.subject_entity_id,
            n.source_chunk_id = COALESCE(n.source_chunk_id, item.source_chunk_id),
            n.confidence = item.confidence
        WITH n, item
        FOREACH (_ IN CASE WHEN item.source_chunk_id IS NOT NULL AND NOT item.source_chunk_id IN COALESCE(n.source_chunk_ids, CASE WHEN n.source_chunk_id IS NOT NULL THEN [n.source_chunk_id] ELSE [] END) THEN [1] ELSE [] END |
            SET n.source_chunk_ids = COALESCE(n.source_chunk_ids, CASE WHEN n.source_chunk_id IS NOT NULL THEN [n.source_chunk_id] ELSE [] END) + [item.source_chunk_id]
        )
        RETURN n.id AS node_id
        """
        try:
            with self._connection.session() as session:
                records = session.execute_write(
                    self._execute_read, cypher, {"items": deduped_claims},
                )
        except Neo4jError as exc:
            logger.error("Batch Claim upsert failed: %s", exc)
            raise DatabaseWriteError("Batch Claim upsert failed.") from exc

        return len(records)

    def batch_upsert_evidence(self, evidence: list[dict[str, Any]]) -> int:
        """Batch upsert Evidence nodes."""
        self._ensure_open()
        if not evidence:
            return 0
        
        cypher = """
        UNWIND $items AS item
        MERGE (n:Evidence {id: item.id})
        SET
            n.claim_id = item.claim_id,
            n.chunk_id = item.chunk_id,
            n.text = item.text,
            n.supports = item.supports
        RETURN n.id AS node_id
        """
        try:
            with self._connection.session() as session:
                records = session.execute_write(
                    self._execute_read, cypher, {"items": evidence},
                )
        except Neo4jError as exc:
            logger.error("Batch Evidence upsert failed: %s", exc)
            raise DatabaseWriteError("Batch Evidence upsert failed.") from exc

        return len(records)


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def create_repository(settings: Settings) -> KnowledgeGraphRepository:
    """
    Create a Project Oracle knowledge-graph repository
    with a verified Neo4j connection.

    Args:
        settings: Application configuration containing Neo4j credentials.
    """
    connection = create_neo4j_connection(settings)
    return KnowledgeGraphRepository(connection, owns_connection=True)