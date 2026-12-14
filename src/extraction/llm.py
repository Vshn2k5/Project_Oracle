"""
LLM Provider Abstraction for Project Oracle.

Provides a provider-independent communication layer for both structured
knowledge extraction and future specialist AI agents without coupling the
application to a specific vendor's SDK or model-specific defaults.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from enum import Enum
import json
import logging
import socket
import time
from typing import Any, Callable, Sequence, Type, TypeVar
import urllib.error
import urllib.request

from pydantic import BaseModel, ValidationError

from src.config.settings import Settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Transport signature: (method, url, headers, payload, timeout_seconds) -> (status_code, body_text)
HTTPTransport = Callable[
    [str, str, dict[str, str], dict[str, Any] | None, float],
    tuple[int, str],
]


class LLMFailureCategory(str, Enum):
    """Explicit classification for LLM communication and structured output failures."""

    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    TRANSPORT_ERROR = "TRANSPORT_ERROR"
    TIMEOUT_ERROR = "TIMEOUT_ERROR"
    HTTP_ERROR = "HTTP_ERROR"
    MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
    CONTEXT_WINDOW_INSUFFICIENT = "CONTEXT_WINDOW_INSUFFICIENT"
    TRUNCATED_OUTPUT = "TRUNCATED_OUTPUT"
    UNEXPECTED_FINISH_REASON = "UNEXPECTED_FINISH_REASON"
    EMPTY_RESPONSE = "EMPTY_RESPONSE"
    THINKING_LEAKAGE = "THINKING_LEAKAGE"
    INVALID_JSON = "INVALID_JSON"
    SCHEMA_VALIDATION_ERROR = "SCHEMA_VALIDATION_ERROR"
    UNEXPECTED_RESPONSE_STRUCTURE = "UNEXPECTED_RESPONSE_STRUCTURE"
    PROVIDER_ERROR = "PROVIDER_ERROR"


class LLMProviderError(RuntimeError):
    """Raised when an LLM provider fails to generate or validate a response."""

    def __init__(
        self,
        message: str,
        *,
        category: str | LLMFailureCategory = LLMFailureCategory.PROVIDER_ERROR,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.category = (
            category.value if isinstance(category, LLMFailureCategory) else str(category)
        )
        self.details: dict[str, Any] = dict(details or {})


@dataclass(frozen=True, slots=True)
class LLMUsage:
    """Token usage metrics returned by an inference server."""

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class LLMCompletionResult:
    """Normalized result of a single chat-completion call."""

    content: str
    finish_reason: str | None
    model: str
    usage: LLMUsage
    latency_seconds: float
    reasoning_content: str | None = None
    raw_response: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ModelMetadata:
    """Discovered metadata for a served model from an OpenAI-compatible endpoint."""

    model_id: str
    max_model_len: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)


class LLMProvider(abc.ABC):
    """Abstract interface for LLM structured extraction and chat completion."""

    @abc.abstractmethod
    def extract_structured_data(
        self,
        text: str,
        schema: Type[T],
    ) -> T:
        """
        Extract structured data matching the given Pydantic schema.

        Args:
            text: The source text to extract from.
            schema: The authoritative Pydantic model class to validate against.

        Returns:
            An instance of ``schema``.

        Raises:
            LLMProviderError: If generation, parsing, or schema validation fails.
        """
        pass

    def generate_completion(
        self,
        messages: Sequence[dict[str, str]],
        *,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
        schema_name: str = "structured_output",
        chat_template_kwargs: dict[str, Any] | None = None,
    ) -> LLMCompletionResult:
        """
        Execute a general-purpose chat completion (foundation for future agents).

        Providers that support chat completions override this method.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not implement generate_completion()."
        )


