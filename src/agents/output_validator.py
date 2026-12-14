"""
Deterministic Specialist Agent Output Validator for Project Oracle (Rectification R4.2).

Validates untrusted ``SpecialistDraftOutput`` objects or ``StructuredGenerationResult``
containers against a verified ``CanonicalAgentInput``, enforcing:
- Eligibility ceiling containment (never exceeding ``input_eligibility``)
- Deterministic abstention for blocked input states (zero LLM reliance)
- Distinct ``INFERENCE_FAILED`` error reporting (never masking failures as grounded/insufficient)
- Strict provenance, chunk/evidence/claim referential integrity, and page-sentinel integrity
- Claim polarity & ``ClaimAssertionPermission`` compliance
- Phase J financial (``FUNDS``) and policy (``REGULATES`` / ``APPLIES_TO``) semantic guardrails
- Secret and local filesystem path sanitization across all outputs and diagnostics
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import re
from typing import Any

from pydantic import ValidationError

from src.extraction.llm import (
    StructuredGenerationResult,
    _sanitize_details,
    _sanitize_diagnostic_text,
)
from src.models.agent_input import (
    AGENT_INPUT_CONTRACT_VERSION,
    AgentChunkRecord,
    AgentClaimRecord,
    AgentEvidenceRecord,
    CanonicalAgentInput,
    ClaimAssertionPermission,
    EvidencePolarity,
    PageStatus,
    ReasoningEligibility,
)
from src.models.agent_output import (
    AGENT_OUTPUT_CONTRACT_VERSION,
    AgentOutputValidationError,
    AgentResponseStatus,
    AssertionKind,
    CanonicalAgentOutput,
    FinancialAssertionStatus,
    GapType,
    OutputValidationMetadata,
    PolicyAssertionStatus,
    SpecialistDraftOutput,
    UncalibratedModelConfidence,
    ValidatedConflictNote,
    ValidatedFinding,
    ValidatedInformationGap,
    ValidatedRecommendation,
    ValidatedSourceCitation,
)

_WINDOWS_PATH_RE = re.compile(r"(?i)\b[A-Z]:\\[^\s\"'<>|,;\]]+")
_UNIX_HOME_PATH_RE = re.compile(r"(?:/(?:Users|home|var|tmp|opt|etc)/[^\s\"'<>|,;\]]+)")

_CLAUSE_SPLIT_RE = re.compile(r"[.;!?\n]+")
_FINANCIAL_APPROVAL_TERMS_RE = re.compile(
    r"(?i)\b(?:approved|sanctioned|disbursed|released|allocated|appropriated|granted|funded)\b"
)
_FINANCIAL_NEG_OR_COND_RE = re.compile(
    r"(?i)\b(?:not(?:\s+yet)?|no\s+budget|no\s+funds|never|neither|nor|without|unapproved|"
    r"unsanctioned|denied|rejected|cancelled|withheld|deferred|pending|subject\s+to|"
    r"contingent\s+on|proposed(?:\s+only)?|estimated(?:\s+only)?|requested|if\s+approved|"
    r"would\s+be\s+approved|awaiting\s+approval|under\s+review|in\s+principle)\b"
)
_FINANCIAL_NON_APPROVAL_RE = re.compile(
    r"(?i)\b(?:no\s+budget|no\s+funds|not\s+(?:yet\s+)?(?:been\s+)?(?:approved|sanctioned|disbursed|allocated|funded)|"
    r"unapproved|unsanctioned|pending\s+approval|proposed\s+only|estimated\s+only|"
    r"rejected|cancelled|withheld|deferred|awaiting\s+approval|subject\s+to\s+approval|if\s+approved)\b"
)
_FINANCIAL_SCOPE_HINT_RE = re.compile(
    r"(?i)\b(?:rs\.?|inr|crore|lakh|budget|allocation|allocate|allocated|fund|funds|funded|funding|disburs|sanction|grant|grant(?:ed)?|expenditure|project|canal|rehab)\b"
)
_POLICY_COMPLIANCE_TERMS_RE = re.compile(
    r"(?i)\b(?:compliant|complies|cleared|clearance\s+granted|permitted|authorized|conforms|meets\s+requirements)\b"
)
_POLICY_NEG_OR_COND_RE = re.compile(
    r"(?i)\b(?:not(?:\s+yet)?|non[- ]?compliant|does\s+not\s+comply|fails\s+to\s+comply|"
    r"never|neither|nor|without|violat(?:es|ion)|prohibited|denied|pending|"
    r"subject\s+to|contingent\s+on|if\s+cleared|must\s+comply|requires\s+clearance|"
    r"awaiting\s+clearance|under\s+review)\b"
)
_POLICY_NON_COMPLIANT_RE = re.compile(
    r"(?i)\b(?:non[- ]compliant|not\s+(?:yet\s+)?(?:compliant|cleared)|violat(?:es|ion)|"
    r"prohibited|denied|pending\s+clearance|not\s+cleared|does\s+not\s+comply|fails\s+to\s+comply)\b"
)


def _has_unnegated_financial_approval(text: str) -> bool:
    """Conservatively require an unnegated financial approval clause and zero negation clauses."""
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(text) if c.strip()]
    if not clauses:
        return False
    if any(_FINANCIAL_NON_APPROVAL_RE.search(c) for c in clauses):
        return False
    for clause in clauses:
        if _FINANCIAL_APPROVAL_TERMS_RE.search(clause) and not _FINANCIAL_NEG_OR_COND_RE.search(clause):
            if _FINANCIAL_SCOPE_HINT_RE.search(clause):
                return True
    return False


def _has_unnegated_policy_compliance(text: str) -> bool:
    """Conservatively require an unnegated compliance/clearance clause and zero negation clauses."""
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(text) if c.strip()]
    if not clauses:
        return False
    if any(_POLICY_NON_COMPLIANT_RE.search(c) for c in clauses):
        return False
    return any(
        _POLICY_COMPLIANCE_TERMS_RE.search(c) and not _POLICY_NEG_OR_COND_RE.search(c)
        for c in clauses
    )


def _build_conservative_retained_summary(
    *,
    target_status: AgentResponseStatus,
    retained_findings: Sequence[ValidatedFinding],
    retained_recs: Sequence[ValidatedRecommendation],
    rejected_count: int,
) -> str:
    """Construct a deterministic summary strictly from retained items when a draft summary cannot be trusted."""
    if not retained_findings and not retained_recs:
        return (
            "Proposed synthesis rejected by deterministic provenance/polarity checks; "
            "insufficient verified evidence to support synthesis."
        )
    parts: list[str] = [
        f"Deterministic validated summary ({target_status.value}; {rejected_count} ungrounded/invalid draft item(s) excluded):"
    ]
    for finding in retained_findings[:3]:
        parts.append(f"[{finding.finding_id}] {finding.statement}")
    for rec in retained_recs[:2]:
        parts.append(f"[{rec.recommendation_id}] {rec.action}")
    return " ".join(parts)


def _sanitize_output_text(text: str) -> str:
    """Scrub secrets/credentials and local host filesystem paths from emitted strings."""
    cleaned = _sanitize_diagnostic_text(text)
    cleaned = _WINDOWS_PATH_RE.sub("[PATH_REDACTED]", cleaned)
    cleaned = _UNIX_HOME_PATH_RE.sub("[PATH_REDACTED]", cleaned)
    return cleaned


def _sanitize_output_structure(obj: Any) -> Any:
    """Recursively sanitize dictionaries, lists, and strings in output diagnostics."""
    sanitized = _sanitize_details(obj)
    if isinstance(sanitized, str):
        return _sanitize_output_text(sanitized)
    if isinstance(sanitized, dict):
        return {str(k): _sanitize_output_structure(v) for k, v in sanitized.items()}
    if isinstance(sanitized, (list, tuple)):
        return [_sanitize_output_structure(v) for v in sanitized]
    return sanitized


def _elig_to_abstention_status(elig: ReasoningEligibility) -> AgentResponseStatus:
    mapping = {
        ReasoningEligibility.INSUFFICIENT_EVIDENCE: AgentResponseStatus.INSUFFICIENT_EVIDENCE,
        ReasoningEligibility.UNRESOLVED_CONFLICT: AgentResponseStatus.UNRESOLVED_CONFLICT,
        ReasoningEligibility.SERVICE_DEGRADED: AgentResponseStatus.SERVICE_DEGRADED,
        ReasoningEligibility.CONTRACT_INCOMPATIBLE: AgentResponseStatus.CONTRACT_INCOMPATIBLE,
    }
    if elig not in mapping:
        raise AgentOutputValidationError(
            f"Eligibility {elig.value!r} is not a blocked abstention state.",
            code="NOT_AN_ABSTENTION_ELIGIBILITY",
        )
    return mapping[elig]


def _extract_provider_verification(
    draft_or_result: Any,
) -> dict[str, Any]:
    if isinstance(draft_or_result, StructuredGenerationResult):
        ver = draft_or_result.verification
        return _sanitize_output_structure(
            {
                "transport_ok": bool(ver.transport_ok),
                "inference_ok": bool(ver.inference_ok),
                "json_parsed": bool(ver.json_parsed),
                "schema_valid": bool(ver.schema_valid),
                "provider_domain_validated": False,  # R4.2 never promotes provider check to domain validation
                "attempts": int(draft_or_result.attempts),
                "structured_mechanism_used": str(draft_or_result.structured_mechanism_used),
                "token_budget": dict(draft_or_result.token_budget),
                "provider_metadata": dict(draft_or_result.provider_metadata),
            }
        )
    return {}


def _build_default_gaps(agent_input: CanonicalAgentInput) -> tuple[ValidatedInformationGap, ...]:
    gaps: list[ValidatedInformationGap] = []
    seen_descs: set[tuple[GapType, str]] = set()

    def _add(gtype: GapType, desc: str, req: str | None = None) -> None:
        clean_desc = _sanitize_output_text(desc).strip()
        if not clean_desc:
            return
        key = (gtype, clean_desc)
        if key not in seen_descs:
            seen_descs.add(key)
            gaps.append(
                ValidatedInformationGap(
                    gap_type=gtype,
                    description=clean_desc,
                    related_requirement=_sanitize_output_text(req) if req else None,
                )
            )

    for req_str in agent_input.retrieval_assessment.missing_requirements:
        _add(
            GapType.MISSING_MANDATORY_REQUIREMENT,
            f"Missing required evidence coverage: {req_str}",
            req=req_str,
        )

    eff_map = agent_input.retrieval_assessment.effective_requirement_statuses
    for dim, st in eff_map.items():
        if st == "invalidated_after_filtering":
            _add(
                GapType.MISSING_MANDATORY_REQUIREMENT,
                f"Mandatory requirement {dim!r} lost all supporting evidence after quarantine/budget filtering.",
                req=dim,
            )

    if agent_input.resource_budget.omitted_mandatory_evidence_ids:
        _add(
            GapType.OMITTED_BY_TOKEN_BUDGET,
            f"Mandatory evidence omitted due to token budget: {list(agent_input.resource_budget.omitted_mandatory_evidence_ids)}.",
        )
    elif agent_input.resource_budget.omitted_evidence_ids:
        _add(
            GapType.OMITTED_BY_TOKEN_BUDGET,
            f"Optional evidence omitted due to token budget: {list(agent_input.resource_budget.omitted_evidence_ids)}.",
        )

    elig = agent_input.eligibility_decision.eligibility
    if elig == ReasoningEligibility.SERVICE_DEGRADED:
        _add(
            GapType.SERVICE_OR_RETRIEVAL_DEGRADATION,
            "Upstream Neo4j database or retrieval component was unavailable/degraded.",
        )
    elif elig == ReasoningEligibility.UNRESOLVED_CONFLICT:
        _add(
            GapType.UNRESOLVED_CONFLICT,
            "Retrieved sources contain unresolved factual conflicts requiring preservation.",
        )
    elif elig == ReasoningEligibility.INSUFFICIENT_EVIDENCE and not gaps:
        _add(
            GapType.INSUFFICIENT_EVIDENCE,
            agent_input.eligibility_decision.summary,
        )

    return tuple(gaps)


def build_deterministic_abstention_output(
    agent_input: CanonicalAgentInput,
    *,
    summary: str | None = None,
    additional_warnings: Sequence[str] = (),
    original_proposed_status: AgentResponseStatus | None = None,
    violations_detected: Sequence[str] = (),
    provider_verification: Mapping[str, Any] | None = None,
) -> CanonicalAgentOutput:
    """
    Deterministically construct a conservative, abstaining ``CanonicalAgentOutput``
    when ``agent_input`` is in a blocked eligibility state (zero LLM calls).
    """
    if not isinstance(agent_input, CanonicalAgentInput):
        raise AgentOutputValidationError(
            f"Expected CanonicalAgentInput, got {type(agent_input).__name__}.",
            code="INVALID_AGENT_INPUT",
        )

    elig = agent_input.eligibility_decision.eligibility
    if elig in (
        ReasoningEligibility.INSUFFICIENT_EVIDENCE,
        ReasoningEligibility.UNRESOLVED_CONFLICT,
        ReasoningEligibility.SERVICE_DEGRADED,
        ReasoningEligibility.CONTRACT_INCOMPATIBLE,
    ):
        resp_status = _elig_to_abstention_status(elig)
    else:
        resp_status = AgentResponseStatus.INSUFFICIENT_EVIDENCE

    default_summary = summary or agent_input.eligibility_decision.summary
    clean_summary = _sanitize_output_text(default_summary)

    quals = list(dict.fromkeys(_sanitize_output_text(q) for q in agent_input.eligibility_decision.downgrade_reasons if q))
    if agent_input.model_visible_context.omitted_evidence_notice:
        quals.append(_sanitize_output_text(agent_input.model_visible_context.omitted_evidence_notice))

    conflicts: list[ValidatedConflictNote] = []
    if resp_status == AgentResponseStatus.UNRESOLVED_CONFLICT:
        conflict_cids = tuple(
            c.claim_id
            for c in agent_input.claims
            if c.assertion_permission == ClaimAssertionPermission.CONFLICTED_PRESERVE_BOTH
        ) or tuple(c.claim_id for c in agent_input.claims)
        conflict_eids = tuple(
            dict.fromkeys(
                [
                    *agent_input.retrieval_assessment.conflicting_evidence_ids,
                    *[
                        eid
                        for c in agent_input.claims
                        if c.claim_id in conflict_cids
                        for eid in c.evidence_ids
                    ],
                ]
            )
        )
        conflicts.append(
            ValidatedConflictNote(
                topic="Unresolved factual conflict in retrieved context",
                conflicting_claim_ids=conflict_cids,
                conflicting_evidence_ids=conflict_eids,
                summary="Upstream GraphRAG detected conflicting or mixed-polarity evidence; no conclusion synthesized.",
            )
        )

    downgraded = bool(original_proposed_status is not None and original_proposed_status != resp_status)
    warnings = list(dict.fromkeys(_sanitize_output_text(w) for w in additional_warnings if w))
    if not agent_input.constructed_via_adapter:
        warnings.append("input_not_constructed_via_adapter")
    for lim in agent_input.retrieval_assessment.warnings:
        cleaned_w = _sanitize_output_text(lim)
        if cleaned_w and cleaned_w not in warnings:
            warnings.append(cleaned_w)

    return CanonicalAgentOutput(
        contract_version=AGENT_OUTPUT_CONTRACT_VERSION,
        request_id=agent_input.request.request_id,
        input_contract_version=agent_input.request.contract_version or AGENT_INPUT_CONTRACT_VERSION,
        specialist_role=agent_input.request.specialist_role,
        query=_sanitize_output_text(agent_input.request.query),
        input_eligibility=elig,
        response_status=resp_status,
        summary=clean_summary,
        findings=(),
        recommendations=(),
        qualifications=tuple(dict.fromkeys(quals)),
        information_gaps=_build_default_gaps(agent_input),
        conflicts=tuple(conflicts),
        uncalibrated_confidence=UncalibratedModelConfidence(
            raw_score=None,
            calibration_status="not_applicable_deterministic_abstention",
            is_calibrated_probability=False,
            rationale="Deterministic abstention executed without LLM synthesis.",
        ),
        validation_metadata=OutputValidationMetadata(
            validator_version=AGENT_OUTPUT_CONTRACT_VERSION,
            validated_against_input_contract=agent_input.request.contract_version,
            constructed_via_validator=True,
            deterministic_validator_passed=True,
            semantic_entailment_verified=False,
            symbolic_verification_completed=False,
            domain_validated=False,
            status_downgraded=downgraded,
            original_proposed_status=original_proposed_status,
            violations_detected=tuple(dict.fromkeys(violations_detected)),
            validation_warnings=tuple(warnings),
            retained_finding_count=0,
            rejected_finding_count=0,
            retained_recommendation_count=0,
            rejected_recommendation_count=0,
            provider_verification=_sanitize_output_structure(dict(provider_verification or {})),
        ),
        operational_limitations=agent_input.operational_limitations,
        internal_diagnostics=_sanitize_output_structure(
            {
                "mode": "deterministic_abstention",
                "eligibility_downgrade_reasons": list(agent_input.eligibility_decision.downgrade_reasons),
            }
        ),
    )


def build_inference_failure_output(
    agent_input: CanonicalAgentInput,
    *,
    error_code: str,
    error_message: str,
    provider_verification: Mapping[str, Any] | None = None,
) -> CanonicalAgentOutput:
    """
    Construct an explicit ``INFERENCE_FAILED`` ``CanonicalAgentOutput`` without leaking
    raw credentials/paths and without masquerading failure as sufficient or absent corpus evidence.
    """
    if not isinstance(agent_input, CanonicalAgentInput):
        raise AgentOutputValidationError(
            f"Expected CanonicalAgentInput, got {type(agent_input).__name__}.",
            code="INVALID_AGENT_INPUT",
        )

    clean_code = _sanitize_output_text(str(error_code or "LLM_INFERENCE_FAILURE")).strip() or "LLM_INFERENCE_FAILURE"
    clean_msg = _sanitize_output_text(str(error_message or "Model inference failed.")).strip() or "Model inference failed."

    return CanonicalAgentOutput(
        contract_version=AGENT_OUTPUT_CONTRACT_VERSION,
        request_id=agent_input.request.request_id,
        input_contract_version=agent_input.request.contract_version,
        specialist_role=agent_input.request.specialist_role,
        query=_sanitize_output_text(agent_input.request.query),
        input_eligibility=agent_input.eligibility_decision.eligibility,
        response_status=AgentResponseStatus.INFERENCE_FAILED,
        summary=f"Specialist inference failed ({clean_code}): {clean_msg}",
        findings=(),
        recommendations=(),
        qualifications=tuple(
            _sanitize_output_text(q) for q in agent_input.eligibility_decision.downgrade_reasons
        ),
        information_gaps=(
            ValidatedInformationGap(
                gap_type=GapType.SERVICE_OR_RETRIEVAL_DEGRADATION,
                description=f"Inference failure prevented specialist completion: {clean_code}.",
            ),
        ),
        conflicts=(),
        uncalibrated_confidence=UncalibratedModelConfidence(
            raw_score=None,
            calibration_status="unavailable_inference_failed",
            is_calibrated_probability=False,
            rationale="Inference did not complete cleanly.",
        ),
        validation_metadata=OutputValidationMetadata(
            validator_version=AGENT_OUTPUT_CONTRACT_VERSION,
            validated_against_input_contract=agent_input.request.contract_version,
            constructed_via_validator=True,
            deterministic_validator_passed=False,
            semantic_entailment_verified=False,
            symbolic_verification_completed=False,
            domain_validated=False,
            status_downgraded=False,
            original_proposed_status=None,
            violations_detected=(f"inference_failure:{clean_code}",),
            validation_warnings=("inference_failed_not_evidence_absence",),
            retained_finding_count=0,
            rejected_finding_count=0,
            retained_recommendation_count=0,
            rejected_recommendation_count=0,
            provider_verification=_sanitize_output_structure(dict(provider_verification or {})),
        ),
        operational_limitations=agent_input.operational_limitations,
        internal_diagnostics=_sanitize_output_structure(
            {
                "mode": "inference_failure",
                "error_code": clean_code,
                "error_message": clean_msg,
            }
        ),
    )


class AgentOutputValidator:
    """
    Deterministic validator transforming untrusted specialist LLM drafts into
    evidence-bound, provenance-verified ``CanonicalAgentOutput`` objects.
    """

    def validate(
        self,
        agent_input: CanonicalAgentInput,
        draft_or_result: SpecialistDraftOutput | StructuredGenerationResult[SpecialistDraftOutput] | Mapping[str, Any],
        *,
        strict_reject_on_violation: bool = False,
    ) -> CanonicalAgentOutput:
        """Validate draft or StructuredGenerationResult strictly against CanonicalAgentInput."""
        if not isinstance(agent_input, CanonicalAgentInput):
            raise AgentOutputValidationError(
                f"Expected CanonicalAgentInput, got {type(agent_input).__name__}.",
                code="INVALID_AGENT_INPUT",
            )

        provider_verif = _extract_provider_verification(draft_or_result)
        raw_draft_obj: Any
        if isinstance(draft_or_result, StructuredGenerationResult):
            ver = draft_or_result.verification
            if not (ver.transport_ok and ver.inference_ok and ver.json_parsed and ver.schema_valid):
                if strict_reject_on_violation:
                    raise AgentOutputValidationError(
                        "StructuredGenerationResult did not pass all provider verification stages.",
                        code="PROVIDER_VERIFICATION_INCOMPLETE",
                        details={"provider_verification": provider_verif},
                    )
                return build_inference_failure_output(
                    agent_input,
                    error_code="PROVIDER_VERIFICATION_INCOMPLETE",
                    error_message="Provider structured generation result reported incomplete verification stages.",
                    provider_verification=provider_verif,
                )
            raw_draft_obj = draft_or_result.parsed
        else:
            raw_draft_obj = draft_or_result

        if isinstance(raw_draft_obj, SpecialistDraftOutput):
            draft = raw_draft_obj
        elif isinstance(raw_draft_obj, Mapping):
            try:
                draft = SpecialistDraftOutput.model_validate(raw_draft_obj)
            except ValidationError as exc:
                if strict_reject_on_violation:
                    raise AgentOutputValidationError(
                        f"Draft output schema validation failed: {exc}",
                        code="MALFORMED_DRAFT_SCHEMA",
                        details={"validation_errors": str(exc)},
                    ) from exc
                return build_deterministic_abstention_output(
                    agent_input,
                    summary="Specialist draft violated strict output schema; failing conservatively.",
                    additional_warnings=("malformed_draft_schema_rejected",),
                    violations_detected=("malformed_draft_schema",),
                    provider_verification=provider_verif,
                )
        else:
            raise AgentOutputValidationError(
                f"Expected SpecialistDraftOutput, StructuredGenerationResult, or Mapping, got {type(raw_draft_obj).__name__}.",
                code="UNSUPPORTED_DRAFT_TYPE",
            )

        elig = agent_input.eligibility_decision.eligibility
        violations: list[str] = []
        warnings: list[str] = []

        # 1. Blocked input eligibilities MUST deterministically abstain regardless of draft claims
        if elig in (
            ReasoningEligibility.INSUFFICIENT_EVIDENCE,
            ReasoningEligibility.UNRESOLVED_CONFLICT,
            ReasoningEligibility.SERVICE_DEGRADED,
            ReasoningEligibility.CONTRACT_INCOMPATIBLE,
        ):
            expected_status = _elig_to_abstention_status(elig)
            if draft.proposed_status != expected_status:
                violations.append("eligibility_ceiling_exceeded_forced_abstention")
            if draft.recommendations or any(
                f.assertion_kind in (AssertionKind.AFFIRMATIVE_GROUNDED, AssertionKind.QUALIFIED_OBSERVATION)
                for f in draft.findings
            ):
                violations.append("affirmative_content_forbidden_under_blocked_eligibility")

            if strict_reject_on_violation and violations:
                raise AgentOutputValidationError(
                    f"Draft output violated blocked eligibility {elig.value}.",
                    code="ELIGIBILITY_CEILING_EXCEEDED",
                    details={"violations": violations},
                )
            return build_deterministic_abstention_output(
                agent_input,
                original_proposed_status=draft.proposed_status,
                violations_detected=violations,
                additional_warnings=("abstention_enforced_over_llm_draft",) if violations else (),
                provider_verification=provider_verif,
            )

        # 2. Check draft proposed status against synthesis ceiling (P7: reserve INFERENCE_FAILED)
        target_status = draft.proposed_status
        status_downgraded = False

        if target_status == AgentResponseStatus.INFERENCE_FAILED:
            violations.append("model_proposed_reserved_inference_failed_status")
            if strict_reject_on_violation:
                raise AgentOutputValidationError(
                    "LLM draft cannot self-report reserved INFERENCE_FAILED status.",
                    code="MODEL_PROPOSED_RESERVED_STATUS",
                    details={"violations": violations},
                )
            target_status = AgentResponseStatus.INSUFFICIENT_EVIDENCE
            status_downgraded = True

        if elig == ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY:
            if target_status == AgentResponseStatus.GROUNDED_SYNTHESIS:
                target_status = AgentResponseStatus.QUALIFIED_SYNTHESIS
                status_downgraded = True
                violations.append("grounded_synthesis_downgraded_to_qualified")

        # Build lookup tables strictly from model-visible retained CanonicalAgentInput items (P8)
        retained_ev_id_set = set(agent_input.resource_budget.retained_evidence_ids)
        if agent_input.model_visible_context.model_visible_support_count == 0 or not retained_ev_id_set:
            ev_by_id: dict[str, AgentEvidenceRecord] = {}
        else:
            ev_by_id = {
                e.evidence_id: e
                for e in agent_input.evidence
                if e.evidence_id in retained_ev_id_set
            }

        chunk_fallback_mode = (
            agent_input.model_visible_context.model_visible_support_basis == "chunk_text_fallback"
        )
        omitted_chk_ids = set(agent_input.resource_budget.omitted_chunk_ids)
        mv_chunk_ids = set(agent_input.model_visible_context.model_visible_chunk_ids)
        if agent_input.model_visible_context.model_visible_support_count == 0:
            chk_by_id: dict[str, AgentChunkRecord] = {}
        elif chunk_fallback_mode:
            chk_by_id = (
                {
                    c.chunk_id: c
                    for c in agent_input.chunks
                    if c.chunk_id in mv_chunk_ids and c.chunk_id not in omitted_chk_ids
                }
                if mv_chunk_ids
                else {}
            )
        else:
            chk_by_id = {
                c.chunk_id: c
                for c in agent_input.chunks
                if c.chunk_id not in omitted_chk_ids
            }

        clm_by_id: dict[str, AgentClaimRecord] = {c.claim_id: c for c in agent_input.claims}
        src_titles: dict[str, str | None] = {s.document_id: s.title for s in agent_input.sources}

        redacted_ev_ids = set(agent_input.model_visible_context.redacted_evidence_ids)
        redacted_chk_ids = set(agent_input.model_visible_context.redacted_chunk_ids)

        quarantined_chk_ids = set(agent_input.retrieval_assessment.quarantined_chunk_ids) | omitted_chk_ids
        excluded_ev_ids = (
            set(agent_input.retrieval_assessment.conflicting_evidence_ids)
            | set(agent_input.resource_budget.omitted_evidence_ids)
            | set(agent_input.resource_budget.missing_mandatory_evidence_ids)
            | set(agent_input.retrieval_assessment.upstream_omitted_evidence_ids)
        )
        has_funds_edge = any(r.relationship_type == "FUNDS" for r in agent_input.relationships)
        has_policy_edge = any(
            r.relationship_type in ("REGULATES", "APPLIES_TO") for r in agent_input.relationships
        )
        if not agent_input.constructed_via_adapter:
            warnings.append("input_not_constructed_via_adapter")

        non_synth_proposed = target_status in (
            AgentResponseStatus.INSUFFICIENT_EVIDENCE,
            AgentResponseStatus.UNRESOLVED_CONFLICT,
            AgentResponseStatus.SERVICE_DEGRADED,
            AgentResponseStatus.CONTRACT_INCOMPATIBLE,
        )
        forbidden_kinds_for_status: set[AssertionKind] = set()
        if non_synth_proposed:
            forbidden_kinds_for_status.add(AssertionKind.AFFIRMATIVE_GROUNDED)
            if target_status in (
                AgentResponseStatus.SERVICE_DEGRADED,
                AgentResponseStatus.CONTRACT_INCOMPATIBLE,
            ):
                forbidden_kinds_for_status.add(AssertionKind.QUALIFIED_OBSERVATION)

        retained_findings: list[ValidatedFinding] = []
        rejected_findings = 0
        rejected_ref_tokens: set[str] = set()
        used_text_only_obs = False

        for df in draft.findings:
            if df.assertion_kind in forbidden_kinds_for_status:
                rejected_findings += 1
                violations.append(f"finding_incompatible_with_proposed_status:{df.finding_id}")
                rejected_ref_tokens.add(df.finding_id)
                rejected_ref_tokens.update(df.cited_evidence_ids)
                rejected_ref_tokens.update(df.cited_claim_ids)
                continue

            ok, reason, val_citations, downgraded_kind, item_warn = self._validate_item_grounding(
                item_id=df.finding_id,
                is_recommendation=False,
                assertion_kind=df.assertion_kind,
                cited_ev_ids=df.cited_evidence_ids,
                cited_chk_ids=df.cited_chunk_ids,
                cited_clm_ids=df.cited_claim_ids,
                draft_citations=df.citations,
                financial_status=df.financial_status,
                policy_status=df.policy_status,
                ev_by_id=ev_by_id,
                chk_by_id=chk_by_id,
                clm_by_id=clm_by_id,
                src_titles=src_titles,
                redacted_ev_ids=redacted_ev_ids,
                redacted_chk_ids=redacted_chk_ids,
                quarantined_chk_ids=quarantined_chk_ids,
                excluded_ev_ids=excluded_ev_ids,
                chunk_fallback_mode=chunk_fallback_mode,
                has_funds_edge=has_funds_edge,
                has_policy_edge=has_policy_edge,
                eligibility=elig,
            )
            if not ok:
                rejected_findings += 1
                violations.append(reason)
                rejected_ref_tokens.add(df.finding_id)
                for rid in df.cited_evidence_ids:
                    if rid not in ev_by_id:
                        rejected_ref_tokens.add(rid)
                for rid in df.cited_claim_ids:
                    if rid not in clm_by_id:
                        rejected_ref_tokens.add(rid)
                continue

            if item_warn:
                warnings.append(item_warn)
                used_text_only_obs = True
            if downgraded_kind != df.assertion_kind:
                warnings.append(f"finding_assertion_kind_downgraded:{df.finding_id}")

            retained_findings.append(
                ValidatedFinding(
                    finding_id=df.finding_id,
                    statement=_sanitize_output_text(df.statement),
                    assertion_kind=downgraded_kind,
                    cited_evidence_ids=tuple(dict.fromkeys(df.cited_evidence_ids)),
                    cited_chunk_ids=tuple(dict.fromkeys(df.cited_chunk_ids)),
                    cited_claim_ids=tuple(dict.fromkeys(df.cited_claim_ids)),
                    citations=val_citations,
                    financial_status=df.financial_status,
                    policy_status=df.policy_status,
                    qualifications=tuple(
                        dict.fromkeys(_sanitize_output_text(q) for q in df.qualifications if q.strip())
                    ),
                )
            )

        retained_recs: list[ValidatedRecommendation] = []
        rejected_recs = 0
        for dr in draft.recommendations:
            if non_synth_proposed:
                rejected_recs += 1
                violations.append("recommendation_forbidden_under_non_synthesis_status")
                rejected_ref_tokens.add(dr.recommendation_id)
                continue
            ok, reason, val_citations, _, _ = self._validate_item_grounding(
                item_id=dr.recommendation_id,
                is_recommendation=True,
                assertion_kind=AssertionKind.QUALIFIED_OBSERVATION
                if elig == ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY
                else AssertionKind.AFFIRMATIVE_GROUNDED,
                cited_ev_ids=dr.cited_evidence_ids,
                cited_chk_ids=dr.cited_chunk_ids,
                cited_clm_ids=dr.cited_claim_ids,
                draft_citations=(),
                financial_status=dr.financial_status,
                policy_status=dr.policy_status,
                ev_by_id=ev_by_id,
                chk_by_id=chk_by_id,
                clm_by_id=clm_by_id,
                src_titles=src_titles,
                redacted_ev_ids=redacted_ev_ids,
                redacted_chk_ids=redacted_chk_ids,
                quarantined_chk_ids=quarantined_chk_ids,
                excluded_ev_ids=excluded_ev_ids,
                chunk_fallback_mode=chunk_fallback_mode,
                has_funds_edge=has_funds_edge,
                has_policy_edge=has_policy_edge,
                eligibility=elig,
            )
            if not ok:
                rejected_recs += 1
                violations.append(reason)
                rejected_ref_tokens.add(dr.recommendation_id)
                for rid in dr.cited_evidence_ids:
                    if rid not in ev_by_id:
                        rejected_ref_tokens.add(rid)
                continue

            retained_recs.append(
                ValidatedRecommendation(
                    recommendation_id=dr.recommendation_id,
                    action=_sanitize_output_text(dr.action),
                    rationale=_sanitize_output_text(dr.rationale),
                    cited_evidence_ids=tuple(dict.fromkeys(dr.cited_evidence_ids)),
                    cited_chunk_ids=tuple(dict.fromkeys(dr.cited_chunk_ids)),
                    cited_claim_ids=tuple(dict.fromkeys(dr.cited_claim_ids)),
                    citations=val_citations,
                    financial_status=dr.financial_status,
                    policy_status=dr.policy_status,
                    prerequisites_or_qualifications=tuple(
                        dict.fromkeys(
                            _sanitize_output_text(p)
                            for p in dr.prerequisites_or_qualifications
                            if p.strip()
                        )
                    ),
                )
            )

        # P4: text-only observation without claim polarity caps output at QUALIFIED_SYNTHESIS
        if used_text_only_obs and target_status == AgentResponseStatus.GROUNDED_SYNTHESIS:
            target_status = AgentResponseStatus.QUALIFIED_SYNTHESIS
            status_downgraded = True
            warnings.append("status_downgraded_to_qualified_due_to_unlinked_text_observation")

        # 3. Validate draft conflicts & information gaps while preserving upstream gaps (P6)
        merged_gaps = list(_build_default_gaps(agent_input))
        seen_gap_keys = {(g.gap_type, g.description) for g in merged_gaps}
        for dg in draft.information_gaps:
            if any(tok and tok in dg.description for tok in rejected_ref_tokens):
                violations.append("gap_references_rejected_or_invalid_id")
                continue
            clean_desc = _sanitize_output_text(dg.description)
            key = (dg.gap_type, clean_desc)
            if key not in seen_gap_keys:
                seen_gap_keys.add(key)
                merged_gaps.append(
                    ValidatedInformationGap(
                        gap_type=dg.gap_type,
                        description=clean_desc,
                        related_requirement=_sanitize_output_text(dg.related_requirement)
                        if dg.related_requirement
                        else None,
                    )
                )

        val_conflicts: list[ValidatedConflictNote] = []
        for dc in draft.conflicts:
            bad_cids = [cid for cid in dc.conflicting_claim_ids if cid not in clm_by_id]
            bad_eids = [eid for eid in dc.conflicting_evidence_ids if eid not in ev_by_id or eid in excluded_ev_ids]
            if bad_cids or bad_eids:
                violations.append("invalid_conflict_reference")
                continue
            if any(tok and tok in dc.summary for tok in rejected_ref_tokens):
                violations.append("conflict_summary_references_rejected_id")
                continue
            val_conflicts.append(
                ValidatedConflictNote(
                    topic=_sanitize_output_text(dc.topic),
                    conflicting_claim_ids=tuple(dict.fromkeys(dc.conflicting_claim_ids)),
                    conflicting_evidence_ids=tuple(dict.fromkeys(dc.conflicting_evidence_ids)),
                    summary=_sanitize_output_text(dc.summary),
                )
            )

        if strict_reject_on_violation and violations:
            raise AgentOutputValidationError(
                f"Output validation detected {len(violations)} contract violation(s): {violations}",
                code="STRICT_OUTPUT_VALIDATION_FAILED",
                details={"violations": violations},
            )

        # 4. Enforce non-empty synthesis invariant & qualification propagation
        if target_status in (
            AgentResponseStatus.GROUNDED_SYNTHESIS,
            AgentResponseStatus.QUALIFIED_SYNTHESIS,
        ) and not retained_findings and not retained_recs:
            target_status = AgentResponseStatus.INSUFFICIENT_EVIDENCE
            status_downgraded = True
            violations.append("all_synthesis_content_rejected_downgraded_to_insufficient")
            insufficient_gap = ValidatedInformationGap(
                gap_type=GapType.INSUFFICIENT_EVIDENCE,
                description="All proposed synthesis findings/recommendations failed deterministic provenance or grounding validation.",
            )
            if (insufficient_gap.gap_type, insufficient_gap.description) not in seen_gap_keys:
                merged_gaps.append(insufficient_gap)

        qualifications_list: list[str] = [
            _sanitize_output_text(q)
            for q in draft.qualifications
            if q.strip() and not any(tok and tok in q for tok in rejected_ref_tokens)
        ]
        if used_text_only_obs:
            qualifications_list.append(
                "Includes source-text observation(s) without extracted claim-polarity links; treat as qualified observation only."
            )
        if (
            target_status == AgentResponseStatus.QUALIFIED_SYNTHESIS
            or elig == ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY
            or status_downgraded
        ):
            for reason in agent_input.eligibility_decision.downgrade_reasons:
                clean_r = _sanitize_output_text(reason)
                if clean_r and clean_r not in qualifications_list:
                    qualifications_list.append(clean_r)
            if agent_input.model_visible_context.omitted_evidence_notice:
                clean_om = _sanitize_output_text(agent_input.model_visible_context.omitted_evidence_notice)
                if clean_om not in qualifications_list:
                    qualifications_list.append(clean_om)
            if target_status == AgentResponseStatus.QUALIFIED_SYNTHESIS and not qualifications_list:
                qualifications_list.append(
                    "Qualified synthesis required by upstream GraphRAG input applicability constraints."
                )

        # P6: Replace untrusted summary whenever partial/full rejection or downgrade happened
        clean_draft_summary = _sanitize_output_text(draft.summary)
        discarded_draft_summary: str | None = None
        if rejected_findings > 0 or rejected_recs > 0 or status_downgraded:
            discarded_draft_summary = clean_draft_summary
            clean_summary = _build_conservative_retained_summary(
                target_status=target_status,
                retained_findings=retained_findings,
                retained_recs=retained_recs,
                rejected_count=rejected_findings + rejected_recs,
            )
        else:
            clean_summary = clean_draft_summary

        return CanonicalAgentOutput(
            contract_version=AGENT_OUTPUT_CONTRACT_VERSION,
            request_id=agent_input.request.request_id,
            input_contract_version=agent_input.request.contract_version,
            specialist_role=agent_input.request.specialist_role,
            query=_sanitize_output_text(agent_input.request.query),
            input_eligibility=elig,
            response_status=target_status,
            summary=clean_summary,
            findings=tuple(retained_findings),
            recommendations=tuple(retained_recs),
            qualifications=tuple(dict.fromkeys(qualifications_list)),
            information_gaps=tuple(merged_gaps),
            conflicts=tuple(val_conflicts),
            uncalibrated_confidence=UncalibratedModelConfidence(
                raw_score=draft.model_confidence,
                calibration_status="uncalibrated_llm_self_report",
                is_calibrated_probability=False,
                rationale=_sanitize_output_text(draft.confidence_rationale)
                if draft.confidence_rationale
                else None,
            ),
            validation_metadata=OutputValidationMetadata(
                validator_version=AGENT_OUTPUT_CONTRACT_VERSION,
                validated_against_input_contract=agent_input.request.contract_version,
                constructed_via_validator=True,
                deterministic_validator_passed=(len(violations) == 0),
                semantic_entailment_verified=False,
                symbolic_verification_completed=False,
                domain_validated=False,
                status_downgraded=status_downgraded,
                original_proposed_status=draft.proposed_status if status_downgraded or violations else None,
                violations_detected=tuple(dict.fromkeys(violations)),
                validation_warnings=tuple(dict.fromkeys(warnings)),
                retained_finding_count=len(retained_findings),
                rejected_finding_count=rejected_findings,
                retained_recommendation_count=len(retained_recs),
                rejected_recommendation_count=rejected_recs,
                provider_verification=provider_verif,
            ),
            operational_limitations=agent_input.operational_limitations,
            internal_diagnostics=_sanitize_output_structure(
                {
                    "mode": "validated_draft_output",
                    "violations_detected": list(dict.fromkeys(violations)),
                    "rejected_finding_count": rejected_findings,
                    "rejected_recommendation_count": rejected_recs,
                    **(
                        {"untrusted_draft_summary_discarded": discarded_draft_summary}
                        if discarded_draft_summary is not None
                        else {}
                    ),
                }
            ),
        )

    @staticmethod
    def _validate_item_grounding(
        *,
        item_id: str,
        is_recommendation: bool,
        assertion_kind: AssertionKind,
        cited_ev_ids: Sequence[str],
        cited_chk_ids: Sequence[str],
        cited_clm_ids: Sequence[str],
        draft_citations: Sequence[Any],
        financial_status: FinancialAssertionStatus,
        policy_status: PolicyAssertionStatus,
        ev_by_id: Mapping[str, AgentEvidenceRecord],
        chk_by_id: Mapping[str, AgentChunkRecord],
        clm_by_id: Mapping[str, AgentClaimRecord],
        src_titles: Mapping[str, str | None],
        redacted_ev_ids: set[str],
        redacted_chk_ids: set[str],
        quarantined_chk_ids: set[str],
        excluded_ev_ids: set[str],
        chunk_fallback_mode: bool,
        has_funds_edge: bool,
        has_policy_edge: bool,
        eligibility: ReasoningEligibility,
    ) -> tuple[bool, str, tuple[ValidatedSourceCitation, ...], AssertionKind, str | None]:
        # 1. All referenced IDs must exist in model-visible CanonicalAgentInput & not be excluded
        for eid in cited_ev_ids:
            if eid in excluded_ev_ids or eid not in ev_by_id:
                return False, f"excluded_or_hallucinated_evidence_id:{item_id}", (), assertion_kind, None
        for cid in cited_chk_ids:
            if cid in quarantined_chk_ids or cid not in chk_by_id:
                return False, f"quarantined_or_hallucinated_chunk_id:{item_id}", (), assertion_kind, None
        for clid in cited_clm_ids:
            if clid not in clm_by_id:
                return False, f"hallucinated_claim_id:{item_id}", (), assertion_kind, None

        effective_ev_ids = list(
            dict.fromkeys(
                [*cited_ev_ids, *(c.evidence_id for c in draft_citations if c.evidence_id)]
            )
        )
        for eid in effective_ev_ids:
            if eid in excluded_ev_ids or eid not in ev_by_id:
                return False, f"excluded_or_hallucinated_evidence_id:{item_id}", (), assertion_kind, None

        # P2: Verify top-level cited_chunk_ids align with cited_evidence_ids when both provided
        if cited_chk_ids and cited_ev_ids and not chunk_fallback_mode:
            for cid in cited_chk_ids:
                chk_doc = chk_by_id[cid].document_id
                matches_ev = False
                for eid in cited_ev_ids:
                    ev_rec = ev_by_id[eid]
                    if ev_rec.chunk_id is not None:
                        if ev_rec.chunk_id == cid:
                            matches_ev = True
                            break
                    elif ev_rec.document_id is None or ev_rec.document_id == chk_doc:
                        matches_ev = True
                        break
                if not matches_ev:
                    return False, f"conflicting_finding_chunk_reference:{item_id}", (), assertion_kind, None

        # 2. Validate explicit DraftSourceCitations, consistency (P2) & quotations (P3)
        validated_cits: list[ValidatedSourceCitation] = []
        for cit in draft_citations:
            c_eid = cit.evidence_id
            c_cid = cit.chunk_id
            c_did = cit.document_id
            if c_eid is not None and (c_eid in excluded_ev_ids or c_eid not in ev_by_id):
                return False, f"citation_invalid_evidence_id:{item_id}", (), assertion_kind, None
            if cited_ev_ids and c_eid is not None and c_eid not in cited_ev_ids:
                return False, f"unrelated_citation_evidence_anchor:{item_id}", (), assertion_kind, None
            if c_cid is not None and (c_cid in quarantined_chk_ids or c_cid not in chk_by_id):
                return False, f"citation_invalid_chunk_id:{item_id}", (), assertion_kind, None
            if not (c_eid or c_cid):
                return False, f"citation_missing_evidence_or_chunk_anchor:{item_id}", (), assertion_kind, None

            canonical_page = None
            canonical_doc_id = c_did
            anchor_text = ""
            anchor_is_redacted = False

            if c_eid is not None:
                ev_rec = ev_by_id[c_eid]
                canonical_page = ev_rec.page
                anchor_text = ev_rec.text
                anchor_is_redacted = c_eid in redacted_ev_ids
                if c_cid is not None:
                    chk_rec = chk_by_id[c_cid]
                    if ev_rec.chunk_id is not None and c_cid != ev_rec.chunk_id:
                        return False, f"conflicting_citation_chunk:{item_id}", (), assertion_kind, None
                    if ev_rec.chunk_id is None and ev_rec.document_id is not None and chk_rec.document_id != ev_rec.document_id:
                        return False, f"conflicting_citation_chunk:{item_id}", (), assertion_kind, None
                else:
                    c_cid = ev_rec.chunk_id

                if c_did is not None:
                    if ev_rec.document_id is None:
                        return False, f"unverified_citation_document:{item_id}", (), assertion_kind, None
                    if c_did != ev_rec.document_id:
                        return False, f"conflicting_citation_document:{item_id}", (), assertion_kind, None
                canonical_doc_id = ev_rec.document_id
            elif c_cid is not None:
                chk_rec = chk_by_id[c_cid]
                canonical_page = chk_rec.page
                anchor_text = chk_rec.text
                anchor_is_redacted = c_cid in redacted_chk_ids
                if c_did is not None and c_did != chk_rec.document_id:
                    return False, f"conflicting_citation_document:{item_id}", (), assertion_kind, None
                canonical_doc_id = chk_rec.document_id

            if canonical_page is None:
                return False, f"citation_unresolved_page:{item_id}", (), assertion_kind, None

            if cit.page_number is not None:
                if canonical_page.page_status != PageStatus.KNOWN or cit.page_number != canonical_page.page_number:
                    return False, f"fabricated_or_mismatched_page_number:{item_id}", (), assertion_kind, None

            verified_quote: str | None = None
            quote_mode = "not_supplied"
            if cit.quote_reference is not None:
                q_ref = cit.quote_reference
                if not q_ref.strip():
                    return False, f"empty_quote_reference:{item_id}", (), assertion_kind, None
                if anchor_is_redacted:
                    sanitized_anchor = _sanitize_diagnostic_text(anchor_text)
                    if q_ref in sanitized_anchor:
                        verified_quote = q_ref
                        quote_mode = "redacted_model_visible"
                    else:
                        return False, f"fabricated_or_unverified_quote:{item_id}", (), assertion_kind, None
                else:
                    if q_ref in anchor_text:
                        verified_quote = q_ref
                        quote_mode = "exact_verbatim_source"
                    else:
                        return False, f"fabricated_or_unverified_quote:{item_id}", (), assertion_kind, None

            validated_cits.append(
                ValidatedSourceCitation(
                    evidence_id=c_eid,
                    chunk_id=c_cid,
                    document_id=canonical_doc_id,
                    page=canonical_page,
                    source_title=src_titles.get(canonical_doc_id or ""),
                    provenance_verified_against_input=True,
                    verified_quote_reference=verified_quote,
                    quote_verification_mode=quote_mode,
                )
            )

        # Auto-materialize verified citations from cited_evidence_ids / cited_chunk_ids when citations list omitted
        if not validated_cits:
            for eid in cited_ev_ids:
                ev_rec = ev_by_id[eid]
                validated_cits.append(
                    ValidatedSourceCitation(
                        evidence_id=eid,
                        chunk_id=ev_rec.chunk_id,
                        document_id=ev_rec.document_id,
                        page=ev_rec.page,
                        source_title=ev_rec.source_title or src_titles.get(ev_rec.document_id or ""),
                        provenance_verified_against_input=True,
                    )
                )
            if not validated_cits and chunk_fallback_mode:
                for cid in cited_chk_ids:
                    chk_rec = chk_by_id[cid]
                    validated_cits.append(
                        ValidatedSourceCitation(
                            evidence_id=None,
                            chunk_id=cid,
                            document_id=chk_rec.document_id,
                            page=chk_rec.page,
                            source_title=chk_rec.source_title or src_titles.get(chk_rec.document_id),
                            provenance_verified_against_input=True,
                        )
                    )

        # Require actual citation grounding for recommendations and non-gap findings
        has_grounding_refs = bool(cited_ev_ids or cited_clm_ids or (chunk_fallback_mode and cited_chk_ids) or validated_cits)
        if (is_recommendation or assertion_kind != AssertionKind.UNVERIFIED_GAP_NOTE) and not has_grounding_refs:
            return False, f"ungrounded_missing_citation:{item_id}", (), assertion_kind, None

        # P1: Claim-evidence association consistency & pair-level polarity check
        if cited_clm_ids and effective_ev_ids:
            eff_ev_set = set(effective_ev_ids)
            for clid in cited_clm_ids:
                clm = clm_by_id[clid]
                if not (eff_ev_set & set(clm.evidence_ids)):
                    return False, f"unlinked_claim_evidence_association:{item_id}", (), assertion_kind, None
            for eid in effective_ev_ids:
                if not any(eid in clm_by_id[clid].evidence_ids for clid in cited_clm_ids):
                    return False, f"unrelated_evidence_cited_for_claim:{item_id}", (), assertion_kind, None

        # 3. Claim polarity & ClaimAssertionPermission enforcement (P1 & P4)
        effective_kind = assertion_kind
        item_warning: str | None = None
        if eligibility == ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY and effective_kind == AssertionKind.AFFIRMATIVE_GROUNDED:
            effective_kind = AssertionKind.QUALIFIED_OBSERVATION

        is_affirmative = is_recommendation or effective_kind in (
            AssertionKind.AFFIRMATIVE_GROUNDED,
            AssertionKind.QUALIFIED_OBSERVATION,
        )
        if is_affirmative:
            for clid in cited_clm_ids:
                clm = clm_by_id[clid]
                if clm.assertion_permission == ClaimAssertionPermission.NEGATIVE_REFUTABLE_ONLY:
                    return False, f"affirming_contradicted_claim:{item_id}", (), assertion_kind, None
                if clm.assertion_permission in (
                    ClaimAssertionPermission.CONFLICTED_PRESERVE_BOTH,
                    ClaimAssertionPermission.UNASSERTABLE_INSUFFICIENT,
                ):
                    return False, f"affirming_unassertable_or_conflicted_claim:{item_id}", (), assertion_kind, None
                if effective_ev_ids:
                    linked_pols = [
                        clm.evidence_polarities[eid]
                        for eid in effective_ev_ids
                        if eid in clm.evidence_polarities
                    ]
                    if EvidencePolarity.SUPPORTS not in linked_pols:
                        return False, f"affirming_without_linked_supporting_polarity:{item_id}", (), assertion_kind, None

            if not cited_clm_ids and effective_ev_ids:
                all_pols = [
                    pol
                    for eid in effective_ev_ids
                    for pol in ev_by_id[eid].claim_polarities.values()
                ]
                if all_pols:
                    if EvidencePolarity.SUPPORTS not in all_pols:
                        return False, f"affirming_without_supporting_polarity:{item_id}", (), assertion_kind, None
                else:
                    # P4: Missing claim-specific polarity links cannot authorize AFFIRMATIVE_GROUNDED or recommendations
                    if is_recommendation or effective_kind == AssertionKind.AFFIRMATIVE_GROUNDED:
                        return False, f"missing_claim_polarity_for_grounded_assertion:{item_id}", (), assertion_kind, None
                    item_warning = f"unlinked_source_text_observation_requires_qualification:{item_id}"

        elif effective_kind == AssertionKind.NEGATIVE_REFUTATION:
            if cited_clm_ids and effective_ev_ids:
                has_neg_pair = any(
                    clm_by_id[clid].evidence_polarities.get(eid) == EvidencePolarity.CONTRADICTS
                    for clid in cited_clm_ids
                    for eid in effective_ev_ids
                )
                if not has_neg_pair:
                    return False, f"negative_refutation_without_contradicting_polarity:{item_id}", (), assertion_kind, None
            else:
                clm_pols = [
                    lnk.polarity
                    for clid in cited_clm_ids
                    for lnk in clm_by_id[clid].evidence_links
                ]
                ev_pols = [
                    pol
                    for eid in effective_ev_ids
                    for pol in ev_by_id[eid].claim_polarities.values()
                ]
                if EvidencePolarity.CONTRADICTS not in clm_pols and EvidencePolarity.CONTRADICTS not in ev_pols:
                    return False, f"negative_refutation_without_contradicting_polarity:{item_id}", (), assertion_kind, None

        # 4. Phase J Financial & Policy Guardrails with clause-level negation/conditional handling (P5)
        cited_texts = [ev_by_id[eid].text for eid in effective_ev_ids] + [
            clm_by_id[clid].statement for clid in cited_clm_ids
        ]
        if chunk_fallback_mode:
            cited_texts.extend(chk_by_id[cid].text for cid in cited_chk_ids)
        combined_text = " . ".join(cited_texts)

        if financial_status == FinancialAssertionStatus.VERIFIED_APPROVED:
            if not effective_ev_ids and not cited_clm_ids and has_funds_edge:
                return False, f"unverified_financial_approval_from_funds_edge:{item_id}", (), assertion_kind, None
            if not _has_unnegated_financial_approval(combined_text):
                return False, f"unverified_financial_approval_claim:{item_id}", (), assertion_kind, None

        if policy_status == PolicyAssertionStatus.VERIFIED_COMPLIANT:
            if not effective_ev_ids and not cited_clm_ids and has_policy_edge:
                return False, f"unverified_policy_compliance_from_policy_edge:{item_id}", (), assertion_kind, None
            if not _has_unnegated_policy_compliance(combined_text):
                return False, f"unverified_policy_compliance_claim:{item_id}", (), assertion_kind, None

        return True, "", tuple(validated_cits), effective_kind, item_warning


def validate_agent_output(
    agent_input: CanonicalAgentInput,
    draft_or_result: SpecialistDraftOutput | StructuredGenerationResult[SpecialistDraftOutput] | Mapping[str, Any],
    *,
    strict_reject_on_violation: bool = False,
) -> CanonicalAgentOutput:
    """Convenience function delegating to ``AgentOutputValidator().validate(...)``."""
    return AgentOutputValidator().validate(
        agent_input,
        draft_or_result,
        strict_reject_on_violation=strict_reject_on_violation,
    )
