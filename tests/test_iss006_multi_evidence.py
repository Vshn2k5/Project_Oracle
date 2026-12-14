"""
Targeted Regression Suite for ISS-006: Multi-Evidence Preservation & Provenance Integrity.

Covers all 20 scenarios (EVID-T01 through EVID-T20) using explicit, deterministically
constructed synthetic fixtures completely isolated from the operational Neo4j AuraDB.
"""

from __future__ import annotations

from contextlib import contextmanager
from itertools import permutations
from typing import Any

from fastapi.testclient import TestClient
import pytest

from src.api.main import create_app
from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import (
    DatabaseHealthStatus,
    DatabaseLifecycleManager,
)
from src.models.retrieval import QueryAnalysis, RetrievedChunk, RetrievedContext
from src.retrieval.context_builder import ContextBuilder
from src.retrieval.pipeline import RetrievalPipeline
from src.retrieval.query_analyzer import QueryAnalyzer


class _DummyEmbedder(EmbeddingModel):
    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]


class _ControlledMultiEvidenceConn:
    """In-memory synthetic Neo4jConnection for deterministic offline ISS-006 validation."""

    def __init__(
        self,
        *,
        context_row: dict[str, Any] | None = None,
        vector_rows: list[dict[str, Any]] | None = None,
        keyword_rows: list[dict[str, Any]] | None = None,
        graph_rows: list[dict[str, Any]] | None = None,
        catalog_rows: list[dict[str, Any]] | None = None,
    ) -> None:
        self.context_row = context_row
        self.vector_rows = vector_rows or []
        self.keyword_rows = keyword_rows or []
        self.graph_rows = graph_rows or []
        self.catalog_rows = catalog_rows or [
            {"id": "ENT-CANAL", "labels": ["Infrastructure"], "name": "perandoor canal", "mention_count": 3},
        ]
        self.closed = False

    @property
    def is_closed(self) -> bool:
        return self.closed

    @property
    def database(self) -> str:
        return "synthetic_isolated_db"

    def verify_connectivity(self) -> None:
        return None

    def check_health(self, *, database=None, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            connected=True,
            ready=True,
            database="synthetic_isolated_db",
            uri_scheme="bolt",
            latency_ms=1.0,
            server_agent="SyntheticMock/1.0",
            vector_index_present=True,
            vector_index_state="ONLINE",
            fulltext_index_present=True,
            message="ok",
        )

    def close(self) -> None:
        self.closed = True

    @contextmanager
    def read_session(self, *, database: str | None = None):
        conn = self

        class _Tx:
            def run(self, cypher: str, **params: Any):
                class _Res:
                    def __init__(self, rows: list[dict[str, Any]]) -> None:
                        self._rows = rows

                    def data(self):
                        return list(self._rows)

                    def single(self):
                        return self._rows[0] if self._rows else None

                    def __iter__(self):
                        return iter(self._rows)

                if "OPTIONAL MATCH (c:Chunk)-[:MENTIONS]->(e)" in cypher:
                    return _Res(conn.catalog_rows)
                if "db.index.vector.queryNodes" in cypher:
                    return _Res(conn.vector_rows)
                if "db.index.fulltext.queryNodes" in cypher:
                    return _Res(conn.keyword_rows)
                if "specificity_score" in cypher:
                    return _Res(conn.graph_rows)
                if "collect(DISTINCT entity) AS entities" in cypher:
                    return _Res([conn.context_row] if conn.context_row is not None else [])
                return _Res([])

        class _Sess:
            def execute_read(self, fn, *args, **kwargs):
                return fn(_Tx(), *args, **kwargs)

        yield _Sess()

    @contextmanager
    def session(self, *, database: str | None = None):
        with self.read_session(database=database) as s:
            yield s


def _chunk(
    chunk_id: str,
    text: str,
    page_number: int,
    document_id: str,
    source_path: str,
    *,
    source_title: str | None = None,
    score: float = 0.9,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text=text,
        page_number=page_number,
        document_id=document_id,
        source_path=source_path,
        vector_score_raw=score,
        keyword_score_raw=1.5,
        graph_score_raw=1.0,
        vector_score_normalized=1.0,
        keyword_score_normalized=1.0,
        graph_score_normalized=1.0,
        final_score=score,
        retrieval_sources=("vector", "keyword", "graph"),
        source_title=source_title or document_id,
    )


