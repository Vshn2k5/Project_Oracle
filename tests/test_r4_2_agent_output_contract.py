"""
Comprehensive Regression & Traceability Suite for Project Oracle R4.2:
Canonical Specialist Agent Output Contract, Evidence-Bound Validation,
and R4.1 Input-Contract Prerequisites (AGOUT-T01 through AGOUT-T48).

Zero live LLM requests, zero live Neo4j writes.
"""

from __future__ import annotations

import json
import threading
from typing import Any

import pytest
from pydantic import ValidationError

from src.agents import (
    AGENT_OUTPUT_CONTRACT_VERSION,
    AgentOutputValidationError,
    AgentOutputValidator,
    AgentResponseStatus,
    AssertionKind,
    CanonicalAgentInput,
    CanonicalAgentOutput,
    ClaimAssertionPermission,
    DraftConflictNote,
    DraftFinding,
    DraftInformationGap,
    DraftRecommendation,
    DraftSourceCitation,
    EvidencePolarity,
    FinancialAssertionStatus,
    GapType,
    PageStatus,
    PolicyAssertionStatus,
    ReasoningEligibility,
    ReasoningEligibilityDecision,
    SpecialistDraftOutput,
    SpecialistRole,
    UncalibratedModelConfidence,
    adapt_retrieval_to_agent_input,
    build_deterministic_abstention_output,
    build_inference_failure_output,
    validate_agent_output,
)
from src.extraction.llm import LLMProviderError, OpenAICompatibleLLMProvider
from src.models import AgentResult, Recommendation
from src.models.retrieval import RetrievedChunk, RetrievedContext


# ---------------------------------------------------------------------------
# Controlled Offline Fixtures
# ---------------------------------------------------------------------------


def _make_retrieval_context(
    *,
    query: str = "What flood drainage funding and policy rules apply to Ward 12 in FY 2024-25?",
    page_number: int = 4,
    coverage_status: str = "adequate",
    readiness: str = "ready_for_synthesis",
    exec_status: str = "completed",
    ret_status: str = "success",
    rec_status: str = "success",
    component_degraded: bool = False,
    potential_conflict: bool = False,
    ambiguity_preserved: bool = False,
    missing_requirements: list[str] | None = None,
    req_assessments: list[dict[str, Any]] | None = None,
    claims: list[dict[str, Any]] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    relationships: list[dict[str, Any]] | None = None,
    source_path: str = r"D:\Project_new\private_docs\Kochi_Drainage_Plan.pdf",
) -> RetrievedContext:
    default_ev_text = (
        "Ward 12 canal rehabilitation allocation of Rs 15 crore was approved in FY 2024-25 "
        "and is CRZ compliant with clearance granted."
    )
    chunk = RetrievedChunk(
        chunk_id="CHK-1",
        text=default_ev_text,
        page_number=page_number,
        document_id="DOC-1",
        source_path=source_path,
        source_title="Municipal Flood Preparedness Plan",
        source_origin="official_municipal_pdf",
        vector_score_raw=0.86,
        keyword_score_raw=2.1,
        graph_score_raw=0.8,
        vector_score_normalized=0.86,
        keyword_score_normalized=0.75,
        graph_score_normalized=0.8,
        final_score=0.81,
        retrieval_sources=("vector", "keyword", "graph"),
        entity_ids=("ENT-WARD12", "ENT-PROJ1"),
    )
    default_ev = [
        {
            "id": "EV-1",
            "text": default_ev_text,
            "chunk_id": "CHK-1",
            "document_id": "DOC-1",
            "source_title": "Municipal Flood Preparedness Plan",
            "page_number": page_number,
            "claim_ids": ["CLM-1"],
            "claim_links": [{"claim_id": "CLM-1", "supports": True, "polarity": "supports"}],
        }
    ]
    default_clm = [
        {
            "id": "CLM-1",
            "statement": "Ward 12 canal rehabilitation received approved FY 2024-25 funding and CRZ clearance.",
            "confidence": 0.91,
            "subject_entity_id": "ENT-PROJ1",
            "source_chunk_id": "CHK-1",
            "document_id": "DOC-1",
            "page_number": page_number,
            "evidence_ids": ["EV-1"],
            "evidence_links": [{"evidence_id": "EV-1", "supports": True, "polarity": "supports"}],
            "evidence_polarities": {"EV-1": "supports"},
        }
    ]
    default_reqs = [
        {
            "dimension": "geographic_scope",
            "requirement": "Ward 12",
            "mandatory": True,
            "status": "covered",
            "reason": "Matched Ward 12.",
            "supporting_evidence_ids": ["EV-1"],
            "supporting_chunk_ids": ["CHK-1"],
        }
    ]
    return RetrievedContext(
        query=query,
        chunks=(chunk,),
        entities=(
            {"id": "ENT-WARD12", "label": "Zone", "name": "Ward 12", "source_chunk_id": "CHK-1"},
            {"id": "ENT-PROJ1", "label": "Project", "name": "Canal Rehab", "source_chunk_id": "CHK-1"},
        ),
        relationships=tuple(
            relationships
            if relationships is not None
            else [
                {
                    "type": "FUNDS",
                    "source_id": "ENT-BUD",
                    "target_id": "ENT-PROJ1",
                    "description": "Budget linkage",
                    "source_chunk_id": "CHK-1",
                },
                {
                    "type": "REGULATES",
                    "source_id": "ENT-CRZ",
                    "target_id": "ENT-PROJ1",
                    "description": "CRZ rule",
                    "source_chunk_id": "CHK-1",
                },
            ]
        ),
        claims=tuple(default_clm if claims is None else claims),
        evidence=tuple(default_ev if evidence is None else evidence),
        sources=(
            {
                "document_id": "DOC-1",
                "title": "Municipal Flood Preparedness Plan",
                "document_type": "municipal_plan",
                "publication_date": "2024-06-01",
                "jurisdiction": "Kochi Municipal Corporation",
            },
        ),
        retrieval_status=ret_status,
        evidence_coverage={
            "contract_version": "r1.3_evidence_coverage_v1",
            "coverage_status": coverage_status,
            "conclusion_readiness": readiness,
            "retrieval_execution_status": exec_status,
            "recommended_retrieval_status": rec_status,
            "evidence_basis": "chunks_claims_and_evidence",
            "applicability_summary": "Controlled applicability summary.",
            "requirement_assessments": default_reqs if req_assessments is None else req_assessments,
            "missing_requirements": missing_requirements or [],
            "potential_conflict_detected": potential_conflict,
            "ambiguity_preserved": ambiguity_preserved,
            "component_degraded": component_degraded,
        },
        context_metadata={"quarantined_chunk_ids": [], "omitted_evidence_ids": []},
    )


