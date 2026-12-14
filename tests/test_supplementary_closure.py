"""
Supplementary Closure Verification Suite (CAV-F07 & CAV-F08).

Verifies:
- CAV-F07: Mixed-evidence referential integrity across claims, evidence, reverse
  evidence-to-claim links, sources, quarantine counters, text/spans, and FastAPI
  /api/v1/retrieval/search serialization.
- CAV-F08: Unknown-page sentinel (page_number=0) distinction vs 1-based valid
  pages and rejected malformed page values across fusion, ContextBuilder, API DTO,
  and AskOraclePage citation links.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import pytest

from src.api.main import create_app
from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.connection import DatabaseHealthStatus, DatabaseLifecycleManager
from src.retrieval.context_builder import _resolve_quote_span
from src.retrieval.pipeline import RetrievalPipeline

REPO_ROOT = Path(__file__).resolve().parents[1]


class _StubEmbedder(EmbeddingModel):
    @property
    def dimension(self) -> int:
        return 384

    def embed_text(self, text: str) -> list[float]:
        return [0.05] * 384

    def embed_batch(self, texts):
        return [self.embed_text(t) for t in texts]


class _IsoReadConn:
    database = "supp_closure_db"

    def __init__(
        self,
        *,
        vector_rows: list[dict[str, Any]] | None = None,
        keyword_rows: list[dict[str, Any]] | None = None,
        context_row: dict[str, Any] | None = None,
    ) -> None:
        self.vector_rows = vector_rows or []
        self.keyword_rows = keyword_rows or []
        self.context_row = context_row

    def verify_connectivity(self) -> None:
        pass

    def check_health(self, *, database=None, verify_schema_indexes: bool = True) -> DatabaseHealthStatus:
        return DatabaseHealthStatus(
            True, True, "supp_closure_db", "bolt", 1.0, True, "ONLINE", True, "ok"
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
        neo4j_password="synthetic-supp-password",
        neo4j_database="supp_closure_db",
        vector_weight=0.5,
        keyword_weight=0.2,
        graph_weight=0.3,
        vector_score_threshold=0.62,
        keyword_score_threshold=0.60,
    )


class TestCavF07ReferentialIntegrity:
    """Mixed-evidence referential integrity across pipeline & API serialization."""

    def test_mixed_evidence_claim_preserved_counts_and_sources_consistent(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        clean_text = "  Kochi Perandoor canal storm drainage upgrade reduced flooding."
        conn = _IsoReadConn(
            vector_rows=[
                {"chunk_id": "C-OK", "text": clean_text, "page_number": 4, "document_id": "D-OK", "source_path": "ok.pdf", "score": 0.85},
                {"chunk_id": "C-CONF", "text": "Conflicting text A.", "page_number": 2, "document_id": "D-CONF", "source_path": "conf.pdf", "score": 0.91},
            ],
            keyword_rows=[
                {"chunk_id": "C-CONF", "text": " Conflicting text A.", "page_number": 2, "document_id": "D-CONF", "source_path": "conf.pdf", "score": 2.0},
            ],
            context_row={
                "entities": [{"id": "ENT-1", "name": "Perandoor canal", "source_chunk_id": "C-OK"}],
                "relationships": [],
                "claims": [
                    {"id": "CLM-MIX", "statement": "Perandoor canal upgrade reduces flooding", "source_chunk_id": "C-OK"},
                    {"id": "CLM-REANCHOR", "statement": "Shared clean claim originally anchored on C-CONF", "source_chunk_id": "C-CONF"},
                    {"id": "CLM-ONLYQ", "statement": "Claim backed exclusively by C-CONF", "source_chunk_id": "C-CONF"},
                ],
                "evidence": [
                    {"id": "EV-OK", "claim_id": "CLM-MIX", "chunk_id": "C-OK", "text": "Kochi Perandoor canal storm drainage upgrade reduced flooding.", "supports": True, "document_id": "D-OK"},
                    {"id": "EV-SHARED", "claim_ids": ["CLM-MIX", "CLM-REANCHOR", "CLM-ONLYQ"], "chunk_id": "C-OK", "text": "storm drainage upgrade reduced flooding", "supports": True, "document_id": "D-OK"},
                    {"id": "EV-Q", "claim_id": "CLM-MIX", "chunk_id": "C-CONF", "text": "Quarantined EV", "supports": True, "document_id": "D-CONF"},
                    {"id": "EV-Q2", "claim_id": "CLM-ONLYQ", "chunk_id": "C-CONF", "text": "Quarantined EV2", "supports": True, "document_id": "D-CONF"},
                ],
                "sources": [
                    {"id": "D-OK", "title": "Clean Report", "jurisdiction": "Kochi"},
                    {"id": "D-CONF", "title": "Quarantined Source Only", "jurisdiction": "Kochi"},
                ],
            },
        )

        # EV-SHARED links CLM-MIX, CLM-REANCHOR, CLM-ONLYQ cleanly via C-OK; let's test pure quarantined CLM-DROP vs mixed CLM-MIX cleanly:
        # Remove CLM-ONLYQ from EV-SHARED so CLM-ONLYQ has zero clean evidence
        conn.context_row["evidence"][1]["claim_ids"] = ["CLM-MIX", "CLM-REANCHOR"]  # type: ignore[index]

        ctx = RetrievalPipeline(conn, _settings(), embedder=_StubEmbedder()).retrieve(
            "Perandoor canal flooding", top_k=5
        )  # type: ignore[arg-type]

        # 1. Mixed claim survives, orphaned C-CONF-only claim is dropped, re-anchored claim keeps valid C-OK
        retained_cl_by_id = {cl["id"]: cl for cl in ctx.claims}
        assert set(retained_cl_by_id.keys()) == {"CLM-MIX", "CLM-REANCHOR"}
        assert retained_cl_by_id["CLM-MIX"]["evidence_ids"] == ["EV-OK", "EV-SHARED"]
        assert retained_cl_by_id["CLM-MIX"]["evidence_count"] == 2
        assert retained_cl_by_id["CLM-REANCHOR"]["evidence_ids"] == ["EV-SHARED"]
        assert retained_cl_by_id["CLM-REANCHOR"]["evidence_count"] == 1
        assert retained_cl_by_id["CLM-REANCHOR"]["source_chunk_id"] == "C-OK"

        # 2. All Claim.evidence_ids resolve strictly to retained evidence
        retained_ev_ids = {ev["id"] for ev in ctx.evidence}
        assert retained_ev_ids == {"EV-OK", "EV-SHARED"}
        for cl in ctx.claims:
            assert set(cl["evidence_ids"]) <= retained_ev_ids
            assert cl["evidence_count"] == len(cl["evidence_ids"])

        # 3. Reverse Evidence -> Claim associations contain only retained claim IDs
        for ev in ctx.evidence:
            assert set(ev["claim_ids"]) <= set(retained_cl_by_id.keys())
            assert ev["claim_id"] in retained_cl_by_id
        ev_shared = next(ev for ev in ctx.evidence if ev["id"] == "EV-SHARED")
        assert ev_shared["claim_ids"] == ["CLM-MIX", "CLM-REANCHOR"]

        # 4. Context metadata counters match retained set accurately
        assert ctx.context_metadata["retained_evidence_count"] == len(ctx.evidence) == 2
        assert ctx.context_metadata["quarantined_chunk_ids"] == ["C-CONF"]
        assert ctx.context_metadata["quarantined_chunk_evidence_ids"] == ["EV-Q", "EV-Q2"]
        assert ctx.context_metadata["omitted_evidence_count"] == 0

        # 5. Sources exclude quarantined-only D-CONF while preserving valid D-OK
        assert [s["id"] for s in ctx.sources] == ["D-OK"]

        # 6. Clean text and span intact
        assert ctx.chunks[0].text == clean_text
        ev_ok = next(ev for ev in ctx.evidence if ev["id"] == "EV-OK")
        assert ev_ok["evidence_span"] == _resolve_quote_span(clean_text, ev_ok["text"])

        # 7. FastAPI /api/v1/retrieval/search preserves exact invariants
        monkeypatch.setattr(DatabaseLifecycleManager, "startup", lambda self, verify=True: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "get_connection", lambda self: conn)
        monkeypatch.setattr(DatabaseLifecycleManager, "health", lambda self, **kw: conn.check_health(**kw))
        monkeypatch.setattr(DatabaseLifecycleManager, "shutdown", lambda self: conn.close())

        app = create_app(settings=_settings(), embedder=_StubEmbedder())
        with TestClient(app) as client:
            resp = client.post("/api/v1/retrieval/search", json={"query": "Perandoor canal flooding", "top_k": 5})
            assert resp.status_code == 200
            body = resp.json()
            assert [s["id"] for s in body["sources"]] == ["D-OK"]
            assert body["context_metadata"]["retained_evidence_count"] == 2
            assert body["scoring_metadata"]["conflicting_chunk_ids"] == ["C-CONF"]


class TestCavF08UnknownPageSentinel:
    """Unknown-page sentinel (page_number=0) distinction and citation safety."""

    def test_missing_page_emits_zero_sentinel_without_polluting_evidence_or_claims(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        conn = _IsoReadConn(
            vector_rows=[
                {"chunk_id": "C-NOPG", "text": "Kochi storm drain maintenance guidance.", "page_number": None, "document_id": "D-NP", "source_path": "np.pdf", "score": 0.85},
                {"chunk_id": "C-VALID", "text": "Kochi approved Rs 42 crore storm drain works.", "page_number": 4, "document_id": "D-OK", "source_path": "ok.pdf", "score": 0.88},
                {"chunk_id": "C-ZERO", "text": "Supplied zero page is invalid.", "page_number": 0, "document_id": "D-Z", "source_path": "z.pdf", "score": 0.90},
            ],
            context_row={
                "entities": [], "relationships": [],
                "claims": [
                    {"id": "CLM-NP", "statement": "Maintenance guidance", "source_chunk_id": "C-NOPG"},
                    {"id": "CLM-OK", "statement": "Drain works approved", "source_chunk_id": "C-VALID"},
                ],
                "evidence": [
                    {"id": "EV-NP", "claim_id": "CLM-NP", "chunk_id": "C-NOPG", "text": "Kochi storm drain maintenance guidance.", "supports": True},
                    {"id": "EV-OK", "claim_id": "CLM-OK", "chunk_id": "C-VALID", "text": "Kochi approved Rs 42 crore storm drain works.", "supports": True},
                ],
                "sources": [{"id": "D-NP", "title": "No Page"}, {"id": "D-OK", "title": "Valid Page"}],
            },
        )
        ctx = RetrievalPipeline(conn, _settings(), embedder=_StubEmbedder()).retrieve("Kochi storm drain", top_k=5)  # type: ignore[arg-type]

        # C-ZERO rejected; C-VALID keeps 4; C-NOPG keeps legacy 0 sentinel on Chunk only
        chunks_by_id = {c.chunk_id: c for c in ctx.chunks}
        assert set(chunks_by_id.keys()) == {"C-VALID", "C-NOPG"}
        assert "C-ZERO" in ctx.scoring_metadata["conflicting_chunk_ids"]
        assert chunks_by_id["C-VALID"].page_number == 4
        assert chunks_by_id["C-NOPG"].page_number == 0

        # ContextBuilder MUST NOT copy sentinel 0 onto Evidence or Claim records
        ev_by_id = {e["id"]: e for e in ctx.evidence}
        cl_by_id = {c["id"]: c for c in ctx.claims}
        assert ev_by_id["EV-OK"]["page_number"] == 4
        assert cl_by_id["CLM-OK"]["page_number"] == 4
        assert ev_by_id["EV-NP"].get("page_number") is None
        assert cl_by_id["CLM-NP"].get("page_number") is None

        # Frontend uses AskOraclePage + evidenceCoverage helpers so sentinel 0 renders "Page unknown"
        ask_tsx = (REPO_ROOT / "frontend/src/pages/AskOraclePage.tsx").read_text(encoding="utf-8")
        assert "formatPageLabel(chunk.page_number)" in ask_tsx
        assert "buildDocumentPageUrl(chunk.document_id, chunk.page_number)" in ask_tsx
