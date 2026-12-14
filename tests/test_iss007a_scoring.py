"""
Targeted Regression Suite for ISS-007A (Rectification R1.2):
Retrieval Scoring, Normalization and Fusion Correctness.

Covers all 40 scenarios (FUSE-T01 through FUSE-T40) using deterministic
synthetic fixtures and pure-Python independent mathematical references.
"""

from __future__ import annotations

from contextlib import contextmanager
from itertools import permutations
import math
import pathlib
from typing import Any

from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable
import pytest

from src.api.main import create_app
from src.config.settings import ConfigurationError, Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import DatabaseHealthStatus, DatabaseLifecycleManager
from src.models.retrieval import QueryAnalysis
from src.retrieval.fusion import SCORING_CONTRACT_VERSION, ResultFusionEngine
from src.retrieval.keyword_retriever import KeywordRetriever
from src.retrieval.pipeline import RetrievalPipeline
from src.retrieval.vector_retriever import VectorRetriever


def _cand(cid: str, raw: Any, **extra: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "chunk_id": cid,
        "raw_score": raw,
        "text": f"Passage text for {cid}.",
        "page_number": 1,
        "document_id": "DOC-SYNTH",
        "source_path": "Synthetic.pdf",
    }
    row.update(extra)
    return row


def _ref_transform_vector(raw: float) -> float:
    return min(1.0, max(0.0, float(raw)))


def _ref_transform_unbounded(raw: float) -> float:
    return float(raw) / (1.0 + float(raw))


class _DummyEmbedder(EmbeddingModel):
    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]


