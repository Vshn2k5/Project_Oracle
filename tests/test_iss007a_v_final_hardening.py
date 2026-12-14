"""
Focused Regression Suite for R1.2-V Final Targeted Hardening (VFY-R01 .. VFY-R03).

Covers all 20 mandatory regression scenarios (Section 6) plus cross-stage
quarantine isolation (Section 7) across both ResultFusionEngine.fuse() and
RetrievalPipeline.retrieve() / FastAPI TestClient.
"""

from __future__ import annotations

from contextlib import contextmanager
from itertools import permutations
import math
from typing import Any

from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable  # noqa: F401
import pytest

from src.api.main import create_app
from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import DatabaseHealthStatus, DatabaseLifecycleManager
from src.retrieval.context_builder import _resolve_quote_span
from src.retrieval.fusion import SCORING_CONTRACT_VERSION, ResultFusionEngine
from src.retrieval.pipeline import RetrievalPipeline


class _StubEmbedder(EmbeddingModel):
    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]


class _IsoReadConn:
    """Offline read-only mock Neo4j connection for production-path testing."""

    database = "r12v_final_db"

    def __init__(
        self,
        *,
        vector_rows: list[dict[str, Any]] | None = None,
        keyword_rows: list[dict[str, Any]] | None = None,
        graph_rows: list[dict[str, Any]] | None = None,
        context_row: dict[str, Any] | None = None,
    ) -> None:
        self.vector_rows = vector_rows or []
        self.keyword_rows = keyword_rows or []
        self.graph_rows = graph_rows or []
        self.context_row = context_row

    def verify_connectivity(self) -> None:
        pass

    def check_health(self, *, database=None, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            connected=True,
            ready=True,
            database="r12v_final_db",
            uri_scheme="bolt",
            latency_ms=1.0,
            vector_index_present=True,
            vector_index_state="ONLINE",
            fulltext_index_present=True,
            message="ok",
        )

    def close(self) -> None:
        pass

    @contextmanager
    def read_session(self, *, database: str | None = None):
        conn = self

        class _Tx:
            def run(self, cypher: str, **params: Any):
                class _R:
                    def __init__(self, rows: list[dict[str, Any]]) -> None:
                        self._rows = rows

                    def data(self):
                        return list(self._rows)

                    def single(self):
                        return self._rows[0] if self._rows else None

                    def __iter__(self):
                        return iter(self._rows)

                if "OPTIONAL MATCH (c:Chunk)-[:MENTIONS]->(e)" in cypher:
                    return _R([])
                if "db.index.vector.queryNodes" in cypher:
                    return _R(conn.vector_rows)
                if "db.index.fulltext.queryNodes" in cypher:
                    return _R(conn.keyword_rows)
                if "specificity_score" in cypher:
                    return _R(conn.graph_rows)
                if "collect(DISTINCT entity) AS entities" in cypher:
                    return _R([conn.context_row] if conn.context_row else [])
                return _R([])

        class _S:
            def execute_read(self, fn, *a, **k):
                return fn(_Tx(), *a, **k)

        yield _S()

    @contextmanager
    def session(self, *, database: str | None = None):
        with self.read_session(database=database) as s:
            yield s


def _settings(**overrides: Any) -> Settings:
    cfg: dict[str, Any] = {
        "neo4j_uri": "bolt://127.0.0.1:7687",
        "neo4j_username": "neo4j",
        "neo4j_password": "synthetic-r12v-password",
        "neo4j_database": "r12v_final_db",
        "vector_weight": 0.5,
        "keyword_weight": 0.2,
        "graph_weight": 0.3,
        "vector_score_threshold": 0.62,
        "keyword_score_threshold": 0.60,
    }
    cfg.update(overrides)
    return Settings(**cfg)


def _cand(cid: str, raw: float = 0.80, **fields: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "chunk_id": cid,
        "raw_score": raw,
        "text": "Text Alpha",
        "document_id": "D1",
        "page_number": 1,
        "source_path": "synthetic/D1.pdf",
    }
    row.update(fields)
    return row


