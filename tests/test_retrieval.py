"""
Unit tests for retrieval modules.
"""

import pytest

from src.retrieval.fusion import ResultFusionEngine
from src.retrieval.query_analyzer import QueryAnalyzer


class TestQueryAnalyzer:
    def test_normalize_and_keywords(self):
        analyzer = QueryAnalyzer()
        analysis = analyzer.analyze("What infrastructure is vulnerable to flooding in Zone A?")
        
        assert analysis.original_query == "What infrastructure is vulnerable to flooding in Zone A?"
        assert analysis.normalized_query == "what infrastructure is vulnerable to flooding in zone a"
        
        # 'what', 'is', 'to', 'in', 'a' are stopwords or < 3 chars
        assert "infrastructure" in analysis.keywords
        assert "vulnerable" in analysis.keywords
        assert "flooding" in analysis.keywords
        assert "zone" in analysis.keywords

    def test_intent_matching(self):
        analyzer = QueryAnalyzer()
        analysis1 = analyzer.analyze("What infrastructure is vulnerable?")
        assert analysis1.retrieval_intent in ["infrastructure", "risk"]
        
        analysis2 = analyzer.analyze("Show me the budget for mitigation.")
        # 'budget' and 'mitigation' are both intents. Depending on order/count, it will pick one.
        assert analysis2.retrieval_intent in ["budget", "mitigation"]
        
        analysis3 = analyzer.analyze("Unknown intent completely.")
        assert analysis3.retrieval_intent == "general"

    def test_entity_extraction(self):
        analyzer = QueryAnalyzer(known_entities={"Zone A", "Pump Station"})
        analysis = analyzer.analyze("Is Zone A safe?")
        assert "zone a" in analysis.entities


class TestFusionEngine:
    def test_min_max_normalization_standard(self):
        engine = ResultFusionEngine(0.5, 0.2, 0.3)
        results = [
            {"chunk_id": "C1", "raw_score": 0.5},
            {"chunk_id": "C2", "raw_score": 1.0},
            {"chunk_id": "C3", "raw_score": 0.0},
        ]
        
        engine._normalize_scores(results, "raw_score")
        
        # C1 -> (0.5 - 0) / (1 - 0) = 0.5
        assert results[0]["normalized_score"] == 0.5
        # C2 -> (1.0 - 0) / (1 - 0) = 1.0
        assert results[1]["normalized_score"] == 1.0
        # C3 -> (0.0 - 0) / (1 - 0) = 0.0
        assert results[2]["normalized_score"] == 0.0

    def test_min_max_normalization_fallback_zero_variance(self):
        """
        Verify equal-score candidates retain absolute magnitude (ISS-007A)
        rather than inflating uniform scores to 1.0.
        """
        engine = ResultFusionEngine(0.5, 0.2, 0.3)
        results = [
            {"chunk_id": "C1", "raw_score": 0.8},
            {"chunk_id": "C2", "raw_score": 0.8},
        ]

        engine._normalize_scores(results, "raw_score")

        # Bounded vector identity preserves raw magnitude 0.8 rather than inflating to 1.0
        assert results[0]["normalized_score"] == pytest.approx(0.8)
        assert results[1]["normalized_score"] == pytest.approx(0.8)

    def test_fuse_deduplication_and_weighting(self):
        engine = ResultFusionEngine(vector_weight=0.5, keyword_weight=0.2, graph_weight=0.3)

        vector_results = [
            {"chunk_id": "C1", "raw_score": 0.8, "text": "T1", "page_number": 1, "document_id": "D1", "source_path": "P1"},
        ]
        keyword_results = [
            {"chunk_id": "C1", "raw_score": 0.5, "text": "T1", "page_number": 1, "document_id": "D1", "source_path": "P1"},
            {"chunk_id": "C2", "raw_score": 0.9, "text": "T2", "page_number": 2, "document_id": "D1", "source_path": "P1"},
        ]
        graph_results = [
            {"chunk_id": "C1", "raw_score": 1.0, "text": "T1", "page_number": 1, "document_id": "D1", "source_path": "P1"},
        ]

        fused = engine.fuse(vector_results, keyword_results, graph_results, top_k=5)

        assert len(fused) == 2

        # Find C1 — bounded identity for vector, rational saturation raw/(1+raw) for keyword & graph
        c1 = next(c for c in fused if c.chunk_id == "C1")
        assert "vector" in c1.retrieval_sources
        assert "keyword" in c1.retrieval_sources
        assert "graph" in c1.retrieval_sources

        expected_c1_vec = 0.8
        expected_c1_kw = 0.5 / (1.0 + 0.5)
        expected_c1_gr = 1.0 / (1.0 + 1.0)
        assert c1.vector_score_normalized == pytest.approx(expected_c1_vec)
        assert c1.keyword_score_normalized == pytest.approx(expected_c1_kw)
        assert c1.graph_score_normalized == pytest.approx(expected_c1_gr)
        assert c1.final_score == pytest.approx(
            (expected_c1_vec * 0.5) + (expected_c1_kw * 0.2) + (expected_c1_gr * 0.3)
        )

        # Find C2
        c2 = next(c for c in fused if c.chunk_id == "C2")
        assert "keyword" in c2.retrieval_sources
        assert "vector" not in c2.retrieval_sources
        assert c2.vector_score_normalized == 0.0
        expected_c2_kw = 0.9 / (1.0 + 0.9)
        assert c2.keyword_score_normalized == pytest.approx(expected_c2_kw)
        assert c2.final_score == pytest.approx(expected_c2_kw * 0.2)

        # Sorting
        assert fused[0].chunk_id == "C1"
        assert fused[1].chunk_id == "C2"
