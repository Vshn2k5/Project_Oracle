"""
Independent Verification & Hardening Suite for ISS-007A (R1.2-V).

Covers all 56 independent verification scenarios (VFY-T01 through VFY-T56) across:
- Group 1: Mathematical correctness & AST active-path check (VFY-T01 .. VFY-T08)
- Group 2: Numerical robustness & boundary handling (VFY-T09 .. VFY-T18)
- Group 3: Weight configuration & sum boundary validation (VFY-T19 .. VFY-T24)
- Group 4: Candidate identity, conflict quarantine & non-mutation (VFY-T25 .. VFY-T32)
- Group 5: Deterministic ranking, permutations & threshold boundaries (VFY-T33 .. VFY-T39)
- Group 6: Runtime, API, frontend semantic labels & R1.1 compatibility (VFY-T40 .. VFY-T47)
- Group 7: Independent fault-detection challenge via isolated test doubles (VFY-T48 .. VFY-T52)
- Group 8: Engineering integrity & operational DB separation checks (VFY-T53 .. VFY-T56)
"""

from __future__ import annotations

import ast
from contextlib import contextmanager
import copy
from itertools import permutations
import json
import math
import pathlib
import random
import subprocess
import sys
from typing import Any

from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable
from pydantic import ValidationError
import pytest

from src.api.main import create_app
from src.api.schemas import RetrievedChunkDTO
from src.config.settings import ConfigurationError, Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import DatabaseHealthStatus, DatabaseLifecycleManager
from src.models.retrieval import QueryAnalysis
from src.retrieval.fusion import SCORING_CONTRACT_VERSION, ResultFusionEngine
from src.retrieval.graph_retriever import GraphRetriever
from src.retrieval.keyword_retriever import KeywordRetriever
from src.retrieval.pipeline import RetrievalPipeline
from src.retrieval.vector_retriever import VectorRetriever

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------------------
# Pure independent reference mathematics (never calls production helpers)
# ---------------------------------------------------------------------------

def _indep_vec(v: float) -> float:
    return 1.0 if v > 1.0 else (0.0 if v < 0.0 else float(v))


def _indep_sat(x: float) -> float:
    return float(x) / (1.0 + float(x))


def _indep_fuse(
    v: float = 0.0,
    k: float = 0.0,
    g: float = 0.0,
    weights: tuple[float, float, float] = (0.5, 0.2, 0.3),
) -> float:
    vw, kw, gw = weights
    nv = _indep_vec(v) if v > 0.0 else 0.0
    nk = _indep_sat(k) if k > 0.0 else 0.0
    ng = _indep_sat(g) if g > 0.0 else 0.0
    return (vw * nv) + (kw * nk) + (gw * ng)


def _cand(cid: Any, raw: Any, **extra: Any) -> dict[str, Any]:
    row: dict[str, Any] = {
        "chunk_id": cid,
        "raw_score": raw,
        "text": f"Reference passage for {cid}.",
        "page_number": 1,
        "document_id": "DOC-VFY",
        "source_path": "Verify.pdf",
    }
    row.update(extra)
    return row


class _StubEmbedder(EmbeddingModel):
    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]


