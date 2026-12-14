"""
AuraDB Free Capacity Guard, Logical Usage Estimator, and Ingestion Lock (Parts B2, B11).

Official Neo4j AuraDB Free tier limits (verified against neo4j.com):
- 200,000 nodes
- 400,000 relationships
- 1 GB physical storage (1,073,741,824 bytes)

Physical disk store bytes are NOT exposed via Cypher/Bolt JMX on AuraDB Free
(`CALL dbms.queryJmx` returns 0 MBeans; `SHOW DATABASES` omits `storeSize`), so this
module explicitly separates exact node/relationship counts and logical payload
estimates from unavailable physical disk metrics without pretending node counts
prove physical disk capacity.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
import logging
import os
from pathlib import Path
import threading
from typing import Any, Iterator, Mapping, Sequence

from src.config.settings import Settings
from src.extraction.ontology import ENTITY_TYPES
from src.knowledge_graph.connection import Neo4jConnection

_DOMAIN_LABELS_PREDICATE = " OR ".join(f"e:{lbl}" for lbl in ENTITY_TYPES)

logger = logging.getLogger(__name__)

_PROCESS_WRITE_LOCK = threading.RLock()


@contextmanager
def acquire_ingestion_lock(lock_path: Path | str | None = None) -> Iterator[None]:
    """
    Serialize corpus capacity checks and ingestion writes across threads and
    processes so concurrent writers cannot bypass AuraDB budget guards.
    """
    target_path = Path(lock_path) if lock_path else Path(".oracle_ingestion.lock")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with _PROCESS_WRITE_LOCK:
        fh = target_path.open("a+b")
        locked_os = False
        try:
            try:
                if os.name == "nt":
                    import msvcrt

                    fh.seek(0)
                    msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
                    locked_os = True
                else:  # pragma: no cover - POSIX branch
                    import fcntl

                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                    locked_os = True
            except OSError as exc:
                logger.warning("OS file lock fallback (%s); holding process RLock.", exc)
            yield
        finally:
            if locked_os:
                try:
                    if os.name == "nt":
                        import msvcrt

                        fh.seek(0)
                        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                    else:  # pragma: no cover
                        import fcntl

                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
            fh.close()


@dataclass(frozen=True, slots=True)
class AuraDBUsageSnapshot:
    database: str
    total_nodes: int
    total_relationships: int
    label_counts: dict[str, int]
    chunk_count: int
    total_chunk_chars: int
    total_embedding_floats: int
    estimated_logical_bytes: int
    estimated_index_overhead_bytes: int
    physical_storage_bytes: int | None = None
    physical_storage_available: bool = False
    physical_storage_note: str = (
        "Physical store size is not exposed through the Neo4j Bolt driver on AuraDB Free "
        "(must be inspected manually in the Neo4j Aura Console)."
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CapacityCheckDecision:
    status: str  # "approved" | "review_required" | "blocked"
    safe_to_proceed: bool
    reasons: tuple[str, ...]
    warnings: tuple[str, ...]
    current_nodes: int
    current_relationships: int
    net_new_nodes: int
    net_new_relationships: int
    reused_nodes_count: int
    reused_relationships_count: int
    projected_nodes: int
    projected_relationships: int
    node_budget_limit: int
    relationship_budget_limit: int
    projected_node_utilization: float
    projected_relationship_utilization: float
    estimated_batch_logical_bytes: int
    projected_logical_storage_bytes: int
    storage_budget_bytes: int
    physical_storage_status: str = "unavailable_via_driver"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AuraDBCapacityGuard:
    """Evaluates live AuraDB utilization + projected unique graph growth before commits."""

    def __init__(
        self,
        *,
        max_nodes_quota: int = 200_000,
        max_relationships_quota: int = 400_000,
        max_storage_bytes: int = 1_073_741_824,
        budget_utilization: float = 0.70,
        max_batch_chunks: int = 50,
        max_projected_batch_growth_nodes: int = 2000,
        unknown_storage_policy: str = "warn",
    ) -> None:
        self.max_nodes_quota = int(max_nodes_quota)
        self.max_relationships_quota = int(max_relationships_quota)
        self.max_storage_bytes = int(max_storage_bytes)
        self.budget_utilization = float(budget_utilization)
        self.max_batch_chunks = int(max_batch_chunks)
        self.max_projected_batch_growth_nodes = int(max_projected_batch_growth_nodes)
        self.unknown_storage_policy = (unknown_storage_policy or "warn").strip().lower()

    @classmethod
    def from_settings(cls, settings: Settings) -> "AuraDBCapacityGuard":
        return cls(
            max_nodes_quota=settings.auradb_max_nodes_quota,
            max_relationships_quota=settings.auradb_max_relationships_quota,
            max_storage_bytes=settings.auradb_max_storage_bytes,
            budget_utilization=settings.capacity_budget_utilization,
            max_batch_chunks=settings.capacity_max_batch_chunks,
            max_projected_batch_growth_nodes=settings.capacity_max_projected_batch_growth_nodes,
            unknown_storage_policy=settings.capacity_unknown_storage_policy,
        )

    def inspect_current_usage(self, connection: Neo4jConnection) -> AuraDBUsageSnapshot:
        """Read exact node/relationship counts and logical payload totals from AuraDB (read-only)."""
        counts_cypher = """
        CALL () { MATCH (n) RETURN count(n) AS total_nodes }
        CALL () { MATCH ()-[r]->() RETURN count(r) AS total_rels }
        CALL () {
            MATCH (c:Chunk)
            RETURN
                count(c) AS chunk_count,
                sum(coalesce(size(c.text), 0)) AS chunk_chars,
                sum(CASE WHEN c.embedding IS NOT NULL THEN size(c.embedding) ELSE 0 END) AS emb_floats
        }
        CALL () {
            MATCH (ev:Evidence)
            RETURN sum(coalesce(size(ev.text), 0)) AS ev_chars
        }
        CALL () {
            MATCH (cl:Claim)
            RETURN sum(coalesce(size(cl.statement), 0)) AS cl_chars
        }
        CALL () {{
            MATCH (e)
            WHERE {_DOMAIN_LABELS_PREDICATE}
            RETURN sum(coalesce(size(e.name), 0) + coalesce(size(e.description), 0)) AS ent_chars
        }}
        RETURN total_nodes, total_rels, chunk_count, chunk_chars, emb_floats, ev_chars, cl_chars, ent_chars
        """
        counts_cypher = counts_cypher.strip()
        labels_cypher = """
        CALL db.labels() YIELD label
        CALL (label) {
            MATCH (n) WHERE label IN labels(n)
            RETURN count(n) AS cnt
        }
        RETURN label, cnt ORDER BY label
        """
        with connection.read_session() as sess:
            row = dict(sess.execute_read(lambda tx: tx.run(counts_cypher).single()) or {})
            lbl_rows = sess.execute_read(lambda tx: tx.run(labels_cypher).data())

        label_counts = {str(r["label"]): int(r["cnt"] or 0) for r in lbl_rows}
        chunk_chars = int(row.get("chunk_chars") or 0)
        ev_chars = int(row.get("ev_chars") or 0)
        cl_chars = int(row.get("cl_chars") or 0)
        ent_chars = int(row.get("ent_chars") or 0)
        emb_floats = int(row.get("emb_floats") or 0)
        total_nodes = int(row.get("total_nodes") or 0)
        total_rels = int(row.get("total_rels") or 0)

        # Conservative logical payload estimate (UTF-8 text + 4B/float vector + Neo4j record/HNSW index estimate)
        logical_payload = (chunk_chars + ev_chars + cl_chars + ent_chars) + (emb_floats * 4) + (total_nodes * 128) + (total_rels * 64)
        # Approximate HNSW binary-quantized vector + fulltext + B-tree index footprint (~3x logical chunk/vector bytes)
        index_est = (emb_floats * 4) + chunk_chars + (total_nodes * 64)

        return AuraDBUsageSnapshot(
            database=connection.database,
            total_nodes=total_nodes,
            total_relationships=total_rels,
            label_counts=label_counts,
            chunk_count=int(row.get("chunk_count") or 0),
            total_chunk_chars=chunk_chars,
            total_embedding_floats=emb_floats,
            estimated_logical_bytes=logical_payload,
            estimated_index_overhead_bytes=index_est,
            physical_storage_bytes=None,
            physical_storage_available=False,
        )

    def _find_existing_node_ids(self, connection: Neo4jConnection, candidate_ids: Sequence[str]) -> set[str]:
        unique_ids = sorted({str(x).strip() for x in candidate_ids if str(x).strip()})
        if not unique_ids:
            return set()
        cypher = "MATCH (n) WHERE n.id IN $ids RETURN collect(DISTINCT n.id) AS existing_ids"
        with connection.read_session() as sess:
            row = sess.execute_read(lambda tx: tx.run(cypher, ids=unique_ids).single())
        return set(row["existing_ids"] or []) if row else set()

    def _find_existing_rel_count(
        self,
        connection: Neo4jConnection,
        rel_triples: Sequence[tuple[str, str, str]],
    ) -> int:
        unique_triples = sorted(set(rel_triples))
        if not unique_triples:
            return 0
        payload = [{"s": s, "t": t, "rt": rt} for s, rt, t in unique_triples]
        cypher = """
        UNWIND $items AS item
        MATCH (a {id: item.s})-[r]->(b {id: item.t})
        WHERE type(r) = item.rt
        RETURN count(*) AS reused_count
        """
        with connection.read_session() as sess:
            row = sess.execute_read(lambda tx: tx.run(cypher, items=payload).single())
        return int(row["reused_count"] or 0) if row else 0

    def evaluate_batch_capacity(
        self,
        *,
        usage: AuraDBUsageSnapshot,
        candidate_node_ids: Sequence[str],
        candidate_relationships: Sequence[tuple[str, str, str]],
        batch_chunks_count: int,
        batch_text_chars: int,
        batch_embedding_floats: int,
        existing_node_ids: set[str] | None = None,
        reused_relationships_count: int | None = None,
        connection: Neo4jConnection | None = None,
    ) -> CapacityCheckDecision:
        """
        Conservatively evaluate batch capacity using validated extraction counts & existing DB reuse.
        """
        unique_node_ids = {str(x).strip() for x in candidate_node_ids if str(x).strip()}
        unique_rels = set(candidate_relationships)

        if existing_node_ids is None:
            existing_node_ids = (
                self._find_existing_node_ids(connection, list(unique_node_ids)) if connection is not None else set()
            )
        reused_nodes = len(unique_node_ids & existing_node_ids)
        net_new_nodes = max(0, len(unique_node_ids) - reused_nodes)

        if reused_relationships_count is None:
            reused_rels = (
                self._find_existing_rel_count(connection, list(unique_rels)) if connection is not None else 0
            )
        else:
            reused_rels = min(int(reused_relationships_count), len(unique_rels))
        net_new_rels = max(0, len(unique_rels) - reused_rels)

        node_budget = int(self.max_nodes_quota * self.budget_utilization)
        rel_budget = int(self.max_relationships_quota * self.budget_utilization)
        storage_budget = int(self.max_storage_bytes * self.budget_utilization)

        projected_nodes = usage.total_nodes + net_new_nodes
        projected_rels = usage.total_relationships + net_new_rels
        node_util = round(projected_nodes / max(self.max_nodes_quota, 1), 6)
        rel_util = round(projected_rels / max(self.max_relationships_quota, 1), 6)

        batch_logical_bytes = int(batch_text_chars + (batch_embedding_floats * 4) + (net_new_nodes * 128) + (net_new_rels * 64))
        projected_logical = usage.estimated_logical_bytes + batch_logical_bytes

        reasons: list[str] = []
        warnings: list[str] = []

        if batch_chunks_count > self.max_batch_chunks:
            reasons.append(
                f"BATCH_CHUNK_LIMIT_EXCEEDED: batch has {batch_chunks_count} chunks (> max {self.max_batch_chunks})."
            )
        if net_new_nodes > self.max_projected_batch_growth_nodes:
            reasons.append(
                f"BATCH_GROWTH_LIMIT_EXCEEDED: projected +{net_new_nodes} new nodes (> max {self.max_projected_batch_growth_nodes})."
            )
        if projected_nodes > node_budget:
            reasons.append(
                f"NODE_BUDGET_EXCEEDED: projected {projected_nodes} nodes > {self.budget_utilization:.0%} budget ({node_budget})."
            )
        if projected_rels > rel_budget:
            reasons.append(
                f"RELATIONSHIP_BUDGET_EXCEEDED: projected {projected_rels} rels > {self.budget_utilization:.0%} budget ({rel_budget})."
            )
        if projected_logical > storage_budget:
            reasons.append(
                f"LOGICAL_STORAGE_BUDGET_EXCEEDED: projected logical {projected_logical} B > {storage_budget} B."
            )

        if not usage.physical_storage_available:
            phys_msg = (
                "PHYSICAL_STORAGE_UNKNOWN_VIA_DRIVER: node/relationship counts fit quota, "
                "but actual Neo4j AuraDB Free physical disk consumption cannot be verified over Bolt."
            )
            if self.unknown_storage_policy == "block":
                reasons.append(phys_msg)
            else:
                warnings.append(phys_msg)

        if reasons:
            status = "blocked"
            safe = False
        elif warnings:
            status = "review_required" if self.unknown_storage_policy == "block" else "approved"
            safe = self.unknown_storage_policy != "block"
        else:
            status = "approved"
            safe = True

        return CapacityCheckDecision(
            status=status,
            safe_to_proceed=safe,
            reasons=tuple(reasons),
            warnings=tuple(warnings),
            current_nodes=usage.total_nodes,
            current_relationships=usage.total_relationships,
            net_new_nodes=net_new_nodes,
            net_new_relationships=net_new_rels,
            reused_nodes_count=reused_nodes,
            reused_relationships_count=reused_rels,
            projected_nodes=projected_nodes,
            projected_relationships=projected_rels,
            node_budget_limit=node_budget,
            relationship_budget_limit=rel_budget,
            projected_node_utilization=node_util,
            projected_relationship_utilization=rel_util,
            estimated_batch_logical_bytes=batch_logical_bytes,
            projected_logical_storage_bytes=projected_logical,
            storage_budget_bytes=storage_budget,
            physical_storage_status="available" if usage.physical_storage_available else "unavailable_via_driver",
        )
