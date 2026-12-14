"""
Targeted Regression Suite for ISS-007B (Rectification R1.3):
Retrieval Relevance, Contextual Applicability, Evidence Coverage, and
Insufficient-Evidence Handling.

Covers all 45 mandatory scenarios (REL-T01 through REL-T45, Groups A-F) using
deterministically constructed synthetic fixtures isolated from AuraDB d6cee752,
plus controlled false-positive / false-negative evaluation checks.
"""

from __future__ import annotations

from contextlib import contextmanager
from itertools import permutations
import pathlib
from typing import Any

from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable
import pytest

from src.api.main import create_app
from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import DatabaseHealthStatus, DatabaseLifecycleManager
from src.retrieval.applicability import APPLICABILITY_CONTRACT_VERSION
from src.retrieval.entity_resolver import EntityCatalogEntry, EntityResolver
from src.retrieval.pipeline import RetrievalPipeline


class _DummyEmbedder(EmbeddingModel):
    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]


class _IsoConn:
    """Isolated read-only mock Neo4jConnection for deterministic R1.3 scenarios."""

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
        self.catalog_rows = catalog_rows if catalog_rows is not None else [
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
            raise ServiceUnavailable("Simulated outage")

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
                        raise ServiceUnavailable("Vector channel error")
                    return _Res(conn.vector_rows)
                if "db.index.fulltext.queryNodes" in cypher:
                    if conn.fail_keyword:
                        raise ServiceUnavailable("Keyword channel error")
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
        "neo4j_database": "synthetic_isolated_db",
        "vector_score_threshold": 0.62,
        "keyword_score_threshold": 0.60,
    }
    cfg.update(overrides)
    return Settings(**cfg)


def _pipe(conn: _IsoConn, *, entity_resolver: EntityResolver | None = None, **setting_overrides: Any) -> RetrievalPipeline:
    return RetrievalPipeline(
        conn,  # type: ignore[arg-type]
        _make_settings(**setting_overrides),
        embedder=_DummyEmbedder(),
        entity_resolver=entity_resolver,
    )


class TestGroupAGeneralRelevance:
    def test_rel_t01_relevant_general_question(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-GEN-1",
                    "text": "Storm drains overflow during intense urban rainfall when inlets are blocked by debris.",
                    "page_number": 4,
                    "document_id": "D-GEN",
                    "source_path": "UrbanFloods.pdf",
                    "score": 0.84,
                }
            ],
            keyword_rows=[
                {
                    "chunk_id": "C-GEN-1",
                    "text": "Storm drains overflow during intense urban rainfall when inlets are blocked by debris.",
                    "page_number": 4,
                    "document_id": "D-GEN",
                    "source_path": "UrbanFloods.pdf",
                    "score": 2.1,
                }
            ],
            context_row={
                "entities": [{"id": "E1", "name": "storm drains", "source_chunk_id": "C-GEN-1"}],
                "relationships": [],
                "claims": [{"id": "CLM1", "statement": "Storm drains overflow during urban rainfall.", "source_chunk_id": "C-GEN-1"}],
                "evidence": [{"id": "EV1", "claim_id": "CLM1", "chunk_id": "C-GEN-1", "text": "Storm drains overflow during intense urban rainfall", "supports": True}],
                "sources": [{"id": "D-GEN", "title": "Urban Flood Guide"}],
            },
        )
        ctx = _pipe(conn).retrieve("Why do storm drains overflow during heavy rainfall?")
        assert ctx.retrieval_status == "success"
        assert ctx.evidence_coverage["coverage_status"] == "adequate"
        assert ctx.evidence_coverage["contract_version"] == APPLICABILITY_CONTRACT_VERSION

    def test_rel_t02_irrelevant_question_rejected_or_qualified(self) -> None:
        # Case A: threshold drops out-of-domain chunk -> no_relevant_context
        conn_empty = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-FLOOD",
                    "text": "Flood insurance policies cover basement water damage.",
                    "page_number": 10,
                    "document_id": "D-FLOOD",
                    "source_path": "Floods.pdf",
                    "score": 0.49,
                }
            ]
        )
        ctx_ood = _pipe(conn_empty).retrieve("Classical violin symphony concert schedule")
        assert ctx_ood.retrieval_status == "no_relevant_context"

        # Case B: border-score unrelated chunk passes threshold weakly with zero lexical/graph match -> insufficient_evidence
        conn_weak = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-FLOOD",
                    "text": "Annual tulip bulb planting guide for spring gardens.",
                    "page_number": 2,
                    "document_id": "D-GAR",
                    "source_path": "Garden.pdf",
                    "score": 0.63,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Tulips bloom in spring.", "source_chunk_id": "C-FLOOD"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-FLOOD", "text": "tulip bulb planting", "supports": True}],
                "sources": [{"id": "D-GAR", "title": "Gardening"}],
            },
        )
        ctx_weak = _pipe(conn_weak).retrieve("Coastal surge seawall structural design standards")
        assert ctx_weak.retrieval_status == "insufficient_evidence"
        assert "topic_not_covered" in ctx_weak.evidence_coverage["diagnostic_reasons"]

    def test_rel_t03_semantic_synonym_preserved(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-SYN",
                    "text": "Elevated embankments and retention ponds protect submerged neighborhoods from rapid downpours.",
                    "page_number": 7,
                    "document_id": "D-SYN",
                    "source_path": "Resilience.pdf",
                    "score": 0.81,
                }
            ],
            keyword_rows=[],  # Zero exact keyword hits!
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "CLM-S", "statement": "Retention ponds protect neighborhoods from downpours.", "source_chunk_id": "C-SYN"}],
                "evidence": [{"id": "EV-S", "claim_id": "CLM-S", "chunk_id": "C-SYN", "text": "retention ponds protect submerged neighborhoods", "supports": True}],
                "sources": [{"id": "D-SYN", "title": "Urban Flood Resilience"}],
            },
        )
        ctx = _pipe(conn).retrieve("How can inundated districts mitigate flash floods?")
        assert ctx.retrieval_status == "success"
        assert "EV-S" in ctx.evidence_coverage["applicable_evidence_ids"]

    def test_rel_t04_exact_technical_identifier(self) -> None:
        conn_hit = _IsoConn(
            keyword_rows=[
                {
                    "chunk_id": "C-ID",
                    "text": "Inspection of culvert KMC-DRN-204 confirmed structural wall reinforcement is complete.",
                    "page_number": 9,
                    "document_id": "D-ID",
                    "source_path": "AssetRegister.pdf",
                    "score": 2.9,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "KMC-DRN-204 reinforcement is complete.", "source_chunk_id": "C-ID"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-ID", "text": "culvert KMC-DRN-204 confirmed structural wall reinforcement", "supports": True}],
                "sources": [{"id": "D-ID", "title": "Asset Register"}],
            },
        )
        ctx_ok = _pipe(conn_hit).retrieve("What is the status of project KMC-DRN-204?")
        assert ctx_ok.retrieval_status == "success"

        conn_miss = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-OTHER",
                    "text": "Inspection of culvert KMC-DRN-999 reported minor erosion.",
                    "page_number": 9,
                    "document_id": "D-ID",
                    "source_path": "AssetRegister.pdf",
                    "score": 0.78,
                }
            ]
        )
        ctx_miss = _pipe(conn_miss).retrieve("What is the status of project KMC-DRN-204?")
        assert ctx_miss.retrieval_status == "insufficient_evidence"
        assert "technical_identifier:KMC-DRN-204" in ctx_miss.evidence_coverage["missing_requirements"]

    def test_rel_t05_valid_singleton_evidence_not_rejected(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-SINGLE",
                    "text": "Backwater valves prevent storm drain surcharge from entering basements.",
                    "page_number": 11,
                    "document_id": "D-SINGLE",
                    "source_path": "Manual.pdf",
                    "score": 0.85,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Backwater valves prevent surcharge.", "source_chunk_id": "C-SINGLE"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-SINGLE", "text": "Backwater valves prevent storm drain surcharge", "supports": True}],
                "sources": [{"id": "D-SINGLE", "title": "Drainage Manual"}],
            },
        )
        ctx = _pipe(conn).retrieve("Do backwater valves prevent storm drain surcharge?")
        assert ctx.retrieval_status == "success"
        assert len(ctx.evidence) == 1