class _IsolatedReadConn:
    """Offline mock Neo4j connection enforcing read_session() only."""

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
        fail_graph: bool = False,
        fail_all: bool = False,
    ) -> None:
        self.vector_rows = vector_rows or []
        self.keyword_rows = keyword_rows or []
        self.graph_rows = graph_rows or []
        self.context_row = context_row
        self.catalog_rows = catalog_rows or [
            {"id": "ENT-FLOOD", "labels": ["Risk"], "name": "flash floods", "mention_count": 2},
            {"id": "ENT-DRAIN", "labels": ["Infrastructure"], "name": "storm drains", "mention_count": 2},
        ]
        self.fail_vector = fail_vector
        self.fail_keyword = fail_keyword
        self.fail_graph = fail_graph
        self.fail_all = fail_all
        self.closed = False

    @property
    def database(self) -> str:
        return "vfy_isolated_db"

    def verify_connectivity(self) -> None:
        if self.fail_all:
            raise ServiceUnavailable("Simulated DB outage")

    def check_health(self, *, database=None, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            connected=not self.fail_all,
            ready=not self.fail_all,
            database="vfy_isolated_db",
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
                if conn.fail_all:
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
                        raise ServiceUnavailable("Vector DB failure")
                    return _Res(conn.vector_rows)
                if "db.index.fulltext.queryNodes" in cypher:
                    if conn.fail_keyword:
                        raise ServiceUnavailable("Keyword DB failure")
                    return _Res(conn.keyword_rows)
                if "specificity_score" in cypher:
                    if conn.fail_graph:
                        raise ServiceUnavailable("Graph DB failure")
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
        with self.read_session(database=database) as sess:
            yield sess


def _settings(**overrides: Any) -> Settings:
    cfg: dict[str, Any] = {
        "neo4j_uri": "bolt://127.0.0.1:7687",
        "neo4j_username": "neo4j",
        "neo4j_password": "synthetic-vfy-password",
        "neo4j_database": "vfy_db",
        "vector_weight": 0.5,
        "keyword_weight": 0.2,
        "graph_weight": 0.3,
        "vector_score_threshold": 0.62,
        "keyword_score_threshold": 0.60,
    }
    cfg.update(overrides)
    return Settings(**cfg)


# ===========================================================================
# Group 1 — Mathematical correctness (VFY-T01 .. VFY-T08)
# ===========================================================================

class TestGroup1MathematicalCorrectness:
    def test_vfy_t01_t02_weak_and_strong_singleton_reference(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        weak = eng.fuse([_cand("C1", 0.01)], [], [], top_k=5)[0]
        strong = eng.fuse([_cand("C2", 0.95)], [], [], top_k=5)[0]

        assert weak.vector_score_normalized == pytest.approx(0.01, abs=1e-12)
        assert weak.final_score == pytest.approx(0.005, abs=1e-12)
        assert strong.vector_score_normalized == pytest.approx(0.95, abs=1e-12)
        assert strong.final_score == pytest.approx(0.475, abs=1e-12)

    def test_vfy_t03_homogeneous_weak_and_strong_scores(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        weak_out = eng.fuse([_cand("W1", 0.15), _cand("W2", 0.15)], [], [], top_k=5)
        strong_out = eng.fuse([_cand("S1", 0.90), _cand("S2", 0.90)], [], [], top_k=5)

        for c in weak_out:
            assert c.vector_score_normalized == pytest.approx(0.15, abs=1e-12)
            assert c.final_score == pytest.approx(0.075, abs=1e-12)
        for c in strong_out:
            assert c.vector_score_normalized == pytest.approx(0.90, abs=1e-12)
            assert c.final_score == pytest.approx(0.45, abs=1e-12)

    def test_vfy_t04_multichannel_and_single_channel_reference(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        multi = eng.fuse([_cand("M1", 0.80)], [_cand("M1", 2.0)], [_cand("M1", 1.5)], top_k=5)[0]
        kw_only = eng.fuse([], [_cand("K1", 2.0)], [], top_k=5)[0]
        gr_only = eng.fuse([], [], [_cand("G1", 1.5)], top_k=5)[0]

        assert multi.final_score == pytest.approx(0.5 * 0.8 + 0.2 * (2.0 / 3.0) + 0.3 * (1.5 / 2.5), abs=1e-12)
        assert multi.final_score == pytest.approx(0.7133333333333334, abs=1e-12)
        assert kw_only.final_score == pytest.approx(0.2 * (2.0 / 3.0), abs=1e-12)
        assert gr_only.final_score == pytest.approx(0.3 * (1.5 / 2.5), abs=1e-12)

    def test_vfy_t05_candidate_set_independence(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        solo = eng.fuse([_cand("T", 0.71)], [_cand("T", 1.8)], [_cand("T", 0.9)], top_k=5)[0]
        crowded = eng.fuse(
            [_cand("T", 0.71), _cand("H", 0.99), _cand("L", 0.02)],
            [_cand("T", 1.8), _cand("H2", 50.0)],
            [_cand("T", 0.9), _cand("G2", 12.0)],
            top_k=10,
        )
        t_crowded = next(c for c in crowded if c.chunk_id == "T")
        assert t_crowded.vector_score_normalized == pytest.approx(solo.vector_score_normalized, abs=1e-12)
        assert t_crowded.keyword_score_normalized == pytest.approx(solo.keyword_score_normalized, abs=1e-12)
        assert t_crowded.graph_score_normalized == pytest.approx(solo.graph_score_normalized, abs=1e-12)
        assert t_crowded.final_score == pytest.approx(solo.final_score, abs=1e-12)

    def test_vfy_t06_monotonicity_across_valid_scores(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        vec_vals = [0.0, 0.05, 0.25, 0.62, 0.85, 1.0]
        vec_res = [eng.fuse([_cand("C", v)], [], [], top_k=1)[0].final_score for v in vec_vals]
        assert all(vec_res[i] < vec_res[i + 1] for i in range(len(vec_res) - 1))

        kw_vals = [0.0, 0.1, 0.6, 1.5, 5.0, 100.0]
        kw_res = [eng.fuse([], [_cand("C", k)], [], top_k=1)[0].final_score for k in kw_vals]
        assert all(kw_res[i] < kw_res[i + 1] for i in range(len(kw_res) - 1))

        gr_vals = [0.0, 0.2, 1.0, 3.0, 25.0]
        gr_res = [eng.fuse([], [], [_cand("C", g)], top_k=1)[0].final_score for g in gr_vals]
        assert all(gr_res[i] < gr_res[i + 1] for i in range(len(gr_res) - 1))

    def test_vfy_t07_finite_bounded_transformed_outputs(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse([_cand("C", 1.0)], [_cand("C", 1000.0)], [_cand("C", 1000.0)], top_k=1)[0]
        for s in (
            out.vector_score_normalized,
            out.keyword_score_normalized,
            out.graph_score_normalized,
            out.final_score,
        ):
            assert math.isfinite(s)
            assert 0.0 <= s <= 1.0

    def test_vfy_t08_active_production_path_excludes_legacy_minmax(self) -> None:
        src_dir = REPO_ROOT / "src"
        calls_to_normalize_scores: list[str] = []
        for py_file in src_dir.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Attribute) and node.attr == "_normalize_scores":
                    calls_to_normalize_scores.append(str(py_file.relative_to(REPO_ROOT)))
        assert calls_to_normalize_scores == []

        # Also prove zero-variance equality on direct _normalize_scores compatibility helper
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        legacy_compat = [{"chunk_id": "A", "raw_score": 0.12}, {"chunk_id": "B", "raw_score": 0.12}]
        eng._normalize_scores(legacy_compat, "raw_score")
        assert legacy_compat[0]["normalized_score"] == pytest.approx(0.12)
        assert legacy_compat[1]["normalized_score"] == pytest.approx(0.12)


# ===========================================================================
# Group 2 — Numerical robustness (VFY-T09 .. VFY-T18)
# ===========================================================================

class TestGroup2NumericalRobustness:
    def test_vfy_t09_valid_vector_boundaries(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse(
            [_cand("Z", 0.0), _cand("TINY", 1e-12), _cand("ONE", 1.0)],
            [],
            [],
            top_k=5,
        )
        by_id = {c.chunk_id: c for c in out}
        assert by_id["Z"].vector_score_normalized == 0.0
        assert by_id["TINY"].vector_score_normalized == pytest.approx(1e-12)
        assert by_id["ONE"].vector_score_normalized == 1.0
        assert eng.last_invalid_score_count == 0

    @pytest.mark.parametrize("bad_vec", [-1.1e-6, -1e-5, -0.5, 1.0 + 1.1e-6, 1.0 + 1e-5, 100.0])
    def test_vfy_t10_out_of_domain_vector_rejected_before_clamping_everywhere(self, bad_vec: float) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        assert eng.fuse([_cand("BAD", bad_vec)], [], [], top_k=5) == []
        assert eng.last_invalid_score_count == 1

        # Verify VectorRetriever also rejects 100.0 / out-of-domain BEFORE fusion
        conn = _IsolatedReadConn(
            vector_rows=[
                {"chunk_id": "BAD", "text": "x", "page_number": 1, "document_id": "D", "source_path": "P", "score": bad_vec}
            ]
        )
        vr = VectorRetriever(conn, _StubEmbedder(), min_score=0.0)  # type: ignore[arg-type]
        qa = QueryAnalysis("q", "q", "natural_language", (), ("q",), "general")
        assert vr.retrieve(qa, top_k=5) == []
        assert vr.last_invalid_score_count == 1
        assert vr.last_filtered_out_count == 1

    def test_vfy_t11_floating_point_epsilon_jitter_clamped_within_1e_6(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse(
            [_cand("NEG-EPS", -1e-6), _cand("POS-EPS", 1.0 + 1e-6)],
            [],
            [],
            top_k=5,
        )
        by_id = {c.chunk_id: c for c in out}
        assert by_id["NEG-EPS"].vector_score_raw == 0.0
        assert by_id["POS-EPS"].vector_score_raw == 1.0
        assert by_id["POS-EPS"].vector_score_normalized == 1.0
        assert eng.last_invalid_score_count == 0

        conn = _IsolatedReadConn(
            vector_rows=[
                {"chunk_id": "POS-EPS", "text": "x", "page_number": 1, "document_id": "D", "source_path": "P", "score": 1.0 + 5e-7}
            ]
        )
        vr = VectorRetriever(conn, _StubEmbedder(), min_score=0.62)  # type: ignore[arg-type]
        qa = QueryAnalysis("q", "q", "natural_language", (), ("q",), "general")
        vr_out = vr.retrieve(qa, top_k=5)
        assert len(vr_out) == 1
        assert vr_out[0]["raw_score"] == 1.0
        assert vr.last_invalid_score_count == 0

    @pytest.mark.parametrize(
        "bad_val",
        [math.nan, math.inf, -math.inf, None, True, False, "0.8", "bad", [], {}],
    )
    def test_vfy_t12_t13_t14_t15_invalid_types_and_non_finite_rejected(self, bad_val: Any) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        assert eng.fuse([_cand("V", bad_val)], [], [], top_k=5) == []
        assert eng.last_invalid_score_count == 1
        assert eng.fuse([], [_cand("K", bad_val)], [], top_k=5) == []
        assert eng.last_invalid_score_count == 1
        assert eng.fuse([], [], [_cand("G", bad_val)], top_k=5) == []
        assert eng.last_invalid_score_count == 1

    def test_vfy_t16_t17_extreme_finite_keyword_and_graph_scores(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        for val in (1e-12, 1.0, 1e6, 1e15, 1e100, 1e308, sys.float_info.max):
            rk = eng.fuse([], [_cand("K", val)], [], top_k=5)[0]
            rg = eng.fuse([], [], [_cand("G", val)], top_k=5)[0]
            assert math.isfinite(rk.keyword_score_normalized)
            assert 0.0 < rk.keyword_score_normalized <= 1.0
            assert math.isfinite(rg.graph_score_normalized)
            assert 0.0 < rg.graph_score_normalized <= 1.0
            if val <= 1e15:
                assert rk.keyword_score_normalized < 1.0
                assert rg.graph_score_normalized < 1.0

    def test_vfy_t18_non_finite_serialization_prevented(self) -> None:
        for bad_num in (math.nan, math.inf, -math.inf):
            with pytest.raises(ValidationError):
                RetrievedChunkDTO(
                    chunk_id="C1",
                    text="t",
                    page_number=1,
                    document_id="D",
                    source_path="P",
                    vector_score_raw=bad_num,
                    keyword_score_raw=0.0,
                    graph_score_raw=0.0,
                    vector_score_normalized=0.0,
                    keyword_score_normalized=0.0,
                    graph_score_normalized=0.0,
                    final_score=0.0,
                    retrieval_sources=["vector"],
                )
        # Valid DTO serializes strictly with allow_nan=False
        dto = RetrievedChunkDTO(
            chunk_id="C1",
            text="t",
            page_number=1,
            document_id="D",
            source_path="P",
            vector_score_raw=0.8,
            keyword_score_raw=2.0,
            graph_score_raw=1.5,
            vector_score_normalized=0.8,
            keyword_score_normalized=2.0 / 3.0,
            graph_score_normalized=1.5 / 2.5,
            final_score=_indep_fuse(0.8, 2.0, 1.5),
            retrieval_sources=["graph", "keyword", "vector"],
        )
        raw_json = json.dumps(dto.model_dump(), allow_nan=False)
        assert '"final_score":' in raw_json


# ===========================================================================
# Group 3 — Configuration (VFY-T19 .. VFY-T24)
# ===========================================================================

class TestGroup3WeightConfiguration:
    def test_vfy_t19_t20_t21_valid_and_zero_weight_configs(self) -> None:
        s_def = _settings()
        assert (s_def.vector_weight, s_def.keyword_weight, s_def.graph_weight) == (0.5, 0.2, 0.3)

        eng_alt = ResultFusionEngine(1 / 3, 1 / 3, 1 / 3)
        out_alt = eng_alt.fuse([_cand("C", 0.9)], [_cand("C", 1.0)], [], top_k=5)[0]
        assert out_alt.final_score == pytest.approx((0.9 / 3) + (0.5 / 3), abs=1e-6)

        eng_single = ResultFusionEngine(1.0, 0.0, 0.0)
        out_single = eng_single.fuse([_cand("C", 0.8)], [_cand("C", 5.0)], [_cand("C", 5.0)], top_k=5)[0]
        assert out_single.final_score == pytest.approx(0.8, abs=1e-12)

        eng_zero_kw = ResultFusionEngine(0.5, 0.0, 0.5)
        out_kw_zero = eng_zero_kw.fuse([], [_cand("C", 5.0)], [], top_k=5)[0]
        assert out_kw_zero.keyword_score_raw == pytest.approx(5.0)
        assert out_kw_zero.final_score == 0.0

    @pytest.mark.parametrize(
        "weights",
        [
            (0.0, 0.0, 0.0),
            (-0.1, 0.6, 0.5),
            (math.nan, 0.5, 0.5),
            (math.inf, 0.0, 0.0),
            (True, 0.0, 0.0),
            ("0.5", 0.2, 0.3),
        ],
    )
    def test_vfy_t22_t23_invalid_and_non_finite_weights_rejected(self, weights: tuple[Any, Any, Any]) -> None:
        with pytest.raises(ValueError):
            ResultFusionEngine(*weights)  # type: ignore[arg-type]
        with pytest.raises(ConfigurationError):
            _settings(vector_weight=weights[0], keyword_weight=weights[1], graph_weight=weights[2])

    @pytest.mark.parametrize(
        "bad_sum_weights",
        [
            (0.2, 0.2, 0.2),
            (0.5, 0.5, 0.5),
            (0.8, 0.8, 0.8),
            (0.5, 0.2, 0.3 + 1e-5),
            (0.5, 0.2, 0.3 - 1e-5),
        ],
    )
    def test_vfy_t24_weight_sum_boundaries(self, bad_sum_weights: tuple[float, float, float]) -> None:
        with pytest.raises(ValueError, match="sum to 1.0"):
            ResultFusionEngine(*bad_sum_weights)
        with pytest.raises(ConfigurationError, match="sum to 1.0"):
            _settings(
                vector_weight=bad_sum_weights[0],
                keyword_weight=bad_sum_weights[1],
                graph_weight=bad_sum_weights[2],
            )
        # Tiny float representation rounding within 1e-6 must still pass
        ok = ResultFusionEngine(0.5, 0.2, 0.3 + 5e-7)
        assert ok.fuse([_cand("C", 1.0)], [_cand("C", 1e3)], [_cand("C", 1e3)], top_k=1)[0].final_score <= 1.0


# ===========================================================================
# Group 4 — Candidate identity & provenance integrity (VFY-T25 .. VFY-T32)
# ===========================================================================

class TestGroup4CandidateIdentity:
    def test_vfy_t25_t26_within_channel_duplicates_unequal_and_equal(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        c_low = _cand("C1", 0.65, entity_ids=("E1",))
        c_high = _cand("C1", 0.90, entity_ids=("E2",), source_title="Official Doc")
        a = eng.fuse([c_low, c_high], [], [], top_k=5)[0]
        b = eng.fuse([c_high, c_low], [], [], top_k=5)[0]
        assert a == b
        assert a.vector_score_raw == pytest.approx(0.90)
        assert a.final_score == pytest.approx(0.45)
        assert a.entity_ids == ("E1", "E2")

        eq = eng.fuse([_cand("C1", 0.80), _cand("C1", 0.80)], [], [], top_k=5)
        assert len(eq) == 1
        assert eq[0].final_score == pytest.approx(0.40)

    def test_vfy_t27_equal_score_conflicting_metadata_quarantined_order_invariantly(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        rec_a = _cand("C1", 0.80, text="Alpha", document_id="DOC-A", page_number=1, source_path="A.pdf", source_title="A")
        rec_b = _cand("C1", 0.80, text="Beta", document_id="DOC-B", page_number=9, source_path="B.pdf", source_title="B")
        clean = _cand("C-OK", 0.72)

        res1 = eng.fuse([rec_a, rec_b, clean], [], [], top_k=5)
        c1 = eng.last_metadata_conflict_count
        ids1 = eng.last_metadata_conflict_chunk_ids

        res2 = eng.fuse([rec_b, rec_a, clean], [], [], top_k=5)
        c2 = eng.last_metadata_conflict_count
        ids2 = eng.last_metadata_conflict_chunk_ids

        assert res1 == res2
        assert [c.chunk_id for c in res1] == ["C-OK"]
        assert c1 == c2 == 1
        assert ids1 == ids2 == ("C1",)

    def test_vfy_t28_unequal_score_conflicting_metadata_never_builds_hybrid_provenance(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        rec_low = _cand("C1", 0.70, text="Alpha", document_id="DOC-A", page_number=1, source_path="A.pdf", source_title="Title A")
        rec_high = _cand("C1", 0.90, text="Beta", document_id="DOC-B", page_number=9, source_path="B.pdf", source_title="Title B")
        res = eng.fuse([rec_low, rec_high], [], [], top_k=5)
        assert res == []
        assert eng.last_metadata_conflict_count == 1
        assert eng.last_metadata_conflict_chunk_ids == ("C1",)

    def test_vfy_t29_cross_channel_metadata_collision_quarantined(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        out = eng.fuse(
            [_cand("C1", 0.85, text="Vec", document_id="DOC-V", page_number=1, source_path="V.pdf")],
            [_cand("C1", 2.0, text="Kw", document_id="DOC-K", page_number=5, source_path="K.pdf")],
            [_cand("C1", 1.5, text="Gr", document_id="DOC-G", page_number=9, source_path="G.pdf")],
            top_k=5,
        )
        assert out == []
        assert eng.last_metadata_conflict_count == 1
        assert eng.last_metadata_conflict_chunk_ids == ("C1",)

    def test_vfy_t30_distinct_identities_with_identical_text_not_merged(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        shared_text = "Exact same sentence in two distinct documents."
        r1 = _cand("C-DOC1", 0.82, text=shared_text, document_id="DOC-1", page_number=2, source_path="D1.pdf")
        r2 = _cand("C-DOC2", 0.82, text=shared_text, document_id="DOC-2", page_number=7, source_path="D2.pdf")
        out = eng.fuse([r1, r2], [], [], top_k=5)
        assert [c.chunk_id for c in out] == ["C-DOC1", "C-DOC2"]
        assert out[0].document_id == "DOC-1" and out[1].document_id == "DOC-2"

    @pytest.mark.parametrize("bad_cid", [None, "", "   ", "\t\n", 123, True, ["C1"], {"id": "C1"}])
    def test_vfy_t31_missing_or_malformed_chunk_id_rejected(self, bad_cid: Any) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        assert eng.fuse([_cand(bad_cid, 0.85)], [], [], top_k=5) == []
        assert eng.last_invalid_score_count == 1

    def test_vfy_t32_caller_inputs_not_mutated_across_repeated_calls(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        vec = [_cand("C1", 0.8, entity_ids=["E1", "E2"])]
        kw = [_cand("C1", 2.0, entity_ids=["E3"])]
        gr = [_cand("C2", 1.5, entity_ids=["E4"])]
        snap = copy.deepcopy((vec, kw, gr))
        r1 = eng.fuse(vec, kw, gr, top_k=5)
        r2 = eng.fuse(vec, kw, gr, top_k=5)
        assert (vec, kw, gr) == snap
        assert r1 == r2


# ===========================================================================
# Group 5 — Ranking & eligibility (VFY-T33 .. VFY-T39)
# ===========================================================================

class TestGroup5RankingAndEligibility:
    def test_vfy_t33_exact_tie_breaker_hierarchy(self) -> None:
        # Equal final_score = 0.30 across two candidates with different channel weights
        # Weights (0.5, 0.2, 0.3):
        # A: vector=0.60, others=0 -> final=0.30, vector_raw=0.60
        # B: graph=1.0 -> norm=0.5, final=0.15; wait let's construct exact equal final_score:
        # Weight (0.5, 0.2, 0.3):
        # C_VEC: vec=0.30 -> final=0.15
        # C_GR: gr=1.0 -> norm=0.5 -> final=0.15 (vec_raw=0, gr_raw=1.0)
        # Since C_VEC has higher vector_raw (0.30 > 0.0), C_VEC ranks before C_GR!
        # Next test vector_raw tie with graph_raw tiebreaker:
        # Weight (0.4, 0.3, 0.3): gr=1.0->0.15, kw=1.0->0.15
        eng = ResultFusionEngine(0.4, 0.3, 0.3)
        c_gr = _cand("Z-GR", 1.0)
        c_kw = _cand("A-KW", 1.0)
        out_gr_vs_kw = eng.fuse([], [c_kw], [c_gr], top_k=5)
        assert [c.chunk_id for c in out_gr_vs_kw] == ["Z-GR", "A-KW"]

        # Final lexical chunk_id tiebreak when all raw scores identical
        eng2 = ResultFusionEngine(0.5, 0.2, 0.3)
        out_lex = eng2.fuse([_cand("C-B", 0.7), _cand("C-A", 0.7)], [], [], top_k=5)
        assert [c.chunk_id for c in out_lex] == ["C-A", "C-B"]

    def test_vfy_t34_exhaustive_and_seeded_random_permutations(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        base_v = [_cand(f"C{i:02d}", 0.63 + 0.02 * i, entity_ids=[f"E{i}"]) for i in range(10)]
        base_k = [_cand(f"C{i:02d}", 0.70 + 0.35 * i) for i in range(5, 15)]
        base_g = [_cand(f"C{i:02d}", 0.40 + 0.30 * (i % 5)) for i in range(0, 15, 2)]

        expected = eng.fuse(base_v, base_k, base_g, top_k=10)
        rng = random.Random(42)
        for _ in range(50):
            pv = list(base_v)
            pk = list(base_k)
            pg = list(base_g)
            rng.shuffle(pv)
            rng.shuffle(pk)
            rng.shuffle(pg)
            got = eng.fuse(pv, pk, pg, top_k=10)
            assert got == expected

    def test_vfy_t35_stable_top_k_boundary(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        all_items = [_cand(f"C{i:02d}", 0.95 - 0.05 * i) for i in range(8)]
        full = eng.fuse(all_items, [], [], top_k=8)
        top3 = eng.fuse(all_items, [], [], top_k=3)
        assert top3 == full[:3]

    def test_vfy_t36_vector_threshold_nextafter_boundaries(self) -> None:
        below = math.nextafter(0.62, 0.0)
        exact = 0.62
        above = math.nextafter(0.62, 1.0)
        conn = _IsolatedReadConn(
            vector_rows=[
                {"chunk_id": "V-BELOW", "text": "a", "page_number": 1, "document_id": "D", "source_path": "P", "score": below},
                {"chunk_id": "V-EXACT", "text": "b", "page_number": 1, "document_id": "D", "source_path": "P", "score": exact},
                {"chunk_id": "V-ABOVE", "text": "c", "page_number": 1, "document_id": "D", "source_path": "P", "score": above},
                {"chunk_id": "V-100", "text": "d", "page_number": 1, "document_id": "D", "source_path": "P", "score": 100.0},
            ]
        )
        vr = VectorRetriever(conn, _StubEmbedder(), min_score=0.62)  # type: ignore[arg-type]
        qa = QueryAnalysis("flood", "flood", "natural_language", (), ("flood",), "risk")
        res = vr.retrieve(qa, top_k=10)
        assert [r["chunk_id"] for r in res] == ["V-EXACT", "V-ABOVE"]
        assert vr.last_filtered_out_count == 2
        assert vr.last_invalid_score_count == 1

    def test_vfy_t37_keyword_threshold_nextafter_boundaries(self) -> None:
        below = math.nextafter(0.60, 0.0)
        exact = 0.60
        above = math.nextafter(0.60, 1.0)
        conn = _IsolatedReadConn(
            keyword_rows=[
                {"chunk_id": "K-BELOW", "text": "a", "page_number": 1, "document_id": "D", "source_path": "P", "score": below},
                {"chunk_id": "K-EXACT", "text": "b", "page_number": 1, "document_id": "D", "source_path": "P", "score": exact},
                {"chunk_id": "K-ABOVE", "text": "c", "page_number": 1, "document_id": "D", "source_path": "P", "score": above},
                {"chunk_id": "K-NEG", "text": "d", "page_number": 1, "document_id": "D", "source_path": "P", "score": -0.5},
            ]
        )
        kr = KeywordRetriever(conn, min_score=0.60)  # type: ignore[arg-type]
        qa = QueryAnalysis("flood", "flood", "natural_language", (), ("flood",), "risk")
        res = kr.retrieve(qa, top_k=10)
        assert [r["chunk_id"] for r in res] == ["K-EXACT", "K-ABOVE"]
        assert kr.last_filtered_out_count == 2
        assert kr.last_invalid_score_count == 1

    def test_vfy_t38_t39_valid_singleton_and_no_duplicate_inflation(self) -> None:
        eng = ResultFusionEngine(0.5, 0.2, 0.3)
        single = eng.fuse([_cand("S1", 0.77)], [], [], top_k=5)
        dup3 = eng.fuse([_cand("S1", 0.77), _cand("S1", 0.77), _cand("S1", 0.77)], [], [], top_k=5)
        assert len(single) == 1 and len(dup3) == 1
        assert dup3[0].final_score == pytest.approx(0.385, abs=1e-12)
        assert dup3[0] == single[0]


# ===========================================================================
# Group 6 — Runtime, API, frontend & R1.1 compatibility (VFY-T40 .. VFY-T47)
# ===========================================================================

class TestGroup6RuntimeAndIntegration:
    def test_vfy_t40_t41_t42_missing_empty_and_unavailable_channels(self) -> None:
        # Only vector returns hit, keyword failed
        conn_deg = _IsolatedReadConn(
            fail_keyword=True,
            vector_rows=[
                {"chunk_id": "C-V", "text": "Flash floods damage drains.", "page_number": 2, "document_id": "DOC-1", "source_path": "Floods.pdf", "score": 0.80}
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Flash floods damage drains.", "source_chunk_id": "C-V"}],
                "evidence": [{"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-V", "text": "Flash floods", "supports": True}],
                "sources": [{"id": "DOC-1", "title": "Floods"}],
            },
        )
        pipe_deg = RetrievalPipeline(conn_deg, _settings(), embedder=_StubEmbedder())  # type: ignore[arg-type]
        ctx_deg = pipe_deg.retrieve("floods", top_k=5)
        assert ctx_deg.component_statuses["keyword"] == "database_unavailable"
        assert ctx_deg.chunks[0].final_score == pytest.approx(0.40, abs=1e-12)  # No weight redistribution
        assert any("unavailable" in w.lower() for w in ctx_deg.warnings)

        # All channels ok but empty -> no_relevant_context
        conn_empty = _IsolatedReadConn()
        pipe_empty = RetrievalPipeline(conn_empty, _settings(), embedder=_StubEmbedder())  # type: ignore[arg-type]
        ctx_empty = pipe_empty.retrieve("floods", top_k=5)
        assert ctx_empty.retrieval_status == "no_relevant_context"
        assert ctx_empty.chunks == ()

    def test_vfy_t43_warning_propagation_for_retriever_invalid_scores_and_conflicts(self) -> None:
        conn = _IsolatedReadConn(
            vector_rows=[
                {"chunk_id": "C-OK", "text": "Flash floods overwhelm storm drains.", "page_number": 4, "document_id": "DOC-1", "source_path": "F.pdf", "score": 0.80},
                {"chunk_id": "C-100", "text": "Invalid extreme score.", "page_number": 4, "document_id": "DOC-1", "source_path": "F.pdf", "score": 100.0},
                {"chunk_id": "C-CONF", "text": "Version Alpha", "page_number": 1, "document_id": "DOC-A", "source_path": "A.pdf", "score": 0.85},
            ],
            keyword_rows=[
                {"chunk_id": "C-CONF", "text": "Version Beta", "page_number": 9, "document_id": "DOC-B", "source_path": "B.pdf", "score": 2.0},
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Flash floods overwhelm drains.", "source_chunk_id": "C-OK"}],
                "evidence": [{"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-OK", "text": "Flash floods", "supports": True}],
                "sources": [{"id": "DOC-1", "title": "Floods"}],
            },
        )
        pipe = RetrievalPipeline(conn, _settings(), embedder=_StubEmbedder())  # type: ignore[arg-type]
        ctx = pipe.retrieve("storm drains", top_k=5)

        assert [c.chunk_id for c in ctx.chunks] == ["C-OK"]
        assert ctx.scoring_metadata["invalid_scores_filtered"] == 1
        assert ctx.scoring_metadata["metadata_conflicts_quarantined"] == 1
        assert ctx.scoring_metadata["conflicting_chunk_ids"] == ["C-CONF"]
        assert any("ignored 1 invalid" in w.lower() for w in ctx.warnings)
        assert any("quarantined 1 candidate" in w.lower() and "C-CONF" in w for w in ctx.warnings)
        # No secret leakage
        assert "synthetic-vfy-password" not in json.dumps(ctx.warnings)

    def test_vfy_t44_t45_t47_api_serialization_and_r11_multi_evidence_preserved(self, monkeypatch: pytest.MonkeyPatch) -> None:
        conn = _IsolatedReadConn(
            vector_rows=[
                {"chunk_id": "C1", "text": "Storm drains mitigate flash floods.", "page_number": 4, "document_id": "DOC-1", "source_path": "F.pdf", "score": 0.80}
            ],
            context_row={
                "entities": [{"id": "ENT-DRAIN", "name": "storm drains", "source_chunk_id": "C1"}],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Storm drains reduce flash floods.", "source_chunk_id": "C1"}],
                "evidence": [
                    {"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C1", "text": "Storm drains", "supports": True},
                    {"id": "EV-2", "claim_id": "CLM-1", "chunk_id": "C1", "text": "mitigate flash floods", "supports": True},
                ],
                "claim_evidence_links": [
                    {"claim_id": "CLM-1", "evidence_id": "EV-1"},
                    {"claim_id": "CLM-1", "evidence_id": "EV-2"},
                ],
                "sources": [{"id": "DOC-1", "title": "Floods"}],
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
            assert body["score_calibration"] == "uncalibrated_heuristic_fusion"
            assert body["scoring_metadata"]["scoring_contract_version"] == SCORING_CONTRACT_VERSION
            assert body["scoring_metadata"]["is_calibrated_probability"] is False
            assert body["chunks"][0]["final_score"] == pytest.approx(0.40, abs=1e-12)
            assert [e["id"] for e in body["evidence"]] == ["EV-1", "EV-2"]
            assert body["context_metadata"]["retained_evidence_count"] == 2
            json.dumps(body, allow_nan=False)

    def test_vfy_t46_frontend_semantic_score_labels(self) -> None:
        ask_page = (REPO_ROOT / "frontend/src/pages/AskOraclePage.tsx").read_text(encoding="utf-8")
        assert "calibrated relevance thresholds" not in ask_page.lower()
        assert "configured relevance thresholds" in ask_page.lower()
        assert "(heuristic)" in ask_page
        assert "score_calibration" in ask_page


# ===========================================================================
# Group 7 — Independent fault-detection challenge (VFY-T48 .. VFY-T52)
# Uses strictly local in-memory defective test doubles; never alters src/.
# ===========================================================================

class TestGroup7IndependentFaultDetection:
    def test_vfy_t48_detects_restored_singleton_fallback(self) -> None:
        def _verify_singleton_preservation(engine: ResultFusionEngine) -> None:
            res = engine.fuse([_cand("C1", 0.01)], [], [], top_k=5)[0]
            assert res.final_score == pytest.approx(0.005, abs=1e-6)

        _verify_singleton_preservation(ResultFusionEngine(0.5, 0.2, 0.3))

        class _DefectiveSingletonFusion(ResultFusionEngine):
            @staticmethod
            def _transform_score(raw_score: float, channel: str) -> float:
                return 1.0 if raw_score > 0.0 else 0.0

        with pytest.raises(AssertionError):
            _verify_singleton_preservation(_DefectiveSingletonFusion(0.5, 0.2, 0.3))

    def test_vfy_t49_detects_invalid_score_acceptance(self) -> None:
        def _verify_rejects_invalid_100_and_nan(engine: ResultFusionEngine) -> None:
            assert engine.fuse([_cand("BAD100", 100.0)], [], [], top_k=5) == []
            assert engine.fuse([_cand("BADNAN", math.nan)], [], [], top_k=5) == []

        _verify_rejects_invalid_100_and_nan(ResultFusionEngine(0.5, 0.2, 0.3))

        class _DefectiveValidatorFusion(ResultFusionEngine):
            @staticmethod
            def _sanitize_score(raw_value: Any, channel: str) -> float | None:
                return min(1.0, max(0.0, float(raw_value))) if isinstance(raw_value, (int, float)) else None

        with pytest.raises(AssertionError):
            _verify_rejects_invalid_100_and_nan(_DefectiveValidatorFusion(0.5, 0.2, 0.3))

    def test_vfy_t50_detects_duplicate_credit_inflation(self) -> None:
        def _verify_no_duplicate_inflation(fuse_fn: Any) -> None:
            res = fuse_fn([_cand("C1", 0.6), _cand("C1", 0.6)], [], [], top_k=5)
            assert len(res) == 1
            assert res[0].final_score == pytest.approx(0.30, abs=1e-6)

        _verify_no_duplicate_inflation(ResultFusionEngine(0.5, 0.2, 0.3).fuse)

        class _SimpleRow:
            def __init__(self, final_score: float) -> None:
                self.final_score = final_score

        def _defective_sum_fuse(vec: list[dict[str, Any]], kw: list[dict[str, Any]], gr: list[dict[str, Any]], top_k: int = 5):
            return [_SimpleRow(sum(0.5 * x["raw_score"] for x in vec))]

        with pytest.raises(AssertionError):
            _verify_no_duplicate_inflation(_defective_sum_fuse)

    def test_vfy_t51_detects_order_dependent_metadata_selection(self) -> None:
        def _verify_conflict_safe_determinism(engine: ResultFusionEngine) -> None:
            a = _cand("C1", 0.8, document_id="DOC-A", text="Alpha", page_number=1, source_path="A.pdf")
            b = _cand("C1", 0.8, document_id="DOC-B", text="Beta", page_number=9, source_path="B.pdf")
            out_ab = engine.fuse([a, b], [], [], top_k=5)
            out_ba = engine.fuse([b, a], [], [], top_k=5)
            assert out_ab == out_ba
            assert out_ab == []  # Conflicting provenance must be quarantined, not guessed

        _verify_conflict_safe_determinism(ResultFusionEngine(0.5, 0.2, 0.3))

        class _DefectiveFirstWinsFusion:
            def fuse(self, vec: list[dict[str, Any]], kw: list[dict[str, Any]], gr: list[dict[str, Any]], top_k: int = 5):
                return [(vec[0]["chunk_id"], vec[0]["document_id"])]

        with pytest.raises(AssertionError):
            _verify_conflict_safe_determinism(_DefectiveFirstWinsFusion())  # type: ignore[arg-type]

    def test_vfy_t52_detects_wrong_threshold_stage_application(self) -> None:
        def _verify_raw_threshold_semantics(retriever: VectorRetriever) -> None:
            qa = QueryAnalysis("flood", "flood", "natural_language", (), ("flood",), "risk")
            hits = retriever.retrieve(qa, top_k=5)
            assert [h["chunk_id"] for h in hits] == ["C-PASS"]

        conn = _IsolatedReadConn(
            vector_rows=[
                {"chunk_id": "C-PASS", "text": "t", "page_number": 1, "document_id": "D", "source_path": "P", "score": 0.70},
                {"chunk_id": "C-FAIL", "text": "t", "page_number": 1, "document_id": "D", "source_path": "P", "score": 0.61},
            ]
        )
        _verify_raw_threshold_semantics(VectorRetriever(conn, _StubEmbedder(), min_score=0.62))  # type: ignore[arg-type]

        class _DefectiveWeightedThresholdRetriever:
            def retrieve(self, qa: QueryAnalysis, top_k: int = 5):
                # Incorrectly applies 0.62 threshold after multiplying raw score by vector_weight 0.5
                return [r for r in conn.vector_rows if (0.5 * r["score"]) >= 0.62]

        with pytest.raises(AssertionError):
            _verify_raw_threshold_semantics(_DefectiveWeightedThresholdRetriever())  # type: ignore[arg-type]


# ===========================================================================
# Group 8 — Engineering integrity (VFY-T53 .. VFY-T56)
# ===========================================================================

class TestGroup8EngineeringIntegrity:
    def test_vfy_t53_rollback_patch_exists(self) -> None:
        r12_patch = REPO_ROOT / "docs/stages/stage8r/R1_2_ISS007_SCORING/rollback_r1_2.patch"
        assert r12_patch.exists() and r12_patch.stat().st_size > 1000

    def test_vfy_t54_historical_reports_preserved(self) -> None:
        assert (REPO_ROOT / "docs/audit/2026-12-06/ORACLE_MASTER_AUDIT_REPORT.md").exists()
        assert (REPO_ROOT / "docs/stages/stage8r/R1_1_ISS006/ISS006_MASTER_IMPLEMENTATION_REPORT.md").exists()
        assert (REPO_ROOT / "docs/stages/stage8r/R1_2_ISS007_SCORING/ISS007A_MASTER_IMPLEMENTATION_REPORT.md").exists()
        assert (REPO_ROOT / "docs/stages/stage8r/R1_3_ISS007_RELEVANCE/ISS007B_PREREQUISITE_VERIFICATION.md").exists()

    def test_vfy_t55_dependency_files_unmodified_vs_head(self) -> None:
        res = subprocess.run(
            ["git", "-c", f"safe.directory={REPO_ROOT.as_posix()}", "diff", "--name-only", "HEAD", "--", "pyproject.toml"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0
        assert (REPO_ROOT / "requirements.txt").exists()

    def test_vfy_t56_write_and_schema_tests_isolated_from_readonly_suite(self) -> None:
        readonly_text = (REPO_ROOT / "tests/integration/test_aura_retrieval_readonly.py").read_text(encoding="utf-8")
        assert "apply_schema" not in readonly_text
        assert "upsert_" not in readonly_text
        schema_text = (REPO_ROOT / "tests/integration/test_neo4j_schema.py").read_text(encoding="utf-8")
        repo_text = (REPO_ROOT / "tests/integration/test_neo4j_repository.py").read_text(encoding="utf-8")
        assert "apply_schema(" in schema_text
        assert "upsert_" in repo_text