def _default_urllib_transport(
    method: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any] | None,
    timeout_seconds: float,
) -> tuple[int, str]:
    """Standard-library HTTP JSON transport (zero external dependencies)."""
    body_bytes = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = dict(headers)
    if body_bytes is not None:
        req_headers.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(
        url=url,
        data=body_bytes,
        headers=req_headers,
        method=method.upper(),
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as resp:
            return int(resp.status), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return int(exc.code), err_body
    except (socket.timeout, TimeoutError) as exc:
        raise LLMProviderError(
            f"Request to {url} timed out after {timeout_seconds}s.",
            category=LLMFailureCategory.TIMEOUT_ERROR,
            details={"url": url, "timeout_seconds": timeout_seconds},
        ) from exc
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            raise LLMProviderError(
                f"Request to {url} timed out after {timeout_seconds}s.",
                category=LLMFailureCategory.TIMEOUT_ERROR,
                details={"url": url, "timeout_seconds": timeout_seconds},
            ) from exc
        raise LLMProviderError(
            f"Transport error contacting {url}: {exc.reason}",
            category=LLMFailureCategory.TRANSPORT_ERROR,
            details={"url": url},
        ) from exc
    except Exception as exc:
        raise LLMProviderError(
            f"Unexpected transport error contacting {url}: {type(exc).__name__}: {exc}",
            category=LLMFailureCategory.TRANSPORT_ERROR,
            details={"url": url},
        ) from exc


class OpenAICompatibleLLMProvider(LLMProvider):
    """
    Provider-independent OpenAI-compatible HTTP LLM client.

    Supports vLLM and other OpenAI-compatible chat-completion servers with:
    - Model metadata discovery via ``GET /models`` (where supported).
    - Exact server-side prompt tokenization via ``POST /tokenize`` (where supported).
    - Context-window-aware output-token budgeting.
    - Schema-constrained JSON generation (``structured_outputs`` or ``response_format``).
    - Optional reasoning / chat-template controls without hard-coding model specifics.
    - Explicit non-repairing JSON & Pydantic validation with bounded targeted retries.
    """

    VALID_STRUCTURED_MODES = frozenset(
        {"auto", "structured_outputs", "response_format", "none"}
    )

    def __init__(
        self,
        *,
        base_url: str,
        model_name: str,
        api_key: str | None = None,
        timeout_seconds: float = 180.0,
        max_retries: int = 2,
        default_temperature: float = 0.0,
        structured_output_mode: str = "auto",
        chat_template_kwargs: dict[str, Any] | None = None,
        safety_margin_tokens: int = 64,
        min_output_tokens: int = 256,
        default_max_tokens: int | None = None,
        transport: HTTPTransport | None = None,
        extraction_messages_builder: Callable[..., list[dict[str, str]]] | None = None,
    ) -> None:
        cleaned_url = (base_url or "").strip().rstrip("/")
        if not cleaned_url or not cleaned_url.startswith(("http://", "https://")):
            raise ValueError(
                f"base_url must be a valid http:// or https:// URL, got {base_url!r}."
            )
        cleaned_model = (model_name or "").strip()
        if not cleaned_model:
            raise ValueError("model_name must be a non-empty string.")
        if timeout_seconds <= 0:
            raise ValueError(
                f"timeout_seconds must be positive, got {timeout_seconds}."
            )
        if max_retries < 0:
            raise ValueError(
                f"max_retries must be non-negative, got {max_retries}."
            )
        if safety_margin_tokens < 0:
            raise ValueError(
                f"safety_margin_tokens must be non-negative, got {safety_margin_tokens}."
            )
        if min_output_tokens <= 0:
            raise ValueError(
                f"min_output_tokens must be positive, got {min_output_tokens}."
            )
        if default_max_tokens is not None and default_max_tokens <= 0:
            raise ValueError(
                f"default_max_tokens must be positive when set, got {default_max_tokens}."
            )
        mode = structured_output_mode.strip().lower()
        if mode not in self.VALID_STRUCTURED_MODES:
            raise ValueError(
                f"Unsupported structured_output_mode {structured_output_mode!r}; "
                f"expected one of {sorted(self.VALID_STRUCTURED_MODES)}."
            )

        self.base_url = cleaned_url
        self.model_name = cleaned_model
        self._api_key = api_key.strip() if api_key and api_key.strip() else None
        self.timeout_seconds = float(timeout_seconds)
        self.max_retries = int(max_retries)
        self.default_temperature = float(default_temperature)
        self.structured_output_mode = mode
        self.chat_template_kwargs: dict[str, Any] | None = (
            dict(chat_template_kwargs) if chat_template_kwargs is not None else None
        )
        self.safety_margin_tokens = int(safety_margin_tokens)
        self.min_output_tokens = int(min_output_tokens)
        self.default_max_tokens = default_max_tokens
        self._transport: HTTPTransport = transport or _default_urllib_transport
        self._extraction_messages_builder = extraction_messages_builder

        self._cached_model_metadata: ModelMetadata | None = None
        self.last_extraction_metadata: dict[str, Any] | None = None

    def _build_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {"Accept": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _server_root_url(self) -> str:
        """Derive the root server URL (stripping trailing '/v1' for endpoints like /tokenize)."""
        if self.base_url.endswith("/v1"):
            return self.base_url[:-3]
        return self.base_url

    def _request_json(
        self,
        method: str,
        url: str,
        payload: dict[str, Any] | None = None,
        *,
        timeout_seconds: float | None = None,
    ) -> tuple[int, dict[str, Any], float]:
        t0 = time.monotonic()
        status, raw_text = self._transport(
            method,
            url,
            self._build_headers(),
            payload,
            timeout_seconds if timeout_seconds is not None else self.timeout_seconds,
        )
        latency = round(time.monotonic() - t0, 3)

        if status < 200 or status >= 300:
            raise LLMProviderError(
                f"HTTP {status} from {url}: {raw_text[:500]}",
                category=LLMFailureCategory.HTTP_ERROR,
                details={
                    "status_code": status,
                    "url": url,
                    "response_preview": raw_text[:1000],
                },
            )

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise LLMProviderError(
                f"Server returned non-JSON HTTP {status} body from {url}: {exc}",
                category=LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE,
                details={"status_code": status, "url": url, "raw_preview": raw_text[:400]},
            ) from exc

        if not isinstance(parsed, dict):
            raise LLMProviderError(
                f"Expected JSON object from {url}, received {type(parsed).__name__}.",
                category=LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE,
                details={"status_code": status, "url": url},
            )
        return status, parsed, latency

    def discover_model_metadata(self, *, force_refresh: bool = False) -> ModelMetadata:
        """
        Discover served model metadata (such as ``max_model_len``) via ``GET /models``.

        Gracefully returns partial metadata if the endpoint is unsupported (404/405),
        but raises ``MODEL_NOT_FOUND`` if ``/models`` returns a model list that excludes
        the configured ``model_name``.
        """
        if self._cached_model_metadata is not None and not force_refresh:
            return self._cached_model_metadata

        models_url = f"{self.base_url}/models"
        try:
            _, payload, _ = self._request_json(
                "GET",
                models_url,
                timeout_seconds=min(self.timeout_seconds, 30.0),
            )
        except LLMProviderError as exc:
            if (
                exc.category == LLMFailureCategory.HTTP_ERROR.value
                and exc.details.get("status_code") in (404, 405, 501)
            ):
                logger.debug("Endpoint %s not supported; continuing without model metadata.", models_url)
                meta = ModelMetadata(model_id=self.model_name, max_model_len=None)
                self._cached_model_metadata = meta
                return meta
            raise

        models_list = payload.get("data")
        if not isinstance(models_list, list):
            meta = ModelMetadata(model_id=self.model_name, max_model_len=None, raw=payload)
            self._cached_model_metadata = meta
            return meta

        available_ids: list[str] = []
        for entry in models_list:
            if not isinstance(entry, dict):
                continue
            mid = entry.get("id")
            if isinstance(mid, str):
                available_ids.append(mid)
            if mid == self.model_name:
                raw_len = entry.get("max_model_len")
                max_len = int(raw_len) if isinstance(raw_len, int) and raw_len > 0 else None
                meta = ModelMetadata(model_id=self.model_name, max_model_len=max_len, raw=entry)
                self._cached_model_metadata = meta
                return meta

        if available_ids:
            raise LLMProviderError(
                f"Configured model {self.model_name!r} is not listed by {models_url}. "
                f"Available models: {available_ids}",
                category=LLMFailureCategory.MODEL_NOT_FOUND,
                details={"configured_model": self.model_name, "available_models": available_ids},
            )

        meta = ModelMetadata(model_id=self.model_name, max_model_len=None, raw=payload)
        self._cached_model_metadata = meta
        return meta

    def count_prompt_tokens(
        self,
        messages: Sequence[dict[str, str]],
        *,
        chat_template_kwargs: dict[str, Any] | None = None,
    ) -> tuple[int | None, int | None]:
        """
        Count exact prompt tokens using the server's ``POST /tokenize`` endpoint.

        Returns ``(prompt_tokens, max_model_len)`` or ``(None, None)`` when ``/tokenize``
        is not supported by the target OpenAI-compatible server. Never substitutes
        character-count heuristics for exact token counts.
        """
        tok_url = f"{self._server_root_url()}/tokenize"
        req_body: dict[str, Any] = {
            "model": self.model_name,
            "messages": list(messages),
            "add_generation_prompt": True,
        }
        effective_kwargs = (
            chat_template_kwargs if chat_template_kwargs is not None else self.chat_template_kwargs
        )
        if effective_kwargs:
            req_body["chat_template_kwargs"] = dict(effective_kwargs)

        try:
            _, resp, _ = self._request_json(
                "POST",
                tok_url,
                req_body,
                timeout_seconds=min(self.timeout_seconds, 30.0),
            )
        except LLMProviderError as exc:
            sc = exc.details.get("status_code")
            if exc.category == LLMFailureCategory.HTTP_ERROR.value and sc in (400, 422):
                # Retry once without optional vLLM template flags
                try:
                    _, resp, _ = self._request_json(
                        "POST",
                        tok_url,
                        {"model": self.model_name, "messages": list(messages)},
                        timeout_seconds=min(self.timeout_seconds, 30.0),
                    )
                except LLMProviderError:
                    return None, None
            elif exc.category == LLMFailureCategory.HTTP_ERROR.value and sc in (404, 405, 501):
                logger.debug("Server does not expose %s; skipping server-side tokenization.", tok_url)
                return None, None
            else:
                raise

        count = resp.get("count")
        max_len = resp.get("max_model_len")
        prompt_tokens = int(count) if isinstance(count, int) and count > 0 else None
        served_max = int(max_len) if isinstance(max_len, int) and max_len > 0 else None
        return prompt_tokens, served_max

    def compute_output_token_budget(
        self,
        messages: Sequence[dict[str, str]],
        *,
        requested_max_tokens: int | None = None,
        chat_template_kwargs: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Compute a safe ``max_tokens`` budget bounded by the served context window.

        Raises ``CONTEXT_WINDOW_INSUFFICIENT`` if remaining context capacity is smaller
        than ``self.min_output_tokens``.
        """
        meta = self.discover_model_metadata()
        prompt_tokens, tok_max_len = self.count_prompt_tokens(
            messages,
            chat_template_kwargs=chat_template_kwargs,
        )
        effective_max_len = tok_max_len or meta.max_model_len

        available_tokens: int | None = None
        allocated_max_tokens = (
            requested_max_tokens if requested_max_tokens is not None else self.default_max_tokens
        )

        if effective_max_len is not None and prompt_tokens is not None:
            available_tokens = effective_max_len - prompt_tokens - self.safety_margin_tokens
            if available_tokens < self.min_output_tokens:
                raise LLMProviderError(
                    (
                        f"Served context window ({effective_max_len} tokens) leaves only "
                        f"{available_tokens} output tokens after {prompt_tokens} prompt tokens "
                        f"and {self.safety_margin_tokens} safety margin "
                        f"(minimum required: {self.min_output_tokens})."
                    ),
                    category=LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT,
                    details={
                        "max_model_len": effective_max_len,
                        "prompt_tokens": prompt_tokens,
                        "safety_margin_tokens": self.safety_margin_tokens,
                        "available_completion_tokens": available_tokens,
                        "min_output_tokens": self.min_output_tokens,
                    },
                )
            if allocated_max_tokens is None:
                allocated_max_tokens = available_tokens
            else:
                allocated_max_tokens = min(allocated_max_tokens, available_tokens)
        elif effective_max_len is not None and allocated_max_tokens is not None:
            max_safe = max(1, effective_max_len - self.safety_margin_tokens)
            allocated_max_tokens = min(allocated_max_tokens, max_safe)

        return {
            "served_max_model_len": effective_max_len,
            "tokenized_prompt_tokens": prompt_tokens,
            "safety_margin_tokens": self.safety_margin_tokens,
            "available_completion_tokens": available_tokens,
            "allocated_max_tokens": allocated_max_tokens,
        }

    def _build_chat_payload(
        self,
        messages: Sequence[dict[str, str]],
        *,
        temperature: float,
        max_tokens: int | None,
        json_schema: dict[str, Any] | None,
        schema_name: str,
        structured_mechanism: str,
        chat_template_kwargs: dict[str, Any] | None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": list(messages),
            "temperature": temperature,
            "stream": False,
        }
        if max_tokens is not None:
            payload["max_tokens"] = int(max_tokens)

        effective_kwargs = (
            chat_template_kwargs if chat_template_kwargs is not None else self.chat_template_kwargs
        )
        if effective_kwargs:
            payload["chat_template_kwargs"] = dict(effective_kwargs)

        # Strictly send ONLY ONE structured-output mechanism per request
        if json_schema is not None and structured_mechanism != "none":
            if structured_mechanism == "structured_outputs":
                payload["structured_outputs"] = {"json": json_schema}
            elif structured_mechanism == "response_format":
                payload["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema_name,
                        "schema": json_schema,
                        "strict": True,
                    },
                }
            else:
                raise LLMProviderError(
                    f"Unknown structured output mechanism: {structured_mechanism!r}",
                    category=LLMFailureCategory.CONFIGURATION_ERROR,
                )
        return payload

    def _parse_chat_response(
        self,
        resp_body: dict[str, Any],
        latency_seconds: float,
        *,
        reject_truncation: bool = True,
    ) -> LLMCompletionResult:
        choices = resp_body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise LLMProviderError(
                "Chat completion response contains no 'choices' entries.",
                category=LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE,
                details={"response_keys": list(resp_body.keys())},
            )

        choice0 = choices[0]
        if not isinstance(choice0, dict):
            raise LLMProviderError(
                "Chat completion choice[0] is not a JSON object.",
                category=LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE,
            )

        message = choice0.get("message")
        if not isinstance(message, dict):
            raise LLMProviderError(
                "Chat completion choice[0] is missing a 'message' object.",
                category=LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE,
            )

        finish_reason = choice0.get("finish_reason")
        raw_usage = resp_body.get("usage") if isinstance(resp_body.get("usage"), dict) else {}
        usage = LLMUsage(
            prompt_tokens=raw_usage.get("prompt_tokens"),
            completion_tokens=raw_usage.get("completion_tokens"),
            total_tokens=raw_usage.get("total_tokens"),
        )
        raw_content = message.get("content")
        reasoning_content = message.get("reasoning_content") or message.get("reasoning")

        if reject_truncation and finish_reason == "length":
            raise LLMProviderError(
                (
                    f"Generation truncated (finish_reason='length', "
                    f"prompt_tokens={usage.prompt_tokens}, "
                    f"completion_tokens={usage.completion_tokens}, "
                    f"total_tokens={usage.total_tokens}). "
                    "Incomplete output rejected without artificial repair."
                ),
                category=LLMFailureCategory.TRUNCATED_OUTPUT,
                details={
                    "finish_reason": finish_reason,
                    "usage": raw_usage,
                    "raw_tail": (raw_content or "")[-250:] if isinstance(raw_content, str) else "",
                },
            )

        if finish_reason is not None and finish_reason not in ("stop", "length"):
            raise LLMProviderError(
                f"Unexpected finish_reason={finish_reason!r} from inference server.",
                category=LLMFailureCategory.UNEXPECTED_FINISH_REASON,
                details={"finish_reason": finish_reason, "usage": raw_usage},
            )

        if not isinstance(raw_content, str) or not raw_content.strip():
            raise LLMProviderError(
                (
                    "Model returned empty assistant content "
                    f"(finish_reason={finish_reason!r}, reasoning_present={bool(reasoning_content)})."
                ),
                category=LLMFailureCategory.EMPTY_RESPONSE,
                details={
                    "finish_reason": finish_reason,
                    "usage": raw_usage,
                    "reasoning_present": bool(reasoning_content),
                },
            )

        stripped = raw_content.strip()
        if stripped.startswith("Thinking Process:"):
            raise LLMProviderError(
                "Model emitted unparsed reasoning text into assistant content.",
                category=LLMFailureCategory.THINKING_LEAKAGE,
                details={"content_preview": stripped[:200]},
            )

        return LLMCompletionResult(
            content=stripped,
            finish_reason=finish_reason,
            model=str(resp_body.get("model") or self.model_name),
            usage=usage,
            latency_seconds=latency_seconds,
            reasoning_content=reasoning_content if isinstance(reasoning_content, str) else None,
            raw_response=resp_body,
        )

    def generate_completion(
        self,
        messages: Sequence[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
        schema_name: str = "structured_output",
        chat_template_kwargs: dict[str, Any] | None = None,
    ) -> LLMCompletionResult:
        """Execute a validated chat completion against the OpenAI-compatible server."""
        if not messages:
            raise LLMProviderError(
                "messages must contain at least one message.",
                category=LLMFailureCategory.CONFIGURATION_ERROR,
            )

        effective_temp = (
            self.default_temperature if temperature is None else float(temperature)
        )
        budget = self.compute_output_token_budget(
            messages,
            requested_max_tokens=max_tokens,
            chat_template_kwargs=chat_template_kwargs,
        )
        mechanism = (
            "structured_outputs"
            if self.structured_output_mode == "auto"
            else self.structured_output_mode
        )
        completions_url = f"{self.base_url}/chat/completions"

        for attempt in range(1, self.max_retries + 2):
            payload = self._build_chat_payload(
                messages,
                temperature=effective_temp,
                max_tokens=budget["allocated_max_tokens"],
                json_schema=json_schema,
                schema_name=schema_name,
                structured_mechanism=mechanism if json_schema is not None else "none",
                chat_template_kwargs=chat_template_kwargs,
            )
            try:
                _, resp_body, latency = self._request_json("POST", completions_url, payload)
                return self._parse_chat_response(resp_body, latency, reject_truncation=True)
            except LLMProviderError as exc:
                if attempt > self.max_retries:
                    raise
                if (
                    exc.category == LLMFailureCategory.HTTP_ERROR.value
                    and exc.details.get("status_code") in (400, 422)
                    and json_schema is not None
                    and self.structured_output_mode == "auto"
                    and mechanism == "structured_outputs"
                ):
                    logger.info(
                        "Server rejected 'structured_outputs' (HTTP %s); falling back once to 'response_format'.",
                        exc.details.get("status_code"),
                    )
                    mechanism = "response_format"
                    continue
                if exc.category == LLMFailureCategory.TIMEOUT_ERROR.value or (
                    exc.category == LLMFailureCategory.HTTP_ERROR.value
                    and exc.details.get("status_code") in (502, 503, 504)
                ):
                    logger.warning(
                        "Transient LLM failure on attempt %d/%d (%s); retrying.",
                        attempt,
                        self.max_retries + 1,
                        exc.category,
                    )
                    continue
                raise

        raise LLMProviderError(
            "Exhausted completion retries unexpectedly.",
            category=LLMFailureCategory.PROVIDER_ERROR,
        )

    @staticmethod
    def _build_extraction_messages(
        text: str,
        *,
        compact_mode: bool = False,
        retry_feedback: str | None = None,
    ) -> list[dict[str, str]]:
        """Build domain-agnostic structured extraction messages (domain prompts belong in the extraction layer)."""
        if compact_mode:
            system_msg = (
                "Return compact single-line JSON matching schema. "
                "Extract only stated facts, exact numbers/units, verbatim quotes; omit optional properties."
            )
            user_msg = f"Source:\n{text}"
        else:
            system_msg = (
                "You are a strict structured data extraction assistant. "
                "Return compact single-line JSON (no indentation) matching the enforced schema. "
                "Extract ONLY facts stated in the text; preserve exact numbers/units/qualifiers; "
                "copy quotations verbatim; omit non-matching items or return empty lists."
            )
            user_msg = f"Extract structured data from:\n{text}"
        if retry_feedback:
            concise_fb = " ".join(retry_feedback.split())[:160]
            user_msg += f"\nFix: {concise_fb}"
        return [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_msg},
        ]

    def extract_structured_data(
        self,
        text: str,
        schema: Type[T],
        *,
        messages_builder: Callable[..., list[dict[str, str]]] | None = None,
        max_retries_override: int | None = None,
    ) -> T:
        """
        Extract and validate structured data matching the authoritative Pydantic ``schema``.

        Never artificially repairs truncated or malformed JSON and never silently
        returns empty results after a failure.
        """
        json_schema = schema.model_json_schema()
        mechanism = (
            "structured_outputs"
            if self.structured_output_mode == "auto"
            else self.structured_output_mode
        )
        compact_mode = False
        retry_feedback: str | None = None
        completions_url = f"{self.base_url}/chat/completions"
        attempt_log: list[dict[str, Any]] = []
        active_builder = (
            messages_builder
            or self._extraction_messages_builder
            or self._build_extraction_messages
        )
        effective_max_retries = (
            self.max_retries if max_retries_override is None else max(0, int(max_retries_override))
        )
        last_request_signature: tuple[str, str, int | None, str] | None = None
        last_prompt_tokens: int | None = None

        for attempt in range(1, effective_max_retries + 2):
            prompt_mode = "compact" if compact_mode else "normal"
            messages = active_builder(
                text,
                compact_mode=compact_mode,
                retry_feedback=retry_feedback,
            )
            budget = self.compute_output_token_budget(
                messages,
                requested_max_tokens=self.default_max_tokens,
            )
            req_signature = (
                mechanism,
                prompt_mode,
                budget.get("allocated_max_tokens"),
                json.dumps(messages, sort_keys=True),
            )
            prev_status = attempt_log[-1].get("status", "") if attempt_log else ""
            prev_was_transient = (
                prev_status == f"FAILED:{LLMFailureCategory.TIMEOUT_ERROR.value}"
                or (
                    prev_status == f"FAILED:{LLMFailureCategory.HTTP_ERROR.value}"
                    and attempt_log[-1].get("transient_http", False)
                )
            )
            if attempt > 1 and not prev_was_transient and req_signature == last_request_signature:
                raise LLMProviderError(
                    (
                        f"Aborting retry {attempt}: request parameters did not change "
                        f"(mode={prompt_mode}, allocated_max_tokens={budget.get('allocated_max_tokens')})."
                    ),
                    category=LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT,
                    details={"token_budget": budget, "attempt_log": attempt_log},
                )
            if (
                attempt > 1
                and compact_mode
                and last_prompt_tokens is not None
                and budget.get("tokenized_prompt_tokens") is not None
                and budget["tokenized_prompt_tokens"] > last_prompt_tokens
                and attempt_log
                and attempt_log[-1].get("status") == f"FAILED:{LLMFailureCategory.TRUNCATED_OUTPUT.value}"
            ):
                raise LLMProviderError(
                    (
                        f"Compact mode increased prompt tokens "
                        f"({budget['tokenized_prompt_tokens']} > {last_prompt_tokens}) after truncation "
                        f"inside max_model_len={budget.get('served_max_model_len')}."
                    ),
                    category=LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT,
                    details={"token_budget": budget, "attempt_log": attempt_log},
                )

            last_request_signature = req_signature
            last_prompt_tokens = budget.get("tokenized_prompt_tokens")

            payload = self._build_chat_payload(
                messages,
                temperature=self.default_temperature,
                max_tokens=budget["allocated_max_tokens"],
                json_schema=json_schema,
                schema_name=schema.__name__,
                structured_mechanism=mechanism,
                chat_template_kwargs=self.chat_template_kwargs,
            )
            attempt_rec: dict[str, Any] = {
                "attempt": attempt,
                "prompt_mode": prompt_mode,
                "mechanism": mechanism,
                "compact_mode": compact_mode,
                "served_max_model_len": budget.get("served_max_model_len"),
                "tokenized_prompt_tokens": budget.get("tokenized_prompt_tokens"),
                "safety_margin_tokens": budget.get("safety_margin_tokens"),
                "allocated_max_tokens": budget.get("allocated_max_tokens"),
                "token_budget": budget,
            }

            try:
                _, resp_body, latency = self._request_json("POST", completions_url, payload)
                attempt_rec["latency_seconds"] = latency
                raw_usage = resp_body.get("usage") if isinstance(resp_body.get("usage"), dict) else {}
                raw_choices = resp_body.get("choices") if isinstance(resp_body.get("choices"), list) else []
                if raw_choices and isinstance(raw_choices[0], dict):
                    attempt_rec["finish_reason"] = raw_choices[0].get("finish_reason")
                attempt_rec["prompt_tokens"] = raw_usage.get("prompt_tokens")
                attempt_rec["completion_tokens"] = raw_usage.get("completion_tokens")
                attempt_rec["total_tokens"] = raw_usage.get("total_tokens")

                completion = self._parse_chat_response(
                    resp_body,
                    latency,
                    reject_truncation=True,
                )

                try:
                    parsed_dict = json.loads(completion.content)
                except json.JSONDecodeError as exc:
                    raise LLMProviderError(
                        f"Failed to parse JSON from LLM output: {exc}",
                        category=LLMFailureCategory.INVALID_JSON,
                        details={"raw_tail": completion.content[-300:]},
                    ) from exc

                if not isinstance(parsed_dict, dict):
                    raise LLMProviderError(
                        f"Expected top-level JSON object, got {type(parsed_dict).__name__}.",
                        category=LLMFailureCategory.INVALID_JSON,
                    )

                try:
                    validated = schema.model_validate(parsed_dict)
                except ValidationError as exc:
                    raise LLMProviderError(
                        f"Structured output failed {schema.__name__} validation: {exc}",
                        category=LLMFailureCategory.SCHEMA_VALIDATION_ERROR,
                        details={"errors": exc.errors()},
                    ) from exc

                attempt_rec["status"] = "PASSED"
                attempt_log.append(attempt_rec)
                self.last_extraction_metadata = {
                    "mechanism_used": mechanism,
                    "attempts_used": len(attempt_log),
                    "latency_seconds": completion.latency_seconds,
                    "finish_reason": completion.finish_reason,
                    "model": completion.model,
                    "usage": {
                        "prompt_tokens": completion.usage.prompt_tokens,
                        "completion_tokens": completion.usage.completion_tokens,
                        "total_tokens": completion.usage.total_tokens,
                    },
                    "token_budget": budget,
                    "schema_class": schema.__name__,
                    "attempt_log": attempt_log,
                }
                return validated

            except LLMProviderError as exc:
                attempt_rec["status"] = f"FAILED:{exc.category}"
                attempt_rec["error"] = str(exc)
                attempt_log.append(attempt_rec)
                self.last_extraction_metadata = {
                    "mechanism_used": mechanism,
                    "attempts_used": len(attempt_log),
                    "last_error_category": exc.category,
                    "last_error": str(exc),
                    "token_budget": budget,
                    "schema_class": schema.__name__,
                    "attempt_log": attempt_log,
                }

                if attempt > effective_max_retries:
                    raise

                # Bounded, targeted recovery for recoverable failures only
                if (
                    exc.category == LLMFailureCategory.HTTP_ERROR.value
                    and exc.details.get("status_code") in (400, 422)
                    and self.structured_output_mode == "auto"
                    and mechanism == "structured_outputs"
                ):
                    logger.info(
                        "Server rejected 'structured_outputs' (HTTP %s); retrying with 'response_format'.",
                        exc.details.get("status_code"),
                    )
                    mechanism = "response_format"
                    continue

                if exc.category == LLMFailureCategory.TRUNCATED_OUTPUT.value:
                    if not compact_mode:
                        logger.warning(
                            "Extraction truncated at max_tokens=%s (prompt_tokens=%s); switching to compact prompt.",
                            budget.get("allocated_max_tokens"),
                            budget.get("tokenized_prompt_tokens"),
                        )
                        compact_mode = True
                        retry_feedback = None
                        continue
                    raise LLMProviderError(
                        (
                            f"Structured extraction remained truncated even in compact mode "
                            f"(prompt_tokens={budget.get('tokenized_prompt_tokens')}, "
                            f"allocated_max_tokens={budget.get('allocated_max_tokens')}, "
                            f"max_model_len={budget.get('served_max_model_len')})."
                        ),
                        category=LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT,
                        details={"token_budget": budget, "attempt_log": attempt_log},
                    ) from exc

                if exc.category in (
                    LLMFailureCategory.INVALID_JSON.value,
                    LLMFailureCategory.SCHEMA_VALIDATION_ERROR.value,
                    LLMFailureCategory.EMPTY_RESPONSE.value,
                ):
                    logger.warning(
                        "Recoverable structured output error (%s) on attempt %d; retrying with feedback.",
                        exc.category,
                        attempt,
                    )
                    compact_mode = True
                    retry_feedback = str(exc)[:160]
                    continue

                if exc.category == LLMFailureCategory.TIMEOUT_ERROR.value or (
                    exc.category == LLMFailureCategory.HTTP_ERROR.value
                    and exc.details.get("status_code") in (502, 503, 504)
                ):
                    if exc.category == LLMFailureCategory.HTTP_ERROR.value:
                        attempt_rec["transient_http"] = True
                    logger.warning(
                        "Transient extraction failure (%s) on attempt %d; retrying.",
                        exc.category,
                        attempt,
                    )
                    continue

                # Permanent errors (401, 403, 404, MODEL_NOT_FOUND, CONTEXT_WINDOW_INSUFFICIENT, etc.)
                raise

        raise LLMProviderError(
            "Exhausted structured extraction retries unexpectedly.",
            category=LLMFailureCategory.PROVIDER_ERROR,
        )


class GoogleGenAIProvider(LLMProvider):
    """Implementation for Google's Gemini API."""

    def __init__(self, api_key: str | None, model_name: str) -> None:
        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:
            raise RuntimeError(
                "google-genai package is required. "
                "Install it with `pip install google-genai`."
            ) from exc

        # The SDK automatically uses GOOGLE_API_KEY from the environment
        # if api_key is None, but we pass it explicitly if we have one.
        self.client = genai.Client(api_key=api_key) if api_key else genai.Client()
        self.model_name = model_name
        self._types = types

    def extract_structured_data(
        self,
        text: str,
        schema: Type[T],
    ) -> T:
        prompt = (
            "You are a strict data extraction system for an urban flood disaster "
            "preparedness knowledge graph.\n\n"
            "Extract entities, relationships, and claims from the following text.\n"
            "CRITICAL RULES:\n"
            "1. Use ONLY the provided text. Do not invent information.\n"
            "2. If an entity/relationship/claim is not present, return empty lists.\n"
            "3. Extract exact quotes for evidence_quote fields.\n"
            "4. Allowed Entity Types: Zone, Risk, Infrastructure, Mitigation, Budget, Policy, Project.\n"
            "5. Allowed Relationship Types: HAS_RISK, AFFECTS, REQUIRES, FUNDS, LOCATED_IN, ADDRESSES, REGULATES, APPLIES_TO.\n"
            "6. Claims must be standalone sentences asserting a fact found in the text.\n"
            f"--- TEXT START ---\n{text}\n--- TEXT END ---\n"
        )

        logger.debug("Requesting structured extraction from %s", self.model_name)

        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=self._types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0.0,
                ),
            )
        except Exception as exc:
            logger.error("LLM API call failed: %s", exc)
            raise LLMProviderError("LLM API call failed.") from exc

        if not response.text:
            raise LLMProviderError("LLM returned an empty response.")

        try:
            parsed_dict = json.loads(response.text)
            return schema.model_validate(parsed_dict)
        except Exception as exc:
            logger.error("Failed to parse LLM structured output: %s", exc)
            raise LLMProviderError(
                f"Failed to parse LLM structured output: {exc}"
            ) from exc


def create_llm_provider(settings: Settings) -> LLMProvider:
    """
    Factory to create the configured LLM provider.

    Provider selection is strictly configuration-driven with zero automatic
    fallback to paid external APIs.
    """
    provider_name = settings.llm_provider.strip().lower()

    if provider_name in ("google-genai", "google_genai"):
        return GoogleGenAIProvider(
            api_key=settings.llm_api_key,
            model_name=settings.llm_model,
        )

    if provider_name in ("openai_compatible", "openai-compatible"):
        if not settings.llm_base_url:
            raise ValueError(
                "LLM_BASE_URL must be configured when LLM_PROVIDER is 'openai_compatible'."
            )
        chat_template_kwargs: dict[str, Any] | None = None
        if settings.llm_enable_thinking is not None:
            chat_template_kwargs = {"enable_thinking": settings.llm_enable_thinking}

        return OpenAICompatibleLLMProvider(
            base_url=settings.llm_base_url,
            model_name=settings.llm_model,
            api_key=settings.llm_api_key,
            timeout_seconds=settings.llm_timeout_seconds,
            max_retries=settings.llm_max_retries,
            chat_template_kwargs=chat_template_kwargs,
        )

    raise ValueError(f"Unsupported LLM provider: {settings.llm_provider}")
