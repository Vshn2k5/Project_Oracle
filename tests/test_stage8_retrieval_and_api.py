"""
Unit & API contract tests for Stage 8 GraphRAG Retrieval & FastAPI Backend.

Runs completely offline using mocked Neo4j connections and deterministic
embedding stubs (no AuraDB calls, no GPU, no Qwen/LLM required).
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from neo4j.exceptions import ServiceUnavailable
import pytest

from src.api.main import create_app
from src.config.settings import ConfigurationError, Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import DatabaseLifecycleManager
from src.retrieval.context_builder import ContextBuilder
from src.retrieval.entity_resolver import EntityCatalogEntry, EntityResolver
from src.retrieval.graph_retriever import GraphRetriever
from src.retrieval.pipeline import RetrievalPipeline
from src.retrieval.query_analyzer import QueryAnalyzer


class _FakeEmbedder(EmbeddingModel):
    def __init__(self, fail: bool = False) -> None:
        self._fail = fail

    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        if not text.strip():
            raise ValueError("Input text cannot be empty.")
        if self._fail:
            raise RuntimeError("embedder unavailable")
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]


class _FakeNeo4jConn:
    """In-memory mock Neo4jConnection handling read_session/session cleanly."""

    def __init__(
        self,
        *,
        vector_rows: list[dict[str, Any]] | None = None,
        keyword_rows: list[dict[str, Any]] | None = None,
        graph_rows: list[dict[str, Any]] | None = None,
        context_row: dict[str, Any] | None = None,
        evidence_row: dict[str, Any] | None = None,
        documents_rows: list[dict[str, Any]] | None = None,
        fail_vector: bool = False,
        fail_all_db: bool = False,
        db_ready: bool = True,
    ) -> None:
        self.vector_rows = vector_rows if vector_rows is not None else []
        self.keyword_rows = keyword_rows if keyword_rows is not None else []
        self.graph_rows = graph_rows if graph_rows is not None else []
        self.context_row = context_row
        self.evidence_row = evidence_row
        self.documents_rows = documents_rows if documents_rows is not None else []
        self.fail_vector = fail_vector
        self.fail_all_db = fail_all_db
        self.db_ready = db_ready
        self.catalog_queries = 0
        self.closed = False

    @property
    def is_closed(self) -> bool:
        return self.closed

    @property
    def database(self) -> str:
        return "d6cee752"

    def verify_connectivity(self) -> None:
        if self.fail_all_db:
            raise ServiceUnavailable("Simulated Neo4j outage with top-secret-pass")

    def check_health(self, *, database=None, verify_schema_indexes: bool = True):
        from src.knowledge_graph.connection import DatabaseFailureCategory, DatabaseHealthStatus

        if self.fail_all_db:
            return DatabaseHealthStatus(
                connected=False,
                ready=False,
                database="d6cee752",
                uri_scheme="neo4j+s",
                latency_ms=12.0,
                failure_category=DatabaseFailureCategory.CONNECTION_REFUSED_OR_STOPPED,
                message="Database unreachable (secret redacted)",
            )
        return DatabaseHealthStatus(
            connected=True,
            ready=self.db_ready,
            database="d6cee752",
            uri_scheme="neo4j+s",
            latency_ms=15.0,
            server_agent="Neo4j/5.27-aura",
            vector_index_present=self.db_ready,
            vector_index_state="ONLINE" if self.db_ready else None,
            fulltext_index_present=self.db_ready,
            message="ready" if self.db_ready else "missing index",
        )

    def close(self) -> None:
        self.closed = True

    @contextmanager
    def read_session(self, *, database: str | None = None):
        conn = self

        class _Tx:
            def run(self, cypher: str, **params: Any):
                if conn.fail_all_db:
                    raise ServiceUnavailable("DB down")

                class _Result:
                    def __init__(self, rows: list[dict[str, Any]]) -> None:
                        self._rows = rows

                    def data(self):
                        return list(self._rows)

                    def single(self):
                        return self._rows[0] if self._rows else None

                    def __iter__(self):
                        return iter(self._rows)

                if "OPTIONAL MATCH (c:Chunk)-[:MENTIONS]->(e)" in cypher:
                    conn.catalog_queries += 1
                    return _Result(
                        [
                            {"id": "ENT-FLOOD", "labels": ["Risk"], "name": "flash floods", "mention_count": 3},
                            {"id": "ENT-DRAIN", "labels": ["Infrastructure"], "name": "storm drains", "mention_count": 1},
                        ]
                    )
                if "db.index.vector.queryNodes" in cypher:
                    if conn.fail_vector:
                        raise ServiceUnavailable("Vector index error")
                    return _Result(conn.vector_rows)
                if "db.index.fulltext.queryNodes" in cypher:
                    return _Result(conn.keyword_rows)
                if "specificity_score" in cypher:
                    return _Result(conn.graph_rows)
                if "collect(DISTINCT entity) AS entities" in cypher:
                    return _Result([conn.context_row] if conn.context_row else [])
                if "MATCH (ev:Evidence {id: $evidence_id})" in cypher:
                    return _Result([conn.evidence_row] if conn.evidence_row else [])
                if "MATCH (d:Document)" in cypher:
                    return _Result(conn.documents_rows)
                if "MATCH (n)" in cypher and "RETURN n.id AS id" in cypher:
                    return _Result([{"id": "ENT-DRAIN", "labels": ["Infrastructure"], "properties": {"name": "storm drains"}}])
                if "MATCH (a)-[r]->(b)" in cypher:
                    return _Result([])
                return _Result([])

        class _Sess:
            def execute_read(self, fn, *args, **kwargs):
                return fn(_Tx(), *args, **kwargs)

        yield _Sess()

    @contextmanager
    def session(self, *, database: str | None = None):
        with self.read_session(database=database) as s:
            yield s


def _make_settings(**overrides: Any) -> Settings:
    base = {
        "neo4j_uri": "neo4j+s://mock.databases.neo4j.io",
        "neo4j_username": "neo4j",
        "neo4j_password": "very-secret-test-password",
        "neo4j_database": "d6cee752",
        "vector_score_threshold": 0.62,
        "keyword_score_threshold": 0.60,
        "api_cors_origins": "http://localhost:5173",
    }
    base.update(overrides)
    return Settings(**base)


class TestAutomaticEntityResolution:
    def test_ttl_cache_prevents_repeated_catalog_queries_and_invalidates(self) -> None:
        conn = _FakeNeo4jConn()
        resolver = EntityResolver(conn, ttl_seconds=300.0)  # type: ignore[arg-type]

        res1 = resolver.resolve("Why do flash floods overwhelm storm drain systems?")
        assert conn.catalog_queries == 1
        assert "flash floods" in res1.resolved_names
        assert "storm drains" in res1.resolved_names  # singular 'storm drain' matched plural catalog

        res2 = resolver.resolve("Are storm drains blocked?")
        assert conn.catalog_queries == 1  # cached!
        assert res2.cache_hit is True
        assert res2.resolved_names == ("storm drains",)

        resolver.invalidate()
        resolver.resolve("flash floods risk")
        assert conn.catalog_queries == 2  # refreshed after invalidation!

    def test_whole_word_and_ambiguous_entity_preservation(self) -> None:
        catalog = [
            EntityCatalogEntry("ENT-DAM", "Infrastructure", "dam", "dam", mention_count=1),
            EntityCatalogEntry("ENT-PUMP-Z1", "Infrastructure", "Main Pump Station", "main pump station", mention_count=1),
            EntityCatalogEntry("ENT-PUMP-PROJ", "Project", "main pump station", "main pump station", mention_count=1),
        ]
        resolver = EntityResolver(None, static_catalog=catalog)

        # Must NOT false-match 'dam' inside 'damage'
        res_no_dam = resolver.resolve("Flood damage assessment")
        assert res_no_dam.resolved_names == ()

        # Must preserve both ambiguous candidates sharing 'main pump station'
        res_amb = resolver.resolve("Inspect main pump station status")
        assert len(res_amb.ambiguous_entities) == 1
        assert len(res_amb.resolved_entities) == 2
        assert {e["entity_id"] for e in res_amb.resolved_entities} == {"ENT-PUMP-Z1", "ENT-PUMP-PROJ"}


class TestRelevanceFilteringAndContextBuilder:
    def test_pipeline_rejects_low_vector_distractor_and_empty_query(self) -> None:
        low_vec_row = {
            "chunk_id": "DOC-1-P10-C0017",
            "text": "Community flood preparedness guide.",
            "page_number": 10,
            "document_id": "DOC-1",
            "source_path": "Floods.pdf",
            "source_title": "Floods",
            "source_origin": "pdf_fixture_controlled",
            "score": 0.4967,  # Below 0.62 threshold
        }
        conn = _FakeNeo4jConn(vector_rows=[low_vec_row], keyword_rows=[], graph_rows=[])
        pipe = RetrievalPipeline(conn, _make_settings(), embedder=_FakeEmbedder())  # type: ignore[arg-type]

        ood = pipe.retrieve("Classical violin symphony orchestra concert", top_k=5)
        assert ood.retrieval_status == "no_relevant_context"
        assert ood.chunks == ()
        assert ood.evidence == ()
        assert any("threshold" in w.lower() for w in ood.warnings)

        blank = pipe.retrieve("   ", top_k=5)
        assert blank.retrieval_status == "no_relevant_context"
        assert blank.chunks == ()

    def test_preserves_keyword_or_graph_hits_when_vector_below_threshold(self) -> None:
        low_vec_row = {
            "chunk_id": "DOC-1-P04-C0006",
            "text": "Storm drains become overwhelmed during heavy rainfall.",
            "page_number": 4,
            "document_id": "DOC-1",
            "source_path": "Floods.pdf",
            "score": 0.55,  # filtered out
        }
        good_kw_row = {
            "chunk_id": "DOC-1-P04-C0006",
            "text": "Storm drains become overwhelmed during heavy rainfall.",
            "page_number": 4,
            "document_id": "DOC-1",
            "source_path": "Floods.pdf",
            "score": 2.1,  # above 0.60 keyword threshold
        }
        ctx_row = {
            "entities": [{"id": "ENT-DRAIN", "name": "storm drains", "labels": ["Infrastructure"], "source_chunk_id": "DOC-1-P04-C0006"}],
            "relationships": [],
            "claims": [{"id": "CLM-1", "statement": "Storm drains get overwhelmed.", "subject_entity_id": "ENT-DRAIN", "source_chunk_id": "DOC-1-P04-C0006"}],
            "evidence": [{"id": "EVD-1", "claim_id": "CLM-1", "chunk_id": "DOC-1-P04-C0006", "text": "Storm drains become overwhelmed", "supports": True}],
            "sources": [{"id": "DOC-1", "title": "Floods"}],
        }
        conn = _FakeNeo4jConn(vector_rows=[low_vec_row], keyword_rows=[good_kw_row], context_row=ctx_row)
        pipe = RetrievalPipeline(conn, _make_settings(), embedder=_FakeEmbedder())  # type: ignore[arg-type]

        res = pipe.retrieve("storm drains heavy rainfall", top_k=5)
        assert res.retrieval_status == "success"
        assert len(res.chunks) == 1
        assert "keyword" in res.chunks[0].retrieval_sources
        assert "vector" not in res.chunks[0].retrieval_sources
        assert res.evidence[0]["evidence_span"] == [0, 31]

    def test_context_builder_filters_unlinked_claims_and_enforces_limits(self) -> None:
        conn = _FakeNeo4jConn(
            context_row={
                "entities": [
                    {"id": "ENT-1", "name": "storm drains", "source_chunk_id": "C1"},
                    {"id": "ENT-2", "name": "roads", "source_chunk_id": "C1"},
                    {"id": "ENT-3", "name": "extra", "source_chunk_id": "C1"},
                ],
                "relationships": [],
                "claims": [
                    {"id": "CLM-LINKED", "statement": "Storm drains overflow.", "subject_entity_id": "ENT-1", "source_chunk_id": "C1"},
                    {"id": "CLM-ORPHAN", "statement": "Orphan claim without evidence.", "subject_entity_id": "ENT-2", "source_chunk_id": "C1"},
                ],
                "evidence": [
                    {"id": "EVD-1", "claim_id": "CLM-LINKED", "chunk_id": "C1", "text": "Storm drains overflow.", "supports": True}
                ],
                "sources": [{"id": "DOC-1", "title": "Floods"}],
            }
        )
        builder = ContextBuilder(conn, max_entities=2, max_claims=5, max_evidence=5)  # type: ignore[arg-type]
        from src.models.retrieval import RetrievedChunk

        chunk = RetrievedChunk("C1", "Storm drains overflow.", 4, "DOC-1", "Floods.pdf", 0.8, 1.0, 0.0, 1.0, 1.0, 0.0, 0.7, ("vector",))
        query = QueryAnalyzer().analyze("storm drains")
        ctx = builder.build_context([chunk], query=query)
        assert len(ctx["entities"]) == 2
        assert [c["id"] for c in ctx["claims"]] == ["CLM-LINKED"]  # Orphan dropped!
        assert [e["id"] for e in ctx["evidence"]] == ["EVD-1"]

    def test_database_unavailable_status_when_all_retrievers_fail(self) -> None:
        conn = _FakeNeo4jConn(fail_all_db=True)
        pipe = RetrievalPipeline(conn, _make_settings(), embedder=_FakeEmbedder())  # type: ignore[arg-type]
        res = pipe.retrieve("flash floods", top_k=5)
        assert res.retrieval_status == "database_unavailable"
        assert res.chunks == ()

    def test_graph_retriever_validates_bounds(self) -> None:
        conn = _FakeNeo4jConn()
        with pytest.raises(ValueError, match="max_hops"):
            GraphRetriever(conn, max_hops=3)  # type: ignore[arg-type]
        with pytest.raises(ValueError, match="max_nodes"):
            GraphRetriever(conn, max_nodes=0)  # type: ignore[arg-type]


class TestFastAPIBackend:
    def _build_test_client(self, monkeypatch: pytest.MonkeyPatch, fake_conn: _FakeNeo4jConn, *, fail_embed: bool = False):
        def _fake_startup(self, verify: bool = True):
            if verify:
                fake_conn.verify_connectivity()
            return fake_conn

        monkeypatch.setattr(DatabaseLifecycleManager, "startup", _fake_startup)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: fake_conn)
        monkeypatch.setattr(
            DatabaseLifecycleManager,
            "health",
            lambda self, **kw: fake_conn.check_health(**kw),
        )
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: fake_conn.close())

        app = create_app(
            settings=_make_settings(),
            embedder=_FakeEmbedder(fail=fail_embed) if not fail_embed else None,
        )
        if fail_embed:
            monkeypatch.setattr(
                "src.api.lifespan.create_embedder",
                lambda s: (_ for _ in ()).throw(RuntimeError("model load failed")),
            )
        return app

    def test_endpoints_happy_path_and_cors(self, monkeypatch: pytest.MonkeyPatch) -> None:
        conn = _FakeNeo4jConn(
            documents_rows=[
                {"id": "DOC-1", "title": "Floods", "source": "data/raw/Floods.pdf", "document_type": "pdf_fixture_controlled", "publication_date": None, "chunk_count": 3}
            ],
            vector_rows=[
                {"chunk_id": "C1", "text": "Flash floods affect storm drains.", "page_number": 4, "document_id": "DOC-1", "source_path": "Floods.pdf", "source_title": "Floods", "score": 0.85}
            ],
            keyword_rows=[
                {"chunk_id": "C1", "text": "Flash floods affect storm drains.", "page_number": 4, "document_id": "DOC-1", "source_path": "Floods.pdf", "source_title": "Floods", "score": 2.0}
            ],
            context_row={
                "entities": [{"id": "ENT-DRAIN", "name": "storm drains", "labels": ["Infrastructure"], "source_chunk_id": "C1"}],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Flash floods affect storm drains.", "subject_entity_id": "ENT-DRAIN", "source_chunk_id": "C1"}],
                "evidence": [{"id": "EVD-1", "claim_id": "CLM-1", "chunk_id": "C1", "text": "Flash floods affect storm drains.", "supports": True}],
                "sources": [{"id": "DOC-1", "title": "Floods"}],
            },
            evidence_row={
                "evidence_id": "EVD-1",
                "evidence_quote": "Flash floods affect storm drains.",
                "supports": True,
                "claim_id": "CLM-1",
                "claim_statement": "Flash floods affect storm drains.",
                "claim_confidence": 1.0,
                "subject_entity_id": "ENT-DRAIN",
                "subject_entity_name": "storm drains",
                "subject_entity_labels": ["Infrastructure"],
                "chunk_id": "C1",
                "chunk_text": "Flash floods affect storm drains.",
                "page_number": 4,
                "source_path": "Floods.pdf",
                "document_id": "DOC-1",
                "source_title": "Floods",
                "source_origin": "pdf_fixture_controlled",
            },
        )
        app = self._build_test_client(monkeypatch, conn)

        with TestClient(app) as client:
            assert client.get("/api/v1/health").json()["status"] == "ok"

            ready = client.get("/api/v1/ready")
            assert ready.status_code == 200
            assert ready.json()["ready"] is True

            sys_st = client.get("/api/v1/system/status")
            assert sys_st.status_code == 200
            assert sys_st.json()["components"]["llm_inference"]["status"] == "frozen_unavailable_not_required"

            docs = client.get("/api/v1/documents")
            assert docs.status_code == 200
            assert docs.json()["count"] == 1

            graph = client.get("/api/v1/graph?limit=10")
            assert graph.status_code == 200
            assert graph.json()["node_count"] == 1

            search = client.post(
                "/api/v1/retrieval/search",
                json={"query": "storm drains flood", "top_k": 5},
                headers={"Origin": "http://localhost:5173"},
            )
            assert search.status_code == 200
            assert search.headers.get("access-control-allow-origin") == "http://localhost:5173"
            body = search.json()
            assert body["retrieval_status"] == "success"
            assert body["score_calibration"] == "uncalibrated_heuristic_fusion"
            assert body["evidence"][0]["evidence_span"] == [0, 33]

            ev = client.get("/api/v1/evidence/EVD-1")
            assert ev.status_code == 200
            assert ev.json()["evidence_span"] == [0, 33]

            # Validation guards
            assert client.post("/api/v1/retrieval/search", json={"query": "   ", "top_k": 5}).status_code == 422
            assert client.post("/api/v1/retrieval/search", json={"query": "flood", "top_k": 999}).status_code == 422

        assert conn.closed is True

    def test_degraded_database_returns_503_without_leaking_credentials(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        conn = _FakeNeo4jConn(fail_all_db=True)
        app = self._build_test_client(monkeypatch, conn)

        with TestClient(app) as client:
            assert client.get("/api/v1/health").status_code == 200
            ready = client.get("/api/v1/ready")
            assert ready.status_code == 503
            assert "very-secret-test-password" not in ready.text

            docs = client.get("/api/v1/documents")
            assert docs.status_code == 503
            assert "very-secret-test-password" not in docs.text

            search = client.post("/api/v1/retrieval/search", json={"query": "flood", "top_k": 5})
            assert search.status_code == 200
            assert search.json()["retrieval_status"] == "database_unavailable"

    def test_settings_rejects_invalid_thresholds(self) -> None:
        with pytest.raises(ConfigurationError, match="vector_score_threshold"):
            _make_settings(vector_score_threshold=1.5)
        with pytest.raises(ConfigurationError, match="graph_max_hops"):
            _make_settings(graph_max_hops=5)
