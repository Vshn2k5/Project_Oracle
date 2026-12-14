"""
Targeted Closure Regression Tests for Project Oracle R3.1 (R31-R01 through R31-R05):
- R31-R01: Strict structured-output interpretation (duplicate JSON keys, NaN/Infinity,
  strict type validation vs schema defaults vs domain_validated=False).
- R31-R02: Complete model-visible evidence serialization, unbudgeted metadata isolation,
  duplicate/blank ID rejection, mandatory omission tracking, and multilingual estimation.
- R31-R03: Final token-budget invariants across all 10 boundary configurations and
  conservative bounded context mode (`require_bounded_context=True`).
- R31-R04: Bulletproof URL sanitization, port validation, JSON-quoted/dict secret
  redaction without false-positive telemetry corruption, and clean exception chaining.
- R31-R05: Pre-flight discovery/tokenization retry separation (`failure_phase`), bounded
  semaphore acquire timeouts, and clean shutdown draining in `close()`.
"""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from typing import Any

import pytest
from pydantic import BaseModel, ConfigDict, Field

from src.config.settings import ConfigurationError, Settings
from src.extraction.llm import (
    EvidenceBudgetItem,
    LLMCompletionResult,
    LLMFailureCategory,
    LLMProviderError,
    LLMUsage,
    OpenAICompatibleLLMProvider,
    _default_urllib_transport,
    _sanitize_details,
    _sanitize_diagnostic_text,
    _sanitize_url,
    create_llm_provider,
    plan_evidence_token_budget,
    serialize_evidence_item_for_prompt,
)
from src.extraction.schemas import DocumentExtractionSchema


class _StrictAgentDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    zone_name: str = Field(min_length=1)
    hazard_level: str = Field(pattern="^(low|moderate|high|critical)$")
    supporting_evidence_ids: list[str] = Field(min_length=1)
    identified_gaps: list[str] = Field(default_factory=lambda: ["none_identified"])
    confidence: float = Field(ge=0.0, le=1.0)


