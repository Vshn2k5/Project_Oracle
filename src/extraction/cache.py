"""
Persistent, Atomic Extraction Cache for Project Oracle (Part B8).

Caches only validated, quality-gate-safe structured extractions keyed by full
content + schema + ontology + prompt + provider/model + pipeline version identity.
Strictly isolates fixture-replay test caches from live extraction caches and
never caches credentials, failed outputs, or truncated responses.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import logging
import os
from pathlib import Path
import tempfile
from typing import Any, Mapping

from pydantic import ValidationError

from src.extraction.ontology import (
    RELATIONSHIP_CONTRACT_VERSION,
    VOCABULARY_CONTRACT_VERSION,
)
from src.extraction.prompts import PROMPT_FINGERPRINT
from src.extraction.schemas import DocumentExtractionSchema

logger = logging.getLogger(__name__)

EXTRACTION_ONTOLOGY_VERSION = VOCABULARY_CONTRACT_VERSION
EXTRACTION_RELATIONSHIP_CONTRACT_VERSION = RELATIONSHIP_CONTRACT_VERSION
EXTRACTION_PROMPT_VERSION = PROMPT_FINGERPRINT
EXTRACTION_PIPELINE_VERSION = "stage5.1-pipeline-1.3"
EXTRACTION_SCHEMA_VERSION = hashlib.sha256(
    json.dumps(DocumentExtractionSchema.model_json_schema(), sort_keys=True).encode("utf-8")
).hexdigest()[:16]

_FORBIDDEN_KEY_SUBSTRINGS = ("api_key", "authorization", "password", "token", "secret", "header")


def _strip_sensitive_fields(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        cleaned: dict[str, Any] = {}
        for k, v in obj.items():
            low = str(k).lower()
            if any(sub in low for sub in _FORBIDDEN_KEY_SUBSTRINGS):
                continue
            cleaned[str(k)] = _strip_sensitive_fields(v)
        return cleaned
    if isinstance(obj, list):
        return [_strip_sensitive_fields(x) for x in obj]
    return obj


@dataclass(frozen=True, slots=True)
class ExtractionCacheIdentity:
    """Full compatibility key controlling extraction cache hit/invalidation."""

    chunk_text_sha256: str
    schema_version: str = EXTRACTION_SCHEMA_VERSION
    ontology_version: str = EXTRACTION_ONTOLOGY_VERSION
    relationship_contract_version: str = EXTRACTION_RELATIONSHIP_CONTRACT_VERSION
    prompt_version: str = EXTRACTION_PROMPT_VERSION
    provider_name: str = "unknown"
    model_name: str = "unknown"
    model_revision: str = "unspecified"
    pipeline_version: str = EXTRACTION_PIPELINE_VERSION
    config_signature: str = "default"
    is_fixture_provider: bool = False

    @classmethod
    def from_components(
        cls,
        *,
        chunk_text: str,
        provider_name: str,
        model_name: str,
        model_revision: str = "unspecified",
        prompt_version: str = EXTRACTION_PROMPT_VERSION,
        ontology_version: str = EXTRACTION_ONTOLOGY_VERSION,
        relationship_contract_version: str = EXTRACTION_RELATIONSHIP_CONTRACT_VERSION,
        pipeline_version: str = EXTRACTION_PIPELINE_VERSION,
        config_dict: Mapping[str, Any] | None = None,
        is_fixture_provider: bool = False,
    ) -> "ExtractionCacheIdentity":
        text_hash = hashlib.sha256(chunk_text.encode("utf-8")).hexdigest()
        cfg_json = json.dumps(dict(config_dict or {}), sort_keys=True, ensure_ascii=False)
        cfg_sig = hashlib.sha256(cfg_json.encode("utf-8")).hexdigest()[:12]
        return cls(
            chunk_text_sha256=text_hash,
            schema_version=EXTRACTION_SCHEMA_VERSION,
            ontology_version=ontology_version,
            relationship_contract_version=relationship_contract_version,
            prompt_version=prompt_version,
            provider_name=str(provider_name or "unknown").strip(),
            model_name=str(model_name or "unknown").strip(),
            model_revision=str(model_revision or "unspecified").strip(),
            pipeline_version=pipeline_version,
            config_signature=cfg_sig,
            is_fixture_provider=bool(is_fixture_provider),
        )

    def cache_key(self) -> str:
        canonical = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class CachedExtractionEntry:
    """Validated entry returned from PersistentExtractionCache."""

    cache_key: str
    raw_extraction: DocumentExtractionSchema
    quality_gate_status: str
    completeness_status: str
    telemetry: dict[str, Any]
    warnings: tuple[str, ...]


class PersistentExtractionCache:
    """Atomic, corruption-checked disk cache for validated chunk extractions."""

    def __init__(self, cache_dir: Path | str) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_hits = 0
        self.cache_misses = 0
        self.corrupted_entries_rejected = 0

    def _entry_path(self, identity: ExtractionCacheIdentity) -> Path:
        ns = "fixture_isolated" if identity.is_fixture_provider else "live"
        key = identity.cache_key()
        return self.cache_dir / ns / key[:2] / f"{key}.json"

    @staticmethod
    def _compute_payload_checksum(raw_extraction_dict: Mapping[str, Any], identity_dict: Mapping[str, Any]) -> str:
        canonical = json.dumps(
            {"identity": identity_dict, "raw_extraction": raw_extraction_dict},
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def get(self, identity: ExtractionCacheIdentity) -> CachedExtractionEntry | None:
        path = self._entry_path(identity)
        if not path.is_file():
            self.cache_misses += 1
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Corrupt extraction cache JSON at %s (%s); ignoring.", path, exc)
            self.corrupted_entries_rejected += 1
            self.cache_misses += 1
            return None

        if not isinstance(payload, dict):
            self.corrupted_entries_rejected += 1
            self.cache_misses += 1
            return None

        expected_key = identity.cache_key()
        if payload.get("cache_key") != expected_key or payload.get("identity") != asdict(identity):
            logger.warning("Incompatible extraction cache identity at %s; invalidating miss.", path)
            self.corrupted_entries_rejected += 1
            self.cache_misses += 1
            return None

        if not payload.get("safe_for_persistence", False) or payload.get("quality_gate_status") in ("FAILED", "REJECTED"):
            self.cache_misses += 1
            return None

        raw_dict = payload.get("raw_extraction")
        if not isinstance(raw_dict, dict):
            self.corrupted_entries_rejected += 1
            self.cache_misses += 1
            return None

        expected_checksum = self._compute_payload_checksum(raw_dict, payload["identity"])
        if payload.get("payload_sha256") != expected_checksum:
            logger.warning("Extraction cache checksum mismatch at %s; rejecting corrupted entry.", path)
            self.corrupted_entries_rejected += 1
            self.cache_misses += 1
            return None

        try:
            validated_schema = DocumentExtractionSchema.model_validate(raw_dict)
        except ValidationError as exc:
            logger.warning("Cached extraction schema validation failed at %s: %s", path, exc)
            self.corrupted_entries_rejected += 1
            self.cache_misses += 1
            return None

        self.cache_hits += 1
        return CachedExtractionEntry(
            cache_key=expected_key,
            raw_extraction=validated_schema,
            quality_gate_status=str(payload.get("quality_gate_status") or "ACCEPTED"),
            completeness_status=str(payload.get("completeness_status") or "VALID_NON_EMPTY"),
            telemetry=dict(payload.get("telemetry") or {}),
            warnings=tuple(str(w) for w in (payload.get("warnings") or ())),
        )

    def put(
        self,
        identity: ExtractionCacheIdentity,
        *,
        raw_extraction: DocumentExtractionSchema,
        quality_gate_status: str,
        completeness_status: str,
        safe_for_persistence: bool,
        telemetry: Mapping[str, Any] | None = None,
        warnings: tuple[str, ...] = (),
    ) -> bool:
        """
        Persist validated extraction cleanly. Refuses to cache failed, rejected,
        or unsafe outputs. Uses atomic temp-file replacement.
        """
        if not safe_for_persistence or quality_gate_status in ("FAILED", "REJECTED"):
            return False

        raw_dict = _strip_sensitive_fields(raw_extraction.model_dump())
        identity_dict = asdict(identity)
        payload = {
            "cache_version": "oracle-extraction-cache-1.0",
            "cache_key": identity.cache_key(),
            "identity": identity_dict,
            "quality_gate_status": str(quality_gate_status),
            "completeness_status": str(completeness_status),
            "safe_for_persistence": True,
            "telemetry": _strip_sensitive_fields(dict(telemetry or {})),
            "warnings": list(warnings),
            "raw_extraction": raw_dict,
            "payload_sha256": self._compute_payload_checksum(raw_dict, identity_dict),
        }

        path = self._entry_path(identity)
        path.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(serialized)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp_path, path)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
        return True