class TestGroupBGeographicAndEntityApplicability:
    def test_rel_t06_historical_unsupported_kochi_budget(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "DOC-FLOODS-P10-C0017",
                    "text": "Flood insurance from NFIP helps homeowners recover after severe weather.",
                    "page_number": 10,
                    "document_id": "DOC-FLOODS",
                    "source_path": "Floods.pdf",
                    "source_title": "Floods",
                    "score": 0.635,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "CLM-F1", "statement": "NFIP flood insurance assists recovery.", "source_chunk_id": "DOC-FLOODS-P10-C0017"}],
                "evidence": [{"id": "EVD-F1", "claim_id": "CLM-F1", "chunk_id": "DOC-FLOODS-P10-C0017", "text": "Flood insurance from NFIP helps homeowners", "supports": True}],
                "sources": [{"id": "DOC-FLOODS", "title": "Floods", "jurisdiction": "United States"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal drainage?")
        assert ctx.retrieval_status == "insufficient_evidence"
        cov = ctx.evidence_coverage
        assert cov["coverage_status"] in ("scope_mismatch", "insufficient", "partial")
        assert any("financial_scope" in m for m in cov["missing_requirements"])
        assert "EVD-F1" in cov["background_evidence_ids"]
        assert "EVD-F1" not in cov["applicable_evidence_ids"]

    def test_rel_t07_counterfactual_applicable_kochi_budget(self) -> None:
        conn = _IsoConn(
            catalog_rows=[
                {"id": "ENT-KOCHI", "labels": ["Zone"], "name": "kochi", "mention_count": 3},
                {"id": "ENT-PER", "labels": ["Infrastructure"], "name": "perandoor canal", "mention_count": 2},
            ],
            vector_rows=[
                {
                    "chunk_id": "C-KMC-1",
                    "text": "Kochi Municipal Corporation approved Rs 42 crore allocation for Perandoor canal drainage rehabilitation.",
                    "page_number": 4,
                    "document_id": "DOC-KMC",
                    "source_path": "SyntheticKochiBudget.pdf",
                    "score": 0.89,
                }
            ],
            keyword_rows=[
                {
                    "chunk_id": "C-KMC-1",
                    "text": "Kochi Municipal Corporation approved Rs 42 crore allocation for Perandoor canal drainage rehabilitation.",
                    "page_number": 4,
                    "document_id": "DOC-KMC",
                    "source_path": "SyntheticKochiBudget.pdf",
                    "score": 2.4,
                }
            ],
            context_row={
                "entities": [
                    {"id": "ENT-KOCHI", "name": "kochi", "labels": ["Zone"], "source_chunk_id": "C-KMC-1"},
                    {"id": "ENT-PER", "name": "perandoor canal", "labels": ["Infrastructure"], "source_chunk_id": "C-KMC-1"},
                ],
                "relationships": [],
                "claims": [{"id": "CLM-KMC", "statement": "Kochi approved Rs 42 crore for Perandoor canal drainage.", "source_chunk_id": "C-KMC-1"}],
                "evidence": [{"id": "EVD-KMC", "claim_id": "CLM-KMC", "chunk_id": "C-KMC-1", "text": "Kochi Municipal Corporation approved Rs 42 crore allocation for Perandoor canal drainage", "supports": True}],
                "sources": [{"id": "DOC-KMC", "title": "Synthetic Kochi Budget", "jurisdiction": "Kochi Municipal Corporation"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal drainage?")
        assert ctx.retrieval_status == "success"
        assert ctx.evidence_coverage["coverage_status"] == "adequate"
        assert "EVD-KMC" in ctx.evidence_coverage["applicable_evidence_ids"]

    def test_rel_t08_unrelated_geographic_location_mismatch(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-MUM",
                    "text": "Mumbai Municipal Corporation expanded Mithi river pumping stations in Bandra.",
                    "page_number": 3,
                    "document_id": "DOC-MUM",
                    "source_path": "MumbaiFloods.pdf",
                    "score": 0.81,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Mumbai expanded pumping stations.", "source_chunk_id": "C-MUM"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-MUM", "text": "Mumbai Municipal Corporation expanded Mithi river pumping stations", "supports": True}],
                "sources": [{"id": "DOC-MUM", "title": "Mumbai Plan", "jurisdiction": "Mumbai"}],
            },
        )
        ctx = _pipe(conn).retrieve("What pumping stations are planned for Aluva?")
        assert ctx.retrieval_status == "insufficient_evidence"
        assert "geographic_scope_mismatch" in ctx.evidence_coverage["diagnostic_reasons"]

    def test_rel_t09_national_guidance_applicable_to_local_query(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-NDMA",
                    "text": "NDMA National Guidelines for Urban Flood Preparedness recommend de-silting primary drains prior to monsoon onset.",
                    "page_number": 14,
                    "document_id": "DOC-NDMA",
                    "source_path": "NDMA_Guidelines.pdf",
                    "score": 0.84,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "NDMA guidelines recommend pre-monsoon de-silting.", "source_chunk_id": "C-NDMA"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-NDMA", "text": "NDMA National Guidelines for Urban Flood Preparedness recommend de-silting", "supports": True}],
                "sources": [{"id": "DOC-NDMA", "title": "NDMA Urban Flood Guidelines", "jurisdiction": "India (National)"}],
            },
        )
        ctx = _pipe(conn).retrieve("What urban flood preparedness measures apply in Kochi?")
        assert ctx.retrieval_status == "success"
        assert "broader_guidance_qualified_not_local_fact" in ctx.evidence_coverage["diagnostic_reasons"]
        assert "E1" in ctx.evidence_coverage["applicable_evidence_ids"]

    def test_rel_t10_general_foreign_research_retained_as_background(self) -> None:
        # Useful for general technical query
        conn_gen = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-DUTCH",
                    "text": "Dutch room-for-the-river flood retention engineering reduces peak downstream river stage.",
                    "page_number": 5,
                    "document_id": "DOC-NL",
                    "source_path": "DutchStudy.pdf",
                    "score": 0.82,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Retention lowers downstream peak stage.", "source_chunk_id": "C-DUTCH"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-DUTCH", "text": "Dutch room-for-the-river flood retention engineering reduces peak downstream", "supports": True}],
                "sources": [{"id": "DOC-NL", "title": "Netherlands Flood Research", "jurisdiction": "Netherlands"}],
            },
        )
        ctx_gen = _pipe(conn_gen).retrieve("How do retention engineering works reduce downstream flood peak?")
        assert ctx_gen.retrieval_status == "success"

        # When local factual scope requested, foreign research stays background without false local claim
        ctx_loc = _pipe(conn_gen).retrieve("What flood retention projects exist in Ernakulam?")
        assert ctx_loc.retrieval_status == "insufficient_evidence"
        assert "E1" in ctx_loc.evidence_coverage["background_evidence_ids"]

    def test_rel_t11_geographic_aliases_supported(self) -> None:
        resolver = EntityResolver(
            None,
            static_catalog=[
                EntityCatalogEntry(
                    entity_id="ENT-KOCHI-Z",
                    label="Zone",
                    name="kochi",
                    normalized_name="kochi",
                    surface_forms=("cochin", "kochi"),
                )
            ],
        )
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-COCHIN",
                    "text": "Kochi coastal wards face tidal surge flooding during monsoon.",
                    "page_number": 2,
                    "document_id": "D-K",
                    "source_path": "KochiTides.pdf",
                    "score": 0.84,
                }
            ],
            context_row={
                "entities": [{"id": "ENT-KOCHI-Z", "name": "kochi", "labels": ["Zone"], "source_chunk_id": "C-COCHIN"}],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Kochi faces tidal flooding.", "source_chunk_id": "C-COCHIN"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-COCHIN", "text": "Kochi coastal wards face tidal surge flooding", "supports": True}],
                "sources": [{"id": "D-K", "title": "Tidal Flood Report"}],
            },
        )
        ctx = _pipe(conn, entity_resolver=resolver).retrieve("What flood hazards affect Cochin?")
        assert ctx.retrieval_status == "success"

    def test_rel_t12_ambiguous_geographic_entity_preserved(self) -> None:
        resolver = EntityResolver(
            None,
            static_catalog=[
                EntityCatalogEntry("ENT-ZA-NORTH", "Zone", "Zone A", "zone a", surface_forms=("zone a",)),
                EntityCatalogEntry("ENT-ZA-SOUTH", "Project", "zone a", "zone a", surface_forms=("zone a",)),
            ],
        )
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-ZA",
                    "text": "Zone A drainage pumps require inspection.",
                    "page_number": 1,
                    "document_id": "D-ZA",
                    "source_path": "Zones.pdf",
                    "score": 0.85,
                }
            ],
            context_row={
                "entities": [{"id": "ENT-ZA-NORTH", "name": "Zone A", "source_chunk_id": "C-ZA"}],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Zone A pumps need inspection.", "source_chunk_id": "C-ZA"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-ZA", "text": "Zone A drainage pumps require inspection", "supports": True}],
                "sources": [{"id": "D-ZA", "title": "Zones Report"}],
            },
        )
        ctx = _pipe(conn, entity_resolver=resolver).retrieve("What is the status of Zone A?")
        assert len(ctx.ambiguous_entities) == 1
        assert ctx.evidence_coverage["ambiguity_preserved"] is True
        assert ctx.evidence_coverage["coverage_status"] == "uncertain_applicability"
        assert ctx.retrieval_status == "insufficient_evidence"

    def test_rel_t13_missing_geographic_metadata_not_fabricated(self) -> None:
        # Text omits location & metadata omits jurisdiction -> uncertain, NOT fabricated or treated as mismatch
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-NOMETA",
                    "text": "Flood pumps were installed along the low-lying ward boundary.",
                    "page_number": 3,
                    "document_id": "D-NM",
                    "source_path": "Anon.pdf",
                    "score": 0.82,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Flood pumps were installed.", "source_chunk_id": "C-NOMETA"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-NOMETA", "text": "Flood pumps were installed", "supports": True}],
                "sources": [{"id": "D-NM", "title": "Untitled"}],
            },
        )
        ctx = _pipe(conn).retrieve("Where are flood pumps installed in Thrissur?")
        assert ctx.retrieval_status == "insufficient_evidence"
        assert ctx.evidence_coverage["coverage_status"] == "uncertain_applicability"
        assert "geographic_scope_mismatch" not in ctx.evidence_coverage["diagnostic_reasons"]

    def test_rel_t14_query_without_geographic_scope(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-NOGEO",
                    "text": "Early warning sirens give residents extra hours to evacuate floodplains.",
                    "page_number": 6,
                    "document_id": "D-G",
                    "source_path": "Preparedness.pdf",
                    "score": 0.83,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Early warning sirens assist evacuation.", "source_chunk_id": "C-NOGEO"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-NOGEO", "text": "Early warning sirens give residents extra hours", "supports": True}],
                "sources": [{"id": "D-G", "title": "Preparedness"}],
            },
        )
        ctx = _pipe(conn).retrieve("How do early warning sirens help during flooding?")
        assert ctx.retrieval_status == "success"
        assert ctx.evidence_coverage["query_requirements"]["geographic_scope"] == []


