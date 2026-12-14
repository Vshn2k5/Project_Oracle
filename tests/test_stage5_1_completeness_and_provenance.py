"""
Regression tests for Stage 5.1:
- Completeness-aware validation (SUSPICIOUS_EMPTY vs LEGITIMATE_ABSTENTION vs INCOMPLETE_EXTRACTION)
- Bounded single-shot conditional recovery (no nested retry loops)
- Claim extraction prompt coverage & provenance verification
- Semantic quote-endpoint alignment (catching Ward 12 ADDRESSES budget-only quote)
- Separate raw vs accepted evaluation metrics & aggregate summary separation
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from src.extraction.evaluation import (
    run_resilient_evaluation_batch,
    summarize_evaluation_batch,
)
from src.extraction.llm import LLMProviderError, OpenAICompatibleLLMProvider
from src.extraction.ontology import (
    CompletenessStatus,
    QualityGateStatus,
    assess_source_relevance,
    check_relationship_evidence_alignment,
)
from src.extraction.pipeline import ExtractionPipeline
from src.extraction.prompts import (
    PROMPT_VERSION,
    build_flood_extraction_messages,
    inspect_prompt_construction,
)
from src.extraction.schemas import DocumentExtractionSchema
from src.models.document import DocumentChunk

REFERENCE_PATH = Path(__file__).parent / "fixtures" / "flood_extraction_reference.json"
HELDOUT_PATH = Path(__file__).parent / "fixtures" / "flood_extraction_heldout.json"


class _SequencedTransport:
    def __init__(self, chat_responses: list[tuple[int, Any] | Exception]) -> None:
        self.chat_responses = list(chat_responses)
        self.chat_calls: list[dict[str, Any]] = []

    def __call__(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any] | None,
        timeout_seconds: float,
    ) -> tuple[int, str]:
        if url.endswith("/models"):
            return 200, json.dumps({"data": [{"id": "qwen3.5-9b", "max_model_len": 2048}]})
        if url.endswith("/tokenize"):
            assert payload is not None
            toks = max(20, sum(len(m["content"]) for m in payload["messages"]) // 4)
            return 200, json.dumps({"count": toks, "max_model_len": 2048})
        if url.endswith("/chat/completions"):
            self.chat_calls.append(payload or {})
            if not self.chat_responses:
                raise AssertionError("Unexpected extra /chat/completions call")
            nxt = self.chat_responses.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            status, body = nxt
            return status, body if isinstance(body, str) else json.dumps(body)
        raise AssertionError(f"Unexpected URL: {url}")


def _ok(obj: dict[str, Any], pt: int = 350, ct: int = 120) -> tuple[int, dict[str, Any]]:
    return (
        200,
        {
            "model": "qwen3.5-9b",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": json.dumps(obj)},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct},
        },
    )


class TestCompletenessAndAbstentionValidation:
    def test_relevant_pdf_chunk_empty_extraction_flagged_suspicious_not_accepted(self) -> None:
        ref = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))
        pdf_ex = next(e for e in ref["examples"] if e["example_id"] == "floods_pdf_p04_c0006")
        rel = assess_source_relevance(pdf_ex["source_text"])
        assert rel.is_likely_domain_relevant is True
        assert rel.is_preliminary_indicator is True

        empty = {"entities": [], "relationships": [], "claims": []}
        # Primary returns empty, bounded single recovery also returns empty -> SUSPICIOUS_EMPTY, NOT ACCEPTED
        transport = _SequencedTransport([_ok(empty), _ok(empty)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        pipeline = ExtractionPipeline(provider, enable_conditional_recovery=True)
        chunk = DocumentChunk("DOC-47556119c8318226-P04-C0006", "DOC-47556119c8318226", "data/raw/Floods.pdf", 4, 6, pdf_ex["source_text"])
        out = pipeline.extract_from_chunk(chunk, raise_on_error=True)

        dec = pipeline.last_quality_gate_decision
        assert dec is not None
        assert dec.status == QualityGateStatus.REVIEW_REQUIRED
        assert dec.completeness_status == CompletenessStatus.SUSPICIOUS_EMPTY
        assert dec.safe_for_persistence is False
        assert out == {"entities": [], "relationships": [], "claims": [], "evidence": []}
        # Strictly 1 primary + 1 bounded recovery = 2 total calls
        assert len(transport.chat_calls) == 2
        assert pipeline.last_execution_telemetry["total_llm_calls"] == 2
        assert pipeline.last_execution_telemetry["recovery_attempted"] is True

    def test_legitimate_weather_abstention_accepted_with_single_call(self) -> None:
        ref = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))
        wx_ex = next(e for e in ref["examples"] if e["example_id"] == "synthetic_weather_only_abstention")
        rel = assess_source_relevance(wx_ex["source_text"])
        assert rel.is_likely_domain_relevant is False

        empty = {"entities": [], "relationships": [], "claims": []}
        transport = _SequencedTransport([_ok(empty)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        pipeline = ExtractionPipeline(provider, enable_conditional_recovery=True)
        chunk = DocumentChunk("C-WX", "D-WX", "wx", 1, 0, wx_ex["source_text"])
        pipeline.extract_from_chunk(chunk, raise_on_error=True)

        dec = pipeline.last_quality_gate_decision
        assert dec is not None
        assert dec.status == QualityGateStatus.ACCEPTED
        assert dec.completeness_status == CompletenessStatus.LEGITIMATE_ABSTENTION
        assert dec.safe_for_persistence is True
        # Must NOT trigger any recovery call on irrelevant text
        assert len(transport.chat_calls) == 1
        assert pipeline.last_execution_telemetry["recovery_attempted"] is False


class TestConditionalRecoveryAndBounds:
    def test_suspicious_empty_recovers_entities_and_claims_in_one_bounded_call(self) -> None:
        src = (
            "Densely populated areas have a high risk for flash floods. "
            "During periods of heavy rainfall, storm drains may become\noverwhelmed and flood roads and buildings."
        )
        empty = {"entities": [], "relationships": [], "claims": []}
        recovered = {
            "entities": [
                {"name": "densely populated areas", "entity_type": "Zone", "properties": {}, "confidence": 0.9},
                {"name": "flash floods", "entity_type": "Risk", "properties": {}, "confidence": 0.9},
                {"name": "storm drains", "entity_type": "Infrastructure", "properties": {}, "confidence": 0.9},
            ],
            "relationships": [
                {
                    "source_entity": "densely populated areas",
                    "relationship_type": "HAS_RISK",
                    "target_entity": "flash floods",
                    "evidence_quote": "Densely populated areas have a high risk for flash floods.",
                    "confidence": 0.9,
                }
            ],
            "claims": [
                {
                    "claim_text": "Densely populated areas have a high risk for flash floods.",
                    "subject_entity": "densely populated areas",
                    "evidence_quote": "Densely populated areas have a high risk for flash floods.",
                    "confidence": 0.9,
                }
            ],
        }
        transport = _SequencedTransport([_ok(empty), _ok(recovered)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        pipeline = ExtractionPipeline(provider, enable_conditional_recovery=True)
        out = pipeline.extract_from_chunk(DocumentChunk("C-PDF", "D-PDF", "Floods.pdf", 4, 6, src), raise_on_error=True)

        assert len(out["entities"]) == 3
        assert len(out["relationships"]) == 1
        assert len(out["claims"]) == 1
        assert len(out["evidence"]) == 1
        assert pipeline.last_execution_telemetry["recovery_succeeded"] is True
        assert pipeline.last_execution_telemetry["total_llm_calls"] == 2
        assert pipeline.last_provenance_report is not None
        assert pipeline.last_provenance_report.provenance_complete is True

    def test_missing_claims_triggers_single_claims_recovery_preserving_primary_graph(self) -> None:
        src = (
            "Ward 12 experiences recurring monsoon flooding. "
            "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh."
        )
        primary_no_claims = {
            "entities": [
                {"name": "Ward 12", "entity_type": "Zone", "properties": {}, "confidence": 0.9},
                {"name": "monsoon flooding", "entity_type": "Risk", "properties": {}, "confidence": 0.9},
                {"name": "drainage rehabilitation project", "entity_type": "Project", "properties": {}, "confidence": 0.9},
                {"name": "INR 25 lakh", "entity_type": "Budget", "properties": {}, "confidence": 0.9},
            ],
            "relationships": [
                {
                    "source_entity": "Ward 12",
                    "relationship_type": "HAS_RISK",
                    "target_entity": "monsoon flooding",
                    "evidence_quote": "Ward 12 experiences recurring monsoon flooding.",
                    "confidence": 0.9,
                }
            ],
            "claims": [],
        }
        claims_recovery = {
            "entities": [],
            "relationships": [],
            "claims": [
                {
                    "claim_text": "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
                    "subject_entity": "drainage rehabilitation project",
                    "evidence_quote": "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
                    "confidence": 0.9,
                }
            ],
        }
        transport = _SequencedTransport([_ok(primary_no_claims), _ok(claims_recovery)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        pipeline = ExtractionPipeline(provider, enable_conditional_recovery=True)
        out = pipeline.extract_from_chunk(DocumentChunk("C1", "D1", "w12", 1, 0, src), raise_on_error=True)

        assert len(out["entities"]) == 4
        assert len(out["relationships"]) == 1
        assert len(out["claims"]) == 1
        assert len(out["evidence"]) == 1
        assert pipeline.last_execution_telemetry["recovery_reason"] == "claims_only"
        assert pipeline.last_execution_telemetry["total_llm_calls"] == 2
        assert pipeline.last_quality_gate_decision is not None
        assert pipeline.last_quality_gate_decision.status == QualityGateStatus.ACCEPTED
        assert pipeline.last_quality_gate_decision.completeness_status == CompletenessStatus.VALID_NON_EMPTY

    def test_recovery_failure_does_not_nest_retries(self) -> None:
        src = "Densely populated areas have a high risk for flash floods and storm drains flood roads."
        empty = {"entities": [], "relationships": [], "claims": []}
        # Recovery call returns truncated JSON — must NOT retry inside recovery (max_retries_override=0)!
        truncated = (
            200,
            {
                "model": "qwen3.5-9b",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": '{"entities": ['}, "finish_reason": "length"}],
                "usage": {"prompt_tokens": 300, "completion_tokens": 500, "total_tokens": 800},
            },
        )
        transport = _SequencedTransport([_ok(empty), truncated])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        pipeline = ExtractionPipeline(provider, enable_conditional_recovery=True)
        pipeline.extract_from_chunk(DocumentChunk("C1", "D1", "s", 1, 0, src), raise_on_error=True)
        # Strictly 1 primary + 1 single recovery attempt (zero nested retries!)
        assert len(transport.chat_calls) == 2
        assert pipeline.last_quality_gate_decision is not None
        assert pipeline.last_quality_gate_decision.completeness_status == CompletenessStatus.SUSPICIOUS_EMPTY


class TestSemanticAlignmentAndEvaluationReporting:
    def test_ward12_addresses_with_budget_only_quote_is_quarantined(self) -> None:
        """Replays the exact live v3.0 Ward 12 defect where ADDRESSES cited only the budget sentence."""
        v = check_relationship_evidence_alignment(
            source_name="proposed drainage rehabilitation project",
            relationship_type="ADDRESSES",
            target_name="monsoon flooding",
            evidence_quote="A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
        )
        assert any("EVIDENCE_MISSING_ENDPOINT_MENTION" in msg for msg in v)

    def test_v3_1_prompt_explicitly_requests_claims_and_avoids_false_abstention(self) -> None:
        assert PROMPT_VERSION == "oracle-flood-extraction-v3.1"
        norm = inspect_prompt_construction("Sample text.", compact_mode=False)
        comp = inspect_prompt_construction("Sample text.", compact_mode=True)
        assert "CLAIMS" in norm["messages"][0]["content"]
        assert "Claims:" in comp["messages"][0]["content"]
        assert "BOTH named and general" in norm["messages"][0]["content"]
        assert comp["system_chars"] < norm["system_chars"] * 0.65

    def test_evaluation_separates_raw_vs_accepted_and_relevant_vs_abstention(self) -> None:
        ref = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))
        heldout = json.loads(HELDOUT_PATH.read_text(encoding="utf-8"))
        assert len(heldout["examples"]) == 2

        w12 = ref["examples"][0]
        wx = ref["examples"][3]

        # On Ward 12: raw output includes bad ADDRESSES edge (budget-only quote); accepted filters it out!
        w12_resp = {
            "entities": [
                {"name": "Ward 12", "entity_type": "Zone", "properties": {}, "confidence": 0.9},
                {"name": "monsoon flooding", "entity_type": "Risk", "properties": {}, "confidence": 0.9},
                {"name": "blocked stormwater drains", "entity_type": "Infrastructure", "properties": {}, "confidence": 0.9},
                {"name": "drainage rehabilitation project", "entity_type": "Project", "properties": {}, "confidence": 0.9},
                {"name": "INR 25 lakh", "entity_type": "Budget", "properties": {}, "confidence": 0.9},
            ],
            "relationships": [
                {
                    "source_entity": "Ward 12",
                    "relationship_type": "HAS_RISK",
                    "target_entity": "monsoon flooding",
                    "evidence_quote": "Ward 12 experiences recurring monsoon flooding.",
                    "confidence": 0.9,
                },
                {
                    "source_entity": "drainage rehabilitation project",
                    "relationship_type": "ADDRESSES",
                    "target_entity": "monsoon flooding",
                    "evidence_quote": "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
                    "confidence": 0.9,
                },
            ],
            "claims": [
                {
                    "claim_text": "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
                    "subject_entity": "drainage rehabilitation project",
                    "evidence_quote": "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
                    "confidence": 0.9,
                }
            ],
        }
        transport = _SequencedTransport([_ok(w12_resp), _ok({"entities": [], "relationships": [], "claims": []})])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            transport=transport,
        )
        pipeline = ExtractionPipeline(provider, enable_conditional_recovery=True)
        records = run_resilient_evaluation_batch(pipeline=pipeline, examples=[w12, wx])
        summary = summarize_evaluation_batch(records)

        r_w12, r_wx = records
        # Raw had 2 rels (precision 0.5); accepted filtered the bad ADDRESSES edge -> precision 1.0, F1 1.0!
        assert r_w12.raw_metrics is not None and r_w12.accepted_metrics is not None
        assert r_w12.raw_metrics["relationship_precision"] == 0.5
        assert r_w12.accepted_metrics["relationship_precision"] == 1.0
        assert r_w12.accepted_metrics["relationship_f1"] == 1.0
        assert r_w12.quarantined_count == 1
        assert r_w12.accepted_domain_counts["claims"] == 1
        assert r_w12.accepted_domain_counts["evidence"] == 1

        # Weather-only separated cleanly in aggregate summary
        assert r_wx.correct_abstention is True
        assert summary["relevant_examples"]["count"] == 1
        assert summary["relevant_examples"]["false_abstentions"] == 0
        assert summary["abstention_examples"]["count"] == 1
        assert summary["abstention_examples"]["correct_abstentions"] == 1
        assert summary["neo4j_writes"] == 0
