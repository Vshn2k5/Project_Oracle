"""
Regression tests for Project Oracle foundational storage, caching, resolution,
capacity protection, provenance resolution, and failure-recovery paths (Parts B & C4-C7).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import shutil
import sys

import pytest

from src.embeddings.cache import CachedEmbeddingModel, EmbeddingCacheConfigKey, PersistentEmbeddingCache
from src.embeddings.embedder import EmbeddingModel
from src.extraction.cache import (
    ExtractionCacheIdentity,
    PersistentExtractionCache,
)
from src.extraction.fixture_provider import FixtureReplayLLMProvider
from src.extraction.llm import LLMFailureCategory, LLMProvider, LLMProviderError
from src.extraction.pipeline import ExtractionPipeline
from src.extraction.schemas import DocumentExtractionSchema
from src.ingestion.chunker import DocumentChunk, DocumentChunker
from src.ingestion.controlled import GraphReadService
from src.ingestion.deduplication import (
    build_document_identity,
    classify_document_against_existing,
)
from src.ingestion.pdf_reader import ExtractedDocument, ExtractedPage
from src.ingestion.recovery import build_reconstruction_plan
from src.ingestion.text_cleaner import TextCleaner
from src.knowledge_graph.canonical import (
    CanonicalEntityResolver,
    compute_canonical_claim_identity,
)
from src.knowledge_graph.capacity import AuraDBCapacityGuard, AuraDBUsageSnapshot
from src.knowledge_graph.repository import KnowledgeGraphRepository


# ---------------------------------------------------------------------------
# Helpers & Offline Fakes
# ---------------------------------------------------------------------------


class _CountingFakeEmbedder(EmbeddingModel):
    def __init__(self, *, model_name: str = "all-MiniLM-L6-v2", dim: int = 384) -> None:
        self.model_name = model_name
        self._dim = dim
        self.normalize_embeddings = True
        self._long_text_strategy = "window_mean"
        self.max_seq_length = 256
        self.calls: list[list[str]] = []

    @property
    def dimension(self) -> int:
        return self._dim

    def _vec(self, text: str) -> list[float]:
        # Deterministic unit L2-normalized vector of exact dim
        base = [0.0] * self._dim
        idx = abs(hash(text)) % self._dim
        base[idx] = 0.8
        base[(idx + 1) % self._dim] = 0.6
        return base

    def embed_text(self, text: str) -> list[float]:
        self.calls.append([text])
        return self._vec(text)

    def embed_batch(self, texts):
        self.calls.append(list(texts))
        return [self._vec(t) for t in texts]


class _CountingFakeLLM(LLMProvider):
    def __init__(self, payload: DocumentExtractionSchema, *, fail_times: int = 0) -> None:
        self.payload = payload
        self.fail_times = fail_times
        self.calls = 0
        self.model_name = "test-model-v1"

    def extract_structured_data(self, text: str, schema):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise LLMProviderError(
                "Simulated timeout",
                category=LLMFailureCategory.TIMEOUT_ERROR,
            )
        return self.payload


class _FakeSession:
    def __init__(self, handler) -> None:
        self._handler = handler

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute_read(self, fn, *args, **kwargs):
        return fn(_FakeTx(self._handler), *args, **kwargs)

    def execute_write(self, fn, *args, **kwargs):
        return fn(_FakeTx(self._handler), *args, **kwargs)


class _FakeTx:
    def __init__(self, handler) -> None:
        self._handler = handler

    def run(self, cypher, parameters=None, **kwargs):
        merged = dict(parameters or {})
        merged.update(kwargs)
        return _FakeResult(self._handler(cypher, merged))


class _FakeResult:
    def __init__(self, rows) -> None:
        self._rows = list(rows or [])

    def __iter__(self):
        return iter(self._rows)

    def data(self):
        return self._rows

    def single(self):
        return self._rows[0] if self._rows else None

    def consume(self):
        return None


class _FakeNeo4jConn:
    def __init__(self, database: str = "d6cee752", handler=None) -> None:
        self.database = database
        self.closed = False
        self.writes: list[tuple[str, dict]] = []
        self._handler = handler

    def session(self):
        return _FakeSession(self._handle)

    def read_session(self):
        return _FakeSession(self._handle)

    def _handle(self, cypher: str, params: dict):
        self.writes.append((cypher, params))
        if self._handler:
            return self._handler(cypher, params)
        return [{"node_id": "X-1", "relationship_type": "REL"}]

    def close(self):
        self.closed = True


# ---------------------------------------------------------------------------
# B3 & B4: Duplicate Detection and Conservative Chunk Optimization
# ---------------------------------------------------------------------------


def test_document_duplicate_vs_version_and_prepared_derivative(tmp_path: Path) -> None:
    f1 = tmp_path / "ernakulam_ddmp.pdf"
    f2 = tmp_path / "ernakulam_ddmp_copy.pdf"
    f3 = tmp_path / "ernakulam_ddmp_amended.pdf"
    f1.write_bytes(b"%PDF-1.4 original content")
    shutil.copy2(f1, f2)
    f3.write_bytes(b"%PDF-1.4 amended 2025 content")

    id1 = build_document_identity(f1, title="Ernakulam DDMP")
    id2 = build_document_identity(f2, title="Ernakulam DDMP")
    id3 = build_document_identity(f3, title="Ernakulam DDMP", document_version="2025 Amendment", amendment_of=id1.document_id)

    existing = [{"id": id1.document_id, "title": "Ernakulam DDMP", "source": str(f1), "content_sha256": id1.content_sha256}]

    same = classify_document_against_existing(id1, existing)
    assert same.classification == "EXACT_DUPLICATE_SAME_PATH"
    assert same.should_skip_reingestion is True

    renamed = classify_document_against_existing(id2, existing)
    assert renamed.classification == "EXACT_DUPLICATE_RENAMED"
    assert renamed.should_skip_reingestion is True

    amended = classify_document_against_existing(id3, existing)
    assert amended.classification == "DISTINCT_VERSION_OR_AMENDMENT"
    assert amended.should_skip_reingestion is False


def test_chunk_optimization_strips_repeated_headers_preserves_provenance() -> None:
    pages = tuple(
        ExtractedPage(
            page_number=i,
            text=f"KSDMA Header Document Title\nSection {i}: Perandoor canal clearance requires drainage maintenance...\nPage {i}",
        )
        for i in range(1, 5)
    )
    cleaned = TextCleaner().clean_document(
        ExtractedDocument(source_path=Path("doc_a.pdf"), pages=pages),
        remove_repeated_margins=True,
        normalize_ocr_artifacts=True,
    )
    assert all("KSDMA Header" not in p.text for p in cleaned.pages)
    assert all("Section " in p.text for p in cleaned.pages)

    stats = DocumentChunker.analyze_chunk_efficiency(
        [
            DocumentChunk("C1", "DOC-1", "a.pdf", 1, 0, "Identical regulatory text."),
            DocumentChunk("C2", "DOC-2", "b.pdf", 1, 0, "Identical regulatory text."),
        ]
    )
    assert stats["duplicate_chunk_count"] == 1
    assert stats["unique_content_count"] == 1


# ---------------------------------------------------------------------------
# B5 & B6: Entity Resolution & Safe Claim Deduplication
# ---------------------------------------------------------------------------


def test_cross_document_entity_resolution_preserves_jurisdiction_and_ambiguity() -> None:
    resolver = CanonicalEntityResolver()

    p1 = resolver.resolve(label="Infrastructure", raw_name="Thevara-Perandoor Canal", jurisdiction="Kochi")
    p2 = resolver.resolve(label="Infrastructure", raw_name="TP Canal", jurisdiction="Ernakulam District")
    assert p1.entity_id == p2.entity_id
    assert p1.canonical_name == "perandoor canal"

    # Generic concept must NEVER merge into specific Perandoor Canal
    generic = resolver.resolve(label="Infrastructure", raw_name="canal", jurisdiction="Kochi")
    assert generic.entity_id != p1.entity_id

    # Same-name entity in different locations must NOT collide
    loc1 = resolver.resolve(label="Zone", raw_name="Ward 12", jurisdiction="Kochi")
    loc2 = resolver.resolve(label="Zone", raw_name="Ward 12", jurisdiction="Mumbai")
    assert loc1.entity_id != loc2.entity_id

    # Missing jurisdiction on localized alias requires review rather than silent merge
    amb = resolver.resolve(label="Infrastructure", raw_name="TP Canal", jurisdiction=None)
    assert amb.resolution_status == "review_required"


def test_claim_deduplication_preserves_contradictions_dates_and_financial_qualifiers() -> None:
    base = compute_canonical_claim_identity(
        statement="Perandoor canal desilting budget is INR 50 crore allocated in FY 2024-25.",
        subject_entity_id="ENT-1",
    )
    same_reformatted = compute_canonical_claim_identity(
        statement="  perandoor canal desilting budget is INR 50 crore allocated in FY 2024-25  ",
        subject_entity_id="ENT-1",
    )
    assert base.claim_id == same_reformatted.claim_id

    # Contradiction / negation must NEVER collide
    negated = compute_canonical_claim_identity(
        statement="Perandoor canal desilting budget is NOT INR 50 crore allocated in FY 2024-25.",
        subject_entity_id="ENT-1",
    )
    assert negated.claim_id != base.claim_id

    # Allocation vs expenditure & estimate vs approved & different FYs must NEVER collide
    spent = compute_canonical_claim_identity(
        statement="Perandoor canal desilting budget is INR 50 crore expenditure in FY 2024-25.",
        subject_entity_id="ENT-1",
    )
    fy_other = compute_canonical_claim_identity(
        statement="Perandoor canal desilting budget is INR 50 crore allocated in FY 2023-24.",
        subject_entity_id="ENT-1",
    )
    assert spent.claim_id != base.claim_id
    assert fy_other.claim_id != base.claim_id


# ---------------------------------------------------------------------------
# B8 & B9: Persistent Extraction Cache & Embedding Cache
# ---------------------------------------------------------------------------


def test_extraction_cache_reuse_rebinds_provenance_and_rejects_corruption(tmp_path: Path) -> None:
    cache = PersistentExtractionCache(tmp_path / "ext_cache")
    schema_payload = DocumentExtractionSchema.model_validate(
        {
            "entities": [{"name": "Perandoor Canal", "entity_type": "Infrastructure", "properties": {}, "confidence": 0.9}],
            "relationships": [],
            "claims": [
                {
                    "claim_text": "Perandoor Canal requires regular desilting.",
                    "subject_entity": "Perandoor Canal",
                    "evidence_quote": "Perandoor Canal requires regular desilting before monsoon.",
                    "confidence": 0.9,
                }
            ],
        }
    )
    llm = _CountingFakeLLM(schema_payload)
    pipe = ExtractionPipeline(llm, extraction_cache=cache)

    c_doc1 = DocumentChunk("DOC-1-P01-C0000", "DOC-1", "a.pdf", 1, 0, "Perandoor Canal requires regular desilting before monsoon.")
    c_doc2 = DocumentChunk("DOC-2-P05-C0009", "DOC-2", "b.pdf", 5, 9, "Perandoor Canal requires regular desilting before monsoon.")

    out1 = pipe.extract_from_chunk(c_doc1, raise_on_error=True)
    assert llm.calls == 1
    assert pipe.last_execution_telemetry["cache_hit"] is False

    # Second document with identical chunk text reuses LLM cache but rebinds chunk/doc provenance!
    out2 = pipe.extract_from_chunk(c_doc2, raise_on_error=True)
    assert llm.calls == 1
    assert pipe.last_execution_telemetry["cache_hit"] is True
    assert out2["entities"][0].source_chunk_id == "DOC-2-P05-C0009"
    assert out2["evidence"][0].chunk_id == "DOC-2-P05-C0009"
    assert out2["evidence"][0].evidence_id != out1["evidence"][0].evidence_id

    # Corrupt cache file -> cleanly rejected & recomputed
    for json_file in (tmp_path / "ext_cache" / "live").rglob("*.json"):
        data = json.loads(json_file.read_text(encoding="utf-8"))
        data["raw_extraction"]["claims"][0]["claim_text"] = "Tampered text"
        json_file.write_text(json.dumps(data), encoding="utf-8")
    pipe.extract_from_chunk(c_doc1, raise_on_error=True)
    assert llm.calls == 2
    assert cache.corrupted_entries_rejected >= 1


def test_embedding_cache_validation_hit_and_corruption_rejection(tmp_path: Path) -> None:
    inner = _CountingFakeEmbedder()
    cached = CachedEmbeddingModel(inner, tmp_path / "emb_cache")

    vecs1 = cached.embed_batch(["Flood risk in Kochi", "Drainage capacity in Ernakulam"])
    assert len(inner.calls) == 1
    assert cached.cache_misses == 2

    vecs2 = cached.embed_batch(["Flood risk in Kochi", "New text item"])
    assert cached.cache_hits == 1
    assert len(inner.calls) == 2
    assert inner.calls[1] == ["New text item"]
    assert vecs1[0] == vecs2[0]
    assert len(vecs2[0]) == 384
    assert math.isclose(math.sqrt(sum(x * x for x in vecs2[0])), 1.0, abs_tol=1e-4)

    # Corrupt one cached vector -> invalid dim/checksum triggers safe recomputation
    for p in (tmp_path / "emb_cache").rglob("*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        d["vector"] = [0.1, 0.2]
        p.write_text(json.dumps(d), encoding="utf-8")
    before = len(inner.calls)
    recomputed = cached.embed_text("New text item")
    assert len(inner.calls) == before + 1
    assert len(recomputed) == 384


# ---------------------------------------------------------------------------
# B11 & C4: Capacity Guard & Batch Interruption / Recovery
# ---------------------------------------------------------------------------


def test_capacity_guard_enforces_70_percent_budget_and_unknown_storage_policy() -> None:
    guard_warn = AuraDBCapacityGuard(
        max_nodes_quota=100,
        max_relationships_quota=200,
        budget_utilization=0.70,
        max_batch_chunks=10,
        max_projected_batch_growth_nodes=50,
        unknown_storage_policy="warn",
    )
    usage = AuraDBUsageSnapshot(
        database="d6cee752",
        total_nodes=65,
        total_relationships=100,
        label_counts={},
        chunk_count=3,
        total_chunk_chars=3000,
        total_embedding_floats=1152,
        estimated_logical_bytes=12000,
        estimated_index_overhead_bytes=7000,
        physical_storage_available=False,
    )

    # Reusing 3 existing nodes + 2 net new nodes -> 67 <= 70 (approved with physical-unknown warning)
    ok = guard_warn.evaluate_batch_capacity(
        usage=usage,
        candidate_node_ids=["N1", "N2", "N3", "N4", "N5"],
        candidate_relationships=[],
        batch_chunks_count=2,
        batch_text_chars=500,
        batch_embedding_floats=768,
        existing_node_ids={"N1", "N2", "N3"},
        reused_relationships_count=0,
    )
    assert ok.safe_to_proceed is True
    assert ok.net_new_nodes == 2
    assert ok.physical_storage_status == "unavailable_via_driver"

    # Adding 10 net new nodes -> 75 > 70 limit (blocked!)
    blocked = guard_warn.evaluate_batch_capacity(
        usage=usage,
        candidate_node_ids=[f"NEW-{i}" for i in range(10)],
        candidate_relationships=[],
        batch_chunks_count=2,
        batch_text_chars=500,
        batch_embedding_floats=768,
        existing_node_ids=set(),
        reused_relationships_count=0,
    )
    assert blocked.safe_to_proceed is False
    assert blocked.status == "blocked"
    assert any("NODE_BUDGET_EXCEEDED" in r for r in blocked.reasons)


def test_batch_runner_interruption_reconciliation_and_recovery(tmp_path: Path) -> None:
    dataset_root = tmp_path / "ORACLE-Dataset"
    ready_dir = dataset_root / "09_oracle_ready"
    ready_dir.mkdir(parents=True)
    pdf_file = ready_dir / "DOC-sample_B001.pdf"

    import pymupdf

    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((50, 50), "Perandoor Canal requires regular desilting before monsoon.")
    doc.save(pdf_file)
    doc.close()

    file_hash = __import__("hashlib").sha256(pdf_file.read_bytes()).hexdigest()
    prep_id = f"DOC-{file_hash[:16]}"
    (dataset_root / "10_manifests").mkdir(parents=True)
    (dataset_root / "10_manifests" / "approval_manifest.json").write_text(
        json.dumps(
            {
                "records": [
                    {
                        "prepared_document_id": prep_id,
                        "original_document_id": "DOC-orig00000001",
                        "prepared_relative_path": f"09_oracle_ready/{pdf_file.name}",
                        "ready_relative_path": f"09_oracle_ready/{pdf_file.name}",
                        "human_approved": True,
                        "lifecycle_status": "ready_for_ingestion",
                        "evidence_nature": "verbatim_original_text",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    from scripts.ingest_approved_corpus import (
        BatchCheckpointStore,
        reconcile_interrupted_checkpoint,
        run_batch_ingestion,
    )

    schema_payload = DocumentExtractionSchema.model_validate(
        {
            "entities": [{"name": "Perandoor Canal", "entity_type": "Infrastructure", "properties": {}, "confidence": 0.9}],
            "relationships": [],
            "claims": [
                {
                    "claim_text": "Perandoor Canal requires regular desilting.",
                    "subject_entity": "Perandoor Canal",
                    "evidence_quote": "Perandoor Canal requires regular desilting before monsoon.",
                    "confidence": 0.9,
                }
            ],
        }
    )

    def _fake_handler(cypher: str, params: dict):
        if "RETURN count(n) AS total_nodes" in cypher:
            return [{"total_nodes": 32, "total_rels": 48, "chunk_count": 3, "chunk_chars": 3479, "emb_floats": 1152, "ev_chars": 522, "cl_chars": 503, "ent_chars": 529}]
        if "CALL db.labels()" in cypher:
            return [{"label": "Document", "cnt": 1}]
        if "MATCH (d:Document)" in cypher and "content_sha256" in cypher:
            return []
        if "WHERE n.id IN $ids" in cypher:
            return [{"existing_ids": []}]
        if "UNWIND $items AS item" in cypher and "reused_count" in cypher:
            return [{"reused_count": 0}]
        if "MATCH (d:Document {id: $doc_id})" in cypher and "collect(c.id)" in cypher:
            return [{"doc_id": prep_id, "chunk_ids": [f"{prep_id}-P01-C0000"]}]
        return [{"node_id": "OK", "relationship_type": "OK"}]

    conn = _FakeNeo4jConn(database="isolated_test_db", handler=_fake_handler)
    from src.config.settings import Settings

    test_settings = Settings(
        neo4j_uri="neo4j://localhost:7687",
        neo4j_username="neo4j",
        neo4j_password="test-password",
        neo4j_database="isolated_test_db",
    )

    oracle_project_root = Path(__file__).resolve().parent.parent

    # Authorization gate must block unapproved live execution
    with pytest.raises(PermissionError):
        run_batch_ingestion(
            dataset_root=dataset_root,
            oracle_root=oracle_project_root,
            mode="execute",
            approve_batch=False,
            expected_database="isolated_test_db",
            connection=conn,
            settings=test_settings,
            embedder=_CountingFakeEmbedder(),
            llm_provider=_CountingFakeLLM(schema_payload),
        )

    # Simulate commit succeeded before checkpoint update -> reconcile recovers cleanly to verified
    cp_store = BatchCheckpointStore(dataset_root / "14_ingestion_checkpoints")
    cp_store.save(
        prep_id,
        {
            "document_id": prep_id,
            "status": "persistence_pending",
            "source_path": str(pdf_file),
            "chunks": {f"{prep_id}-P01-C0000": {"status": "persistence_pending"}},
            "failures": [],
        },
    )
    reconciled = reconcile_interrupted_checkpoint(
        doc_id=prep_id,
        checkpoint=cp_store.load(prep_id),
        connection=conn,
    )
    assert reconciled["status"] == "verified"

    # Reset checkpoint to failed so retry_failed exercises transient timeout recovery + caching + Neo4j persistence
    cp_store.save(
        prep_id,
        {
            "document_id": prep_id,
            "status": "failed",
            "source_path": str(pdf_file),
            "chunks": {f"{prep_id}-P01-C0000": {"status": "failed"}},
            "failures": [{"chunk_id": f"{prep_id}-P01-C0000", "reason": "simulated_prior_crash"}],
        },
    )

    res = run_batch_ingestion(
        dataset_root=dataset_root,
        oracle_root=oracle_project_root,
        mode="execute",
        approve_batch=True,
        expected_database="isolated_test_db",
        retry_failed=True,
        connection=conn,
        settings=test_settings,
        embedder=_CountingFakeEmbedder(),
        llm_provider=_CountingFakeLLM(schema_payload, fail_times=1),
    )
    assert res["results"][0]["status"] == "verified"

    plan = build_reconstruction_plan(dataset_root=dataset_root, target_database="isolated_test_db")
    assert plan.approved_files_count == 1
    assert plan.extraction_cache_entries >= 1
    assert plan.embedding_cache_entries >= 1


def test_evidence_inspection_resolves_original_provenance_sidecar(tmp_path: Path) -> None:
    prep_pdf = tmp_path / "DOC-prep123.pdf"
    prep_pdf.write_bytes(b"%PDF")
    prep_pdf.with_suffix(".provenance.json").write_text(
        json.dumps(
            {
                "original_document_id": "DOC-orig999",
                "original_document_hash": "abc123",
                "original_pdf_pages": "42",
                "evidence_nature": "verbatim_original_text",
            }
        ),
        encoding="utf-8",
    )

    def _ev_handler(cypher: str, params: dict):
        if "MATCH (ev:Evidence" in cypher:
            return [
                {
                    "evidence_id": "EVD-123",
                    "evidence_quote": "Drainage desilting",
                    "supports": True,
                    "claim_id": "CLM-1",
                    "claim_statement": "Drainage desilting reduces waterlogging.",
                    "claim_confidence": 0.9,
                    "subject_entity_id": "ENT-1",
                    "subject_entity_name": "perandoor canal",
                    "subject_entity_labels": ["Infrastructure"],
                    "chunk_id": "DOC-prep123-P01-C0000",
                    "chunk_text": "Drainage desilting reduces urban flooding.",
                    "page_number": 1,
                    "source_path": str(prep_pdf),
                    "doc_props": {"id": "DOC-prep123", "title": "Prepared", "document_type": "pdf"},
                }
            ]
        return []

    svc = GraphReadService(_FakeNeo4jConn(handler=_ev_handler))  # type: ignore[arg-type]
    ev = svc.get_evidence_by_id("EVD-123")
    assert ev is not None
    assert ev["original_document_id"] == "DOC-orig999"
    assert ev["original_pdf_pages"] == "42"
    assert ev["evidence_nature"] == "verbatim_original_text"