class TestGroupCFinancialAndTemporalApplicability:
    def test_rel_t15_approved_allocation_explicitly_documented(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-APP",
                    "text": "For Chennai Adyar river desilting, Rs 28 crore budget allocation was officially approved.",
                    "page_number": 1,
                    "document_id": "D-APP",
                    "source_path": "ChennaiBudget.pdf",
                    "score": 0.87,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Chennai Adyar river desilting Rs 28 crore approved.", "source_chunk_id": "C-APP"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-APP", "text": "For Chennai Adyar river desilting, Rs 28 crore budget allocation was officially approved.", "supports": True}],
                "sources": [{"id": "D-APP", "title": "Chennai Approved Budget", "jurisdiction": "Chennai"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Chennai Adyar river desilting?")
        assert ctx.retrieval_status == "success"

    def test_rel_t16_proposed_allocation_not_inferred_as_approved(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-PROP",
                    "text": "A draft proposal recommends requesting Rs 18 crore for Chennai Adyar river desilting.",
                    "page_number": 2,
                    "document_id": "D-P",
                    "source_path": "DraftPlan.pdf",
                    "score": 0.85,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Proposal recommends Rs 18 crore.", "source_chunk_id": "C-PROP"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-PROP", "text": "proposal recommends requesting Rs 18 crore for Chennai Adyar river desilting", "supports": True}],
                "sources": [{"id": "D-P", "title": "Draft Plan", "jurisdiction": "Chennai"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Chennai Adyar river desilting?")
        assert ctx.retrieval_status == "insufficient_evidence"
        assert "approval_status_not_established_proposed_only" in ctx.evidence_coverage["diagnostic_reasons"]

    def test_rel_t17_project_estimate_vs_approved_funding(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-EST",
                    "text": "The preliminary engineering DPR estimate places Kochi Perandoor canal widening cost at Rs 55 crore.",
                    "page_number": 7,
                    "document_id": "D-E",
                    "source_path": "DPR.pdf",
                    "score": 0.84,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Estimated cost is Rs 55 crore.", "source_chunk_id": "C-EST"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-EST", "text": "preliminary engineering DPR estimate places Kochi Perandoor canal widening cost at Rs 55 crore", "supports": True}],
                "sources": [{"id": "D-E", "title": "Engineering Estimate", "jurisdiction": "Kochi"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal widening?")
        assert ctx.retrieval_status == "insufficient_evidence"
        assert "approval_status_not_established_estimate_only" in ctx.evidence_coverage["diagnostic_reasons"]

    def test_rel_t18_unrelated_project_budget_rejected(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-UNREL",
                    "text": "Kochi Corporation approved Rs 19 crore for Edappally canal widening this year.",
                    "page_number": 4,
                    "document_id": "D-U",
                    "source_path": "OtherProject.pdf",
                    "score": 0.85,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Edappally canal received Rs 19 crore.", "source_chunk_id": "C-UNREL"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-UNREL", "text": "Kochi Corporation approved Rs 19 crore for Edappally canal widening", "supports": True}],
                "sources": [{"id": "D-U", "title": "Other Budget", "jurisdiction": "Kochi"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal widening?")
        assert ctx.retrieval_status == "insufficient_evidence"
        assert "target_entity:perandoor canal" in ctx.evidence_coverage["missing_requirements"]

    def test_rel_t19_t20_t21_temporal_match_mismatch_and_unknown_currency(self) -> None:
        # REL-T19: exact FY match
        conn_ok = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-FY25",
                    "text": "In FY 2025-26, Kochi approved Rs 42 crore for Perandoor canal drainage.",
                    "page_number": 1,
                    "document_id": "D-FY25",
                    "source_path": "FY25.pdf",
                    "score": 0.88,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "FY 2025-26 approved Rs 42 crore.", "source_chunk_id": "C-FY25"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-FY25", "text": "In FY 2025-26, Kochi approved Rs 42 crore for Perandoor canal drainage", "supports": True}],
                "sources": [{"id": "D-FY25", "title": "Budget FY25-26", "jurisdiction": "Kochi"}],
            },
        )
        assert _pipe(conn_ok).retrieve("What budget was approved for Kochi Perandoor canal in FY 2025-26?").retrieval_status == "success"

        # REL-T20: historical FY mismatch
        conn_old = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-FY20",
                    "text": "In FY 2020-21, Kochi approved Rs 12 crore for Perandoor canal drainage.",
                    "page_number": 1,
                    "document_id": "D-FY20",
                    "source_path": "FY20.pdf",
                    "score": 0.87,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "FY 2020-21 approved Rs 12 crore.", "source_chunk_id": "C-FY20"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-FY20", "text": "In FY 2020-21, Kochi approved Rs 12 crore for Perandoor canal drainage", "supports": True}],
                "sources": [{"id": "D-FY20", "title": "Budget FY20-21", "publication_date": "2020-04-01", "jurisdiction": "Kochi"}],
            },
        )
        ctx_old = _pipe(conn_old).retrieve("What budget was approved for Kochi Perandoor canal in FY 2025-26?")
        assert ctx_old.retrieval_status == "insufficient_evidence"
        assert "temporal_scope_mismatch" in ctx_old.evidence_coverage["diagnostic_reasons"]

        # REL-T21: current status query when source has unknown dates
        conn_unk = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-NODATE",
                    "text": "Pumping station gates along the canal are operating manually.",
                    "page_number": 2,
                    "document_id": "D-ND",
                    "source_path": "Notes.pdf",
                    "score": 0.84,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Pumping gates operate manually.", "source_chunk_id": "C-NODATE"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-NODATE", "text": "Pumping station gates along the canal are operating manually", "supports": True}],
                "sources": [{"id": "D-ND", "title": "Field Note"}],
            },
        )
        ctx_unk = _pipe(conn_unk).retrieve("What is the current operational status of the pumping station gates?")
        assert ctx_unk.retrieval_status == "insufficient_evidence"
        assert "requested_temporal_scope_not_established" in ctx_unk.evidence_coverage["diagnostic_reasons"]

    def test_rel_t22_requested_budget_with_no_financial_evidence(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-NOFIN",
                    "text": "Kochi Perandoor canal experiences severe monsoon waterlogging due to silt.",
                    "page_number": 3,
                    "document_id": "D-R",
                    "source_path": "Risk.pdf",
                    "score": 0.84,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Kochi Perandoor canal suffers waterlogging.", "source_chunk_id": "C-NOFIN"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-NOFIN", "text": "Kochi Perandoor canal experiences severe monsoon waterlogging", "supports": True}],
                "sources": [{"id": "D-R", "title": "Hazard Report", "jurisdiction": "Kochi"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal?")
        assert ctx.retrieval_status == "insufficient_evidence"
        assert "requested_financial_information_missing" in ctx.evidence_coverage["diagnostic_reasons"]


class TestGroupDPolicyAndInstitutionalApplicability:
    def test_rel_t23_relevant_policy_guidance(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-POL",
                    "text": "Coastal Regulation Zone (CRZ) notification prohibits unauthorized reclamation inside buffer zones.",
                    "page_number": 5,
                    "document_id": "D-CRZ",
                    "source_path": "CRZ.pdf",
                    "score": 0.85,
                }
            ],
            context_row={
                "entities": [{"id": "E-POL", "name": "crz notification", "labels": ["Policy"], "source_chunk_id": "C-POL"}],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "CRZ prohibits reclamation in buffer zones.", "source_chunk_id": "C-POL"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-POL", "text": "CRZ notification prohibits unauthorized reclamation", "supports": True}],
                "sources": [{"id": "D-CRZ", "title": "CRZ Rules", "jurisdiction": "India (National)"}],
            },
        )
        ctx = _pipe(conn).retrieve("Which CRZ policy rules restrict reclamation near coastal buffers?")
        assert ctx.retrieval_status == "success"

    def test_rel_t24_t25_t26_t27_policy_jurisdiction_national_approval_and_unknown(self) -> None:
        # REL-T24: different jurisdiction
        conn_diff = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-TX",
                    "text": "Texas Municipal Drainage Ordinance requires retention ponds in Houston subdivisions.",
                    "page_number": 2,
                    "document_id": "D-TX",
                    "source_path": "TexasRules.pdf",
                    "score": 0.82,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Houston requires retention ponds.", "source_chunk_id": "C-TX"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-TX", "text": "Texas Municipal Drainage Ordinance requires retention ponds", "supports": True}],
                "sources": [{"id": "D-TX", "title": "Texas Ordinance", "jurisdiction": "Texas"}],
            },
        )
        ctx_diff = _pipe(conn_diff).retrieve("Which drainage policies regulate developments in Kochi?")
        assert ctx_diff.retrieval_status == "insufficient_evidence"
        assert "geographic_scope_mismatch" in ctx_diff.evidence_coverage["diagnostic_reasons"]

        # REL-T25: national policy applicable within municipality
        conn_nat = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-NAT",
                    "text": "National Disaster Management Authority policy mandates municipal stormwater planning across Indian cities.",
                    "page_number": 8,
                    "document_id": "D-NAT",
                    "source_path": "NDMA.pdf",
                    "score": 0.83,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "NDMA mandates municipal stormwater planning.", "source_chunk_id": "C-NAT"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-NAT", "text": "National Disaster Management Authority policy mandates municipal stormwater planning", "supports": True}],
                "sources": [{"id": "D-NAT", "title": "NDMA Policy", "jurisdiction": "India (National)"}],
            },
        )
        assert _pipe(conn_nat).retrieve("Which disaster policies regulate stormwater planning in Kochi?").retrieval_status == "success"

        # REL-T26: policy obligation without project approval
        conn_pol_only = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-EIA",
                    "text": "CRZ guidelines mandate environmental clearance prior to major canal dredging works.",
                    "page_number": 4,
                    "document_id": "D-EIA",
                    "source_path": "CRZ_EIA.pdf",
                    "score": 0.84,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "CRZ requires environmental clearance.", "source_chunk_id": "C-EIA"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-EIA", "text": "CRZ guidelines mandate environmental clearance", "supports": True}],
                "sources": [{"id": "D-EIA", "title": "CRZ Guidelines", "jurisdiction": "India (National)"}],
            },
        )
        ctx_pol = _pipe(conn_pol_only).retrieve("Has approval been granted for the canal project under CRZ policy?")
        assert ctx_pol.retrieval_status == "insufficient_evidence"
        assert "policy_obligation_does_not_establish_project_approval" in ctx_pol.evidence_coverage["diagnostic_reasons"]

        # REL-T27: unknown policy applicability (missing jurisdiction & vague generic text)
        conn_unk_pol = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-UNK",
                    "text": "Section 4 outlines administrative permitting procedures for public works.",
                    "page_number": 1,
                    "document_id": "D-UNK",
                    "source_path": "UnknownPolicy.pdf",
                    "score": 0.81,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Section 4 outlines permitting.", "source_chunk_id": "C-UNK"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-UNK", "text": "Section 4 outlines administrative permitting", "supports": True}],
                "sources": [{"id": "D-UNK", "title": "Permitting Memo"}],
            },
        )
        ctx_unk = _pipe(conn_unk_pol).retrieve("Which policy rules regulate this permit?")
        assert ctx_unk.retrieval_status == "insufficient_evidence"
        assert "unknown_policy_applicability" in ctx_unk.evidence_coverage["diagnostic_reasons"]