class _ControlledConn:
    """Isolated read-only mock connection for retrieval pipeline & threshold tests."""

    def __init__(
        self,
        *,
        vector_rows: list[dict[str, Any]] | None = None,
        keyword_rows: list[dict[str, Any]] | None = None,
        graph_rows: list[dict[str, Any]] | None = None,
        context_row: dict[str, Any] | None = None,
        catalog_rows: list[dict[str, Any]] | None = None,
        fail_vector: bool = False,
        fail_keyword: bool = False,
        fail_all_db: bool = False,
    ) -> None:
        self.vector_rows = vector_rows or []
        self.keyword_rows = keyword_rows or []
        self.graph_rows = graph_rows or []
        self.context_row = context_row
        self.catalog_rows = catalog_rows or [
            {"id": "ENT-FLOOD", "labels": ["Risk"], "name": "flash floods", "mention_count": 3},
            {"id": "ENT-DRAIN", "labels": ["Infrastructure"], "name": "storm drains", "mention_count": 2},
        ]
        self.fail_vector = fail_vector
        self.fail_keyword = fail_keyword
        self.fail_all_db = fail_all_db
        self.closed = False

    @property
    def database(self) -> str:
        return "synthetic_isolated_db"

    def verify_connectivity(self) -> None:
        if self.fail_all_db:
            raise ServiceUnavailable("Simulated DB down")

    def check_health(self, *, database=None, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            connected=not self.fail_all_db,
            ready=not self.fail_all_db,
            database="synthetic_isolated_db",
            uri_scheme="bolt",
            latency_ms=1.0,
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
                if conn.fail_all_db:
                    raise ServiceUnavailable("Simulated DB outage")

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
                    if conn.fail_vector:
                        raise ServiceUnavailable("Vector channel failed")
                    return _Res(conn.vector_rows)
                if "db.index.fulltext.queryNodes" in cypher:
                    if conn.fail_keyword:
                        raise ServiceUnavailable("Keyword channel failed")
                    return _Res(conn.keyword_rows)
                if "specificity_score" in cypher:
                    return _Res(conn.graph_rows)
                if "collect(DISTINCT entity) AS entities" in cypher:
                    return _Res([conn.context_row] if conn.context_row else [])
                return _Res([])

        class _Sess:
            def execute_read(self, fn, *args, **kwargs):
                return fn(_Tx(), *args, **kwargs)

        yield _Sess()

    @contextmanager
    def session(self, *, database: str | None = None):
        with self.read_session(database=database) as s:
            yield s


def _make_settings(**overrides: Any) -> Settings:
    cfg = {
        "neo4j_uri": "bolt://127.0.0.1:7687",
        "neo4j_username": "neo4j",
        "neo4j_password": "synthetic-test-password",
        "neo4j_database": "synthetic_db",
        "vector_weight": 0.5,
        "keyword_weight": 0.2,
        "graph_weight": 0.3,
        "vector_score_threshold": 0.62,
        "keyword_score_threshold": 0.60,
    }
    cfg.update(overrides)
    return Settings(**cfg)


class TestISS007AScoringAndNormalization:
    # --- Group 1: Normalization & numerical correctness (FUSE-T01 .. FUSE-T09) ---

    def test_fuse_t01_empty_result_lists(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        assert eng.fuse([], [], [], top_k=5) == []
        assert eng.last_invalid_score_count == 0
        # Also test non-positive top_k guard
        assert eng.fuse([_cand("C1", 0.8)], [], [], top_k=0) == []

    def test_fuse_t02_weak_singleton_vector_score(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C1", 0.01)], [], [], top_k=5)
        assert len(out) == 1
        c = out[0]
        assert c.vector_score_raw == pytest.approx(0.01)
        assert c.vector_score_normalized == pytest.approx(0.01)
        assert c.final_score == pytest.approx(0.005)
        assert c.final_score < 0.05

    def test_fuse_t03_strong_singleton_vector_score(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        weak = eng.fuse([_cand("C1", 0.01)], [], [], top_k=5)[0]
        strong = eng.fuse([_cand("C2", 0.95)], [], [], top_k=5)[0]
        assert strong.vector_score_raw == pytest.approx(0.95)
        assert strong.vector_score_normalized == pytest.approx(0.95)
        assert strong.final_score == pytest.approx(0.475)
        assert strong.final_score > weak.final_score * 50.0

    def test_fuse_t04_weak_homogeneous_vector_scores(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C3", 0.15), _cand("C4", 0.15)], [], [], top_k=5)
        assert [c.chunk_id for c in out] == ["C3", "C4"]
        for c in out:
            assert c.vector_score_raw == pytest.approx(0.15)
            assert c.vector_score_normalized == pytest.approx(0.15)
            assert c.final_score == pytest.approx(0.075)

    def test_fuse_t05_strong_homogeneous_vector_scores(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C5", 0.90), _cand("C6", 0.90)], [], [], top_k=5)
        for c in out:
            assert c.vector_score_raw == pytest.approx(0.90)
            assert c.vector_score_normalized == pytest.approx(0.90)
            assert c.final_score == pytest.approx(0.45)

    def test_fuse_t06_heterogeneous_valid_vector_scores(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C1", 0.20), _cand("C2", 0.65), _cand("C3", 0.92)], [], [], top_k=5)
        assert [c.chunk_id for c in out] == ["C3", "C2", "C1"]
        assert out[0].final_score == pytest.approx(0.46)
        assert out[1].final_score == pytest.approx(0.325)
        assert out[2].final_score == pytest.approx(0.10)  # No longer collapsed to 0.0!

    def test_fuse_t07_valid_numerical_boundaries(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse(
            [_cand("C-ZERO", 0.0), _cand("C-ONE", 1.0), _cand("C-JITTER", 1.0 + 1e-8)],
            [_cand("K-ZERO", 0.0), _cand("K-BIG", 100.0)],
            [_cand("G-ZERO", 0.0), _cand("G-BIG", 10.0)],
            top_k=10,
        )
        by_id = {c.chunk_id: c for c in out}
        assert by_id["C-ZERO"].vector_score_normalized == 0.0
        assert by_id["C-ONE"].vector_score_normalized == 1.0
        assert by_id["C-JITTER"].vector_score_normalized == 1.0
        assert by_id["K-ZERO"].keyword_score_normalized == 0.0
        assert by_id["K-BIG"].keyword_score_normalized == pytest.approx(100.0 / 101.0)
        assert by_id["G-BIG"].graph_score_normalized == pytest.approx(10.0 / 11.0)

    @pytest.mark.parametrize(
        "channel,bad_val",
        [
            ("vector", None),
            ("vector", "0.9"),
            ("vector", True),
            ("vector", math.nan),
            ("vector", math.inf),
            ("vector", -math.inf),
            ("vector", -0.5),
            ("vector", 1.5),
            ("keyword", None),
            ("keyword", math.nan),
            ("keyword", math.inf),
            ("keyword", -1.0),
            ("graph", -0.1),
            ("graph", math.nan),
        ],
    )
    def test_fuse_t08_invalid_numerical_values_never_inflate(self, channel: str, bad_val: Any) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        vec = [_cand("BAD", bad_val)] if channel == "vector" else []
        kw = [_cand("BAD", bad_val)] if channel == "keyword" else []
        gr = [_cand("BAD", bad_val)] if channel == "graph" else []
        out = eng.fuse(vec, kw, gr, top_k=5)
        assert out == []
        assert eng.last_invalid_score_count == 1

    def test_fuse_t09_unbounded_keyword_and_graph_monotonicity(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        kw_scores = [0.6, 1.5, 3.0, 12.0]
        kw_res = eng.fuse([], [_cand(f"K{i}", s) for i, s in enumerate(kw_scores)], [], top_k=10)
        # Highest raw keyword score ranks first and saturates strictly below 1.0
        assert [c.chunk_id for c in kw_res] == ["K3", "K2", "K1", "K0"]
        assert all(0.0 < c.keyword_score_normalized < 1.0 for c in kw_res)
        # Distinct unbounded values > 1.0 are NEVER clipped equal to 1.0
        assert kw_res[0].keyword_score_normalized > kw_res[1].keyword_score_normalized

        gr_scores = [0.5, 1.5, 4.0]
        gr_res = eng.fuse([], [], [_cand(f"G{i}", s) for i, s in enumerate(gr_scores)], top_k=10)
        assert [c.chunk_id for c in gr_res] == ["G2", "G1", "G0"]
        assert all(0.0 < c.graph_score_normalized < 1.0 for c in gr_res)

    # --- Group 2: Channel & candidate behavior (FUSE-T10 .. FUSE-T20) ---

    def test_fuse_t10_t11_t12_single_channel_retrieval(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        v_only = eng.fuse([_cand("V1", 0.72)], [], [], top_k=5)
        k_only = eng.fuse([], [_cand("K1", 2.0)], [], top_k=5)
        g_only = eng.fuse([], [], [_cand("G1", 1.5, entity_ids=("ENT-1",))], top_k=5)

        assert v_only[0].retrieval_sources == ("vector",)
        assert v_only[0].final_score == pytest.approx(0.72 * 0.5)

        assert k_only[0].retrieval_sources == ("keyword",)
        assert k_only[0].final_score == pytest.approx((2.0 / 3.0) * 0.2)

        assert g_only[0].retrieval_sources == ("graph",)
        assert g_only[0].entity_ids == ("ENT-1",)
        assert g_only[0].final_score == pytest.approx((1.5 / 2.5) * 0.3)

    def test_fuse_t13_multichannel_candidate_distinct_contributions(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse(
            [_cand("C1", 0.80)],
            [_cand("C1", 2.0)],
            [_cand("C1", 1.5, entity_ids=("ENT-1",))],
            top_k=5,
        )
        assert len(out) == 1
        c = out[0]
        assert c.retrieval_sources == ("graph", "keyword", "vector")
        assert c.vector_score_raw == pytest.approx(0.80)
        assert c.keyword_score_raw == pytest.approx(2.0)
        assert c.graph_score_raw == pytest.approx(1.5)
        expected = (0.80 * 0.5) + ((2.0 / 3.0) * 0.2) + ((1.5 / 2.5) * 0.3)
        assert c.final_score == pytest.approx(expected)

    def test_fuse_t14_duplicate_candidate_within_one_channel(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        # Same chunk appears twice within vector channel in reversed order; must keep max without summing
        low_first = eng.fuse(
            [
                _cand("C1", 0.40, entity_ids=("ENT-A",), source_title="Doc"),
                _cand("C1", 0.90, entity_ids=("ENT-B",)),
            ],
            [],
            [],
            top_k=5,
        )
        high_first = eng.fuse(
            [
                _cand("C1", 0.90, entity_ids=("ENT-B",)),
                _cand("C1", 0.40, entity_ids=("ENT-A",), source_title="Doc"),
            ],
            [],
            [],
            top_k=5,
        )
        assert len(low_first) == 1 and len(high_first) == 1
        assert low_first[0].vector_score_raw == pytest.approx(0.90)
        assert high_first[0].vector_score_raw == pytest.approx(0.90)
        assert low_first[0].final_score == pytest.approx(0.45)
        assert high_first[0].final_score == pytest.approx(0.45)
        assert low_first[0].entity_ids == ("ENT-A", "ENT-B")
        assert high_first[0].entity_ids == ("ENT-A", "ENT-B")

    def test_fuse_t15_disjoint_candidate_sets(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse(
            [_cand("C-VEC", 0.80)],
            [_cand("C-KW", 3.0)],
            [_cand("C-GR", 4.0)],
            top_k=5,
        )
        assert {c.chunk_id for c in out} == {"C-VEC", "C-KW", "C-GR"}
        assert [c.chunk_id for c in out] == ["C-VEC", "C-GR", "C-KW"]

    def test_fuse_t16_t17_t18_empty_degraded_and_all_empty_channels(self) -> None:
        # FUSE-T16: successful empty keyword & graph channels -> fixed weights preserved (no inflation)
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        only_vec = eng.fuse([_cand("C1", 0.80)], [], [], top_k=5)
        assert only_vec[0].final_score == pytest.approx(0.40)

        # FUSE-T17: Failed vector channel inside pipeline still preserves surviving keyword signal
        conn = _ControlledConn(
            fail_vector=True,
            keyword_rows=[
                {
                    "chunk_id": "C-KW",
                    "text": "Storm drains help mitigate flash floods.",
                    "page_number": 4,
                    "document_id": "DOC-1",
                    "source_path": "Floods.pdf",
                    "score": 2.0,
                }
            ],
            context_row={
                "entities": [{"id": "ENT-DRAIN", "name": "storm drains", "source_chunk_id": "C-KW"}],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Storm drains carry runoff.", "source_chunk_id": "C-KW"}],
                "evidence": [{"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-KW", "text": "Storm drains", "supports": True}],
                "sources": [{"id": "DOC-1", "title": "Floods"}],
            },
        )
        pipe = RetrievalPipeline(conn, _make_settings(), embedder=_DummyEmbedder())  # type: ignore[arg-type]
        ctx = pipe.retrieve("storm drains runoff", top_k=5)
        assert ctx.component_statuses["vector"] == "database_unavailable"
        assert ctx.retrieval_status == "success"
        assert ctx.chunks[0].final_score == pytest.approx((2.0 / 3.0) * 0.2)

        # FUSE-T18: All channels empty in pipeline
        conn_empty = _ControlledConn()
        pipe_empty = RetrievalPipeline(conn_empty, _make_settings(), embedder=_DummyEmbedder())  # type: ignore[arg-type]
        empty_ctx = pipe_empty.retrieve("storm drains", top_k=5)
        assert empty_ctx.retrieval_status == "no_relevant_context"
        assert empty_ctx.chunks == ()

    def test_fuse_t19_zero_weight_channel_supported(self) -> None:
        eng = ResultFusionEngine(0.5, 0.0, 0.5)
        out = eng.fuse([_cand("C1", 0.80)], [_cand("C1", 9.0), _cand("C2", 9.0)], [], top_k=5)
        by_id = {c.chunk_id: c for c in out}
        assert by_id["C1"].final_score == pytest.approx(0.40)
        assert by_id["C2"].final_score == pytest.approx(0.0)
        assert by_id["C2"].keyword_score_raw == pytest.approx(9.0)

    def test_fuse_t20_invalid_weighting_configuration(self) -> None:
        with pytest.raises(ValueError):
            ResultFusionEngine(-0.1, 0.5, 0.5)
        with pytest.raises(ValueError):
            ResultFusionEngine(0.0, 0.0, 0.0)
        with pytest.raises(ValueError):
            ResultFusionEngine(math.nan, 0.5, 0.5)
        with pytest.raises(ValueError):
            ResultFusionEngine(True, 0.5, 0.5)  # type: ignore[arg-type]

        with pytest.raises(ConfigurationError, match="vector_weight"):
            _make_settings(vector_weight=-0.2)
        with pytest.raises(ConfigurationError, match="At least one retrieval channel weight"):
            _make_settings(vector_weight=0.0, keyword_weight=0.0, graph_weight=0.0)

    # --- Group 3: Ranking & mathematical properties (FUSE-T21 .. FUSE-T26) ---

    def test_fuse_t21_deterministic_tie_breaking(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C-B", 0.70), _cand("C-A", 0.70), _cand("C-C", 0.70)], [], [], top_k=5)
        assert [c.chunk_id for c in out] == ["C-A", "C-B", "C-C"]

    def test_fuse_t22_equivalent_input_permutations_invariant(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        vec_items = [_cand("C1", 0.70), _cand("C2", 0.85), _cand("C3", 0.70)]
        kw_items = [_cand("C1", 1.2), _cand("C2", 0.4), _cand("C3", 1.2)]
        baseline = None
        for pv in permutations(vec_items):
            for pk in permutations(kw_items):
                res = eng.fuse(list(pv), list(pk), [], top_k=5)
                sig = [(c.chunk_id, round(c.final_score, 12)) for c in res]
                if baseline is None:
                    baseline = sig
                else:
                    assert sig == baseline

    def test_fuse_t23_candidate_set_independence(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        solo = eng.fuse([_cand("C1", 0.75)], [_cand("C1", 1.5)], [], top_k=5)[0]
        with_comp = eng.fuse(
            [_cand("C1", 0.75), _cand("C2", 0.99), _cand("C3", 0.10)],
            [_cand("C1", 1.5), _cand("C2", 10.0)],
            [],
            top_k=5,
        )
        c1_comp = next(c for c in with_comp if c.chunk_id == "C1")
        assert c1_comp.vector_score_normalized == pytest.approx(solo.vector_score_normalized)
        assert c1_comp.keyword_score_normalized == pytest.approx(solo.keyword_score_normalized)
        assert c1_comp.final_score == pytest.approx(solo.final_score)

    def test_fuse_t24_monotonicity_under_score_improvement(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        s_low = eng.fuse([_cand("C1", 0.60)], [_cand("C1", 1.0)], [_cand("C1", 0.5)], top_k=5)[0]
        s_vec_up = eng.fuse([_cand("C1", 0.75)], [_cand("C1", 1.0)], [_cand("C1", 0.5)], top_k=5)[0]
        s_kw_up = eng.fuse([_cand("C1", 0.75)], [_cand("C1", 3.0)], [_cand("C1", 0.5)], top_k=5)[0]
        s_gr_up = eng.fuse([_cand("C1", 0.75)], [_cand("C1", 3.0)], [_cand("C1", 2.5)], top_k=5)[0]
        assert s_low.final_score < s_vec_up.final_score < s_kw_up.final_score < s_gr_up.final_score

    def test_fuse_t25_t26_no_singleton_fallback_or_duplicate_inflation(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        single = eng.fuse([_cand("S1", 0.05)], [], [], top_k=5)[0]
        assert single.vector_score_normalized != 1.0
        assert single.final_score == pytest.approx(0.025)

        dup = eng.fuse([_cand("D1", 0.60), _cand("D1", 0.60), _cand("D1", 0.60)], [], [], top_k=5)[0]
        clean = eng.fuse([_cand("D1", 0.60)], [], [], top_k=5)[0]
        assert dup.final_score == pytest.approx(clean.final_score)

    # --- Group 4: Integration & compatibility (FUSE-T27 .. FUSE-T35) ---

    def test_fuse_t27_raw_scores_preserved_and_inputs_not_mutated(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        v_in = [_cand("C1", 0.81)]
        out = eng.fuse(v_in, [], [], top_k=5)
        assert "normalized_score" not in v_in[0]
        assert out[0].vector_score_raw == pytest.approx(0.81)
        assert out[0].retrieval_sources == ("vector",)

    def test_fuse_t28_t29_t30_t31_t32_pipeline_api_frontend_and_r11_compatibility(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        conn = _ControlledConn(
            vector_rows=[
                {
                    "chunk_id": "C-M1",
                    "text": "Flood pumps protect underpasses.",
                    "page_number": 4,
                    "document_id": "DOC-1",
                    "source_path": "Floods.pdf",
                    "source_title": "Floods",
                    "source_origin": "pdf_fixture_controlled",
                    "score": 0.80,
                }
            ],
            keyword_rows=[
                {
                    "chunk_id": "C-M1",
                    "text": "Flood pumps protect underpasses.",
                    "page_number": 4,
                    "document_id": "DOC-1",
                    "source_path": "Floods.pdf",
                    "source_title": "Floods",
                    "source_origin": "pdf_fixture_controlled",
                    "score": 2.0,
                }
            ],
            context_row={
                "entities": [{"id": "ENT-PUMP", "name": "flood pumps", "labels": ["Infrastructure"], "source_chunk_id": "C-M1"}],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Flood pumps drain underpasses.", "subject_entity_id": "ENT-PUMP", "source_chunk_id": "C-M1"}],
                "evidence": [
                    {"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-M1", "text": "Flood pumps protect", "supports": True},
                    {"id": "EV-2", "claim_id": "CLM-1", "chunk_id": "C-M1", "text": "underpasses.", "supports": True},
                ],
                "claim_evidence_links": [
                    {"claim_id": "CLM-1", "evidence_id": "EV-1"},
                    {"claim_id": "CLM-1", "evidence_id": "EV-2"},
                ],
                "sources": [{"id": "DOC-1", "title": "Floods"}],
            },
        )
        pipe = RetrievalPipeline(conn, _make_settings(), embedder=_DummyEmbedder())  # type: ignore[arg-type]
        ctx = pipe.retrieve("flood pumps underpasses", top_k=5)

        # FUSE-T28 & T31 & T32
        assert ctx.retrieval_status == "success"
        assert ctx.score_calibration == "uncalibrated_heuristic_fusion"
        assert ctx.scoring_metadata["scoring_contract_version"] == SCORING_CONTRACT_VERSION
        assert ctx.chunks[0].final_score == pytest.approx((0.80 * 0.5) + ((2.0 / 3.0) * 0.2))
        assert [e["id"] for e in ctx.evidence] == ["EV-1", "EV-2"]  # R1.1 preserved!
        assert ctx.context_metadata["retained_evidence_count"] == 2

        # Invalid score warning propagation in pipeline fusion (using direct invalid mock on retriever)
        monkeypatch.setattr(
            pipe._keyword_retriever,
            "retrieve",
            lambda *a, **kw: [
                _cand("C-M1", 2.0),
                _cand("C-BAD", math.nan),
            ],
        )
        ctx_warn = pipe.retrieve("flood pumps", top_k=5)
        assert ctx_warn.scoring_metadata["invalid_scores_filtered"] == 1
        assert any("invalid" in w.lower() for w in ctx_warn.warnings)

        # FUSE-T29: FastAPI serialization
        monkeypatch.setattr(DatabaseLifecycleManager, "startup", lambda self, verify=True: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "health", lambda self, **kw: conn.check_health(**kw))
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: conn.close())

        app = create_app(settings=_make_settings(), embedder=_DummyEmbedder())
        with TestClient(app) as client:
            resp = client.post("/api/v1/retrieval/search", json={"query": "flood pumps", "top_k": 5})
            assert resp.status_code == 200
            body = resp.json()
            assert body["score_calibration"] == "uncalibrated_heuristic_fusion"
            assert body["scoring_metadata"]["scoring_contract_version"] == SCORING_CONTRACT_VERSION
            assert body["chunks"][0]["vector_score_normalized"] == pytest.approx(0.80)
            assert body["chunks"][0]["final_score"] == pytest.approx((0.80 * 0.5) + ((2.0 / 3.0) * 0.2))
            assert body["context_metadata"]["retained_evidence_count"] == 2

        # FUSE-T30: Frontend contract keys still present
        ts_path = pathlib.Path(r"D:\Project_new\Project\frontend\src\types\oracleApi.ts")
        ts_text = ts_path.read_text(encoding="utf-8")
        for key in (
            "vector_score_raw",
            "keyword_score_raw",
            "graph_score_raw",
            "vector_score_normalized",
            "keyword_score_normalized",
            "graph_score_normalized",
            "final_score",
            "score_calibration",
        ):
            assert key in ts_text

    def test_fuse_t33_t34_graph_supported_and_lexical_semantic_retrieval(self) -> None:
        conn = _ControlledConn(
            vector_rows=[
                {
                    "chunk_id": "C-FULL",
                    "text": "Flash floods overwhelm storm drains.",
                    "page_number": 4,
                    "document_id": "DOC-1",
                    "source_path": "Floods.pdf",
                    "score": 0.78,
                }
            ],
            keyword_rows=[
                {
                    "chunk_id": "C-FULL",
                    "text": "Flash floods overwhelm storm drains.",
                    "page_number": 4,
                    "document_id": "DOC-1",
                    "source_path": "Floods.pdf",
                    "score": 1.8,
                }
            ],
            graph_rows=[
                {
                    "chunk_id": "C-FULL",
                    "text": "Flash floods overwhelm storm drains.",
                    "page_number": 4,
                    "document_id": "DOC-1",
                    "source_path": "Floods.pdf",
                    "matched_entity_ids": ["ENT-FLOOD", "ENT-DRAIN"],
                    "matched_entity_names": ["flash floods", "storm drains"],
                    "distinct_entity_hits": 2,
                    "specificity_score": 0.65,
                }
            ],
            context_row={
                "entities": [{"id": "ENT-FLOOD", "name": "flash floods", "source_chunk_id": "C-FULL"}],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Flash floods overwhelm storm drains.", "source_chunk_id": "C-FULL"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-FULL", "text": "Flash floods overwhelm storm drains.", "supports": True}],
                "sources": [{"id": "DOC-1", "title": "Floods"}],
            },
        )
        pipe = RetrievalPipeline(conn, _make_settings(), embedder=_DummyEmbedder())  # type: ignore[arg-type]
        ctx = pipe.retrieve("How do flash floods affect storm drains?", top_k=5)
        assert ctx.retrieval_status == "success"
        c = ctx.chunks[0]
        assert c.retrieval_sources == ("graph", "keyword", "vector")
        # Graph raw_score = (2 / 2) + 0.65 = 1.65
        assert c.graph_score_raw == pytest.approx(1.65)
        expected = (0.78 * 0.5) + ((1.8 / 2.8) * 0.2) + ((1.65 / 2.65) * 0.3)
        assert c.final_score == pytest.approx(expected)

    def test_fuse_t35_historical_unsupported_query_diagnostic(self) -> None:
        """
        Diagnostic check: under R1.2, vector-only partial match 0.635 preserves exact
        score 0.3175 (no longer inflated to 0.50); applicability filtering stays R1.3.
        """
        conn = _ControlledConn(
            vector_rows=[
                {
                    "chunk_id": "DOC-FLOODS-P10-C0017",
                    "text": "General flood insurance and preparedness pamphlet.",
                    "page_number": 10,
                    "document_id": "DOC-FLOODS",
                    "source_path": "Floods.pdf",
                    "score": 0.635,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "CLM-F1", "statement": "Flood insurance aid.", "source_chunk_id": "DOC-FLOODS-P10-C0017"}],
                "evidence": [{"id": "EVD-F1", "claim_id": "CLM-F1", "chunk_id": "DOC-FLOODS-P10-C0017", "text": "General flood insurance", "supports": True}],
                "sources": [{"id": "DOC-FLOODS", "title": "Floods"}],
            },
        )
        pipe = RetrievalPipeline(conn, _make_settings(), embedder=_DummyEmbedder())  # type: ignore[arg-type]
        ctx = pipe.retrieve("What budget allocations are approved for Kochi Perandoor canal drainage?", top_k=5)
        assert ctx.chunks[0].vector_score_raw == pytest.approx(0.635)
        assert ctx.chunks[0].vector_score_normalized == pytest.approx(0.635)
        assert ctx.chunks[0].final_score == pytest.approx(0.3175)

    # --- Group 5: Threshold boundaries, independent ref math & contract versioning (FUSE-T36 .. FUSE-T40) ---

    def test_fuse_t36_vector_threshold_boundaries(self) -> None:
        conn = _ControlledConn(
            vector_rows=[
                {"chunk_id": "C-BELOW", "text": "a", "page_number": 1, "document_id": "D", "source_path": "P", "score": 0.6199},
                {"chunk_id": "C-EQUAL", "text": "b", "page_number": 2, "document_id": "D", "source_path": "P", "score": 0.6200},
                {"chunk_id": "C-ABOVE", "text": "c", "page_number": 3, "document_id": "D", "source_path": "P", "score": 0.6201},
                {"chunk_id": "C-NAN", "text": "d", "page_number": 4, "document_id": "D", "source_path": "P", "score": math.nan},
            ]
        )
        vr = VectorRetriever(conn, _DummyEmbedder(), min_score=0.62)  # type: ignore[arg-type]
        qa = QueryAnalysis("flood", "flood", "natural_language", (), ("flood",), "risk")
        res = vr.retrieve(qa, top_k=10)
        assert [r["chunk_id"] for r in res] == ["C-EQUAL", "C-ABOVE"]
        assert vr.last_filtered_out_count == 2

    def test_fuse_t37_keyword_threshold_boundaries(self) -> None:
        conn = _ControlledConn(
            keyword_rows=[
                {"chunk_id": "K-BELOW", "text": "a", "page_number": 1, "document_id": "D", "source_path": "P", "score": 0.5999},
                {"chunk_id": "K-EQUAL", "text": "b", "page_number": 2, "document_id": "D", "source_path": "P", "score": 0.6000},
                {"chunk_id": "K-ABOVE", "text": "c", "page_number": 3, "document_id": "D", "source_path": "P", "score": 0.6001},
                {"chunk_id": "K-INF", "text": "d", "page_number": 4, "document_id": "D", "source_path": "P", "score": math.inf},
            ]
        )
        kr = KeywordRetriever(conn, min_score=0.60)  # type: ignore[arg-type]
        qa = QueryAnalysis("flood", "flood", "natural_language", (), ("flood",), "risk")
        res = kr.retrieve(qa, top_k=10)
        assert [r["chunk_id"] for r in res] == ["K-EQUAL", "K-ABOVE"]
        assert kr.last_filtered_out_count == 2

    def test_fuse_t38_independent_numerical_reference_calculation(self) -> None:
        weights = (0.5, 0.2, 0.3)
        eng = ResultFusionEngine(*weights)
        vec = [_cand("A", 0.74), _cand("B", 0.91)]
        kw = [_cand("A", 1.80), _cand("C", 3.50)]
        gr = [_cand("B", 1.25), _cand("C", 0.40)]
        actual = eng.fuse(vec, kw, gr, top_k=10)

        raw_table = {
            "A": (0.74, 1.80, 0.0),
            "B": (0.91, 0.0, 1.25),
            "C": (0.0, 3.50, 0.40),
        }
        for c in actual:
            rv, rk, rg = raw_table[c.chunk_id]
            nv = _ref_transform_vector(rv) if rv > 0 else 0.0
            nk = _ref_transform_unbounded(rk) if rk > 0 else 0.0
            ng = _ref_transform_unbounded(rg) if rg > 0 else 0.0
            ref_final = nv * weights[0] + nk * weights[1] + ng * weights[2]
            assert abs(c.final_score - ref_final) < 1e-12

    def test_fuse_t39_updated_historical_assertions_retain_exact_verification(self) -> None:
        from tests.test_retrieval import TestFusionEngine

        tester = TestFusionEngine()
        tester.test_min_max_normalization_standard()
        tester.test_min_max_normalization_fallback_zero_variance()
        tester.test_fuse_deduplication_and_weighting()

    def test_fuse_t40_public_score_interpretation_and_contract_versioning(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        meta = eng.describe_scoring_contract()
        assert meta["scoring_contract_version"] == SCORING_CONTRACT_VERSION
        assert meta["score_calibration"] == "uncalibrated_heuristic_fusion"
        assert meta["is_calibrated_probability"] is False
        assert meta["weighting_mode"] == "fixed_configured_weights_no_redistribution"
        assert meta["threshold_application"] == "pre_fusion_raw_score"
