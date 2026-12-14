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
import math
import re
import socket
import threading
import time
from typing import Any, Callable, Generic, Sequence, Type, TypeVar
import urllib.error
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import urllib.request

from pydantic import BaseModel, ValidationError

from src.config.settings import Settings
from src.extraction.ontology import ENTITY_TYPES, RELATIONSHIP_TYPES

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Transport signature: (method, url, headers, payload, timeout_seconds) -> (status_code, body_text)
HTTPTransport = Callable[
    [str, str, dict[str, str], dict[str, Any] | None, float],
    tuple[int, str],
]

_SENSITIVE_QUERY_KEYS = frozenset(
    {
        "key",
        "api_key",
        "apikey",
        "x-api-key",
        "x_api_key",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "client_secret",
        "password",
        "passwd",
        "auth",
        "credential",
        "credentials",
        "sig",
    }
)
_SENSITIVE_DETAIL_KEYS = frozenset(
    {
        "api_key",
        "apikey",
        "x-api-key",
        "x_api_key",
        "authorization",
        "auth",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "client_secret",
        "password",
        "passwd",
        "credential",
        "credentials",
        "bearer",
    }
)
_RETRYABLE_HTTP_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
_BEARER_RE = re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._\-+=/:]+")
_SK_SECRET_RE = re.compile(r"\b(?:sk|rk|pk)-[A-Za-z0-9_\-]{6,}")
_HF_SECRET_RE = re.compile(r"\bhf_[A-Za-z0-9]{6,}")
_AIZA_SECRET_RE = re.compile(r"\bAIza[A-Za-z0-9_\-]{10,}")
_JSON_KV_SECRET_RE = re.compile(
    r'(?i)(["\'](?:api_key|apikey|x-api-key|x_api_key|token|access_token|refresh_token|secret|client_secret|password|passwd|authorization|auth|credential|credentials)["\']\s*:\s*["\'])(?:Bearer\s+)?([^"\']*)(["\'])'
)
_KV_SECRET_RE = re.compile(
    r"(?i)(\b(?:api_key|apikey|x-api-key|x_api_key|token|access_token|refresh_token|secret|client_secret|password|passwd|authorization|auth|credential|credentials)\b\s*[:=]\s*)(?:Bearer\s+)?([^\s,;\"'}\]]+)"
)
_URL_USERINFO_RE = re.compile(r"(https?://)([^/\s@]+@)")
_URL_SENSITIVE_QP_RE = re.compile(
    r"(?i)([?&](?:key|api_key|apikey|x-api-key|x_api_key|token|access_token|refresh_token|secret|client_secret|password|passwd|auth|credential|credentials|sig)=)([^&#\s]+)"
)


def _sanitize_url(url: str) -> str:
    """Strip embedded credentials and sensitive query parameters without ever raising."""
    raw = str(url or "").strip()
    if not raw:
        return raw
    try:
        parts = urlsplit(raw)
        hostname = parts.hostname or ""
        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"
        try:
            port_val = parts.port
            port_suffix = f":{port_val}" if port_val is not None else ""
        except ValueError:
            # Preserve invalid port marker safely without crashing sanitization
            raw_hostport = parts.netloc.rsplit("@", 1)[-1]
            port_suffix = f":{raw_hostport.rsplit(':', 1)[-1]}" if ":" in raw_hostport else ""
        netloc = f"{hostname}{port_suffix}" if hostname else ""
        if parts.query:
            sanitized_pairs = [
                (k, "[REDACTED]" if k.strip().lower() in _SENSITIVE_QUERY_KEYS else v)
                for k, v in parse_qsl(parts.query, keep_blank_values=True)
            ]
            query = urlencode(sanitized_pairs)
        else:
            query = ""
        return urlunsplit((parts.scheme, netloc, parts.path, query, ""))
    except Exception:
        fallback = _URL_USERINFO_RE.sub(r"\1[REDACTED]@", raw)
        return _URL_SENSITIVE_QP_RE.sub(r"\1[REDACTED]", fallback)


def _sanitize_diagnostic_text(text: str, *, secrets: Sequence[str] = ()) -> str:
    """
    Best-effort redaction of configured secrets, tokens, and URL credentials.

    Exact configured secrets (>= 4 chars) are replaced deterministically regardless of
    format; pattern matching covers common token/header/JSON patterns but is not claimed
    to be a universal secret detector for arbitrary unrecognized strings.
    """
    try:
        cleaned = str(text or "")
        for secret in secrets:
            s = (secret or "").strip() if isinstance(secret, str) else ""
            if s and len(s) >= 4:
                cleaned = cleaned.replace(s, "[REDACTED]")
        cleaned = _URL_USERINFO_RE.sub(r"\1[REDACTED]@", cleaned)
        cleaned = _URL_SENSITIVE_QP_RE.sub(r"\1[REDACTED]", cleaned)
        cleaned = _BEARER_RE.sub(r"\1[REDACTED]", cleaned)
        cleaned = _SK_SECRET_RE.sub("[REDACTED]", cleaned)
        cleaned = _HF_SECRET_RE.sub("[REDACTED]", cleaned)
        cleaned = _AIZA_SECRET_RE.sub("[REDACTED]", cleaned)
        cleaned = _JSON_KV_SECRET_RE.sub(r"\1[REDACTED]\3", cleaned)
        cleaned = _KV_SECRET_RE.sub(r"\1[REDACTED]", cleaned)
        return cleaned
    except Exception:
        return "[DIAGNOSTIC_REDACTED_ON_SANITIZER_ERROR]"


def _sanitize_details(obj: Any, *, secrets: Sequence[str] = ()) -> Any:
    """Recursively redact sensitive keys and credential patterns in diagnostic structures."""
    try:
        if isinstance(obj, str):
            return _sanitize_diagnostic_text(obj, secrets=secrets)
        if isinstance(obj, dict):
            sanitized: dict[str, Any] = {}
            for key, value in obj.items():
                key_str = str(key)
                if key_str.strip().lower() in _SENSITIVE_DETAIL_KEYS:
                    sanitized[key_str] = "[REDACTED]" if value not in (None, "", []) else value
                elif key_str.strip().lower() == "url" and isinstance(value, str):
                    sanitized[key_str] = _sanitize_url(_sanitize_diagnostic_text(value, secrets=secrets))
                else:
                    sanitized[key_str] = _sanitize_details(value, secrets=secrets)
            return sanitized
        if isinstance(obj, (list, tuple)):
            return [_sanitize_details(item, secrets=secrets) for item in obj]
        return obj
    except Exception:
        return {"sanitization_fallback": "[REDACTED]"}


class LLMFailureCategory(str, Enum):
    """Explicit classification for LLM communication and structured output failures."""

    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    TRANSPORT_ERROR = "TRANSPORT_ERROR"
    ENDPOINT_UNAVAILABLE = "ENDPOINT_UNAVAILABLE"
    TIMEOUT_ERROR = "TIMEOUT_ERROR"
    HTTP_ERROR = "HTTP_ERROR"
    AUTHENTICATION_ERROR = "AUTHENTICATION_ERROR"
    RATE_LIMIT_ERROR = "RATE_LIMIT_ERROR"
    INVALID_REQUEST_ERROR = "INVALID_REQUEST_ERROR"
    TRANSIENT_SERVER_ERROR = "TRANSIENT_SERVER_ERROR"
    MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
    CONTEXT_WINDOW_INSUFFICIENT = "CONTEXT_WINDOW_INSUFFICIENT"
    TRUNCATED_OUTPUT = "TRUNCATED_OUTPUT"
    UNEXPECTED_FINISH_REASON = "UNEXPECTED_FINISH_REASON"
    EMPTY_RESPONSE = "EMPTY_RESPONSE"
    THINKING_LEAKAGE = "THINKING_LEAKAGE"
    INVALID_JSON = "INVALID_JSON"
    SCHEMA_VALIDATION_ERROR = "SCHEMA_VALIDATION_ERROR"
    UNEXPECTED_RESPONSE_STRUCTURE = "UNEXPECTED_RESPONSE_STRUCTURE"
    EXHAUSTED_RETRIES = "EXHAUSTED_RETRIES"
    PROVIDER_ERROR = "PROVIDER_ERROR"


