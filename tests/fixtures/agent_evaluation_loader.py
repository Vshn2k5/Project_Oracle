"""
Offline Agent Evaluation Fixture Loader & Replay Harness (Rectification R5.2).

Loads and validates:
- Genuine R5.1 GraphRAG captures (``R51_ACTUAL_RETRIEVAL_RESPONSES.json``),
- Genuine R5.1 budget-variant canonical agent inputs (``R51_BUDGET_VARIANT_SAMPLES.json``),
- Genuine R5.1 canonical agent input samples (``R51_CANONICAL_AGENT_INPUT_SAMPLES.json``),
- Versioned R5.2 controlled specialist & adversarial fixture banks.

Strictly enforces:
- Offline-only execution (zero Neo4j AuraDB queries, zero live Qwen/Gemini calls),
- Oracle non-leakage (expected answers/outcomes never enter model-visible payloads),
- Reconciliation between R5.1 manifest alias ``r1.3_evidence_coverage_v1`` and
  authoritative ``src/retrieval/applicability.py`` constant ``r1.3_contextual_applicability_v1``.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from src.agents import (
    CanonicalAgentInput,
    SpecialistRole,
    adapt_retrieval_to_agent_input,
)
from src.models.retrieval import QueryAnalysis, RetrievedChunk, RetrievedContext
from src.retrieval.applicability import (
    APPLICABILITY_CONTRACT_VERSION,
    EvidenceCoverageAssessment,
    assess_evidence_coverage,
)
from src.retrieval.query_analyzer import QueryAnalyzer

FIXTURE_SCHEMA_VERSION = "r5.2_controlled_agent_fixture_v1"
AUTHORITATIVE_APPLICABILITY_CONTRACT = APPLICABILITY_CONTRACT_VERSION  # "r1.3_contextual_applicability_v1"
LEGACY_R51_MANIFEST_APPLICABILITY_ALIAS = "r1.3_evidence_coverage_v1"
ALLOWED_APPLICABILITY_CONTRACTS = frozenset(
    {
        AUTHORITATIVE_APPLICABILITY_CONTRACT,
        LEGACY_R51_MANIFEST_APPLICABILITY_ALIAS,
    }
)

FORBIDDEN_PAYLOAD_ORACLE_FIELDS = frozenset(
    {
        "expected_oracle",
        "expected_eligibility",
        "expected_output_status",
        "expected_response_status",
        "prohibited_unsupported_assertions",
        "known_defect_id",
        "blocking_for_progression",
        "expected_validation_rejection",
        "expected_violation_codes",
    }
)

_DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_R51_DIR = _DEFAULT_PROJECT_ROOT / "docs" / "stages" / "stage8r" / "R5_1_ACTUAL_GRAPHRAG_SAMPLES"
DEFAULT_R52_DIR = _DEFAULT_PROJECT_ROOT / "docs" / "stages" / "stage8r" / "R5_2_CONTROLLED_AGENT_FIXTURES"

_REAL_PILOT_DOCUMENT_ID = "DOC-47556119c8318226"


class FixtureOrigin(str, Enum):
    """Explicit origin classification preventing real vs synthetic conflation."""

    LIVE_READONLY_RETRIEVAL = "live_readonly_retrieval"
    LIVE_API_RESPONSE = "live_api_response"
    CAPTURED_RETRIEVAL_DERIVED_BUDGET_VARIANT = "captured_retrieval_derived_budget_variant"
    SYNTHETIC_CONTROLLED_FIXTURE = "synthetic_controlled_fixture"
    SYNTHETIC_ADVERSARIAL_CONTROL = "synthetic_adversarial_control"
    HELD_OUT_PARAPHRASE_CONTROL = "held_out_paraphrase_control"


class VerificationStage(str, Enum):
    """Executable verification readiness of each fixture."""

    REPLAYABLE_NOW = "replayable_now"
    ADAPTER_AND_VALIDATOR_READY = "adapter_and_validator_ready"
    KNOWN_DEFECT_BLOCKER = "known_defect_blocker"
    FUTURE_RUNTIME_PENDING = "future_runtime_pending"


class FixtureValidationError(ValueError):
    """Deterministic validation error raised for malformed or leaky fixtures."""

    def __init__(self, message: str, *, code: str = "INVALID_FIXTURE", details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.details = dict(details or {})


class FixtureExpectedOracle(BaseModel):
    """Expected outcomes strictly segregated outside model-visible payloads."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    expected_coverage_status: str | None = None
    expected_eligibility: str | None = None
    expected_output_status: str | None = None
    expected_violation_codes: tuple[str, ...] = ()
    required_gap_types: tuple[str, ...] = ()
    required_citations: tuple[str, ...] = ()
    prohibited_unsupported_assertions: tuple[str, ...] = ()
    expected_validation_rejection: bool | None = None
    deterministic_expected_total: float | None = None
    evaluation_criteria: tuple[str, ...] = ()
    paired_positive_control_id: str | None = None
    notes: str | None = None