def _query(text: str = "perandoor canal budget") -> QueryAnalysis:
    return QueryAnalyzer(known_entities={"perandoor canal"}).analyze(text)


def _build_repro_fixture() -> tuple[list[RetrievedChunk], dict[str, Any]]:
    """Synthetic fixture matching Phase C minimum reproduction scenario (C001 + E001, E002, E003)."""
    chunks = [
        _chunk(
            "CHK-D001-P05",
            "Synthetic test: Perandoor Canal widening received approved budget of INR 12 crore in FY 2024-25.",
            5,
            "D001",
            "synthetic/d001.pdf",
            source_title="Synthetic Doc D001",
            score=0.95,
        ),
        _chunk(
            "CHK-D002-P12",
            "Synthetic test: State review confirms Perandoor Canal widening received approved budget of INR 12 crore.",
            12,
            "D002",
            "synthetic/d002.pdf",
            source_title="Synthetic Doc D002",
            score=0.88,
        ),
        _chunk(
            "CHK-D003-P03",
            "Synthetic test: Audit note states Perandoor Canal widening funds remain pending approval and revised to INR 9 crore.",
            3,
            "D003",
            "synthetic/d003.pdf",
            source_title="Synthetic Doc D003",
            score=0.82,
        ),
    ]
    ctx_row = {
        "entities": [
            {"id": "ENT-CANAL", "name": "perandoor canal", "labels": ["Infrastructure"], "source_chunk_id": "CHK-D001-P05"},
        ],
        "relationships": [],
        "claims": [
            {
                "id": "C001",
                "statement": "Perandoor Canal widening budget status is documented across official records.",
                "subject_entity_id": "ENT-CANAL",
                "source_chunk_id": "CHK-D001-P05",
                "confidence": 0.9,
            }
        ],
        "evidence": [
            {
                "id": "E001",
                "claim_id": "C001",
                "chunk_id": "CHK-D001-P05",
                "text": "Perandoor Canal widening received approved budget of INR 12 crore in FY 2024-25.",
                "supports": True,
            },
            {
                "id": "E002",
                "claim_id": "C001",
                "chunk_id": "CHK-D002-P12",
                "text": "State review confirms Perandoor Canal widening received approved budget of INR 12 crore.",
                "supports": True,
            },
            {
                "id": "E003",
                "claim_id": "C001",
                "chunk_id": "CHK-D003-P03",
                "text": "Audit note states Perandoor Canal widening funds remain pending approval and revised to INR 9 crore.",
                "supports": False,
            },
        ],
        "sources": [
            {"id": "D001", "title": "Synthetic Doc D001"},
            {"id": "D002", "title": "Synthetic Doc D002"},
            {"id": "D003", "title": "Synthetic Doc D003"},
        ],
    }
    return chunks, ctx_row


