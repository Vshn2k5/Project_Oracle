"""
Focused Verification Suite for R2.2 Targeted Relationship Closure:
R22-R01 through R22-R06 + Section 9 compatibility checks.
"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import re
from typing import Any

from fastapi.testclient import TestClient
import pytest

from src.api.main import create_app
from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel
from src.extraction.cache import (
    EXTRACTION_ONTOLOGY_VERSION,
    EXTRACTION_PIPELINE_VERSION,
    EXTRACTION_PROMPT_VERSION,
    EXTRACTION_RELATIONSHIP_CONTRACT_VERSION,
)
from src.extraction.fixture_provider import FixtureReplayEntry
from src.extraction.ontology import (
    ALL_RELATIONSHIP_TYPES,
    RELATIONSHIP_DEFINITIONS,
    RELATIONSHIP_TYPES,
)
from src.extraction.pipeline import ExtractionPipeline
from src.extraction.schemas import (
    DocumentExtractionSchema,
    ExtractedClaimSchema,
    ExtractedEntitySchema,
    ExtractedRelationshipSchema,
)
from src.ingestion.controlled import ControlledIngestionService
from src.ingestion.orchestrator import IngestionOrchestrator
from src.knowledge_graph.connection import DatabaseHealthStatus, DatabaseLifecycleManager
from src.knowledge_graph.repository import KnowledgeGraphRepository, LINK_CLAIM_ENTITY, LINK_CLAIM_EVIDENCE
from src.models.document import CleanedDocument, DocumentChunk, EmbeddedChunk
from src.models.knowledge_graph import Claim, Entity, Evidence
from src.models.retrieval import QueryAnalysis, RetrievedChunk
from src.retrieval.applicability import assess_evidence_coverage
from src.retrieval.context_builder import ContextBuilder, _normalize_stance
from src.retrieval.pipeline import RetrievalPipeline
from src.retrieval.query_analyzer import QueryAnalyzer


class _RecordingConn:
    """In-memory Neo4jConnection recording Cypher & parameters cleanly."""

    def __init__(self, *, context_rows: dict[str, Any] | None = None, vector_rows: list[dict[str, Any]] | None = None) -> None:
        self.write_calls: list[dict[str, Any]] = []
        self.read_calls: list[dict[str, Any]] = []
        self.context_rows = context_rows
        self.vector_rows = vector_rows or []
        self.closed = False

    @property
    def is_closed(self) -> bool:
        return self.closed

    @property
    def database(self) -> str:
        return "synthetic_tc_db"

    def close(self) -> None:
        self.closed = True

    def check_health(self, *, database=None, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            connected=True,
            ready=True,
            database="synthetic_tc_db",
            uri_scheme="bolt",
            latency_ms=1.0,
            server_agent="SyntheticMock/1.0",
            vector_index_present=True,
            vector_index_state="ONLINE",
            fulltext_index_present=True,
            message="ok",
        )

    @contextmanager
    def session(self):
        conn = self

        class _Tx:
            def run(self, cypher: str, params: dict[str, Any] | None = None, **kwargs: Any):
                payload = dict(params or kwargs)
                conn.write_calls.append({"cypher": cypher, "params": payload})
                m = re.search(r"MERGE\s+\([^)]+\)-\[(?:relationship|r):([A-Z_]+)\]->", cypher)
                rel = m.group(1) if m else "FUNDS"

                class _Res:
                    def single(self):
                        return {"relationship_type": rel, "node_id": payload.get("id", "CHK-1")}

                    def __iter__(self):
                        items = payload.get("items")
                        if isinstance(items, list):
                            return iter([{"relationship_type": rel}] * len(items))
                        return iter([{"relationship_type": rel}])

                return _Res()

        class _Sess:
            def execute_write(self, fn, cypher: str, parameters: dict[str, Any]):
                return fn(_Tx(), cypher, parameters)

        yield _Sess()

    @contextmanager
    def read_session(self, *, database: str | None = None):
        conn = self

        class _Tx:
            def run(self, cypher: str, **params: Any):
                conn.read_calls.append({"cypher": cypher, "params": params})

                class _Res:
                    def __init__(self, rows: list[dict[str, Any]]) -> None:
                        self._rows = rows

                    def data(self) -> list[dict[str, Any]]:
                        return self._rows

                    def single(self) -> dict[str, Any] | None:
                        return self._rows[0] if self._rows else None

                    def __iter__(self):
                        return iter(self._rows)

                if "db.index.vector.queryNodes" in cypher:
                    return _Res(conn.vector_rows)
                if "db.index.fulltext.queryNodes" in cypher:
                    return _Res([])
                if "MATCH (c:Chunk)-[:MENTIONS]->(e)" in cypher:
                    return _Res([])
                if "MATCH (c:Chunk {id: chunk_id})" in cypher and conn.context_rows is not None:
                    return _Res([conn.context_rows])
                if "RETURN DISTINCT e.id AS id, labels(e) AS labels" in cypher:
                    return _Res([{"id": "ENT-1", "labels": ["Project"], "name": "Canal A", "mention_count": 3}])
                return _Res([])

        class _Sess:
            def execute_read(self, fn, *args: Any, **kwargs: Any):
                return fn(_Tx(), *args, **kwargs)

        yield _Sess()


class _DummyEmbedder(EmbeddingModel):
    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]

    def embed_chunks(self, chunks):
        return [EmbeddedChunk(chunk=c, embedding=(0.05,) * 384) for c in chunks]


class _StubLLM:
    def __init__(self, payload: DocumentExtractionSchema) -> None:
        self.payload = payload
        self.model_name = "stub-tc-llm"

    def extract_structured_data(self, text: str, schema: type[DocumentExtractionSchema], **kwargs: Any):
        return self.payload


def _chunk(cid: str, text: str, page: int = 1, doc_id: str = "DOC-1") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        text=text,
        page_number=page,
        document_id=doc_id,
        source_path="real/kochi_report.pdf",
        vector_score_raw=0.9,
        keyword_score_raw=0.0,
        graph_score_raw=0.0,
        vector_score_normalized=0.9,
        keyword_score_normalized=0.0,
        graph_score_normalized=0.0,
        final_score=0.9,
        retrieval_sources=("vector",),
        source_title="Kochi Flood Report",
    )


def _qa(query: str = "Was funding approved for Canal A?", entities: tuple[str, ...] = ("Canal A",)) -> QueryAnalysis:
    return QueryAnalysis(
        original_query=query,
        normalized_query=query.lower(),
        query_type="budget",
        entities=entities,
        keywords=("canal", "funding"),
        retrieval_intent="budget_funding",
    )


# ---------------------------------------------------------------------------
# R22-R01 — Missing Polarity Must Not Silently Imply Support
# ---------------------------------------------------------------------------


class TestR22R01MissingPolarityDoesNotImplySupport:
    def test_r22_r01_defaults_yield_missing_not_affirmative_support(self) -> None:
        ev_default = Evidence("EV-1", "CL-1", "CHK-1", "Verbatim excerpt.")
        assert ev_default.supports is None

        assert KnowledgeGraphRepository._normalize_supported_by_stance() == (None, "missing")
        assert KnowledgeGraphRepository._normalize_supported_by_stance(supports=None) == (None, "missing")
        assert KnowledgeGraphRepository._normalize_supported_by_stance(supports=None, polarity="uncertain") == (None, "uncertain")
        assert KnowledgeGraphRepository._normalize_supported_by_stance(supports=True) == (True, "supports")
        assert KnowledgeGraphRepository._normalize_supported_by_stance(supports=False) == (False, "contradicts")

        conn = _RecordingConn()
        repo = KnowledgeGraphRepository(conn)
        repo.link_claim_to_evidence(claim_id="CL-1", evidence_id="EV-1")
        p_direct = conn.write_calls[-1]["params"]
        assert p_direct["supports"] is None
        assert p_direct["polarity"] == "missing"

        repo.batch_link_relationships(
            "SUPPORTED_BY",
            [{"source_id": "CL-2", "target_id": "EV-2", "description": "Unstated link", "source_chunk_id": "CHK-1"}],
        )
        p_batch = conn.write_calls[-1]["params"]["items"][0]
        assert p_batch["supports"] is None
        assert p_batch["polarity"] == "missing"

    def test_r22_r01_orchestrator_forwards_missing_support_without_guessing_true(self) -> None:
        conn = _RecordingConn()
        orch = IngestionOrchestrator(
            repository=KnowledgeGraphRepository(conn),
            embedder=_DummyEmbedder(),
            llm_provider=_StubLLM(DocumentExtractionSchema(entities=[], relationships=[], claims=[])),  # type: ignore[arg-type]
        )
        chk = DocumentChunk("CHK-1", "DOC-1", "real/doc.pdf", 1, 0, "Passage.")
        orch._write_to_neo4j(
            document=CleanedDocument(source_path=Path("real/doc.pdf"), pages=()),
            embedded_chunks=[EmbeddedChunk(chunk=chk, embedding=(0.05,) * 384)],
            entities=[Entity("E1", "Project", "Canal A", "project", "d", "CHK-1")],
            relationships=[],
            claims=[
                Claim("CL1", "Statement 1", "E1", "CHK-1", 0.9),
                Claim("CL2", "Statement 2", "E1", "CHK-1", 0.9),
            ],
            evidence=[
                Evidence("EV1", "CL1", "CHK-1", "Passage.", None),
                Evidence("EV2", "CL2", "CHK-1", "Passage.", False),
            ],
        )
        supp_items = [c["params"]["items"] for c in conn.write_calls if "SUPPORTED_BY" in c["cypher"]][0]
        by_pair = {(i["source_id"], i["target_id"]): i for i in supp_items}
        assert by_pair[("CL1", "EV1")]["supports"] is None
        assert by_pair[("CL1", "EV1")]["polarity"] == "missing"
        assert by_pair[("CL2", "EV2")]["supports"] is False
        assert by_pair[("CL2", "EV2")]["polarity"] == "contradicts"


# ---------------------------------------------------------------------------
# R22-R02 — Canonical Polarity Normalization
# ---------------------------------------------------------------------------


class TestR22R02CanonicalPolarityNormalization:
    @pytest.mark.parametrize(
        ("supports", "polarity", "expected"),
        [
            (True, None, (True, "supports")),
            (False, None, (False, "contradicts")),
            (None, "supports", (True, "supports")),
            (None, "contradicts", (False, "contradicts")),
            (None, "uncertain", (None, "uncertain")),
            (None, "missing", (None, "missing")),
            (True, "supports", (True, "supports")),
            (False, "contradicts", (False, "contradicts")),
            (False, "supports", (None, "uncertain")),
            (True, "contradicts", (None, "uncertain")),
            (True, "invented", (None, "uncertain")),
            (False, "invented", (None, "uncertain")),
            (None, "invented", (None, "uncertain")),
            (True, "missing", (None, "uncertain")),
            (False, "uncertain", (None, "uncertain")),
            ("yes", None, (None, "uncertain")),
            (None, None, None),
            (None, "", None),
        ],
    )
    def test_r22_r02_normalize_stance_truth_table(self, supports: Any, polarity: Any, expected: Any) -> None:
        assert _normalize_stance(supports, polarity) == expected

    def test_r22_r02_malformed_edge_metadata_blocks_unsafe_legacy_fallback(self) -> None:
        chunk = _chunk("CHK-1", "Passage about Canal A funding.")
        row = {
            "entities": [{"id": "E1", "name": "Canal A", "labels": ["Project"], "description": ""}],
            "relationships": [],
            "claims": [
                {"id": "CL-1", "statement": "Canal A funded", "subject_entity_id": "E1", "source_chunk_id": "CHK-1"},
            ],
            "evidence": [
                {"id": "EV-1", "claim_id": "CL-1", "chunk_id": "CHK-1", "text": "Passage about Canal A funding.", "supports": True},
            ],
            "claim_evidence_links": [
                {"claim_id": "CL-1", "evidence_id": "EV-1", "supports": True, "polarity": "invented"},
            ],
            "sources": [],
        }
        out = ContextBuilder(_RecordingConn(context_rows=row)).build_context([chunk], query=_qa())  # type: ignore[arg-type]
        ev = out["evidence"][0]
        assert ev["supports"] is None
        assert ev["polarity"] == "uncertain"
        assert ev["claim_polarities"] == {"CL-1": "uncertain"}
        assert "EV-1" in out["context_metadata"]["shared_evidence_ambiguous_polarity_ids"]
        assert any("unsupported_polarity" in w and "EV-1" in w for w in out["warnings"])


# ---------------------------------------------------------------------------
# R22-R03 — Relationship Persistence Boundary Enforcement
# ---------------------------------------------------------------------------


class TestR22R03RelationshipPersistenceBoundary:
    def test_r22_r03_cypher_endpoint_label_predicates_for_all_13_relationships(self) -> None:
        assert "WHERE any(lbl IN labels(entity)" in LINK_CLAIM_ENTITY

        conn = _RecordingConn()
        repo = KnowledgeGraphRepository(conn)
        for rel_type in ALL_RELATIONSHIP_TYPES:
            item: dict[str, Any] = {
                "source_id": "SRC-1",
                "target_id": "TGT-1",
                "description": "Approved SRC-1 relates to TGT-1.",
                "source_chunk_id": "CHK-1",
            }
            if rel_type == "FUNDS":
                item["financial_period"] = "FY 2024-25"
            repo.batch_link_relationships(rel_type, [item])
            cypher = conn.write_calls[-1]["cypher"]
            for src_lbl, tgt_lbl in sorted(RELATIONSHIP_DEFINITIONS[rel_type].allowed_pairs):
                assert f"(source:{src_lbl} AND target:{tgt_lbl})" in cypher

    def test_r22_r03_rejects_bad_labels_reversed_direction_missing_quote_and_bad_ids(self) -> None:
        conn = _RecordingConn()
        repo = KnowledgeGraphRepository(conn)

        with pytest.raises(ValueError, match="REVERSED_RELATIONSHIP_DIRECTION"):
            repo.batch_link_relationships(
                "HAS_RISK",
                [{"source_id": "R1", "target_id": "Z1", "source_label": "Risk", "target_label": "Zone", "description": "quote", "source_chunk_id": "CHK-1"}],
            )
        with pytest.raises(ValueError, match="INCOMPATIBLE_RELATIONSHIP_TYPES"):
            repo.batch_link_relationships(
                "HAS_RISK",
                [{"source_id": "P1", "target_id": "R1", "source_label": "Project", "target_label": "Risk", "description": "quote", "source_chunk_id": "CHK-1"}],
            )
        with pytest.raises(ValueError, match="control characters"):
            repo.batch_link_relationships(
                "HAS_RISK",
                [{"source_id": "Z\x001", "target_id": "R1", "description": "quote", "source_chunk_id": "CHK-1"}],
            )
        with pytest.raises(ValueError, match="description"):
            repo.batch_link_relationships(
                "HAS_RISK",
                [{"source_id": "Z1", "target_id": "R1", "description": "   ", "source_chunk_id": "CHK-1"}],
            )
        with pytest.raises(ValueError, match="UNCONFIRMED_FUNDING_COMMITMENT"):
            repo.link_budget_to_project(
                budget_id="BUD-1",
                project_id="PRJ-1",
                description="Estimated cost INR 12 crore proposed for PRJ-1.",
            )
        with pytest.raises(ValueError, match="UNCONFIRMED_FUNDING_COMMITMENT"):
            repo.batch_link_relationships(
                "FUNDS",
                [{"source_id": "BUD-1", "target_id": "PRJ-1", "description": "Proposed INR 5 crore for PRJ-1", "source_chunk_id": "CHK-1"}],
            )
        assert conn.write_calls == []


# ---------------------------------------------------------------------------
# R22-R04 — Financial-Period & Order-Independent SUPPORTED_BY Updates
# ---------------------------------------------------------------------------


class TestR22R04FinancialPeriodAndOrderIndependence:
    def test_r22_r04_multi_period_funds_preserves_period_records_and_aggregation_flag(self) -> None:
        conn = _RecordingConn()
        repo = KnowledgeGraphRepository(conn)
        cnt = repo.batch_link_relationships(
            "FUNDS",
            [
                {
                    "source_id": "BUD-1",
                    "target_id": "PRJ-1",
                    "description": "Approved INR 5 crore in FY 2023-24",
                    "source_chunk_id": "CHK-1",
                    "financial_period": "FY 2023-24",
                },
                {
                    "source_id": "BUD-1",
                    "target_id": "PRJ-1",
                    "description": "Approved INR 8 crore in FY 2024-25",
                    "source_chunk_id": "CHK-2",
                    "financial_period": "FY 2024-25",
                },
            ],
        )
        assert cnt == 2
        call = conn.write_calls[-1]
        cypher = call["cypher"]
        items = call["params"]["items"]
        assert "r.financial_period_records" in cypher
        assert "r.multi_period_aggregated" in cypher
        rec0 = json.loads(items[0]["period_record"])
        rec1 = json.loads(items[1]["period_record"])
        assert rec0 == {"description": "Approved INR 5 crore in FY 2023-24", "financial_period": "FY 2023-24", "source_chunk_id": "CHK-1"}
        assert rec1 == {"description": "Approved INR 8 crore in FY 2024-25", "financial_period": "FY 2024-25", "source_chunk_id": "CHK-2"}

    def test_r22_r04_supported_by_updates_are_order_independent_and_preserve_conflict(self) -> None:
        conn_ab = _RecordingConn()
        conn_ba = _RecordingConn()
        repo_ab = KnowledgeGraphRepository(conn_ab)
        repo_ba = KnowledgeGraphRepository(conn_ba)

        link_sup = {"source_id": "CL-1", "target_id": "EV-1", "description": "q", "source_chunk_id": "CHK-1", "supports": True}
        link_con = {"source_id": "CL-1", "target_id": "EV-1", "description": "q", "source_chunk_id": "CHK-2", "supports": False}
        link_mis = {"source_id": "CL-1", "target_id": "EV-1", "description": "q", "source_chunk_id": "CHK-3"}

        # Order independence across opposite polarities in same batch
        repo_ab.batch_link_relationships("SUPPORTED_BY", [link_sup, link_con])
        repo_ba.batch_link_relationships("SUPPORTED_BY", [link_con, link_sup])
        it_ab = conn_ab.write_calls[-1]["params"]["items"][0]
        it_ba = conn_ba.write_calls[-1]["params"]["items"][0]
        assert it_ab["supports"] is None and it_ba["supports"] is None
        assert it_ab["polarity"] == "uncertain" and it_ba["polarity"] == "uncertain"
        assert it_ab["stance_conflict"] is True and it_ba["stance_conflict"] is True
        assert it_ab["observed_polarities"] == ["contradicts", "supports"] == it_ba["observed_polarities"]

        # Order independence between missing and explicit supports
        repo_ab.batch_link_relationships("SUPPORTED_BY", [link_mis, link_sup])
        repo_ba.batch_link_relationships("SUPPORTED_BY", [link_sup, link_mis])
        m1 = conn_ab.write_calls[-1]["params"]["items"][0]
        m2 = conn_ba.write_calls[-1]["params"]["items"][0]
        assert m1["supports"] is True and m2["supports"] is True
        assert m1["polarity"] == "supports" and m2["polarity"] == "supports"
        assert m1["stance_conflict"] is False and m2["stance_conflict"] is False

        # Cypher order-independent conflict check present on both direct and batch SUPPORTED_BY writes
        assert "relationship.stance_conflict = CASE" in LINK_CLAIM_EVIDENCE
        assert "$allow_overwrite" in LINK_CLAIM_EVIDENCE
        repo_ab.link_claim_to_evidence(claim_id="CL-1", evidence_id="EV-1", supports=False, allow_overwrite=True)
        assert conn_ab.write_calls[-1]["params"]["allow_overwrite"] is True


# ---------------------------------------------------------------------------
# R22-R05 — Claim-Specific and Query-Relevant Conflict Handling
# ---------------------------------------------------------------------------


class TestR22R05ClaimSpecificAndQueryRelevantConflict:
    def test_r22_r05_unrelated_claims_do_not_falsely_flag_query_conflict(self) -> None:
        chunk = _chunk("CHK-1", "Canal A received approved INR 10 crore. Park bench was not painted.")
        cov = assess_evidence_coverage(
            _qa(),
            chunks=[chunk],
            entities=[{"id": "E1", "name": "Canal A", "labels": ["Project"]}],
            claims=[
                {"id": "CL-CANAL", "statement": "Canal A received approved INR 10 crore.", "subject_entity_id": "E1", "evidence_ids": ["EV-CANAL"], "evidence_links": [{"evidence_id": "EV-CANAL", "supports": True, "polarity": "supports"}]},
                {"id": "CL-PARK", "statement": "Park bench was painted.", "subject_entity_id": "E-PARK", "evidence_ids": ["EV-PARK"], "evidence_links": [{"evidence_id": "EV-PARK", "supports": False, "polarity": "contradicts"}]},
            ],
            evidence=[
                {"id": "EV-CANAL", "claim_id": "CL-CANAL", "claim_ids": ["CL-CANAL"], "chunk_id": "CHK-1", "text": "Canal A received approved INR 10 crore.", "supports": True, "claim_polarities": {"CL-CANAL": "supports"}},
                {"id": "EV-PARK", "claim_id": "CL-PARK", "claim_ids": ["CL-PARK"], "chunk_id": "CHK-1", "text": "Park bench was not painted.", "supports": False, "claim_polarities": {"CL-PARK": "contradicts"}},
            ],
            sources=[{"id": "DOC-1", "title": "Kochi Budget"}],
            context_metadata={},
            component_statuses={"vector": "ok"},
        )
        assert cov.potential_conflict_detected is False
        assert "conflicting_evidence_polarity" not in cov.diagnostic_reasons
        assert any("CL-PARK" in w for w in cov.warnings)

    def test_r22_r05_contradiction_only_and_uncertain_block_ready_for_synthesis(self) -> None:
        chunk_con = _chunk("CHK-CON", "Canal A has approved funding INR 10 crore.")
        cov_con = assess_evidence_coverage(
            _qa(),
            chunks=[chunk_con],
            entities=[{"id": "E1", "name": "Canal A", "labels": ["Project"]}],
            claims=[
                {"id": "CL-1", "statement": "Canal A received approved funding.", "subject_entity_id": "E1", "evidence_ids": ["EV-1"], "evidence_links": [{"evidence_id": "EV-1", "supports": False, "polarity": "contradicts"}]},
            ],
            evidence=[
                {"id": "EV-1", "claim_id": "CL-1", "claim_ids": ["CL-1"], "chunk_id": "CHK-CON", "text": "Funding was deferred pending audit.", "supports": False, "claim_polarities": {"CL-1": "contradicts"}},
            ],
            sources=[{"id": "DOC-1", "title": "Report"}],
            context_metadata={},
            component_statuses={"vector": "ok"},
        )
        assert "contradicting_evidence_only" in cov_con.diagnostic_reasons
        assert cov_con.conclusion_readiness == "insufficient_do_not_conclude"

        # Single claim with separate supporting and contradicting evidence -> true conflict
        cov_same = assess_evidence_coverage(
            _qa(),
            chunks=[_chunk("CHK-SC", "Canal A received approved INR 10 crore in 2024.")],
            entities=[{"id": "E1", "name": "Canal A", "labels": ["Project"]}],
            claims=[
                {
                    "id": "CL-SC",
                    "statement": "Canal A received approved INR 10 crore.",
                    "subject_entity_id": "E1",
                    "evidence_ids": ["EV-S", "EV-C"],
                    "evidence_links": [
                        {"evidence_id": "EV-S", "supports": True, "polarity": "supports"},
                        {"evidence_id": "EV-C", "supports": False, "polarity": "contradicts"},
                    ],
                },
            ],
            evidence=[
                {"id": "EV-S", "claim_id": "CL-SC", "claim_ids": ["CL-SC"], "chunk_id": "CHK-SC", "text": "Canal A received approved INR 10 crore.", "supports": True, "claim_polarities": {"CL-SC": "supports"}},
                {"id": "EV-C", "claim_id": "CL-SC", "claim_ids": ["CL-SC"], "chunk_id": "CHK-SC", "text": "Audit memo disputes Canal A approval.", "supports": False, "claim_polarities": {"CL-SC": "contradicts"}},
            ],
            sources=[{"id": "DOC-1", "title": "Report"}],
            context_metadata={},
            component_statuses={"vector": "ok"},
        )
        assert cov_same.potential_conflict_detected is True
        assert cov_same.conclusion_readiness == "conflict_unresolved_do_not_conclude"

        cov_unc = assess_evidence_coverage(
            _qa(),
            chunks=[_chunk("CHK-UNC", "Canal A funding note.")],
            entities=[{"id": "E1", "name": "Canal A", "labels": ["Project"]}],
            claims=[
                {"id": "CL-U", "statement": "Canal A received approved funding.", "subject_entity_id": "E1", "evidence_ids": ["EV-U"], "evidence_links": [{"evidence_id": "EV-U", "supports": None, "polarity": "uncertain"}]},
            ],
            evidence=[
                {"id": "EV-U", "claim_id": "CL-U", "claim_ids": ["CL-U"], "chunk_id": "CHK-UNC", "text": "Canal A funding note.", "supports": None, "polarity": "uncertain", "claim_polarities": {"CL-U": "uncertain"}},
            ],
            sources=[{"id": "DOC-1", "title": "Report"}],
            context_metadata={"shared_evidence_ambiguous_polarity_ids": ["EV-U"]},
            component_statuses={"vector": "ok"},
        )
        assert "uncertain_or_missing_evidence_polarity" in cov_unc.diagnostic_reasons
        assert cov_unc.conclusion_readiness == "insufficient_do_not_conclude"


# ---------------------------------------------------------------------------
# R22-R06 & Section 9 — Cross-Stage Referential Integrity & Ingestion Distinction
# ---------------------------------------------------------------------------


class TestR22R06CrossStageReferentialIntegrityAndCompatibility:
    def test_r22_r06_pipeline_quarantine_prunes_dangling_links_and_recomputes_polarity(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        # Scenario A: RetrievalPipeline quarantine removes EV-Q and CL-DROP cleanly and prunes CL-OK links
        vector_rows = [
            {"chunk_id": "CHK-OK", "text": "Canal A Phase 1 received approved INR 10 crore.", "document_id": "DOC-1", "page_number": 4, "source_path": "real/r1.pdf", "source_title": "Report 1", "score": 0.92},
            {"chunk_id": "CHK-QUAR", "text": "Duplicate chunk with mismatching doc.", "document_id": "DOC-A", "page_number": 9, "source_path": "real/a.pdf", "score": 0.90},
            {"chunk_id": "CHK-QUAR", "text": "Duplicate chunk with mismatching doc.", "document_id": "DOC-B", "page_number": 9, "source_path": "real/b.pdf", "score": 0.89},
        ]
        ctx_row = {
            "entities": [
                {"id": "E-1", "name": "Canal A", "labels": ["Project"], "source_chunk_id": "CHK-OK"},
                {"id": "E-QUAR", "name": "Bad Node", "labels": ["Project"], "source_chunk_id": "CHK-QUAR"},
            ],
            "relationships": [],
            "claims": [
                {"id": "CL-OK", "statement": "Canal A Phase 1 received approved INR 10 crore.", "subject_entity_id": "E-1", "source_chunk_id": "CHK-OK"},
                {"id": "CL-DROP", "statement": "Canal A funding denied in quarantined chunk.", "subject_entity_id": "E-1", "source_chunk_id": "CHK-QUAR"},
            ],
            "evidence": [
                {"id": "EV-OK", "claim_id": "CL-OK", "chunk_id": "CHK-OK", "text": "Canal A Phase 1 received approved INR 10 crore."},
                {"id": "EV-Q", "claim_id": "CL-OK", "chunk_id": "CHK-QUAR", "text": "Duplicate chunk with mismatching doc."},
            ],
            "claim_evidence_links": [
                {"claim_id": "CL-OK", "evidence_id": "EV-OK", "supports": True, "polarity": "supports"},
                {"claim_id": "CL-OK", "evidence_id": "EV-Q", "supports": False, "polarity": "contradicts"},
                {"claim_id": "CL-DROP", "evidence_id": "EV-Q", "supports": False, "polarity": "contradicts"},
            ],
            "sources": [{"id": "DOC-1", "title": "Report 1"}, {"id": "DOC-A", "title": "Bad Doc"}],
        }
        conn = _RecordingConn(context_rows=ctx_row, vector_rows=vector_rows)
        pipe = RetrievalPipeline(
            connection=conn,  # type: ignore[arg-type]
            embedder=_DummyEmbedder(),
            settings=Settings(neo4j_uri="bolt://127.0.0.1:7687", neo4j_username="neo4j", neo4j_password="pw", neo4j_database="synthetic_tc_db"),
        )
        res = pipe.retrieve("Was Canal A funded?", top_k=5)

        retained_ev_ids = {ev["id"] for ev in res.evidence}
        retained_cl_ids = {cl["id"] for cl in res.claims}
        assert retained_ev_ids == {"EV-OK"}
        assert retained_cl_ids == {"CL-OK"}

        # Claim -> Evidence referential integrity (EV-Q pruned from links & polarities)
        cl_ok = res.claims[0]
        assert cl_ok["evidence_ids"] == ["EV-OK"]
        assert cl_ok["evidence_count"] == 1
        assert cl_ok["evidence_links"] == [{"evidence_id": "EV-OK", "supports": True, "polarity": "supports"}]
        assert cl_ok["evidence_polarities"] == {"EV-OK": "supports"}

        # Evidence -> Claim referential integrity and original quote/page preservation
        ev_ok = res.evidence[0]
        assert ev_ok["claim_ids"] == ["CL-OK"]
        assert ev_ok["claim_links"] == [{"claim_id": "CL-OK", "supports": True, "polarity": "supports"}]
        assert ev_ok["claim_polarities"] == {"CL-OK": "supports"}
        assert ev_ok["supports"] is True
        assert ev_ok["polarity"] == "supports"
        assert ev_ok["text"] == "Canal A Phase 1 received approved INR 10 crore."
        assert res.chunks[0].page_number == 4

        # Removed EV-Q cannot falsely trigger conflict on surviving Canal A claim
        assert res.evidence_coverage["potential_conflict_detected"] is False

        # API serialization preserves referential integrity and metadata
        monkeypatch.setattr(DatabaseLifecycleManager, "startup", lambda self, verify=True: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "health", lambda self, **kw: conn.check_health(**kw))
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: conn.close())
        api_settings = Settings(
            neo4j_uri="neo4j+s://mock.databases.neo4j.io",
            neo4j_username="neo4j",
            neo4j_password="pw",
            neo4j_database="synthetic_tc_db",
        )
        app = create_app(settings=api_settings, embedder=_DummyEmbedder())
        with TestClient(app) as client:
            resp = client.post("/api/v1/retrieval/search", json={"query": "Was Canal A funded?", "top_k": 5})
        assert resp.status_code == 200
        body = resp.json()
        assert body["claims"][0]["evidence_links"] == [{"evidence_id": "EV-OK", "supports": True, "polarity": "supports"}]
        assert body["evidence"][0]["claim_polarities"] == {"CL-OK": "supports"}

        # Scenario B: Shared evidence losing a truncated/removed claim recomputes scalar polarity & claim_links
        ctx_shared = ContextBuilder(
            _RecordingConn(
                context_rows={
                    "entities": [{"id": "E-1", "name": "Canal A", "labels": ["Project"]}],
                    "relationships": [],
                    "claims": [
                        {"id": "CL-KEEP", "statement": "Canal A funded.", "subject_entity_id": "E-1", "source_chunk_id": "CHK-OK"},
                        {"id": "CL-TRUNC", "statement": "Unrelated truncated claim.", "subject_entity_id": "E-1", "source_chunk_id": "CHK-OK"},
                    ],
                    "evidence": [
                        {"id": "EV-S", "claim_id": "CL-KEEP", "chunk_id": "CHK-OK", "text": "Canal A Phase 1 received approved INR 10 crore."},
                    ],
                    "claim_evidence_links": [
                        {"claim_id": "CL-KEEP", "evidence_id": "EV-S", "supports": True, "polarity": "supports"},
                        {"claim_id": "CL-TRUNC", "evidence_id": "EV-S", "supports": False, "polarity": "contradicts"},
                    ],
                    "sources": [{"id": "DOC-1", "title": "Report 1"}],
                }
            ),
            max_claims=1,
        ).build_context([_chunk("CHK-OK", "Canal A Phase 1 received approved INR 10 crore.", 4)], query=_qa())
        assert [c["id"] for c in ctx_shared["claims"]] == ["CL-KEEP"]
        ev_s = ctx_shared["evidence"][0]
        assert ev_s["claim_ids"] == ["CL-KEEP"]
        assert ev_s["claim_links"] == [{"claim_id": "CL-KEEP", "supports": True, "polarity": "supports"}]
        assert ev_s["claim_polarities"] == {"CL-KEEP": "supports"}
        assert ev_s["supports"] is True
        assert ev_s["polarity"] == "supports"

    def test_section9_orchestrator_vs_controlled_ingestion_partial_persistence_distinction(self) -> None:
        src = "KSDMA regulates Ward 12 drainage works."
        bad_payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="KSDMA", entity_type="Policy", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity="KSDMA",
                    relationship_type="APPLIES_TO",
                    target_entity="Ward 12",
                    evidence_quote="KSDMA regulates Ward 12",
                    confidence=0.9,
                )
            ],
            claims=[
                ExtractedClaimSchema(
                    claim_text="KSDMA regulates Ward 12 drainage works.",
                    subject_entity="KSDMA",
                    evidence_quote="KSDMA regulates Ward 12 drainage works.",
                    confidence=0.9,
                )
            ],
        )
        # 1. ExtractionPipeline (used by standard IngestionOrchestrator): keeps eligible entities, clears orphaned rels/claims, marks safe_for_persistence=False
        pipe = ExtractionPipeline(_StubLLM(bad_payload))
        bundle = pipe.extract_from_chunk(DocumentChunk("CHK-P2", "DOC-1", "k.pdf", 1, 0, src))
        assert [e.name for e in bundle["entities"]] == ["ward 12"]
        assert bundle["relationships"] == []
        assert pipe.last_quality_gate_decision is not None
        assert pipe.last_quality_gate_decision.safe_for_persistence is False

        # 2. ControlledIngestionService: whole-chunk quality-gate rejects CHK-P2 out of write_bundle entirely
        class _StubProv:
            is_deterministic_fixture_provider = True
            mode = "fixture_replay"
            model_name = "fixture-replay"
            fixture_path = Path("synthetic_p2.json")
            entries = [
                FixtureReplayEntry(
                    example_id="EX-P2",
                    source_origin="real_document",
                    is_synthetic=False,
                    review_status="approved",
                    document_id="DOC-P2",
                    chunk_id="CHK-P2",
                    page_number=1,
                    source_path="synthetic/p2.pdf",
                    source_text=src,
                    text_sha256=hashlib.sha256(src.encode("utf-8")).hexdigest(),
                    extraction_payload=bad_payload.model_dump(),
                )
            ]

            def extract_structured_data(self, text, schema, **kwargs):
                return bad_payload

        svc = ControlledIngestionService(embedder=_DummyEmbedder(), fixture_provider=_StubProv(), enforce_quality_gate=True)  # type: ignore[arg-type]
        dry_report, write_bundle = svc.prepare_dry_run()
        assert dry_report.rejected_or_gated_chunks == ("CHK-P2",)
        assert write_bundle["entities"] == []
        assert write_bundle["relationships"] == []
        assert write_bundle["claims"] == []
        assert isinstance(EXTRACTION_RELATIONSHIP_CONTRACT_VERSION, str) and EXTRACTION_PIPELINE_VERSION == "stage5.1-pipeline-1.3"
        assert isinstance(EXTRACTION_ONTOLOGY_VERSION, str) and isinstance(EXTRACTION_PROMPT_VERSION, str)