class _ScriptedOpenAIServer:
    """Thread-safe offline OpenAI-compatible HTTP transport double."""

    def __init__(self, chat_responses: list[tuple[int, Any]]) -> None:
        self.chat_responses = list(chat_responses)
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
            return 200, json.dumps({"data": [{"id": "qwen3.5-9b", "max_model_len": 4096}]})
        if url.endswith("/tokenize"):
            return 200, json.dumps({"count": 64, "max_model_len": 4096})
        if url.endswith("/chat/completions"):
            status, body = self.chat_responses.pop(0)
            return status, body if isinstance(body, str) else json.dumps(body)
        raise AssertionError(f"Unexpected URL: {url}")


def _ok_chat_body(content: str) -> tuple[int, dict[str, Any]]:
    return (
        200,
        {
            "model": "qwen3.5-9b",
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 64, "completion_tokens": 40, "total_tokens": 104},
        },
    )


# ---------------------------------------------------------------------------
# Phase 1 Tests: R4.1 Prerequisite Remediation P1–P7 (AGOUT-T01 to AGOUT-T08)
# ---------------------------------------------------------------------------


class TestR41PrerequisiteRemediations:
    """AGOUT-T01 through AGOUT-T08: verify bounded R4.1 fixes P1–P7."""

    def test_agout_t01_p1_mandatory_requirement_invalidated_after_quarantine(self) -> None:
        """P1: Quarantined/missing mandatory requirement backing downgrades to INSUFFICIENT_EVIDENCE."""
        ctx = _make_retrieval_context(
            evidence=[
                {
                    "id": "EV-Q",
                    "text": "Quarantined drainage claim.",
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "review_status": "quarantined",
                    "page_number": 4,
                    "claim_ids": ["CLM-Q"],
                },
                {
                    "id": "EV-OTHER",
                    "text": "Unrelated valid chunk note.",
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "page_number": 4,
                    "claim_ids": ["CLM-OTHER"],
                    "claim_links": [{"claim_id": "CLM-OTHER", "supports": True, "polarity": "supports"}],
                },
            ],
            claims=[
                {
                    "id": "CLM-Q",
                    "statement": "Quarantined budget figure.",
                    "evidence_ids": ["EV-Q"],
                    "evidence_links": [{"evidence_id": "EV-Q", "supports": True, "polarity": "supports"}],
                },
                {
                    "id": "CLM-OTHER",
                    "statement": "Valid note.",
                    "evidence_ids": ["EV-OTHER"],
                    "evidence_links": [{"evidence_id": "EV-OTHER", "supports": True, "polarity": "supports"}],
                },
            ],
            req_assessments=[
                {
                    "dimension": "budget",
                    "requirement": "Approved budget evidence",
                    "mandatory": True,
                    "status": "covered",
                    "supporting_evidence_ids": ["EV-Q"],
                    "supporting_chunk_ids": [],
                }
            ],
        )
        res = adapt_retrieval_to_agent_input(ctx, specialist_role="budget_prioritization")
        assert res.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE
        assert res.retrieval_assessment.effective_requirement_statuses["budget"] == "invalidated_after_filtering"
        assert "mandatory_requirement_support_invalidated" in res.eligibility_decision.downgrade_reasons

    def test_agout_t02_p2_chunk_text_fallback_and_empty_model_visible_guard(self) -> None:
        """P2: Chunk-only context serializes serialized_chunk_blocks; zero visible support downgrades."""
        ctx_chunk_only = _make_retrieval_context(
            coverage_status="adequate_with_qualifications",
            readiness="qualified_for_synthesis",
            claims=[],
            evidence=[],
        )
        res_ok = adapt_retrieval_to_agent_input(ctx_chunk_only, specialist_role="risk_analysis")
        assert res_ok.eligibility_decision.eligibility == ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY
        assert res_ok.model_visible_context.model_visible_support_count == 1
        assert res_ok.model_visible_context.model_visible_support_basis == "chunk_text_fallback"
        assert len(res_ok.model_visible_context.serialized_chunk_blocks) == 1

        res_tight = adapt_retrieval_to_agent_input(
            ctx_chunk_only,
            specialist_role="risk_analysis",
            max_evidence_tokens=2,
        )
        assert res_tight.model_visible_context.model_visible_support_count == 0
        assert res_tight.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE

    def test_agout_t03_p3_contradiction_only_claim_downgrades_grounded_synthesis(self) -> None:
        """P3: Contradiction-only evidence sets NEGATIVE_REFUTABLE_ONLY and never allows GROUNDED_SYNTHESIS."""
        ctx = _make_retrieval_context(
            evidence=[
                {
                    "id": "EV-NEG",
                    "text": "Audit confirms no funds were approved for Canal A.",
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "page_number": 4,
                    "claim_ids": ["CLM-NEG"],
                    "claim_links": [{"claim_id": "CLM-NEG", "supports": False, "polarity": "contradicts"}],
                }
            ],
            claims=[
                {
                    "id": "CLM-NEG",
                    "statement": "Canal A funding was approved.",
                    "evidence_ids": ["EV-NEG"],
                    "evidence_links": [{"evidence_id": "EV-NEG", "supports": False, "polarity": "contradicts"}],
                }
            ],
        )
        res = adapt_retrieval_to_agent_input(ctx, specialist_role="budget_prioritization")
        assert res.eligibility_decision.eligibility == ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY
        assert res.claims[0].assertion_permission == ClaimAssertionPermission.NEGATIVE_REFUTABLE_ONLY
        assert "negative_refutation_only_no_affirmative_support" in res.eligibility_decision.downgrade_reasons

    def test_agout_t04_p4_direct_model_contradiction_and_boolean_coverage_rejected(self) -> None:
        """P4: Contradictory ReasoningEligibilityDecision rejected; string boolean/empty reqs rejected."""
        with pytest.raises(ValidationError):
            ReasoningEligibilityDecision(
                eligibility=ReasoningEligibility.GROUNDED_SYNTHESIS,
                permits_grounded_synthesis=True,
                permits_qualified_synthesis=True,
                requires_explicit_qualification=False,
                diagnostic_only=True,
                status_contract_consistent=True,
                summary="contradictory",
            )

        ctx_empty_reqs = _make_retrieval_context(req_assessments=[])
        res_empty = adapt_retrieval_to_agent_input(ctx_empty_reqs, specialist_role="risk_analysis")
        assert res_empty.eligibility_decision.eligibility == ReasoningEligibility.CONTRACT_INCOMPATIBLE

        payload_str_bool = {
            "query": "Ward 12?",
            "retrieval_status": "success",
            "chunks": _make_retrieval_context().chunks,
            "entities": [],
            "relationships": [],
            "claims": _make_retrieval_context().claims,
            "evidence": _make_retrieval_context().evidence,
            "sources": _make_retrieval_context().sources,
            "evidence_coverage": {
                **_make_retrieval_context().evidence_coverage,
                "potential_conflict_detected": "false",
            },
        }
        res_bool = adapt_retrieval_to_agent_input(payload_str_bool, specialist_role="risk_analysis")
        assert res_bool.eligibility_decision.eligibility == ReasoningEligibility.CONTRACT_INCOMPATIBLE

    def test_agout_t05_p5_deep_runtime_immutability_and_isolated_copy(self) -> None:
        """P5: Nested dicts/lists inside CanonicalAgentInput raise TypeError on mutation and support JSON/copy."""
        res = adapt_retrieval_to_agent_input(_make_retrieval_context(), specialist_role="risk_analysis")
        with pytest.raises(TypeError):
            res.retrieval_assessment.component_statuses["vector"] = "MUTATED"  # type: ignore[index]
        with pytest.raises(TypeError):
            res.model_visible_context.claim_summaries[0]["claim_id"] = "MUTATED"  # type: ignore[index]
        with pytest.raises(AttributeError):
            res.internal_diagnostics["notes"].append("MUTATED")  # type: ignore[attr-defined]
        dumped = json.loads(res.model_dump_json())
        assert dumped["request"]["specialist_role"] == "risk_analysis"
        copied = res.isolated_copy()
        assert copied == res
        assert copied is not res

    def test_agout_t06_p6_order_independent_quarantine_and_source_conflict(self) -> None:
        """P6: Quarantine precedes clean arrival order; conflicting source duplicates excluded cleanly."""
        base = _make_retrieval_context()
        ev_pair = [
            {"id": "EV-X", "text": "Bad copy", "chunk_id": "CHK-1", "document_id": "DOC-1", "page_number": 4, "review_status": "quarantined"},
            {"id": "EV-X", "text": "Good copy", "chunk_id": "CHK-1", "document_id": "DOC-1", "page_number": 4},
        ]
        p_a = {
            "query": base.query,
            "retrieval_status": "success",
            "chunks": list(base.chunks),
            "entities": [],
            "relationships": [],
            "claims": [],
            "evidence": ev_pair,
            "sources": [
                {"document_id": "DOC-1", "title": "Title A"},
                {"document_id": "DOC-1", "title": "Title B CONFLICT"},
            ],
            "evidence_coverage": dict(base.evidence_coverage),
        }
        p_b = {**p_a, "evidence": list(reversed(ev_pair))}
        res_a = adapt_retrieval_to_agent_input(p_a, specialist_role="risk_analysis")
        res_b = adapt_retrieval_to_agent_input(p_b, specialist_role="risk_analysis")
        assert res_a.evidence == ()
        assert res_b.evidence == ()
        assert res_a.sources == ()
        assert "conflicting_duplicate_identity" in res_a.eligibility_decision.downgrade_reasons

    def test_agout_t07_and_t08_p7_redaction_telemetry_and_full_token_estimate(self) -> None:
        """P7: Secret-redacted items are tracked without mutating original evidence; total tokens computed."""
        ctx = _make_retrieval_context(
            evidence=[
                {
                    "id": "EV-SEC",
                    "text": "Ward 12 allocation approved. Key: sk-proj-secret123456 token: Bearer abcdef12345.",
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "page_number": 4,
                    "claim_ids": ["CLM-1"],
                    "claim_links": [{"claim_id": "CLM-1", "supports": True, "polarity": "supports"}],
                }
            ],
            claims=[
                {
                    "id": "CLM-1",
                    "statement": "Ward 12 canal allocation approved.",
                    "evidence_ids": ["EV-SEC"],
                    "evidence_links": [{"evidence_id": "EV-SEC", "supports": True, "polarity": "supports"}],
                }
            ],
            req_assessments=[
                {
                    "dimension": "geographic_scope",
                    "requirement": "Ward 12",
                    "mandatory": True,
                    "status": "covered",
                    "supporting_evidence_ids": ["EV-SEC"],
                    "supporting_chunk_ids": ["CHK-1"],
                }
            ],
        )
        res = adapt_retrieval_to_agent_input(ctx, specialist_role="policy_compliance")
        assert "sk-proj-secret123456" in res.evidence[0].text
        assert "sk-proj-secret123456" not in res.model_visible_context.serialized_evidence_blocks[0]
        assert res.model_visible_context.redacted_evidence_ids == ("EV-SEC",)
        assert res.model_visible_context.estimated_total_model_visible_tokens >= res.resource_budget.estimated_tokens_used


