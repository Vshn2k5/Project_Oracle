"""
Document Identity and Conservative Duplicate/Version Detection (Part B3).

Distinguishes exact duplicates (including renamed copies), unchanged re-ingestion,
prepared derivative batches from ORACLE-Dataset, and distinct editions/amendments
without collapsing distinct legal or financial versions.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from src.knowledge_graph.connection import Neo4jConnection


def compute_file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@dataclass(frozen=True, slots=True)
class DocumentIdentityRecord:
    document_id: str
    content_sha256: str
    title: str
    source_path: str
    filename: str
    original_document_id: str | None = None
    original_document_hash: str | None = None
    document_version: str | None = None
    jurisdiction: str | None = None
    amendment_of: str | None = None
    is_prepared_derivative: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class DuplicateCheckOutcome:
    classification: str  # NEW_DOCUMENT | EXACT_DUPLICATE_SAME_PATH | EXACT_DUPLICATE_RENAMED | DISTINCT_VERSION_OR_AMENDMENT | PREPARED_DERIVATIVE_BATCH
    should_skip_reingestion: bool
    matched_document_ids: tuple[str, ...]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_document_identity(
    file_path: Path | str,
    *,
    title: str | None = None,
    document_version: str | None = None,
    jurisdiction: str | None = None,
    amendment_of: str | None = None,
) -> DocumentIdentityRecord:
    """Build stable DocumentIdentityRecord, loading `.provenance.json` sidecar if present."""
    path = Path(file_path)
    content_hash = compute_file_sha256(path)
    doc_id = f"DOC-{content_hash[:16]}"

    prov_path = path.with_suffix(".provenance.json")
    orig_doc_id = None
    orig_doc_hash = None
    is_deriv = False
    if prov_path.is_file():
        try:
            prov = json.loads(prov_path.read_text(encoding="utf-8"))
            orig_doc_id = str(prov.get("original_document_id") or "").strip() or None
            orig_doc_hash = str(prov.get("original_document_hash") or "").strip() or None
            is_deriv = bool(orig_doc_id and orig_doc_id != doc_id)
        except Exception:
            pass

    return DocumentIdentityRecord(
        document_id=doc_id,
        content_sha256=content_hash,
        title=(title or path.stem).strip(),
        source_path=str(path),
        filename=path.name,
        original_document_id=orig_doc_id,
        original_document_hash=orig_doc_hash,
        document_version=(document_version or "").strip() or None,
        jurisdiction=(jurisdiction or "").strip() or None,
        amendment_of=(amendment_of or "").strip() or None,
        is_prepared_derivative=is_deriv,
    )


def classify_document_against_existing(
    candidate: DocumentIdentityRecord,
    existing_docs: Sequence[Mapping[str, Any]],
) -> DuplicateCheckOutcome:
    """
    Compare a candidate document identity against existing Neo4j Document rows cleanly.
    """
    exact_id_matches = [
        d
        for d in existing_docs
        if str(d.get("id") or "") == candidate.document_id
        or (d.get("content_sha256") and str(d["content_sha256"]) == candidate.content_sha256)
    ]
    if exact_id_matches:
        matched_ids = tuple(str(d["id"]) for d in exact_id_matches)
        first = exact_id_matches[0]
        existing_source = str(first.get("source") or "")
        existing_name = Path(existing_source).name if existing_source else ""
        if existing_source == candidate.source_path or existing_name == candidate.filename:
            return DuplicateCheckOutcome(
                classification="EXACT_DUPLICATE_SAME_PATH",
                should_skip_reingestion=True,
                matched_document_ids=matched_ids,
                reason=f"Document {candidate.document_id} with identical SHA-256 already exists at {existing_source}.",
            )
        return DuplicateCheckOutcome(
            classification="EXACT_DUPLICATE_RENAMED",
            should_skip_reingestion=True,
            matched_document_ids=matched_ids,
            reason=(
                f"Identical SHA-256 content already ingested as {matched_ids[0]} "
                f"(existing source={existing_source!r}, candidate={candidate.filename!r})."
            ),
        )

    # Check if derivative batch sharing same parent original_document_id (must NOT be collapsed!)
    if candidate.is_prepared_derivative and candidate.original_document_id:
        siblings = [
            str(d["id"])
            for d in existing_docs
            if str(d.get("original_document_id") or "") == candidate.original_document_id
        ]
        if siblings:
            return DuplicateCheckOutcome(
                classification="PREPARED_DERIVATIVE_BATCH",
                should_skip_reingestion=False,
                matched_document_ids=tuple(siblings),
                reason=(
                    f"Prepared batch {candidate.document_id} shares original source {candidate.original_document_id} "
                    f"with sibling batch(es) {siblings}; kept as distinct prepared batch."
                ),
            )

    # Distinct version, revision, or amendment sharing title/amendment family (must NOT be collapsed!)
    same_family = [
        str(d["id"])
        for d in existing_docs
        if (
            (candidate.amendment_of and str(d.get("id") or "") == candidate.amendment_of)
            or (
                candidate.title
                and str(d.get("title") or "").strip().lower() == candidate.title.lower()
            )
        )
    ]
    if same_family:
        return DuplicateCheckOutcome(
            classification="DISTINCT_VERSION_OR_AMENDMENT",
            should_skip_reingestion=False,
            matched_document_ids=tuple(same_family),
            reason=(
                f"Document shares title/amendment link with {same_family} but has distinct SHA-256/version; "
                "preserving separate historical/legal edition."
            ),
        )

    return DuplicateCheckOutcome(
        classification="NEW_DOCUMENT",
        should_skip_reingestion=False,
        matched_document_ids=(),
        reason="No matching existing document hash or version family found.",
    )


def fetch_existing_documents(connection: Neo4jConnection) -> list[dict[str, Any]]:
    """Read existing Document metadata for pre-ingestion duplicate inspection."""
    cypher = """
    MATCH (d:Document)
    OPTIONAL MATCH (d)-[:CONTAINS]->(c:Chunk)
    RETURN
        d.id AS id,
        d.title AS title,
        d.source AS source,
        d.document_type AS document_type,
        d.content_sha256 AS content_sha256,
        d.original_document_id AS original_document_id,
        d.edition_or_version AS edition_or_version,
        d.jurisdiction AS jurisdiction,
        count(c) AS chunk_count
    ORDER BY d.id
    """
    with connection.read_session() as sess:
        return sess.execute_read(lambda tx: tx.run(cypher).data())
