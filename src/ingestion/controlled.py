"""
Controlled Knowledge Graph Ingestion & Backend Read Service (Stage 7).

Enables deterministic dry-run validation and strictly gated, provenance-preserving
ingestion from reviewed fixture datasets without requiring a live LLM server.
Also provides read-only backend query methods ready for future FastAPI integration.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
import json
import logging
import math
from pathlib import Path
from typing import Any, Sequence

from src.embeddings.embedder import EmbeddingError, EmbeddingModel
from src.extraction.fixture_provider import FixtureReplayEntry, FixtureReplayLLMProvider
from src.extraction.ontology import ALL_NODE_LABELS, ENTITY_TYPES, QualityGateStatus
from src.extraction.pipeline import ExtractionPipeline
from src.knowledge_graph.connection import DatabaseHealthStatus, Neo4jConnection
from src.knowledge_graph.repository import KnowledgeGraphRepository
from src.models.document import DocumentChunk, EmbeddedChunk
from src.models.knowledge_graph import (
    Claim,
    Entity,
    Evidence,
    ExtractedRelationship,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ControlledChunkResult:
    """Per-chunk outcome produced during dry-run or controlled ingestion."""

    example_id: str
    document_id: str
    chunk_id: str
    page_number: int
    source_path: str
    source_origin: str
    is_synthetic: bool
    review_status: str
    quality_gate_status: str
    completeness_status: str
    safe_for_persistence: bool
    provenance_complete: bool
    accepted_entity_count: int
    accepted_relationship_count: int
    accepted_claim_count: int
    accepted_evidence_count: int
    quarantined_count: int
    embedding_dimension: int
    embedding_norm: float
    chunk_violations: tuple[str, ...]
    warnings: tuple[str, ...]
    quarantined_summaries: tuple[dict[str, Any], ...]


@dataclass(frozen=True, slots=True)
class DryRunIngestionReport:
    """
    Complete pre-write plan generated without mutating Neo4j.

    Separates real-document entries from synthetic scenarios and reports
    exact proposed node/relationship writes plus any quarantined items.
    """

    fixture_path: str
    provider_mode: str
    quality_gate_enforced: bool
    documents: tuple[dict[str, Any], ...]
    chunks: tuple[dict[str, Any], ...]
    chunk_results: tuple[ControlledChunkResult, ...]
    embeddings_verified: dict[str, Any]
    deduplicated_entities: tuple[dict[str, Any], ...]
    relationships: tuple[dict[str, Any], ...]
    claims: tuple[dict[str, Any], ...]
    evidence_records: tuple[dict[str, Any], ...]
    quarantined_records: tuple[dict[str, Any], ...]
    rejected_or_gated_chunks: tuple[str, ...]
    proposed_mutations: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ControlledWriteResult:
    """Result returned after an explicitly authorized controlled database write."""

    target_database: str
    dry_run_only: bool
    writes_executed: bool
    documents_written: int
    chunks_written: int
    entities_written: int
    relationships_written: int
    claims_written: int
    evidence_written: int


class ControlledIngestionService:
    """
    Coordinates fixture-seeded extraction, CPU embedding validation,
    Quality-Gate enforcement, dry-run planning, and authorization-gated writes.
    """

    def __init__(
        self,
        embedder: EmbeddingModel,
        fixture_provider: FixtureReplayLLMProvider,
        *,
        enforce_quality_gate: bool = True,
    ) -> None:
        if not getattr(fixture_provider, "is_deterministic_fixture_provider", False):
            raise TypeError(
                "ControlledIngestionService requires a FixtureReplayLLMProvider."
            )
        if not enforce_quality_gate:
            raise ValueError(
                "Quality-gate enforcement cannot be disabled in ControlledIngestionService."
            )
        self._embedder = embedder
        self._provider = fixture_provider
        self._pipeline = ExtractionPipeline(
            fixture_provider,
            enforce_quality_gate=True,
            reject_on_review_required=True,
            enable_segmentation_fallback=False,
            enable_conditional_recovery=False,
        )

    def _prepare_chunks_from_entries(
        self,
        entries: Sequence[FixtureReplayEntry],
    ) -> list[tuple[FixtureReplayEntry, DocumentChunk]]:
        paired: list[tuple[FixtureReplayEntry, DocumentChunk]] = []
        seen_chunk_ids: set[str] = set()
        for idx, entry in enumerate(entries):
            doc_id = entry.document_id or f"DOC-FIXTURE-{entry.text_sha256[:12]}"
            chunk_id = entry.chunk_id or f"{doc_id}-P01-C{idx:04d}"
            if chunk_id in seen_chunk_ids:
                raise ValueError(f"Duplicate chunk_id detected in fixture set: {chunk_id}")
            seen_chunk_ids.add(chunk_id)

            chunk = DocumentChunk(
                chunk_id=chunk_id,
                document_id=doc_id,
                source_path=entry.source_path or f"fixture://{entry.example_id}",
                page_number=entry.page_number if entry.page_number is not None else 1,
                chunk_index=idx,
                text=entry.source_text,
            )
            paired.append((entry, chunk))
        return paired

    def _verify_embeddings(
        self,
        embedded_chunks: Sequence[EmbeddedChunk],
    ) -> dict[str, Any]:
        expected_dim = self._embedder.dimension
        norms: list[float] = []
        for ec in embedded_chunks:
            vec = ec.embedding
            if len(vec) != expected_dim:
                raise EmbeddingError(
                    f"Chunk {ec.chunk.chunk_id} produced dimension {len(vec)}, expected {expected_dim}."
                )
            if not all(math.isfinite(v) for v in vec):
                raise EmbeddingError(
                    f"Chunk {ec.chunk.chunk_id} produced non-finite embedding values."
                )
            norm = math.sqrt(sum(v * v for v in vec))
            if not math.isfinite(norm) or norm == 0.0:
                raise EmbeddingError(
                    f"Chunk {ec.chunk.chunk_id} produced zero/non-finite norm."
                )
            norms.append(norm)

        return {
            "count": len(embedded_chunks),
            "expected_dimension": expected_dim,
            "all_expected_dimension": True,
            "all_finite": True,
            "min_l2_norm": round(min(norms), 6) if norms else 0.0,
            "max_l2_norm": round(max(norms), 6) if norms else 0.0,
        }

    def prepare_dry_run(
        self,
        *,
        example_ids: Sequence[str] | None = None,
        include_synthetic: bool = True,
    ) -> tuple[DryRunIngestionReport, dict[str, Any]]:
        """
        Execute embeddings + Stage 5.1 Quality-Gate extraction completely in memory
        without performing any Neo4j writes.

        Returns ``(DryRunIngestionReport, prepared_write_bundle)``.
        """
        entries = list(self._provider.entries)
        if not include_synthetic:
            entries = [e for e in entries if not e.is_synthetic]
        if example_ids is not None:
            wanted = set(example_ids)
            entries = [e for e in entries if e.example_id in wanted]
            missing = wanted - {e.example_id for e in entries}
            if missing:
                raise ValueError(f"Requested fixture example_ids not found: {sorted(missing)}")

        if not entries:
            raise ValueError("No matching fixture entries available for controlled ingestion.")

        paired = self._prepare_chunks_from_entries(entries)
        chunks = [c for _, c in paired]

        embedded_chunks = self._embedder.embed_chunks(chunks)
        if len(embedded_chunks) != len(chunks):
            raise EmbeddingError(
                f"Expected {len(chunks)} embedded chunks, received {len(embedded_chunks)}."
            )
        emb_summary = self._verify_embeddings(embedded_chunks)

        # Group document metadata (preserving real vs synthetic distinction)
        docs_by_id: dict[str, dict[str, Any]] = {}
        chunk_records: list[dict[str, Any]] = []
        chunk_results: list[ControlledChunkResult] = []
        accepted_entities: list[Entity] = []
        accepted_relationships: list[ExtractedRelationship] = []
        accepted_claims: list[Claim] = []
        accepted_evidence: list[Evidence] = []
        quarantined_all: list[dict[str, Any]] = []
        gated_chunks: list[str] = []

        for (entry, chunk), e_chunk in zip(paired, embedded_chunks):
            if chunk.document_id not in docs_by_id:
                docs_by_id[chunk.document_id] = {
                    "id": chunk.document_id,
                    "title": (
                        Path(entry.source_path).stem
                        if entry.source_origin == "real_document"
                        else f"Synthetic Scenario Bundle ({chunk.document_id})"
                    ),
                    "source": entry.source_path,
                    "document_type": (
                        "pdf_fixture_controlled"
                        if entry.source_origin == "real_document"
                        else "synthetic_test_scenario"
                    ),
                    "publication_date": None,
                    "source_origin": entry.source_origin,
                    "is_synthetic": entry.is_synthetic,
                }

            extracted = self._pipeline.extract_from_chunk(chunk, raise_on_error=True)
            gate = self._pipeline.last_quality_gate_decision
            prov = self._pipeline.last_provenance_report
            assert gate is not None and prov is not None

            for q in gate.quarantined_records:
                quarantined_all.append(
                    {
                        "example_id": entry.example_id,
                        "chunk_id": chunk.chunk_id,
                        "record_kind": q.record_kind,
                        "summary": q.summary,
                        "reasons": list(q.reasons),
                    }
                )

            if not gate.safe_for_persistence:
                gated_chunks.append(chunk.chunk_id)
            else:
                accepted_entities.extend(extracted["entities"])
                accepted_relationships.extend(extracted["relationships"])
                accepted_claims.extend(extracted["claims"])
                accepted_evidence.extend(extracted["evidence"])

            vec_norm = math.sqrt(sum(v * v for v in e_chunk.embedding))
            chunk_results.append(
                ControlledChunkResult(
                    example_id=entry.example_id,
                    document_id=chunk.document_id,
                    chunk_id=chunk.chunk_id,
                    page_number=chunk.page_number,
                    source_path=chunk.source_path,
                    source_origin=entry.source_origin,
                    is_synthetic=entry.is_synthetic,
                    review_status=entry.review_status,
                    quality_gate_status=gate.status.value,
                    completeness_status=gate.completeness_status.value,
                    safe_for_persistence=gate.safe_for_persistence,
                    provenance_complete=prov.provenance_complete,
                    accepted_entity_count=len(extracted["entities"]),
                    accepted_relationship_count=len(extracted["relationships"]),
                    accepted_claim_count=len(extracted["claims"]),
                    accepted_evidence_count=len(extracted["evidence"]),
                    quarantined_count=len(gate.quarantined_records),
                    embedding_dimension=len(e_chunk.embedding),
                    embedding_norm=round(vec_norm, 6),
                    chunk_violations=gate.chunk_violations,
                    warnings=gate.warnings,
                    quarantined_summaries=tuple(
                        {
                            "record_kind": q.record_kind,
                            "summary": q.summary,
                            "reasons": list(q.reasons),
                        }
                        for q in gate.quarantined_records
                    ),
                )
            )
            chunk_records.append(
                {
                    "id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "page": chunk.page_number,
                    "chunk_index": chunk.chunk_index,
                    "source_path": chunk.source_path,
                    "char_length": len(chunk.text),
                    "embedding_dimension": len(e_chunk.embedding),
                    "source_origin": entry.source_origin,
                    "quality_gate_status": gate.status.value,
                }
            )

        # Entity deduplication preview (Neo4j merges by unique id ENT-...)
        unique_entities_by_id: dict[str, dict[str, Any]] = {}
        mention_pairs: list[tuple[str, str]] = []
        entities_by_label_counts: dict[str, set[str]] = defaultdict(set)
        for ent in accepted_entities:
            mention_pairs.append((ent.source_chunk_id, ent.entity_id))
            entities_by_label_counts[ent.label].add(ent.entity_id)
            if ent.entity_id not in unique_entities_by_id:
                unique_entities_by_id[ent.entity_id] = {
                    "id": ent.entity_id,
                    "label": ent.label,
                    "name": ent.name,
                    "entity_type": ent.entity_type,
                    "source_chunk_ids": [ent.source_chunk_id],
                }
            else:
                unique_entities_by_id[ent.entity_id]["source_chunk_ids"].append(
                    ent.source_chunk_id
                )

        # Relationship deduplication summary & directionality check
        entity_lookup = set(unique_entities_by_id.keys())
        rels_by_type_counts: dict[str, int] = defaultdict(int)
        rel_dicts: list[dict[str, Any]] = []
        seen_rel_triples: set[tuple[str, str, str]] = set()
        for rel in accepted_relationships:
            if rel.source_entity_id not in entity_lookup or rel.target_entity_id not in entity_lookup:
                raise ValueError(
                    f"Dangling relationship endpoint detected: {rel.source_entity_id} -> {rel.target_entity_id}"
                )
            triple = (rel.source_entity_id, rel.relationship_type, rel.target_entity_id)
            if triple in seen_rel_triples:
                continue
            seen_rel_triples.add(triple)
            rels_by_type_counts[rel.relationship_type] += 1
            rel_dicts.append(
                {
                    "source_entity_id": rel.source_entity_id,
                    "relationship_type": rel.relationship_type,
                    "target_entity_id": rel.target_entity_id,
                    "source_chunk_id": rel.source_chunk_id,
                    "evidence_quote": rel.description,
                }
            )

        claim_dicts = [
            {
                "id": c.claim_id,
                "statement": c.statement,
                "subject_entity_id": c.subject_entity_id,
                "source_chunk_id": c.source_chunk_id,
                "confidence": c.confidence,
            }
            for c in accepted_claims
        ]
        evidence_dicts = [
            {
                "id": ev.evidence_id,
                "claim_id": ev.claim_id,
                "chunk_id": ev.chunk_id,
                "text": ev.text,
                "supports": ev.supports,
            }
            for ev in accepted_evidence
        ]

        proposed_mutations = {
            "documents_merge_count": len(docs_by_id),
            "chunks_merge_count": len(embedded_chunks),
            "contains_links_count": len(embedded_chunks),
            "raw_entity_mentions_count": len(accepted_entities),
            "unique_entities_merge_count": len(unique_entities_by_id),
            "entities_by_label": {
                lbl: len(ids) for lbl, ids in sorted(entities_by_label_counts.items())
            },
            "domain_relationships_count": len(rel_dicts),
            "relationships_by_type": dict(sorted(rels_by_type_counts.items())),
            "claims_merge_count": len(claim_dicts),
            "evidence_merge_count": len(evidence_dicts),
            "mentions_links_count": len(mention_pairs),
            "supported_by_links_count": len(evidence_dicts),
            "derived_from_links_count": len(evidence_dicts),
            "about_links_count": len(claim_dicts),
        }

        report = DryRunIngestionReport(
            fixture_path=str(self._provider.fixture_path),
            provider_mode="fixture_replay",
            quality_gate_enforced=True,
            documents=tuple(docs_by_id.values()),
            chunks=tuple(chunk_records),
            chunk_results=tuple(chunk_results),
            embeddings_verified=emb_summary,
            deduplicated_entities=tuple(unique_entities_by_id.values()),
            relationships=tuple(rel_dicts),
            claims=tuple(claim_dicts),
            evidence_records=tuple(evidence_dicts),
            quarantined_records=tuple(quarantined_all),
            rejected_or_gated_chunks=tuple(gated_chunks),
            proposed_mutations=proposed_mutations,
        )

        write_bundle = {
            "documents": list(docs_by_id.values()),
            "embedded_chunks": embedded_chunks,
            "entities": accepted_entities,
            "relationships": accepted_relationships,
            "claims": accepted_claims,
            "evidence": accepted_evidence,
        }
        return report, write_bundle

    def execute_controlled_write(
        self,
        *,
        connection: Neo4jConnection,
        repository: KnowledgeGraphRepository,
        expected_database: str,
        allow_writes: bool = False,
        example_ids: Sequence[str] | None = None,
        include_synthetic: bool = True,
    ) -> ControlledWriteResult:
        """
        Execute controlled, idempotent writes ONLY when ``allow_writes=True`` AND
        ``connection.database == expected_database``.

        Refuses to proceed if ``allow_writes`` is False or target database mismatches.
        """
        if not allow_writes:
            raise PermissionError(
                "Controlled Neo4j write blocked: allow_writes=False. Run prepare_dry_run() or obtain explicit authorization."
            )
        if not expected_database or not expected_database.strip():
            raise ValueError("expected_database must be a non-empty database name.")
        if connection.database != expected_database.strip():
            raise ValueError(
                f"Target database mismatch: connection targets {connection.database!r}, "
                f"expected isolated/approved database {expected_database!r}."
            )

        report, bundle = self.prepare_dry_run(
            example_ids=example_ids,
            include_synthetic=include_synthetic,
        )

        # Upsert Documents
        for doc_meta in bundle["documents"]:
            repository.upsert_document(
                node_id=doc_meta["id"],
                title=doc_meta["title"],
                source=doc_meta["source"],
                document_type=doc_meta["document_type"],
                publication_date=doc_meta["publication_date"],
            )

        # Upsert Chunks + 384-D Embeddings
        chunk_dicts = [
            {
                "id": ec.chunk.chunk_id,
                "text": ec.chunk.text,
                "page": ec.chunk.page_number,
                "chunk_index": ec.chunk.chunk_index,
                "source_path": str(ec.chunk.source_path),
                "document_id": ec.chunk.document_id,
                "embedding": list(ec.embedding),
            }
            for ec in bundle["embedded_chunks"]
        ]
        repository.batch_upsert_chunks(chunk_dicts)
        repository.batch_link_document_chunks(
            [
                {"document_id": ec.chunk.document_id, "chunk_id": ec.chunk.chunk_id}
                for ec in bundle["embedded_chunks"]
            ]
        )

        # Entities by label
        entities_by_label: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for ent in bundle["entities"]:
            entities_by_label[ent.label].append(
                {
                    "id": ent.entity_id,
                    "name": ent.name,
                    "entity_type": ent.entity_type,
                    "description": ent.description,
                    "source_chunk_id": ent.source_chunk_id,
                }
            )
        for lbl, items in entities_by_label.items():
            repository.batch_upsert_entities(lbl, items)

        # Domain relationships
        rels_by_type: dict[str, list[dict[str, str]]] = defaultdict(list)
        for rel in bundle["relationships"]:
            rels_by_type[rel.relationship_type].append(
                {
                    "source_id": rel.source_entity_id,
                    "target_id": rel.target_entity_id,
                    "description": rel.description,
                    "source_chunk_id": rel.source_chunk_id,
                }
            )
        for r_type, items in rels_by_type.items():
            repository.batch_link_relationships(r_type, items)

        # Claims & Evidence
        repository.batch_upsert_claims(list(report.claims))
        repository.batch_upsert_evidence(list(report.evidence_records))

        # Provenance links
        repository.batch_link_relationships(
            "SUPPORTED_BY",
            [
                {
                    "source_id": ev.claim_id,
                    "target_id": ev.evidence_id,
                    "description": (
                        "Supports claim"
                        if ev.supports is True
                        else ("Contradicts claim" if ev.supports is False else "Unstated relation to claim")
                    ),
                    "source_chunk_id": ev.chunk_id,
                    "supports": ev.supports,
                    "polarity": (
                        "supports"
                        if ev.supports is True
                        else ("contradicts" if ev.supports is False else "missing")
                    ),
                }
                for ev in bundle["evidence"]
            ],
        )
        repository.batch_link_relationships(
            "DERIVED_FROM",
            [
                {
                    "source_id": ev.evidence_id,
                    "target_id": ev.chunk_id,
                    "description": "Derived from chunk",
                    "source_chunk_id": ev.chunk_id,
                }
                for ev in bundle["evidence"]
            ],
        )
        repository.batch_link_relationships(
            "ABOUT",
            [
                {
                    "source_id": c.claim_id,
                    "target_id": c.subject_entity_id,
                    "description": "Claim is about entity",
                    "source_chunk_id": c.source_chunk_id,
                }
                for c in bundle["claims"]
            ],
        )
        repository.batch_link_relationships(
            "MENTIONS",
            [
                {
                    "source_id": ent.source_chunk_id,
                    "target_id": ent.entity_id,
                    "description": "Entity found in chunk",
                    "source_chunk_id": ent.source_chunk_id,
                }
                for ent in bundle["entities"]
            ],
        )

        return ControlledWriteResult(
            target_database=connection.database,
            dry_run_only=False,
            writes_executed=True,
            documents_written=len(report.documents),
            chunks_written=len(report.chunks),
            entities_written=report.proposed_mutations["unique_entities_merge_count"],
            relationships_written=len(report.relationships),
            claims_written=len(report.claims),
            evidence_written=len(report.evidence_records),
        )


class GraphReadService:
    """
    Reusable read-only backend service exposing graph metadata, subgraph slices,
    and health checks for FastAPI / UI integration without exposing Neo4j credentials.
    """

    def __init__(self, connection: Neo4jConnection) -> None:
        self._connection = connection

    def get_health(self, *, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return self._connection.check_health(verify_schema_indexes=verify_schema_indexes)

    def list_documents(self) -> list[dict[str, Any]]:
        cypher = """
        MATCH (d:Document)
        OPTIONAL MATCH (d)-[:CONTAINS]->(c:Chunk)
        RETURN
            d.id AS id,
            d.title AS title,
            d.source AS source,
            d.document_type AS document_type,
            d.publication_date AS publication_date,
            count(c) AS chunk_count,
            d {.*} AS doc_props
        ORDER BY d.id
        """
        with self._connection.read_session() as session:
            rows = session.execute_read(lambda tx: tx.run(cypher).data())
        out: list[dict[str, Any]] = []
        for row in rows:
            props = dict(row.get("doc_props") or row)
            out.append(
                {
                    "id": props.get("id", row.get("id")),
                    "title": props.get("title", row.get("title")),
                    "source": props.get("source", row.get("source")),
                    "document_type": props.get("document_type", row.get("document_type")),
                    "publication_date": props.get("publication_date", row.get("publication_date")),
                    "chunk_count": int(row.get("chunk_count") or 0),
                    "original_document_id": props.get("original_document_id"),
                    "original_document_hash": props.get("original_document_hash"),
                    "edition_or_version": props.get("edition_or_version"),
                    "jurisdiction": props.get("jurisdiction"),
                }
            )
        return out

    def get_graph_snapshot(self, *, limit: int = 200) -> dict[str, Any]:
        if limit <= 0:
            raise ValueError("limit must be positive.")
        all_labels_n = " OR ".join(f"n:{lbl}" for lbl in ALL_NODE_LABELS)
        domain_labels_n = " OR ".join(f"n:{lbl}" for lbl in ENTITY_TYPES)
        all_labels_a = " OR ".join(f"a:{lbl}" for lbl in ALL_NODE_LABELS)
        all_labels_b = " OR ".join(f"b:{lbl}" for lbl in ALL_NODE_LABELS)
        node_cypher = f"""
        MATCH (n)
        WHERE {all_labels_n}
        RETURN n.id AS id, labels(n) AS labels, n {{.*}} AS properties
        ORDER BY
            CASE
                WHEN {domain_labels_n} THEN 0
                WHEN n:Document THEN 1
                WHEN n:Claim THEN 2
                WHEN n:Evidence THEN 3
                ELSE 4
            END,
            n.id
        LIMIT $limit
        """
        edge_cypher = f"""
        MATCH (a)-[r]->(b)
        WHERE ({all_labels_a})
          AND ({all_labels_b})
        RETURN a.id AS source_id, type(r) AS relationship_type, b.id AS target_id, r {{.*}} AS properties
        LIMIT $limit
        """
        with self._connection.read_session() as session:
            nodes = session.execute_read(lambda tx: tx.run(node_cypher, limit=limit).data())
            node_ids = {str(n["id"]) for n in nodes if n.get("id") is not None}
            raw_edges = session.execute_read(lambda tx: tx.run(edge_cypher, limit=limit).data())
        edges: list[dict[str, Any]] = []
        for idx, edge in enumerate(raw_edges):
            src = str(edge.get("source_id") or "")
            tgt = str(edge.get("target_id") or "")
            rel_type = str(edge.get("relationship_type") or "")
            if src in node_ids and tgt in node_ids:
                edges.append(
                    {
                        "id": f"{src}--{rel_type}--{tgt}--{idx}",
                        "source_id": src,
                        "relationship_type": rel_type,
                        "target_id": tgt,
                        "properties": edge.get("properties") or {},
                    }
                )
        return {"nodes": nodes, "edges": edges}

    def _read_expansion_preview_meta(self, document_id: str) -> dict[str, Any] | None:
        preview_path = Path("tests/fixtures/floods_pdf_expansion_preview.json")
        if not preview_path.is_file():
            return None
        try:
            payload = json.loads(preview_path.read_text(encoding="utf-8"))
        except Exception:
            return None
        if str(payload.get("document_id") or "") != document_id:
            return None
        return {
            "total_pages": payload.get("total_pages"),
            "total_pdf_chunks": payload.get("total_chunks"),
            "ingested_chunks": payload.get("already_ingested_count"),
            "human_approved_for_ingestion": bool(payload.get("human_approved_for_ingestion", False)),
            "policy": payload.get("policy"),
        }

    def get_graph_summary(self) -> dict[str, Any]:
        """Return exact full-database node, label, and relationship counts (unbounded)."""
        domain_labels_e = " OR ".join(f"e:{lbl}" for lbl in ENTITY_TYPES)
        domain_labels_a = " OR ".join(f"a:{lbl}" for lbl in ENTITY_TYPES)
        domain_labels_b = " OR ".join(f"b:{lbl}" for lbl in ENTITY_TYPES)
        domain_list_literal = "[" + ", ".join(repr(lbl) for lbl in ENTITY_TYPES) + "]"
        cypher = f"""
        CALL () {{
            MATCH (d:Document) RETURN count(d) AS documents
        }}
        CALL () {{
            MATCH (c:Chunk) RETURN count(c) AS chunks
        }}
        CALL () {{
            MATCH (cl:Claim) RETURN count(cl) AS claims
        }}
        CALL () {{
            MATCH (ev:Evidence) RETURN count(ev) AS evidence
        }}
        CALL () {{
            MATCH (e)
            WHERE {domain_labels_e}
            UNWIND [lbl IN labels(e) WHERE lbl IN {domain_list_literal}] AS dom_label
            RETURN count(DISTINCT e) AS domain_entities, collect(DISTINCT dom_label) AS dom_labels
        }}
        CALL () {{
            MATCH (a)-[r]->(b)
            WHERE ({domain_labels_a})
              AND ({domain_labels_b})
            RETURN count(r) AS domain_relationships, collect(DISTINCT type(r)) AS dom_rel_types
        }}
        CALL () {{
            MATCH (n) RETURN count(n) AS total_nodes
        }}
        CALL () {{
            MATCH ()-[r]->() RETURN count(r) AS total_relationships, collect(DISTINCT type(r)) AS all_rel_types
        }}
        RETURN
            documents,
            chunks,
            claims,
            evidence,
            domain_entities,
            dom_labels,
            domain_relationships,
            dom_rel_types,
            total_nodes,
            total_relationships,
            all_rel_types
        """
        with self._connection.read_session() as session:
            row = session.execute_read(lambda tx: tx.run(cypher).single())
        data = dict(row) if row else {}
        return {
            "entities": int(data.get("domain_entities") or 0),
            "relationships": int(data.get("domain_relationships") or 0),
            "total_nodes": int(data.get("total_nodes") or 0),
            "total_relationships": int(data.get("total_relationships") or 0),
            "documents": int(data.get("documents") or 0),
            "chunks": int(data.get("chunks") or 0),
            "claims": int(data.get("claims") or 0),
            "evidence": int(data.get("evidence") or 0),
            "entity_types": len(data.get("dom_labels") or []),
            "relationship_types": len(data.get("all_rel_types") or []),
            "domain_entity_labels": sorted(str(x) for x in (data.get("dom_labels") or [])),
            "relationship_type_names": sorted(str(x) for x in (data.get("all_rel_types") or [])),
            "bounded": False,
        }

    def get_dashboard_summary(self) -> dict[str, Any]:
        """Return honest database-wide counts and latest document metadata for the dashboard."""
        graph_summary = self.get_graph_summary()
        docs = self.list_documents()
        latest_doc = docs[0] if docs else None
        preview_meta = (
            self._read_expansion_preview_meta(str(latest_doc["id"]))
            if latest_doc and latest_doc.get("id")
            else None
        )
        return {
            "documents_count": graph_summary["documents"],
            "chunks_count": graph_summary["chunks"],
            "domain_entities_count": graph_summary["entities"],
            "claims_count": graph_summary["claims"],
            "evidence_count": graph_summary["evidence"],
            "domain_relationships_count": graph_summary["relationships"],
            "total_nodes_count": graph_summary["total_nodes"],
            "total_relationships_count": graph_summary["total_relationships"],
            "entity_types_count": graph_summary["entity_types"],
            "relationship_types_count": graph_summary["relationship_types"],
            "latest_document": latest_doc,
            "coverage_preview": preview_meta,
            "analyses_available": False,
            "recent_analyses_count": None,
            "flood_risk_map_available": False,
            "limitations": [
                "Multi-agent decision analyses and analysis history are unavailable while LLM inference is frozen.",
                "Spatial flood-risk raster/vector map data is not ingested in Neo4j AuraDB.",
                "Metrics reflect full parameterized database counts, not bounded subgraph snapshots.",
            ],
        }

    def search_graph_entities(self, query: str, *, limit: int = 25) -> list[dict[str, Any]]:
        """Search persisted graph nodes across the full AuraDB instance (parameterized)."""
        cleaned = (query or "").strip()
        if not cleaned or limit <= 0:
            return []
        all_labels_n = " OR ".join(f"n:{lbl}" for lbl in ALL_NODE_LABELS)
        all_labels_set = set(ALL_NODE_LABELS)
        cypher = f"""
        MATCH (n)
        WHERE ({all_labels_n})
          AND (
              toLower(COALESCE(n.name, '')) CONTAINS toLower($q)
              OR toLower(COALESCE(n.title, '')) CONTAINS toLower($q)
              OR toLower(COALESCE(n.statement, '')) CONTAINS toLower($q)
              OR toLower(COALESCE(n.text, '')) CONTAINS toLower($q)
              OR toLower(COALESCE(n.id, '')) CONTAINS toLower($q)
          )
        WITH n,
             CASE
                 WHEN toLower(COALESCE(n.name, n.title, '')) = toLower($q) THEN 1.0
                 WHEN toLower(COALESCE(n.name, n.title, '')) STARTS WITH toLower($q) THEN 0.9
                 ELSE 0.75
             END AS score
        RETURN
            n.id AS id,
            COALESCE(n.name, n.title, left(COALESCE(n.statement, n.text, n.id), 64), n.id) AS label,
            labels(n) AS labels,
            score
        ORDER BY score DESC, label ASC
        LIMIT $limit
        """
        with self._connection.read_session() as session:
            rows = session.execute_read(lambda tx: tx.run(cypher, q=cleaned, limit=limit).data())
        results: list[dict[str, Any]] = []
        for row in rows:
            lbls = [str(lbl) for lbl in (row.get("labels") or [])]
            node_type = next(
                (lbl for lbl in lbls if lbl in all_labels_set),
                lbls[0] if lbls else "Unknown",
            )
            results.append(
                {
                    "id": str(row.get("id") or ""),
                    "label": str(row.get("label") or row.get("id") or ""),
                    "type": node_type,
                    "labels": lbls,
                    "score": float(row.get("score") or 0.5),
                }
            )
        return results

    def get_graph_entity_details(self, entity_id: str) -> dict[str, Any] | None:
        """Return full entity/node properties, directed relationships, linked evidence, and source documents."""
        cleaned = (entity_id or "").strip()
        if not cleaned:
            raise ValueError("entity_id cannot be empty.")
        node_cypher = """
        MATCH (e {id: $entity_id})
        RETURN e.id AS id, labels(e) AS labels, e {.*} AS properties
        LIMIT 1
        """
        rel_cypher = """
        MATCH (e {id: $entity_id})-[r]->(other)
        RETURN
            type(r) AS rel_type,
            'outgoing' AS direction,
            other.id AS other_id,
            COALESCE(other.name, other.title, left(COALESCE(other.statement, other.text, other.id), 64), other.id) AS other_label,
            labels(other) AS other_labels,
            e.id + '--' + type(r) + '--' + COALESCE(other.id, '') AS rel_id
        UNION ALL
        MATCH (other)-[r]->(e {id: $entity_id})
        RETURN
            type(r) AS rel_type,
            'incoming' AS direction,
            other.id AS other_id,
            COALESCE(other.name, other.title, left(COALESCE(other.statement, other.text, other.id), 64), other.id) AS other_label,
            labels(other) AS other_labels,
            COALESCE(other.id, '') + '--' + type(r) + '--' + e.id AS rel_id
        """
        ev_cypher = """
        MATCH (e {id: $entity_id})
        OPTIONAL MATCH (cl:Claim)-[:ABOUT]->(e)
        OPTIONAL MATCH (cl)-[:SUPPORTED_BY]->(ev:Evidence)
        OPTIONAL MATCH (ev)-[:DERIVED_FROM]->(ch:Chunk)
        OPTIONAL MATCH (doc:Document)-[:CONTAINS]->(ch)
        WITH collect(DISTINCT CASE WHEN ev IS NOT NULL THEN {
            id: ev.id,
            claim: COALESCE(cl.statement, ev.text),
            document_id: COALESCE(doc.id, ch.document_id, ''),
            document_title: COALESCE(doc.title, ch.source_path, 'Document'),
            page: ch.page
        } END) AS evs,
        collect(DISTINCT CASE WHEN doc IS NOT NULL THEN {
            id: doc.id,
            title: COALESCE(doc.title, doc.id),
            type: doc.document_type,
            page: ch.page
        } END) AS docs
        RETURN evs, docs
        """
        chunk_doc_cypher = """
        MATCH (ch:Chunk)-[:MENTIONS]->(e {id: $entity_id})
        OPTIONAL MATCH (doc:Document)-[:CONTAINS]->(ch)
        RETURN DISTINCT doc.id AS doc_id, doc.title AS doc_title, doc.document_type AS doc_type, ch.page AS page
        """
        with self._connection.read_session() as session:
            node_row = session.execute_read(lambda tx: tx.run(node_cypher, entity_id=cleaned).single())
            if not node_row:
                return None
            rel_rows = session.execute_read(lambda tx: tx.run(rel_cypher, entity_id=cleaned).data())
            ev_row = session.execute_read(lambda tx: tx.run(ev_cypher, entity_id=cleaned).single())
            cd_rows = session.execute_read(lambda tx: tx.run(chunk_doc_cypher, entity_id=cleaned).data())

        node_data = dict(node_row)
        props = dict(node_data.get("properties") or {})
        props.pop("embedding", None)
        labels = [str(lbl) for lbl in (node_data.get("labels") or [])]
        primary_type = next(
            (lbl for lbl in labels if lbl in {"Zone", "Risk", "Infrastructure", "Mitigation", "Budget", "Policy", "Project", "Document", "Chunk", "Claim", "Evidence"}),
            labels[0] if labels else "Unknown",
        )
        name = str(props.get("name") or props.get("title") or props.get("statement") or props.get("id") or cleaned)
        description = props.get("description") or props.get("statement") or (str(props.get("text"))[:240] if props.get("text") else None)

        relationships = []
        for r in rel_rows:
            olbls = [str(x) for x in (r.get("other_labels") or [])]
            otype = next(
                (lbl for lbl in olbls if lbl in {"Zone", "Risk", "Infrastructure", "Mitigation", "Budget", "Policy", "Project", "Document", "Chunk", "Claim", "Evidence"}),
                olbls[0] if olbls else "Unknown",
            )
            relationships.append(
                {
                    "relationship_id": str(r.get("rel_id") or ""),
                    "type": str(r.get("rel_type") or ""),
                    "direction": str(r.get("direction") or "outgoing"),
                    "entity_id": str(r.get("other_id") or ""),
                    "entity_label": str(r.get("other_label") or r.get("other_id") or ""),
                    "entity_type": otype,
                }
            )

        ev_list = [x for x in (dict(ev_row).get("evs") if ev_row else []) if x is not None]
        docs_map: dict[str, dict[str, Any]] = {}
        for row in ([x for x in (dict(ev_row).get("docs") if ev_row else []) if x is not None] + [
            {"id": d["doc_id"], "title": d["doc_title"], "type": d["doc_type"], "page": d["page"]}
            for d in cd_rows if d.get("doc_id")
        ]):
            did = str(row["id"])
            if did not in docs_map:
                docs_map[did] = {
                    "id": did,
                    "title": str(row.get("title") or did),
                    "type": row.get("type"),
                    "pages": [],
                }
            if row.get("page") is not None and row["page"] not in docs_map[did]["pages"]:
                docs_map[did]["pages"].append(int(row["page"]))
                docs_map[did]["pages"].sort()

        return {
            "id": str(node_data["id"]),
            "name": name,
            "type": primary_type,
            "labels": labels,
            "description": description,
            "properties": props,
            "relationships": relationships,
            "evidence": ev_list,
            "source_documents": list(docs_map.values()),
        }

    def get_entity_neighbors(self, entity_id: str, *, hops: int = 1, limit: int = 100) -> dict[str, Any]:
        """Return bounded 1..2-hop neighborhood around a node without exposing raw Cypher."""
        cleaned = (entity_id or "").strip()
        if not cleaned:
            raise ValueError("entity_id cannot be empty.")
        if hops not in (1, 2):
            raise ValueError("hops must be 1 or 2.")
        hop_clause = "MATCH p = (start {id: $entity_id})-[*1..2]-(nbr)" if hops == 2 else "MATCH p = (start {id: $entity_id})-[*1..1]-(nbr)"
        cypher = f"""
        MATCH (start {{id: $entity_id}})
        OPTIONAL MATCH (start)-[r0]-(nbr0)
        WITH start
        OPTIONAL {hop_clause}
        WITH start, collect(DISTINCT p)[0..$limit] AS paths
        UNWIND (CASE WHEN size(paths) = 0 THEN [null] ELSE paths END) AS path
        WITH
            collect(DISTINCT start) + [n IN collect(DISTINCT nodes(path)) | n] AS raw_nodes_nested,
            collect(DISTINCT relationships(path)) AS raw_rels_nested
        RETURN start.id AS start_id, paths IS NOT NULL AS has_paths
        """
        # Simpler bounded node/edge extraction without nested UNWIND edge cases on empty paths
        simple_cypher = f"""
        MATCH (start {{id: $entity_id}})
        OPTIONAL {hop_clause}
        WITH start, collect(DISTINCT nbr)[0..$limit] AS neighbors
        WITH [start] + [x IN neighbors WHERE x IS NOT NULL] AS sub_nodes
        UNWIND sub_nodes AS n
        WITH collect(DISTINCT n)[0..$limit] AS final_nodes
        OPTIONAL MATCH (a)-[r]->(b)
        WHERE a IN final_nodes AND b IN final_nodes
        RETURN
            [n IN final_nodes | {{id: n.id, labels: labels(n), properties: n {{.*}}}}] AS nodes,
            [rel IN collect(DISTINCT r) WHERE rel IS NOT NULL | {{source_id: startNode(rel).id, relationship_type: type(rel), target_id: endNode(rel).id, properties: rel {{.*}}}}][0..$limit] AS edges
        """
        with self._connection.read_session() as session:
            row = session.execute_read(lambda tx: tx.run(simple_cypher, entity_id=cleaned, limit=limit).single())
        if not row:
            return {"nodes": [], "edges": []}
        data = dict(row)
        nodes = list(data.get("nodes") or [])
        for n in nodes:
            if isinstance(n.get("properties"), dict):
                n["properties"].pop("embedding", None)
        node_ids = {str(n["id"]) for n in nodes if n.get("id") is not None}
        edges: list[dict[str, Any]] = []
        for idx, edge in enumerate(data.get("edges") or []):
            src = str(edge.get("source_id") or "")
            tgt = str(edge.get("target_id") or "")
            rel_type = str(edge.get("relationship_type") or "")
            if src in node_ids and tgt in node_ids:
                edges.append(
                    {
                        "id": f"{src}--{rel_type}--{tgt}--{idx}",
                        "source_id": src,
                        "relationship_type": rel_type,
                        "target_id": tgt,
                        "properties": edge.get("properties") or {},
                    }
                )
        return {"nodes": nodes, "edges": edges}

    def get_document_detail(self, document_id: str) -> dict[str, Any] | None:
        """Return persisted metadata and grounded graph coverage counts for one Document."""
        cleaned = (document_id or "").strip()
        if not cleaned:
            raise ValueError("document_id cannot be empty.")
        cypher = """
        MATCH (d:Document {id: $document_id})
        OPTIONAL MATCH (d)-[:CONTAINS]->(c:Chunk)
        OPTIONAL MATCH (c)-[:MENTIONS]->(e)
        OPTIONAL MATCH (c)<-[:DERIVED_FROM]-(ev:Evidence)
        OPTIONAL MATCH (cl:Claim)-[:SUPPORTED_BY]->(ev)
        OPTIONAL MATCH (e)-[r]->(e2)
        WHERE r.source_chunk_id IN collect(DISTINCT c.id)
        RETURN
            d.id AS id,
            d.title AS title,
            d.source AS source,
            d.document_type AS document_type,
            d.publication_date AS publication_date,
            count(DISTINCT c) AS chunk_count,
            count(DISTINCT e) AS entities_count,
            count(DISTINCT cl) AS claims_count,
            count(DISTINCT ev) AS evidence_count
        LIMIT 1
        """
        # Avoid aggregation inside WHERE IN by computing chunks first
        detail_cypher = """
        MATCH (d:Document {id: $document_id})
        OPTIONAL MATCH (d)-[:CONTAINS]->(c:Chunk)
        WITH d, collect(DISTINCT c) AS chunks, collect(DISTINCT c.id) AS chunk_ids
        OPTIONAL MATCH (ch:Chunk)-[:MENTIONS]->(e)
        WHERE ch IN chunks
        WITH d, chunks, chunk_ids, collect(DISTINCT e) AS entities
        OPTIONAL MATCH (ch2:Chunk)<-[:DERIVED_FROM]-(ev:Evidence)
        WHERE ch2 IN chunks
        OPTIONAL MATCH (cl:Claim)-[:SUPPORTED_BY]->(ev)
        WITH d, chunks, chunk_ids, entities, collect(DISTINCT ev) AS evidences, collect(DISTINCT cl) AS claims
        OPTIONAL MATCH (a)-[r]->(b)
        WHERE (a:Zone OR a:Risk OR a:Infrastructure OR a:Mitigation OR a:Budget OR a:Policy OR a:Project)
          AND (b:Zone OR b:Risk OR b:Infrastructure OR b:Mitigation OR b:Budget OR b:Policy OR b:Project)
          AND r.source_chunk_id IN chunk_ids
        RETURN
            d.id AS id,
            d.title AS title,
            d.source AS source,
            d.document_type AS document_type,
            d.publication_date AS publication_date,
            size(chunks) AS chunk_count,
            size(entities) AS entities_count,
            size(claims) AS claims_count,
            size(evidences) AS evidence_count,
            count(DISTINCT r) AS relationships_count
        LIMIT 1
        """
        with self._connection.read_session() as session:
            row = session.execute_read(lambda tx: tx.run(detail_cypher, document_id=cleaned).single())
        if not row:
            return None
        data = dict(row)
        data["coverage_preview"] = self._read_expansion_preview_meta(cleaned)
        return data

    def get_document_chunks(self, document_id: str) -> dict[str, Any] | None:
        """Return actual persisted Chunks and linked entities/claims/evidence for one Document."""
        cleaned = (document_id or "").strip()
        if not cleaned:
            raise ValueError("document_id cannot be empty.")
        exists_cypher = "MATCH (d:Document {id: $document_id}) RETURN d.id AS id, d.title AS title, d.source AS source, d.document_type AS document_type LIMIT 1"
        chunks_cypher = """
        MATCH (d:Document {id: $document_id})-[:CONTAINS]->(c:Chunk)
        OPTIONAL MATCH (c)-[:MENTIONS]->(e)
        OPTIONAL MATCH (c)<-[:DERIVED_FROM]-(ev:Evidence)<-[:SUPPORTED_BY]-(cl:Claim)
        RETURN
            c.id AS id,
            c.page AS page,
            c.chunk_index AS chunk_index,
            c.text AS text,
            c.source_path AS source_path,
            collect(DISTINCT CASE WHEN e IS NOT NULL THEN {id: e.id, name: e.name, labels: labels(e)} END) AS entities,
            collect(DISTINCT CASE WHEN cl IS NOT NULL THEN {id: cl.id, statement: cl.statement, confidence: cl.confidence} END) AS claims,
            collect(DISTINCT CASE WHEN ev IS NOT NULL THEN {id: ev.id, text: ev.text, claim_id: ev.claim_id, supports: ev.supports} END) AS evidence
        ORDER BY c.page ASC, c.chunk_index ASC, c.id ASC
        """
        with self._connection.read_session() as session:
            doc_row = session.execute_read(lambda tx: tx.run(exists_cypher, document_id=cleaned).single())
            if not doc_row:
                return None
            rows = session.execute_read(lambda tx: tx.run(chunks_cypher, document_id=cleaned).data())

        chunks: list[dict[str, Any]] = []
        for row in rows:
            txt = str(row.get("text") or "")
            ev_items = []
            for ev in (row.get("evidence") or []):
                if not ev:
                    continue
                quote = str(ev.get("text") or "")
                idx = txt.find(quote) if txt and quote else -1
                ev_items.append(
                    {
                        "id": ev.get("id"),
                        "text": quote,
                        "claim_id": ev.get("claim_id"),
                        "supports": ev.get("supports"),
                        "evidence_span": [idx, idx + len(quote)] if idx != -1 else None,
                    }
                )
            chunks.append(
                {
                    "id": row.get("id"),
                    "page": int(row.get("page") or 1),
                    "chunk_index": int(row.get("chunk_index") or 0),
                    "text": txt,
                    "source_path": row.get("source_path"),
                    "entities": [e for e in (row.get("entities") or []) if e],
                    "claims": [c for c in (row.get("claims") or []) if c],
                    "evidence": ev_items,
                }
            )
        return {
            "document": dict(doc_row),
            "chunk_count": len(chunks),
            "chunks": chunks,
            "coverage_preview": self._read_expansion_preview_meta(cleaned),
            "limitations": [
                "Displays only persisted knowledge-graph chunks; non-ingested pages are omitted rather than fabricated."
            ],
        }

    def get_evidence_by_id(self, evidence_id: str) -> dict[str, Any] | None:
        """
        Retrieve an Evidence record together with its linked Claim, Chunk, and Document
        metadata using parameterized read-only Cypher. Returns ``None`` if not found.
        """
        cleaned = (evidence_id or "").strip()
        if not cleaned:
            raise ValueError("evidence_id cannot be empty.")

        cypher = """
        MATCH (ev:Evidence {id: $evidence_id})
        OPTIONAL MATCH (cl:Claim)-[:SUPPORTED_BY]->(ev)
        OPTIONAL MATCH (ev)-[:DERIVED_FROM]->(ch:Chunk)
        OPTIONAL MATCH (doc:Document)-[:CONTAINS]->(ch)
        OPTIONAL MATCH (cl)-[:ABOUT]->(subj)
        RETURN
            ev.id AS evidence_id,
            ev.text AS evidence_quote,
            ev.supports AS supports,
            cl.id AS claim_id,
            cl.statement AS claim_statement,
            cl.confidence AS claim_confidence,
            subj.id AS subject_entity_id,
            subj.name AS subject_entity_name,
            labels(subj) AS subject_entity_labels,
            ch.id AS chunk_id,
            ch.text AS chunk_text,
            ch.page AS page_number,
            ch.source_path AS source_path,
            doc {.*} AS doc_props
        LIMIT 1
        """
        with self._connection.read_session() as session:
            row = session.execute_read(
                lambda tx: tx.run(cypher, evidence_id=cleaned).single()
            )
        if not row:
            return None
        data = dict(row)
        doc_props = dict(data.pop("doc_props", None) or {})
        data["document_id"] = doc_props.get("id")
        data["source_title"] = doc_props.get("title")
        data["source_origin"] = doc_props.get("document_type")
        data["original_document_id"] = doc_props.get("original_document_id")
        data["original_document_hash"] = doc_props.get("original_document_hash")
        data["edition_or_version"] = doc_props.get("edition_or_version")
        data["jurisdiction"] = doc_props.get("jurisdiction")

        # Enrich with original-source provenance sidecar when source_path points to a prepared file
        src_path_val = data.get("source_path")
        if src_path_val:
            prov_sidecar = Path(str(src_path_val)).with_suffix(".provenance.json")
            if prov_sidecar.is_file():
                try:
                    prov = json.loads(prov_sidecar.read_text(encoding="utf-8"))
                    data["original_document_id"] = data["original_document_id"] or prov.get("original_document_id")
                    data["original_document_hash"] = data["original_document_hash"] or prov.get("original_document_hash")
                    data["original_pdf_pages"] = prov.get("original_pdf_pages")
                    data["evidence_nature"] = prov.get("evidence_nature")
                except Exception:
                    pass

        ch_txt = data.pop("chunk_text", None) or ""
        quote = data.get("evidence_quote") or ""
        span = None
        if ch_txt and quote:
            idx = ch_txt.find(quote)
            if idx != -1:
                span = [idx, idx + len(quote)]
        data["evidence_span"] = span
        data["chunk_preview"] = ch_txt[:400] if ch_txt else None
        return data