class LLMProviderError(RuntimeError):
    """Raised when an LLM provider fails to generate or validate a response."""

    def __init__(
        self,
        message: str,
        *,
        category: str | LLMFailureCategory = LLMFailureCategory.PROVIDER_ERROR,
        sub_category: str | LLMFailureCategory | None = None,
        status_code: int | None = None,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
        secrets: Sequence[str] = (),
    ) -> None:
        safe_message = _sanitize_diagnostic_text(message, secrets=secrets)
        super().__init__(safe_message)
        self.category = (
            category.value if isinstance(category, LLMFailureCategory) else str(category)
        )
        self.sub_category: str | None = (
            sub_category.value
            if isinstance(sub_category, LLMFailureCategory)
            else (str(sub_category) if sub_category is not None else None)
        )
        self.status_code: int | None = int(status_code) if status_code is not None else None
        self.retryable: bool = bool(retryable)
        self.details: dict[str, Any] = _sanitize_details(dict(details or {}), secrets=secrets)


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


@dataclass(frozen=True, slots=True)
class VerificationStages:
    """Explicit separation between transport, inference, JSON, schema, and domain checks."""

    transport_ok: bool
    inference_ok: bool
    json_parsed: bool
    schema_valid: bool
    domain_validated: bool = False

    def to_dict(self) -> dict[str, bool]:
        return {
            "transport_ok": self.transport_ok,
            "inference_ok": self.inference_ok,
            "json_parsed": self.json_parsed,
            "schema_valid": self.schema_valid,
            "domain_validated": self.domain_validated,
        }


@dataclass(frozen=True, slots=True)
class TokenBudgetReport:
    """Detailed pre-flight token budget computation for prompt and schema output."""

    served_max_model_len: int | None
    tokenized_prompt_tokens: int | None
    estimated_prompt_tokens: int
    measurement_mode: str
    safety_margin_tokens: int
    reserved_output_tokens: int
    available_completion_tokens: int | None
    allocated_max_tokens: int | None
    system_tokens_est: int
    user_tokens_est: int
    template_overhead_tokens: int
    schema_overhead_tokens: int
    discovered_max_model_len: int | None = None
    tokenized_max_model_len: int | None = None
    configured_max_model_len: int | None = None
    is_safely_bounded: bool = False
    estimation_uncertainty: str = "none"
    reasoning_enabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "served_max_model_len": self.served_max_model_len,
            "tokenized_prompt_tokens": self.tokenized_prompt_tokens,
            "estimated_prompt_tokens": self.estimated_prompt_tokens,
            "measurement_mode": self.measurement_mode,
            "safety_margin_tokens": self.safety_margin_tokens,
            "reserved_output_tokens": self.reserved_output_tokens,
            "available_completion_tokens": self.available_completion_tokens,
            "allocated_max_tokens": self.allocated_max_tokens,
            "system_tokens_est": self.system_tokens_est,
            "user_tokens_est": self.user_tokens_est,
            "template_overhead_tokens": self.template_overhead_tokens,
            "schema_overhead_tokens": self.schema_overhead_tokens,
            "discovered_max_model_len": self.discovered_max_model_len,
            "tokenized_max_model_len": self.tokenized_max_model_len,
            "configured_max_model_len": self.configured_max_model_len,
            "is_safely_bounded": self.is_safely_bounded,
            "estimation_uncertainty": self.estimation_uncertainty,
            "reasoning_enabled": self.reasoning_enabled,
        }


