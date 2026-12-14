"""
Deterministic Query Analyzer for Project Oracle.
"""

from __future__ import annotations

import re
from typing import Set

from src.models.retrieval import QueryAnalysis
from src.retrieval.entity_resolver import EntityResolver


class QueryAnalyzer:
    """
    Parses a user query deterministically to extract keywords,
    identify intents, and resolve known graph entities automatically
    (via ``EntityResolver``) or from an explicit ``known_entities`` set.
    """

    # English stopwords + noisy generic adjectives/verbs for full-text query hygiene
    STOPWORDS = {
        "what", "which", "where", "how", "who", "when", "why",
        "is", "are", "was", "were", "be", "been", "being",
        "have", "has", "had", "do", "does", "did",
        "a", "an", "the", "and", "or", "but", "if", "because",
        "in", "on", "at", "to", "from", "by", "for", "with",
        "about", "against", "between", "into", "through",
        "during", "before", "after", "above", "below",
        "of", "that", "this", "these", "those", "it", "its",
        "they", "them", "their", "he", "him", "his", "she", "her",
        "can", "could", "should", "would", "may", "might", "must",
        "i", "you", "we", "my", "your", "our",
        "does", "work", "best", "make", "used", "using", "many", "much",
    }

    INTENT_KEYWORDS = {
        "risk": {"risk", "exposed", "exposure", "hazard", "vulnerable", "severity", "flash", "flood", "flooding"},
        "infrastructure": {"infrastructure", "asset", "pump", "drainage", "drains", "canal", "road", "roads", "bridge", "bridges", "station", "underpass", "underpasses", "dam", "dams", "levee", "levees", "buildings"},
        "mitigation": {"mitigation", "measure", "reduce", "prevent", "improve", "improvement", "safety", "plan", "preparedness"},
        "budget": {"budget", "funding", "fund", "cost", "allocation", "approved"},
        "policy": {"policy", "regulate", "requirement", "rule", "law", "compliance", "insurance", "nfip", "fema"},
        "provenance": {"evidence", "support", "recommendation", "originate", "source", "document", "claim"},
    }

    def __init__(
        self,
        known_entities: Set[str] | None = None,
        *,
        entity_resolver: EntityResolver | None = None,
    ) -> None:
        self.known_entities = {e.lower() for e in (known_entities or [])}
        self._entity_resolver = entity_resolver

    def analyze(self, query: str) -> QueryAnalysis:
        """Analyze the query and return structured QueryAnalysis."""
        normalized_query = self._normalize(query)
        keywords = self._extract_keywords(normalized_query)

        resolved_dicts: tuple[dict[str, object], ...] = ()
        ambiguous_dicts: tuple[dict[str, object], ...] = ()
        if self._entity_resolver is not None:
            res = self._entity_resolver.resolve(query)
            entities = list(res.resolved_names)
            resolved_dicts = res.resolved_entities
            ambiguous_dicts = res.ambiguous_entities
        else:
            entities = self._extract_entities(normalized_query)

        intent = self._determine_intent(keywords)

        return QueryAnalysis(
            original_query=query,
            normalized_query=normalized_query,
            query_type="natural_language",
            entities=tuple(entities),
            keywords=tuple(keywords),
            retrieval_intent=intent,
            resolved_entities=resolved_dicts,
            ambiguous_entities=ambiguous_dicts,
        )

    def _normalize(self, text: str) -> str:
        text = text.lower()
        text = re.sub(r"[^\w\s]", "", text)
        return re.sub(r"\s+", " ", text).strip()

    def _extract_keywords(self, normalized_query: str) -> list[str]:
        words = normalized_query.split()
        return [w for w in words if w not in self.STOPWORDS and len(w) > 2]

    def _extract_entities(self, normalized_query: str) -> list[str]:
        found: list[str] = []
        if not self.known_entities:
            return found
        for entity in sorted(self.known_entities, key=lambda s: (-len(s), s)):
            pattern = re.compile(rf"\b{re.escape(entity)}\b")
            if pattern.search(normalized_query):
                found.append(entity)
        return found

    def _determine_intent(self, keywords: list[str]) -> str:
        intent_scores = {intent: 0 for intent in self.INTENT_KEYWORDS}
        for word in keywords:
            for intent, intent_words in self.INTENT_KEYWORDS.items():
                if word in intent_words:
                    intent_scores[intent] += 1
        max_intent = max(intent_scores, key=intent_scores.get)
        if intent_scores[max_intent] > 0:
            return max_intent
        return "general"
