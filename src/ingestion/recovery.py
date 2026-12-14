"""
Corpus Reconstruction and Cached Recovery Planner (Part B12).

Computes recovery plans from ORACLE-Dataset manifests, persistent extraction cache,
persistent embedding cache, and ingestion checkpoints so an approved knowledge base
can be reconstructed cleanly without repeating OCR, extraction, or embedding work.
Requires explicit target verification and authorization before executing writes.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Mapping

from src.knowledge_graph.connection import Neo4jConnection


@dataclass(frozen=True, slots=True)
class ReconstructionPlan:
    dataset_root: str
    target_database: str
    approved_files_count: int
    checkpoints_found_count: int
    extraction_cache_entries: int
    embedding_cache_entries: int
    existing_db_documents: int
    existing_db_chunks: int
    missing_from_db_count: int
    authorization_required: bool
    ready_files: tuple[dict[str, Any], ...]
    notes: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_reconstruction_plan(
    *,
    dataset_root: Path | str,
    connection: Neo4jConnection | None = None,
    target_database: str | None = None,
) -> ReconstructionPlan:
    """
    Inspect approved artifacts, checkpoints, and caches in ORACLE-Dataset against
    optional read-only AuraDB counts to plan zero-waste corpus reconstruction.
    """
    root = Path(dataset_root)
    approval_file = root / "10_manifests" / "approval_manifest.json"
    checkpoints_dir = root / "14_ingestion_checkpoints"
    ext_cache_dir = root / "12_extraction_cache"
    emb_cache_dir = root / "13_embedding_cache"

    ready_files: list[dict[str, Any]] = []
    if approval_file.is_file():
        data = json.loads(approval_file.read_text(encoding="utf-8"))
        for rec in data.get("records") or []:
            if rec.get("human_approved") and rec.get("lifecycle_status") in ("approved", "ready_for_ingestion"):
                rel = rec.get("ready_relative_path") or rec.get("prepared_relative_path")
                if rel and (root / str(rel)).is_file():
                    ready_files.append(
                        {
                            "prepared_document_id": rec.get("prepared_document_id"),
                            "original_document_id": rec.get("original_document_id"),
                            "relative_path": rel,
                            "evidence_nature": rec.get("evidence_nature"),
                        }
                    )

    cp_count = len(list(checkpoints_dir.glob("*.json"))) if checkpoints_dir.is_dir() else 0
    ext_count = len(list((ext_cache_dir / "live").rglob("*.json"))) if (ext_cache_dir / "live").is_dir() else 0
    emb_count = len(list(emb_cache_dir.rglob("*.json"))) if emb_cache_dir.is_dir() else 0

    existing_docs = 0
    existing_chunks = 0
    existing_doc_ids: set[str] = set()
    db_name = target_database or (connection.database if connection else "unconnected")
    if connection is not None:
        with connection.read_session() as sess:
            rows = sess.execute_read(lambda tx: tx.run("MATCH (d:Document) RETURN d.id AS id").data())
            existing_doc_ids = {str(r["id"]) for r in rows if r.get("id")}
            existing_docs = len(existing_doc_ids)
            ch_row = sess.execute_read(lambda tx: tx.run("MATCH (c:Chunk) RETURN count(c) AS c").single())
            existing_chunks = int(ch_row["c"] or 0) if ch_row else 0

    missing_count = sum(1 for item in ready_files if str(item.get("prepared_document_id")) not in existing_doc_ids)
    notes = (
        "Does not create a secondary online database or delete/recreate AuraDB.",
        "Cached extraction entries must match schema/ontology/prompt/model versions and never come from fixture_isolated.",
        "Execution requires explicit batch approval, capacity guard pass, and matching target database verification.",
    )
    return ReconstructionPlan(
        dataset_root=str(root),
        target_database=db_name,
        approved_files_count=len(ready_files),
        checkpoints_found_count=cp_count,
        extraction_cache_entries=ext_count,
        embedding_cache_entries=emb_count,
        existing_db_documents=existing_docs,
        existing_db_chunks=existing_chunks,
        missing_from_db_count=missing_count,
        authorization_required=True,
        ready_files=tuple(ready_files),
        notes=notes,
    )
