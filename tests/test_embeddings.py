"""
Unit tests for the embedding abstraction and vector-index contract compatibility.

Uses isolated deterministic SentenceTransformer stubs so unit tests validate
wrapper behavior without loading model weights or making network calls.
Real CPU model tests live in ``tests/test_embedding_integration.py`` under
``@pytest.mark.embedding_integration``.
"""

import math
import sys
import types
from unittest.mock import MagicMock

import numpy as np
import pytest

from src.config.settings import ConfigurationError, Settings
from src.embeddings.embedder import (
    EmbeddingError,
    EmbeddingWindowEvent,
    SentenceTransformerEmbedder,
    create_embedder,
)
from src.knowledge_graph.repository import BATCH_MERGE_CHUNKS
from src.knowledge_graph.schema import apply_schema
from src.models.document import DocumentChunk
from src.models.retrieval import QueryAnalysis
from src.retrieval.vector_retriever import VectorRetriever


class _FakeTokenizer:
    """Whitespace tokenizer stub with deterministic special-token accounting."""

    def encode(
        self,
        text: str,
        *,
        add_special_tokens: bool = True,
        truncation: bool = False,
    ) -> list[int]:
        tokens = text.split()
        ids = list(range(1, len(tokens) + 1))
        if add_special_tokens:
            ids = [101, *ids, 102]
        return ids


class _FakeSentenceTransformer:
    """Deterministic local stub mimicking sentence_transformers.SentenceTransformer."""

    last_init_kwargs: dict[str, object] = {}

    def __init__(self, model_name: str, device: str = "cpu", **kwargs) -> None:
        self.model_name = model_name
        self.device = device
        self.max_seq_length = 256
        self.tokenizer = _FakeTokenizer()
        self._dim = 384
        _FakeSentenceTransformer.last_init_kwargs = {
            "model_name": model_name,
            "device": device,
            **kwargs,
        }

    def get_embedding_dimension(self) -> int:
        return self._dim

    def get_sentence_embedding_dimension(self) -> int:
        return self._dim

    def encode(self, inputs, **kwargs):
        def _vec(text: str) -> np.ndarray:
            # Deterministic non-zero vector sensitive to input text
            seed = sum(ord(ch) for ch in text) % 97 + 1
            arr = np.full(self._dim, float(seed) * 0.05, dtype=np.float32)
            arr[0] += float(len(text)) * 0.01
            return arr

        if isinstance(inputs, str):
            return _vec(inputs)
        return np.array([_vec(t) for t in inputs], dtype=np.float32)