def _estimate_tokens_heuristic(text: str, *, chars_per_token: float = 3.2) -> int:
    """
    Conservative multilingual, numeric, and punctuation-aware token heuristic.

    NOT a guaranteed exact tokenizer upper bound; accounts for higher token density
    in non-ASCII scripts (e.g. Malayalam), digits, and symbols compared to ASCII prose.
    """
    if not text:
        return 0
    if chars_per_token <= 0:
        raise ValueError(f"chars_per_token must be positive, got {chars_per_token}.")

    ascii_prose = 0
    digits_or_punct = 0
    non_ascii = 0
    for ch in text:
        if ord(ch) > 127:
            non_ascii += 1
        elif ch.isdigit() or (not ch.isalpha() and not ch.isspace()):
            digits_or_punct += 1
        else:
            ascii_prose += 1

    weighted = (ascii_prose / chars_per_token) + (digits_or_punct / 1.5) + (non_ascii * 1.15)
    baseline = len(text) / chars_per_token
    return max(1, math.ceil(max(weighted, baseline)))


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Object-pairs hook rejecting duplicate JSON keys across any nesting depth."""
    seen: set[str] = set()
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError(f"Duplicate JSON key detected: {key!r}")
        seen.add(key)
        obj[key] = value
    return obj


def _reject_nonstandard_json_constant(constant: str) -> Any:
    """Reject non-standard JSON numeric constants (NaN, Infinity, -Infinity)."""
    raise ValueError(f"Non-standard JSON constant not allowed: {constant!r}")


def _parse_strict_json_object(raw_text: str) -> dict[str, Any]:
    """Parse strict RFC 8259 JSON object rejecting duplicate keys and NaN/Infinity."""
    parsed = json.loads(
        raw_text,
        object_pairs_hook=_reject_duplicate_json_keys,
        parse_constant=_reject_nonstandard_json_constant,
    )
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected top-level JSON object, got {type(parsed).__name__}.")
    return parsed


@dataclass(frozen=True, slots=True)
class EvidenceBudgetItem:
    """Whole evidence unit eligible for token-budgeted context packing."""

    evidence_id: str
    text: str
    document_id: str | None = None
    page_number: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    mandatory: bool = False


def serialize_evidence_item_for_prompt(
    item: EvidenceBudgetItem,
    *,
    include_metadata: bool = False,
    include_metadata_keys: Sequence[str] | None = None,
) -> str:
    """
    Deterministically serialize the exact model-visible evidence representation.

    By default ``include_metadata=False``, excluding ``item.metadata`` from the
    prompt so unbudgeted metadata cannot enter model context silently.
    """
    eid = (item.evidence_id or "").strip()
    if not eid:
        raise ValueError("EvidenceBudgetItem.evidence_id must be a non-empty string.")
    doc_part = (item.document_id or "").strip()
    page_part = f"p.{item.page_number}" if item.page_number is not None else "p.unknown"
    base_block = f"[{eid}|{doc_part}|{page_part}] {item.text}"

    selected_meta: dict[str, Any] = {}
    if item.metadata:
        if include_metadata:
            selected_meta = dict(item.metadata)
        elif include_metadata_keys is not None:
            allowed = set(include_metadata_keys)
            selected_meta = {k: v for k, v in item.metadata.items() if k in allowed}

    if selected_meta:
        meta_json = json.dumps(selected_meta, sort_keys=True, ensure_ascii=False)
        return f"{base_block} | metadata={meta_json}"
    return base_block


@dataclass(frozen=True, slots=True)
class EvidenceBudgetPlan:
    """Deterministic whole-item evidence packing plan that preserves intact quotes."""

    retained_items: list[EvidenceBudgetItem]
    omitted_evidence_ids: list[str]
    estimated_tokens_used: int
    max_evidence_tokens: int
    truncated_any_item: bool = False
    serialized_blocks: list[str] = field(default_factory=list)
    omitted_mandatory_evidence_ids: list[str] = field(default_factory=list)
    estimation_mode: str = "heuristic_estimate_not_upper_bound"
    exact_tokenization_required: bool = True
    metadata_included_in_prompt: bool = False


def plan_evidence_token_budget(
    evidence_items: Sequence[EvidenceBudgetItem],
    *,
    max_evidence_tokens: int,
    chars_per_token: float = 3.2,
    per_item_overhead_tokens: int = 12,
    include_metadata: bool = False,
    include_metadata_keys: Sequence[str] | None = None,
    mandatory_evidence_ids: Sequence[str] | None = None,
) -> EvidenceBudgetPlan:
    """
    Deterministically select whole evidence items within ``max_evidence_tokens``.

    Serializes the exact model-visible evidence string (accounting for every
    transmitted field), rejects blank/duplicate IDs, preserves intact verbatim
    quotes/provenance without mutation, and reports omitted & mandatory-omitted
    IDs using conservative heuristic estimation (never claimed as a hard bound).
    """
    if isinstance(max_evidence_tokens, bool) or max_evidence_tokens < 0:
        raise ValueError(f"max_evidence_tokens must be >= 0, got {max_evidence_tokens}.")
    if isinstance(chars_per_token, bool) or not math.isfinite(chars_per_token) or chars_per_token <= 0:
        raise ValueError(f"chars_per_token must be positive and finite, got {chars_per_token}.")
    if isinstance(per_item_overhead_tokens, bool) or per_item_overhead_tokens < 0:
        raise ValueError(
            f"per_item_overhead_tokens must be >= 0, got {per_item_overhead_tokens}."
        )

    mandatory_set = {eid.strip() for eid in (mandatory_evidence_ids or ()) if eid and eid.strip()}
    seen_ids: set[str] = set()
    retained: list[EvidenceBudgetItem] = []
    serialized_blocks: list[str] = []
    omitted: list[str] = []
    omitted_mandatory: list[str] = []
    used_tokens = 0

    for item in evidence_items:
        block = serialize_evidence_item_for_prompt(
            item,
            include_metadata=include_metadata,
            include_metadata_keys=include_metadata_keys,
        )
        eid = item.evidence_id.strip()
        if eid in seen_ids:
            raise ValueError(f"Duplicate evidence_id detected in budget plan: {eid!r}.")
        seen_ids.add(eid)

        item_tokens = (
            _estimate_tokens_heuristic(block, chars_per_token=chars_per_token)
            + per_item_overhead_tokens
        )
        if used_tokens + item_tokens <= max_evidence_tokens:
            retained.append(item)
            serialized_blocks.append(block)
            used_tokens += item_tokens
        else:
            omitted.append(eid)
            if item.mandatory or eid in mandatory_set:
                omitted_mandatory.append(eid)

    return EvidenceBudgetPlan(
        retained_items=retained,
        omitted_evidence_ids=omitted,
        estimated_tokens_used=used_tokens,
        max_evidence_tokens=max_evidence_tokens,
        truncated_any_item=False,
        serialized_blocks=serialized_blocks,
        omitted_mandatory_evidence_ids=omitted_mandatory,
        estimation_mode="heuristic_estimate_not_upper_bound",
        exact_tokenization_required=True,
        metadata_included_in_prompt=bool(include_metadata or include_metadata_keys is not None),
    )


@dataclass(frozen=True, slots=True)
class StructuredGenerationResult(Generic[T]):
    """Typed structured-output response for both extraction and future specialist agents."""

    parsed: T
    completion: LLMCompletionResult
    verification: VerificationStages
    token_budget: dict[str, Any]
    attempts: int
    attempt_log: list[dict[str, Any]]
    structured_mechanism_used: str
    provider_metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ConcurrencySnapshot:
    """Point-in-time request concurrency telemetry for shared inference clients."""

    max_concurrent_requests: int
    active_requests: int
    peak_concurrent_requests: int
    total_requests: int
    total_failures: int


def _classify_http_status(status_code: int) -> tuple[LLMFailureCategory | None, bool]:
    """Map HTTP status codes to an explicit sub-category and retryability boolean."""
    if status_code in (401, 403):
        return LLMFailureCategory.AUTHENTICATION_ERROR, False
    if status_code in (400, 422):
        return LLMFailureCategory.INVALID_REQUEST_ERROR, False
    if status_code == 429:
        return LLMFailureCategory.RATE_LIMIT_ERROR, True
    if status_code in (500, 502, 503, 504):
        return LLMFailureCategory.TRANSIENT_SERVER_ERROR, True
    return None, False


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

    def generate_structured(
        self,
        messages: Sequence[dict[str, str]],
        schema: Type[T],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        min_output_tokens: int | None = None,
        schema_name: str | None = None,
        chat_template_kwargs: dict[str, Any] | None = None,
        request_metadata: dict[str, Any] | None = None,
        max_retries_override: int | None = None,
        retry_messages_builder: Callable[[int, str], Sequence[dict[str, str]]] | None = None,
        strict_validation: bool = True,
    ) -> StructuredGenerationResult[T]:
        """
        Execute schema-validated structured reasoning for any Pydantic schema.

        Intended for both knowledge extraction and future specialist agents.
        """
        raise NotImplementedError(
            f"{type(self).__name__} does not implement generate_structured()."
        )


def _default_urllib_transport(
    method: str,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any] | None,
    timeout_seconds: float,
) -> tuple[int, str]:
    """Standard-library HTTP JSON transport (zero external dependencies)."""
    safe_url = _sanitize_url(url)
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
            f"Request to {safe_url} timed out after {timeout_seconds}s.",
            category=LLMFailureCategory.TIMEOUT_ERROR,
            retryable=True,
            details={
                "url": safe_url,
                "timeout_seconds": timeout_seconds,
                "cause_type": type(exc).__name__,
            },
        ) from None
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            raise LLMProviderError(
                f"Request to {safe_url} timed out after {timeout_seconds}s.",
                category=LLMFailureCategory.TIMEOUT_ERROR,
                retryable=True,
                details={
                    "url": safe_url,
                    "timeout_seconds": timeout_seconds,
                    "cause_type": type(exc.reason).__name__,
                },
            ) from None
        raise LLMProviderError(
            f"Transport error contacting {safe_url}: {_sanitize_diagnostic_text(str(exc.reason))}",
            category=LLMFailureCategory.TRANSPORT_ERROR,
            sub_category=LLMFailureCategory.ENDPOINT_UNAVAILABLE,
            retryable=True,
            details={"url": safe_url, "cause_type": type(exc).__name__},
        ) from None
    except Exception as exc:
        raise LLMProviderError(
            (
                f"Unexpected transport error contacting {safe_url}: "
                f"{type(exc).__name__}: {_sanitize_diagnostic_text(str(exc))}"
            ),
            category=LLMFailureCategory.TRANSPORT_ERROR,
            sub_category=LLMFailureCategory.ENDPOINT_UNAVAILABLE,
            retryable=True,
            details={"url": safe_url, "cause_type": type(exc).__name__},
        ) from None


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
        model_revision: str | None = None,
        max_concurrent_requests: int = 1,
        configured_max_model_len: int | None = None,
        use_connection_pool: bool = True,
        retry_backoff_seconds: float = 0.0,
        require_bounded_context: bool = False,
        concurrency_acquire_timeout_seconds: float | None = None,
        transport: HTTPTransport | None = None,
        extraction_messages_builder: Callable[..., list[dict[str, str]]] | None = None,
    ) -> None:
        raw_input_url = base_url or ""
        safe_err_url = _sanitize_url(raw_input_url)
        if any(ord(ch) < 32 for ch in raw_input_url):
            raise ValueError(
                f"base_url must not contain control characters, got {safe_err_url!r}."
            )
        raw_url = raw_input_url.strip()
        if not raw_url or any(ch.isspace() for ch in raw_url):
            raise ValueError(
                f"base_url must not be empty or contain whitespace, got {safe_err_url!r}."
            )
        try:
            parsed_url = urlsplit(raw_url)
            parsed_port = parsed_url.port
        except ValueError as exc:
            raise ValueError(
                f"base_url must be a valid http:// or https:// URL, got {safe_err_url!r}."
            ) from None
        if (
            parsed_url.scheme.lower() not in ("http", "https")
            or not parsed_url.hostname
            or parsed_url.query
            or parsed_url.fragment
            or (parsed_port is not None and not (1 <= parsed_port <= 65535))
        ):
            raise ValueError(
                f"base_url must be a valid http:// or https:// URL with a hostname and valid port (1..65535), got {safe_err_url!r}."
            )
        norm_path = parsed_url.path.rstrip("/")
        cleaned_url = urlunsplit(
            (parsed_url.scheme.lower(), parsed_url.netloc, norm_path, "", "")
        )

        cleaned_model = (model_name or "").strip()
        if not cleaned_model:
            raise ValueError("model_name must be a non-empty string.")
        if (
            isinstance(timeout_seconds, bool)
            or not math.isfinite(float(timeout_seconds))
            or timeout_seconds <= 0
        ):
            raise ValueError(
                f"timeout_seconds must be positive and finite, got {timeout_seconds}."
            )
        if isinstance(max_retries, bool) or max_retries < 0:
            raise ValueError(
                f"max_retries must be non-negative, got {max_retries}."
            )
        if isinstance(default_temperature, bool) or not math.isfinite(float(default_temperature)):
            raise ValueError(
                f"default_temperature must be finite, got {default_temperature}."
            )
        if isinstance(safety_margin_tokens, bool) or safety_margin_tokens < 0:
            raise ValueError(
                f"safety_margin_tokens must be non-negative, got {safety_margin_tokens}."
            )
        if isinstance(min_output_tokens, bool) or min_output_tokens <= 0:
            raise ValueError(
                f"min_output_tokens must be positive, got {min_output_tokens}."
            )
        if default_max_tokens is not None and (
            isinstance(default_max_tokens, bool) or default_max_tokens <= 0
        ):
            raise ValueError(
                f"default_max_tokens must be positive when set, got {default_max_tokens}."
            )
        if isinstance(max_concurrent_requests, bool) or int(max_concurrent_requests) < 1:
            raise ValueError(
                f"max_concurrent_requests must be >= 1, got {max_concurrent_requests}."
            )
        if configured_max_model_len is not None and (
            isinstance(configured_max_model_len, bool) or int(configured_max_model_len) <= 0
        ):
            raise ValueError(
                f"configured_max_model_len must be positive when set, got {configured_max_model_len}."
            )
        if (
            isinstance(retry_backoff_seconds, bool)
            or not math.isfinite(float(retry_backoff_seconds))
            or float(retry_backoff_seconds) < 0.0
        ):
            raise ValueError(
                f"retry_backoff_seconds must be non-negative and finite, got {retry_backoff_seconds}."
            )
        if concurrency_acquire_timeout_seconds is not None and (
            isinstance(concurrency_acquire_timeout_seconds, bool)
            or not math.isfinite(float(concurrency_acquire_timeout_seconds))
            or float(concurrency_acquire_timeout_seconds) <= 0.0
        ):
            raise ValueError(
                "concurrency_acquire_timeout_seconds must be positive and finite when set, "
                f"got {concurrency_acquire_timeout_seconds}."
            )
        mode = structured_output_mode.strip().lower()
        if mode not in self.VALID_STRUCTURED_MODES:
            raise ValueError(
                f"Unsupported structured_output_mode {structured_output_mode!r}; "
                f"expected one of {sorted(self.VALID_STRUCTURED_MODES)}."
            )

        self.base_url = cleaned_url
        self.model_name = cleaned_model
        self.model_revision = (
            model_revision.strip() if isinstance(model_revision, str) and model_revision.strip() else None
        )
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
        self.max_concurrent_requests = int(max_concurrent_requests)
        self.configured_max_model_len = (
            int(configured_max_model_len) if configured_max_model_len is not None else None
        )
        self.use_connection_pool = bool(use_connection_pool)
        self.retry_backoff_seconds = float(retry_backoff_seconds)
        self.require_bounded_context = bool(require_bounded_context)
        self.concurrency_acquire_timeout_seconds = (
            float(concurrency_acquire_timeout_seconds)
            if concurrency_acquire_timeout_seconds is not None
            else None
        )

        self._custom_transport: HTTPTransport | None = transport
        self._httpx_client: Any = None
        self._closed = False
        self._client_lock = threading.Lock()
        self._meta_lock = threading.Lock()
        self._stats_lock = threading.Lock()
        self._in_flight_cond = threading.Condition(self._stats_lock)
        self._request_semaphore = threading.BoundedSemaphore(self.max_concurrent_requests)
        self._active_requests = 0
        self._peak_concurrent_requests = 0
        self._total_requests = 0
        self._total_failures = 0

        self._extraction_messages_builder = extraction_messages_builder
        self._cached_model_metadata: ModelMetadata | None = None
        self.last_extraction_metadata: dict[str, Any] | None = None

    def _get_httpx_client(self) -> Any | None:
        """Lazily create a pooled httpx.Client when no custom transport is supplied."""
        if self._custom_transport is not None or not self.use_connection_pool:
            return None
        with self._client_lock:
            if self._httpx_client is None:
                try:
                    import httpx
                except ImportError:
                    return None
                self._httpx_client = httpx.Client(
                    limits=httpx.Limits(
                        max_connections=max(4, self.max_concurrent_requests * 2),
                        max_keepalive_connections=max(2, self.max_concurrent_requests),
                    )
                )
            return self._httpx_client

    def _pooled_httpx_transport(
        self,
        method: str,
        url: str,
        headers: dict[str, str],
        payload: dict[str, Any] | None,
        timeout_seconds: float,
    ) -> tuple[int, str]:
        client = self._get_httpx_client()
        if client is None:
            return _default_urllib_transport(method, url, headers, payload, timeout_seconds)
        import httpx

        safe_url = _sanitize_url(url)
        secrets = [self._api_key] if self._api_key else []
        try:
            resp = client.request(
                method=method.upper(),
                url=url,
                headers=headers,
                json=payload,
                timeout=timeout_seconds,
            )
            return int(resp.status_code), resp.text
        except httpx.TimeoutException as exc:
            raise LLMProviderError(
                f"Request to {safe_url} timed out after {timeout_seconds}s.",
                category=LLMFailureCategory.TIMEOUT_ERROR,
                retryable=True,
                details={
                    "url": safe_url,
                    "timeout_seconds": timeout_seconds,
                    "cause_type": type(exc).__name__,
                },
                secrets=secrets,
            ) from None
        except httpx.HTTPError as exc:
            raise LLMProviderError(
                f"Transport error contacting {safe_url}: "
                f"{_sanitize_diagnostic_text(str(exc), secrets=secrets)}",
                category=LLMFailureCategory.TRANSPORT_ERROR,
                sub_category=LLMFailureCategory.ENDPOINT_UNAVAILABLE,
                retryable=True,
                details={"url": safe_url, "cause_type": type(exc).__name__},
                secrets=secrets,
            ) from None

    def close(self, *, wait_for_active_seconds: float = 5.0) -> None:
        """
        Mark provider closed, drain active in-flight requests up to timeout, and
        close the pooled HTTP client cleanly (idempotent).
        """
        with self._stats_lock:
            self._closed = True
            deadline = time.monotonic() + max(0.0, float(wait_for_active_seconds))
            while self._active_requests > 0:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                self._in_flight_cond.wait(timeout=remaining)

        with self._client_lock:
            if self._httpx_client is not None:
                try:
                    self._httpx_client.close()
                finally:
                    self._httpx_client = None

    def __enter__(self) -> "OpenAICompatibleLLMProvider":
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def get_concurrency_snapshot(self) -> ConcurrencySnapshot:
        """Return current and peak concurrency telemetry for this provider instance."""
        with self._stats_lock:
            return ConcurrencySnapshot(
                max_concurrent_requests=self.max_concurrent_requests,
                active_requests=self._active_requests,
                peak_concurrent_requests=self._peak_concurrent_requests,
                total_requests=self._total_requests,
                total_failures=self._total_failures,
            )

    def cache_fingerprint_dict(self) -> dict[str, Any]:
        """Return secret-free behavioral fingerprint dictionary for extraction cache invalidation."""
        return {
            "provider": type(self).__name__,
            "model_name": self.model_name,
            "model_revision": self.model_revision or "unspecified",
            "structured_output_mode": self.structured_output_mode,
            "default_temperature": self.default_temperature,
            "chat_template_kwargs": (
                dict(self.chat_template_kwargs) if self.chat_template_kwargs is not None else None
            ),
        }

    def _secrets_to_redact(self) -> list[str]:
        return [self._api_key] if self._api_key else []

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

    def _sleep_backoff(self, attempt: int) -> None:
        if self.retry_backoff_seconds > 0.0:
            delay = min(4.0, self.retry_backoff_seconds * (2 ** max(0, attempt - 1)))
            time.sleep(delay)

    def _request_json(
        self,
        method: str,
        url: str,
        payload: dict[str, Any] | None = None,
        *,
        timeout_seconds: float | None = None,
    ) -> tuple[int, dict[str, Any], float]:
        safe_url = _sanitize_url(url)
        secrets = self._secrets_to_redact()
        effective_timeout = timeout_seconds if timeout_seconds is not None else self.timeout_seconds
        transport_fn = (
            self._custom_transport
            if self._custom_transport is not None
            else (self._pooled_httpx_transport if self.use_connection_pool else _default_urllib_transport)
        )

        with self._stats_lock:
            if self._closed:
                raise LLMProviderError(
                    "LLM provider client is closed and cannot execute new requests.",
                    category=LLMFailureCategory.CONFIGURATION_ERROR,
                    details={"url": safe_url, "failure_phase": "provider_closed"},
                    secrets=secrets,
                )

        acquired = (
            self._request_semaphore.acquire(timeout=self.concurrency_acquire_timeout_seconds)
            if self.concurrency_acquire_timeout_seconds is not None
            else self._request_semaphore.acquire()
        )
        if not acquired:
            with self._stats_lock:
                self._total_failures += 1
            raise LLMProviderError(
                (
                    f"Timed out waiting {self.concurrency_acquire_timeout_seconds}s for an inference slot "
                    f"(max_concurrent_requests={self.max_concurrent_requests})."
                ),
                category=LLMFailureCategory.TIMEOUT_ERROR,
                sub_category=LLMFailureCategory.ENDPOINT_UNAVAILABLE,
                retryable=True,
                details={
                    "url": safe_url,
                    "failure_phase": "concurrency_wait",
                    "max_concurrent_requests": self.max_concurrent_requests,
                    "concurrency_acquire_timeout_seconds": self.concurrency_acquire_timeout_seconds,
                },
                secrets=secrets,
            )

        counted_active = False
        failed = False
        try:
            with self._stats_lock:
                if self._closed:
                    raise LLMProviderError(
                        "LLM provider client was closed before request dispatch.",
                        category=LLMFailureCategory.CONFIGURATION_ERROR,
                        details={"url": safe_url, "failure_phase": "provider_closed"},
                        secrets=secrets,
                    )
                self._active_requests += 1
                counted_active = True
                self._total_requests += 1
                if self._active_requests > self._peak_concurrent_requests:
                    self._peak_concurrent_requests = self._active_requests

            t0 = time.monotonic()
            try:
                status, raw_text = transport_fn(
                    method,
                    url,
                    self._build_headers(),
                    payload,
                    effective_timeout,
                )
                latency = round(time.monotonic() - t0, 3)
            except LLMProviderError as exc:
                failed = True
                raise LLMProviderError(
                    str(exc),
                    category=exc.category,
                    sub_category=exc.sub_category,
                    status_code=exc.status_code,
                    retryable=exc.retryable,
                    details=exc.details,
                    secrets=secrets,
                ) from None
            except Exception as exc:
                failed = True
                raise LLMProviderError(
                    f"Transport error contacting {safe_url}: {type(exc).__name__}: {exc}",
                    category=LLMFailureCategory.TRANSPORT_ERROR,
                    sub_category=LLMFailureCategory.ENDPOINT_UNAVAILABLE,
                    retryable=True,
                    details={"url": safe_url, "cause_type": type(exc).__name__},
                    secrets=secrets,
                ) from None
        finally:
            try:
                if counted_active:
                    with self._stats_lock:
                        self._active_requests -= 1
                        if failed:
                            self._total_failures += 1
                        self._in_flight_cond.notify_all()
            finally:
                self._request_semaphore.release()

        if status < 200 or status >= 300:
            sub_cat, is_retryable = _classify_http_status(status)
            with self._stats_lock:
                self._total_failures += 1
            safe_preview_500 = _sanitize_diagnostic_text(raw_text[:500], secrets=secrets)
            safe_preview_1000 = _sanitize_diagnostic_text(raw_text[:1000], secrets=secrets)
            raise LLMProviderError(
                f"HTTP {status} from {safe_url}: {safe_preview_500}",
                category=LLMFailureCategory.HTTP_ERROR,
                sub_category=sub_cat,
                status_code=status,
                retryable=is_retryable,
                details={
                    "status_code": status,
                    "url": safe_url,
                    "response_preview": safe_preview_1000,
                    "retryable": is_retryable,
                },
                secrets=secrets,
            )

        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            with self._stats_lock:
                self._total_failures += 1
            safe_preview = _sanitize_diagnostic_text(raw_text[:400], secrets=secrets)
            raise LLMProviderError(
                f"Server returned non-JSON HTTP {status} body from {safe_url}: {exc}",
                category=LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE,
                status_code=status,
                details={"status_code": status, "url": safe_url, "raw_preview": safe_preview},
                secrets=secrets,
            ) from None

        if not isinstance(parsed, dict):
            with self._stats_lock:
                self._total_failures += 1
            raise LLMProviderError(
                f"Expected JSON object from {safe_url}, received {type(parsed).__name__}.",
                category=LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE,
                status_code=status,
                details={"status_code": status, "url": safe_url},
                secrets=secrets,
            )
        return status, parsed, latency

    def _request_json_preflight(
        self,
        method: str,
        url: str,
        payload: dict[str, Any] | None = None,
        *,
        timeout_seconds: float | None = None,
        failure_phase: str,
    ) -> tuple[int, dict[str, Any], float]:
        """Execute a pre-flight probe (/models, /tokenize) with at most 1 bounded transient retry."""
        preflight_retries = min(1, self.max_retries)
        secrets = self._secrets_to_redact()
        for attempt in range(1, preflight_retries + 2):
            try:
                return self._request_json(
                    method,
                    url,
                    payload,
                    timeout_seconds=timeout_seconds,
                )
            except LLMProviderError as exc:
                sc = exc.details.get("status_code")
                if exc.category == LLMFailureCategory.HTTP_ERROR.value and sc in (400, 401, 403, 404, 405, 422, 501):
                    details = dict(exc.details)
                    details.setdefault("failure_phase", failure_phase)
                    raise LLMProviderError(
                        str(exc),
                        category=exc.category,
                        sub_category=exc.sub_category,
                        status_code=exc.status_code,
                        retryable=exc.retryable,
                        details=details,
                        secrets=secrets,
                    ) from None
                if attempt <= preflight_retries and self._is_retryable_failure(exc):
                    logger.warning(
                        "Transient pre-flight (%s) failure on attempt %d/%d (%s); retrying once.",
                        failure_phase,
                        attempt,
                        preflight_retries + 1,
                        exc.sub_category or exc.category,
                    )
                    self._sleep_backoff(attempt)
                    continue
                wrapped = self._wrap_exhausted_failure(
                    exc,
                    attempts_made=attempt,
                    max_retries=preflight_retries,
                    extra_details={"failure_phase": failure_phase},
                )
                raise wrapped from None
        raise LLMProviderError(
            "Pre-flight request failed unexpectedly.",
            category=LLMFailureCategory.PROVIDER_ERROR,
            details={"failure_phase": failure_phase},
            secrets=secrets,
        )

    def discover_model_metadata(self, *, force_refresh: bool = False) -> ModelMetadata:
        """
        Discover served model metadata (such as ``max_model_len``) via ``GET /models``.

        Gracefully returns partial metadata if the endpoint is unsupported (404/405),
        but raises ``MODEL_NOT_FOUND`` if ``/models`` returns a model list that excludes
        the configured ``model_name``.
        """
        with self._meta_lock:
            if self._cached_model_metadata is not None and not force_refresh:
                return self._cached_model_metadata

        models_url = f"{self.base_url}/models"
        try:
            _, payload, _ = self._request_json_preflight(
                "GET",
                models_url,
                timeout_seconds=min(self.timeout_seconds, 30.0),
                failure_phase="preflight_discovery",
            )
        except LLMProviderError as exc:
            if (
                exc.category == LLMFailureCategory.HTTP_ERROR.value
                and exc.details.get("status_code") in (404, 405, 501)
            ):
                logger.debug(
                    "Endpoint %s not supported; continuing without model metadata.",
                    _sanitize_url(models_url),
                )
                meta = ModelMetadata(
                    model_id=self.model_name,
                    max_model_len=self.configured_max_model_len,
                )
                with self._meta_lock:
                    self._cached_model_metadata = meta
                return meta
            raise

        models_list = payload.get("data")
        if not isinstance(models_list, list):
            meta = ModelMetadata(
                model_id=self.model_name,
                max_model_len=self.configured_max_model_len,
                raw=payload,
            )
            with self._meta_lock:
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
                max_len = (
                    int(raw_len)
                    if isinstance(raw_len, int) and raw_len > 0
                    else self.configured_max_model_len
                )
                meta = ModelMetadata(model_id=self.model_name, max_model_len=max_len, raw=entry)
                with self._meta_lock:
                    self._cached_model_metadata = meta
                return meta

        if available_ids:
            raise LLMProviderError(
                f"Configured model {self.model_name!r} is not listed by {_sanitize_url(models_url)}. "
                f"Available models: {available_ids}",
                category=LLMFailureCategory.MODEL_NOT_FOUND,
                details={"configured_model": self.model_name, "available_models": available_ids},
            )

        meta = ModelMetadata(
            model_id=self.model_name,
            max_model_len=self.configured_max_model_len,
            raw=payload,
        )
        with self._meta_lock:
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
            _, resp, _ = self._request_json_preflight(
                "POST",
                tok_url,
                req_body,
                timeout_seconds=min(self.timeout_seconds, 30.0),
                failure_phase="preflight_tokenization",
            )
        except LLMProviderError as exc:
            sc = exc.details.get("status_code")
            if exc.category == LLMFailureCategory.HTTP_ERROR.value and sc in (400, 422):
                # Retry once without optional vLLM template flags
                try:
                    _, resp, _ = self._request_json_preflight(
                        "POST",
                        tok_url,
                        {"model": self.model_name, "messages": list(messages)},
                        timeout_seconds=min(self.timeout_seconds, 30.0),
                        failure_phase="preflight_tokenization",
                    )
                except LLMProviderError:
                    return None, None
            elif exc.category == LLMFailureCategory.HTTP_ERROR.value and sc in (404, 405, 501):
                logger.debug(
                    "Server does not expose %s; skipping server-side tokenization.",
                    _sanitize_url(tok_url),
                )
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
        min_output_tokens: int | None = None,
        json_schema: dict[str, Any] | None = None,
        chat_template_kwargs: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Compute a safe ``max_tokens`` budget obeying:
        ``required_minimum_output <= allocated_max_tokens <= available_completion_capacity``.

        Application-side ``configured_max_model_len`` caps cannot be overridden upward by a
        larger server-reported limit; if exact tokenization is unavailable, estimation uncertainty
        is flagged explicitly; and if ``require_bounded_context=True``, unbounded requests fail.
        """
        if requested_max_tokens is not None and (
            isinstance(requested_max_tokens, bool) or int(requested_max_tokens) <= 0
        ):
            raise LLMProviderError(
                f"requested_max_tokens must be a positive integer, got {requested_max_tokens!r}.",
                category=LLMFailureCategory.CONFIGURATION_ERROR,
                details={"failure_phase": "preflight_budget"},
            )
        if min_output_tokens is not None and (
            isinstance(min_output_tokens, bool) or int(min_output_tokens) <= 0
        ):
            raise LLMProviderError(
                f"min_output_tokens must be a positive integer, got {min_output_tokens!r}.",
                category=LLMFailureCategory.CONFIGURATION_ERROR,
                details={"failure_phase": "preflight_budget"},
            )

        required_min_output = (
            int(min_output_tokens) if min_output_tokens is not None else self.min_output_tokens
        )
        requested_cap = (
            int(requested_max_tokens) if requested_max_tokens is not None else self.default_max_tokens
        )
        if requested_cap is not None and requested_cap < required_min_output:
            raise LLMProviderError(
                (
                    f"Requested max_tokens ({requested_cap}) is smaller than required_minimum_output "
                    f"({required_min_output}); refusing to silently raise caller cap."
                ),
                category=LLMFailureCategory.CONFIGURATION_ERROR,
                details={
                    "failure_phase": "preflight_budget",
                    "requested_max_tokens": requested_cap,
                    "min_output_tokens": required_min_output,
                },
            )

        meta = self.discover_model_metadata()
        prompt_tokens, tok_max_len = self.count_prompt_tokens(
            messages,
            chat_template_kwargs=chat_template_kwargs,
        )
        context_candidates = [
            x
            for x in (tok_max_len, meta.max_model_len, self.configured_max_model_len)
            if isinstance(x, int) and x > 0
        ]
        effective_max_len = min(context_candidates) if context_candidates else None

        system_text = "\n".join(
            str(m.get("content", "")) for m in messages if m.get("role") == "system"
        )
        user_text = "\n".join(
            str(m.get("content", "")) for m in messages if m.get("role") != "system"
        )
        system_tokens_est = _estimate_tokens_heuristic(system_text) if system_text else 0
        user_tokens_est = _estimate_tokens_heuristic(user_text) if user_text else 0
        template_overhead_tokens = 8 * max(1, len(messages))
        schema_overhead_tokens = (
            math.ceil(len(json.dumps(json_schema, sort_keys=True)) / 6.0)
            if json_schema is not None
            else 0
        )
        estimated_prompt_tokens = (
            system_tokens_est + user_tokens_est + template_overhead_tokens + schema_overhead_tokens
        )
        effective_kwargs = (
            chat_template_kwargs if chat_template_kwargs is not None else self.chat_template_kwargs
        )
        reasoning_enabled = bool(effective_kwargs.get("enable_thinking")) if isinstance(effective_kwargs, dict) else False

        available_tokens: int | None = None
        allocated_max_tokens = requested_cap
        is_safely_bounded = False
        estimation_uncertainty = "none"

        if effective_max_len is not None and prompt_tokens is not None:
            measurement_mode = "exact_server_tokenize"
            is_safely_bounded = True
            estimation_uncertainty = "exact_server_tokenizer"
            available_tokens = effective_max_len - prompt_tokens - self.safety_margin_tokens
            if available_tokens < required_min_output:
                raise LLMProviderError(
                    (
                        f"Served context window ({effective_max_len} tokens) leaves only "
                        f"{available_tokens} output tokens after {prompt_tokens} prompt tokens "
                        f"and {self.safety_margin_tokens} safety margin "
                        f"(minimum required: {required_min_output})."
                    ),
                    category=LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT,
                    details={
                        "failure_phase": "preflight_budget",
                        "max_model_len": effective_max_len,
                        "prompt_tokens": prompt_tokens,
                        "estimated_prompt_tokens": estimated_prompt_tokens,
                        "measurement_mode": measurement_mode,
                        "safety_margin_tokens": self.safety_margin_tokens,
                        "available_completion_tokens": available_tokens,
                        "min_output_tokens": required_min_output,
                    },
                )
            allocated_max_tokens = (
                available_tokens if requested_cap is None else min(requested_cap, available_tokens)
            )
        elif effective_max_len is not None:
            measurement_mode = "conservative_estimate"
            is_safely_bounded = False
            estimation_uncertainty = "heuristic_estimate_exact_tokenize_unavailable"
            available_est = effective_max_len - estimated_prompt_tokens - self.safety_margin_tokens
            if available_est < required_min_output:
                raise LLMProviderError(
                    (
                        f"Estimated prompt ({estimated_prompt_tokens} tokens) exceeds safe capacity of "
                        f"context window ({effective_max_len} tokens) after {self.safety_margin_tokens} "
                        f"safety margin (estimated remaining: {available_est}, "
                        f"minimum required: {required_min_output})."
                    ),
                    category=LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT,
                    details={
                        "failure_phase": "preflight_budget",
                        "max_model_len": effective_max_len,
                        "prompt_tokens": None,
                        "estimated_prompt_tokens": estimated_prompt_tokens,
                        "measurement_mode": measurement_mode,
                        "safety_margin_tokens": self.safety_margin_tokens,
                        "available_completion_tokens": available_est,
                        "min_output_tokens": required_min_output,
                    },
                )
            available_tokens = available_est
            allocated_max_tokens = (
                available_est if requested_cap is None else min(requested_cap, available_est)
            )
        else:
            measurement_mode = "unbounded_no_context_limit"
            is_safely_bounded = False
            estimation_uncertainty = "unbounded_unknown_context_limit"
            if self.require_bounded_context:
                raise LLMProviderError(
                    (
                        "Bounded context window is required (require_bounded_context=True), "
                        "but neither /models, /tokenize, nor configured_max_model_len provided a limit."
                    ),
                    category=LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT,
                    sub_category=LLMFailureCategory.CONFIGURATION_ERROR,
                    details={
                        "failure_phase": "preflight_budget",
                        "measurement_mode": measurement_mode,
                        "estimated_prompt_tokens": estimated_prompt_tokens,
                        "min_output_tokens": required_min_output,
                    },
                )

        report = TokenBudgetReport(
            served_max_model_len=effective_max_len,
            tokenized_prompt_tokens=prompt_tokens,
            estimated_prompt_tokens=estimated_prompt_tokens,
            measurement_mode=measurement_mode,
            safety_margin_tokens=self.safety_margin_tokens,
            reserved_output_tokens=required_min_output,
            available_completion_tokens=available_tokens,
            allocated_max_tokens=allocated_max_tokens,
            system_tokens_est=system_tokens_est,
            user_tokens_est=user_tokens_est,
            template_overhead_tokens=template_overhead_tokens,
            schema_overhead_tokens=schema_overhead_tokens,
            discovered_max_model_len=meta.max_model_len,
            tokenized_max_model_len=tok_max_len,
            configured_max_model_len=self.configured_max_model_len,
            is_safely_bounded=is_safely_bounded,
            estimation_uncertainty=estimation_uncertainty,
            reasoning_enabled=reasoning_enabled,
        )
        return report.to_dict()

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

    @staticmethod
    def _is_retryable_failure(exc: LLMProviderError) -> bool:
        if exc.retryable:
            return True
        if exc.category in (
            LLMFailureCategory.TIMEOUT_ERROR.value,
            LLMFailureCategory.TRANSPORT_ERROR.value,
        ):
            return True
        if (
            exc.category == LLMFailureCategory.HTTP_ERROR.value
            and exc.details.get("status_code") in _RETRYABLE_HTTP_STATUS_CODES
        ):
            return True
        return False

    @staticmethod
    def _wrap_exhausted_failure(
        exc: LLMProviderError,
        *,
        attempts_made: int,
        max_retries: int,
        extra_details: dict[str, Any] | None = None,
    ) -> LLMProviderError:
        details = dict(exc.details)
        if extra_details:
            details.update(extra_details)
        exhausted = attempts_made > max_retries and max_retries > 0 and (
            exc.retryable
            or exc.category
            in (
                LLMFailureCategory.TIMEOUT_ERROR.value,
                LLMFailureCategory.TRANSPORT_ERROR.value,
                LLMFailureCategory.INVALID_JSON.value,
                LLMFailureCategory.SCHEMA_VALIDATION_ERROR.value,
                LLMFailureCategory.EMPTY_RESPONSE.value,
                LLMFailureCategory.THINKING_LEAKAGE.value,
                LLMFailureCategory.TRUNCATED_OUTPUT.value,
            )
            or (
                exc.category == LLMFailureCategory.HTTP_ERROR.value
                and exc.details.get("status_code") in _RETRYABLE_HTTP_STATUS_CODES
            )
        )
        details["attempts_made"] = attempts_made
        details["max_retries"] = max_retries
        details["exhausted_retries"] = exhausted
        if exc.sub_category:
            details["last_sub_category"] = exc.sub_category
        terminal_sub_cat = (
            LLMFailureCategory.EXHAUSTED_RETRIES
            if exhausted
            else exc.sub_category
        )
        return LLMProviderError(
            str(exc),
            category=exc.category,
            sub_category=terminal_sub_cat,
            status_code=exc.status_code,
            retryable=exc.retryable,
            details=details,
        )

    def generate_completion(
        self,
        messages: Sequence[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        min_output_tokens: int | None = None,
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
        effective_min_output = min_output_tokens
        if (
            effective_min_output is None
            and max_tokens is not None
            and not isinstance(max_tokens, bool)
            and int(max_tokens) > 0
            and not self.require_bounded_context
        ):
            # Legacy free-form short completions (e.g. max_tokens=128) when bounded-context mode is off
            effective_min_output = min(self.min_output_tokens, int(max_tokens))

        budget = self.compute_output_token_budget(
            messages,
            requested_max_tokens=max_tokens,
            min_output_tokens=effective_min_output,
            json_schema=json_schema,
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
                if (
                    attempt <= self.max_retries
                    and exc.category == LLMFailureCategory.HTTP_ERROR.value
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
                if attempt <= self.max_retries and self._is_retryable_failure(exc):
                    logger.warning(
                        "Transient LLM failure on attempt %d/%d (%s); retrying.",
                        attempt,
                        self.max_retries + 1,
                        exc.sub_category or exc.category,
                    )
                    self._sleep_backoff(attempt)
                    continue
                raise self._wrap_exhausted_failure(
                    exc,
                    attempts_made=attempt,
                    max_retries=self.max_retries,
                ) from exc

        raise LLMProviderError(
            "Exhausted completion retries unexpectedly.",
            category=LLMFailureCategory.PROVIDER_ERROR,
            sub_category=LLMFailureCategory.EXHAUSTED_RETRIES,
        )

    def _validate_structured_content(
        self,
        completion: LLMCompletionResult,
        schema: Type[T],
        *,
        strict_validation: bool = False,
    ) -> tuple[T, VerificationStages]:
        """
        Strictly parse JSON (rejecting duplicate keys and NaN/Infinity) and validate
        Pydantic schema without silent field fabrication.

        NOTE: ``schema_valid=True`` confirms structural conformance only; it never establishes
        factual truth or calibrated confidence, and leaves ``domain_validated=False``.
        """
        try:
            parsed_dict = _parse_strict_json_object(completion.content)
        except (json.JSONDecodeError, ValueError) as exc:
            raise LLMProviderError(
                f"Failed to parse strict JSON from LLM output: {exc}",
                category=LLMFailureCategory.INVALID_JSON,
                retryable=True,
                details={
                    "raw_tail": completion.content[-300:],
                    "parse_failure_reason": str(exc),
                    "failure_phase": "structured_parse",
                    "verification_stages": VerificationStages(
                        transport_ok=True,
                        inference_ok=True,
                        json_parsed=False,
                        schema_valid=False,
                        domain_validated=False,
                    ).to_dict(),
                },
                secrets=self._secrets_to_redact(),
            ) from None

        try:
            validated = schema.model_validate(parsed_dict, strict=strict_validation)
        except ValidationError as exc:
            raise LLMProviderError(
                f"Structured output failed {schema.__name__} validation: {exc}",
                category=LLMFailureCategory.SCHEMA_VALIDATION_ERROR,
                retryable=True,
                details={
                    "errors": exc.errors(),
                    "strict_validation": strict_validation,
                    "failure_phase": "schema_validation",
                    "verification_stages": VerificationStages(
                        transport_ok=True,
                        inference_ok=True,
                        json_parsed=True,
                        schema_valid=False,
                        domain_validated=False,
                    ).to_dict(),
                },
                secrets=self._secrets_to_redact(),
            ) from None

        return validated, VerificationStages(
            transport_ok=True,
            inference_ok=True,
            json_parsed=True,
            schema_valid=True,
            domain_validated=False,
        )

    def generate_structured(
        self,
        messages: Sequence[dict[str, str]],
        schema: Type[T],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        min_output_tokens: int | None = None,
        schema_name: str | None = None,
        chat_template_kwargs: dict[str, Any] | None = None,
        request_metadata: dict[str, Any] | None = None,
        max_retries_override: int | None = None,
        retry_messages_builder: Callable[[int, str], Sequence[dict[str, str]]] | None = None,
        strict_validation: bool = True,
    ) -> StructuredGenerationResult[T]:
        """
        Execute schema-validated structured reasoning for any Pydantic schema.

        Separates transport, inference, JSON parsing, schema validation, and
        downstream domain validation, never repairs broken JSON or fabricates fields,
        and leaves zero residual state across independent requests.
        """
        if not messages:
            raise LLMProviderError(
                "messages must contain at least one message.",
                category=LLMFailureCategory.CONFIGURATION_ERROR,
            )

        json_schema = schema.model_json_schema()
        effective_schema_name = schema_name or schema.__name__
        effective_temp = (
            self.default_temperature if temperature is None else float(temperature)
        )
        effective_max_retries = (
            self.max_retries
            if max_retries_override is None
            else max(0, int(max_retries_override))
        )
        mechanism = (
            "structured_outputs"
            if self.structured_output_mode == "auto"
            else self.structured_output_mode
        )
        completions_url = f"{self.base_url}/chat/completions"
        attempt_log: list[dict[str, Any]] = []
        base_messages = [dict(m) for m in messages]
        active_messages = [dict(m) for m in base_messages]

        for attempt in range(1, effective_max_retries + 2):
            budget = self.compute_output_token_budget(
                active_messages,
                requested_max_tokens=max_tokens if max_tokens is not None else self.default_max_tokens,
                min_output_tokens=min_output_tokens,
                json_schema=json_schema,
                chat_template_kwargs=chat_template_kwargs,
            )
            payload = self._build_chat_payload(
                active_messages,
                temperature=effective_temp,
                max_tokens=budget["allocated_max_tokens"],
                json_schema=json_schema,
                schema_name=effective_schema_name,
                structured_mechanism=mechanism,
                chat_template_kwargs=chat_template_kwargs,
            )
            attempt_rec: dict[str, Any] = {
                "attempt": attempt,
                "mechanism": mechanism,
                "served_max_model_len": budget.get("served_max_model_len"),
                "tokenized_prompt_tokens": budget.get("tokenized_prompt_tokens"),
                "estimated_prompt_tokens": budget.get("estimated_prompt_tokens"),
                "measurement_mode": budget.get("measurement_mode"),
                "allocated_max_tokens": budget.get("allocated_max_tokens"),
            }
            try:
                _, resp_body, latency = self._request_json("POST", completions_url, payload)
                attempt_rec["latency_seconds"] = latency
                completion = self._parse_chat_response(
                    resp_body,
                    latency,
                    reject_truncation=True,
                )
                validated, stages = self._validate_structured_content(
                    completion, schema, strict_validation=strict_validation
                )
                attempt_rec["status"] = "PASSED"
                attempt_rec["verification_stages"] = stages.to_dict()
                attempt_log.append(attempt_rec)
                return StructuredGenerationResult(
                    parsed=validated,
                    completion=completion,
                    verification=stages,
                    token_budget=budget,
                    attempts=len(attempt_log),
                    attempt_log=attempt_log,
                    structured_mechanism_used=mechanism,
                    provider_metadata={
                        "provider": type(self).__name__,
                        "model_name": self.model_name,
                        "model_revision": self.model_revision,
                        "schema_class": schema.__name__,
                        "strict_validation": strict_validation,
                        "schema_valid_only_not_factual_truth": True,
                        "request_metadata": dict(request_metadata or {}),
                    },
                )
            except LLMProviderError as exc:
                attempt_rec["status"] = f"FAILED:{exc.category}"
                attempt_rec["sub_category"] = exc.sub_category
                attempt_rec["error"] = str(exc)
                attempt_log.append(attempt_rec)

                if attempt > effective_max_retries:
                    raise self._wrap_exhausted_failure(
                        exc,
                        attempts_made=attempt,
                        max_retries=effective_max_retries,
                        extra_details={
                            "failure_phase": exc.details.get("failure_phase", "completion"),
                            "token_budget": budget,
                            "attempt_log": attempt_log,
                        },
                    ) from None

                if (
                    exc.category == LLMFailureCategory.HTTP_ERROR.value
                    and exc.details.get("status_code") in (400, 422)
                    and self.structured_output_mode == "auto"
                    and mechanism == "structured_outputs"
                ):
                    logger.info(
                        "Server rejected 'structured_outputs' (HTTP %s); falling back once to 'response_format'.",
                        exc.details.get("status_code"),
                    )
                    mechanism = "response_format"
                    continue

                if self._is_retryable_failure(exc):
                    logger.warning(
                        "Transient failure on attempt %d/%d (%s); retrying.",
                        attempt,
                        effective_max_retries + 1,
                        exc.sub_category or exc.category,
                    )
                    self._sleep_backoff(attempt)
                    continue

                if exc.category in (
                    LLMFailureCategory.INVALID_JSON.value,
                    LLMFailureCategory.SCHEMA_VALIDATION_ERROR.value,
                    LLMFailureCategory.EMPTY_RESPONSE.value,
                    LLMFailureCategory.THINKING_LEAKAGE.value,
                    LLMFailureCategory.TRUNCATED_OUTPUT.value,
                ):
                    concise_fb = " ".join(str(exc).split())[:180]
                    if retry_messages_builder is not None:
                        active_messages = [dict(m) for m in retry_messages_builder(attempt + 1, concise_fb)]
                    else:
                        active_messages = [dict(m) for m in base_messages]
                        active_messages.append(
                            {
                                "role": "user",
                                "content": (
                                    f"Previous response failed ({exc.category}): {concise_fb}. "
                                    f"Return ONLY valid compact JSON matching schema {effective_schema_name}."
                                ),
                            }
                        )
                    continue

                raise self._wrap_exhausted_failure(
                    exc,
                    attempts_made=attempt,
                    max_retries=effective_max_retries,
                    extra_details={
                        "failure_phase": exc.details.get("failure_phase", "completion"),
                        "token_budget": budget,
                        "attempt_log": attempt_log,
                    },
                ) from None

        raise LLMProviderError(
            "Exhausted structured generation retries unexpectedly.",
            category=LLMFailureCategory.PROVIDER_ERROR,
            sub_category=LLMFailureCategory.EXHAUSTED_RETRIES,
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
                json_schema=json_schema,
            )
            req_signature = (
                mechanism,
                prompt_mode,
                budget.get("allocated_max_tokens"),
                json.dumps(messages, sort_keys=True),
            )
            prev_status = attempt_log[-1].get("status", "") if attempt_log else ""
            prev_was_transient = (
                prev_status
                in (
                    f"FAILED:{LLMFailureCategory.TIMEOUT_ERROR.value}",
                    f"FAILED:{LLMFailureCategory.TRANSPORT_ERROR.value}",
                )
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

                validated, _stages = self._validate_structured_content(
                    completion, schema, strict_validation=False
                )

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
                    raise self._wrap_exhausted_failure(
                        exc,
                        attempts_made=attempt,
                        max_retries=effective_max_retries,
                        extra_details={"token_budget": budget, "attempt_log": attempt_log},
                    ) from exc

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

                if self._is_retryable_failure(exc):
                    if exc.category == LLMFailureCategory.HTTP_ERROR.value:
                        attempt_rec["transient_http"] = True
                    logger.warning(
                        "Transient extraction failure (%s) on attempt %d; retrying.",
                        exc.sub_category or exc.category,
                        attempt,
                    )
                    self._sleep_backoff(attempt)
                    continue

                # Permanent errors (401, 403, 404, MODEL_NOT_FOUND, CONTEXT_WINDOW_INSUFFICIENT, etc.)
                raise self._wrap_exhausted_failure(
                    exc,
                    attempts_made=attempt,
                    max_retries=effective_max_retries,
                    extra_details={
                        "failure_phase": exc.details.get("failure_phase", "completion"),
                        "token_budget": budget,
                        "attempt_log": attempt_log,
                    },
                ) from None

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
            f"4. Allowed Entity Types: {', '.join(ENTITY_TYPES)}.\n"
            f"5. Allowed Relationship Types: {', '.join(RELATIONSHIP_TYPES)}.\n"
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
    fallback to paid external APIs and explicit isolation between live
    inference mode and deterministic fixture replay mode.
    """
    provider_name = settings.llm_provider.strip().lower()
    mode_name = getattr(settings, "extraction_mode", "live").strip().lower()

    if mode_name == "fixture_replay" or provider_name == "fixture_replay":
        if mode_name != "fixture_replay" or provider_name != "fixture_replay":
            raise ValueError(
                "Fixture replay requires BOTH extraction_mode='fixture_replay' "
                "and llm_provider='fixture_replay'."
            )
        seed_path = getattr(settings, "fixture_seed_path", None)
        if not seed_path or not seed_path.strip():
            raise ValueError(
                "FIXTURE_SEED_PATH must be configured when using fixture_replay."
            )
        from src.extraction.fixture_provider import FixtureReplayLLMProvider

        return FixtureReplayLLMProvider(seed_path.strip())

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
            structured_output_mode=getattr(settings, "llm_structured_output_mode", "auto"),
            chat_template_kwargs=chat_template_kwargs,
            model_revision=getattr(settings, "llm_model_revision", None),
            max_concurrent_requests=getattr(settings, "llm_max_concurrent_requests", 1),
            configured_max_model_len=getattr(settings, "llm_max_model_len", None),
            require_bounded_context=getattr(settings, "llm_require_bounded_context", False),
        )

    raise ValueError(f"Unsupported LLM provider: {settings.llm_provider}")