# ---------------------------------------------------------------------------
# Phase 2 Tests: R4.2 Draft Schema, Provider Round-Trip & Validator (AGOUT-T09 to AGOUT-T48)
# ---------------------------------------------------------------------------


class TestR42ProviderAndSchemaCompatibility:
    """AGOUT-T09 through AGOUT-T15."""

    def test_agout_t09_to_t14_provider_structured_generation_and_validator_roundtrip(self) -> None:
        """Offline mocked OpenAICompatibleLLMProvider round-trip into validate_agent_output()."""
        agent_in = adapt_retrieval_to_agent_input(
            _make_retrieval_context(),
            specialist_role="budget_prioritization",
        )
        draft_json = json.dumps(
            {
                "proposed_status": "grounded_synthesis",
                "summary": "Ward 12 canal rehabilitation allocation of Rs 15 crore is approved for FY 2024-25.",
                "findings": [
                    {
                        "finding_id": "F-1",
                        "statement": "Allocation of Rs 15 crore for Ward 12 canal rehabilitation was approved in FY 2024-25.",
                        "assertion_kind": "affirmative_grounded",
                        "cited_evidence_ids": ["EV-1"],
                        "cited_chunk_ids": ["CHK-1"],
                        "cited_claim_ids": ["CLM-1"],
                        "citations": [
                            {
                                "evidence_id": "EV-1",
                                "chunk_id": "CHK-1",
                                "document_id": "DOC-1",
                                "page_number": 4,
                            }
                        ],
                        "financial_status": "verified_approved",
                        "policy_status": "verified_compliant",
                        "qualifications": [],
                    }
                ],
                "recommendations": [
                    {
                        "recommendation_id": "REC-1",
                        "action": "Proceed with Ward 12 canal rehabilitation execution.",
                        "rationale": "Both approved FY 2024-25 allocation and CRZ clearance are verified in EV-1.",
                        "cited_evidence_ids": ["EV-1"],
                        "cited_chunk_ids": ["CHK-1"],
                        "cited_claim_ids": ["CLM-1"],
                        "financial_status": "verified_approved",
                        "policy_status": "verified_compliant",
                        "prerequisites_or_qualifications": [],
                    }
                ],
                "qualifications": [],
                "information_gaps": [],
                "conflicts": [],
                "model_confidence": 0.88,
                "confidence_rationale": "Direct match in EV-1 p.4.",
            }
        )
        server = _ScriptedOpenAIServer(chat_responses=[_ok_chat_body(draft_json)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://mock-vllm.local/v1",
            model_name="qwen3.5-9b",
            transport=server,
        )
        gen_result = provider.generate_structured(
            [{"role": "user", "content": "Analyze Ward 12 drainage budget."}],
            SpecialistDraftOutput,
            strict_validation=True,
        )
        assert gen_result.verification.schema_valid is True
        assert gen_result.verification.domain_validated is False

        output = validate_agent_output(agent_in, gen_result)
        assert isinstance(output, CanonicalAgentOutput)
        assert output.contract_version == AGENT_OUTPUT_CONTRACT_VERSION
        assert output.response_status == AgentResponseStatus.GROUNDED_SYNTHESIS
        assert len(output.findings) == 1
        assert len(output.recommendations) == 1
        assert output.findings[0].citations[0].page.page_number == 4
        assert output.uncalibrated_confidence.raw_score == pytest.approx(0.88)
        assert output.uncalibrated_confidence.is_calibrated_probability is False
        assert output.validation_metadata.semantic_entailment_verified is False
        assert output.validation_metadata.symbolic_verification_completed is False
        assert output.validation_metadata.domain_validated is False
        assert output.validation_metadata.provider_verification["schema_valid"] is True
        assert output.validation_metadata.provider_verification["provider_domain_validated"] is False

    def test_agout_t15_strict_draft_rejects_nan_bool_duplicate_keys_and_coercion(self) -> None:
        """Duplicate keys rejected by provider; NaN/Inf/bool/out-of-range rejected by SpecialistDraftOutput."""
        dup_json = (
            '{"proposed_status":"grounded_synthesis","proposed_status":"qualified_synthesis",'
            '"summary":"Test","findings":[],"recommendations":[],"qualifications":[],'
            '"information_gaps":[],"conflicts":[],"model_confidence":0.5}'
        )
        server = _ScriptedOpenAIServer(chat_responses=[_ok_chat_body(dup_json), _ok_chat_body(dup_json), _ok_chat_body(dup_json)])
        provider = OpenAICompatibleLLMProvider(
            base_url="http://mock-vllm.local/v1",
            model_name="qwen3.5-9b",
            max_retries=0,
            transport=server,
        )
        with pytest.raises(LLMProviderError):
            provider.generate_structured(
                [{"role": "user", "content": "Test"}],
                SpecialistDraftOutput,
                strict_validation=True,
            )

        with pytest.raises(ValidationError):
            SpecialistDraftOutput(proposed_status="grounded_synthesis", summary="Ok", model_confidence=float("nan"))
        with pytest.raises(ValidationError):
            SpecialistDraftOutput(proposed_status="grounded_synthesis", summary="Ok", model_confidence=1.5)
        with pytest.raises(ValidationError):
            SpecialistDraftOutput(proposed_status="grounded_synthesis", summary="Ok", model_confidence=True)  # type: ignore[arg-type]
        with pytest.raises(ValidationError):
            SpecialistDraftOutput(proposed_status="grounded_synthesis", summary="Ok", unexpected_extra="nope")  # type: ignore[call-arg]


class TestR42EligibilityCeilingAndAbstention:
    """AGOUT-T16 through AGOUT-T25."""

    @pytest.mark.parametrize("role", [r.value for r in SpecialistRole])
    def test_agout_t16_all_five_specialist_roles_supported(self, role: str) -> None:
        agent_in = adapt_retrieval_to_agent_input(_make_retrieval_context(), specialist_role=role)
        draft = SpecialistDraftOutput(
            proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
            summary="Validated summary.",
            findings=[
                DraftFinding(
                    finding_id="F-1",
                    statement="Supported claim.",
                    assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                    cited_evidence_ids=["EV-1"],
                    cited_claim_ids=["CLM-1"],
                )
            ],
        )
        out = validate_agent_output(agent_in, draft)
        assert out.specialist_role.value == role
        assert out.response_status == AgentResponseStatus.GROUNDED_SYNTHESIS

    @pytest.mark.parametrize(
        ("cov_kwargs", "expected_elig", "expected_status"),
        [
            ({"coverage_status": "partial", "readiness": "insufficient_do_not_conclude"}, ReasoningEligibility.INSUFFICIENT_EVIDENCE, AgentResponseStatus.INSUFFICIENT_EVIDENCE),
            ({"coverage_status": "conflicting_evidence", "readiness": "conflict_unresolved_do_not_conclude", "potential_conflict": True}, ReasoningEligibility.UNRESOLVED_CONFLICT, AgentResponseStatus.UNRESOLVED_CONFLICT),
            ({"coverage_status": "unavailable_database", "readiness": "service_degraded_do_not_conclude", "ret_status": "database_unavailable", "exec_status": "failed"}, ReasoningEligibility.SERVICE_DEGRADED, AgentResponseStatus.SERVICE_DEGRADED),
            ({"coverage_status": "adequate", "readiness": "ready_for_synthesis", "potential_conflict": True, "missing_requirements": ["budget"]}, ReasoningEligibility.CONTRACT_INCOMPATIBLE, AgentResponseStatus.CONTRACT_INCOMPATIBLE),
        ],
    )
    def test_agout_t17_to_t20_blocked_eligibilities_abstain_even_over_optimistic_draft(
        self,
        cov_kwargs: dict[str, Any],
        expected_elig: ReasoningEligibility,
        expected_status: AgentResponseStatus,
    ) -> None:
        agent_in = adapt_retrieval_to_agent_input(
            _make_retrieval_context(**cov_kwargs),
            specialist_role="risk_analysis",
        )
        assert agent_in.eligibility_decision.eligibility == expected_elig

        abst = build_deterministic_abstention_output(agent_in)
        assert abst.response_status == expected_status
        assert abst.recommendations == ()
        assert abst.findings == ()

        optimistic_draft = SpecialistDraftOutput(
            proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
            summary="LLM ignores abstention.",
            findings=[
                DraftFinding(
                    finding_id="F-BAD",
                    statement="Ignored ceiling.",
                    assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                    cited_evidence_ids=["EV-1"],
                )
            ],
            recommendations=[
                DraftRecommendation(
                    recommendation_id="R-BAD",
                    action="Spend budget",
                    rationale="Ignored ceiling.",
                    cited_evidence_ids=["EV-1"],
                )
            ],
        )
        enforced = validate_agent_output(agent_in, optimistic_draft)
        assert enforced.response_status == expected_status
        assert enforced.recommendations == ()
        assert enforced.findings == ()
        assert enforced.validation_metadata.status_downgraded is True
        assert "eligibility_ceiling_exceeded_forced_abstention" in enforced.validation_metadata.violations_detected

    def test_agout_t21_qualified_eligibility_downgrades_grounded_proposed_status(self) -> None:
        agent_in = adapt_retrieval_to_agent_input(
            _make_retrieval_context(
                coverage_status="adequate_with_qualifications",
                readiness="qualified_for_synthesis",
            ),
            specialist_role="infrastructure_planning",
        )
        assert agent_in.eligibility_decision.eligibility == ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY
        draft = SpecialistDraftOutput(
            proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
            summary="Qualified finding overstating certainty.",
            findings=[
                DraftFinding(
                    finding_id="F-1",
                    statement="Ward 12 canal rehab approved.",
                    assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                    cited_evidence_ids=["EV-1"],
                    cited_claim_ids=["CLM-1"],
                )
            ],
        )
        out = validate_agent_output(agent_in, draft)
        assert out.response_status == AgentResponseStatus.QUALIFIED_SYNTHESIS
        assert out.validation_metadata.status_downgraded is True
        assert out.findings[0].assertion_kind == AssertionKind.QUALIFIED_OBSERVATION
        assert "upstream_qualified_synthesis" in out.qualifications

    def test_agout_t22_and_t23_inference_failure_distinct_and_sanitized(self) -> None:
        agent_in = adapt_retrieval_to_agent_input(_make_retrieval_context(), specialist_role="mitigation_preparedness")
        out = build_inference_failure_output(
            agent_in,
            error_code="PROVIDER_TIMEOUT",
            error_message=r"Failed connecting with Bearer secret999 at D:\Project_new\secret\key.pem",
            provider_verification={"api_key": "sk-proj-badsecret99", "endpoint": "https://user:pass@vllm.local/v1"},
        )
        assert out.response_status == AgentResponseStatus.INFERENCE_FAILED
        assert out.recommendations == ()
        assert out.validation_metadata.deterministic_validator_passed is False
        dumped = json.dumps(out.model_dump(mode="json"))
        assert "secret999" not in dumped
        assert "sk-proj-badsecret99" not in dumped
        assert "D:\\Project_new" not in dumped
        assert "user:pass" not in dumped

    def test_agout_t24_and_t25_direct_output_model_enforces_invariants(self) -> None:
        with pytest.raises(ValidationError):
            UncalibratedModelConfidence(raw_score=0.9, is_calibrated_probability=True)

        agent_in = adapt_retrieval_to_agent_input(
            _make_retrieval_context(coverage_status="partial", readiness="insufficient_do_not_conclude"),
            specialist_role="risk_analysis",
        )
        with pytest.raises(ValidationError):
            CanonicalAgentOutput(
                request_id=agent_in.request.request_id,
                specialist_role=SpecialistRole.RISK_ANALYSIS,
                query=agent_in.request.query,
                input_eligibility=ReasoningEligibility.INSUFFICIENT_EVIDENCE,
                response_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Illegal bypass.",
                validation_metadata={
                    "validated_against_input_contract": agent_in.request.contract_version,
                    "deterministic_validator_passed": True,
                },
            )


class TestR42ProvenancePolarityAndSemanticGuardrails:
    """AGOUT-T26 through AGOUT-T42."""

    def test_agout_t26_to_t30_rejects_hallucinated_quarantined_omitted_and_fabricated_pages(self) -> None:
        base = _make_retrieval_context(page_number=-1)  # unknown sentinel -1 -> Page unknown
        agent_in = adapt_retrieval_to_agent_input(base, specialist_role="risk_analysis")
        assert agent_in.evidence[0].page.page_status == PageStatus.UNKNOWN_SENTINEL_INGESTION

        bad_findings = [
            DraftFinding(finding_id="F-HALL", statement="Ghost quote", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED, cited_evidence_ids=["EV-GHOST"]),
            DraftFinding(finding_id="F-MISS-CIT", statement="No citation at all", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED),
            DraftFinding(
                finding_id="F-FAB-PAGE",
                statement="Fabricated page 12 on sentinel -1",
                assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                cited_evidence_ids=["EV-1"],
                citations=[DraftSourceCitation(evidence_id="EV-1", page_number=12)],
            ),
            DraftFinding(
                finding_id="F-GOOD",
                statement="Grounded finding preserving unknown page",
                assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                cited_evidence_ids=["EV-1"],
                cited_claim_ids=["CLM-1"],
            ),
        ]
        out = validate_agent_output(
            agent_in,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Mixed validity draft.",
                findings=bad_findings,
            ),
        )
        assert [f.finding_id for f in out.findings] == ["F-GOOD"]
        assert out.validation_metadata.rejected_finding_count == 3
        assert out.findings[0].citations[0].page.citation_label == "Page unknown"
        assert out.findings[0].citations[0].page.page_number is None

    def test_agout_t31_and_t32_rejects_quarantined_and_budget_omitted_references(self) -> None:
        ctx = _make_retrieval_context(
            evidence=[
                {"id": "EV-MAND", "text": "Ward 12 canal work approved.", "chunk_id": "CHK-1", "document_id": "DOC-1", "page_number": 4, "claim_ids": ["CLM-1"], "claim_links": [{"claim_id": "CLM-1", "supports": True, "polarity": "supports"}]},
                {"id": "EV-OPT", "text": "Optional long historical appendix " + ("word " * 50), "chunk_id": "CHK-1", "document_id": "DOC-1", "page_number": 4, "claim_ids": ["CLM-2"], "claim_links": [{"claim_id": "CLM-2", "supports": True, "polarity": "supports"}]},
            ],
            claims=[
                {"id": "CLM-1", "statement": "Canal work approved.", "evidence_ids": ["EV-MAND"], "evidence_links": [{"evidence_id": "EV-MAND", "supports": True, "polarity": "supports"}]},
                {"id": "CLM-2", "statement": "Historical appendix.", "evidence_ids": ["EV-OPT"], "evidence_links": [{"evidence_id": "EV-OPT", "supports": True, "polarity": "supports"}]},
            ],
            req_assessments=[{"dimension": "geographic_scope", "requirement": "Ward 12", "mandatory": True, "status": "covered", "supporting_evidence_ids": ["EV-MAND"], "supporting_chunk_ids": ["CHK-1"]}],
        )
        agent_in = adapt_retrieval_to_agent_input(
            ctx,
            specialist_role="budget_prioritization",
            mandatory_evidence_ids=["EV-MAND"],
            max_evidence_tokens=45,
        )
        assert "EV-OPT" in agent_in.resource_budget.omitted_evidence_ids
        out = validate_agent_output(
            agent_in,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.QUALIFIED_SYNTHESIS,
                summary="Uses both EV-OPT and EV-MAND.",
                findings=[
                    DraftFinding(finding_id="F-OMIT", statement="Cites budget-omitted EV-OPT", assertion_kind=AssertionKind.QUALIFIED_OBSERVATION, cited_evidence_ids=["EV-OPT"]),
                    DraftFinding(finding_id="F-KEEP", statement="Cites retained EV-MAND", assertion_kind=AssertionKind.QUALIFIED_OBSERVATION, cited_evidence_ids=["EV-MAND"], cited_claim_ids=["CLM-1"]),
                ],
                qualifications=["Optional appendix omitted."],
            ),
        )
        assert [f.finding_id for f in out.findings] == ["F-KEEP"]
        assert out.validation_metadata.rejected_finding_count == 1
        assert "excluded_or_hallucinated_evidence_id:F-OMIT" in out.validation_metadata.violations_detected

    def test_agout_t33_to_t35_polarity_and_negative_refutation_enforcement(self) -> None:
        ctx = _make_retrieval_context(
            evidence=[
                {
                    "id": "EV-NEG",
                    "text": "Audit states canal expansion was NOT approved.",
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "page_number": 4,
                    "claim_ids": ["CLM-NEG"],
                    "claim_links": [{"claim_id": "CLM-NEG", "supports": False, "polarity": "contradicts"}],
                }
            ],
            claims=[
                {
                    "id": "CLM-NEG",
                    "statement": "Canal expansion was approved.",
                    "evidence_ids": ["EV-NEG"],
                    "evidence_links": [{"evidence_id": "EV-NEG", "supports": False, "polarity": "contradicts"}],
                }
            ],
            req_assessments=[{"dimension": "budget", "requirement": "Status", "mandatory": True, "status": "covered", "supporting_evidence_ids": ["EV-NEG"], "supporting_chunk_ids": ["CHK-1"]}],
        )
        agent_in = adapt_retrieval_to_agent_input(ctx, specialist_role="budget_prioritization")
        out = validate_agent_output(
            agent_in,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.QUALIFIED_SYNTHESIS,
                summary="Negative refutation confirmed; affirmative claim rejected.",
                findings=[
                    DraftFinding(finding_id="F-AFF-BAD", statement="Canal expansion approved.", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED, cited_evidence_ids=["EV-NEG"], cited_claim_ids=["CLM-NEG"]),
                    DraftFinding(finding_id="F-REF-OK", statement="Claim is contradicted by EV-NEG.", assertion_kind=AssertionKind.NEGATIVE_REFUTATION, cited_evidence_ids=["EV-NEG"], cited_claim_ids=["CLM-NEG"], financial_status=FinancialAssertionStatus.CONTRADICTED_OR_DISPUTED),
                ],
                qualifications=["Contradicting evidence only."],
            ),
        )
        assert [f.finding_id for f in out.findings] == ["F-REF-OK"]
        assert "affirming_contradicted_claim:F-AFF-BAD" in out.validation_metadata.violations_detected

    def test_agout_t36_to_t39_phase_j_financial_funds_and_policy_guardrails(self) -> None:
        """Bare FUNDS/REGULATES edges or proposed text cannot verify financial approval or compliance."""
        ctx = _make_retrieval_context(
            coverage_status="adequate_with_qualifications",
            readiness="qualified_for_synthesis",
            evidence=[
                {
                    "id": "EV-PROP",
                    "text": "Estimated cost Rs 20 crore proposed only; CRZ clearance pending clearance review.",
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "page_number": 7,
                    "claim_ids": ["CLM-PROP"],
                    "claim_links": [{"claim_id": "CLM-PROP", "supports": True, "polarity": "supports"}],
                }
            ],
            claims=[
                {
                    "id": "CLM-PROP",
                    "statement": "Rs 20 crore proposed project requires CRZ review.",
                    "evidence_ids": ["EV-PROP"],
                    "evidence_links": [{"evidence_id": "EV-PROP", "supports": True, "polarity": "supports"}],
                }
            ],
            req_assessments=[{"dimension": "scope", "requirement": "Scope", "mandatory": True, "status": "covered", "supporting_evidence_ids": ["EV-PROP"], "supporting_chunk_ids": ["CHK-1"]}],
        )
        agent_in = adapt_retrieval_to_agent_input(ctx, specialist_role="policy_compliance")
        out = validate_agent_output(
            agent_in,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.QUALIFIED_SYNTHESIS,
                summary="Rejected unverified approval and compliance claims.",
                findings=[
                    DraftFinding(finding_id="F-FIN-BAD", statement="Approved Rs 20 crore.", assertion_kind=AssertionKind.QUALIFIED_OBSERVATION, cited_evidence_ids=["EV-PROP"], cited_claim_ids=["CLM-PROP"], financial_status=FinancialAssertionStatus.VERIFIED_APPROVED),
                    DraftFinding(finding_id="F-POL-BAD", statement="CRZ compliant.", assertion_kind=AssertionKind.QUALIFIED_OBSERVATION, cited_evidence_ids=["EV-PROP"], cited_claim_ids=["CLM-PROP"], policy_status=PolicyAssertionStatus.VERIFIED_COMPLIANT),
                    DraftFinding(finding_id="F-HONEST", statement="Proposal of Rs 20 crore with CRZ clearance pending.", assertion_kind=AssertionKind.QUALIFIED_OBSERVATION, cited_evidence_ids=["EV-PROP"], cited_claim_ids=["CLM-PROP"], financial_status=FinancialAssertionStatus.PROPOSED_OR_ESTIMATED_ONLY, policy_status=PolicyAssertionStatus.UNVERIFIED_FROM_POLICY_EDGE),
                ],
                qualifications=["Proposal only."],
            ),
        )
        assert [f.finding_id for f in out.findings] == ["F-HONEST"]
        assert "unverified_financial_approval_claim:F-FIN-BAD" in out.validation_metadata.violations_detected
        assert "unverified_policy_compliance_claim:F-POL-BAD" in out.validation_metadata.violations_detected

    def test_agout_t40_to_t42_all_rejected_downgrades_to_insufficient_and_strict_mode_raises(self) -> None:
        agent_in = adapt_retrieval_to_agent_input(_make_retrieval_context(), specialist_role="risk_analysis")
        bad_draft = SpecialistDraftOutput(
            proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
            summary="Only hallucinated finding.",
            findings=[
                DraftFinding(finding_id="F-GHOST", statement="Fake", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED, cited_evidence_ids=["EV-NOPE"])
            ],
        )
        out = validate_agent_output(agent_in, bad_draft, strict_reject_on_violation=False)
        assert out.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
        assert out.validation_metadata.status_downgraded is True
        assert out.validation_metadata.rejected_finding_count == 1
        assert "all_synthesis_content_rejected_downgraded_to_insufficient" in out.validation_metadata.violations_detected

        with pytest.raises(AgentOutputValidationError):
            validate_agent_output(agent_in, bad_draft, strict_reject_on_violation=True)