class TestGroupECoverageAndIntegrity:
    def test_rel_t28_t29_complete_and_partial_multipart_coverage(self) -> None:
        query = "What is the condition of storm drains in Ernakulam and what budget is approved for repairs?"
        # Partial: infra covered, financial missing
        conn_partial = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-INF",
                    "text": "Inspection shows storm drains in Ernakulam suffer severe silt blockage.",
                    "page_number": 5,
                    "document_id": "D-INF",
                    "source_path": "Survey.pdf",
                    "score": 0.85,
                }
            ],
            context_row={
                "entities": [{"id": "E-DRAIN", "name": "storm drains", "source_chunk_id": "C-INF"}],
                "relationships": [],
                "claims": [{"id": "CLM-I", "statement": "Ernakulam storm drains have silt blockage.", "source_chunk_id": "C-INF"}],
                "evidence": [{"id": "EV-I", "claim_id": "CLM-I", "chunk_id": "C-INF", "text": "storm drains in Ernakulam suffer severe silt blockage", "supports": True}],
                "sources": [{"id": "D-INF", "title": "Survey", "jurisdiction": "Ernakulam"}],
            },
        )
        ctx_p = _pipe(conn_partial).retrieve(query)
        assert ctx_p.retrieval_status == "insufficient_evidence"
        assert ctx_p.evidence_coverage["coverage_status"] == "partial"
        assert "EV-I" in ctx_p.evidence_coverage["applicable_evidence_ids"]
        assert "financial_scope:approved_allocation" in ctx_p.evidence_coverage["missing_requirements"]

        # Complete: both infra condition AND approved budget covered
        conn_full = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-INF",
                    "text": "Inspection shows storm drains in Ernakulam suffer severe silt blockage.",
                    "page_number": 5,
                    "document_id": "D-INF",
                    "source_path": "Survey.pdf",
                    "score": 0.86,
                },
                {
                    "chunk_id": "C-FIN",
                    "text": "Ernakulam approved Rs 8 crore budget for storm drain repair and desilting.",
                    "page_number": 2,
                    "document_id": "D-FIN",
                    "source_path": "Budget.pdf",
                    "score": 0.84,
                },
            ],
            context_row={
                "entities": [{"id": "E-DRAIN", "name": "storm drains", "source_chunk_id": "C-INF"}],
                "relationships": [],
                "claims": [
                    {"id": "CLM-I", "statement": "Ernakulam storm drains have silt blockage.", "source_chunk_id": "C-INF"},
                    {"id": "CLM-F", "statement": "Ernakulam approved Rs 8 crore for repair.", "source_chunk_id": "C-FIN"},
                ],
                "evidence": [
                    {"id": "EV-I", "claim_id": "CLM-I", "chunk_id": "C-INF", "text": "storm drains in Ernakulam suffer severe silt blockage", "supports": True},
                    {"id": "EV-F", "claim_id": "CLM-F", "chunk_id": "C-FIN", "text": "Ernakulam approved Rs 8 crore budget for storm drain repair", "supports": True},
                ],
                "sources": [{"id": "D-INF", "title": "Survey", "jurisdiction": "Ernakulam"}, {"id": "D-FIN", "title": "Budget", "jurisdiction": "Ernakulam"}],
            },
        )
        ctx_f = _pipe(conn_full).retrieve(query)
        assert ctx_f.retrieval_status == "success"
        assert set(ctx_f.evidence_coverage["applicable_evidence_ids"]) == {"EV-I", "EV-F"}

    def test_rel_t30_text_only_evidence_usable_without_graph_claims(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-TXT",
                    "text": "Detention basins temporarily store peak urban stormwater runoff and release water slowly into drains.",
                    "page_number": 8,
                    "document_id": "D-T",
                    "source_path": "Guide.pdf",
                    "score": 0.83,
                }
            ],
            keyword_rows=[
                {
                    "chunk_id": "C-TXT",
                    "text": "Detention basins temporarily store peak urban stormwater runoff and release water slowly into drains.",
                    "page_number": 8,
                    "document_id": "D-T",
                    "source_path": "Guide.pdf",
                    "score": 2.2,
                }
            ],
            context_row=None,
        )
        ctx = _pipe(conn).retrieve("How do detention basins reduce peak urban stormwater runoff?")
        assert ctx.retrieval_status == "success"
        assert ctx.evidence_coverage["evidence_basis"] == "chunk_text_only"
        assert "C-TXT" in ctx.evidence_coverage["applicable_chunk_ids"]

    def test_rel_t31_t32_t33_multievidence_conflicts_and_missing_nonessential_metadata(self) -> None:
        # REL-T31 & T32 & T33 combined: 2 documents with conflicting amounts & polarity, source missing publication_date
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-A",
                    "text": "Kochi Perandoor canal drainage approved Rs 42 crore allocation in civic budget.",
                    "page_number": 2,
                    "document_id": "D-A",
                    "source_path": "DocA.pdf",
                    "score": 0.88,
                },
                {
                    "chunk_id": "C-B",
                    "text": "Audit annex notes Kochi Perandoor canal drainage sanctioned Rs 15 crore allocation instead.",
                    "page_number": 5,
                    "document_id": "D-B",
                    "source_path": "DocB.pdf",
                    "score": 0.86,
                },
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "CLM-M", "statement": "Kochi Perandoor canal drainage budget allocation record.", "source_chunk_id": "C-A"}],
                "evidence": [
                    {"id": "EV-1", "claim_id": "CLM-M", "chunk_id": "C-A", "text": "Kochi Perandoor canal drainage approved Rs 42 crore allocation", "supports": True},
                    {"id": "EV-2", "claim_id": "CLM-M", "chunk_id": "C-B", "text": "Kochi Perandoor canal drainage sanctioned Rs 15 crore allocation", "supports": False},
                ],
                "claim_evidence_links": [
                    {"claim_id": "CLM-M", "evidence_id": "EV-1"},
                    {"claim_id": "CLM-M", "evidence_id": "EV-2"},
                ],
                "sources": [{"id": "D-A", "title": "DocA"}, {"id": "D-B", "title": "DocB"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal drainage?")
        # Both conflicting records preserved per R1.1; R1.3 flags conflict explicitly without majority voting
        assert [e["id"] for e in ctx.evidence] == ["EV-1", "EV-2"]
        assert ctx.evidence_coverage["potential_conflict_detected"] is True
        assert ctx.evidence_coverage["coverage_status"] == "conflicting_evidence"

    def test_rel_t34_budget_limited_context_excludes_omitted_from_coverage(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-INFRA",
                    "text": "Kochi Perandoor canal drains require desilting along 4 km.",
                    "page_number": 1,
                    "document_id": "D-1",
                    "source_path": "D1.pdf",
                    "score": 0.92,
                },
                {
                    "chunk_id": "C-BUD",
                    "text": "Fiscal annex notes Rs 42 crore allocation.",
                    "page_number": 2,
                    "document_id": "D-2",
                    "source_path": "D2.pdf",
                    "score": 0.72,
                },
            ],
            keyword_rows=[
                {
                    "chunk_id": "C-INFRA",
                    "text": "Kochi Perandoor canal drains require desilting along 4 km.",
                    "page_number": 1,
                    "document_id": "D-1",
                    "source_path": "D1.pdf",
                    "score": 3.5,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [
                    {"id": "CLM-1", "statement": "Kochi Perandoor canal drainage requires desilting.", "source_chunk_id": "C-INFRA"},
                    {"id": "CLM-2", "statement": "Fiscal annex item.", "source_chunk_id": "C-BUD"},
                ],
                "evidence": [
                    {"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-INFRA", "text": "Kochi Perandoor canal drains require desilting", "supports": True},
                    {"id": "EV-2", "claim_id": "CLM-2", "chunk_id": "C-BUD", "text": "Kochi approved Rs 42 crore for Perandoor canal drainage", "supports": True},
                ],
                "sources": [{"id": "D-1", "title": "D1", "jurisdiction": "Kochi"}, {"id": "D-2", "title": "D2", "jurisdiction": "Kochi"}],
            },
        )
        # Budget limits retain EV-1 only and omit EV-2
        ctx = _pipe(conn, context_max_evidence=1, context_max_claims=1).retrieve(
            "What budget allocations are approved for Kochi Perandoor canal drainage?"
        )
        assert ctx.context_metadata["evidence_truncated"] is True
        assert ctx.context_metadata["omitted_evidence_ids"] == ["EV-2"]
        assert "EV-2" not in ctx.evidence_coverage["applicable_evidence_ids"]
        assert "evidence_omitted_under_context_limits" in ctx.evidence_coverage["diagnostic_reasons"]

    def test_rel_t35_quarantined_evidence_identity_conflict_not_counted(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-Q",
                    "text": "Kochi flood preparedness notice.",
                    "page_number": 1,
                    "document_id": "D-Q",
                    "source_path": "DQ.pdf",
                    "score": 0.85,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "CLM-Q", "statement": "Quarantined budget claim.", "source_chunk_id": "C-Q"}],
                "evidence": [
                    {"id": "EV-CONF", "claim_id": "CLM-Q", "chunk_id": "C-Q", "document_id": "D-1", "text": "Kochi approved Rs 42 crore.", "supports": True},
                    {"id": "EV-CONF", "claim_id": "CLM-Q", "chunk_id": "C-Q", "document_id": "D-2", "text": "Tampered contradictory string.", "supports": False},
                ],
                "sources": [{"id": "D-Q", "title": "DQ", "jurisdiction": "Kochi"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal drainage?")
        assert ctx.context_metadata["conflicting_evidence_ids"] == ["EV-CONF"]
        assert "EV-CONF" not in ctx.evidence_coverage["applicable_evidence_ids"]
        assert "evidence_identity_conflict_quarantined" in ctx.evidence_coverage["diagnostic_reasons"]
        assert ctx.retrieval_status == "insufficient_evidence"


class TestGroupFRuntimeIntegrationAndDeterminism:
    def test_rel_t36_t37_t38_empty_degraded_and_db_unavailable(self) -> None:
        # REL-T36: empty successful
        empty_ctx = _pipe(_IsoConn()).retrieve("flash floods")
        assert empty_ctx.retrieval_status == "no_relevant_context"
        assert empty_ctx.evidence_coverage["coverage_status"] == "no_relevant_candidates"

        # REL-T37: one unavailable component, other channel succeeds
        deg_conn = _IsoConn(
            fail_vector=True,
            keyword_rows=[
                {
                    "chunk_id": "C-KW",
                    "text": "Storm drains prevent flash floods.",
                    "page_number": 4,
                    "document_id": "D1",
                    "source_path": "F.pdf",
                    "score": 2.0,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Storm drains prevent flash floods.", "source_chunk_id": "C-KW"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-KW", "text": "Storm drains prevent flash floods.", "supports": True}],
                "sources": [{"id": "D1", "title": "F"}],
            },
        )
        deg_ctx = _pipe(deg_conn).retrieve("storm drains flash floods")
        assert deg_ctx.retrieval_status == "success"
        assert deg_ctx.evidence_coverage["component_degraded"] is True

        # REL-T38: DB unavailable
        down_ctx = _pipe(_IsoConn(fail_all_db=True)).retrieve("flash floods")
        assert down_ctx.retrieval_status == "database_unavailable"
        assert down_ctx.evidence_coverage["coverage_status"] == "unavailable_database"

    def test_rel_t39_deterministic_assessment_under_permutations(self) -> None:
        ev_items = [
            {"id": "E1", "claim_id": "C1", "chunk_id": "C-1", "text": "Kochi approved Rs 42 crore allocation for Perandoor canal drainage.", "supports": True},
            {"id": "E2", "claim_id": "C1", "chunk_id": "C-1", "text": "Perandoor canal drainage capacity study.", "supports": True},
        ]
        sigs = []
        for perm in permutations(ev_items):
            conn = _IsoConn(
                vector_rows=[
                    {
                        "chunk_id": "C-1",
                        "text": "Kochi approved Rs 42 crore allocation for Perandoor canal drainage. Perandoor canal drainage capacity study.",
                        "page_number": 1,
                        "document_id": "D1",
                        "source_path": "D1.pdf",
                        "score": 0.88,
                    }
                ],
                context_row={
                    "entities": [],
                    "relationships": [],
                    "claims": [{"id": "C1", "statement": "Kochi approved Rs 42 crore for Perandoor canal.", "source_chunk_id": "C-1"}],
                    "evidence": list(perm),
                    "claim_evidence_links": [{"claim_id": "C1", "evidence_id": e["id"]} for e in perm],
                    "sources": [{"id": "D1", "title": "Budget", "jurisdiction": "Kochi"}],
                },
            )
            ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal drainage?")
            sigs.append((ctx.retrieval_status, ctx.evidence_coverage["coverage_status"], tuple(ctx.evidence_coverage["applicable_evidence_ids"])))
        assert len(set(sigs)) == 1

    def test_rel_t40_t41_api_serialization_and_frontend_compatibility(self, monkeypatch: pytest.MonkeyPatch) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "DOC-FLOODS-P10-C0017",
                    "text": "Flood insurance from NFIP helps families recover.",
                    "page_number": 10,
                    "document_id": "DOC-FLOODS",
                    "source_path": "Floods.pdf",
                    "score": 0.635,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Flood insurance helps families.", "source_chunk_id": "DOC-FLOODS-P10-C0017"}],
                "evidence": [{"id": "EVD-1", "claim_id": "CLM-1", "chunk_id": "DOC-FLOODS-P10-C0017", "text": "Flood insurance from NFIP helps families", "supports": True}],
                "sources": [{"id": "DOC-FLOODS", "title": "Floods", "jurisdiction": "United States"}],
            },
        )
        monkeypatch.setattr(DatabaseLifecycleManager, "startup", lambda self, verify=True: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "health", lambda self, **kw: conn.check_health(**kw))
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: conn.close())

        app = create_app(settings=_make_settings(), embedder=_DummyEmbedder())
        with TestClient(app) as client:
            resp = client.post(
                "/api/v1/retrieval/search",
                json={"query": "What budget allocations are approved for Kochi Perandoor canal drainage?", "top_k": 5},
            )
            assert resp.status_code == 200
            body = resp.json()
            assert body["retrieval_status"] == "insufficient_evidence"
            assert body["evidence_coverage"]["contract_version"] == APPLICABILITY_CONTRACT_VERSION
            assert body["score_calibration"] == "uncalibrated_heuristic_fusion"

        ts_text = pathlib.Path(r"D:\Project_new\Project\frontend\src\types\oracleApi.ts").read_text(encoding="utf-8")
        for req_key in ("retrieval_status", "chunks", "evidence", "claims", "warnings", "limitations", "score_calibration"):
            assert req_key in ts_text

    def test_rel_t42_r1_1_and_r1_2_preservation(self) -> None:
        from tests.test_iss006_multi_evidence import TestISS006MultiEvidenceScenarios
        from tests.test_iss007a_scoring import TestISS007AScoringAndNormalization

        TestISS006MultiEvidenceScenarios().test_evid_t05_evidence_from_multiple_documents()
        TestISS007AScoringAndNormalization().test_fuse_t38_independent_numerical_reference_calculation()

    def test_rel_t43_t44_counterfactual_unseen_city_and_paraphrases(self) -> None:
        # Counterfactual swap holding unseen city query fixed: inadequate -> applicable -> inadequate
        query = "What funding has been sanctioned for Madurai Vaigai canal dredging?"
        paraphrase = "Are approved budget funds allocated for Madurai Vaigai canal dredging?"

        bad_conn = _IsoConn(
            vector_rows=[{"chunk_id": "C-BAD", "text": "National flood awareness brochures explain emergency kits.", "page_number": 1, "document_id": "D1", "source_path": "B.pdf", "score": 0.72}],
            context_row={"entities": [], "relationships": [], "claims": [{"id": "C1", "statement": "Brochure explains emergency kits.", "source_chunk_id": "C-BAD"}], "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-BAD", "text": "National flood awareness brochures explain emergency kits.", "supports": True}], "sources": [{"id": "D1", "title": "Brochure", "jurisdiction": "United States"}]},
        )
        good_conn = _IsoConn(
            vector_rows=[{"chunk_id": "C-GOOD", "text": "Madurai Corporation sanctioned Rs 14 crore budget allocation for Vaigai canal dredging.", "page_number": 2, "document_id": "D2", "source_path": "M.pdf", "score": 0.87}],
            context_row={"entities": [], "relationships": [], "claims": [{"id": "C1", "statement": "Madurai sanctioned Rs 14 crore for Vaigai canal dredging.", "source_chunk_id": "C-GOOD"}], "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-GOOD", "text": "Madurai Corporation sanctioned Rs 14 crore budget allocation for Vaigai canal dredging", "supports": True}], "sources": [{"id": "D2", "title": "Madurai Budget", "jurisdiction": "Madurai"}]},
        )
        for q in (query, paraphrase):
            assert _pipe(bad_conn).retrieve(q).retrieval_status == "insufficient_evidence"
            assert _pipe(good_conn).retrieve(q).retrieval_status == "success"
            assert _pipe(bad_conn).retrieve(q).retrieval_status == "insufficient_evidence"

    def test_rel_t45_adversarial_cooccurrence_and_epistemic_limits(self) -> None:
        conn = _IsoConn(
            vector_rows=[
                {
                    "chunk_id": "C-ADV",
                    "text": (
                        "Although Kochi and Perandoor canal appear in this storm notice annex, "
                        "no approved budget allocation exists for any canal drainage project. "
                        "Separate municipal road paving received Rs 5 crore."
                    ),
                    "page_number": 9,
                    "document_id": "D-ADV",
                    "source_path": "Adversarial.pdf",
                    "score": 0.86,
                }
            ],
            context_row={
                "entities": [],
                "relationships": [],
                "claims": [{"id": "C1", "statement": "Storm notice mentions Kochi Perandoor canal without approved budget.", "source_chunk_id": "C-ADV"}],
                "evidence": [{"id": "E1", "claim_id": "C1", "chunk_id": "C-ADV", "text": "no approved budget allocation exists for any canal drainage project", "supports": True}],
                "sources": [{"id": "D-ADV", "title": "Storm Notice", "jurisdiction": "Kochi"}],
            },
        )
        ctx = _pipe(conn).retrieve("What budget allocations are approved for Kochi Perandoor canal drainage?")
        assert ctx.retrieval_status == "insufficient_evidence"
        # Epistemic limits must explicitly disclaim semantic entailment & calibrated probability
        joined_limits = " ".join(ctx.evidence_coverage["epistemic_limitations"]).lower()
        assert "semantic entailment" in joined_limits
        assert "calibrated probabilities" in joined_limits


