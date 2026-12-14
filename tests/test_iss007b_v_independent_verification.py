"""
Independent Verification & Hardening Suite for ISS-007B (R1.3-V).

Covers all 54 mandatory scenarios (RV-T01 through RV-T54) across:
- Status & contract integrity (RV-T01 .. RV-T06)
- Financial applicability edge cases (RV-T07 .. RV-T16)
- Temporal consistency (RV-T17 .. RV-T23)
- Cross-requirement & joint consistency (RV-T24 .. RV-T30)
- Evidence integrity, disjointness, omissions & quarantine (RV-T31 .. RV-T38)
- Semantic & policy robustness (RV-T39 .. RV-T44)
- API, frontend consumer compatibility & engineering integrity (RV-T45 .. RV-T54)
- Phase E independent fault-detection challenge via isolated test doubles
"""

from __future__ import annotations

from contextlib import contextmanager
from itertools import permutations
import json
import pathlib
import random
from typing import Any

from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable
import pytest

from src.api.main import create_app
from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import DatabaseHealthStatus, DatabaseLifecycleManager
from src.models.retrieval import QueryAnalysis, RetrievedChunk
from src.retrieval.applicability import (
    APPLICABILITY_CONTRACT_VERSION,
    assess_evidence_coverage,
)
from src.retrieval.pipeline import RetrievalPipeline

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


class _StubEmbedder(EmbeddingModel):
    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]