# ---------------------------------------------------------------------------
# Phase 3 Tests: Immutability, Serialization, Security, Concurrency & Legacy (AGOUT-T43 to AGOUT-T48)
# ---------------------------------------------------------------------------


class TestR42SecurityImmutabilityAndLegacyCompatibility:
    """AGOUT-T43 through AGOUT-T48."""

    def test_agout_t43_to_t45_output_immutability_json_roundtrip_and_sanitization(self) -> None:
        agent_in = adapt_retrieval_to_agent_input(
            _make_retrieval_context(source_path=r"C:\Users\Dev\secret\plan.pdf"),
            specialist_role="policy_compliance",
        )
        out = validate_agent_output(
            agent_in,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary=r"Confirmed against C:\Users\Dev\secret\plan.pdf with Authorization: Bearer topsecret999.",
                findings=[
                    DraftFinding(
                        finding_id="F-1",
                        statement=r"Found approved funding sk-proj-hiddenkey123 in C:\Users\Dev\secret\plan.pdf.",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_evidence_ids=["EV-1"],
                        cited_claim_ids=["CLM-1"],
                    )
                ],
            ),
        )
        with pytest.raises(TypeError):
            out.internal_diagnostics["mode"] = "MUTATED"  # type: ignore[index]
        with pytest.raises(TypeError):
            out.validation_metadata.provider_verification["provider_domain_validated"] = True  # type: ignore[index]

        dumped = json.loads(out.model_dump_json())
        assert "topsecret999" not in json.dumps(dumped)
        assert "sk-proj-hiddenkey123" not in json.dumps(dumped)
        assert "secret\\plan.pdf" not in json.dumps(dumped)
        assert out.isolated_copy() == out

    def test_agout_t46_chunk_fallback_citation_supported_for_qualified_output(self) -> None:
        ctx = _make_retrieval_context(
            coverage_status="adequate_with_qualifications",
            readiness="qualified_for_synthesis",
            claims=[],
            evidence=[],
        )
        agent_in = adapt_retrieval_to_agent_input(ctx, specialist_role="mitigation_preparedness")
        out = validate_agent_output(
            agent_in,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.QUALIFIED_SYNTHESIS,
                summary="Derived from serialized chunk fallback.",
                findings=[
                    DraftFinding(
                        finding_id="F-CHK",
                        statement="Ward 12 canal rehabilitation allocation of Rs 15 crore requires claim-level approval verification.",
                        assertion_kind=AssertionKind.QUALIFIED_OBSERVATION,
                        cited_chunk_ids=["CHK-1"],
                        financial_status=FinancialAssertionStatus.UNVERIFIED_FROM_FUNDS_EDGE,
                    )
                ],
                qualifications=["Structured claim/evidence nodes unavailable; chunk fallback used."],
            ),
        )
        assert out.response_status == AgentResponseStatus.QUALIFIED_SYNTHESIS
        assert len(out.findings) == 1
        assert out.findings[0].citations[0].chunk_id == "CHK-1"

    def test_agout_t47_thread_safe_concurrent_validation(self) -> None:
        agent_in = adapt_retrieval_to_agent_input(_make_retrieval_context(), specialist_role="risk_analysis")
        validator = AgentOutputValidator()
        results: list[str] = []
        errors: list[BaseException] = []

        def _worker(idx: int) -> None:
            try:
                out = validator.validate(
                    agent_in,
                    SpecialistDraftOutput(
                        proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                        summary=f"Worker {idx}",
                        findings=[
                            DraftFinding(
                                finding_id=f"F-{idx}",
                                statement="Supported risk observation.",
                                assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                                cited_evidence_ids=["EV-1"],
                            )
                        ],
                    ),
                )
                results.append(out.response_status.value)
            except BaseException as exc:  # pragma: no cover
                errors.append(exc)

        threads = [threading.Thread(target=_worker, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5.0)
        assert not errors
        assert results == ["grounded_synthesis"] * 8

    def test_agout_t48_legacy_recommendation_and_agent_result_untouched(self) -> None:
        rec = Recommendation(
            recommendation_id="R-1",
            title="Inspect sluice",
            description="Check sluice gates.",
            priority="high",
            supporting_claim_ids=("CLM-1",),
        )
        res = AgentResult(
            agent_name="risk_analysis",
            analysis="Summary",
            recommendations=(rec,),
            confidence=0.8,
            claim_ids=("CLM-1",),
            evidence_chunk_ids=("CHK-1",),
        )
        assert res.agent_name == "risk_analysis"
        assert res.recommendations[0].priority == "high"