class _ScriptedServer:
    """Thread-safe deterministic OpenAI-compatible HTTP transport double."""

    def __init__(
        self,
        *,
        models_responses: list[Any] | None = None,
        tokenize_responses: list[Any] | None = None,
        chat_responses: list[Any] | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self.models_responses = list(
            models_responses
            if models_responses is not None
            else [(200, {"data": [{"id": "qwen3.5-9b", "max_model_len": 2048}]})]
        )
        self.tokenize_responses = list(tokenize_responses or [])
        self.chat_responses = list(chat_responses or [])
        self.delay_seconds = delay_seconds
        self.calls: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self.on_chat_enter: threading.Event | None = None
        self.chat_gate: threading.Event | None = None

    def __call__(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any] | None,
        timeout_seconds: float,
    ) -> tuple[int, str]:
        with self._lock:
            self.calls.append(
                {
                    "method": method,
                    "url": url,
                    "headers": dict(headers),
                    "payload": payload,
                }
            )
        if self.delay_seconds > 0:
            time.sleep(self.delay_seconds)

        def _pop_or_last(queue: list[Any]) -> Any:
            with self._lock:
                if len(queue) > 1:
                    return queue.pop(0)
                return queue[0]

        if url.endswith("/models"):
            nxt = _pop_or_last(self.models_responses)
        elif url.endswith("/tokenize"):
            if not self.tokenize_responses:
                chars = sum(len(m.get("content", "")) for m in (payload or {}).get("messages", []))
                return 200, json.dumps({"count": max(12, chars // 4 + 16), "max_model_len": 2048})
            nxt = _pop_or_last(self.tokenize_responses)
        elif url.endswith("/chat/completions"):
            if self.on_chat_enter is not None:
                self.on_chat_enter.set()
            if self.chat_gate is not None:
                self.chat_gate.wait(timeout=5.0)
            with self._lock:
                nxt = self.chat_responses.pop(0)
        else:
            raise AssertionError(f"Unexpected URL: {url}")

        if isinstance(nxt, BaseException):
            raise nxt
        status, body = nxt
        return status, body if isinstance(body, str) else json.dumps(body)


def _ok_chat(content: str) -> tuple[int, dict[str, Any]]:
    return (
        200,
        {
            "model": "qwen3.5-9b",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 25, "total_tokens": 75},
        },
    )


class TestR31R01StrictStructuredOutput:
    """R31-R01: Duplicate keys, non-standard JSON constants, strict typing vs defaults."""

    def test_duplicate_top_level_key_rejected_even_in_lax_mode(self) -> None:
        dup_json = '{"zone_name":"Ward 12","hazard_level":"low","hazard_level":"critical","supporting_evidence_ids":["E1"],"confidence":0.9}'
        server = _ScriptedServer(chat_responses=[_ok_chat(dup_json)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=server,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.generate_structured(
                [{"role": "user", "content": "Assess"}],
                _StrictAgentDraft,
                strict_validation=False,
            )
        assert exc_info.value.category == LLMFailureCategory.INVALID_JSON.value
        assert "Duplicate JSON key" in exc_info.value.details["parse_failure_reason"]
        assert exc_info.value.details["verification_stages"]["json_parsed"] is False

    def test_duplicate_nested_key_rejected(self) -> None:
        nested_dup = json.dumps(
            {
                "entities": [{"name": "Ward 12", "entity_type": "Zone", "properties": {}, "confidence": 0.9}],
                "relationships": [],
                "claims": [],
            }
        )
        # Inject duplicate nested key into properties
        nested_dup = nested_dup.replace('"properties": {}', '"properties": {"a": "1", "a": "2"}')
        server = _ScriptedServer(chat_responses=[_ok_chat(nested_dup)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=server,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.extract_structured_data("Ward 12.", DocumentExtractionSchema)
        assert exc_info.value.category == LLMFailureCategory.INVALID_JSON.value
        assert "Duplicate JSON key" in str(exc_info.value)

    @pytest.mark.parametrize("constant_literal", ["NaN", "Infinity", "-Infinity"])
    def test_nonstandard_json_constants_rejected(self, constant_literal: str) -> None:
        bad_json = (
            '{"zone_name":"Ward 12","hazard_level":"high",'
            f'"supporting_evidence_ids":["E1"],"confidence":{constant_literal}}}'
        )
        server = _ScriptedServer(chat_responses=[_ok_chat(bad_json)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=server,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.generate_structured([{"role": "user", "content": "Assess"}], _StrictAgentDraft)
        assert exc_info.value.category == LLMFailureCategory.INVALID_JSON.value
        assert "Non-standard JSON constant" in exc_info.value.details["parse_failure_reason"]

    def test_strict_validation_rejects_unexpected_string_to_float_coercion_but_preserves_defaults(self) -> None:
        coerced_json = json.dumps(
            {
                "zone_name": "Ward 12",
                "hazard_level": "critical",
                "supporting_evidence_ids": ["E1"],
                "confidence": "0.9",  # String must fail strict agent schema validation
            }
        )
        valid_with_default = json.dumps(
            {
                "zone_name": "Ward 12",
                "hazard_level": "critical",
                "supporting_evidence_ids": ["E1"],
                "confidence": 0.9,  # Omitting identified_gaps preserves schema default
            }
        )
        server = _ScriptedServer(
            chat_responses=[_ok_chat(coerced_json), _ok_chat(valid_with_default)]
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=server,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.generate_structured([{"role": "user", "content": "Assess"}], _StrictAgentDraft)
        assert exc_info.value.category == LLMFailureCategory.SCHEMA_VALIDATION_ERROR.value
        assert exc_info.value.details["verification_stages"]["json_parsed"] is True
        assert exc_info.value.details["verification_stages"]["schema_valid"] is False

        ok_res = provider.generate_structured(
            [{"role": "user", "content": "Assess"}],
            _StrictAgentDraft,
        )
        assert ok_res.parsed.identified_gaps == ["none_identified"]
        assert ok_res.parsed.confidence == 0.9
        assert ok_res.verification.schema_valid is True
        assert ok_res.verification.domain_validated is False
        assert ok_res.provider_metadata["schema_valid_only_not_factual_truth"] is True


class TestR31R02EvidenceSerializationAndEstimation:
    """R31-R02: Model-visible serialization, metadata isolation, duplicate IDs, Malayalam text."""

    def test_unbudgeted_metadata_excluded_by_default_and_budgeted_when_included(self) -> None:
        item = EvidenceBudgetItem(
            evidence_id="E1",
            text="A",
            document_id="D1",
            page_number=1,
            metadata={"note": "x" * 10000, "internal_tag": "ok"},
        )
        # Default: metadata excluded from prompt serialization cleanly
        plan_default = plan_evidence_token_budget([item], max_evidence_tokens=32)
        assert len(plan_default.retained_items) == 1
        assert plan_default.metadata_included_in_prompt is False
        assert "x" * 20 not in plan_default.serialized_blocks[0]
        assert plan_default.estimation_mode == "heuristic_estimate_not_upper_bound"
        assert plan_default.exact_tokenization_required is True

        # Explicit include_metadata=True accounts for all 10k chars and omits against 32 budget!
        plan_full = plan_evidence_token_budget(
            [item],
            max_evidence_tokens=32,
            include_metadata=True,
            mandatory_evidence_ids=["E1"],
        )
        assert plan_full.retained_items == []
        assert plan_full.omitted_evidence_ids == ["E1"]
        assert plan_full.omitted_mandatory_evidence_ids == ["E1"]
        assert plan_full.metadata_included_in_prompt is True

        # Selective key inclusion budgets only chosen metadata key
        block_sel = serialize_evidence_item_for_prompt(item, include_metadata_keys=["internal_tag"])
        assert "internal_tag" in block_sel
        assert "note" not in block_sel

    def test_duplicate_and_blank_evidence_ids_rejected(self) -> None:
        with pytest.raises(ValueError, match="non-empty"):
            plan_evidence_token_budget([EvidenceBudgetItem(evidence_id="   ", text="Valid quote.")], max_evidence_tokens=100)

        with pytest.raises(ValueError, match="Duplicate evidence_id"):
            plan_evidence_token_budget(
                [
                    EvidenceBudgetItem(evidence_id="E1", text="First quote."),
                    EvidenceBudgetItem(evidence_id="E1", text="Second quote."),
                ],
                max_evidence_tokens=100,
            )

    def test_multilingual_malayalam_numeric_and_punctuation_estimation(self) -> None:
        english = EvidenceBudgetItem(evidence_id="EN", text="Flood depth reached in Zone A.", document_id="D1", page_number=2)
        malayalam = EvidenceBudgetItem(evidence_id="ML", text="കൊച്ചിയിലെ വെള്ളപ്പൊക്ക അപകടസാധ്യത.", document_id="D1", page_number=2)
        numeric_heavy = EvidenceBudgetItem(evidence_id="NM", text="98.5% / 12,345.67 INR; #1-2-3!", document_id="D1", page_number=2)

        p_en = plan_evidence_token_budget([english], max_evidence_tokens=500)
        p_ml = plan_evidence_token_budget([malayalam], max_evidence_tokens=500)
        p_nm = plan_evidence_token_budget([numeric_heavy], max_evidence_tokens=500)
        # Non-ASCII Malayalam (high UTF-8/token density) estimates strictly higher than similar-length ASCII prose
        assert p_ml.estimated_tokens_used > p_en.estimated_tokens_used
        # Digit/punctuation-dense line estimates higher than plain len/3.2
        raw_block_len = len(p_nm.serialized_blocks[0])
        assert p_nm.estimated_tokens_used >= math.ceil(raw_block_len / 3.2) + 12


class TestR31R03TokenBudgetInvariants:
    """R31-R03: All 10 token-budget configurations + bounded context enforcement."""

    def test_min_output_exceeds_requested_max_fails_without_increasing_cap(self) -> None:
        server = _ScriptedServer()
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            min_output_tokens=256,
            transport=server,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.compute_output_token_budget(
                [{"role": "user", "content": "Short prompt."}],
                requested_max_tokens=100,
            )
        assert exc_info.value.category == LLMFailureCategory.CONFIGURATION_ERROR.value
        assert exc_info.value.details["failure_phase"] == "preflight_budget"
        assert not any(c["url"].endswith("/chat/completions") for c in server.calls)

    def test_requested_and_default_absent_allocates_bounded_capacity(self) -> None:
        server = _ScriptedServer(
            models_responses=[(200, {"data": [{"id": "qwen3.5-9b", "max_model_len": 2048}]})],
            tokenize_responses=[(404, {"detail": "Not Found"})],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            default_max_tokens=None,
            min_output_tokens=256,
            safety_margin_tokens=64,
            transport=server,
        )
        budget = provider.compute_output_token_budget([{"role": "user", "content": "Hello"}])
        assert budget["allocated_max_tokens"] == budget["available_completion_tokens"]
        assert 256 <= budget["allocated_max_tokens"] <= 2048 - 64
        assert budget["is_safely_bounded"] is False
        assert budget["estimation_uncertainty"] == "heuristic_estimate_exact_tokenize_unavailable"

    def test_application_configured_cap_cannot_be_overridden_upward_by_server(self) -> None:
        server = _ScriptedServer(
            models_responses=[(200, {"data": [{"id": "qwen3.5-9b", "max_model_len": 8192}]})],
            tokenize_responses=[(200, {"count": 100, "max_model_len": 8192})],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            configured_max_model_len=2048,
            safety_margin_tokens=64,
            min_output_tokens=256,
            transport=server,
        )
        budget = provider.compute_output_token_budget([{"role": "user", "content": "Test"}])
        # Application cap 2048 strictly bounds server's 8192
        assert budget["served_max_model_len"] == 2048
        assert budget["discovered_max_model_len"] == 8192
        assert budget["configured_max_model_len"] == 2048
        assert budget["allocated_max_tokens"] == 2048 - 100 - 64
        assert budget["is_safely_bounded"] is True

    def test_unknown_context_limit_rejected_when_require_bounded_context_true(self) -> None:
        server = _ScriptedServer(
            models_responses=[(404, {"detail": "Not Found"})],
            tokenize_responses=[(404, {"detail": "Not Found"})],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            configured_max_model_len=None,
            require_bounded_context=True,
            transport=server,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider.compute_output_token_budget([{"role": "user", "content": "Hello"}])
        assert exc_info.value.category == LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT.value
        assert exc_info.value.sub_category == LLMFailureCategory.CONFIGURATION_ERROR.value

        # Legacy unbounded opt-out allowed when require_bounded_context=False, flagged explicitly
        provider_unbounded = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            configured_max_model_len=None,
            require_bounded_context=False,
            transport=server,
        )
        ub = provider_unbounded.compute_output_token_budget([{"role": "user", "content": "Hello"}])
        assert ub["measurement_mode"] == "unbounded_no_context_limit"
        assert ub["is_safely_bounded"] is False

    def test_nonfinite_numeric_config_and_reasoning_flag(self) -> None:
        with pytest.raises(ValueError):
            OpenAICompatibleLLMProvider(base_url="http://127.0.0.1:8000/v1", model_name="qwen3.5-9b", timeout_seconds=float("nan"))
        with pytest.raises(ConfigurationError):
            Settings(
                neo4j_uri="bolt://localhost:7687",
                neo4j_username="neo4j",
                neo4j_password="secret",
                llm_timeout_seconds=float("inf"),
            )
        server = _ScriptedServer()
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            chat_template_kwargs={"enable_thinking": True},
            transport=server,
        )
        budget = provider.compute_output_token_budget([{"role": "user", "content": "Hi"}])
        assert budget["reasoning_enabled"] is True


class TestR31R04DiagnosticAndURLSafety:
    """R31-R04: Port validation, malformed URL redaction, quoted JSON & details keys."""

    def test_sanitize_url_never_raises_on_invalid_ports_and_strips_credentials(self) -> None:
        s1 = _sanitize_url("http://user:pass@localhost:bad/v1?api_key=xyz")
        s2 = _sanitize_url("http://user:pass@localhost:65536/v1?token=abc")
        assert "pass" not in s1
        assert "xyz" not in s1
        assert "pass" not in s2
        assert "abc" not in s2

        for bad_url in (
            "http://user:secretpass@localhost:bad/v1",
            "http://user:secretpass@localhost:65536/v1",
            "http://user:secretpass@localhost:0/v1",
        ):
            with pytest.raises(ValueError) as exc_info:
                OpenAICompatibleLLMProvider(base_url=bad_url, model_name="qwen3.5-9b")
            assert "secretpass" not in str(exc_info.value)

    def test_json_quoted_and_dict_keys_redacted_without_hiding_token_telemetry(self) -> None:
        opaque_secret = "customOpaqueToken_WithoutPrefix_42"
        quoted_payload = json.dumps(
            {
                "api_key": "opaque-unrecognized-key-val",
                "x-api-key": "custom-header-secret",
                "access_token": "opaque-access-token",
            }
        )
        sanitized_text = _sanitize_diagnostic_text(quoted_payload + f" leaked={opaque_secret}", secrets=[opaque_secret])
        assert "opaque-unrecognized-key-val" not in sanitized_text
        assert "custom-header-secret" not in sanitized_text
        assert "opaque-access-token" not in sanitized_text
        assert opaque_secret not in sanitized_text

        details = _sanitize_details(
            {
                "access_token": "tok-123",
                "auth": "basic-xyz",
                "x-api-key": "h-secret",
                "nested": {"refresh_token": "ref-999", "custom": opaque_secret},
                "prompt_tokens": 120,
                "completion_tokens": 45,
                "allocated_max_tokens": 1024,
            },
            secrets=[opaque_secret],
        )
        assert details["access_token"] == "[REDACTED]"
        assert details["auth"] == "[REDACTED]"
        assert details["x-api-key"] == "[REDACTED]"
        assert details["nested"]["refresh_token"] == "[REDACTED]"
        assert details["nested"]["custom"] == "[REDACTED]"
        # Numeric token telemetry MUST NOT be falsely redacted
        assert details["prompt_tokens"] == 120
        assert details["completion_tokens"] == 45
        assert details["allocated_max_tokens"] == 1024

    def test_exception_chaining_strips_unsanitized_transport_cause(self) -> None:
        import unittest.mock as mock
        import urllib.error

        def fake_urlopen(*args: Any, **kwargs: Any) -> Any:
            raise urllib.error.URLError("Failed https://admin:superpass@127.0.0.1:8000/v1")

        with mock.patch("urllib.request.urlopen", side_effect=fake_urlopen):
            with pytest.raises(LLMProviderError) as exc_info:
                _default_urllib_transport("GET", "https://admin:superpass@127.0.0.1:8000/v1/models", {}, None, 1.0)
        assert exc_info.value.__cause__ is None
        assert "superpass" not in str(exc_info.value)


class TestR31R05RetryPreflightConcurrencyAndShutdown:
    """R31-R05: Pre-flight discovery retry, failure_phase, semaphore timeout, clean close()."""

    def test_discovery_503_recovers_within_one_bounded_retry_and_tags_preflight(self) -> None:
        valid = json.dumps(
            {
                "zone_name": "Ward 12",
                "hazard_level": "high",
                "supporting_evidence_ids": ["E1"],
                "confidence": 0.9,
            }
        )
        server = _ScriptedServer(
            models_responses=[
                (503, {"error": "warming up"}),
                (200, {"data": [{"id": "qwen3.5-9b", "max_model_len": 2048}]}),
            ],
            tokenize_responses=[(200, {"count": 40, "max_model_len": 2048})],
            chat_responses=[_ok_chat(valid)],
        )
        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=server,
        )
        res = provider.generate_structured([{"role": "user", "content": "Assess"}], _StrictAgentDraft)
        assert res.parsed.zone_name == "Ward 12"
        model_calls = [c for c in server.calls if c["url"].endswith("/models")]
        assert len(model_calls) == 2

        # Persistent 503 on discovery stops cleanly after min(1, max_retries) retry with failure_phase tag
        server_down = _ScriptedServer(
            models_responses=[(503, {"error": "down"})],
        )
        provider_down = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_retries=2,
            transport=server_down,
        )
        with pytest.raises(LLMProviderError) as exc_info:
            provider_down.generate_structured([{"role": "user", "content": "Assess"}], _StrictAgentDraft)
        assert exc_info.value.details["failure_phase"] == "preflight_discovery"
        assert len([c for c in server_down.calls if c["url"].endswith("/models")]) == 2

    def test_concurrency_acquire_timeout_and_graceful_close_drain(self) -> None:
        valid = json.dumps(
            {
                "zone_name": "Ward 12",
                "hazard_level": "moderate",
                "supporting_evidence_ids": ["E1"],
                "confidence": 0.8,
            }
        )
        server = _ScriptedServer(chat_responses=[_ok_chat(valid)])
        server.on_chat_enter = threading.Event()
        server.chat_gate = threading.Event()

        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:8000/v1",
            model_name="qwen3.5-9b",
            max_concurrent_requests=1,
            max_retries=0,
            concurrency_acquire_timeout_seconds=0.05,
            transport=server,
        )
        # Seed cached metadata + tokenize 404 or direct completion
        provider._cached_model_metadata = provider._cached_model_metadata or __import__(
            "src.extraction.llm", fromlist=["ModelMetadata"]
        ).ModelMetadata(model_id="qwen3.5-9b", max_model_len=2048)

        results: list[Any] = []
        errors: list[BaseException] = []

        def worker1() -> None:
            try:
                # Invoke _request_json directly inside gate to test semaphore hold + close drain
                _, parsed, _ = provider._request_json("POST", f"{provider.base_url}/chat/completions", {"test": 1})
                results.append(parsed)
            except BaseException as exc:
                errors.append(exc)

        t1 = threading.Thread(target=worker1)
        t1.start()
        assert server.on_chat_enter.wait(timeout=2.0)

        # Second concurrent call times out deterministically on bounded semaphore wait
        with pytest.raises(LLMProviderError) as wait_exc:
            provider._request_json("POST", f"{provider.base_url}/chat/completions", {"test": 2})
        assert wait_exc.value.category == LLMFailureCategory.TIMEOUT_ERROR.value
        assert wait_exc.value.details["failure_phase"] == "concurrency_wait"

        # Start close() in background thread while t1 is active; verify it drains after gate opens
        close_done = threading.Event()

        def closer() -> None:
            provider.close(wait_for_active_seconds=2.0)
            close_done.set()

        t_close = threading.Thread(target=closer)
        t_close.start()
        time.sleep(0.05)
        assert not close_done.is_set()
        server.chat_gate.set()
        t1.join(timeout=2.0)
        t_close.join(timeout=2.0)
        assert close_done.is_set()
        assert not errors and len(results) == 1

        # Subsequent request after close() fails cleanly
        with pytest.raises(LLMProviderError) as closed_exc:
            provider._request_json("POST", f"{provider.base_url}/models")
        assert closed_exc.value.category == LLMFailureCategory.CONFIGURATION_ERROR.value
        assert closed_exc.value.details["failure_phase"] == "provider_closed"

    def test_settings_factory_passes_require_bounded_context(self) -> None:
        settings = Settings(
            neo4j_uri="bolt://localhost:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            llm_provider="openai_compatible",
            llm_base_url="http://127.0.0.1:8000/v1",
            llm_model="qwen3.5-9b",
            llm_require_bounded_context=True,
        )
        p = create_llm_provider(settings)
        assert isinstance(p, OpenAICompatibleLLMProvider)
        assert p.require_bounded_context is True