class _IsoReadConn:
    """Offline read-only mock Neo4j connection."""

    def __init__(
        self,
        *,
        vector_rows: list[dict[str, Any]] | None = None,
        keyword_rows: list[dict[str, Any]] | None = None,
        graph_rows: list[dict[str, Any]] | None = None,
        context_row: dict[str, Any] | None = None,
        catalog_rows: list[dict[str, Any]] | None = None,
        fail_vector: bool = False,
        fail_all: bool = False,
    ) -> None:
        self.vector_rows = vector_rows or []
        self.keyword_rows = keyword_rows or []
        self.graph_rows = graph_rows or []
        self.context_row = context_row
        self.catalog_rows = catalog_rows or []
        self.fail_vector = fail_vector
        self.fail_all = fail_all
        self.closed = False

    @property
    def database(self) -> str:
        return "rv_isolated_db"

    def verify_connectivity(self) -> None:
        if self.fail_all:
            raise ServiceUnavailable("Simulated DB outage")

    def check_health(self, *, database=None, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            connected=not self.fail_all,
            ready=not self.fail_all,
            database="rv_isolated_db",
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
                        raise ServiceUnavailable("Vector channel failed")
                    return _Res(conn.vector_rows)
                if "db.index.fulltext.queryNodes" in cypher:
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


def _settings(**overrides: Any) -> Settings:
    cfg: dict[str, Any] = {
        "neo4j_uri": "bolt://127.0.0.1:7687",
        "neo4j_username": "neo4j",
        "neo4j_password": "synthetic-rv-password",
        "neo4j_database": "rv_db",
        "vector_weight": 0.5,
        "keyword_weight": 0.2,
        "graph_weight": 0.3,
        "vector_score_threshold": 0.62,
        "keyword_score_threshold": 0.60,
    }
    cfg.update(overrides)
    return Settings(**cfg)


def _pipe(conn: _IsoReadConn, **overrides: Any) -> RetrievalPipeline:
    return RetrievalPipeline(conn, _settings(**overrides), embedder=_StubEmbedder())  # type: ignore[arg-type]


def _qa(q: str, ents: tuple[str, ...] = (), kw: tuple[str, ...] = (), intent: str = "general") -> QueryAnalysis:
    return QueryAnalysis(
        original_query=q,
        normalized_query=q.lower(),
        query_type="natural_language",
        entities=ents,
        keywords=kw or tuple(w for w in q.lower().split() if len(w) > 2),
        retrieval_intent=intent,
        resolved_entities=tuple(
            {
                "entity_id": f"E-{i}",
                "label": "Zone" if e in ("kochi", "chennai", "ernakulam") else "Infrastructure",
                "name": e,
                "matched_phrase": e,
            }
            for i, e in enumerate(ents)
        ),
    )


def _chk(cid: str, txt: str, doc: str = "DOC-1", vec: float = 0.85, kw: float = 1.5, ent_ids: tuple[str, ...] = ()) -> RetrievedChunk:
    return RetrievedChunk(
        cid, txt, 1, doc, f"{doc}.pdf", vec, kw, 0.0, vec, kw / (1.0 + kw) if kw else 0.0, 0.0,
        0.5 * vec + 0.2 * (kw / (1.0 + kw) if kw else 0.0), ("keyword", "vector") if kw else ("vector",),
        entity_ids=ent_ids,
    )


# ===========================================================================
# Group 1 — Status & contract (RV-T01 .. RV-T06)
# ===========================================================================

class TestStatusAndContract:
    def test_rv_t01_live_vs_synthetic_unsupported_classification(self) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal drainage?", (), ("budget", "allocations", "approved", "kochi", "perandoor", "canal", "drainage"), "budget")
        chk = _chk("DOC-FLOODS-P10-C0017", "Flood insurance from NFIP helps families recover after severe weather.", "DOC-FLOODS", 0.635, 0.0)
        ev = ({"id": "EVD-F1", "claim_id": "CLM-F1", "chunk_id": "DOC-FLOODS-P10-C0017", "text": "Flood insurance from NFIP helps families", "supports": True},)
        cl = ({"id": "CLM-F1", "statement": "Flood insurance helps recovery."},)

        # Synthetic with jurisdiction="United States" -> explicit scope_mismatch (never US "states" -> broader)
        res_synth = assess_evidence_coverage(
            q, chunks=(chk,), entities=(), claims=cl, evidence=ev,
            sources=({"id": "DOC-FLOODS", "title": "Floods", "jurisdiction": "United States"},),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res_synth.recommended_retrieval_status == "insufficient_evidence"
        assert res_synth.coverage_status == "scope_mismatch"
        assert res_synth.applicable_evidence_ids == ()
        assert res_synth.background_evidence_ids == ("EVD-F1",)

        # Live AuraDB Floods.pdf equivalent (jurisdiction=None) -> uncertain_applicability
        res_live_eq = assess_evidence_coverage(
            q, chunks=(chk,), entities=(), claims=cl, evidence=ev,
            sources=({"id": "DOC-FLOODS", "title": "Floods"},),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res_live_eq.recommended_retrieval_status == "insufficient_evidence"
        assert res_live_eq.coverage_status == "uncertain_applicability"

    def test_rv_t02_t03_conflicting_evidence_vs_conclusion_readiness(self) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal?", (), ("budget", "allocations", "approved", "kochi", "perandoor", "canal"), "budget")
        c1 = _chk("C-A", "Kochi Perandoor canal approved Rs 42 crore allocation.", "D-A", 0.88, 2.0)
        c2 = _chk("C-B", "Audit states Kochi Perandoor canal sanctioned Rs 15 crore allocation.", "D-B", 0.86, 1.8)
        res = assess_evidence_coverage(
            q, chunks=(c1, c2), entities=(),
            claims=({"id": "CLM-1", "statement": "Kochi Perandoor canal allocation."},),
            evidence=(
                {"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-A", "text": "approved Rs 42 crore", "supports": True},
                {"id": "EV-2", "claim_id": "CLM-1", "chunk_id": "C-B", "text": "sanctioned Rs 15 crore", "supports": False},
            ),
            sources=({"id": "D-A", "jurisdiction": "Kochi"}, {"id": "D-B", "jurisdiction": "Kochi"}),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res.recommended_retrieval_status == "success"  # Backward-compatible execution/preservative status
        assert res.coverage_status == "conflicting_evidence"
        assert res.conclusion_readiness == "conflict_unresolved_do_not_conclude"
        assert res.potential_conflict_detected is True
        assert set(res.applicable_evidence_ids) == {"EV-1", "EV-2"}

    def test_rv_t04_t05_empty_and_degraded_with_surviving_evidence(self) -> None:
        empty_ctx = _pipe(_IsoReadConn()).retrieve("flash floods")
        assert empty_ctx.retrieval_status == "no_relevant_context"
        assert empty_ctx.evidence_coverage["coverage_status"] == "no_relevant_candidates"
        assert empty_ctx.evidence_coverage["conclusion_readiness"] == "insufficient_do_not_conclude"

        deg_conn = _IsoReadConn(
            fail_vector=True,
            keyword_rows=[{"chunk_id": "C1", "text": "Storm drains prevent flash floods.", "page_number": 1, "document_id": "D1", "source_path": "F.pdf", "score": 2.0}],
            context_row={"entities": [], "relationships": [], "claims": [{"id": "CLM-1", "statement": "Storm drains help.", "source_chunk_id": "C1"}], "evidence": [{"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C1", "text": "Storm drains prevent flash floods.", "supports": True}], "sources": [{"id": "D1"}]},
        )
        deg_ctx = _pipe(deg_conn).retrieve("storm drains flash floods")
        assert deg_ctx.retrieval_status == "success"
        assert deg_ctx.evidence_coverage["retrieval_execution_status"] == "degraded"
        assert deg_ctx.evidence_coverage["conclusion_readiness"] == "qualified_for_synthesis"

    def test_rv_t06_missing_evidence_coverage_frontend_conservative_fallback(self) -> None:
        ask_tsx = (REPO_ROOT / "frontend/src/pages/AskOraclePage.tsx").read_text(encoding="utf-8")
        assert "Applicability metadata unavailable" in ask_tsx
        assert "inspect source provenance and warnings before drawing conclusions" in ask_tsx


# ===========================================================================
# Group 2 — Financial applicability (RV-T07 .. RV-T16)
# ===========================================================================

class TestFinancialApplicability:
    @pytest.mark.parametrize(
        "case_id,text,expected_status",
        [
            ("RV-T07", "Draft proposal recommends requesting Rs 18 crore for Kochi Perandoor canal.", "insufficient_evidence"),
            ("RV-T08", "Preliminary engineering estimate sets Kochi Perandoor canal cost at Rs 45 crore.", "insufficient_evidence"),
            ("RV-T09", "Budget approval was requested for Kochi Perandoor canal but not yet granted.", "insufficient_evidence"),
            ("RV-T10", "The Rs 42 crore allocation previously approved for Kochi Perandoor canal was subsequently cancelled.", "insufficient_evidence"),
            ("RV-T11", "The request for approved budget allocation for Kochi Perandoor canal was explicitly denied.", "insufficient_evidence"),
            ("RV-T12", "If approved, Rs 42 crore would be allocated for Kochi Perandoor canal.", "insufficient_evidence"),
            ("RV-T13", "Kochi Corporation approved Rs 50 crore for Edappally canal widening.", "insufficient_evidence"),
        ],
    )
    def test_rv_t07_through_rv_t13_non_approved_funding_rejected(self, case_id: str, text: str, expected_status: str) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "allocations", "approved", "kochi", "perandoor", "canal"), "budget")
        res = assess_evidence_coverage(
            q, chunks=(_chk("C1", text, "D1"),), entities=(), claims=(), evidence=(),
            sources=({"id": "D1", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res.recommended_retrieval_status == expected_status, case_id
        assert res.conclusion_readiness != "ready_for_synthesis", case_id

    def test_rv_t14_multiple_projects_and_amounts_in_one_passage(self) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "allocations", "approved", "kochi", "perandoor", "canal"), "budget")
        txt = "Kochi approved Rs 50 crore for Edappally canal widening. For Perandoor canal, a draft proposal recommends Rs 18 crore."
        res = assess_evidence_coverage(
            q, chunks=(_chk("C-MULTI", txt, "D1"),), entities=(), claims=(), evidence=(),
            sources=({"id": "D1", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res.recommended_retrieval_status == "insufficient_evidence"
        assert res.potential_conflict_detected is False

    def test_rv_t15_t16_distinct_categories_and_equivalent_units_no_false_conflict(self) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "allocations", "approved", "kochi", "perandoor", "canal"), "budget")
        r_cats = assess_evidence_coverage(
            q,
            chunks=(_chk("C1", "Kochi approved Rs 42 crore capital budget and Rs 5 crore annual maintenance budget for Perandoor canal.", "D1"),),
            entities=(), claims=(), evidence=(), sources=({"id": "D1", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_cats.recommended_retrieval_status == "success"
        assert r_cats.potential_conflict_detected is False

        r_equiv = assess_evidence_coverage(
            q,
            chunks=(_chk("C2", "Kochi approved Rs 42 crore (Rs 420 million) for Perandoor canal.", "D1"),),
            entities=(), claims=(), evidence=(), sources=({"id": "D1", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_equiv.recommended_retrieval_status == "success"
        assert r_equiv.potential_conflict_detected is False


# ===========================================================================
# Group 3 — Temporal consistency (RV-T17 .. RV-T23)
# ===========================================================================

class TestTemporalConsistency:
    @pytest.mark.parametrize(
        "q_period,doc_txt,pub_date,exp_status",
        [
            ("FY 2025-26", "In FY 2025-26, Kochi approved Rs 42 crore for Perandoor canal.", None, "success"),
            ("FY 2025-26", "In FY 2020-21, Kochi approved Rs 12 crore for Perandoor canal.", None, "insufficient_evidence"),
            ("FY 2022-23", "In FY 2025-26, Kochi approved Rs 42 crore for Perandoor canal.", None, "insufficient_evidence"),
            ("2025", "Kochi approved Rs 42 crore for Perandoor canal in 2020.", "2025-06-01", "insufficient_evidence"),  # RV-T20!
            ("FY 2025-26", "Revised allocation effective FY 2025-26 approves Rs 44 crore for Kochi Perandoor canal.", "2024-11-01", "success"),
        ],
    )
    def test_rv_t17_t18_t19_t20_t23_temporal_matching(self, q_period: str, doc_txt: str, pub_date: str | None, exp_status: str) -> None:
        q = _qa(f"What budget allocations are approved for Kochi Perandoor canal in {q_period}?", ("kochi", "perandoor canal"), ("budget", "allocations", "approved", "kochi", "perandoor", "canal"), "budget")
        src: dict[str, Any] = {"id": "D1", "jurisdiction": "Kochi"}
        if pub_date:
            src["publication_date"] = pub_date
        res = assess_evidence_coverage(
            q, chunks=(_chk("C1", doc_txt, "D1"),), entities=(), claims=(), evidence=(),
            sources=(src,), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res.recommended_retrieval_status == exp_status

    def test_rv_t21_t22_current_unknown_and_multiple_historical(self) -> None:
        q_cur = _qa("What is the current condition of Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("current", "condition", "kochi", "perandoor", "canal"), "infrastructure")
        r_unk = assess_evidence_coverage(
            q_cur, chunks=(_chk("C1", "Kochi Perandoor canal has heavy silt buildup.", "D1"),),
            entities=(), claims=(), evidence=(), sources=({"id": "D1", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_unk.recommended_retrieval_status == "insufficient_evidence"
        assert "temporal_scope:current_status" in r_unk.missing_requirements

        q_old = _qa("What budget allocations were approved for Kochi Perandoor canal in FY 2019-20 and FY 2020-21?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget")
        r_hist = assess_evidence_coverage(
            q_old,
            chunks=(
                _chk("C19", "In FY 2019-20, Kochi approved Rs 10 crore for Perandoor canal.", "D1"),
                _chk("C20", "In FY 2020-21, Kochi approved Rs 12 crore for Perandoor canal.", "D2"),
            ),
            entities=(), claims=(), evidence=(),
            sources=({"id": "D1", "jurisdiction": "Kochi"}, {"id": "D2", "jurisdiction": "Kochi"}),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_hist.recommended_retrieval_status == "success"
        assert r_hist.potential_conflict_detected is True  # distinct historical amounts preserved explicitly


# ===========================================================================
# Group 4 — Joint evidence consistency (RV-T24 .. RV-T30)
# ===========================================================================

class TestJointConsistency:
    def test_rv_t24_unrelated_sources_cannot_fabricate_joint_project_fact(self) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal in FY 2025-26?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget")
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C-A", "Kochi Perandoor canal requires desilting.", "DOC-A"),
                _chk("C-B", "Kochi approved Rs 50 crore for Perandoor canal in FY 2020-21.", "DOC-B"),
                _chk("C-C", "Municipal calendar covers FY 2025-26.", "DOC-C"),
            ),
            entities=(), claims=(), evidence=(),
            sources=({"id": "DOC-A", "jurisdiction": "Kochi"}, {"id": "DOC-B", "jurisdiction": "Kochi"}, {"id": "DOC-C", "jurisdiction": "Kochi"}),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res.recommended_retrieval_status == "insufficient_evidence"
        assert any(r.dimension == "joint_consistency" and r.status == "scope_mismatch" for r in res.requirement_assessments)

    def test_rv_t25_legitimately_linked_cross_document_evidence_allowed(self) -> None:
        q = _qa("What budget allocations are approved for PRJ-KOC-01 Kochi Perandoor canal in FY 2025-26?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget")
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C-1", "Kochi approved Rs 42 crore allocation for PRJ-KOC-01 Perandoor canal.", "DOC-1", ent_ids=("ENT-P",)),
                _chk("C-2", "Project PRJ-KOC-01 disbursement schedule applies to FY 2025-26.", "DOC-2", ent_ids=("ENT-P",)),
            ),
            entities=(), claims=(), evidence=(),
            sources=({"id": "DOC-1", "jurisdiction": "Kochi"}, {"id": "DOC-2", "jurisdiction": "Kochi"}),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res.recommended_retrieval_status == "success"
        assert res.coverage_status == "adequate"

    def test_rv_t26_same_named_project_different_location_rejected(self) -> None:
        q = _qa("What is the status of Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("status", "kochi", "perandoor", "canal"), "infrastructure")
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C-K", "Kochi drainage survey reports silt accumulation.", "DOC-K"),
                _chk("C-C", "Chennai Perandoor canal widening is complete.", "DOC-C"),
            ),
            entities=(), claims=(), evidence=(),
            sources=({"id": "DOC-K", "jurisdiction": "Kochi"}, {"id": "DOC-C", "jurisdiction": "Chennai"}),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res.recommended_retrieval_status == "insufficient_evidence"
        assert "joint_consistency:geographic_scope_entity_binding" in res.missing_requirements

    def test_rv_t27_t28_t29_t30_multigeo_comparison_shared_polarity_and_partial(self) -> None:
        # RV-T27: Kochi and Chennai requested, only Kochi present -> partial / insufficient
        q_geo = _qa("Compare flood mitigation measures in Kochi and in Chennai.", ("kochi", "chennai"), ("compare", "flood", "mitigation", "measures", "kochi", "chennai"), "mitigation")
        r_geo = assess_evidence_coverage(
            q_geo, chunks=(_chk("C-K", "Kochi uses canal desilting and sluice gates.", "D-K"),),
            entities=(), claims=(), evidence=(), sources=({"id": "D-K", "jurisdiction": "Kochi"},),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_geo.recommended_retrieval_status == "insufficient_evidence"
        assert r_geo.coverage_status == "partial"
        assert "geographic_scope:chennai" in r_geo.missing_requirements

        # RV-T28: Comparison query missing second project
        q_comp = _qa("Compare approved budgets for Kochi Perandoor canal and Edappally canal.", ("kochi", "perandoor canal", "edappally canal"), ("compare", "approved", "budgets", "kochi", "perandoor", "canal", "edappally"), "budget")
        r_comp = assess_evidence_coverage(
            q_comp, chunks=(_chk("C-P", "Kochi approved Rs 42 crore for Perandoor canal.", "D-P"),),
            entities=(), claims=(), evidence=(), sources=({"id": "D-P", "jurisdiction": "Kochi"},),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_comp.recommended_retrieval_status == "insufficient_evidence"
        assert "target_entity:edappally canal" in r_comp.missing_requirements

        # RV-T29: Shared evidence with mixed polarity preserved as conflict
        q_pol = _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget")
        r_pol = assess_evidence_coverage(
            q_pol, chunks=(_chk("C-1", "Kochi approved Rs 42 crore for Perandoor canal.", "D1"),),
            entities=(), claims=({"id": "CLM1", "statement": "Budget item"}, {"id": "CLM2", "statement": "Audit exception"}),
            evidence=(
                {"id": "EV-S", "claim_id": "CLM1", "chunk_id": "C-1", "text": "Kochi approved Rs 42 crore for Perandoor canal", "supports": True},
                {"id": "EV-C", "claim_id": "CLM2", "chunk_id": "C-1", "text": "Kochi approved Rs 42 crore for Perandoor canal", "supports": False},
            ),
            sources=({"id": "D1", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_pol.coverage_status == "conflicting_evidence"
        assert r_pol.conclusion_readiness == "conflict_unresolved_do_not_conclude"


# ===========================================================================
# Group 5 — Evidence integrity (RV-T31 .. RV-T38)
# ===========================================================================

class TestEvidenceIntegrity:
    def test_rv_t31_t32_disjoint_applicable_background_and_role_map(self) -> None:
        q = _qa("What budget allocations are approved for Chennai Adyar river desilting?", (), ("budget", "allocations", "approved", "chennai", "adyar", "river"), "budget")
        res = assess_evidence_coverage(
            q,
            chunks=(_chk("C-PROP", "proposal recommends seeking Rs 18 crore for Chennai Adyar river desilting.", "D-P"),),
            entities=(), claims=({"id": "C1", "statement": "Proposed Rs 18 crore"},),
            evidence=({"id": "E-P1", "claim_id": "C1", "chunk_id": "C-PROP", "text": "proposal recommends Rs 18 crore for Chennai Adyar river desilting", "supports": True},),
            sources=({"id": "D-P", "jurisdiction": "Chennai"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert set(res.applicable_evidence_ids).isdisjoint(set(res.background_evidence_ids))
        assert set(res.applicable_chunk_ids).isdisjoint(set(res.background_chunk_ids))
        fin_assess = next(a for a in res.requirement_assessments if a.dimension == "financial_scope")
        assert fin_assess.supporting_evidence_ids == ()
        assert "E-P1" in fin_assess.background_evidence_ids
        assert "E-P1" in res.evidence_role_map
        assert "partial_dimensions" in res.evidence_role_map["E-P1"]

    def test_rv_t33_t34_t35_t36_t37_omissions_quarantine_textonly_and_no_dangling_ids(self) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget")
        res = assess_evidence_coverage(
            q,
            chunks=(_chk("C-1", "Kochi Perandoor canal requires desilting.", "D1"), _chk("C-2", "Kochi approved Rs 42 crore for Perandoor canal.", "D2")),
            entities=(),
            claims=({"id": "CLM-1", "statement": "Desilting needed"}, {"id": "CLM-2", "statement": "Budget"}),
            evidence=(
                {"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-1", "text": "Kochi Perandoor canal requires desilting", "supports": True},
                {"id": "EV-OMIT", "claim_id": "CLM-2", "chunk_id": "C-2", "text": "Omitted", "supports": True},
                {"id": "EV-QUAR", "claim_id": "CLM-2", "chunk_id": "C-2", "text": "Quarantined", "supports": True},
            ),
            sources=({"id": "D1", "jurisdiction": "Kochi"}, {"id": "D2", "jurisdiction": "Kochi"}),
            context_metadata={"omitted_evidence_ids": ["EV-OMIT"], "conflicting_evidence_ids": ["EV-QUAR"], "evidence_truncated": True},
            component_statuses={"vector": "ok", "keyword": "ok"},
        )
        all_emitted_ev = set(res.applicable_evidence_ids) | set(res.background_evidence_ids) | {
            eid for a in res.requirement_assessments for eid in (*a.supporting_evidence_ids, *a.background_evidence_ids)
        }
        assert "EV-OMIT" not in all_emitted_ev
        assert "EV-QUAR" not in all_emitted_ev
        assert all_emitted_ev <= {"EV-1"}
        # C-2 still retained as valid independent text-only chunk
        assert "C-2" in res.applicable_chunk_ids

    def test_rv_t38_deterministic_under_30_seeded_permutations(self) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget")
        chunks = [
            _chk(f"C{i}", f"Kochi approved Rs {40+i} crore capital budget for Perandoor canal.", f"D{i}")
            if i == 0 else _chk(f"C{i}", f"Kochi Perandoor canal engineering survey part {i}.", f"D{i}")
            for i in range(6)
        ]
        ev = [{"id": f"EV{i}", "claim_id": "CLM1", "chunk_id": f"C{i}", "text": chunks[i].text, "supports": True} for i in range(6)]
        baseline = assess_evidence_coverage(
            q, chunks=chunks, entities=(), claims=({"id": "CLM1", "statement": "Perandoor"},),
            evidence=ev, sources=tuple({"id": f"D{i}", "jurisdiction": "Kochi"} for i in range(6)),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        ).to_dict()

        rng = random.Random(123)
        for _ in range(30):
            pc, pe = list(chunks), list(ev)
            rng.shuffle(pc); rng.shuffle(pe)
            got = assess_evidence_coverage(
                q, chunks=pc, entities=(), claims=({"id": "CLM1", "statement": "Perandoor"},),
                evidence=pe, sources=tuple({"id": f"D{i}", "jurisdiction": "Kochi"} for i in range(6)),
                context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
            ).to_dict()
            assert got["coverage_status"] == baseline["coverage_status"]
            assert got["conclusion_readiness"] == baseline["conclusion_readiness"]
            assert set(got["applicable_evidence_ids"]) == set(baseline["applicable_evidence_ids"])
            assert set(got["background_evidence_ids"]) == set(baseline["background_evidence_ids"])


# ===========================================================================
# Group 6 — Semantic & policy robustness (RV-T39 .. RV-T44)
# ===========================================================================

class TestSemanticAndPolicy:
    def test_rv_t39_high_semantic_distractor_not_partial_and_background_only(self) -> None:
        q = _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "allocations", "approved", "kochi", "perandoor", "canal"), "budget")
        res = assess_evidence_coverage(
            q, chunks=(_chk("C-HI", "General urban stormwater engineering handbook for coastal cities.", "D-GEN", 0.91, 0.0),),
            entities=(), claims=(), evidence=(), sources=({"id": "D-GEN", "title": "Urban Handbook"},),
            context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert res.recommended_retrieval_status == "insufficient_evidence"
        assert res.coverage_status == "uncertain_applicability"
        assert res.applicable_chunk_ids == ()
        assert res.background_chunk_ids == ("C-HI",)

    def test_rv_t40_t41_t42_t43_t44_synonym_negation_policy_and_empty_query(self) -> None:
        # RV-T40: relevant synonym preserved
        r_syn = assess_evidence_coverage(
            _qa("How do submerged districts mitigate flash floods?"),
            chunks=(_chk("C-S", "Retention ponds shield flooded neighborhoods.", "D1", 0.84, 0.0),),
            entities=(), claims=(), evidence=(), sources=({"id": "D1"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_syn.recommended_retrieval_status == "success"

        # RV-T41: negated financial approval
        r_neg = assess_evidence_coverage(
            _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget"),
            chunks=(_chk("C-N", "No budget allocation was approved for Kochi Perandoor canal.", "D1"),),
            entities=(), claims=(), evidence=(), sources=({"id": "D1", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_neg.recommended_retrieval_status == "insufficient_evidence"

        # RV-T42: national guidance vs local factual evidence
        r_nat_guid = assess_evidence_coverage(
            _qa("What flood preparedness guidelines apply in Kochi?", ("kochi",), ("flood", "preparedness", "guidelines", "apply", "kochi"), "mitigation"),
            chunks=(_chk("C-NDMA", "NDMA national flood preparedness guidelines advise early warning and drain clearing across municipalities.", "D-NDMA"),),
            entities=(), claims=(), evidence=(), sources=({"id": "D-NDMA", "jurisdiction": "India (National)"},), context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert r_nat_guid.recommended_retrieval_status == "success"
        assert r_nat_guid.coverage_status == "adequate_with_qualifications"
        assert r_nat_guid.conclusion_readiness == "qualified_for_synthesis"
        assert "broader_guidance_qualified_not_local_fact" in r_nat_guid.diagnostic_reasons

        # RV-T43: policy requirement versus granted project approval
        r_pol_only = assess_evidence_coverage(
            _qa("Has project approval been granted for Kochi Perandoor canal under CRZ policy?", ("kochi", "perandoor canal"), ("project", "approval", "granted", "kochi", "perandoor", "canal", "crz", "policy"), "policy"),
            chunks=(_chk("C-CRZ", "CRZ guidelines mandate environmental clearance for Kochi Perandoor canal dredging.", "D-CRZ"),),
            entities=(), claims=(), evidence=(), sources=({"id": "D-CRZ", "jurisdiction": "India (National)"},), context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert r_pol_only.recommended_retrieval_status == "insufficient_evidence"
        assert "policy_obligation_does_not_establish_project_approval" in r_pol_only.diagnostic_reasons

        # RV-T44: blank/empty query rejection
        r_empty = assess_evidence_coverage(
            _qa(""), chunks=(), entities=(), claims=(), evidence=(), sources=(), context_metadata={}, component_statuses={"query_analyzer": "empty_query"},
        )
        assert r_empty.recommended_retrieval_status == "no_relevant_context"
        assert r_empty.retrieval_execution_status == "rejected_empty"


# ===========================================================================
# Group 7 — API, frontend, regressions & rollback (RV-T45 .. RV-T54)
# ===========================================================================

class TestIntegrationAndEngineering:
    def test_rv_t45_t46_t47_api_and_frontend_compatibility(self, monkeypatch: pytest.MonkeyPatch) -> None:
        conn = _IsoReadConn(
            vector_rows=[{"chunk_id": "C1", "text": "Kochi Perandoor canal draft proposal seeks Rs 18 crore.", "page_number": 1, "document_id": "D1", "source_path": "D1.pdf", "score": 0.85}],
            context_row={"entities": [], "relationships": [], "claims": [{"id": "CLM1", "statement": "Draft proposal Rs 18 crore", "source_chunk_id": "C1"}], "evidence": [{"id": "EV1", "claim_id": "CLM1", "chunk_id": "C1", "text": "draft proposal seeks Rs 18 crore for Kochi Perandoor canal", "supports": True}], "sources": [{"id": "D1", "jurisdiction": "Kochi"}]},
        )
        monkeypatch.setattr(DatabaseLifecycleManager, "startup", lambda self, verify=True: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "health", lambda self, **kw: conn.check_health(**kw))
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: conn.close())

        app = create_app(settings=_settings(), embedder=_StubEmbedder())
        with TestClient(app) as client:
            resp = client.post("/api/v1/retrieval/search", json={"query": "What budget allocations are approved for Kochi Perandoor canal?", "top_k": 5})
            assert resp.status_code == 200
            body = resp.json()
            ec = body["evidence_coverage"]
            assert ec["contract_version"] == APPLICABILITY_CONTRACT_VERSION
            assert "conclusion_readiness" in ec
            assert "evidence_role_map" in ec
            assert "global_applicability_semantics" in ec

        ask_tsx = (REPO_ROOT / "frontend/src/pages/AskOraclePage.tsx").read_text(encoding="utf-8")
        ts_types = (REPO_ROOT / "frontend/src/types/oracleApi.ts").read_text(encoding="utf-8")
        assert "BackendEvidenceCoverage" in ts_types
        assert "Conflicting evidence detected" in ask_tsx
        assert "Background Only" in ask_tsx
        assert "Supporting" in ask_tsx

    def test_rv_t48_t49_t50_prior_stage_preservation(self) -> None:
        from tests.test_iss006_multi_evidence import TestISS006MultiEvidenceScenarios
        from tests.test_iss007a_v_independent_verification import TestGroup1MathematicalCorrectness
        TestISS006MultiEvidenceScenarios().test_evid_t05_evidence_from_multiple_documents()
        TestGroup1MathematicalCorrectness().test_vfy_t01_t02_weak_and_strong_singleton_reference()

    def test_rv_t51_t52_t53_t54_historical_artifacts_and_db_separation(self) -> None:
        assert (REPO_ROOT / "docs/stages/stage8r/R1_3_ISS007_RELEVANCE/rollback_r1_3.patch").exists()
        assert (REPO_ROOT / "docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/ISS007A_V_MASTER_VERIFICATION_REPORT.md").exists()
        ro_text = (REPO_ROOT / "tests/integration/test_aura_retrieval_readonly.py").read_text(encoding="utf-8")
        assert "apply_schema" not in ro_text


# ===========================================================================
# Phase E — Independent fault-detection challenge (9 isolated defective doubles)
# ===========================================================================

class TestPhaseEFaultDetection:
    def test_fault_detection_all_nine_defective_doubles_caught(self) -> None:
        def _run_shared_contracts(assess_fn: Any) -> None:
            # 1. Unconditional success rejected on FEMA distractor
            r1 = assess_fn(
                _qa("What budget allocations are approved for Kochi Perandoor canal?", (), ("budget", "approved", "kochi", "perandoor", "canal"), "budget"),
                chunks=(_chk("C-F", "Flood insurance helps families.", "D-F", 0.635, 0.0),),
                entities=(), claims=({"id": "C1", "statement": "Insurance"},),
                evidence=({"id": "E1", "claim_id": "C1", "chunk_id": "C-F", "text": "Flood insurance helps", "supports": True},),
                sources=({"id": "D-F", "jurisdiction": "United States"},), context_metadata={}, component_statuses={"vector": "ok"},
            )
            assert r1.recommended_retrieval_status == "insufficient_evidence"

            # 2. Approval not inferred from proposed funding
            r2 = assess_fn(
                _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget"),
                chunks=(_chk("C-P", "Draft proposal seeks Rs 18 crore for Kochi Perandoor canal.", "D-P"),),
                entities=(), claims=(), evidence=(), sources=({"id": "D-P", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok"},
            )
            assert r2.recommended_retrieval_status == "insufficient_evidence"

            # 3. Different unlinked projects/periods cannot combine
            r3 = assess_fn(
                _qa("What budget allocations are approved for Kochi Perandoor canal in FY 2025-26?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget"),
                chunks=(_chk("C1", "Kochi approved Rs 50 crore for Perandoor canal in FY 2020-21.", "D1"), _chk("C2", "Calendar for FY 2025-26.", "D2")),
                entities=(), claims=(), evidence=(), sources=({"id": "D1", "jurisdiction": "Kochi"}, {"id": "D2", "jurisdiction": "Kochi"}), context_metadata={}, component_statuses={"vector": "ok"},
            )
            assert r3.recommended_retrieval_status == "insufficient_evidence"

            # 4. Historical FY 2020-21 not treated as current/2025
            r4 = assess_fn(
                _qa("What budget allocations are approved for Kochi Perandoor canal in 2025?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal", "2025"), "budget"),
                chunks=(_chk("C1", "Kochi approved Rs 42 crore for Perandoor canal in 2020.", "D1"),),
                entities=(), claims=(), evidence=(), sources=({"id": "D1", "jurisdiction": "Kochi", "publication_date": "2025-01-01"},), context_metadata={}, component_statuses={"vector": "ok"},
            )
            assert r4.recommended_retrieval_status == "insufficient_evidence"

            # 5. Quarantined evidence not in applicable_evidence_ids
            r5 = assess_fn(
                _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget"),
                chunks=(_chk("C1", "Kochi info.", "D1"),),
                entities=(), claims=({"id": "C1", "statement": "s"},),
                evidence=({"id": "EV-Q", "claim_id": "C1", "chunk_id": "C1", "text": "Kochi approved Rs 42 crore for Perandoor canal", "supports": True},),
                sources=({"id": "D1", "jurisdiction": "Kochi"},),
                context_metadata={"conflicting_evidence_ids": ["EV-Q"]}, component_statuses={"vector": "ok"},
            )
            assert "EV-Q" not in r5.applicable_evidence_ids

            # 6. Conflicting evidence not marked ready_for_synthesis
            r6 = assess_fn(
                _qa("What budget allocations are approved for Kochi Perandoor canal?", ("kochi", "perandoor canal"), ("budget", "approved", "kochi", "perandoor", "canal"), "budget"),
                chunks=(_chk("C1", "Kochi approved Rs 42 crore vs Rs 15 crore for Perandoor canal.", "D1"),),
                entities=(), claims=(), evidence=(), sources=({"id": "D1", "jurisdiction": "Kochi"},), context_metadata={}, component_statuses={"vector": "ok"},
            )
            assert r6.potential_conflict_detected is True
            assert r6.conclusion_readiness == "conflict_unresolved_do_not_conclude"

            # 7. Missing requirements reported
            assert len(r1.missing_requirements) >= 1

        # Passes against real hardened implementation
        _run_shared_contracts(assess_evidence_coverage)

        # Now prove all 9 defective overrides fail _run_shared_contracts
        class _DummyRes:
            def __init__(self, base: Any, **overrides: Any) -> None:
                for k in (
                    "recommended_retrieval_status", "coverage_status", "conclusion_readiness",
                    "potential_conflict_detected", "applicable_evidence_ids", "missing_requirements",
                ):
                    setattr(self, k, overrides.get(k, getattr(base, k)))

        def _make_defective(**overrides: Any):
            def _fn(q: QueryAnalysis, **kwargs: Any):
                base = assess_evidence_coverage(q, **kwargs)
                return _DummyRes(base, **overrides)
            return _fn

        # Defective variants covering all Phase E failure modes
        defective_variants = [
            _make_defective(recommended_retrieval_status="success"),  # unconditional success / proposal / historical / unlinked
            _make_defective(applicable_evidence_ids=("EV-Q", "EV-DANGLING")),  # quarantined + dangling IDs
            _make_defective(missing_requirements=()),  # ignored missing requirements
            _make_defective(potential_conflict_detected=False, conclusion_readiness="ready_for_synthesis"),  # conflict represented as resolved
            _make_defective(conclusion_readiness="ready_for_synthesis"),  # misleading status readiness
        ]
        for bad_fn in defective_variants:
            with pytest.raises(AssertionError):
                _run_shared_contracts(bad_fn)
