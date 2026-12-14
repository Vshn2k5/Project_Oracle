"""
Real-model CPU integration tests for sentence-transformers/all-MiniLM-L6-v2.

Separated from mocked unit tests via ``@pytest.mark.embedding_integration``.
Requires only the local cached embedding model on CPU (no GPU, no Neo4j, no LLM).
"""

import math

import numpy as np
import pytest

from src.embeddings.embedder import SentenceTransformerEmbedder


def _cosine(a: list[float], b: list[float]) -> float:
    va = np.asarray(a, dtype=np.float64)
    vb = np.asarray(b, dtype=np.float64)
    return float(np.dot(va, vb) / (np.linalg.norm(va) * np.linalg.norm(vb)))


@pytest.fixture(scope="module")
def cpu_embedder() -> SentenceTransformerEmbedder:
    return SentenceTransformerEmbedder(
        model_name="sentence-transformers/all-MiniLM-L6-v2",
        expected_dimension=384,
        device="cpu",
        normalize_embeddings=True,
        local_files_only=True,
    )


@pytest.mark.embedding_integration
class TestLiveCPUEmbeddingModel:
    def test_model_metadata_and_cpu_device(
        self, cpu_embedder: SentenceTransformerEmbedder
    ) -> None:
        assert cpu_embedder.dimension == 384
        assert cpu_embedder.device == "cpu"
        assert cpu_embedder.max_seq_length == 256
        assert str(cpu_embedder._model.device) == "cpu"

    def test_single_batch_and_determinism_on_cpu(
        self, cpu_embedder: SentenceTransformerEmbedder
    ) -> None:
        texts = [
            "Blocked stormwater culverts caused flash flooding across Ward 12.",
            "Floodplain zoning prohibits residential building inside the hundred-year corridor.",
            "Municipal orchestra announced its autumn violin concert schedule.",
        ]
        single_a = cpu_embedder.embed_text(texts[0])
        single_b = cpu_embedder.embed_text(texts[0])
        batch = cpu_embedder.embed_batch(texts)

        assert len(single_a) == 384
        assert len(batch) == 3
        assert all(math.isfinite(x) for x in single_a)
        assert math.isclose(math.sqrt(sum(x * x for x in single_a)), 1.0, abs_tol=1e-4)
        assert np.allclose(single_a, single_b, atol=1e-6)
        assert np.allclose(single_a, batch[0], atol=1e-5)

    def test_semantic_ranking_separates_flood_domain_from_distractors(
        self, cpu_embedder: SentenceTransformerEmbedder
    ) -> None:
        query = "Trash and mud clogging neighborhood gutters and storm drains"
        relevant = (
            "Field surveys documented thick silt accumulation and discarded plastic "
            "choking roadside box culverts and stormwater inlets."
        )
        distractor = (
            "University astronomers calibrated an infrared telescope array to "
            "measure exoplanet atmospheric spectra."
        )
        q_vec = cpu_embedder.embed_text(query)
        rel_vec, dist_vec = cpu_embedder.embed_batch([relevant, distractor])

        sim_rel = _cosine(q_vec, rel_vec)
        sim_dist = _cosine(q_vec, dist_vec)
        assert sim_rel > sim_dist + 0.25

    def test_window_mean_recovers_tail_information_beyond_256_tokens(
        self, cpu_embedder: SentenceTransformerEmbedder
    ) -> None:
        # Prefix > 256 tokens on general municipal administration followed by flood drainage tail
        filler = " ".join(
            [
                "Annual municipal administrative records describe routine office stationery procurement and meeting attendance logs."
            ]
            * 18
        )
        tail = (
            "Critical emergency directive: allocate 40 million capital budget immediately "
            "for Ward 12 culvert desilting and stormwater pump station rehabilitation. "
            "Blocked drainage channels and broken sluice gates caused severe flash flooding "
            "across low-lying residential blocks during monsoon cloudbursts."
        )
        oversized_chunk = f"{filler} {tail}"

        # Raw truncated encode loses the tail completely
        raw_truncated = cpu_embedder._model.encode(
            oversized_chunk, convert_to_numpy=True, normalize_embeddings=True
        ).tolist()
        # Windowed embedder preserves tail semantics without modifying chunk text
        windowed = cpu_embedder.embed_text(oversized_chunk)
        assert len(cpu_embedder.last_windowing_events) == 1
        assert cpu_embedder.last_windowing_events[0].original_token_count > 256
        assert cpu_embedder.last_windowing_events[0].window_count >= 2

        tail_query = cpu_embedder.embed_text(
            "Ward 12 culvert desilting and stormwater pump station budget allocation"
        )
        sim_raw = _cosine(tail_query, raw_truncated)
        sim_windowed = _cosine(tail_query, windowed)
        assert sim_windowed > sim_raw + 0.10
