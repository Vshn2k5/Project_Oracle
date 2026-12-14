"""
Ingestion Orchestrator.

Coordinates the pipeline: PDF -> Chunks -> Embeddings -> Extraction -> Neo4j.
"""

import logging
from collections import defaultdict
from pathlib import Path
from typing import Any, Sequence

from src.embeddings.cache import CachedEmbeddingModel
from src.embeddings.embedder import EmbeddingError, EmbeddingModel
from src.extraction.cache import PersistentExtractionCache
from src.extraction.llm import LLMProvider
from src.extraction.pipeline import ExtractionPipeline
from src.ingestion.chunker import DocumentChunker
from src.ingestion.deduplication import (
    DocumentIdentityRecord,
    build_document_identity,
    classify_document_against_existing,
    fetch_existing_documents,
)
from src.ingestion.pdf_reader import PDFReader
from src.ingestion.text_cleaner import CleanedDocument, TextCleaner
from src.knowledge_graph.canonical import CanonicalEntityResolver
from src.knowledge_graph.capacity import (
    AuraDBCapacityGuard,
    CapacityCheckDecision,
    acquire_ingestion_lock,
)
from src.knowledge_graph.repository import KnowledgeGraphRepository
from src.models.document import EmbeddedChunk
from src.models.knowledge_graph import (
    Claim,
    Entity,
    Evidence,
    ExtractedRelationship,
)

logger = logging.getLogger(__name__)


class CapacityGuardBlockedError(RuntimeError):
    """Raised when AuraDB capacity protection blocks an unsafe write batch."""

    def __init__(self, decision: CapacityCheckDecision) -> None:
        self.decision = decision
        super().__init__(
            f"Ingestion batch blocked by AuraDB capacity guard ({decision.status}): "
            + "; ".join(decision.reasons)
        )


