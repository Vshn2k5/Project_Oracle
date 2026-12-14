"""
Regression and contract tests for IngestionOrchestrator.

Validates the complete ingestion pipeline using real ingestion and
repository implementations backed by mocked external services (embedder,
LLM provider, and Neo4j driver session) so no live Neo4j or LLM access is
required.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Sequence, Type

import pymupdf
import pytest
from neo4j.exceptions import Neo4jError

from src.embeddings.embedder import EmbeddingError, EmbeddingModel
from src.extraction.llm import LLMProvider, LLMProviderError
from src.extraction.schemas import (
    DocumentExtractionSchema,
    ExtractedClaimSchema,
    ExtractedEntitySchema,
    ExtractedRelationshipSchema,
)
from src.ingestion.orchestrator import IngestionOrchestrator
from src.ingestion.pdf_reader import PDFReaderError
from src.knowledge_graph.repository import (
    DatabaseWriteError,
    KnowledgeGraphRepository,
)
from tests.conftest import FLOODS_PDF, requires_floods_pdf


class _FakeEmbedder(EmbeddingModel):
    def __init__(self, dim: int = 4, fail: bool = False, drop_last: bool = False) -> None:
        self._dim = dim
        self._fail = fail
        self._drop_last = drop_last
        self.calls: list[list[str]] = []

    @property
    def dimension(self) -> int:
        return self._dim

    def embed_text(self, text: str) -> list[float]:
        if self._fail:
            raise EmbeddingError("embedding backend unavailable")
        return [0.1] * self._dim

    def embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        if self._fail:
            raise EmbeddingError("batch embedding failed")
        count = max(0, len(texts) - 1) if self._drop_last else len(texts)
        return [[float(i + 1) * 0.1] * self._dim for i in range(count)]


class _FakeLLMProvider(LLMProvider):
    def __init__(
        self,
        response: DocumentExtractionSchema | None = None,
        fail_on_call: int | None = None,
    ) -> None:
        self.response = response or DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(
                    name="Zone A",
                    entity_type="Zone",
                    properties={"type": "ward", "description": "Low-lying coastal zone"},
                    confidence=0.95,
                ),
                ExtractedEntitySchema(
                    name="Flash Flood",
                    entity_type="Risk",
                    properties={"type": "flash_flood", "description": "Severe rapid flooding"},
                    confidence=0.92,
                ),
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity="Zone A",
                    relationship_type="HAS_RISK",
                    target_entity="Flash Flood",
                    evidence_quote="Zone A faces flash flood risk.",
                    confidence=0.9,
                )
            ],
            claims=[
                ExtractedClaimSchema(
                    claim_text="Zone A faces flash flood risk.",
                    subject_entity="Zone A",
                    evidence_quote="Zone A faces flash flood risk.",
                    confidence=0.9,
                )
            ],
        )
        self.fail_on_call = fail_on_call
        self.calls: list[str] = []

    def extract_structured_data(self, text: str, schema: Type) -> DocumentExtractionSchema:
        self.calls.append(text)
        if self.fail_on_call is not None and len(self.calls) == self.fail_on_call:
            raise LLMProviderError("simulated LLM outage")
        return self.response


class _RecordingNeo4jConnection:
    """In-memory Neo4jConnection mock for verifying real repository calls."""

    def __init__(self, fail_on_call: int | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._fail_on_call = fail_on_call

    @contextmanager
    def session(self):
        conn = self

        class _Tx:
            def run(self, cypher: str, parameters: dict[str, Any] | None = None):
                params = dict(parameters or {})
                conn.calls.append((cypher, params))
                if conn._fail_on_call is not None and len(conn.calls) == conn._fail_on_call:
                    raise Neo4jError("simulated Neo4j write failure")

                class _Result:
                    def __init__(self) -> None:
                        if "items" in params:
                            self._rows = [
                                {
                                    "node_id": item.get("id", "REL"),
                                    "relationship_type": "LINKED",
                                }
                                for item in params["items"]
                            ]
                        else:
                            self._rows = [{"node_id": params.get("id", "DOC-1")}]

                    def single(self):
                        return self._rows[0] if self._rows else None

                    def __iter__(self):
                        return iter(self._rows)

                return _Result()

        class _Session:
            def execute_write(self, fn, *args, **kwargs):
                return fn(_Tx(), *args, **kwargs)

        yield _Session()


def _create_pdf(path: Path, pages: list[str]) -> Path:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()
    return path


class TestIngestionOrchestratorSuccess:
    """End-to-end orchestration with real reader/cleaner/chunker/repository."""

    def test_process_document_end_to_end_and_provenance(self, tmp_path: Path) -> None:
        pdf_path = _create_pdf(
            tmp_path / "urban_flood_plan.pdf",
            [
                "Zone A faces flash flood risk during heavy monsoon rainfall.",
                "Drainage improvements are planned for Zone A.",
            ],
        )
        conn = _RecordingNeo4jConnection()
        repo = KnowledgeGraphRepository(conn)  # type: ignore[arg-type]
        embedder = _FakeEmbedder(dim=4)
        llm = _FakeLLMProvider()

        orchestrator = IngestionOrchestrator(repo, embedder, llm)
        assert orchestrator.process_document(pdf_path) is True

        # Document upsert must be first write with deterministic DOC- ID
        first_cypher, doc_params = conn.calls[0]
        assert "MERGE (n:Document" in first_cypher
        assert doc_params["id"].startswith("DOC-")
        assert doc_params["title"] == "urban_flood_plan"
        assert doc_params["source"] == str(pdf_path)
        assert doc_params["document_type"] == "pdf"

        # Chunks & embeddings written second with matching document_id
        chunk_cypher, chunk_params = conn.calls[1]
        assert "MERGE (n:Chunk" in chunk_cypher
        chunks_written = chunk_params["items"]
        assert len(chunks_written) == 2
        assert all(c["document_id"] == doc_params["id"] for c in chunks_written)
        assert [c["page"] for c in chunks_written] == [1, 2]
        assert all(len(c["embedding"]) == 4 for c in chunks_written)

        # Document -> Chunk CONTAINS links match exact chunk & document IDs
        link_cypher, link_params = conn.calls[2]
        assert "CONTAINS" in link_cypher
        assert link_params["items"] == [
            {"document_id": doc_params["id"], "chunk_id": c["id"]}
            for c in chunks_written
        ]

        # Canonical entity upserts executed for Zone and Risk
        all_cypher = [c for c, _ in conn.calls]
        assert any("MERGE (n:Zone" in c for c in all_cypher)
        assert any("MERGE (n:Risk" in c for c in all_cypher)
        assert any("HAS_RISK" in c for c in all_cypher)
        assert any("MERGE (n:Claim" in c for c in all_cypher)
        assert any("MERGE (n:Evidence" in c for c in all_cypher)
        assert any("SUPPORTED_BY" in c for c in all_cypher)
        assert any("DERIVED_FROM" in c for c in all_cypher)
        assert any("ABOUT" in c for c in all_cypher)
        assert any("MENTIONS" in c for c in all_cypher)

    @requires_floods_pdf
    def test_process_real_floods_pdf_with_max_chunks(self) -> None:
        conn = _RecordingNeo4jConnection()
        repo = KnowledgeGraphRepository(conn)  # type: ignore[arg-type]
        embedder = _FakeEmbedder(dim=4)
        llm = _FakeLLMProvider()

        orchestrator = IngestionOrchestrator(repo, embedder, llm)
        assert orchestrator.process_document(FLOODS_PDF, max_chunks=2) is True

        # Only 2 chunks should be embedded and extracted
        assert len(llm.calls) == 2
        chunk_items = conn.calls[1][1]["items"]
        assert len(chunk_items) == 2
        assert conn.calls[0][1]["id"] == "DOC-47556119c8318226"

    def test_deterministic_ids_across_repeated_ingestion(self, tmp_path: Path) -> None:
        pdf_path = _create_pdf(tmp_path / "repeat.pdf", ["Zone A flood mitigation report."])
        conn_a = _RecordingNeo4jConnection()
        conn_b = _RecordingNeo4jConnection()
        orch_a = IngestionOrchestrator(
            KnowledgeGraphRepository(conn_a),  # type: ignore[arg-type]
            _FakeEmbedder(),
            _FakeLLMProvider(),
        )
        orch_b = IngestionOrchestrator(
            KnowledgeGraphRepository(conn_b),  # type: ignore[arg-type]
            _FakeEmbedder(),
            _FakeLLMProvider(),
        )
        assert orch_a.process_document(pdf_path) is True
        assert orch_b.process_document(pdf_path) is True

        assert conn_a.calls[0][1]["id"] == conn_b.calls[0][1]["id"]
        assert [c["id"] for c in conn_a.calls[1][1]["items"]] == [
            c["id"] for c in conn_b.calls[1][1]["items"]
        ]


class TestIngestionOrchestratorFailures:
    """Failure-path regression tests ensuring errors propagate cleanly."""

    def test_missing_pdf_raises_pdf_reader_error(self, tmp_path: Path) -> None:
        conn = _RecordingNeo4jConnection()
        orchestrator = IngestionOrchestrator(
            KnowledgeGraphRepository(conn),  # type: ignore[arg-type]
            _FakeEmbedder(),
            _FakeLLMProvider(),
        )
        with pytest.raises(PDFReaderError, match="does not exist"):
            orchestrator.process_document(tmp_path / "missing.pdf")
        assert conn.calls == []

    def test_invalid_max_chunks_raises_value_error(self, tmp_path: Path) -> None:
        pdf_path = _create_pdf(tmp_path / "valid.pdf", ["Some content."])
        conn = _RecordingNeo4jConnection()
        orchestrator = IngestionOrchestrator(
            KnowledgeGraphRepository(conn),  # type: ignore[arg-type]
            _FakeEmbedder(),
            _FakeLLMProvider(),
        )
        with pytest.raises(ValueError, match="greater than zero"):
            orchestrator.process_document(pdf_path, max_chunks=0)
        assert conn.calls == []

    def test_empty_pdf_returns_false_without_writing(self, tmp_path: Path) -> None:
        pdf_path = _create_pdf(tmp_path / "empty.pdf", [""])
        conn = _RecordingNeo4jConnection()
        embedder = _FakeEmbedder()
        llm = _FakeLLMProvider()
        orchestrator = IngestionOrchestrator(
            KnowledgeGraphRepository(conn),  # type: ignore[arg-type]
            embedder,
            llm,
        )
        assert orchestrator.process_document(pdf_path) is False
        assert embedder.calls == []
        assert llm.calls == []
        assert conn.calls == []

    def test_embedding_failure_propagates_without_writing(self, tmp_path: Path) -> None:
        pdf_path = _create_pdf(tmp_path / "embed_fail.pdf", ["Flood risk text."])
        conn = _RecordingNeo4jConnection()
        orchestrator = IngestionOrchestrator(
            KnowledgeGraphRepository(conn),  # type: ignore[arg-type]
            _FakeEmbedder(fail=True),
            _FakeLLMProvider(),
        )
        with pytest.raises(EmbeddingError):
            orchestrator.process_document(pdf_path)
        assert conn.calls == []

    def test_embedding_count_mismatch_raises(self, tmp_path: Path) -> None:
        pdf_path = _create_pdf(tmp_path / "mismatch.pdf", ["Page 1.", "Page 2."])
        conn = _RecordingNeo4jConnection()
        orchestrator = IngestionOrchestrator(
            KnowledgeGraphRepository(conn),  # type: ignore[arg-type]
            _FakeEmbedder(drop_last=True),
            _FakeLLMProvider(),
        )
        with pytest.raises(EmbeddingError, match="Expected 2 embedded chunks"):
            orchestrator.process_document(pdf_path)
        assert conn.calls == []

    def test_extraction_failure_propagates_instead_of_false_success(self, tmp_path: Path) -> None:
        pdf_path = _create_pdf(tmp_path / "extract_fail.pdf", ["Page 1.", "Page 2."])
        conn = _RecordingNeo4jConnection()
        orchestrator = IngestionOrchestrator(
            KnowledgeGraphRepository(conn),  # type: ignore[arg-type]
            _FakeEmbedder(),
            _FakeLLMProvider(fail_on_call=2),
        )
        with pytest.raises(LLMProviderError, match="simulated LLM outage"):
            orchestrator.process_document(pdf_path)
        # Must NOT persist partial/failed extraction to Neo4j
        assert conn.calls == []

    def test_repository_failure_propagates(self, tmp_path: Path) -> None:
        pdf_path = _create_pdf(tmp_path / "repo_fail.pdf", ["Zone A flood risk."])
        conn = _RecordingNeo4jConnection(fail_on_call=2)
        orchestrator = IngestionOrchestrator(
            KnowledgeGraphRepository(conn),  # type: ignore[arg-type]
            _FakeEmbedder(),
            _FakeLLMProvider(),
        )
        with pytest.raises(DatabaseWriteError):
            orchestrator.process_document(pdf_path)