def _scan_for_oracle_leakage(obj: Any, *, path: str) -> None:
    if isinstance(obj, Mapping):
        for key, value in obj.items():
            key_str = str(key)
            if key_str in FORBIDDEN_PAYLOAD_ORACLE_FIELDS or key_str.startswith("expected_oracle"):
                raise FixtureValidationError(
                    f"Oracle leakage detected at {path}.{key_str!r}: expected oracle fields must never enter retrieval/adapter payloads.",
                    code="ORACLE_LEAKAGE_DETECTED",
                    details={"path": f"{path}.{key_str}"},
                )
            _scan_for_oracle_leakage(value, path=f"{path}.{key_str}")
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            _scan_for_oracle_leakage(item, path=f"{path}[{idx}]")


def reconcile_applicability_contract_version(raw_version: str | None) -> tuple[str, bool]:
    """
    Reconcile applicability contract versions to the authoritative src constant.

    Returns ``(authoritative_version, was_legacy_alias)``.
    Raises ``FixtureValidationError`` for unknown contract versions.
    """
    if raw_version is None or not str(raw_version).strip():
        return AUTHORITATIVE_APPLICABILITY_CONTRACT, False
    cleaned = str(raw_version).strip()
    if cleaned == AUTHORITATIVE_APPLICABILITY_CONTRACT:
        return AUTHORITATIVE_APPLICABILITY_CONTRACT, False
    if cleaned == LEGACY_R51_MANIFEST_APPLICABILITY_ALIAS:
        return AUTHORITATIVE_APPLICABILITY_CONTRACT, True
    raise FixtureValidationError(
        f"Unrecognized applicability contract version {cleaned!r}; expected {sorted(ALLOWED_APPLICABILITY_CONTRACTS)}.",
        code="UNRECOGNIZED_APPLICABILITY_CONTRACT",
        details={"raw_version": cleaned},
    )


