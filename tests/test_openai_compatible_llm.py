"""
Unit and regression tests for OpenAICompatibleLLMProvider, factory selection,
and ExtractionPipeline compatibility.

All tests run completely offline using an injected mock HTTP transport —
zero GPU, live inference server, or Neo4j access required.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from src.config.settings import Settings
from src.extraction.llm import (
    LLMFailureCategory,
    LLMProviderError,
    OpenAICompatibleLLMProvider,
    create_llm_provider,
)
from src.extraction.pipeline import ExtractionPipeline
from src.extraction.schemas import DocumentExtractionSchema
from src.models.document import DocumentChunk


SYNTHETIC_PASSAGE = (
    "Ward 12 experiences recurring monsoon flooding. "
    "The municipal engineering department identified blocked stormwater drains as a contributing factor. "
    "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh."
)

VALID_EXTRACTION_PAYLOAD: dict[str, Any] = {
    "entities": [
        {
            "name": "Ward 12",
            "entity_type": "Zone",
            "properties": {},
            "confidence": 0.98,
        },
        {
            "name": "monsoon flooding",
            "entity_type": "Risk",
            "properties": {"frequency": "recurring"},
            "confidence": 0.96,
        },
        {
            "name": "blocked stormwater drains",
            "entity_type": "Infrastructure",
            "properties": {},
            "confidence": 0.95,
        },
        {
            "name": "drainage rehabilitation project",
            "entity_type": "Project",
            "properties": {"status": "proposed"},
            "confidence": 0.95,
        },
        {
            "name": "INR 25 lakh",
            "entity_type": "Budget",
            "properties": {},
            "confidence": 0.99,
        },
    ],
    "relationships": [
        {
            "source_entity": "Ward 12",
            "relationship_type": "HAS_RISK",
            "target_entity": "monsoon flooding",
            "evidence_quote": "Ward 12 experiences recurring monsoon flooding.",
            "confidence": 0.97,
        },
        {
            "source_entity": "INR 25 lakh",
            "relationship_type": "FUNDS",
            "target_entity": "drainage rehabilitation project",
            "evidence_quote": "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
            "confidence": 0.96,
        },
    ],
    "claims": [
        {
            "claim_text": "Ward 12 experiences recurring monsoon flooding.",
            "subject_entity": "Ward 12",
            "evidence_quote": "Ward 12 experiences recurring monsoon flooding.",
            "confidence": 0.98,
        }
    ],
}


class _MockTransport:
    """Deterministic in-memory transport recording every HTTP request."""

    def __init__(
        self,
        *,
        models_response: tuple[int, Any] = (
            200,
            {"object": "list", "data": [{"id": "qwen3.5-9b", "max_model_len": 2048}]},
        ),
        tokenize_response: tuple[int, Any] = (
            200,
            {"count": 180, "max_model_len": 2048, "tokens": [1] * 180},
        ),
        chat_responses: list[tuple[int, Any] | Exception] | None = None,
    ) -> None:
        self.models_response = models_response
        self.tokenize_response = tokenize_response
        self.chat_responses = list(chat_responses or [])
        self.calls: list[dict[str, Any]] = []

    def __call__(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any] | None,
        timeout_seconds: float,
    ) -> tuple[int, str]:
        self.calls.append(
            {
                "method": method,
                "url": url,
                "headers": dict(headers),
                "payload": payload,
                "timeout_seconds": timeout_seconds,
            }
        )
        if url.endswith("/models"):
            return self._emit(self.models_response)
        if url.endswith("/tokenize"):
            return self._emit(self.tokenize_response)
        if url.endswith("/chat/completions"):
            if not self.chat_responses:
                raise AssertionError("Unexpected extra /chat/completions call")
            next_item = self.chat_responses.pop(0)
            if isinstance(next_item, Exception):
                raise next_item
            return self._emit(next_item)
        raise AssertionError(f"Unexpected URL in test transport: {url}")

    @staticmethod
    def _emit(resp: tuple[int, Any]) -> tuple[int, str]:
        status, body = resp
        if isinstance(body, str):
            return status, body
        return status, json.dumps(body)


def _chat_ok(
    content: str,
    *,
    finish_reason: str = "stop",
    prompt_tokens: int = 180,
    completion_tokens: int = 240,
    reasoning_content: str | None = None,
) -> tuple[int, dict[str, Any]]:
    msg: dict[str, Any] = {"role": "assistant", "content": content}
    if reasoning_content is not None:
        msg["reasoning_content"] = reasoning_content
    return (
        200,
        {
            "id": "chatcmpl-test",
            "model": "qwen3.5-9b",
            "choices": [{"index": 0, "message": msg, "finish_reason": finish_reason}],
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
        },
    )


class TestProviderConfigurationAndFactory:
    def test_factory_creates_openai_compatible_provider(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            llm_provider="openai_compatible",
            llm_base_url="http://127.0.0.1:8000/v1/",
            llm_model="qwen3.5-9b",
            llm_api_key=None,
            llm_timeout_seconds=120.0,
            llm_max_retries=2,
            llm_enable_thinking=False,
        )
        provider = create_llm_provider(settings)
        assert isinstance(provider, OpenAICompatibleLLMProvider)
        assert provider.base_url == "http://127.0.0.1:8000/v1"
        assert provider.model_name == "qwen3.5-9b"
        assert provider.timeout_seconds == 120.0
        assert provider.max_retries == 2
        assert provider.chat_template_kwargs == {"enable_thinking": False}

    def test_factory_omits_reasoning_kwargs_when_not_configured(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            llm_provider="openai_compatible",
            llm_base_url="http://127.0.0.1:8000/v1",
            llm_model="generic-model",
        )
        provider = create_llm_provider(settings)
        assert isinstance(provider, OpenAICompatibleLLMProvider)
        assert provider.chat_template_kwargs is None

    def test_factory_requires_base_url_for_openai_compatible(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            llm_provider="openai_compatible",
            llm_base_url=None,
            llm_model="qwen3.5-9b",
        )
        with pytest.raises(ValueError, match="LLM_BASE_URL"):
            create_llm_provider(settings)

    def test_factory_rejects_unknown_provider_without_fallback(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            llm_provider="unknown-provider",
        )
        with pytest.raises(ValueError, match="Unsupported LLM provider"):
            create_llm_provider(settings)

    def test_invalid_provider_arguments_raise_value_error(self) -> None:
        with pytest.raises(ValueError, match="base_url"):
            OpenAICompatibleLLMProvider(base_url="ftp://bad", model_name="m")
        with pytest.raises(ValueError, match="model_name"):
            OpenAICompatibleLLMProvider(base_url="http://127.0.0.1:8000/v1", model_name="  ")
        with pytest.raises(ValueError, match="timeout_seconds"):
            OpenAICompatibleLLMProvider(
                base_url="http://127.0.0.1:8000/v1", model_name="m", timeout_seconds=0
            )
        with pytest.raises(ValueError, match="max_retries"):
            OpenAICompatibleLLMProvider(
                base_url="http://127.0.0.1:8000/v1", model_name="m", max_retries=-1
            )
        with pytest.raises(ValueError, match="structured_output_mode"):
            OpenAICompatibleLLMProvider(
                base_url="http://127.0.0.1:8000/v1",
                model_name="m",
                structured_output_mode="invalid",
            )


class TestRequestConstructionAndModelDiscovery:
    def test_request_payload_headers_and_single_structured_mechanism(self) -> None:
        transport = _MockTransport(
            chat_responses=[_chat_ok(json.dumps(VALID_EXTRACTION_PAYLOAD))]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            api_key="test-token-123",
            chat_template_kwargs={"enable_thinking": False},
            transport=transport,
        )

        result = provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert isinstance(result, DocumentExtractionSchema)
        assert len(result.entities) == 5

        chat_calls = [c for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 1
        req = chat_calls[0]
        assert req["headers"]["Authorization"] == "Bearer test-token-123"
        payload = req["payload"]
        assert payload["model"] == "qwen3.5-9b"
        assert payload["temperature"] == 0.0
        assert payload["stream"] is False
        assert payload["chat_template_kwargs"] == {"enable_thinking": False}
        assert payload["messages"][0]["role"] == "system"
        assert payload["messages"][1]["role"] == "user"
        # Strictly one structured-output mechanism sent
        assert "structured_outputs" in payload
        assert "response_format" not in payload
        assert payload["structured_outputs"]["json"] == DocumentExtractionSchema.model_json_schema()
        # Context budget: 2048 - 180 - 64 = 1804
        assert payload["max_tokens"] == 1804

    def test_empty_api_key_omits_authorization_header(self) -> None:
        transport = _MockTransport(chat_responses=[_chat_ok("A knowledge graph connects entities.")])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            api_key=None,
            transport=transport,
        )
        res = provider.generate_completion(
            [{"role": "user", "content": "What is a knowledge graph?"}],
            max_tokens=128,
        )
        assert res.content == "A knowledge graph connects entities."
        assert res.usage.prompt_tokens == 180
        assert all("Authorization" not in c["headers"] for c in transport.calls)

    def test_model_discovery_caches_and_rejects_missing_model(self) -> None:
        transport = _MockTransport(
            models_response=(200, {"data": [{"id": "other-model", "max_model_len": 4096}]})
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.discover_model_metadata()
        assert exc_info.value.category == LLMFailureCategory.MODEL_NOT_FOUND.value

    def test_context_budgeting_rejects_insufficient_context(self) -> None:
        transport = _MockTransport(
            models_response=(200, {"data": [{"id": "qwen3.5-9b", "max_model_len": 512}]}),
            tokenize_response=(200, {"count": 400, "max_model_len": 512}),
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            min_output_tokens=256,
            safety_margin_tokens=64,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert exc_info.value.category == LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT.value
        # Never sends a chat completion when context is already insufficient
        assert not any(c["url"].endswith("/chat/completions") for c in transport.calls)

    def test_graceful_fallback_when_tokenize_not_supported(self) -> None:
        transport = _MockTransport(
            tokenize_response=(404, {"detail": "Not Found"}),
            chat_responses=[_chat_ok(json.dumps(VALID_EXTRACTION_PAYLOAD))],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            default_max_tokens=1024,
            transport=transport,
        )
        result = provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert len(result.entities) == 5
        assert provider.last_extraction_metadata is not None
        assert provider.last_extraction_metadata["token_budget"]["tokenized_prompt_tokens"] is None
        assert provider.last_extraction_metadata["token_budget"]["allocated_max_tokens"] == 1024


class TestFailureHandlingTruncationAndRetries:
    def test_truncation_rejected_without_repair_and_retried_compact(self) -> None:
        transport = _MockTransport(
            chat_responses=[
                _chat_ok('{"entities": [{"name": "Ward 12"', finish_reason="length", completion_tokens=1804),
                _chat_ok(json.dumps(VALID_EXTRACTION_PAYLOAD), finish_reason="stop", completion_tokens=320),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        result = provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert len(result.entities) == 5
        assert provider.last_extraction_metadata is not None
        assert provider.last_extraction_metadata["attempts_used"] == 2
        assert provider.last_extraction_metadata["attempt_log"][0]["status"] == "FAILED:TRUNCATED_OUTPUT"

    def test_repeated_truncation_raises_context_insufficient(self) -> None:
        transport = _MockTransport(
            chat_responses=[
                _chat_ok('{"entities": [', finish_reason="length"),
                _chat_ok('{"entities": [', finish_reason="length"),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert exc_info.value.category == LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT.value

    def test_auto_mode_falls_back_from_structured_outputs_to_response_format_on_400(self) -> None:
        transport = _MockTransport(
            chat_responses=[
                (400, {"error": "structured_outputs not supported"}),
                _chat_ok(json.dumps(VALID_EXTRACTION_PAYLOAD)),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        result = provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert len(result.entities) == 5
        chat_calls = [c["payload"] for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 2
        assert "structured_outputs" in chat_calls[0] and "response_format" not in chat_calls[0]
        assert "response_format" in chat_calls[1] and "structured_outputs" not in chat_calls[1]

    def test_permanent_http_error_does_not_retry(self) -> None:
        transport = _MockTransport(chat_responses=[(401, {"error": "Unauthorized"})])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert exc_info.value.category == LLMFailureCategory.HTTP_ERROR.value
        chat_calls = [c for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 1

    def test_timeout_respects_bounded_retry_limit(self) -> None:
        timeout_err = LLMProviderError(
            "timed out", category=LLMFailureCategory.TIMEOUT_ERROR
        )
        transport = _MockTransport(chat_responses=[timeout_err, timeout_err, timeout_err])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert exc_info.value.category == LLMFailureCategory.TIMEOUT_ERROR.value
        chat_calls = [c for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 3

    def test_schema_validation_error_rejected_after_retries(self) -> None:
        invalid_schema_json = json.dumps(
            {
                "entities": [
                    {
                        "name": "Ward 12",
                        "entity_type": "InvalidCategory",
                        "properties": {},
                        "confidence": 0.9,
                    }
                ],
                "relationships": [],
                "claims": [],
            }
        )
        transport = _MockTransport(
            chat_responses=[
                _chat_ok(invalid_schema_json),
                _chat_ok(invalid_schema_json),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=1,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert exc_info.value.category == LLMFailureCategory.SCHEMA_VALIDATION_ERROR.value
        chat_calls = [c for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 2

    def test_invalid_json_and_empty_responses_rejected(self) -> None:
        transport = _MockTransport(
            chat_responses=[
                _chat_ok("not valid json {"),
                _chat_ok("   "),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=1,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.extract_structured_data(SYNTHETIC_PASSAGE, DocumentExtractionSchema)
        assert exc_info.value.category == LLMFailureCategory.EMPTY_RESPONSE.value

    def test_missing_choices_and_thinking_leakage_rejected(self) -> None:
        transport_empty = _MockTransport(chat_responses=[(200, {"choices": []})])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=transport_empty,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.generate_completion([{"role": "user", "content": "hi"}])
        assert exc_info.value.category == LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE.value

        transport_think = _MockTransport(
            chat_responses=[_chat_ok("Thinking Process: let me reason...")]
        )
        provider2 = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=transport_think,
        )
        with pytest.raises(LLMProviderError) as exc_info2:
            provider2.generate_completion([{"role": "user", "content": "hi"}])
        assert exc_info2.value.category == LLMFailureCategory.THINKING_LEAKAGE.value


class TestExtractionPipelineIntegrationWithOpenAICompatibleProvider:
    def test_pipeline_end_to_end_and_grounding_report(self) -> None:
        transport = _MockTransport(
            chat_responses=[_chat_ok(json.dumps(VALID_EXTRACTION_PAYLOAD))]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            chat_template_kwargs={"enable_thinking": False},
            transport=transport,
        )
        pipeline = ExtractionPipeline(provider)
        chunk = DocumentChunk(
            chunk_id="DOC-SYNTH-P01-C0000",
            document_id="DOC-SYNTH",
            source_path="synthetic",
            page_number=1,
            chunk_index=0,
            text=SYNTHETIC_PASSAGE,
        )

        extracted = pipeline.extract_from_chunk(chunk, raise_on_error=True)
        assert len(extracted["entities"]) == 5
        # Ward 12 -[:HAS_RISK]-> monsoon flooding is accepted; proposed/estimated FUNDS edge is quarantined
        assert len(extracted["relationships"]) == 1
        assert extracted["relationships"][0].relationship_type == "HAS_RISK"
        assert len(extracted["claims"]) == 1
        assert len(extracted["evidence"]) == 1
        assert pipeline.last_quality_gate_decision is not None
        assert len(pipeline.last_quality_gate_decision.quarantined_records) == 1
        assert "UNCONFIRMED_FUNDING_COMMITMENT" in pipeline.last_quality_gate_decision.quarantined_records[0].reasons[0]
        assert {e.label for e in extracted["entities"]} == {
            "Zone",
            "Risk",
            "Infrastructure",
            "Project",
            "Budget",
        }

        raw_schema = DocumentExtractionSchema.model_validate(VALID_EXTRACTION_PAYLOAD)
        report = pipeline.validate_extraction_grounding(raw_schema, SYNTHETIC_PASSAGE)
        assert report.schema_valid is True
        assert report.ontology_compatible is False  # unconfirmed FUNDS commitment flagged
        # Explicitly distinguishes lexical grounding from semantic entailment
        assert report.semantic_entailment_verified is False

    def test_grounding_report_flags_ungrounded_quotes_and_invented_numbers(self) -> None:
        pipeline = ExtractionPipeline(
            OpenAICompatibleLLMProvider(
                base_url="http://127.0.0.1:8000/v1",
                model_name="qwen3.5-9b",
                transport=_MockTransport(),
            )
        )
        bad_schema = DocumentExtractionSchema.model_validate(
            {
                "entities": [
                    {
                        "name": "Ward 12",
                        "entity_type": "Zone",
                        "properties": {"year": "2024"},
                        "confidence": 0.9,
                    }
                ],
                "relationships": [
                    {
                        "source_entity": "Ward 12",
                        "relationship_type": "HAS_RISK",
                        "target_entity": "Missing Risk",
                        "evidence_quote": "Paraphrased quote not in passage.",
                        "confidence": 0.8,
                    }
                ],
                "claims": [],
            }
        )
        report = pipeline.validate_extraction_grounding(bad_schema, SYNTHETIC_PASSAGE)
        assert report.schema_valid is True
        assert report.structurally_grounded is False
        assert len(report.dangling_relationships) == 1
        assert len(report.ungrounded_relationship_quotes) == 1
        assert report.ungrounded_numbers == ("2024",)
        assert report.semantic_entailment_verified is False