def evaluate_controlled_fp_fn() -> dict[str, Any]:
    """Run controlled FP/FN evaluation suite with separate ground-truth expectations."""
    cases = [
        # (case_id, expected_status, query, vector_text, source_meta, claims, evidence)
        ("EVAL-01-FP-FEMA", "insufficient_evidence", "What budget allocations are approved for Kochi Perandoor canal drainage?", "Flood insurance from NFIP helps families recover.", {"id": "D1", "title": "Floods", "jurisdiction": "United States"}, [{"id": "C1", "statement": "NFIP aid", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "NFIP helps families", "supports": True}]),
        ("EVAL-02-FP-PROP", "insufficient_evidence", "What budget is approved for Surat Tapi embankment?", "The draft recommends proposed Rs 30 crore for Surat Tapi embankment.", {"id": "D2", "title": "Draft", "jurisdiction": "Surat"}, [{"id": "C1", "statement": "Draft recommends Rs 30 crore.", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "proposed Rs 30 crore for Surat Tapi embankment", "supports": True}]),
        ("EVAL-03-FP-EST", "insufficient_evidence", "Has funding been approved for Coimbatore Noyyal canal?", "Estimated cost of Coimbatore Noyyal canal is Rs 11 crore.", {"id": "D3", "title": "DPR", "jurisdiction": "Coimbatore"}, [{"id": "C1", "statement": "Estimate Rs 11 crore", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "Estimated cost of Coimbatore Noyyal canal", "supports": True}]),
        ("EVAL-04-FP-HIST", "insufficient_evidence", "What drainage allocation was approved for Kochi in FY 2025-26?", "In FY 2019-20, Kochi approved Rs 7 crore for Perandoor canal.", {"id": "D4", "title": "Old", "jurisdiction": "Kochi", "publication_date": "2019-05-01"}, [{"id": "C1", "statement": "FY 2019-20 Rs 7 crore", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "In FY 2019-20, Kochi approved Rs 7 crore", "supports": True}]),
        ("EVAL-05-FP-OTHER-PROJ", "insufficient_evidence", "What budget is approved for Kochi Perandoor canal?", "Kochi approved Rs 25 crore for Vyttila mobility hub.", {"id": "D5", "title": "Hub", "jurisdiction": "Kochi"}, [{"id": "C1", "statement": "Vyttila Rs 25 crore", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "Kochi approved Rs 25 crore for Vyttila mobility hub", "supports": True}]),
        ("EVAL-06-FP-POL-ONLY", "insufficient_evidence", "Has project clearance been approved under CRZ policy?", "CRZ guidelines regulate coastal construction setbacks.", {"id": "D6", "title": "CRZ", "jurisdiction": "India"}, [{"id": "C1", "statement": "CRZ setbacks", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "CRZ guidelines regulate coastal setbacks", "supports": True}]),
        ("EVAL-07-FN-GEN", "success", "How do permeable pavements reduce urban flooding?", "Permeable pavements absorb stormwater runoff and reduce surface ponding.", {"id": "D7", "title": "Guide"}, [{"id": "C1", "statement": "Permeable pavements absorb runoff", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "Permeable pavements absorb stormwater runoff", "supports": True}]),
        ("EVAL-08-FN-NAT", "success", "What flood preparedness guidelines apply in Kochi?", "NDMA national guidelines advise early warning and drain cleaning across municipalities.", {"id": "D8", "title": "NDMA", "jurisdiction": "India (National)"}, [{"id": "C1", "statement": "NDMA guidelines", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "NDMA national guidelines advise drain cleaning", "supports": True}]),
        ("EVAL-09-FN-TEXTONLY", "success", "How do floodwalls protect substations?", "Reinforced floodwalls keep surge water outside electrical substations.", {"id": "D9", "title": "Tech"}, [], []),
        ("EVAL-10-FN-POS", "success", "What funding is approved for Patna Kankarbagh drainage?", "Patna Municipal Corporation sanctioned Rs 31 crore budget for Kankarbagh drainage.", {"id": "D10", "title": "Patna", "jurisdiction": "Patna"}, [{"id": "C1", "statement": "Patna sanctioned Rs 31 crore for Kankarbagh drainage.", "source_chunk_id": "K1"}], [{"id": "E1", "claim_id": "C1", "chunk_id": "K1", "text": "Patna Municipal Corporation sanctioned Rs 31 crore budget for Kankarbagh drainage.", "supports": True}]),
    ]

    fp = 0
    fn = 0
    correct = 0
    details = []
    for cid, expected, q, text, smeta, cls, evs in cases:
        conn = _IsoConn(
            vector_rows=[{"chunk_id": "K1", "text": text, "page_number": 1, "document_id": smeta["id"], "source_path": "Eval.pdf", "score": 0.84}],
            context_row={"entities": [], "relationships": [], "claims": cls, "evidence": evs, "sources": [smeta]} if cls else None,
        )
        ctx = _pipe(conn).retrieve(q)
        actual = ctx.retrieval_status
        ok = actual == expected
        if ok:
            correct += 1
        elif expected == "insufficient_evidence" and actual == "success":
            fp += 1
        elif expected == "success" and actual != "success":
            fn += 1
        details.append({"case_id": cid, "expected": expected, "actual": actual, "correct": ok})

    return {"total": len(cases), "correct": correct, "false_positives": fp, "false_negatives": fn, "details": details}


def test_controlled_fp_fn_evaluation_zero_errors() -> None:
    report = evaluate_controlled_fp_fn()
    assert report["total"] == 10
    assert report["false_positives"] == 0
    assert report["false_negatives"] == 0
    assert report["correct"] == 10
