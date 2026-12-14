"""
Deterministic Fixture Replay LLM Provider (Stage 7 Development Tool).

Maps pre-reviewed source chunks to structured extraction payloads without
contacting any remote or local LLM server. Outputs are strictly routed
through ExtractionPipeline, ontology compatibility checks, and the Knowledge
Quality Gate, and are explicitly labeled as fixture replays rather than live
LLM reasoning.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, Sequence, Type

from src.extraction.llm import (
    LLMCompletionResult,
    LLMFailureCategory,
    LLMProvider,
    LLMProviderError,
)
from src.extraction.schemas import DocumentExtractionSchema


@dataclass(frozen=True, slots=True)
class FixtureReplayEntry:
    """One validated fixture entry indexed by source text SHA-256."""

    example_id: str
    source_origin: str
    is_synthetic: bool
    review_status: str
    document_id: str
    chunk_id: str
    page_number: int | None
    source_path: str
    source_text: str
    text_sha256: str
    extraction_payload: dict[str, Any]

    def to_metadata_dict(self) -> dict[str, Any]:
        return {
            "provider_mode": "fixture_replay",
            "is_live_llm": False,
            "example_id": self.example_id,
            "source_origin": self.source_origin,
            "is_synthetic": self.is_synthetic,
            "review_status": self.review_status,
            "document_id": self.document_id,
            "chunk_id": self.chunk_id,
            "page_number": self.page_number,
            "source_path": self.source_path,
            "text_sha256": self.text_sha256,
        }


class FixtureReplayLLMProvider(LLMProvider):
    """
    Deterministic development/evaluation provider backed by reviewed JSON fixtures.

    Does NOT perform inference or fabricate records for unknown text.
    """

    is_deterministic_fixture_provider: bool = True

    def __init__(
        self,
        fixture_path: Path | str,
        *,
        allowed_review_statuses: Sequence[str] | None = None,
    ) -> None:
        resolved = Path(fixture_path)
        if not resolved.is_file():
            raise FileNotFoundError(
                f"Fixture seed file not found: {resolved}"
            )

        raw_payload = json.loads(resolved.read_text(encoding="utf-8"))
        records = raw_payload.get("records") or raw_payload.get("examples")
        if not isinstance(records, list) or not records:
            raise ValueError(
                f"Fixture file {resolved} must contain a non-empty 'records' or 'examples' list."
            )

        allowed_statuses = (
            {s.strip() for s in allowed_review_statuses}
            if allowed_review_statuses is not None
            else None
        )

        self._fixture_path = resolved
        self._by_sha256: dict[str, FixtureReplayEntry] = {}
        self._by_normalized_text: dict[str, FixtureReplayEntry] = {}
        self._last_replay_metadata: dict[str, Any] | None = None
        self.replay_history: list[dict[str, Any]] = []

        for item in records:
            source_text = item["source_text"]
            sha = hashlib.sha256(source_text.encode("utf-8")).hexdigest()
            declared_sha = item.get("text_sha256")
            if declared_sha and declared_sha != sha:
                raise ValueError(
                    f"SHA-256 mismatch in fixture {item.get('example_id')!r}: "
                    f"expected {declared_sha}, computed {sha}."
                )

            review_status = str(
                item.get("review_status", "unreviewed_candidate")
            ).strip()
            if allowed_statuses is not None and review_status not in allowed_statuses:
                raise ValueError(
                    f"Fixture {item.get('example_id')!r} has review_status={review_status!r}, "
                    f"not in allowed {sorted(allowed_statuses)}."
                )

            extraction_dict = (
                item.get("extraction")
                if "extraction" in item
                else {
                    "entities": item.get("expected_entities", []),
                    "relationships": item.get("expected_relationships", []),
                    "claims": item.get("expected_claims", []),
                }
            )
            # Validate schema structure upfront so malformed fixtures fail fast
            DocumentExtractionSchema.model_validate(extraction_dict)

            entry = FixtureReplayEntry(
                example_id=str(item["example_id"]),
                source_origin=str(item.get("source_origin", "unknown")),
                is_synthetic=bool(item.get("is_synthetic", False)),
                review_status=review_status,
                document_id=str(item.get("document_id", "")),
                chunk_id=str(item.get("chunk_id", "")),
                page_number=item.get("page_number"),
                source_path=str(item.get("source_path", "")),
                source_text=source_text,
                text_sha256=sha,
                extraction_payload=extraction_dict,
            )
            self._by_sha256[sha] = entry
            norm_key = self._normalize_ws(source_text)
            self._by_normalized_text[norm_key] = entry

    @staticmethod
    def _normalize_ws(text: str) -> str:
        return " ".join(text.split())

    @property
    def fixture_path(self) -> Path:
        return self._fixture_path

    @property
    def last_replay_metadata(self) -> dict[str, Any] | None:
        return self._last_replay_metadata

    @property
    def entries(self) -> tuple[FixtureReplayEntry, ...]:
        return tuple(self._by_sha256.values())

    def extract_structured_data(
        self,
        text: str,
        schema: Type[Any],
        *,
        messages_builder: Any | None = None,
        max_retries_override: int | None = None,
    ) -> Any:
        """
        Return the pre-reviewed fixture payload validated against ``schema``.

        Never invents extractions for unindexed text.
        """
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        entry = self._by_sha256.get(sha)
        if entry is None:
            entry = self._by_normalized_text.get(self._normalize_ws(text))

        if entry is None:
            raise LLMProviderError(
                f"No reviewed fixture entry found for chunk text (sha256={sha[:16]}). "
                "FixtureReplayLLMProvider refuses to fabricate extractions.",
                category=LLMFailureCategory.UNEXPECTED_RESPONSE_STRUCTURE,
                details={"text_sha256": sha, "provider_mode": "fixture_replay"},
            )

        meta = entry.to_metadata_dict()
        self._last_replay_metadata = meta
        self.replay_history.append(meta)

        try:
            return schema.model_validate(entry.extraction_payload)
        except Exception as exc:
            raise LLMProviderError(
                f"Fixture payload for {entry.example_id!r} failed schema validation: {exc}",
                category=LLMFailureCategory.SCHEMA_VALIDATION_ERROR,
                details={"example_id": entry.example_id, "provider_mode": "fixture_replay"},
            ) from exc

    def generate_completion(
        self,
        messages: Sequence[dict[str, str]],
        **kwargs: Any,
    ) -> LLMCompletionResult:
        raise LLMProviderError(
            "FixtureReplayLLMProvider supports only deterministic structured fixture replay, "
            "not free-form chat completion generation.",
            category=LLMFailureCategory.CONFIGURATION_ERROR,
            details={"provider_mode": "fixture_replay"},
        )