class TestEmbeddingModelUnit:
    @pytest.fixture(autouse=True)
    def isolate_sentence_transformer(self, monkeypatch: pytest.MonkeyPatch) -> None:
        fake_module = types.ModuleType("sentence_transformers")
        fake_module.SentenceTransformer = _FakeSentenceTransformer  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)
        _FakeSentenceTransformer.last_init_kwargs = {}

    def test_sentence_transformer_initialization_dimension_mismatch(self) -> None:
        # Model dimension is 384; configuring 128 must fail fast
        with pytest.raises(ValueError, match="Configured embedding dimension"):
            SentenceTransformerEmbedder(
                model_name="all-MiniLM-L6-v2", expected_dimension=128
            )

    def test_cpu_device_default_and_create_embedder(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
        )
        assert settings.embedding_device == "cpu"
        assert settings.embedding_normalize is True

        embedder = create_embedder(settings)
        assert isinstance(embedder, SentenceTransformerEmbedder)
        assert embedder.device == "cpu"
        assert embedder.dimension == 384
        assert _FakeSentenceTransformer.last_init_kwargs["device"] == "cpu"

    def test_graceful_initialization_failure_wrapped_as_embedding_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        def _failing_loader(*args, **kwargs):
            raise OSError("model repository unavailable offline")

        fake_module = types.ModuleType("sentence_transformers")
        fake_module.SentenceTransformer = _failing_loader  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)

        with pytest.raises(EmbeddingError, match="Failed to initialize embedding model"):
            SentenceTransformerEmbedder("missing/model", 384, device="cpu")

    def test_sentence_transformer_embed_text(self) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        emb = embedder.embed_text("Test sentence")
        assert len(emb) == 384
        assert isinstance(emb, list)
        assert isinstance(emb[0], float)
        assert all(math.isfinite(x) for x in emb)
        assert math.isclose(math.sqrt(sum(x * x for x in emb)), 1.0, abs_tol=1e-5)

    def test_unnormalized_mode_preserves_non_unit_norm(self) -> None:
        embedder = SentenceTransformerEmbedder(
            "all-MiniLM-L6-v2", 384, normalize_embeddings=False
        )
        emb = embedder.embed_text("Test sentence")
        norm = math.sqrt(sum(x * x for x in emb))
        assert norm > 1.0

    def test_repeated_input_deterministic_consistency(self) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        vec_a = embedder.embed_text("Blocked stormwater culvert in Ward 12")
        vec_b = embedder.embed_text("Blocked stormwater culvert in Ward 12")
        assert vec_a == vec_b

    def test_sentence_transformer_embed_batch(self) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        embs = embedder.embed_batch(["Test 1", "Test 2", "Test 3"])
        assert len(embs) == 3
        for e in embs:
            assert len(e) == 384
            assert all(math.isfinite(x) for x in e)
            assert math.isclose(math.sqrt(sum(x * x for x in e)), 1.0, abs_tol=1e-5)

    def test_embed_batch_empty_returns_empty_list(self) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        assert embedder.embed_batch([]) == []

    @pytest.mark.parametrize("bad_input", ["", "   ", "\n\t  ", None, 123])
    def test_embed_text_rejects_empty_and_invalid_inputs(self, bad_input) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        with pytest.raises(ValueError):
            embedder.embed_text(bad_input)

    def test_embed_batch_rejects_blank_element(self) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        with pytest.raises(ValueError, match="index 1"):
            embedder.embed_batch(["Valid flood text", "   "])

    def test_rejects_nan_or_inf_embeddings(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        bad_vec = np.zeros(384, dtype=np.float32)
        bad_vec[0] = np.nan
        monkeypatch.setattr(embedder._model, "encode", lambda *a, **kw: bad_vec)
        with pytest.raises(EmbeddingError, match="NaN or infinite"):
            embedder.embed_text("valid input")

    def test_rejects_zero_norm_vector_when_normalized(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        embedder = SentenceTransformerEmbedder(
            "all-MiniLM-L6-v2", 384, normalize_embeddings=True
        )
        zero_vec = np.zeros(384, dtype=np.float32)
        monkeypatch.setattr(embedder._model, "encode", lambda *a, **kw: zero_vec)
        with pytest.raises(EmbeddingError, match="zero or non-finite L2 norm"):
            embedder.embed_text("valid input")

    def test_token_limit_window_mean_prevents_silent_truncation(self) -> None:
        embedder = SentenceTransformerEmbedder(
            "all-MiniLM-L6-v2", 384, long_text_strategy="window_mean"
        )
        embedder._model.max_seq_length = 12  # small limit for deterministic unit test

        long_text = (
            "Storm drains in Ward 12 were clogged with debris. "
            "Monsoon rainfall flooded the arterial corridor rapidly. "
            "Culvert rehabilitation requires capital budget allocation."
        )
        vec = embedder.embed_text(long_text)
        assert len(vec) == 384
        assert math.isclose(math.sqrt(sum(x * x for x in vec)), 1.0, abs_tol=1e-5)
        assert len(embedder.last_windowing_events) == 1
        event = embedder.last_windowing_events[0]
        assert isinstance(event, EmbeddingWindowEvent)
        assert event.original_token_count > 12
        assert event.max_seq_length == 12
        assert event.window_count >= 2
        assert event.strategy == "window_mean"

    def test_token_limit_raise_strategy_blocks_oversized_input(self) -> None:
        embedder = SentenceTransformerEmbedder(
            "all-MiniLM-L6-v2", 384, long_text_strategy="raise"
        )
        embedder._model.max_seq_length = 8
        with pytest.raises(EmbeddingError, match="exceeding model max_seq_length"):
            embedder.embed_text("one two three four five six seven eight nine ten")

    def test_token_limit_word_fallback_handles_oversized_single_sentence(self) -> None:
        embedder = SentenceTransformerEmbedder(
            "all-MiniLM-L6-v2", 384, long_text_strategy="window_mean"
        )
        embedder._model.max_seq_length = 10
        mega_sentence = " ".join(f"word{i}" for i in range(25))
        embs = embedder.embed_batch([mega_sentence, "short text"])
        assert len(embs) == 2
        assert len(embedder.last_windowing_events) == 1
        assert embedder.last_windowing_events[0].input_index == 0
        assert embedder.last_windowing_events[0].window_count >= 3

    def test_embed_chunks(self) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        chunks = [
            DocumentChunk(
                chunk_id="C1",
                document_id="D1",
                source_path="path",
                page_number=1,
                chunk_index=0,
                text="Text 1",
            ),
            DocumentChunk(
                chunk_id="C2",
                document_id="D1",
                source_path="path",
                page_number=1,
                chunk_index=1,
                text="Text 2",
            ),
        ]

        embedded_chunks = embedder.embed_chunks(chunks)
        assert len(embedded_chunks) == 2
        assert embedded_chunks[0].chunk.chunk_id == "C1"
        assert embedded_chunks[0].chunk.text == "Text 1"
        assert embedded_chunks[0].chunk.document_id == "D1"
        assert len(embedded_chunks[0].embedding) == 384

    def test_embed_chunks_empty_returns_empty(self) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        assert embedder.embed_chunks([]) == []

    def test_embed_text_wraps_backend_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        monkeypatch.setattr(
            embedder._model,
            "encode",
            lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("boom")),
        )
        with pytest.raises(EmbeddingError, match="Embedding generation failed"):
            embedder.embed_text("fail")

    def test_vector_index_schema_repository_and_retriever_contract_compatibility(
        self,
    ) -> None:
        """Verify 384-D cosine embedding contract aligns across schema, repository, and retriever."""
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            embedding_model="all-MiniLM-L6-v2",
            embedding_dimension=384,
            embedding_device="cpu",
            embedding_normalize=True,
        )
        embedder = create_embedder(settings)

        # 1. Inspect Cypher emitted by apply_schema with mocked connection (zero Neo4j writes)
        executed_cypher: list[str] = []
        mock_session = MagicMock()
        mock_session.run.side_effect = lambda cypher: (
            executed_cypher.append(cypher) or MagicMock()
        )
        mock_conn = MagicMock()
        mock_conn.session.return_value.__enter__.return_value = mock_session

        result = apply_schema(mock_conn, settings)
        assert "chunk_embedding_vector_index" in result.applied
        vector_cypher = executed_cypher[-1]
        assert "CREATE VECTOR INDEX chunk_embedding IF NOT EXISTS" in vector_cypher
        assert "FOR (c:Chunk) ON (c.embedding)" in vector_cypher
        assert f"`vector.dimensions`: {embedder.dimension}" in vector_cypher
        assert "`vector.similarity_function`: 'cosine'" in vector_cypher

        # 2. Repository batch chunk upsert writes matching embedding property & Chunk fields
        assert "MERGE (n:Chunk {id: item.id})" in BATCH_MERGE_CHUNKS
        assert "SET n.embedding = item.embedding" in BATCH_MERGE_CHUNKS
        for field_name in ("n.text", "n.page", "n.document_id", "n.source_path"):
            assert field_name in BATCH_MERGE_CHUNKS

        # 3. VectorRetriever queries the same index name with a 384-D normalized query vector
        captured_query: dict[str, object] = {}

        def _fake_execute_read(fn):
            fake_tx = MagicMock()

            def _run(cypher, **params):
                captured_query["cypher"] = cypher
                captured_query["params"] = params
                return [
                    {
                        "chunk_id": "DOC-1-P01-C0000",
                        "text": "Flood drainage mitigation",
                        "page_number": 1,
                        "document_id": "DOC-1",
                        "source_path": "Floods.pdf",
                        "score": 0.91,
                    }
                ]

            fake_tx.run.side_effect = _run
            return fn(fake_tx)

        ret_session = MagicMock()
        ret_session.execute_read.side_effect = _fake_execute_read
        ret_conn = MagicMock()
        ret_conn.session.return_value.__enter__.return_value = ret_session
        ret_conn.read_session.return_value.__enter__.return_value = ret_session

        retriever = VectorRetriever(ret_conn, embedder)
        analysis = QueryAnalysis(
            original_query="Blocked drainage channels in Ward 12",
            normalized_query="blocked drainage channels in ward 12",
            query_type="infrastructure",
            entities=(),
            keywords=("blocked", "drainage", "channels", "ward"),
            retrieval_intent="infrastructure",
        )
        rows = retriever.retrieve(analysis, top_k=5)
        assert len(rows) == 1
        assert "db.index.vector.queryNodes('chunk_embedding'" in str(
            captured_query["cypher"]
        )
        qvec = captured_query["params"]["query_vector"]  # type: ignore[index]
        assert len(qvec) == 384
        assert math.isclose(math.sqrt(sum(x * x for x in qvec)), 1.0, abs_tol=1e-5)

    def test_settings_invalid_embedding_dimension_rejected(self) -> None:
        with pytest.raises(ConfigurationError, match="embedding_dimension"):
            Settings(
                neo4j_uri="bolt://localhost:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                embedding_dimension=0,
            )