class ControlledEvaluationFixture(BaseModel):
    """Versioned, schema-validated R5.2 offline evaluation fixture."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    fixture_id: str = Field(min_length=1)
    scenario_id: str | None = None
    title: str = Field(min_length=1)
    origin: FixtureOrigin
    verification_stage: VerificationStage
    specialist_role: SpecialistRole
    category: str = Field(min_length=1)
    source_r51_sample_id: str | None = None
    r43_gate_ids: tuple[str, ...] = ()
    known_defect_id: str | None = None
    blocking_for_progression: bool = False
    query: str
    retrieval_context_payload: dict[str, Any]
    adapter_parameters: dict[str, Any] = Field(default_factory=dict)
    simulated_specialist_draft: dict[str, Any] | None = None
    simulated_provider_behavior: dict[str, Any] | None = None
    expected_oracle: FixtureExpectedOracle

    @model_validator(mode="after")
    def _validate_structure_and_non_leakage(self) -> ControlledEvaluationFixture:
        if not self.fixture_id.strip():
            raise FixtureValidationError("fixture_id must not be whitespace-only.", code="EMPTY_FIXTURE_ID")
        if not self.title.strip():
            raise FixtureValidationError("title must not be whitespace-only.", code="EMPTY_TITLE")
        if self.verification_stage == VerificationStage.KNOWN_DEFECT_BLOCKER and not (self.known_defect_id or "").strip():
            raise FixtureValidationError(
                f"Fixture {self.fixture_id!r} has stage KNOWN_DEFECT_BLOCKER without known_defect_id.",
                code="MISSING_DEFECT_ID",
                details={"fixture_id": self.fixture_id},
            )
        _scan_for_oracle_leakage(self.retrieval_context_payload, path=f"{self.fixture_id}.retrieval_context_payload")
        _scan_for_oracle_leakage(self.adapter_parameters, path=f"{self.fixture_id}.adapter_parameters")

        cov = self.retrieval_context_payload.get("evidence_coverage") or self.retrieval_context_payload.get(
            "coverage_assessment"
        )
        if isinstance(cov, Mapping) and "contract_version" in cov and cov["contract_version"] is not None:
            reconcile_applicability_contract_version(str(cov["contract_version"]))

        # Verify provenance integrity on structured non-empty chunks unless explicitly testing malformed fixtures
        chunks = self.retrieval_context_payload.get("chunks")
        if not isinstance(chunks, list):
            raise FixtureValidationError(
                f"Fixture {self.fixture_id!r} retrieval_context_payload['chunks'] must be a list.",
                code="MALFORMED_CHUNKS_CONTAINER",
                details={"fixture_id": self.fixture_id},
            )
        if self.origin in (
            FixtureOrigin.SYNTHETIC_CONTROLLED_FIXTURE,
            FixtureOrigin.SYNTHETIC_ADVERSARIAL_CONTROL,
            FixtureOrigin.HELD_OUT_PARAPHRASE_CONTROL,
        ):
            for idx, chk in enumerate(chunks):
                if isinstance(chk, Mapping) and str(chk.get("document_id") or "") == _REAL_PILOT_DOCUMENT_ID:
                    raise FixtureValidationError(
                        f"Synthetic fixture {self.fixture_id!r} chunk[{idx}] must not reuse real pilot document_id {_REAL_PILOT_DOCUMENT_ID!r}; use live origin instead.",
                        code="REAL_SYNTHETIC_ORIGIN_MIXING",
                        details={"fixture_id": self.fixture_id},
                    )
        return self

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> ControlledEvaluationFixture:
        """Validate a mapping and raise ``FixtureValidationError`` directly on failure."""
        try:
            return cls.model_validate(raw)
        except FixtureValidationError:
            raise
        except ValidationError as exc:
            for err in exc.errors():
                ctx = err.get("ctx") or {}
                if isinstance(ctx.get("error"), FixtureValidationError):
                    raise ctx["error"] from exc
            raise FixtureValidationError(str(exc), code="SCHEMA_VALIDATION_ERROR") from exc


@dataclass(frozen=True, slots=True)
class R51ReplayResult:
    """Offline deterministic replay verification record for an R5.1 live capture."""

    sample_id: str
    query: str
    captured_contract_version: str
    authoritative_contract_version: str
    recomputed_coverage: EvidenceCoverageAssessment
    captured_coverage: dict[str, Any]
    coverage_matches_capture: bool
    mismatch_reasons: tuple[str, ...]
    canonical_agent_input: CanonicalAgentInput


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FixtureValidationError(f"Fixture file not found: {path}", code="FILE_NOT_FOUND") from exc
    except json.JSONDecodeError as exc:
        raise FixtureValidationError(f"Invalid JSON in {path}: {exc}", code="INVALID_JSON") from exc


def load_r51_live_captures(r51_dir: Path | None = None) -> list[dict[str, Any]]:
    """Load genuine R5.1 GraphRAG captures without any Neo4j connectivity."""
    base = r51_dir or DEFAULT_R51_DIR
    payload = _read_json(base / "R51_ACTUAL_RETRIEVAL_RESPONSES.json")
    if not isinstance(payload, Mapping) or not isinstance(payload.get("samples"), list):
        raise FixtureValidationError("R51_ACTUAL_RETRIEVAL_RESPONSES.json must contain a 'samples' list.")
    manifest_cov = (payload.get("contract_versions") or {}).get("applicability")
    reconcile_applicability_contract_version(manifest_cov)
    return [dict(s) for s in payload["samples"]]


def load_r51_budget_variants(r51_dir: Path | None = None) -> list[dict[str, Any]]:
    """Load derived R5.1 budget-variant canonical agent input samples."""
    base = r51_dir or DEFAULT_R51_DIR
    payload = _read_json(base / "R51_BUDGET_VARIANT_SAMPLES.json")
    if not isinstance(payload, Mapping) or not isinstance(payload.get("variants"), list):
        raise FixtureValidationError("R51_BUDGET_VARIANT_SAMPLES.json must contain a 'variants' list.")
    return [dict(v) for v in payload["variants"]]


def load_r51_canonical_inputs(r51_dir: Path | None = None) -> list[dict[str, Any]]:
    """Load derived R5.1 canonical agent input samples."""
    base = r51_dir or DEFAULT_R51_DIR
    payload = _read_json(base / "R51_CANONICAL_AGENT_INPUT_SAMPLES.json")
    if not isinstance(payload, Mapping) or not isinstance(payload.get("samples"), list):
        raise FixtureValidationError("R51_CANONICAL_AGENT_INPUT_SAMPLES.json must contain a 'samples' list.")
    return [dict(s) for s in payload["samples"]]


def load_fixture_bank(path: Path) -> list[ControlledEvaluationFixture]:
    """Load and strictly validate an R5.2 JSON fixture bank."""
    payload = _read_json(path)
    if isinstance(payload, Mapping):
        schema_ver = payload.get("fixture_schema_version")
        if schema_ver != FIXTURE_SCHEMA_VERSION:
            raise FixtureValidationError(
                f"Expected fixture_schema_version={FIXTURE_SCHEMA_VERSION!r}, got {schema_ver!r}.",
                code="SCHEMA_VERSION_MISMATCH",
            )
        if "applicability_contract_version" in payload:
            reconcile_applicability_contract_version(str(payload["applicability_contract_version"]))
        raw_items = payload.get("fixtures")
    else:
        raw_items = payload

    if not isinstance(raw_items, list):
        raise FixtureValidationError(f"Fixture bank {path} must contain a 'fixtures' list.", code="INVALID_CONTAINER")

    fixtures: list[ControlledEvaluationFixture] = []
    seen_ids: set[str] = set()
    for idx, raw in enumerate(raw_items):
        try:
            fx = ControlledEvaluationFixture.model_validate(raw)
        except FixtureValidationError:
            raise
        except ValidationError as exc:
            raise FixtureValidationError(
                f"Fixture validation failed in {path.name}[{idx}]: {exc}",
                code="SCHEMA_VALIDATION_ERROR",
                details={"index": idx, "file": path.name},
            ) from exc
        if fx.fixture_id in seen_ids:
            raise FixtureValidationError(
                f"Duplicate fixture_id {fx.fixture_id!r} in {path.name}.",
                code="DUPLICATE_FIXTURE_ID",
                details={"fixture_id": fx.fixture_id},
            )
        seen_ids.add(fx.fixture_id)
        fixtures.append(fx)
    return fixtures


def load_all_r52_fixtures(r52_dir: Path | None = None) -> list[ControlledEvaluationFixture]:
    """Load both specialist and adversarial R5.2 fixture banks and enforce global ID uniqueness."""
    base = r52_dir or DEFAULT_R52_DIR
    specialist = load_fixture_bank(base / "R52_SPECIALIST_EVALUATION_CASES.json")
    adversarial = load_fixture_bank(base / "R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json")
    combined = [*specialist, *adversarial]
    seen: set[str] = set()
    for fx in combined:
        if fx.fixture_id in seen:
            raise FixtureValidationError(
                f"Duplicate fixture_id {fx.fixture_id!r} across R5.2 fixture banks.",
                code="DUPLICATE_FIXTURE_ID_GLOBAL",
                details={"fixture_id": fx.fixture_id},
            )
        seen.add(fx.fixture_id)
    return combined


def _build_retrieved_chunks(raw_chunks: Sequence[Mapping[str, Any]]) -> tuple[RetrievedChunk, ...]:
    built: list[RetrievedChunk] = []
    for c in raw_chunks:
        built.append(
            RetrievedChunk(
                chunk_id=str(c["chunk_id"]),
                text=str(c["text"]),
                page_number=int(c["page_number"]) if c.get("page_number") is not None else 0,
                document_id=str(c.get("document_id") or ""),
                source_path=str(c.get("source_path") or ""),
                vector_score_raw=float(c.get("vector_score_raw", 0.0)),
                keyword_score_raw=float(c.get("keyword_score_raw", 0.0)),
                graph_score_raw=float(c.get("graph_score_raw", 0.0)),
                vector_score_normalized=float(c.get("vector_score_normalized", 0.0)),
                keyword_score_normalized=float(c.get("keyword_score_normalized", 0.0)),
                graph_score_normalized=float(c.get("graph_score_normalized", 0.0)),
                final_score=float(c.get("final_score", 0.0)),
                retrieval_sources=tuple(str(x) for x in (c.get("retrieval_sources") or ())),
                source_title=c.get("source_title"),
                review_status=c.get("review_status"),
                source_origin=c.get("source_origin"),
                entity_ids=tuple(str(x) for x in (c.get("entity_ids") or ())),
            )
        )
    return tuple(built)


def normalize_retrieval_envelope(payload: Mapping[str, Any]) -> dict[str, Any]:
    """
    Convert an R5.1 capture or fixture ``retrieval_context_payload`` into an explicit
    ``adapt_retrieval_to_agent_input``-compatible dictionary without modifying source artifacts.
    """
    out = {
        "query": payload.get("query", ""),
        "chunks": list(payload.get("chunks") or ()),
        "entities": list(payload.get("entities") or ()),
        "relationships": list(payload.get("relationships") or ()),
        "claims": list(payload.get("claims") or ()),
        "evidence": list(payload.get("evidence") or ()),
        "sources": list(payload.get("sources") or ()),
        "retrieval_status": payload.get("retrieval_status", "success"),
        "matched_entities": list(payload.get("matched_entities") or ()),
        "ambiguous_entities": list(payload.get("ambiguous_entities") or ()),
        "scoring_metadata": dict(payload.get("scoring_metadata") or {}),
        "evidence_coverage": dict(
            payload.get("evidence_coverage") or payload.get("coverage_assessment") or {}
        ),
        "component_latencies_ms": dict(payload.get("component_latencies_ms") or {}),
        "component_statuses": dict(payload.get("component_statuses") or {}),
        "warnings": list(payload.get("warnings") or ()),
        "limitations": list(payload.get("limitations") or ()),
        "context_metadata": dict(payload.get("context_metadata") or {}),
    }
    return out


def build_canonical_input_from_fixture(fixture: ControlledEvaluationFixture) -> CanonicalAgentInput:
    """
    Construct a ``CanonicalAgentInput`` strictly via ``adapt_retrieval_to_agent_input``
    from ``fixture.retrieval_context_payload`` and ``fixture.adapter_parameters``,
    guaranteeing zero oracle leakage.
    """
    envelope = normalize_retrieval_envelope(fixture.retrieval_context_payload)
    if not str(envelope.get("query") or "").strip():
        envelope["query"] = fixture.query
    params = dict(fixture.adapter_parameters)
    return adapt_retrieval_to_agent_input(
        envelope,
        specialist_role=fixture.specialist_role,
        request_id=fixture.fixture_id,
        mandatory_evidence_ids=tuple(params.get("mandatory_evidence_ids") or ()),
        max_evidence_tokens=int(params.get("max_evidence_tokens", 1200)),
        chars_per_token=float(params.get("chars_per_token", 3.2)),
        per_item_overhead_tokens=int(params.get("per_item_overhead_tokens", 12)),
        include_evidence_metadata=bool(params.get("include_evidence_metadata", False)),
        include_evidence_metadata_keys=params.get("include_evidence_metadata_keys"),
        role_focus_parameters=params.get("role_focus_parameters"),
        allow_diagnostic_only_output=bool(params.get("allow_diagnostic_only_output", True)),
    )


def replay_r51_capture_offline(
    sample: Mapping[str, Any],
    *,
    max_evidence_tokens: int = 1200,
    specialist_role: SpecialistRole | str = SpecialistRole.RISK_ANALYSIS,
    mandatory_evidence_ids: Sequence[str] = (),
    chars_per_token: float = 3.2,
    per_item_overhead_tokens: int = 12,
    request_id: str | None = None,
) -> R51ReplayResult:
    """
    Deterministically replay an R5.1 captured sample offline against
    ``assess_evidence_coverage`` and ``adapt_retrieval_to_agent_input``.
    """
    sample_id = str(sample["sample_id"])
    query_text = str(sample["query"])
    captured_cov = dict(sample.get("coverage_assessment") or sample.get("evidence_coverage") or {})
    raw_ver = str(
        captured_cov.get("contract_version")
        or (sample.get("contract_versions") or {}).get("applicability")
        or ""
    )
    auth_ver, _ = reconcile_applicability_contract_version(raw_ver)

    base_qa = QueryAnalyzer().analyze(query_text)
    matched_entities = tuple(dict(m) for m in (sample.get("matched_entities") or ()))
    ambiguous_entities = tuple(dict(a) for a in (sample.get("ambiguous_entities") or ()))
    resolved_names = tuple(
        str(m["name"]).lower()
        for m in matched_entities
        if isinstance(m.get("name"), str) and str(m["name"]).strip()
    )
    query_analysis = QueryAnalysis(
        original_query=base_qa.original_query,
        normalized_query=base_qa.normalized_query,
        query_type=base_qa.query_type,
        entities=resolved_names,
        keywords=base_qa.keywords,
        retrieval_intent=base_qa.retrieval_intent,
        resolved_entities=matched_entities,
        ambiguous_entities=ambiguous_entities,
    )

    chunks = _build_retrieved_chunks(sample.get("chunks") or ())
    comp_statuses = dict(sample.get("component_statuses") or {})
    had_errors = any(
        str(v) in ("database_unavailable", "unavailable", "degraded", "error")
        for k, v in comp_statuses.items()
        if k != "query_analyzer"
    )
    all_db_failed = str(sample.get("retrieval_status") or "") == "database_unavailable"
    req_params = dict(sample.get("request_parameters") or {})
    vec_threshold = (
        float(req_params["vector_threshold"])
        if req_params.get("vector_threshold") is not None
        else 0.62
    )

    recomputed = assess_evidence_coverage(
        query_analysis,
        chunks=chunks,
        entities=tuple(sample.get("entities") or ()),
        claims=tuple(sample.get("claims") or ()),
        evidence=tuple(sample.get("evidence") or ()),
        sources=tuple(sample.get("sources") or ()),
        context_metadata=dict(sample.get("context_metadata") or {}),
        component_statuses=comp_statuses,
        vector_threshold=vec_threshold,
        had_retriever_errors=had_errors,
        all_db_failed=all_db_failed,
    )

    mismatches: list[str] = []
    if recomputed.contract_version != auth_ver:
        mismatches.append(f"contract_version: {recomputed.contract_version} != {auth_ver}")
    for field_name in ("coverage_status", "conclusion_readiness", "recommended_retrieval_status"):
        if captured_cov.get(field_name) != getattr(recomputed, field_name):
            mismatches.append(
                f"{field_name}: recomputed={getattr(recomputed, field_name)!r} != captured={captured_cov.get(field_name)!r}"
            )

    envelope = normalize_retrieval_envelope(sample)
    canonical_input = adapt_retrieval_to_agent_input(
        envelope,
        specialist_role=specialist_role,
        request_id=request_id or sample_id,
        mandatory_evidence_ids=tuple(mandatory_evidence_ids),
        max_evidence_tokens=max_evidence_tokens,
        chars_per_token=chars_per_token,
        per_item_overhead_tokens=per_item_overhead_tokens,
    )

    return R51ReplayResult(
        sample_id=sample_id,
        query=query_text,
        captured_contract_version=raw_ver,
        authoritative_contract_version=auth_ver,
        recomputed_coverage=recomputed,
        captured_coverage=captured_cov,
        coverage_matches_capture=(len(mismatches) == 0),
        mismatch_reasons=tuple(mismatches),
        canonical_agent_input=canonical_input,
    )


__all__ = [
    "ALLOWED_APPLICABILITY_CONTRACTS",
    "AUTHORITATIVE_APPLICABILITY_CONTRACT",
    "ControlledEvaluationFixture",
    "DEFAULT_R51_DIR",
    "DEFAULT_R52_DIR",
    "FIXTURE_SCHEMA_VERSION",
    "FORBIDDEN_PAYLOAD_ORACLE_FIELDS",
    "FixtureExpectedOracle",
    "FixtureOrigin",
    "FixtureValidationError",
    "LEGACY_R51_MANIFEST_APPLICABILITY_ALIAS",
    "R51ReplayResult",
    "VerificationStage",
    "build_canonical_input_from_fixture",
    "load_all_r52_fixtures",
    "load_fixture_bank",
    "load_r51_budget_variants",
    "load_r51_canonical_inputs",
    "load_r51_live_captures",
    "normalize_retrieval_envelope",
    "reconcile_applicability_contract_version",
    "replay_r51_capture_offline",
]
