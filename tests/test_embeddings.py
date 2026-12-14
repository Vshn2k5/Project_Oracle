"""
Unit tests for the embedding abstraction.

Uses an isolated deterministic SentenceTransformer stub so unit tests
validate wrapper behavior without triggering external HuggingFace model
downloads.
"""

import sys
import types

import numpy as np
import pytest

from src.embeddings.embedder import (
    EmbeddingError,
    SentenceTransformerEmbedder,
)
from src.models.document import DocumentChunk


class _FakeSentenceTransformer:
    """Deterministic local stub mimicking sentence_transformers.SentenceTransformer."""

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self._dim = 384

    def get_sentence_embedding_dimension(self) -> int:
        return self._dim

    def encode(self, inputs, **kwargs):
        if isinstance(inputs, str):
            return np.full(self._dim, 0.25, dtype=np.float32)
        return np.array(
            [np.full(self._dim, float(i + 1) * 0.1, dtype=np.float32) for i in range(len(inputs))],
            dtype=np.float32,
        )


class TestEmbeddingModelUnit:
    @pytest.fixture(autouse=True)
    def isolate_sentence_transformer(self, monkeypatch: pytest.MonkeyPatch) -> None:
        fake_module = types.ModuleType("sentence_transformers")
        fake_module.SentenceTransformer = _FakeSentenceTransformer  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)

    def test_sentence_transformer_initialization_dimension_mismatch(self):
        # Model dimension is 384; configuring 128 must fail fast
        with pytest.raises(ValueError, match="Configured embedding dimension"):
            SentenceTransformerEmbedder(
                model_name="all-MiniLM-L6-v2", expected_dimension=128
            )

    def test_sentence_transformer_embed_text(self):
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        emb = embedder.embed_text("Test sentence")
        assert len(emb) == 384
        assert isinstance(emb, list)
        assert isinstance(emb[0], float)

    def test_sentence_transformer_embed_batch(self):
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        embs = embedder.embed_batch(["Test 1", "Test 2", "Test 3"])
        assert len(embs) == 3
        for e in embs:
            assert len(e) == 384

    def test_embed_chunks(self):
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

    def test_embed_chunks_empty_returns_empty(self):
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        assert embedder.embed_chunks([]) == []

    def test_embed_text_wraps_backend_error(self, monkeypatch: pytest.MonkeyPatch):
        embedder = SentenceTransformerEmbedder("all-MiniLM-L6-v2", 384)
        monkeypatch.setattr(
            embedder._model,
            "encode",
            lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("boom")),
        )
        with pytest.raises(EmbeddingError, match="Embedding generation failed"):
            embedder.embed_text("fail")
