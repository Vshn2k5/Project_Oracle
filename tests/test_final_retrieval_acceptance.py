"""
Final Combined Retrieval Acceptance Suite (R1.2-V + R1.3-V Integration Closure).

Verifies:
- CAV-F01: Strict joint consistency & financial-period binding across same/cross-doc chunks
- CAV-F02: Complete outcome-status vocabulary across execution, coverage, retrieval & readiness
- CAV-F03: Real serialized evidence_role_map schema (covered/partial/mismatched dimensions)
- Section 8: Cross-stage provenance quarantine, span integrity, text-only & API end-to-end checks
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any

from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable
import pytest

from src.api.main import create_app
from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import DatabaseHealthStatus, DatabaseLifecycleManager
from src.models.retrieval import QueryAnalysis, RetrievedChunk
from src.retrieval.applicability import assess_evidence_coverage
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
    database = "cav_db"

    def __init__(
        self,
        *,
        vector_rows: list[dict[str, Any]] | None = None,
        keyword_rows: list[dict[str, Any]] | None = None,
        graph_rows: list[dict[str, Any]] | None = None,
        context_row: dict[str, Any] | None = None,
        fail_vector: bool = False,
        fail_all: bool = False,
    ) -> None:
        self.vector_rows = vector_rows or []
        self.keyword_rows = keyword_rows or []
        self.graph_rows = graph_rows or []
        self.context_row = context_row
        self.fail_vector = fail_vector
        self.fail_all = fail_all

    def verify_connectivity(self) -> None:
        if self.fail_all:
            raise ServiceUnavailable("Simulated outage")

    def check_health(self, *, database=None, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            not self.fail_all, not self.fail_all, "cav_db", "bolt", 1.0, True, "ONLINE", True, "ok"
        )

    def close(self) -> None:
        pass

    @contextmanager
    def read_session(self, *, database: str | None = None):
        conn = self

        class _Tx:
            def run(self, cypher: str, **params: Any):
                if conn.fail_all:
                    raise ServiceUnavailable("Simulated DB outage")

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
                    if conn.fail_vector:
                        raise ServiceUnavailable("Vector channel unavailable")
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


def _settings() -> Settings:
    return Settings(
        neo4j_uri="bolt://127.0.0.1:7687",
        neo4j_username="neo4j",
        neo4j_password="synthetic-cav-password",
        neo4j_database="cav_db",
        vector_weight=0.5,
        keyword_weight=0.2,
        graph_weight=0.3,
        vector_score_threshold=0.62,
        keyword_score_threshold=0.60,
    )


def _qa(
    q: str,
    ents: tuple[str, ...] = (),
    resolved: tuple[dict[str, Any], ...] | None = None,
    intent: str = "budget",
) -> QueryAnalysis:
    res = (
        resolved
        if resolved is not None
        else tuple(
            {
                "entity_id": f"E-{i}",
                "label": "Zone" if e.lower() in ("kochi", "chennai") else "Infrastructure",
                "name": e,
                "matched_phrase": e,
            }
            for i, e in enumerate(ents)
        )
    )
    return QueryAnalysis(
        original_query=q,
        normalized_query=q.lower(),
        query_type="natural_language",
        entities=ents,
        keywords=tuple(w for w in q.lower().split() if len(w) > 2),
        retrieval_intent=intent,
        resolved_entities=res,
    )


def _chk(cid: str, txt: str, doc: str = "DOC-1", ent_ids: tuple[str, ...] = (), page: int = 1) -> RetrievedChunk:
    return RetrievedChunk(
        cid, txt, page, doc, f"{doc}.pdf", 0.85, 1.5, 0.0, 0.85, 0.6, 0.0, 0.55,
        ("keyword", "vector"), entity_ids=ent_ids,
    )


class TestCavF01JointConsistencyAndTemporalBinding:
    """CAV-F01 Cases 1-6."""

    def test_case1_same_document_different_project_allocations_not_linked(self) -> None:
        q = _qa(
            "What budget allocations were approved for Kochi Perandoor canal in FY 2025-26?",
            ("kochi", "perandoor canal"),
        )
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C1", "Kochi Perandoor canal requires desilting.", "DOC-SAME"),
                _chk("C2", "Kochi approved Rs 35 crore for Edappally canal in FY 2025-26.", "DOC-SAME"),
            ),
            entities=(), claims=(), evidence=(),
            sources=({"id": "DOC-SAME", "jurisdiction": "Kochi"},),
            context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert res.recommended_retrieval_status == "insufficient_evidence"
        assert res.conclusion_readiness == "insufficient_do_not_conclude"
        assert "financial_scope:approved_allocation" in res.missing_requirements

    def test_case2_generic_municipality_or_risk_entity_overlap_rejected(self) -> None:
        q = _qa(
            "What budget allocations were approved for Kochi Perandoor canal in FY 2025-26?",
            ("kochi", "perandoor canal"),
        )
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C1", "Kochi Perandoor canal flood drainage survey.", "DOC-1", ent_ids=("ENT-FLOOD", "ENT-KOCHI")),
                _chk("C2", "Kochi municipal flood fund approved Rs 20 crore for Edappally canal in FY 2025-26.", "DOC-2", ent_ids=("ENT-FLOOD", "ENT-KOCHI")),
            ),
            entities=(
                {"id": "ENT-FLOOD", "label": "Risk", "name": "urban flood"},
                {"id": "ENT-KOCHI", "label": "Zone", "name": "Kochi"},
            ),
            claims=(), evidence=(),
            sources=({"id": "DOC-1", "jurisdiction": "Kochi"}, {"id": "DOC-2", "jurisdiction": "Kochi"}),
            context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert res.recommended_retrieval_status == "insufficient_evidence"
        assert res.conclusion_readiness == "insufficient_do_not_conclude"

    def test_case3_historical_approval_linked_to_unrelated_fy25_statement_rejected(self) -> None:
        q = _qa(
            "What budget allocations were approved for Kochi Perandoor canal in FY 2025-26?",
            ("kochi", "perandoor canal"),
        )
        # Same document AND shared project entity ID without revision cannot combine FY 2020-21 approval with FY 2025-26 audit calendar
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C1", "Kochi approved Rs 12 crore for Perandoor canal in FY 2020-21.", "DOC-SAME", ent_ids=("ENT-PERANDOOR",)),
                _chk("C2", "Kochi Perandoor canal municipal inspection calendar covers FY 2025-26.", "DOC-SAME", ent_ids=("ENT-PERANDOOR",)),
            ),
            entities=({"id": "ENT-PERANDOOR", "label": "Infrastructure", "name": "Perandoor canal"},),
            claims=(), evidence=(),
            sources=({"id": "DOC-SAME", "jurisdiction": "Kochi"},),
            context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert res.recommended_retrieval_status == "insufficient_evidence"
        assert res.conclusion_readiness == "insufficient_do_not_conclude"

    def test_case4_multi_project_multi_period_in_single_passage_rejected(self) -> None:
        q = _qa(
            "What budget allocations were approved for Kochi Perandoor canal in FY 2025-26?",
            ("kochi", "perandoor canal"),
        )
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk(
                    "C1",
                    "In FY 2020-21 Kochi approved Rs 12 crore for Perandoor canal. "
                    "In FY 2025-26 Kochi approved Rs 20 crore for Edappally canal.",
                    "DOC-1",
                ),
            ),
            entities=(), claims=(), evidence=(),
            sources=({"id": "DOC-1", "jurisdiction": "Kochi"},),
            context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert res.recommended_retrieval_status == "insufficient_evidence"
        assert res.conclusion_readiness == "insufficient_do_not_conclude"
        assert res.coverage_status != "adequate"

    def test_case5_legitimately_linked_cross_document_project_preserved(self) -> None:
        q = _qa(
            "What budget allocations are approved for PRJ-KOC-01 Kochi Perandoor canal in FY 2025-26?",
            ("kochi", "perandoor canal"),
        )
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C-1", "Kochi approved Rs 42 crore allocation for PRJ-KOC-01 Perandoor canal.", "DOC-1", ent_ids=("ENT-P",)),
                _chk("C-2", "Project PRJ-KOC-01 disbursement schedule applies to FY 2025-26.", "DOC-2", ent_ids=("ENT-P",)),
            ),
            entities=({"id": "ENT-P", "label": "Project", "name": "PRJ-KOC-01"},),
            claims=(), evidence=(),
            sources=({"id": "DOC-1", "jurisdiction": "Kochi"}, {"id": "DOC-2", "jurisdiction": "Kochi"}),
            context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert res.coverage_status == "adequate"
        assert res.recommended_retrieval_status == "success"
        assert res.conclusion_readiness == "ready_for_synthesis"

    def test_case6_revised_superseded_approved_vs_draft_revision(self) -> None:
        q = _qa(
            "What budget allocations were approved for Kochi Perandoor canal in FY 2025-26?",
            ("kochi", "perandoor canal"),
        )
        res_approved = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C-1", "Original FY 2020-21 allocation of Rs 12 crore for PRJ-KOC-01 Kochi Perandoor canal.", "DOC-1", ent_ids=("ENT-P",)),
                _chk("C-2", "Municipal order revised PRJ-KOC-01 Perandoor canal allocation, approving Rs 42 crore effective FY 2025-26.", "DOC-2", ent_ids=("ENT-P",)),
            ),
            entities=(), claims=(), evidence=(),
            sources=({"id": "DOC-1", "jurisdiction": "Kochi"}, {"id": "DOC-2", "jurisdiction": "Kochi"}),
            context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert res_approved.coverage_status == "adequate"
        assert res_approved.conclusion_readiness == "ready_for_synthesis"
        assert res_approved.potential_conflict_detected is False

        # Proposed revision must still be treated as partial / not approved
        res_draft = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C-2D", "Draft proposal recommends revising PRJ-KOC-01 Perandoor canal allocation to Rs 42 crore for FY 2025-26.", "DOC-2"),
            ),
            entities=(), claims=(), evidence=(),
            sources=({"id": "DOC-2", "jurisdiction": "Kochi"},),
            context_metadata={}, component_statuses={"vector": "ok"},
        )
        assert res_draft.recommended_retrieval_status == "insufficient_evidence"
        assert res_draft.conclusion_readiness == "insufficient_do_not_conclude"


class TestCavF02AndF03StatusAndRoleContracts:
    """CAV-F02 complete status vocabulary & CAV-F03 real evidence_role_map schema."""

    def test_cav_f02_all_execution_coverage_retrieval_readiness_branches(self) -> None:
        # 1. Empty query
        r_empty = assess_evidence_coverage(_qa(""), chunks=(), entities=(), claims=(), evidence=(), sources=(), context_metadata={}, component_statuses={"query_analyzer": "empty_query"})
        assert r_empty.coverage_status == "empty_query"
        assert r_empty.retrieval_execution_status == "rejected_empty"
        assert r_empty.recommended_retrieval_status == "no_relevant_context"
        assert r_empty.conclusion_readiness == "insufficient_do_not_conclude"

        # 2. All DB failed
        r_db = assess_evidence_coverage(
            _qa("flood risk"), chunks=(), entities=(), claims=(), evidence=(), sources=(), context_metadata={},
            component_statuses={"vector": "database_unavailable", "keyword": "database_unavailable"},
            had_retriever_errors=True, all_db_failed=True,
        )
        assert r_db.coverage_status == "unavailable_database"
        assert r_db.retrieval_execution_status == "failed"
        assert r_db.recommended_retrieval_status == "database_unavailable"
        assert r_db.conclusion_readiness == "service_degraded_do_not_conclude"

        # 3. Degraded partial channel failure with zero chunks
        r_deg = assess_evidence_coverage(
            _qa("flood risk"), chunks=(), entities=(), claims=(), evidence=(), sources=(), context_metadata={},
            component_statuses={"vector": "unavailable", "keyword": "ok"},
            had_retriever_errors=True, all_db_failed=False,
        )
        assert r_deg.coverage_status == "degraded_no_candidates"
        assert r_deg.retrieval_execution_status == "degraded"
        assert r_deg.recommended_retrieval_status == "retrieval_component_unavailable"
        assert r_deg.conclusion_readiness == "service_degraded_do_not_conclude"

        # 4. Clean empty candidates
        r_none = assess_evidence_coverage(
            _qa("flood risk"), chunks=(), entities=(), claims=(), evidence=(), sources=(), context_metadata={},
            component_statuses={"vector": "ok", "keyword": "ok"},
        )
        assert r_none.coverage_status == "no_relevant_candidates"
        assert r_none.retrieval_execution_status == "completed"
        assert r_none.recommended_retrieval_status == "no_relevant_context"

    def test_cav_f03_evidence_role_map_real_schema_keys(self) -> None:
        q = _qa("What budget allocations were approved for Kochi Perandoor canal in FY 2025-26?", ("kochi", "perandoor canal"))
        res = assess_evidence_coverage(
            q,
            chunks=(
                _chk("C-HIST", "Kochi approved Rs 12 crore for Perandoor canal in FY 2020-21.", "D-1"),
                RetrievedChunk("C-UNREL", "Tourism museum brochure without municipal storm or fiscal facts.", 1, "D-2", "D-2.pdf", 0.63, 0.0, 0.0, 0.63, 0.0, 0.0, 0.315, ("vector",)),
            ),
            entities=(),
            claims=({"id": "CLM-H", "statement": "FY 2020-21 budget"}, {"id": "CLM-U", "statement": "Museum note"}),
            evidence=(
                {"id": "EV-HIST", "claim_id": "CLM-H", "chunk_id": "C-HIST", "text": "Kochi approved Rs 12 crore for Perandoor canal in FY 2020-21.", "supports": True},
                {"id": "EV-UNREL", "claim_id": "CLM-U", "chunk_id": "C-UNREL", "text": "Tourism museum brochure without municipal storm or fiscal facts.", "supports": True},
            ),
            sources=({"id": "D-1", "jurisdiction": "Kochi"}, {"id": "D-2", "jurisdiction": "Madurai"}),
            context_metadata={},
            component_statuses={"vector": "ok"},
        )
        d = res.to_dict()
        role_map = d["evidence_role_map"]
        assert "EV-HIST" in role_map and "EV-UNREL" in role_map
        assert role_map["EV-HIST"]["role"] == "supporting"
        assert role_map["EV-UNREL"]["role"] == "background_only"
        for entry in role_map.values():
            assert set(entry.keys()) == {
                "record_type",
                "role",
                "covered_dimensions",
                "partial_dimensions",
                "mismatched_or_unestablished_dimensions",
            }
            assert entry["role"] in {"supporting", "background_only"}
            # Ensure documented-drift keys do NOT appear
            assert "supports_dimensions" not in entry
            assert "background_dimensions" not in entry


class TestSection8CrossStageIntegration:
    """End-to-end R1.2-V provenance + R1.3-V applicability + API TestClient."""

    def test_section8_quarantined_and_malformed_candidates_never_leak_and_clean_text_preserved(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Directly calling assess_evidence_coverage with quarantined_chunk_ids blocks secondary leakage too
        q_direct = _qa("What budget was approved for Kochi Perandoor canal in FY 2025-26?", ("kochi", "perandoor canal"))
        cov_direct = assess_evidence_coverage(
            q_direct,
            chunks=(_chk("C-QUAR", "Kochi approved Rs 42 crore for Perandoor canal in FY 2025-26.", "D-Q"),),
            entities=(),
            claims=({"id": "CLM-Q", "statement": "Budget"},),
            evidence=({"id": "EV-Q", "claim_id": "CLM-Q", "chunk_id": "C-QUAR", "text": "Kochi approved Rs 42 crore for Perandoor canal in FY 2025-26.", "supports": True},),
            sources=({"id": "D-Q", "jurisdiction": "Kochi"},),
            context_metadata={"quarantined_chunk_ids": ["C-QUAR"]},
            component_statuses={"vector": "ok"},
        )
        assert cov_direct.applicable_chunk_ids == ()
        assert cov_direct.applicable_evidence_ids == ()
        assert cov_direct.conclusion_readiness == "insufficient_do_not_conclude"
        assert "evidence_identity_conflict_quarantined" in cov_direct.diagnostic_reasons

        # Full FastAPI + RetrievalPipeline + Fusion + ContextBuilder + Applicability check
        exact_text = "  Kochi municipal drainage preparedness guidance reduces urban flood impact."
        conn = _IsoReadConn(
            vector_rows=[
                {"chunk_id": "C-TEXT", "text": exact_text, "page_number": 3, "document_id": "D-OK", "source_path": "ok.pdf", "source_title": " Flood Manual ", "score": 0.84},
                {"chunk_id": "C-FRAC", "text": "Kochi approved Rs 42 crore for Perandoor canal in FY 2025-26.", "page_number": 1.9, "document_id": "D-BAD", "source_path": "bad.pdf", "score": 0.92},
                {"chunk_id": "C-INF", "text": "Kochi approved Rs 42 crore for Perandoor canal in FY 2025-26.", "page_number": float("inf"), "document_id": "D-BAD2", "source_path": "bad2.pdf", "score": 0.91},
                {"chunk_id": "C-WS", "text": "Kochi approved Rs 42 crore.", "page_number": 2, "document_id": "D-WS", "source_path": "ws.pdf", "score": 0.89},
            ],
            keyword_rows=[
                {"chunk_id": "C-WS", "text": " Kochi approved Rs 42 crore.", "page_number": 2, "document_id": "D-WS", "source_path": "ws.pdf", "score": 2.1},
            ],
            context_row={
                "entities": [{"id": "ENT-1", "name": "urban flood", "source_chunk_id": "C-TEXT"}],
                "relationships": [],
                "claims": [{"id": "CLM-BAD", "statement": "Bad claim", "source_chunk_id": "C-FRAC"}],
                "evidence": [{"id": "EV-BAD", "claim_id": "CLM-BAD", "chunk_id": "C-FRAC", "text": "Kochi approved Rs 42 crore", "supports": True}],
                "sources": [{"id": "D-OK", "title": "Flood Manual", "jurisdiction": "Kochi"}],
            },
        )
        monkeypatch.setattr(DatabaseLifecycleManager, "startup", lambda self, verify=True: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "health", lambda self, **kw: conn.check_health(**kw))
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: conn.close())

        app = create_app(settings=_settings(), embedder=_StubEmbedder())
        with TestClient(app) as client:
            resp = client.post("/api/v1/retrieval/search", json={"query": "urban flood preparedness in Kochi", "top_k": 5})
            assert resp.status_code == 200
            body = resp.json()
            assert [c["chunk_id"] for c in body["chunks"]] == ["C-TEXT"]
            assert body["chunks"][0]["text"] == exact_text
            assert _resolve_quote_span(body["chunks"][0]["text"], "Kochi municipal drainage") == [2, 26]
            assert body["chunks"][0]["source_title"] == "Flood Manual"
            assert body["evidence"] == []
            assert body["claims"] == []
            sm = body["scoring_metadata"]
            assert sm["scoring_contract_version"] == SCORING_CONTRACT_VERSION
            assert sm["conflicting_chunk_ids"] == ["C-FRAC", "C-INF", "C-WS"]
            assert body["context_metadata"]["quarantined_chunk_ids"] == ["C-FRAC", "C-INF", "C-WS"]
            ec = body["evidence_coverage"]
            assert ec["applicable_chunk_ids"] == ["C-TEXT"]
            assert ec["evidence_basis"] == "chunk_text_only"
            assert "EV-BAD" not in ec["applicable_evidence_ids"]
            assert "C-FRAC" not in ec["applicable_chunk_ids"]