class IngestionOrchestrator:
    """Coordinates full document ingestion into the Knowledge Graph."""

    def __init__(
        self,
        repository: KnowledgeGraphRepository,
        embedder: EmbeddingModel,
        llm_provider: LLMProvider,
        *,
        reader: PDFReader | None = None,
        cleaner: TextCleaner | None = None,
        chunker: DocumentChunker | None = None,
        extraction_cache: PersistentExtractionCache | None = None,
        embedding_cache_dir: Path | str | None = None,
        capacity_guard: AuraDBCapacityGuard | None = None,
        canonical_resolver: CanonicalEntityResolver | None = None,
        use_canonical_claims: bool = False,
        remove_repeated_margins: bool = False,
        normalize_ocr_artifacts: bool = False,
        skip_exact_duplicates: bool = False,
        jurisdiction: str | None = None,
        document_version: str | None = None,
        lock_path: Path | str | None = None,
    ) -> None:
        self.repository = repository
        self.embedder: EmbeddingModel = (
            CachedEmbeddingModel(embedder, embedding_cache_dir)
            if embedding_cache_dir is not None and not isinstance(embedder, CachedEmbeddingModel)
            else embedder
        )
        self.extractor = ExtractionPipeline(
            llm_provider,
            extraction_cache=extraction_cache,
            canonical_resolver=canonical_resolver,
            use_canonical_claims=use_canonical_claims,
        )

        # Basic text processing components
        self.reader = reader if reader is not None else PDFReader()
        self.cleaner = cleaner if cleaner is not None else TextCleaner()
        self.chunker = chunker if chunker is not None else DocumentChunker()
        self.capacity_guard = capacity_guard
        self.remove_repeated_margins = bool(remove_repeated_margins)
        self.normalize_ocr_artifacts = bool(normalize_ocr_artifacts)
        self.skip_exact_duplicates = bool(skip_exact_duplicates)
        self.jurisdiction = jurisdiction
        self.document_version = document_version
        self.lock_path = lock_path
        self.last_identity: DocumentIdentityRecord | None = None
        self.last_capacity_decision: CapacityCheckDecision | None = None
        self.last_run_summary: dict[str, Any] = {}

    def process_document(
        self,
        file_path: Path | str,
        max_chunks: int | None = None,
    ) -> bool:
        """
        Process a document end-to-end.

        Args:
            file_path: Path to the PDF file.
            max_chunks: Optional limit on chunks to process (for smoke testing).

        Returns:
            ``True`` if the document was processed and persisted successfully,
            or ``False`` if the document contained no extractable text chunks.

        Raises:
            ValueError: If ``max_chunks`` is not positive.
            PDFReaderError: If the PDF file cannot be read.
            ChunkingError: If chunking fails.
            EmbeddingError: If embedding generation fails or returns a
                mismatched number of embedded chunks.
            LLMProviderError: If knowledge extraction fails for a chunk.
            KnowledgeGraphRepositoryError: If persisting to Neo4j fails.
        """
        if max_chunks is not None and max_chunks <= 0:
            raise ValueError("max_chunks must be greater than zero.")

        resolved_path = Path(file_path)
        logger.info("Starting ingestion for %s", resolved_path)

        doc_identity: DocumentIdentityRecord | None = None
        if self.skip_exact_duplicates or resolved_path.with_suffix(".provenance.json").is_file():
            doc_identity = build_document_identity(
                resolved_path,
                document_version=self.document_version,
                jurisdiction=self.jurisdiction,
            )
            self.last_identity = doc_identity
            if self.skip_exact_duplicates:
                try:
                    existing_docs = fetch_existing_documents(self.repository._connection)
                    dup_outcome = classify_document_against_existing(doc_identity, existing_docs)
                    if dup_outcome.should_skip_reingestion:
                        logger.info("Skipping exact duplicate document: %s", dup_outcome.reason)
                        self.last_run_summary = {
                            "status": "skipped_exact_duplicate",
                            "duplicate_outcome": dup_outcome.to_dict(),
                            "document_id": doc_identity.document_id,
                        }
                        return True
                except Exception as exc:
                    logger.warning("Duplicate pre-check unavailable (%s); continuing with idempotent MERGE.", exc)

        # 1. Read & Clean
        raw_doc = self.reader.read(resolved_path)
        if self.remove_repeated_margins or self.normalize_ocr_artifacts:
            clean_doc = self.cleaner.clean_document(
                raw_doc,
                remove_repeated_margins=self.remove_repeated_margins,
                normalize_ocr_artifacts=self.normalize_ocr_artifacts,
            )
        else:
            clean_doc = self.cleaner.clean_document(raw_doc)

        # 2. Chunk
        chunks = self.chunker.chunk_document(clean_doc)
        if not chunks:
            logger.warning("No text extracted from %s", resolved_path)
            return False

        if max_chunks is not None:
            logger.info("Limiting ingestion to first %d chunks for testing.", max_chunks)
            chunks = chunks[:max_chunks]

        # 3. Embed
        logger.info("Generating embeddings for %d chunks...", len(chunks))
        embedded_chunks = self.embedder.embed_chunks(chunks)
        if len(embedded_chunks) != len(chunks):
            raise EmbeddingError(
                f"Expected {len(chunks)} embedded chunks, received {len(embedded_chunks)}."
            )

        # 4. Extract
        logger.info("Extracting structured knowledge...")
        all_entities: list[Entity] = []
        all_relationships: list[ExtractedRelationship] = []
        all_claims: list[Claim] = []
        all_evidence: list[Evidence] = []

        for e_chunk in embedded_chunks:
            extracted = self.extractor.extract_from_chunk(
                e_chunk.chunk,
                raise_on_error=True,
                jurisdiction=self.jurisdiction,
            )
            all_entities.extend(extracted["entities"])
            all_relationships.extend(extracted["relationships"])
            all_claims.extend(extracted["claims"])
            all_evidence.extend(extracted["evidence"])

        # 5. Capacity Check + Serialized Neo4j Write
        def _commit_guarded() -> None:
            if self.capacity_guard is not None:
                usage = self.capacity_guard.inspect_current_usage(self.repository._connection)
                cand_node_ids = (
                    [embedded_chunks[0].chunk.document_id]
                    + [ec.chunk.chunk_id for ec in embedded_chunks]
                    + [e.entity_id for e in all_entities]
                    + [c.claim_id for c in all_claims]
                    + [ev.evidence_id for ev in all_evidence]
                )
                cand_rels = (
                    [(ec.chunk.document_id, "CONTAINS", ec.chunk.chunk_id) for ec in embedded_chunks]
                    + [(e.source_chunk_id, "MENTIONS", e.entity_id) for e in all_entities]
                    + [(r.source_entity_id, r.relationship_type, r.target_entity_id) for r in all_relationships]
                    + [(ev.claim_id, "SUPPORTED_BY", ev.evidence_id) for ev in all_evidence]
                    + [(ev.evidence_id, "DERIVED_FROM", ev.chunk_id) for ev in all_evidence]
                    + [(c.claim_id, "ABOUT", c.subject_entity_id) for c in all_claims]
                )
                decision = self.capacity_guard.evaluate_batch_capacity(
                    usage=usage,
                    candidate_node_ids=cand_node_ids,
                    candidate_relationships=cand_rels,
                    batch_chunks_count=len(embedded_chunks),
                    batch_text_chars=sum(len(ec.chunk.text) for ec in embedded_chunks) + sum(len(ev.text) for ev in all_evidence),
                    batch_embedding_floats=sum(len(ec.embedding) for ec in embedded_chunks),
                    connection=self.repository._connection,
                )
                self.last_capacity_decision = decision
                if not decision.safe_to_proceed:
                    raise CapacityGuardBlockedError(decision)

            self._write_to_neo4j(
                document=clean_doc,
                embedded_chunks=embedded_chunks,
                entities=all_entities,
                relationships=all_relationships,
                claims=all_claims,
                evidence=all_evidence,
                doc_identity=doc_identity,
            )

        logger.info("Writing to Neo4j...")
        try:
            if self.capacity_guard is not None:
                with acquire_ingestion_lock(self.lock_path):
                    _commit_guarded()
            else:
                _commit_guarded()
        except Exception as exc:
            logger.error("Failed to write document to Neo4j: %s", exc)
            raise

        self.last_run_summary = {
            "status": "ingested",
            "document_id": embedded_chunks[0].chunk.document_id,
            "chunks_processed": len(embedded_chunks),
            "entities_count": len(all_entities),
            "relationships_count": len(all_relationships),
            "claims_count": len(all_claims),
            "evidence_count": len(all_evidence),
        }
        logger.info("Successfully ingested %s", resolved_path)
        return True

    def _write_to_neo4j(
        self,
        document: CleanedDocument,
        embedded_chunks: Sequence[EmbeddedChunk],
        entities: Sequence[Entity],
        relationships: Sequence[ExtractedRelationship],
        claims: Sequence[Claim],
        evidence: Sequence[Evidence],
        *,
        doc_identity: DocumentIdentityRecord | None = None,
    ) -> None:
        """Batch write all extracted components to Neo4j."""
        document_id = embedded_chunks[0].chunk.document_id
        source_path = str(document.source_path)

        # Write Document (preserving optional original-source provenance when available)
        doc_kwargs: dict[str, Any] = {
            "node_id": document_id,
            "title": doc_identity.title if doc_identity else document.source_path.stem,
            "source": source_path,
            "document_type": "pdf",
            "publication_date": None,
        }
        if doc_identity is not None:
            doc_kwargs["content_sha256"] = doc_identity.content_sha256
            doc_kwargs["original_document_id"] = doc_identity.original_document_id
            doc_kwargs["original_document_hash"] = doc_identity.original_document_hash
            doc_kwargs["edition_or_version"] = doc_identity.document_version
            doc_kwargs["jurisdiction"] = doc_identity.jurisdiction
        self.repository.upsert_document(**doc_kwargs)

        # Write Chunks & Embeddings
        chunk_dicts = []
        for e_chunk in embedded_chunks:
            c = e_chunk.chunk
            chunk_dicts.append({
                "id": c.chunk_id,
                "text": c.text,
                "page": c.page_number,
                "chunk_index": c.chunk_index,
                "source_path": str(c.source_path),
                "document_id": c.document_id,
                "embedding": list(e_chunk.embedding),
            })
        self.repository.batch_upsert_chunks(chunk_dicts)

        # Link Document -> Chunks
        doc_chunk_links = [
            {"document_id": c.chunk.document_id, "chunk_id": c.chunk.chunk_id}
            for c in embedded_chunks
        ]
        self.repository.batch_link_document_chunks(doc_chunk_links)
        
        # Group entities by label
        entities_by_label = defaultdict(list)
        for e in entities:
            entities_by_label[e.label].append({
                "id": e.entity_id,
                "name": e.name,
                "entity_type": e.entity_type,
                "description": e.description,
                "source_chunk_id": e.source_chunk_id,
            })
            
        for label, group in entities_by_label.items():
            self.repository.batch_upsert_entities(label, group)
            
        # Group relationships by type
        rels_by_type = defaultdict(list)
        for r in relationships:
            rels_by_type[r.relationship_type].append({
                "source_id": r.source_entity_id,
                "target_id": r.target_entity_id,
                "description": r.description,
                "source_chunk_id": r.source_chunk_id,
            })
            
        for r_type, group in rels_by_type.items():
            self.repository.batch_link_relationships(r_type, group)
            
        # Claims
        claim_dicts = [
            {
                "id": c.claim_id,
                "statement": c.statement,
                "subject_entity_id": c.subject_entity_id,
                "source_chunk_id": c.source_chunk_id,
                "confidence": c.confidence,
            }
            for c in claims
        ]
        self.repository.batch_upsert_claims(claim_dicts)
        
        # Evidence
        evidence_dicts = [
            {
                "id": e.evidence_id,
                "claim_id": e.claim_id,
                "chunk_id": e.chunk_id,
                "text": e.text,
                "supports": e.supports,
            }
            for e in evidence
        ]
        self.repository.batch_upsert_evidence(evidence_dicts)
        
        # Provenance Relationships
        # (Claim)-[:SUPPORTED_BY]->(Evidence)
        supp_links = [
            {
                "source_id": e.claim_id,
                "target_id": e.evidence_id,
                "description": (
                    "Supports claim"
                    if e.supports is True
                    else ("Contradicts claim" if e.supports is False else "Unstated relation to claim")
                ),
                "source_chunk_id": e.chunk_id,
                "supports": e.supports,
                "polarity": (
                    "supports"
                    if e.supports is True
                    else ("contradicts" if e.supports is False else "missing")
                ),
            }
            for e in evidence
        ]
        self.repository.batch_link_relationships("SUPPORTED_BY", supp_links)
        
        # (Evidence)-[:DERIVED_FROM]->(Chunk)
        derived_links = [
            {
                "source_id": e.evidence_id,
                "target_id": e.chunk_id,
                "description": "Derived from chunk",
                "source_chunk_id": e.chunk_id,
            }
            for e in evidence
        ]
        self.repository.batch_link_relationships("DERIVED_FROM", derived_links)
        
        # (Claim)-[:ABOUT]->(Entity)
        about_links = [
            {
                "source_id": c.claim_id,
                "target_id": c.subject_entity_id,
                "description": "Claim is about entity",
                "source_chunk_id": c.source_chunk_id,
            }
            for c in claims
        ]
        self.repository.batch_link_relationships("ABOUT", about_links)
        
        # (Chunk)-[:MENTIONS]->(Entity)
        mentions_links = [
            {
                "source_id": e.source_chunk_id,
                "target_id": e.entity_id,
                "description": "Entity found in chunk",
                "source_chunk_id": e.source_chunk_id,
            }
            for e in entities
        ]
        self.repository.batch_link_relationships("MENTIONS", mentions_links)
