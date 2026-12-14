"""
Targeted Regression and Traceability Suite for Project Oracle R3.1:
LLM Provider Compatibility, Shared Inference Infrastructure, Token Budgeting,
Error Classification, Secret-Safe Diagnostics, Concurrency Control, and
Future Specialist-Agent Structured Output Readiness (LLM-T01 through LLM-T36).
"""

from __future__ import annotations

import json
import logging
import socket
import threading
import time
import urllib.error
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, Field

from src.config.settings import ConfigurationError, Settings
from src.extraction.llm import (
    EvidenceBudgetItem,
    LLMFailureCategory,
    LLMProviderError,
    OpenAICompatibleLLMProvider,
    StructuredGenerationResult,
    VerificationStages,
    _default_urllib_transport,
    create_llm_provider,
    plan_evidence_token_budget,
)
from src.extraction.ontology import QualityGateStatus
from src.extraction.pipeline import ExtractionPipeline
from src.extraction.schemas import DocumentExtractionSchema
from src.models.document import DocumentChunk


class AgentRiskAssessmentDraft(BaseModel):
    """Representative specialist-agent structured output schema for R3.1 verification."""

    model_config = ConfigDict(extra="forbid")

    zone_name: str = Field(min_length=1)
    hazard_level: str = Field(pattern="^(low|moderate|high|critical)$")
    supporting_evidence_ids: list[str] = Field(min_length=1)
    identified_gaps: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class _ScriptedTransport:
    """Thread-safe scripted transport simulating an OpenAI-compatible vLLM endpoint."""

    def __init__(
        self,
        *,
        models_response: tuple[int, Any] = (
            200,
            {"data": [{"id": "qwen3.5-9b", "max_model_len": 2048}]},
        ),
        tokenize_handler: Any = None,
        chat_responses: list[Any] | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self.models_response = models_response
        self.tokenize_handler = tokenize_handler
        self.chat_responses = list(chat_responses or [])
        self.delay_seconds = delay_seconds
        self.calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self.concurrent_now = 0
        self.concurrent_peak = 0

    def __call__(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any] | None,
        timeout_seconds: float,
    ) -> tuple[int, str]:
        with self._lock:
            self.concurrent_now += 1
            if self.concurrent_now > self.concurrent_peak:
                self.concurrent_peak = self.concurrent_now
            self.calls.append(
                {
                    "method": method,
                    "url": url,
                    "headers": dict(headers),
                    "payload": json.loads(json.dumps(payload)) if payload is not None else None,
                    "timeout_seconds": timeout_seconds,
                }
            )
        try:
            if self.delay_seconds > 0:
                time.sleep(self.delay_seconds)

            if url.endswith("/models"):
                status, body = self.models_response
                return status, body if isinstance(body, str) else json.dumps(body)

            if url.endswith("/tokenize"):
                if self.tokenize_handler is not None:
                    status, body = self.tokenize_handler(payload)
                else:
                    chars = sum(len(m.get("content", "")) for m in (payload or {}).get("messages", []))
                    status, body = 200, {"count": max(20, chars // 4 + 16), "max_model_len": 2048}
                return status, body if isinstance(body, str) else json.dumps(body)

            if url.endswith("/chat/completions"):
                with self._lock:
                    if not self.chat_responses:
                        raise AssertionError("No remaining scripted /chat/completions response")
                    nxt = self.chat_responses.pop(0)
                if callable(nxt) and not isinstance(nxt, tuple):
                    nxt = nxt(payload)
                if isinstance(nxt, BaseException):
                    raise nxt
                status, body = nxt
                return status, body if isinstance(body, str) else json.dumps(body)

            raise AssertionError(f"Unexpected request URL: {url}")
        finally:
            with self._lock:
                self.concurrent_now -= 1


def _chat_response(
    content: str | None,
    *,
    finish_reason: str | None = "stop",
    prompt_tokens: int = 120,
    completion_tokens: int = 45,
) -> tuple[int, dict[str, Any]]:
    return (
        200,
        {
            "id": "chatcmpl-test",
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


class TestR31ConfigurationAndFactory:
    """Covers LLM-T01 through LLM-T05."""

    def test_llm_t01_settings_from_environment_loads_r31_fields(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr("dotenv.load_dotenv", lambda **kwargs: True)
        monkeypatch.setenv("NEO4J_URI", "bolt://localhost:7687")
        monkeypatch.setenv("NEO4J_USERNAME", "neo4j")
        monkeypatch.setenv("NEO4J_PASSWORD", "secret")
        monkeypatch.setenv("LLM_PROVIDER", "openai_compatible")
        monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:8000/v1")
        monkeypatch.setenv("LLM_MODEL", "qwen3.5-9b")
        monkeypatch.setenv("LLM_MODEL_REVISION", "acf12fac67b9591c99f97f6716a9d0e7c20bbff5")
        monkeypatch.setenv("LLM_MAX_CONCURRENT_REQUESTS", "2")
        monkeypatch.setenv("LLM_MAX_MODEL_LEN", "2048")
        monkeypatch.setenv("LLM_STRUCTURED_OUTPUT_MODE", "structured_outputs")
        monkeypatch.setenv("LLM_ENABLE_THINKING", "false")

        settings = Settings.from_environment()
        assert settings.llm_model_revision == "acf12fac67b9591c99f97f6716a9d0e7c20bbff5"
        assert settings.llm_max_concurrent_requests == 2
        assert settings.llm_max_model_len == 2048
        assert settings.llm_structured_output_mode == "structured_outputs"
        assert settings.llm_enable_thinking is False

    def test_llm_t02_invalid_r31_settings_rejected(self) -> None:
        with pytest.raises(ConfigurationError, match="llm_max_concurrent_requests"):
            Settings(
                neo4j_uri="bolt://localhost:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                llm_max_concurrent_requests=0,
            )
        with pytest.raises(ConfigurationError, match="llm_max_model_len"):
            Settings(
                neo4j_uri="bolt://localhost:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                llm_max_model_len=-100,
            )
        with pytest.raises(ConfigurationError, match="llm_structured_output_mode"):
            Settings(
                neo4j_uri="bolt://localhost:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                llm_structured_output_mode="invalid_mode",
            )
        with pytest.raises(ConfigurationError, match="llm_model_revision"):
            Settings(
                neo4j_uri="bolt://localhost:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                llm_model_revision="   ",
            )

    def test_llm_t03_url_normalization_and_malformed_url_rejection(self) -> None:
        ok = OpenAICompatibleLLMProvider(
            base_url="HTTP://127.0.0.1:8000/v1///",
            model_name="qwen3.5-9b",
        )
        assert ok.base_url == "http://127.0.0.1:8000/v1"
        assert ok._server_root_url() == "http://127.0.0.1:8000"

        for bad_url in (
            "",
            "   ",
            "http://",
            "http://:8000/v1",
            "ftp://127.0.0.1:8000/v1",
            "http://127.0.0.1:8000/v1\n",
            "http://127.0.0.1:8000/v1?token=secret",
            "http://127.0.0.1:8000/v1#frag",
        ):
            with pytest.raises(ValueError):
                OpenAICompatibleLLMProvider(base_url=bad_url, model_name="qwen3.5-9b")

    def test_llm_t04_factory_wiring_and_no_paid_api_fallback(self, tmp_path: Any) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            llm_provider="openai_compatible",
            llm_base_url="http://127.0.0.1:8000/v1",
            llm_model="qwen3.5-9b",
            llm_model_revision="acf12fac67b9591c99f97f6716a9d0e7c20bbff5",
            llm_max_concurrent_requests=2,
            llm_max_model_len=2048,
            llm_structured_output_mode="response_format",
            llm_enable_thinking=False,
        )
        provider = create_llm_provider(settings)
        assert isinstance(provider, OpenAICompatibleLLMProvider)
        assert provider.model_revision == "acf12fac67b9591c99f97f6716a9d0e7c20bbff5"
        assert provider.max_concurrent_requests == 2
        assert provider.configured_max_model_len == 2048
        assert provider.structured_output_mode == "response_format"
        assert provider.chat_template_kwargs == {"enable_thinking": False}

        # Unknown provider never falls back to paid cloud API
        bad_settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            llm_provider="unknown_vendor",
        )
        with pytest.raises(ValueError, match="Unsupported LLM provider"):
            create_llm_provider(bad_settings)

    def test_llm_t05_single_structured_mechanism_payload_serialization(self) -> None:
        draft_json = json.dumps(
            {
                "zone_name": "Ward 12",
                "hazard_level": "high",
                "supporting_evidence_ids": ["EV-1"],
                "identified_gaps": [],
                "confidence": 0.85,
            }
        )
        transport = _ScriptedTransport(chat_responses=[_chat_response(draft_json)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            structured_output_mode="structured_outputs",
            chat_template_kwargs={"enable_thinking": False},
            transport=transport,
        )
        res = provider.generate_structured(
            [{"role": "user", "content": "Assess Ward 12."}],
            AgentRiskAssessmentDraft,
        )
        assert res.structured_mechanism_used == "structured_outputs"
        chat_call = next(c for c in transport.calls if c["url"].endswith("/chat/completions"))
        payload = chat_call["payload"]
        assert "structured_outputs" in payload
        assert "response_format" not in payload
        assert payload["chat_template_kwargs"] == {"enable_thinking": False}
        assert payload["stream"] is False


class TestR31StructuredValidationAndVerification:
    """Covers LLM-T06 through LLM-T13 and LLM-T33, LLM-T35."""

    def test_llm_t06_and_t33_generic_specialist_agent_schema_and_verification_stages(self) -> None:
        draft_json = json.dumps(
            {
                "zone_name": "Ernakulam Ward 12",
                "hazard_level": "critical",
                "supporting_evidence_ids": ["EV-101", "EV-102"],
                "identified_gaps": ["Pump capacity data missing for 2026"],
                "confidence": 0.91,
            }
        )
        transport = _ScriptedTransport(chat_responses=[_chat_response(draft_json)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            model_revision="rev-pin-1",
            transport=transport,
        )
        res = provider.generate_structured(
            [
                {"role": "system", "content": "Risk agent."},
                {"role": "user", "content": "Assess flood risk in Ernakulam Ward 12."},
            ],
            AgentRiskAssessmentDraft,
            request_metadata={"agent_role": "risk_analyst", "query_id": "Q-1"},
        )
        assert isinstance(res, StructuredGenerationResult)
        assert res.parsed.zone_name == "Ernakulam Ward 12"
        assert res.parsed.supporting_evidence_ids == ["EV-101", "EV-102"]
        assert res.verification == VerificationStages(
            transport_ok=True,
            inference_ok=True,
            json_parsed=True,
            schema_valid=True,
            domain_validated=False,
        )
        assert res.provider_metadata["model_revision"] == "rev-pin-1"
        assert res.provider_metadata["request_metadata"]["agent_role"] == "risk_analyst"

    @pytest.mark.parametrize(
        "bad_content,finish_reason,expected_category,expected_json_parsed",
        [
            ("", "stop", LLMFailureCategory.EMPTY_RESPONSE.value, None),
            ("   ", "stop", LLMFailureCategory.EMPTY_RESPONSE.value, None),
            ("not json {broken", "stop", LLMFailureCategory.INVALID_JSON.value, False),
            ("```json\n{}\n```", "stop", LLMFailureCategory.INVALID_JSON.value, False),
            ("[1, 2, 3]", "stop", LLMFailureCategory.INVALID_JSON.value, False),
            (
                json.dumps({"zone_name": "Ward 12", "hazard_level": "extreme", "supporting_evidence_ids": [], "confidence": 1.5}),
                "stop",
                LLMFailureCategory.SCHEMA_VALIDATION_ERROR.value,
                True,
            ),
            ('{"zone_name": "Ward 12"', "length", LLMFailureCategory.TRUNCATED_OUTPUT.value, None),
            ("Thinking Process: Let me think...\n{}", "stop", LLMFailureCategory.THINKING_LEAKAGE.value, None),
        ],
    )
    def test_llm_t07_to_t12_output_failure_classifications_without_repair(
        self,
        bad_content: str,
        finish_reason: str,
        expected_category: str,
        expected_json_parsed: bool | None,
    ) -> None:
        transport = _ScriptedTransport(
            chat_responses=[_chat_response(bad_content, finish_reason=finish_reason)]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.generate_structured(
                [{"role": "user", "content": "Analyze"}],
                AgentRiskAssessmentDraft,
            )
        assert exc_info.value.category == expected_category
        if expected_json_parsed is not None:
            stages = exc_info.value.details["verification_stages"]
            assert stages["transport_ok"] is True
            assert stages["inference_ok"] is True
            assert stages["json_parsed"] is expected_json_parsed
            assert stages["schema_valid"] is False

    def test_llm_t13_schema_valid_vs_domain_ontology_separation(self) -> None:
        # Schema is structurally valid JSON matching DocumentExtractionSchema,
        # while domain/ontology grounding validation belongs to downstream ExtractionPipeline.
        extraction_payload = {
            "entities": [
                {
                    "name": "Ward 12",
                    "entity_type": "Zone",
                    "properties": {},
                    "confidence": 0.9,
                },
                {
                    "name": "severe flooding",
                    "entity_type": "Risk",
                    "properties": {},
                    "confidence": 0.9,
                },
            ],
            "relationships": [
                {
                    "source_entity": "Ward 12",
                    "relationship_type": "HAS_RISK",
                    "target_entity": "severe flooding",
                    "evidence_quote": "Invented sentence not present in source passage.",
                    "confidence": 0.9,
                }
            ],
            "claims": [],
        }
        transport = _ScriptedTransport(chat_responses=[_chat_response(json.dumps(extraction_payload))])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=transport,
        )
        structured_res = provider.generate_structured(
            [{"role": "user", "content": "Ward 12 drainage inspection report."}],
            DocumentExtractionSchema,
        )
        assert structured_res.verification.schema_valid is True
        assert structured_res.verification.domain_validated is False

        # Downstream ontology/grounding gate catches the ungrounded quote and quarantines it
        transport_pipe = _ScriptedTransport(chat_responses=[_chat_response(json.dumps(extraction_payload))])
        pipe_provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=transport_pipe,
        )
        pipeline = ExtractionPipeline(
            pipe_provider,
            enable_conditional_recovery=False,
            enable_segmentation_fallback=False,
        )
        chunk = DocumentChunk("C1", "D1", "doc.pdf", 1, 0, "Ward 12 drainage inspection report.")
        accepted = pipeline.extract_from_chunk(chunk)
        assert accepted["relationships"] == []
        assert pipeline.last_quality_gate_decision is not None
        assert pipeline.last_quality_gate_decision.status in (
            QualityGateStatus.REVIEW_REQUIRED,
            QualityGateStatus.REJECTED,
        )
        assert pipeline.last_quality_gate_decision.safe_for_persistence is False

    def test_llm_t35_auto_mode_single_fallback_in_generate_structured(self) -> None:
        valid = json.dumps(
            {
                "zone_name": "Zone A",
                "hazard_level": "moderate",
                "supporting_evidence_ids": ["EV-1"],
                "identified_gaps": [],
                "confidence": 0.8,
            }
        )
        transport = _ScriptedTransport(
            chat_responses=[
                (400, {"error": "structured_outputs unsupported"}),
                _chat_response(valid),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            structured_output_mode="auto",
            max_retries=1,
            transport=transport,
        )
        res = provider.generate_structured(
            [{"role": "user", "content": "Assess Zone A"}],
            AgentRiskAssessmentDraft,
        )
        assert res.structured_mechanism_used == "response_format"
        chat_calls = [c for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 2
        assert "structured_outputs" in chat_calls[0]["payload"]
        assert "response_format" in chat_calls[1]["payload"]
        assert "structured_outputs" not in chat_calls[1]["payload"]


class TestR31TokenBudgetingAndEvidencePacking:
    """Covers LLM-T14 through LLM-T20."""

    def test_llm_t14_to_t18_exact_and_conservative_budgeting_guards(self) -> None:
        # Fallback when /tokenize returns 404: short prompt succeeds, huge prompt rejected pre-flight!
        transport_404 = _ScriptedTransport(
            models_response=(200, {"data": [{"id": "qwen3.5-9b", "max_model_len": 2048}]}),
            tokenize_handler=lambda payload: (404, {"detail": "Not Found"}),
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            safety_margin_tokens=64,
            min_output_tokens=256,
            transport=transport_404,
        )
        short_budget = provider.compute_output_token_budget(
            [
                {"role": "system", "content": "Extract facts."},
                {"role": "user", "content": "Ward 12 drainage check."},
            ],
            requested_max_tokens=1024,
            json_schema=AgentRiskAssessmentDraft.model_json_schema(),
        )
        assert short_budget["measurement_mode"] == "conservative_estimate"
        assert short_budget["tokenized_prompt_tokens"] is None
        assert short_budget["allocated_max_tokens"] == 1024
        assert short_budget["system_tokens_est"] > 0
        assert short_budget["user_tokens_est"] > 0
        assert short_budget["template_overhead_tokens"] == 16
        assert short_budget["schema_overhead_tokens"] > 0

        huge_prompt = "Ward 12 drainage flood risk report line. " * 400
        with pytest.raises(LLMProviderError) as exc_info:
            provider.compute_output_token_budget(
                [{"role": "user", "content": huge_prompt}],
                json_schema=AgentRiskAssessmentDraft.model_json_schema(),
            )
        assert exc_info.value.category == LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT.value
        assert not any(c["url"].endswith("/chat/completions") for c in transport_404.calls)

    def test_llm_t19_evidence_budget_packing_preserves_quotes_and_provenance(self) -> None:
        items = [
            EvidenceBudgetItem(
                evidence_id="EV-1",
                text="Ward 12 drain capacity reached 95 percent during monsoon surge.",
                document_id="DOC-FLOOD",
                page_number=4,
            ),
            EvidenceBudgetItem(
                evidence_id="EV-2",
                text="Proposed canal widening budget of INR 45 lakh approved in 2024.",
                document_id="DOC-BUDGET",
                page_number=11,
            ),
            EvidenceBudgetItem(
                evidence_id="EV-3",
                text="Long tertiary audit note " + ("detail " * 40),
                document_id="DOC-AUDIT",
                page_number=29,
            ),
        ]
        plan = plan_evidence_token_budget(items, max_evidence_tokens=90)
        assert plan.truncated_any_item is False
        assert [i.evidence_id for i in plan.retained_items] == ["EV-1", "EV-2"]
        assert plan.omitted_evidence_ids == ["EV-3"]
        # Provenance and exact quote remain untouched
        assert plan.retained_items[0].text == items[0].text
        assert plan.retained_items[0].document_id == "DOC-FLOOD"
        assert plan.retained_items[0].page_number == 4
        assert plan.estimated_tokens_used <= 90

    def test_llm_t20_configured_max_model_len_fallback_when_models_404(self) -> None:
        transport = _ScriptedTransport(
            models_response=(404, {"detail": "Not Found"}),
            tokenize_handler=lambda payload: (404, {"detail": "Not Found"}),
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            configured_max_model_len=1024,
            transport=transport,
        )
        meta = provider.discover_model_metadata()
        assert meta.max_model_len == 1024
        budget = provider.compute_output_token_budget([{"role": "user", "content": "Hi"}])
        assert budget["served_max_model_len"] == 1024


class TestR31FailureTaxonomyRetriesAndSecretSafety:
    """Covers LLM-T21 through LLM-T29."""

    def test_llm_t21_endpoint_unavailable_mapped_cleanly(self) -> None:
        def refused_transport(method: str, url: str, headers: dict, payload: Any, timeout: float) -> tuple[int, str]:
            raise ConnectionRefusedError("Connection refused to 127.0.0.1:8000")

        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=refused_transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.discover_model_metadata()
        assert exc_info.value.category == LLMFailureCategory.TRANSPORT_ERROR.value
        assert exc_info.value.sub_category == LLMFailureCategory.ENDPOINT_UNAVAILABLE.value
        assert exc_info.value.retryable is True

    def test_llm_t22_timeout_mapped_and_retried_bounded(self) -> None:
        transport = _ScriptedTransport(
            chat_responses=[
                LLMProviderError("timed out", category=LLMFailureCategory.TIMEOUT_ERROR, retryable=True),
                _chat_response("ok"),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=1,
            transport=transport,
        )
        res = provider.generate_completion([{"role": "user", "content": "Ping"}])
        assert res.content == "ok"

    @pytest.mark.parametrize("status_code", [401, 403])
    def test_llm_t23_auth_errors_non_retryable(self, status_code: int) -> None:
        transport = _ScriptedTransport(
            chat_responses=[(status_code, {"error": "Unauthorized"})]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.generate_completion([{"role": "user", "content": "Ping"}])
        assert exc_info.value.category == LLMFailureCategory.HTTP_ERROR.value
        assert exc_info.value.sub_category == LLMFailureCategory.AUTHENTICATION_ERROR.value
        assert exc_info.value.status_code == status_code
        assert exc_info.value.retryable is False
        chat_calls = [c for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 1

    def test_llm_t24_invalid_request_422_sub_category(self) -> None:
        transport = _ScriptedTransport(
            chat_responses=[(422, {"error": "Unprocessable"})]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            structured_output_mode="response_format",
            max_retries=2,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.generate_completion([{"role": "user", "content": "Ping"}])
        assert exc_info.value.category == LLMFailureCategory.HTTP_ERROR.value
        assert exc_info.value.sub_category == LLMFailureCategory.INVALID_REQUEST_ERROR.value
        assert exc_info.value.retryable is False

    @pytest.mark.parametrize(
        "status_code,expected_sub",
        [
            (429, LLMFailureCategory.RATE_LIMIT_ERROR.value),
            (500, LLMFailureCategory.TRANSIENT_SERVER_ERROR.value),
            (502, LLMFailureCategory.TRANSIENT_SERVER_ERROR.value),
            (503, LLMFailureCategory.TRANSIENT_SERVER_ERROR.value),
            (504, LLMFailureCategory.TRANSIENT_SERVER_ERROR.value),
        ],
    )
    def test_llm_t25_transient_rate_limit_and_server_errors_retried_and_recovered(
        self, status_code: int, expected_sub: str
    ) -> None:
        draft_json = json.dumps(
            {
                "zone_name": "Ward 12",
                "hazard_level": "high",
                "supporting_evidence_ids": ["EV-1"],
                "identified_gaps": [],
                "confidence": 0.9,
            }
        )
        transport = _ScriptedTransport(
            chat_responses=[
                (status_code, {"error": "transient failure"}),
                _chat_response(draft_json),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=1,
            transport=transport,
        )
        res = provider.generate_structured(
            [{"role": "user", "content": "Assess"}],
            AgentRiskAssessmentDraft,
        )
        assert res.attempts == 2
        assert res.attempt_log[0]["sub_category"] == expected_sub

    def test_llm_t26_and_t27_bounded_retries_and_exhausted_metadata(self) -> None:
        transport = _ScriptedTransport(
            chat_responses=[
                (503, {"error": "busy"}),
                (503, {"error": "busy"}),
                (503, {"error": "busy"}),
                (503, {"error": "should never be called"}),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=transport,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.generate_structured(
                [{"role": "user", "content": "Assess"}],
                AgentRiskAssessmentDraft,
            )
        chat_calls = [c for c in transport.calls if c["url"].endswith("/chat/completions")]
        assert len(chat_calls) == 3  # 1 initial + 2 retries max
        assert exc_info.value.sub_category == LLMFailureCategory.EXHAUSTED_RETRIES.value
        assert exc_info.value.details["exhausted_retries"] is True
        assert exc_info.value.details["attempts_made"] == 3

    def test_llm_t28_clean_subsequent_request_after_failed_request(self) -> None:
        valid = json.dumps(
            {
                "zone_name": "Kochi Fort",
                "hazard_level": "low",
                "supporting_evidence_ids": ["EV-9"],
                "identified_gaps": [],
                "confidence": 0.75,
            }
        )
        transport = _ScriptedTransport(
            chat_responses=[
                _chat_response("{bad json", finish_reason="stop"),
                _chat_response(valid, finish_reason="stop"),
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=transport,
        )
        with pytest.raises(LLMProviderError):
            provider.generate_structured([{"role": "user", "content": "Fail"}], AgentRiskAssessmentDraft)

        res = provider.generate_structured([{"role": "user", "content": "Succeed"}], AgentRiskAssessmentDraft)
        assert res.parsed.zone_name == "Kochi Fort"
        assert res.attempts == 1
        assert res.verification.schema_valid is True

    def test_llm_t29_secret_safe_diagnostics_and_logging(
        self, caplog: pytest.LogCaptureFixture
    ) -> None:
        secret = "sk-ultra-secret-oracle-token-998877"
        bearer = "Bearer eyJhbGciOiJIUzI1NiJ9.secretpayload.sig"
        transport = _ScriptedTransport(
            chat_responses=[
                (
                    500,
                    {
                        "error": f"Auth failed with key={secret} header={bearer} hf_abc123456",
                        "api_key": secret,
                    },
                )
            ]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            api_key=secret,
            max_retries=0,
            transport=transport,
        )
        with caplog.at_level(logging.DEBUG):
            with pytest.raises(LLMProviderError) as exc_info:
                provider.generate_completion([{"role": "user", "content": "Test"}])

        err_str = str(exc_info.value)
        details_str = json.dumps(exc_info.value.details)
        assert secret not in err_str
        assert secret not in details_str
        assert "secretpayload" not in err_str
        assert "secretpayload" not in details_str
        assert "hf_abc123456" not in err_str
        assert "[REDACTED]" in err_str
        for rec in caplog.records:
            assert secret not in rec.getMessage()

        # Also test urllib transport timeout sanitization with embedded userinfo
        def timeout_urlopen(*args: Any, **kwargs: Any) -> Any:
            raise socket.timeout("timed out")

        import unittest.mock as mock

        with mock.patch("urllib.request.urlopen", side_effect=timeout_urlopen):
            with pytest.raises(LLMProviderError) as timeout_exc:
                _default_urllib_transport(
                    "GET",
                    "https://user:topsecret@127.0.0.1:8000/v1/models?api_key=sk-1234567",
                    {},
                    None,
                    1.0,
                )
        assert "topsecret" not in str(timeout_exc.value)
        assert "sk-1234567" not in str(timeout_exc.value)
        assert "topsecret" not in json.dumps(timeout_exc.value.details)


class TestR31PipelineCacheConcurrencyAndLifecycle:
    """Covers LLM-T30, LLM-T31, LLM-T32, LLM-T34, LLM-T36."""

    def test_llm_t30_and_t31_extraction_pipeline_and_cache_invalidation(self) -> None:
        chunk = DocumentChunk(
            chunk_id="C-1",
            document_id="D-1",
            source_path="Floods.pdf",
            page_number=2,
            chunk_index=0,
            text="Ward 12 drainage faces severe monsoon flooding.",
        )
        p1 = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            model_revision="rev-a",
            chat_template_kwargs={"enable_thinking": False},
            structured_output_mode="structured_outputs",
        )
        p2 = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            model_revision="rev-b",
            chat_template_kwargs={"enable_thinking": False},
            structured_output_mode="structured_outputs",
        )
        p3 = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            model_revision="rev-a",
            chat_template_kwargs={"enable_thinking": True},
            structured_output_mode="response_format",
        )
        k1 = ExtractionPipeline(p1)._build_cache_identity(chunk).cache_key()
        k2 = ExtractionPipeline(p2)._build_cache_identity(chunk).cache_key()
        k3 = ExtractionPipeline(p3)._build_cache_identity(chunk).cache_key()
        assert k1 != k2
        assert k1 != k3
        assert k2 != k3
        # Cache fingerprint never includes api_key or URLs
        fp = p1.cache_fingerprint_dict()
        assert "api_key" not in fp
        assert "base_url" not in fp

    def test_llm_t32_concurrency_semaphore_and_release_on_failure(self) -> None:
        payload = json.dumps(
            {
                "zone_name": "Ward 12",
                "hazard_level": "high",
                "supporting_evidence_ids": ["EV-1"],
                "identified_gaps": [],
                "confidence": 0.9,
            }
        )
        transport = _ScriptedTransport(
            delay_seconds=0.03,
            chat_responses=[_chat_response(payload) for _ in range(6)],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_concurrent_requests=1,
            transport=transport,
        )
        errors: list[BaseException] = []

        def worker() -> None:
            try:
                provider.generate_structured(
                    [{"role": "user", "content": "Assess"}],
                    AgentRiskAssessmentDraft,
                )
            except BaseException as exc:
                errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10.0)

        assert not errors
        snap = provider.get_concurrency_snapshot()
        assert snap.max_concurrent_requests == 1
        assert snap.peak_concurrent_requests == 1
        assert snap.active_requests == 0
        assert transport.concurrent_peak == 1

        # Verify semaphore releases cleanly on failure
        failing_transport = _ScriptedTransport(
            chat_responses=[(500, {"error": "boom"})]
        )
        p_fail = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_concurrent_requests=1,
            max_retries=0,
            transport=failing_transport,
        )
        with pytest.raises(LLMProviderError):
            p_fail.generate_completion([{"role": "user", "content": "Fail"}])
        snap_fail = p_fail.get_concurrency_snapshot()
        assert snap_fail.active_requests == 0
        assert snap_fail.total_failures >= 1

    def test_llm_t34_and_t36_httpx_pool_and_context_manager_lifecycle(self) -> None:
        import httpx

        mock_httpx = httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"data": [{"id": "qwen3.5-9b", "max_model_len": 2048}]},
            )
        )
        with OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            use_connection_pool=True,
        ) as provider:
            # Swap transport on the lazily constructed pooled httpx.Client
            client = provider._get_httpx_client()
            assert client is not None
            provider._httpx_client = httpx.Client(transport=mock_httpx)
            meta = provider.discover_model_metadata()
            assert meta.max_model_len == 2048
        assert provider._httpx_client is None
        # Calling close() again is idempotent
        provider.close()