class TestResidualProvenanceDeterminism:
    """Scenarios 1-5 & 15-17: VFY-R01 canonical metadata vs exact text preservation."""

    def test_01_whitespace_variant_text_quarantined_both_orders_and_single_verbatim(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        rec_a = _cand("C1", 0.80, text="Text Alpha")
        rec_b = _cand("C1", 0.80, text=" Text Alpha ")

        out_ab = eng.fuse([rec_a, rec_b], [], [], top_k=5)
        c_ab = eng.last_metadata_conflict_count
        ids_ab = eng.last_metadata_conflict_chunk_ids

        out_ba = eng.fuse([rec_b, rec_a], [], [], top_k=5)
        c_ba = eng.last_metadata_conflict_count
        ids_ba = eng.last_metadata_conflict_chunk_ids

        assert out_ab == out_ba == []
        assert c_ab == c_ba == 1
        assert ids_ab == ids_ba == ("C1",)

        # Single verbatim text with leading/trailing spaces MUST NOT be stripped
        single = eng.fuse([rec_b], [], [], top_k=5)
        assert len(single) == 1
        assert single[0].text == " Text Alpha "
        assert eng.last_metadata_conflict_count == 0

    def test_02_equivalent_optional_metadata_canonicalized_both_orders(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        clean_meta = _cand(
            "C1", 0.80,
            document_id="D1",
            source_path="synthetic/D1.pdf",
            source_title="Municipal Report",
            source_origin="official_report",
            review_status="verified",
        )
        padded_meta = _cand(
            "C1", 0.85,
            document_id=" D1 ",
            source_path="  synthetic/D1.pdf  ",
            source_title="\tMunicipal Report ",
            source_origin=" official_report ",
            review_status=" verified\n",
        )
        out_ab = eng.fuse([clean_meta, padded_meta], [], [], top_k=5)
        out_ba = eng.fuse([padded_meta, clean_meta], [], [], top_k=5)

        assert out_ab == out_ba
        assert len(out_ab) == 1
        c = out_ab[0]
        assert c.document_id == "D1"
        assert c.source_path == "synthetic/D1.pdf"
        assert c.source_title == "Municipal Report"
        assert c.source_origin == "official_report"
        assert c.review_status == "verified"
        assert eng.last_metadata_conflict_count == 0

    def test_03_incompatible_original_text_quarantined_both_orders(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        a = _cand("C1", 0.70, text="Rs 12 crore approved")
        b = _cand("C1", 0.90, text="Rs 42 crore approved")
        assert eng.fuse([a, b], [], [], top_k=5) == []
        assert eng.last_metadata_conflict_chunk_ids == ("C1",)
        assert eng.fuse([b, a], [], [], top_k=5) == []
        assert eng.last_metadata_conflict_chunk_ids == ("C1",)

    def test_04_cross_channel_provenance_inconsistency_in_pipeline(self) -> None:
        conn = _IsoReadConn(
            vector_rows=[{"chunk_id": "C1", "text": "Text Alpha", "page_number": 1, "document_id": "D1", "source_path": "D1.pdf", "score": 0.85}],
            keyword_rows=[{"chunk_id": "C1", "text": " Text Alpha ", "page_number": 1, "document_id": "D1", "source_path": "D1.pdf", "score": 1.8}],
        )
        ctx = RetrievalPipeline(conn, _settings(), embedder=_StubEmbedder()).retrieve("Text Alpha", top_k=5)  # type: ignore[arg-type]
        assert ctx.chunks == ()
        assert ctx.scoring_metadata["metadata_conflicts_quarantined"] == 1
        assert ctx.scoring_metadata["conflicting_chunk_ids"] == ["C1"]

    def test_05_sparse_optional_metadata_merging_both_orders(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        sparse = {
            "chunk_id": "C-SP", "raw_score": 0.78, "text": None,
            "document_id": None, "page_number": None, "source_path": "", "source_title": None,
        }
        rich_kw = {
            "chunk_id": "C-SP", "raw_score": 2.0, "text": "Exact passage text.",
            "document_id": " D-SP ", "page_number": 4, "source_path": "sp.pdf ", "source_title": " Sparse Doc ",
        }
        rich_vec = {**rich_kw, "raw_score": 0.88}
        r_vec_first = eng.fuse([sparse], [rich_kw], [], top_k=5)
        r_kw_first = eng.fuse([], [rich_kw], [sparse], top_k=5)
        r_rev = eng.fuse([rich_vec, sparse], [], [], top_k=5)
        r_fwd = eng.fuse([sparse, rich_vec], [], [], top_k=5)
        assert r_fwd == r_rev
        assert r_vec_first[0].text == "Exact passage text."
        assert r_kw_first[0].text == "Exact passage text."
        c = r_fwd[0]
        assert c.text == "Exact passage text."
        assert c.document_id == "D-SP"
        assert c.page_number == 4
        assert c.source_path == "sp.pdf"
        assert c.source_title == "Sparse Doc"

    def test_15_deterministic_permutations_across_mixed_pool(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        pool = [
            _cand("C1", 0.75, source_title=" Title 1 ", entity_ids=("E2",)),
            _cand("C1", 0.85, source_title="Title 1", entity_ids=("E1",)),
            _cand("C2", 0.90, text="Conflict A"),
            _cand("C2", 0.65, text=" Conflict A "),
            _cand("C3", 0.70, page_number=3, source_title=None),
        ]
        baseline = eng.fuse(pool, [], [], top_k=5)
        base_conflicts = eng.last_metadata_conflict_chunk_ids
        assert [c.chunk_id for c in baseline] == ["C1", "C3"]
        assert base_conflicts == ("C2",)
        for perm in permutations(pool):
            out = eng.fuse(list(perm), [], [], top_k=5)
            assert out == baseline
            assert eng.last_metadata_conflict_chunk_ids == base_conflicts

    def test_16_exact_source_quotation_and_span_offset_preservation(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        raw_chunk_text = "  Kochi Municipal Corporation approved Rs 42 crore."
        out = eng.fuse([_cand("C-WS", 0.85, text=raw_chunk_text)], [], [], top_k=5)
        assert len(out) == 1
        assert out[0].text == raw_chunk_text
        span = _resolve_quote_span(out[0].text, "Kochi Municipal Corporation approved Rs 42 crore.")
        assert span == [2, len(raw_chunk_text)]
        assert out[0].text[span[0]:span[1]] == "Kochi Municipal Corporation approved Rs 42 crore."

    def test_17_no_fabricated_evidence_or_source_identity(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        minimal = {"chunk_id": "C-MIN", "raw_score": 0.75, "text": "Only text."}
        out = eng.fuse([minimal], [], [], top_k=5)
        assert len(out) == 1
        c = out[0]
        assert c.document_id == ""
        assert c.source_path == ""
        assert c.source_title is None
        assert c.source_origin is None
        assert c.review_status is None
        assert c.page_number == 0


class TestPageNumberAndMalformedTypeValidation:
    """Scenarios 6-14: VFY-R02 & VFY-R03 strict positive-int page validation and type hardening."""

    @pytest.mark.parametrize("valid_page", [1, 4, 10, 250])
    def test_06_valid_integer_page_references(self, valid_page: int) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C1", 0.80, page_number=valid_page)], [], [], top_k=5)
        assert len(out) == 1
        assert out[0].page_number == valid_page
        assert eng.last_metadata_conflict_count == 0

    @pytest.mark.parametrize("frac_page", [1.9, 1.5, 0.5, 1.0, 2.0])
    def test_07_fractional_or_float_page_reference_quarantined(self, frac_page: float) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C-FRAC", 0.85, page_number=frac_page)], [], [], top_k=5)
        assert out == []
        assert eng.last_metadata_conflict_chunk_ids == ("C-FRAC",)

        conn = _IsoReadConn(
            vector_rows=[{"chunk_id": "C-FRAC", "text": "Text Alpha", "page_number": frac_page, "document_id": "D1", "source_path": "D1.pdf", "score": 0.85}],
        )
        ctx = RetrievalPipeline(conn, _settings(), embedder=_StubEmbedder()).retrieve("Text Alpha", top_k=5)  # type: ignore[arg-type]
        assert ctx.chunks == ()
        assert "C-FRAC" in ctx.scoring_metadata["conflicting_chunk_ids"]

    @pytest.mark.parametrize(
        "bad_float",
        [float("inf"), float("-inf"), float("nan")],
        ids=["pos_inf", "neg_inf", "nan"],
    )
    def test_08_09_10_non_finite_float_page_references_quarantined_no_overflow(self, bad_float: float) -> None:
        assert math.isnan(bad_float) or math.isinf(bad_float)
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C-NUM", 0.85, page_number=bad_float)], [], [], top_k=5)
        assert out == []
        assert eng.last_metadata_conflict_chunk_ids == ("C-NUM",)

        conn = _IsoReadConn(
            vector_rows=[{"chunk_id": "C-NUM", "text": "Text Alpha", "page_number": bad_float, "document_id": "D1", "source_path": "D1.pdf", "score": 0.85}],
        )
        ctx = RetrievalPipeline(conn, _settings(), embedder=_StubEmbedder()).retrieve("Text Alpha", top_k=5)  # type: ignore[arg-type]
        assert ctx.chunks == ()
        assert ctx.retrieval_status == "no_relevant_context"
        assert ctx.scoring_metadata["metadata_conflicts_quarantined"] == 1
        assert "C-NUM" in ctx.scoring_metadata["conflicting_chunk_ids"]
        assert ctx.context_metadata["quarantined_chunk_ids"] == ["C-NUM"]

    @pytest.mark.parametrize("bad_bool_or_nonpos", [True, False, 0, -1, -5])
    def test_11_boolean_and_non_positive_int_page_quarantined(self, bad_bool_or_nonpos: Any) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C-BN", 0.85, page_number=bad_bool_or_nonpos)], [], [], top_k=5)
        assert out == []
        assert eng.last_metadata_conflict_chunk_ids == ("C-BN",)

    def test_12_missing_page_reference_contract_preserved(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        # Missing on all records -> 0 sentinel on RetrievedChunk without conflict
        rec_none = _cand("C-M1", 0.80, page_number=None)
        rec_omit = {"chunk_id": "C-M2", "raw_score": 0.78, "text": "Text Beta", "document_id": "D2", "source_path": "D2.pdf"}
        out = eng.fuse([rec_none, rec_omit], [], [], top_k=5)
        assert [c.chunk_id for c in out] == ["C-M1", "C-M2"]
        assert all(c.page_number == 0 for c in out)
        assert eng.last_metadata_conflict_count == 0

        # Missing in one channel + valid int in another -> merges cleanly in both orders
        out_ab = eng.fuse([rec_none], [_cand("C-M1", 1.5, page_number=7)], [], top_k=5)
        out_ba = eng.fuse([_cand("C-M1", 0.80, page_number=7)], [rec_none], [], top_k=5)
        assert out_ab[0].page_number == out_ba[0].page_number == 7
        assert eng.last_metadata_conflict_count == 0

    @pytest.mark.parametrize("str_page", ["3", " 3 ", "1.9", "abc", "", "inf"])
    def test_13_numeric_and_text_string_page_quarantined(self, str_page: str) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C-STR", 0.85, page_number=str_page)], [], [], top_k=5)
        assert out == []
        assert eng.last_metadata_conflict_chunk_ids == ("C-STR",)

    @pytest.mark.parametrize(
        "bad_fields",
        [
            {"text": 123},
            {"document_id": ["D1"]},
            {"source_path": {"p": "a.pdf"}},
            {"source_title": True},
            {"source_origin": 99},
            {"review_status": 3.14},
            {"entity_ids": "E1"},
            {"entity_ids": 123},
            {"entity_ids": [1, "E2"]},
            {"page_number": [1]},
        ],
    )
    def test_14_malformed_provenance_field_types_quarantined(self, bad_fields: dict[str, Any]) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C-TYPE", 0.85, **bad_fields)], [], [], top_k=5)
        assert out == []
        assert eng.last_metadata_conflict_chunk_ids == ("C-TYPE",)


class TestApiAndCrossStageIntegrity:
    """Scenarios 18-20 & Section 7 cross-stage quarantine enforcement."""

    def test_18_19_api_serialization_diagnostics_and_singleton_multichannel_preservation(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        conn = _IsoReadConn(
            vector_rows=[
                {"chunk_id": "C-GOOD", "text": "Urban storm drains reduce flooding.", "page_number": 4, "document_id": "D1", "source_path": "Floods.pdf", "source_title": " Flood Manual ", "score": 0.84},
                {"chunk_id": "C-INF", "text": "Malformed page float inf.", "page_number": float("inf"), "document_id": "D2", "source_path": "Bad.pdf", "score": 0.91},
            ],
            keyword_rows=[
                {"chunk_id": "C-GOOD", "text": "Urban storm drains reduce flooding.", "page_number": 4, "document_id": " D1 ", "source_path": "Floods.pdf", "source_title": "Flood Manual", "score": 2.0},
            ],
            context_row={
                "entities": [{"id": "ENT-1", "name": "storm drains", "source_chunk_id": "C-GOOD"}],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Storm drains reduce flooding", "source_chunk_id": "C-GOOD"}],
                "evidence": [{"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-GOOD", "text": "Urban storm drains reduce flooding.", "supports": True}],
                "sources": [{"id": "D1", "title": "Flood Manual"}],
            },
        )
        monkeypatch.setattr(DatabaseLifecycleManager, "startup", lambda self, verify=True: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "health", lambda self, **kw: conn.check_health(**kw))
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: conn.close())

        app = create_app(settings=_settings(), embedder=_StubEmbedder())
        with TestClient(app) as client:
            resp = client.post("/api/v1/retrieval/search", json={"query": "storm drains", "top_k": 5})
            assert resp.status_code == 200
            body = resp.json()
            assert [c["chunk_id"] for c in body["chunks"]] == ["C-GOOD"]
            assert body["chunks"][0]["source_title"] == "Flood Manual"
            assert body["chunks"][0]["retrieval_sources"] == ["keyword", "vector"]
            sm = body["scoring_metadata"]
            assert sm["scoring_contract_version"] == SCORING_CONTRACT_VERSION
            assert sm["metadata_conflicts_quarantined"] == 1
            assert sm["conflicting_chunk_ids"] == ["C-INF"]
            assert "provenance_field_policies" in sm
            assert any("C-INF" in w for w in body["warnings"])

    def test_20_section7_quarantined_chunk_cannot_leak_into_r13_secondary_context(self) -> None:
        """
        Even if secondary graph-expansion returns Evidence/Claims tied to a
        quarantined chunk_id (C-CONF), RetrievalPipeline must strip them so
        R1.3 cannot count quarantined provenance as applicable coverage.
        """
        conn = _IsoReadConn(
            vector_rows=[
                {"chunk_id": "C-OK", "text": "General flood preparedness awareness notes.", "page_number": 2, "document_id": "D-OK", "source_path": "ok.pdf", "score": 0.78},
                {"chunk_id": "C-CONF", "text": "Kochi approved Rs 42 crore for Perandoor canal in 2025-26.", "page_number": 1, "document_id": "D-CONF", "source_path": "conf.pdf", "score": 0.92},
            ],
            keyword_rows=[
                {"chunk_id": "C-CONF", "text": " Kochi approved Rs 42 crore for Perandoor canal in 2025-26.", "page_number": 1, "document_id": "D-CONF", "source_path": "conf.pdf", "score": 2.5},
            ],
            context_row={
                "entities": [
                    {"id": "ENT-Q", "name": "Perandoor Canal", "source_chunk_id": "C-CONF"},
                    {"id": "ENT-OK", "name": "flood", "source_chunk_id": "C-OK"},
                ],
                "relationships": [],
                "claims": [
                    {"id": "CLM-Q", "statement": "Kochi approved Rs 42 crore for Perandoor canal in 2025-26.", "source_chunk_id": "C-CONF"},
                ],
                "evidence": [
                    {"id": "EV-Q", "claim_id": "CLM-Q", "chunk_id": "C-CONF", "text": "Kochi approved Rs 42 crore for Perandoor canal in 2025-26.", "supports": True, "document_id": "D-CONF", "page_number": 1},
                ],
                "sources": [{"id": "D-OK", "jurisdiction": "General"}, {"id": "D-CONF", "jurisdiction": "Kochi"}],
            },
        )
        ctx = RetrievalPipeline(conn, _settings(), embedder=_StubEmbedder()).retrieve(
            "What budget was approved for Kochi Perandoor canal in 2025-26?", top_k=5
        )
        assert [c.chunk_id for c in ctx.chunks] == ["C-OK"]
        assert ctx.scoring_metadata["conflicting_chunk_ids"] == ["C-CONF"]
        assert ctx.context_metadata["quarantined_chunk_ids"] == ["C-CONF"]
        assert ctx.evidence == ()
        assert ctx.claims == ()
        assert [e["id"] for e in ctx.entities] == ["ENT-OK"]
        cov = ctx.evidence_coverage
        assert "EV-Q" not in cov["applicable_evidence_ids"]
        assert "C-CONF" not in cov["applicable_chunk_ids"]
        assert cov["recommended_retrieval_status"] == "insufficient_evidence"