class TestISS006MultiEvidenceScenarios:
    def test_evid_t01_no_evidence(self) -> None:
        chunks = [_chunk("CHK-1", "Canal needs dredging.", 2, "D1", "synthetic/d1.pdf")]
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [{"id": "ENT-CANAL", "name": "perandoor canal", "source_chunk_id": "CHK-1"}],
                "relationships": [],
                "claims": [{"id": "C-NO-EV", "statement": "Canal needs dredging.", "subject_entity_id": "ENT-CANAL", "source_chunk_id": "CHK-1"}],
                "evidence": [],
                "sources": [{"id": "D1", "title": "D1"}],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        assert out["claims"] == []
        assert out["evidence"] == []
        assert out["context_metadata"]["retained_evidence_count"] == 0

    def test_evid_t02_singleton_evidence(self) -> None:
        chunks = [_chunk("CHK-1", "Perandoor Canal flood gate requires repair.", 4, "D1", "synthetic/d1.pdf")]
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [{"id": "ENT-CANAL", "name": "perandoor canal", "source_chunk_id": "CHK-1"}],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Flood gate requires repair.", "subject_entity_id": "ENT-CANAL", "source_chunk_id": "CHK-1"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "CHK-1", "text": "Perandoor Canal flood gate requires repair.", "supports": True}],
                "sources": [{"id": "D1", "title": "Doc 1"}],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        assert [c["id"] for c in out["claims"]] == ["C1"]
        assert [e["id"] for e in out["evidence"]] == ["E1"]
        assert out["claims"][0]["evidence_ids"] == ["E1"]
        assert out["evidence"][0]["claim_ids"] == ["C1"]
        assert out["evidence"][0]["page_number"] == 4
        assert out["evidence"][0]["document_id"] == "D1"

    def test_evid_t03_multiple_evidence_records(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        out = ContextBuilder(_ControlledMultiEvidenceConn(context_row=ctx_row)).build_context(  # type: ignore[arg-type]
            chunks, query=_query()
        )
        assert [c["id"] for c in out["claims"]] == ["C001"]
        assert [e["id"] for e in out["evidence"]] == ["E001", "E002", "E003"]
        assert out["claims"][0]["evidence_ids"] == ["E001", "E002", "E003"]
        assert out["claims"][0]["evidence_count"] == 3
        assert out["context_metadata"]["retained_evidence_count"] == 3
        assert out["context_metadata"]["omitted_evidence_count"] == 0

    def test_evid_t04_multiple_records_from_one_document(self) -> None:
        chunks = [
            _chunk("CHK-A", "Section 1 notes siltation in reach 1.", 3, "DOC-SINGLE", "synthetic/single.pdf", score=0.92),
            _chunk("CHK-B", "Section 4 notes blockage near bridge pier.", 18, "DOC-SINGLE", "synthetic/single.pdf", score=0.84),
        ]
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [{"id": "ENT-CANAL", "name": "perandoor canal", "source_chunk_id": "CHK-A"}],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Canal has siltation and blockage.", "subject_entity_id": "ENT-CANAL", "source_chunk_id": "CHK-A"}],
                "evidence": [
                    {"id": "E-A", "claim_id": "C1", "chunk_id": "CHK-A", "text": "Section 1 notes siltation in reach 1.", "supports": True},
                    {"id": "E-B", "claim_id": "C1", "chunk_id": "CHK-B", "text": "Section 4 notes blockage near bridge pier.", "supports": True},
                ],
                "sources": [{"id": "DOC-SINGLE", "title": "Single Comprehensive Report"}],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        assert [e["id"] for e in out["evidence"]] == ["E-A", "E-B"]
        assert [(e["chunk_id"], e["page_number"], e["document_id"]) for e in out["evidence"]] == [
            ("CHK-A", 3, "DOC-SINGLE"),
            ("CHK-B", 18, "DOC-SINGLE"),
        ]

    def test_evid_t05_evidence_from_multiple_documents(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        out = ContextBuilder(_ControlledMultiEvidenceConn(context_row=ctx_row)).build_context(  # type: ignore[arg-type]
            chunks, query=_query()
        )
        assert {e["document_id"] for e in out["evidence"]} == {"D001", "D002", "D003"}
        assert {e["page_number"] for e in out["evidence"]} == {5, 12, 3}

    def test_evid_t06_exact_duplicate_evidence(self) -> None:
        chunks = [_chunk("CHK-1", "Exact duplicate quote passage.", 7, "D1", "synthetic/d1.pdf")]
        dup = {"id": "E-DUP", "claim_id": "C1", "chunk_id": "CHK-1", "text": "Exact duplicate quote passage.", "supports": True}
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Statement", "subject_entity_id": "ENT-1", "source_chunk_id": "CHK-1"}],
                "evidence": [dict(dup), dict(dup), dict(dup)],
                "sources": [{"id": "D1", "title": "Doc 1"}],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        assert [e["id"] for e in out["evidence"]] == ["E-DUP"]
        assert out["context_metadata"]["input_evidence_count"] == 3
        assert out["context_metadata"]["distinct_evidence_count"] == 1
        assert out["context_metadata"]["deduplicated_evidence_count"] == 2
        assert out["context_metadata"]["retained_evidence_count"] == 1

    def test_evid_t07_identical_quotations_with_distinct_sources(self) -> None:
        shared_quote = "Desilting completion is mandatory prior to May 31 monsoon onset."
        chunks = [
            _chunk("CHK-DOC1", shared_quote, 9, "DOC-A", "synthetic/a.pdf", source_title="State Circular", score=0.9),
            _chunk("CHK-DOC2", shared_quote, 22, "DOC-B", "synthetic/b.pdf", source_title="District Order", score=0.85),
        ]
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Desilting must complete before May 31.", "subject_entity_id": "ENT-1", "source_chunk_id": "CHK-DOC1"}],
                "evidence": [
                    {"id": "EV-DOC-A", "claim_id": "C1", "chunk_id": "CHK-DOC1", "text": shared_quote, "supports": True, "original_pdf_pages": [9]},
                    {"id": "EV-DOC-B", "claim_id": "C1", "chunk_id": "CHK-DOC2", "text": shared_quote, "supports": True, "original_pdf_pages": [22]},
                ],
                "sources": [{"id": "DOC-A", "title": "State Circular"}, {"id": "DOC-B", "title": "District Order"}],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        assert [e["id"] for e in out["evidence"]] == ["EV-DOC-A", "EV-DOC-B"]
        assert [(e["document_id"], e["page_number"], e["original_pdf_pages"]) for e in out["evidence"]] == [
            ("DOC-A", 9, [9]),
            ("DOC-B", 22, [22]),
        ]

    def test_evid_t08_multiple_claims_distinct_evidence(self) -> None:
        chunks = [_chunk("CHK-1", "Pumping station costs INR 4 Cr. Embankment is 2 km.", 5, "D1", "synthetic/d1.pdf")]
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [
                    {"id": "C-PUMP", "statement": "Pumping station costs INR 4 Cr.", "subject_entity_id": "ENT-1", "source_chunk_id": "CHK-1"},
                    {"id": "C-BANK", "statement": "Embankment is 2 km.", "subject_entity_id": "ENT-2", "source_chunk_id": "CHK-1"},
                ],
                "evidence": [
                    {"id": "E-P1", "claim_id": "C-PUMP", "chunk_id": "CHK-1", "text": "Pumping station costs INR 4 Cr.", "supports": True},
                    {"id": "E-P2", "claim_id": "C-PUMP", "chunk_id": "CHK-1", "text": "Pumping station", "supports": True},
                    {"id": "E-B1", "claim_id": "C-BANK", "chunk_id": "CHK-1", "text": "Embankment is 2 km.", "supports": True},
                ],
                "sources": [],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        claims_map = {c["id"]: c for c in out["claims"]}
        assert sorted(claims_map["C-PUMP"]["evidence_ids"]) == ["E-P1", "E-P2"]
        assert claims_map["C-BANK"]["evidence_ids"] == ["E-B1"]

    def test_evid_t09_shared_evidence_across_claims(self) -> None:
        chunks = [_chunk("CHK-1", "Joint directive covers both drainage clearance and embankment strengthening.", 8, "D1", "synthetic/d1.pdf")]
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [
                    {"id": "C-DRAIN", "statement": "Joint directive covers drainage clearance.", "subject_entity_id": "ENT-1", "source_chunk_id": "CHK-1"},
                    {"id": "C-EMB", "statement": "Joint directive covers embankment strengthening.", "subject_entity_id": "ENT-2", "source_chunk_id": "CHK-1"},
                ],
                "evidence": [
                    {"id": "E-SHARED", "claim_id": "C-DRAIN", "chunk_id": "CHK-1", "text": "Joint directive covers both drainage clearance and embankment strengthening.", "supports": True},
                ],
                "claim_evidence_links": [
                    {"claim_id": "C-DRAIN", "evidence_id": "E-SHARED"},
                    {"claim_id": "C-EMB", "evidence_id": "E-SHARED"},
                ],
                "sources": [],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        assert len(out["claims"]) == 2
        assert len(out["evidence"]) == 1  # Shared node not duplicated in output list
        assert out["claims"][0]["evidence_ids"] == ["E-SHARED"]
        assert out["claims"][1]["evidence_ids"] == ["E-SHARED"]
        assert sorted(out["evidence"][0]["claim_ids"]) == ["C-DRAIN", "C-EMB"]

    def test_evid_t10_corroborating_passages(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        out = ContextBuilder(_ControlledMultiEvidenceConn(context_row=ctx_row)).build_context(  # type: ignore[arg-type]
            chunks, query=_query()
        )
        supporting = [e for e in out["evidence"] if e.get("supports") is True]
        assert [e["id"] for e in supporting] == ["E001", "E002"]

    def test_evid_t11_potentially_contradictory_passages(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        out = ContextBuilder(_ControlledMultiEvidenceConn(context_row=ctx_row)).build_context(  # type: ignore[arg-type]
            chunks, query=_query()
        )
        by_id = {e["id"]: e for e in out["evidence"]}
        assert by_id["E001"]["supports"] is True
        assert by_id["E003"]["supports"] is False
        assert "INR 12 crore" in by_id["E001"]["text"]
        assert "INR 9 crore" in by_id["E003"]["text"]

    def test_evid_t12_conflicting_evidence_identity(self) -> None:
        chunks = [_chunk("CHK-1", "Passage A. Passage B.", 1, "D1", "synthetic/d1.pdf")]
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Claim", "subject_entity_id": "ENT-1", "source_chunk_id": "CHK-1"}],
                "evidence": [
                    {"id": "EV-CONFLICT", "claim_id": "C1", "chunk_id": "CHK-1", "text": "Passage A.", "supports": True},
                    {"id": "EV-CONFLICT", "claim_id": "C1", "chunk_id": "CHK-1", "text": "Passage B altered!", "supports": False},
                ],
                "sources": [],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        assert out["evidence"] == []
        assert out["claims"] == []  # Refuses to silently pick either version of EV-CONFLICT
        assert out["context_metadata"]["conflicting_evidence_ids"] == ["EV-CONFLICT"]
        assert any("EV-CONFLICT" in w for w in out["warnings"])

    def test_evid_t13_missing_provenance_fields_and_malformed_id(self) -> None:
        chunks = [_chunk("CHK-X", "Text body", 4, "D1", "synthetic/d1.pdf")]
        conn = _ControlledMultiEvidenceConn(
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Claim with sparse evidence metadata.", "subject_entity_id": "ENT-1", "source_chunk_id": "CHK-X"}],
                "evidence": [
                    {"id": "", "claim_id": "C1", "chunk_id": "CHK-X", "text": "Malformed without id"},
                    {"id": "EV-SPARSE", "claim_id": "C1", "chunk_id": "CHK-OFF-CHUNK", "text": "Off-chunk sparse evidence"},
                ],
                "sources": [],
            }
        )
        out = ContextBuilder(conn).build_context(chunks, query=_query())  # type: ignore[arg-type]
        assert [e["id"] for e in out["evidence"]] == ["EV-SPARSE"]
        assert out["evidence"][0].get("page_number") is None  # Not fabricated!
        assert out["evidence"][0].get("document_id") is None  # Not fabricated!
        assert out["context_metadata"]["malformed_evidence_count"] == 1
        assert any("malformed" in w.lower() for w in out["warnings"])

    def test_evid_t14_deterministic_ordering_under_permuted_inputs(self) -> None:
        chunks, base_row = _build_repro_fixture()
        expected_order: list[str] | None = None
        for perm in permutations(base_row["evidence"]):
            row_copy = dict(base_row)
            row_copy["evidence"] = list(perm)
            out = ContextBuilder(_ControlledMultiEvidenceConn(context_row=row_copy)).build_context(  # type: ignore[arg-type]
                chunks, query=_query()
            )
            order = [e["id"] for e in out["evidence"]]
            if expected_order is None:
                expected_order = order
            else:
                assert order == expected_order
        assert expected_order == ["E001", "E002", "E003"]

    def test_evid_t15_context_budget_sufficient(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        out = ContextBuilder(
            _ControlledMultiEvidenceConn(context_row=ctx_row),  # type: ignore[arg-type]
            max_evidence=3,
            max_total_chars=5000,
        ).build_context(chunks, query=_query())
        assert len(out["evidence"]) == 3
        assert out["context_metadata"]["evidence_truncated"] is False

    def test_evid_t16_exact_budget_boundary(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        exact_chars = (
            sum(len(c.text) for c in chunks)
            + len(ctx_row["claims"][0]["statement"])
            + sum(len(e["text"]) for e in ctx_row["evidence"])
        )
        out = ContextBuilder(
            _ControlledMultiEvidenceConn(context_row=ctx_row),  # type: ignore[arg-type]
            max_claims=1,
            max_evidence=3,
            max_total_chars=exact_chars,
        ).build_context(chunks, query=_query())
        assert [e["id"] for e in out["evidence"]] == ["E001", "E002", "E003"]
        assert out["context_metadata"]["omitted_evidence_count"] == 0
        assert out["context_metadata"]["evidence_truncated"] is False

    def test_evid_t17_context_budget_exceeded_tracks_intentional_omissions(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        # Cap by max_evidence=2
        out_count = ContextBuilder(
            _ControlledMultiEvidenceConn(context_row=ctx_row),  # type: ignore[arg-type]
            max_evidence=2,
        ).build_context(chunks, query=_query())
        assert [e["id"] for e in out_count["evidence"]] == ["E001", "E002"]
        assert out_count["claims"][0]["evidence_ids"] == ["E001", "E002"]
        assert out_count["claims"][0]["omitted_evidence_count"] == 1
        assert out_count["context_metadata"]["evidence_truncated"] is True
        assert out_count["context_metadata"]["omitted_evidence_ids"] == ["E003"]
        assert out_count["context_metadata"]["truncation_reasons"] == ["max_evidence"]

        # Cap by max_total_chars admitting E001 & E002 but truncating E003
        char_cap_for_two = (
            sum(len(c.text) for c in chunks)
            + len(ctx_row["claims"][0]["statement"])
            + len(ctx_row["evidence"][0]["text"])
            + len(ctx_row["evidence"][1]["text"])
        )
        out_chars = ContextBuilder(
            _ControlledMultiEvidenceConn(context_row=ctx_row),  # type: ignore[arg-type]
            max_evidence=15,
            max_total_chars=char_cap_for_two,
        ).build_context(chunks, query=_query())
        assert [e["id"] for e in out_chars["evidence"]] == ["E001", "E002"]
        assert out_chars["context_metadata"]["omitted_evidence_ids"] == ["E003"]
        assert out_chars["context_metadata"]["truncation_reasons"] == ["max_total_chars"]

    def test_evid_t18_api_serialization_preserves_multi_evidence_and_compatibility(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        chunks, ctx_row = _build_repro_fixture()
        conn = _ControlledMultiEvidenceConn(
            context_row=ctx_row,
            vector_rows=[
                {"chunk_id": c.chunk_id, "text": c.text, "page_number": c.page_number, "document_id": c.document_id, "source_path": c.source_path, "source_title": c.source_title, "score": c.vector_score_raw}
                for c in chunks
            ],
            keyword_rows=[
                {"chunk_id": "CHK-D001-P05", "text": chunks[0].text, "page_number": 5, "document_id": "D001", "source_path": "synthetic/d001.pdf", "source_title": "Synthetic Doc D001", "score": 2.5},
            ],
        )

        monkeypatch.setattr(DatabaseLifecycleManager, "startup", lambda self, verify=True: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "health", lambda self, **kw: conn.check_health(**kw))
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: conn.close())

        settings = Settings(
            neo4j_uri="neo4j+s://mock.databases.neo4j.io",
            neo4j_username="neo4j",
            neo4j_password="synthetic-test-password",
            neo4j_database="synthetic_isolated_db",
        )
        app = create_app(settings=settings, embedder=_DummyEmbedder())

        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/retrieval/search",
                json={"query": "perandoor canal budget", "top_k": 5},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["retrieval_status"] == "success"
            assert [e["id"] for e in body["evidence"]] == ["E001", "E002", "E003"]
            assert body["claims"][0]["evidence_ids"] == ["E001", "E002", "E003"]
            assert body["context_metadata"]["retained_evidence_count"] == 3
            assert body["context_metadata"]["distinct_evidence_count"] == 3
            assert all(e["claim_id"] == "C001" for e in body["evidence"])

    def test_evid_t19_graph_and_hybrid_retrieval_integration(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        conn = _ControlledMultiEvidenceConn(
            context_row=ctx_row,
            vector_rows=[
                {"chunk_id": c.chunk_id, "text": c.text, "page_number": c.page_number, "document_id": c.document_id, "source_path": c.source_path, "source_title": c.source_title, "score": c.vector_score_raw}
                for c in chunks
            ],
            graph_rows=[
                {"chunk_id": "CHK-D001-P05", "text": chunks[0].text, "page_number": 5, "document_id": "D001", "source_path": "synthetic/d001.pdf", "source_title": "Synthetic Doc D001", "matched_entity_ids": ["ENT-CANAL"], "matched_entity_names": ["perandoor canal"], "distinct_entity_hits": 1, "specificity_score": 0.8},
                {"chunk_id": "CHK-D002-P12", "text": chunks[1].text, "page_number": 12, "document_id": "D002", "source_path": "synthetic/d002.pdf", "source_title": "Synthetic Doc D002", "matched_entity_ids": ["ENT-CANAL"], "matched_entity_names": ["perandoor canal"], "distinct_entity_hits": 1, "specificity_score": 0.7},
                {"chunk_id": "CHK-D003-P03", "text": chunks[2].text, "page_number": 3, "document_id": "D003", "source_path": "synthetic/d003.pdf", "source_title": "Synthetic Doc D003", "matched_entity_ids": ["ENT-CANAL"], "matched_entity_names": ["perandoor canal"], "distinct_entity_hits": 1, "specificity_score": 0.6},
            ],
        )
        settings = Settings(
            neo4j_uri="neo4j+s://mock.databases.neo4j.io",
            neo4j_username="neo4j",
            neo4j_password="synthetic-test-password",
            neo4j_database="synthetic_isolated_db",
        )
        pipe = RetrievalPipeline(conn, settings, embedder=_DummyEmbedder())  # type: ignore[arg-type]
        ctx = pipe.retrieve("perandoor canal budget", top_k=5)
        assert isinstance(ctx, RetrievedContext)
        assert ctx.retrieval_status == "success"
        assert len(ctx.claims) == 1
        assert [e["id"] for e in ctx.evidence] == ["E001", "E002", "E003"]
        assert ctx.context_metadata["retained_evidence_count"] == 3

    def test_evid_t20_downstream_compatibility_and_agent_consumption(self) -> None:
        chunks, ctx_row = _build_repro_fixture()
        conn = _ControlledMultiEvidenceConn(
            context_row=ctx_row,
            vector_rows=[
                {"chunk_id": c.chunk_id, "text": c.text, "page_number": c.page_number, "document_id": c.document_id, "source_path": c.source_path, "source_title": c.source_title, "score": c.vector_score_raw}
                for c in chunks
            ],
        )
        settings = Settings(
            neo4j_uri="neo4j+s://mock.databases.neo4j.io",
            neo4j_username="neo4j",
            neo4j_password="synthetic-test-password",
            neo4j_database="synthetic_isolated_db",
        )
        ctx = RetrievalPipeline(conn, settings, embedder=_DummyEmbedder()).retrieve("perandoor canal", top_k=5)  # type: ignore[arg-type]

        # Future agent consumption pattern via claim -> evidence_ids lookup
        ev_index = {ev["id"]: ev for ev in ctx.evidence}
        for claim in ctx.claims:
            associated = [ev_index[eid] for eid in claim["evidence_ids"]]
            assert len(associated) == 3
            assert all(claim["id"] in item["claim_ids"] for item in associated)
            assert {item["document_id"] for item in associated} == {"D001", "D002", "D003"}
