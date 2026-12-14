"""
Regression tests for Stage 5B: Prompt Compression, Genuine Compact-Mode Reduction,
Dynamic Context Budgeting, Sentence-Boundary Segmentation Fallback, and
Resilient Evaluation Harness.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from src.extraction.evaluation import run_resilient_evaluation_batch
from src.extraction.llm import (
    LLMFailureCategory,
    LLMProviderError,
    OpenAICompatibleLLMProvider,
)
from src.extraction.ontology import QualityGateStatus
from src.extraction.pipeline import ExtractionPipeline, segment_text_by_sentences
from src.extraction.prompts import (
    PROMPT_VERSION,
    build_flood_extraction_messages,
    inspect_prompt_construction,
)
from src.extraction.schemas import DocumentExtractionSchema
from src.models.document import DocumentChunk

REFERENCE_DATASET_PATH = (
    Path(__file__).parent / "fixtures" / "flood_extraction_reference.json"
)


class _TokenAwareMockTransport:
    """Mock transport whose /tokenize count scales deterministically with message length."""

    def __init__(
        self,
        *,
        max_model_len: int = 2048,
        chat_responses: list[tuple[int, Any] | Exception] | None = None,
        chars_per_token: float = 4.0,
    ) -> None:
        self.max_model_len = max_model_len
        self.chat_responses = list(chat_responses or [])
        self.chars_per_token = chars_per_token
        self.calls: list[dict[str, Any]] = []

    def __call__(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any] | None,
        timeout_seconds: float,
    ) -> tuple[int, str]:
        self.calls.append({"method": method, "url": url, "payload": payload})
        if url.endswith("/models"):
            return 200, json.dumps(
                {"data": [{"id": "qwen3.5-9b", "max_model_len": self.max_model_len}]}
            )
        if url.endswith("/tokenize"):
            assert payload is not None
            total_chars = sum(len(m["content"]) for m in payload["messages"])
            est_tokens = max(10, int(round(total_chars / self.chars_per_token)) + 16)
            return 200, json.dumps(
                {"count": est_tokens, "max_model_len": self.max_model_len}
            )
        if url.endswith("/chat/completions"):
            if not self.chat_responses:
                raise AssertionError("Unexpected extra /chat/completions call")
            nxt = self.chat_responses.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            status, body = nxt
            return status, body if isinstance(body, str) else json.dumps(body)
        raise AssertionError(f"Unexpected URL: {url}")


def _chat_resp(
    content: str,
    *,
    finish_reason: str = "stop",
    prompt_tokens: int = 400,
    completion_tokens: int = 250,
) -> tuple[int, dict[str, Any]]:
    return (
        200,
        {
            "model": "qwen3.5-9b",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": finish_reason,
                }
            ],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
        },
    )


class TestPromptCompressionAndCompactMode:
    def test_v3_compact_mode_genuinely_reduces_prompt_without_arbitrary_caps(self) -> None:
        passage = (
            "Ward 12 experiences recurring monsoon flooding. "
            "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh."
        )
        norm_info = inspect_prompt_construction(passage, compact_mode=False)
        comp_info = inspect_prompt_construction(passage, compact_mode=True)

        assert PROMPT_VERSION.startswith("oracle-flood-extraction-v3.")
        assert norm_info["prompt_mode"] == "normal"
        assert comp_info["prompt_mode"] == "compact"
        # Compact mode must be strictly and substantially shorter than normal mode
        assert comp_info["system_chars"] < norm_info["system_chars"] * 0.70
        assert comp_info["total_chars"] < norm_info["total_chars"]
        # Must NOT impose arbitrary entity/relationship count limits
        comp_sys = comp_info["messages"][0]["content"]
        assert "<= 10" not in comp_sys and "<= 6" not in comp_sys and "<= 4" not in comp_sys
        # Must preserve core ontology entity & relationship labels
        for tok in ("Zone", "Risk", "Infrastructure", "Mitigation", "Budget", "Policy", "Project", "HAS_RISK", "FUNDS", "LOCATED_IN"):
            assert tok in comp_sys

    def test_generic_provider_compact_mode_also_genuinely_reduces_prompt(self) -> None:
        norm = OpenAICompatibleLLMProvider._build_extraction_messages("Sample text.", compact_mode=False)
        comp = OpenAICompatibleLLMProvider._build_extraction_messages("Sample text.", compact_mode=True)
        assert len(comp[0]["content"]) < len(norm[0]["content"])
        assert len(comp[1]["content"]) < len(norm[1]["content"])

    def test_compact_retry_increases_output_budget_and_records_full_attempt_telemetry(self) -> None:
        valid_json = json.dumps(
            {
                "entities": [
                    {"name": "Ward 12", "entity_type": "Zone", "properties": {}, "confidence": 0.9},
                    {"name": "monsoon flooding", "entity_type": "Risk", "properties": {}, "confidence": 0.9},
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
        )
        transport = _TokenAwareMockTransport(
            max_model_len=2048,
            chat_responses=[
                _chat_resp('{"entities": [', finish_reason="length", prompt_tokens=420, completion_tokens=1564),
                _chat_resp(valid_json, finish_reason="stop", prompt_tokens=260, completion_tokens=180),
            ],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        res = provider.extract_structured_data(
            "Ward 12 experiences recurring monsoon flooding.",
            DocumentExtractionSchema,
            messages_builder=build_flood_extraction_messages,
        )
        assert len(res.entities) == 2
        meta = provider.last_extraction_metadata
        assert meta is not None
        assert len(meta["attempt_log"]) == 2
        a1, a2 = meta["attempt_log"]
        assert a1["prompt_mode"] == "normal"
        assert a2["prompt_mode"] == "compact"
        # Compact attempt genuinely has fewer prompt tokens and strictly larger output budget
        assert a2["tokenized_prompt_tokens"] < a1["tokenized_prompt_tokens"]
        assert a2["allocated_max_tokens"] > a1["allocated_max_tokens"]
        assert a1["finish_reason"] == "length"
        assert a2["finish_reason"] == "stop"
        assert a1["completion_tokens"] == 1564
        assert a2["completion_tokens"] == 180
        assert a1["served_max_model_len"] == 2048
        assert a1["safety_margin_tokens"] == 64

    def test_broken_compact_builder_that_inflates_prompt_aborts_retry_cleanly(self) -> None:
        def bloating_builder(text: str, *, compact_mode: bool = False, retry_feedback: str | None = None):
            base = "Extract JSON."
            if compact_mode:
                base += " " + ("extra bloated instruction " * 40)
            return [{"role": "system", "content": base}, {"role": "user", "content": text}]

        transport = _TokenAwareMockTransport(
            max_model_len=2048,
            chat_responses=[_chat_resp('{"entities": [', finish_reason="length")],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.extract_structured_data(
                "Ward 12 floods.",
                DocumentExtractionSchema,
                messages_builder=bloating_builder,
            )
        assert exc_info.value.category == LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT.value
        # Must NOT have issued a wasted second completion request
        chat_calls = [c for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 1


class TestSegmentationFallbackAndResilientHarness:
    def test_sentence_segmentation_preserves_offsets_and_overlap(self) -> None:
        ref_data = json.loads(REFERENCE_DATASET_PATH.read_text(encoding="utf-8"))
        pdf_text = next(e for e in ref_data["examples"] if e["example_id"] == "floods_pdf_p04_c0006")["source_text"]
        segs = segment_text_by_sentences(pdf_text, max_segment_chars=550, overlap_sentences=1)
        assert len(segs) >= 2
        for start, end, seg_text in segs:
            assert pdf_text[start:end] == seg_text
        # Overlap check: second segment starts before first segment ends
        assert segs[1][0] < segs[0][1]

    def test_pipeline_segmentation_fallback_deduplicates_and_enforces_quality_gate(self) -> None:
        src = (
            "Ward 12 experiences recurring monsoon flooding. "
            "Storm drains in Ward 12 are frequently blocked during heavy rain. "
            "A sanctioned grant of INR 40 lakh funds drainage desilting to address monsoon flooding."
        )
        seg1_json = json.dumps(
            {
                "entities": [
                    {"name": "Ward 12", "entity_type": "Zone", "properties": {}, "confidence": 0.9},
                    {"name": "monsoon flooding", "entity_type": "Risk", "properties": {}, "confidence": 0.9},
                    {"name": "rain", "entity_type": "Infrastructure", "properties": {}, "confidence": 0.9},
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
        )
        seg2_json = json.dumps(
            {
                "entities": [
                    {"name": "Ward 12", "entity_type": "Zone", "properties": {}, "confidence": 0.9},
                    {"name": "INR 40 lakh", "entity_type": "Budget", "properties": {}, "confidence": 0.9},
                    {"name": "drainage desilting", "entity_type": "Mitigation", "properties": {}, "confidence": 0.9},
                ],
                "relationships": [
                    {
                        "source_entity": "INR 40 lakh",
                        "relationship_type": "FUNDS",
                        "target_entity": "drainage desilting",
                        "evidence_quote": "A sanctioned grant of INR 40 lakh funds drainage desilting to address monsoon flooding.",
                        "confidence": 0.9,
                    }
                ],
                "claims": [],
            }
        )
        # Single-pass normal + compact both truncate -> triggers Strategy C 2-segment fallback
        transport = _TokenAwareMockTransport(
            max_model_len=2048,
            chat_responses=[
                _chat_resp('{"entities": [', finish_reason="length"),
                _chat_resp('{"entities": [', finish_reason="length"),
                _chat_resp(seg1_json, finish_reason="stop"),
                _chat_resp(seg2_json, finish_reason="stop"),
            ],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        pipeline = ExtractionPipeline(
            provider,
            enable_segmentation_fallback=True,
            max_segment_chars=160,
            enable_conditional_recovery=False,
        )
        chunk = DocumentChunk("CHUNK-1", "DOC-1", "test.pdf", 4, 0, src)
        accepted = pipeline.extract_from_chunk(chunk, raise_on_error=True)

        assert pipeline.last_segmentation_info["used"] is True
        assert pipeline.last_segmentation_info["segment_count"] >= 2
        # Deduplicated Ward 12, quarantined invalid Infrastructure 'rain', preserved valid HAS_RISK + FUNDS
        names = [e.name for e in accepted["entities"]]
        assert names.count("ward 12") == 1
        assert "rain" not in names
        assert {r.relationship_type for r in accepted["relationships"]} == {"HAS_RISK", "FUNDS"}
        assert all(e.source_chunk_id == "CHUNK-1" for e in accepted["entities"])
        assert pipeline.last_quality_gate_decision is not None
        assert pipeline.last_quality_gate_decision.status == QualityGateStatus.REVIEW_REQUIRED

    def test_resilient_evaluation_harness_continues_after_failure_and_never_fakes_empty_success(self) -> None:
        empty_valid_json = json.dumps({"entities": [], "relationships": [], "claims": []})
        # Example 1 fails with repeated truncation (CONTEXT_WINDOW_INSUFFICIENT); Example 2 succeeds as legitimate empty extraction
        transport = _TokenAwareMockTransport(
            max_model_len=2048,
            chat_responses=[
                _chat_resp('{"entities": [', finish_reason="length"),
                _chat_resp('{"entities": [', finish_reason="length"),
                _chat_resp(empty_valid_json, finish_reason="stop"),
            ],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        pipeline = ExtractionPipeline(provider, enable_segmentation_fallback=False)

        examples = [
            {
                "example_id": "failing_example",
                "source_name": "test",
                "source_text": "Ward 12 experiences recurring monsoon flooding.",
                "expected_entities": [{"name": "Ward 12", "entity_type": "Zone"}],
                "expected_relationships": [],
            },
            {
                "example_id": "legitimate_empty_example",
                "source_name": "test",
                "source_text": "Warm moist air rises over steep terrain.",
                "expected_entities": [],
                "expected_relationships": [],
            },
        ]
        results = run_resilient_evaluation_batch(pipeline=pipeline, examples=examples)
        assert len(results) == 2

        r1, r2 = results
        # Example 1 explicitly recorded as FAILED — NEVER counted as empty success
        assert r1.status == "FAILED"
        assert r1.failure_category == LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT.value
        assert r1.safe_for_persistence is False
        assert r1.metrics is None
        assert r1.neo4j_writes == 0

        # Example 2 continued cleanly and passed as legitimate ACCEPTED empty extraction
        assert r2.status == "SUCCEEDED"
        assert r2.quality_gate_status == QualityGateStatus.ACCEPTED.value
        assert r2.safe_for_persistence is True
        assert r2.metrics is not None
        assert r2.metrics["entity_f1"] == 1.0
        assert r2.neo4j_writes == 0
