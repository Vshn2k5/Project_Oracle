"""
Regression, Output-Integrity Prerequisite (P1-P8), and Specialist Responsibility
Contract Tests for Project Oracle R4.3.

Zero live LLM requests, zero live Neo4j writes.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from src.agents import (
    AgentOutputValidationError,
    AgentResponseStatus,
    AssertionKind,
    CanonicalAgentInput,
    CanonicalAgentOutput,
    DETERMINISTIC_ACCEPTANCE_GATES,
    DraftConflictNote,
    DraftFinding,
    DraftInformationGap,
    DraftRecommendation,
    DraftSourceCitation,
    FinancialAssertionStatus,
    GapType,
    InterAgentDependency,
    PolicyAssertionStatus,
    ReasoningEligibility,
    SPECIALIST_DEPENDENCIES,
    SPECIALIST_PROFILE_CONTRACT_VERSION,
    SPECIALIST_PROFILES,
    SpecialistDraftOutput,
    SpecialistProfile,
    SpecialistRole,
    adapt_retrieval_to_agent_input,
    build_deterministic_abstention_output,
    build_inference_failure_output,
    get_specialist_profile,
    list_specialist_profiles,
    validate_agent_output,
)
from src.extraction.llm import (
    LLMCompletionResult,
    LLMUsage,
    StructuredGenerationResult,
    VerificationStages,
)
from src.models import AgentResult, Recommendation
from src.models.retrieval import RetrievedChunk, RetrievedContext


def _make_ctx(
    *,
    chunks: list[RetrievedChunk] | None = None,
    evidence: list[dict[str, Any]] | None = None,
    claims: list[dict[str, Any]] | None = None,
    relationships: list[dict[str, Any]] | None = None,
    reqs: list[dict[str, Any]] | None = None,
    coverage_status: str = "adequate",
    readiness: str = "ready_for_synthesis",
) -> RetrievedContext:
    c1 = RetrievedChunk(
        chunk_id="CHK-1",
        text="Zone North canal allocation of Rs 15 crore approved in FY 2024-25; CRZ cleared.",
        page_number=4,
        document_id="DOC-1",
        source_path=r"D:\Project_new\private_docs\PlanA.pdf",
        source_title="Plan A",
        vector_score_raw=0.85,
        keyword_score_raw=1.2,
        graph_score_raw=0.8,
        vector_score_normalized=0.85,
        keyword_score_normalized=0.8,
        graph_score_normalized=0.8,
        final_score=0.82,
        retrieval_sources=("vector", "keyword", "graph"),
        entity_ids=("ENT-1",),
    )
    c2 = RetrievedChunk(
        chunk_id="CHK-2",
        text="Zone South road culvert unapproved concept.",
        page_number=9,
        document_id="DOC-2",
        source_path=r"D:\Project_new\private_docs\PlanB.pdf",
        source_title="Plan B",
        vector_score_raw=0.72,
        keyword_score_raw=0.9,
        graph_score_raw=0.7,
        vector_score_normalized=0.72,
        keyword_score_normalized=0.7,
        graph_score_normalized=0.7,
        final_score=0.71,
        retrieval_sources=("vector",),
        entity_ids=("ENT-2",),
    )
    default_ev = [
        {
            "id": "EV-1",
            "text": "Zone North canal allocation of Rs 15 crore approved in FY 2024-25; CRZ cleared.",
            "chunk_id": "CHK-1",
            "document_id": "DOC-1",
            "source_title": "Plan A",
            "page_number": 4,
            "claim_ids": ["CLM-1"],
            "claim_links": [{"claim_id": "CLM-1", "supports": True, "polarity": "supports"}],
        },
        {
            "id": "EV-2",
            "text": "Zone South road culvert unapproved concept.",
            "chunk_id": "CHK-2",
            "document_id": "DOC-2",
            "source_title": "Plan B",
            "page_number": 9,
            "claim_ids": ["CLM-2"],
            "claim_links": [{"claim_id": "CLM-2", "supports": True, "polarity": "supports"}],
        },
    ]
    default_clm = [
        {
            "id": "CLM-1",
            "statement": "Zone North canal allocation approved FY 2024-25.",
            "evidence_ids": ["EV-1"],
            "evidence_links": [{"evidence_id": "EV-1", "supports": True, "polarity": "supports"}],
        },
        {
            "id": "CLM-2",
            "statement": "Zone South road culvert concept proposed.",
            "evidence_ids": ["EV-2"],
            "evidence_links": [{"evidence_id": "EV-2", "supports": True, "polarity": "supports"}],
        },
    ]
    return RetrievedContext(
        query="Assess Zone North canal allocation and approvals.",
        chunks=tuple(chunks if chunks is not None else [c1, c2]),
        entities=({"id": "ENT-1", "label": "Zone", "name": "Zone North", "source_chunk_id": "CHK-1"},),
        relationships=tuple(
            relationships
            if relationships is not None
            else [{"type": "FUNDS", "source_id": "B1", "target_id": "P1", "source_chunk_id": "CHK-1"}]
        ),
        claims=tuple(default_clm if claims is None else claims),
        evidence=tuple(default_ev if evidence is None else evidence),
        sources=({"document_id": "DOC-1", "title": "Plan A"}, {"document_id": "DOC-2", "title": "Plan B"}),
        retrieval_status="success",
        evidence_coverage={
            "coverage_status": coverage_status,
            "conclusion_readiness": readiness,
            "retrieval_execution_status": "completed",
            "recommended_retrieval_status": "success",
            "requirement_assessments": reqs
            if reqs is not None
            else [
                {
                    "dimension": "scope",
                    "requirement": "Zone North",
                    "mandatory": True,
                    "status": "covered",
                    "supporting_evidence_ids": ["EV-1"],
                    "supporting_chunk_ids": ["CHK-1"],
                }
            ],
            "missing_requirements": [],
            "potential_conflict_detected": False,
            "ambiguity_preserved": False,
            "component_degraded": False,
        },
    )


# ---------------------------------------------------------------------------
# Phase 1: Bounded R4.2 Output-Integrity Prerequisites P1–P8
# ---------------------------------------------------------------------------


class TestR42PrerequisiteOutputIntegrity:
    """Tests covering R42-R01 through R42-R07 and P8."""

    def test_r42_r01_p1_claim_evidence_association_and_shared_evidence(self) -> None:
        in_ctx = adapt_retrieval_to_agent_input(_make_ctx(), specialist_role="budget_prioritization")

        # Finding cites CLM-1 alongside unrelated EV-2 -> rejected
        out_bad = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Unlinked EV-2 cited with CLM-1.",
                findings=[
                    DraftFinding(
                        finding_id="F-BAD",
                        statement="Mismatched link",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_claim_ids=["CLM-1"],
                        cited_evidence_ids=["EV-2"],
                    )
                ],
            ),
        )
        assert out_bad.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
        assert "unlinked_claim_evidence_association:F-BAD" in out_bad.validation_metadata.violations_detected

        # Multi-claim + multi-evidence (not all-to-all): CLM-1->EV-1 and CLM-2->EV-2 both linked -> valid!
        out_multi = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Two claims with matching respective evidence.",
                findings=[
                    DraftFinding(
                        finding_id="F-MULTI",
                        statement="Both projects documented cleanly.",
                        assertion_kind=AssertionKind.QUALIFIED_OBSERVATION,
                        cited_claim_ids=["CLM-1", "CLM-2"],
                        cited_evidence_ids=["EV-1", "EV-2"],
                    )
                ],
            ),
        )
        assert out_multi.response_status == AgentResponseStatus.GROUNDED_SYNTHESIS
        assert len(out_multi.findings) == 1

        # Shared evidence with diverging polarity: EV-SHARED supports CLM-SUP, contradicts CLM-CON
        shared_ctx = _make_ctx(
            evidence=[
                {
                    "id": "EV-SHARED",
                    "text": "Phase 1 approved; Phase 2 not approved.",
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "page_number": 4,
                    "claim_ids": ["CLM-SUP", "CLM-CON"],
                    "claim_links": [
                        {"claim_id": "CLM-SUP", "supports": True, "polarity": "supports"},
                        {"claim_id": "CLM-CON", "supports": False, "polarity": "contradicts"},
                    ],
                }
            ],
            claims=[
                {
                    "id": "CLM-SUP",
                    "statement": "Phase 1 approved.",
                    "evidence_ids": ["EV-SHARED"],
                    "evidence_links": [{"evidence_id": "EV-SHARED", "supports": True, "polarity": "supports"}],
                },
                {
                    "id": "CLM-CON",
                    "statement": "Phase 2 approved.",
                    "evidence_ids": ["EV-SHARED"],
                    "evidence_links": [{"evidence_id": "EV-SHARED", "supports": False, "polarity": "contradicts"}],
                },
            ],
            reqs=[{"dimension": "scope", "requirement": "Zone North", "mandatory": True, "status": "covered", "supporting_evidence_ids": ["EV-SHARED"], "supporting_chunk_ids": ["CHK-1"]}],
        )
        in_shared = adapt_retrieval_to_agent_input(shared_ctx, specialist_role="budget_prioritization")
        out_shared = validate_agent_output(
            in_shared,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Preserve diverging per-claim polarities on shared evidence.",
                findings=[
                    DraftFinding(
                        finding_id="F-SUP",
                        statement="Phase 1 approved.",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_claim_ids=["CLM-SUP"],
                        cited_evidence_ids=["EV-SHARED"],
                    ),
                    DraftFinding(
                        finding_id="F-REF",
                        statement="Phase 2 approval is contradicted.",
                        assertion_kind=AssertionKind.NEGATIVE_REFUTATION,
                        cited_claim_ids=["CLM-CON"],
                        cited_evidence_ids=["EV-SHARED"],
                    ),
                    DraftFinding(
                        finding_id="F-BAD-AFF",
                        statement="Attempt to affirm CLM-CON.",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_claim_ids=["CLM-CON"],
                        cited_evidence_ids=["EV-SHARED"],
                    ),
                ],
            ),
        )
        assert [f.finding_id for f in out_shared.findings] == ["F-SUP", "F-REF"]
        assert "affirming_contradicted_claim:F-BAD-AFF" in out_shared.validation_metadata.violations_detected

    def test_r42_r02_p2_citation_component_consistency(self) -> None:
        in_ctx = adapt_retrieval_to_agent_input(_make_ctx(), specialist_role="infrastructure_planning")

        out_bad = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Bad citation chunk",
                findings=[
                    DraftFinding(
                        finding_id="F-MIS",
                        statement="EV-1 paired with CHK-2",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_evidence_ids=["EV-1"],
                        citations=[DraftSourceCitation(evidence_id="EV-1", chunk_id="CHK-2", document_id="DOC-1", page_number=4)],
                    )
                ],
            ),
        )
        assert out_bad.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
        assert "conflicting_citation_chunk:F-MIS" in out_bad.validation_metadata.violations_detected

        # Unrelated citation anchor attempting to sneak into finding grounded on EV-1
        out_bypass = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Unrelated anchor",
                findings=[
                    DraftFinding(
                        finding_id="F-BYP",
                        statement="Zone North note",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_evidence_ids=["EV-1"],
                        citations=[DraftSourceCitation(evidence_id="EV-2", page_number=9)],
                    )
                ],
            ),
        )
        assert "unrelated_citation_evidence_anchor:F-BYP" in out_bypass.validation_metadata.violations_detected

    def test_r42_r03_p3_quotation_integrity_exact_redacted_modified_and_fabricated(self) -> None:
        raw_secret_text = "Zone North approved Rs 15 crore with Authorization: Bearer secret_tok_99 for audit."
        ctx = _make_ctx(
            evidence=[
                {
                    "id": "EV-SEC",
                    "text": raw_secret_text,
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "page_number": 4,
                    "claim_ids": ["CLM-1"],
                    "claim_links": [{"claim_id": "CLM-1", "supports": True, "polarity": "supports"}],
                }
            ],
            reqs=[{"dimension": "scope", "requirement": "Zone North", "mandatory": True, "status": "covered", "supporting_evidence_ids": ["EV-SEC"], "supporting_chunk_ids": ["CHK-1"]}],
        )
        in_sec = adapt_retrieval_to_agent_input(ctx, specialist_role="budget_prioritization")
        assert "EV-SEC" in in_sec.model_visible_context.redacted_evidence_ids

        # 1. Exact redacted model-visible quotation passes cleanly without leaking secret_tok_99
        out_red_ok = validate_agent_output(
            in_sec,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Verified redacted quote.",
                findings=[
                    DraftFinding(
                        finding_id="F-QOK",
                        statement="Allocation approved.",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_evidence_ids=["EV-SEC"],
                        cited_claim_ids=["CLM-1"],
                        citations=[
                            DraftSourceCitation(
                                evidence_id="EV-SEC",
                                page_number=4,
                                quote_reference="Zone North approved Rs 15 crore with Authorization: [REDACTED]",
                            )
                        ],
                    )
                ],
            ),
        )
        assert out_red_ok.response_status == AgentResponseStatus.GROUNDED_SYNTHESIS
        assert out_red_ok.findings[0].citations[0].quote_verification_mode == "redacted_model_visible"
        assert "secret_tok_99" not in json.dumps(out_red_ok.model_dump(mode="json"))

        # 2. Fabricated / modified quotes rejected cleanly
        in_clean = adapt_retrieval_to_agent_input(_make_ctx(), specialist_role="budget_prioritization")
        out_fab = validate_agent_output(
            in_clean,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Fabricated quote",
                findings=[
                    DraftFinding(
                        finding_id="F-FAB",
                        statement="Quote mismatch",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_evidence_ids=["EV-1"],
                        citations=[DraftSourceCitation(evidence_id="EV-1", page_number=4, quote_reference="Invented quotation unrelated to source")],
                    ),
                    DraftFinding(
                        finding_id="F-MOD",
                        statement="Modified amount quote",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_evidence_ids=["EV-1"],
                        citations=[DraftSourceCitation(evidence_id="EV-1", page_number=4, quote_reference="Rs 999 crore approved")],
                    ),
                    DraftFinding(
                        finding_id="F-EXACT",
                        statement="Exact quote match.",
                        assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                        cited_evidence_ids=["EV-1"],
                        cited_claim_ids=["CLM-1"],
                        citations=[DraftSourceCitation(evidence_id="EV-1", page_number=4, quote_reference="allocation of Rs 15 crore approved in FY 2024-25")],
                    ),
                ],
            ),
        )
        assert [f.finding_id for f in out_fab.findings] == ["F-EXACT"]
        assert out_fab.findings[0].citations[0].quote_verification_mode == "exact_verbatim_source"
        assert "fabricated_or_unverified_quote:F-FAB" in out_fab.validation_metadata.violations_detected
        assert "fabricated_or_unverified_quote:F-MOD" in out_fab.validation_metadata.violations_detected

    def test_r42_r04_p4_missing_polarity_vs_qualified_text_only_observation(self) -> None:
        ctx = _make_ctx(
            evidence=[
                {
                    "id": "EV-UNLINKED",
                    "text": "Zone North canal bank erosion noted during survey.",
                    "chunk_id": "CHK-1",
                    "document_id": "DOC-1",
                    "page_number": 4,
                    "claim_ids": [],
                }
            ],
            claims=[],
            reqs=[{"dimension": "scope", "requirement": "Zone North", "mandatory": True, "status": "covered", "supporting_evidence_ids": ["EV-UNLINKED"], "supporting_chunk_ids": ["CHK-1"]}],
        )
        in_ctx = adapt_retrieval_to_agent_input(ctx, specialist_role="risk_analysis")

        # AFFIRMATIVE_GROUNDED without polarity -> rejected
        out_bad = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Unlinked affirmative",
                findings=[DraftFinding(finding_id="F-UP", statement="Bank erosion", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED, cited_evidence_ids=["EV-UNLINKED"])],
            ),
        )
        assert out_bad.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
        assert "missing_claim_polarity_for_grounded_assertion:F-UP" in out_bad.validation_metadata.violations_detected

        # QUALIFIED_OBSERVATION on valid unlinked source-text observation -> permitted as QUALIFIED_SYNTHESIS!
        out_obs = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Bank erosion observed in survey.",
                findings=[DraftFinding(finding_id="F-OBS", statement="Survey noted canal bank erosion.", assertion_kind=AssertionKind.QUALIFIED_OBSERVATION, cited_evidence_ids=["EV-UNLINKED"])],
            ),
        )
        assert out_obs.response_status == AgentResponseStatus.QUALIFIED_SYNTHESIS
        assert [f.finding_id for f in out_obs.findings] == ["F-OBS"]
        assert "unlinked_source_text_observation_requires_qualification:F-OBS" in out_obs.validation_metadata.validation_warnings

    def test_r42_r05_p5_negated_pending_conditional_financial_and_policy_guards(self) -> None:
        neg_texts = [
            "The project has not yet been approved. It is not compliant with the applicable rules.",
            "CRZ approval granted for environmental scope, pending budget sanction; subject to clearance.",
            "Estimated allocation requested; funding would be approved if approved by council.",
        ]
        for idx, txt in enumerate(neg_texts):
            ctx = _make_ctx(
                evidence=[
                    {
                        "id": "EV-NEG",
                        "text": txt,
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
                        "statement": txt,
                        "evidence_ids": ["EV-NEG"],
                        "evidence_links": [{"evidence_id": "EV-NEG", "supports": True, "polarity": "supports"}],
                    }
                ],
                reqs=[{"dimension": "scope", "requirement": "Zone North", "mandatory": True, "status": "covered", "supporting_evidence_ids": ["EV-NEG"], "supporting_chunk_ids": ["CHK-1"]}],
            )
            in_ctx = adapt_retrieval_to_agent_input(ctx, specialist_role="policy_compliance")
            out = validate_agent_output(
                in_ctx,
                SpecialistDraftOutput(
                    proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                    summary=f"False approval/compliance #{idx}",
                    findings=[
                        DraftFinding(
                            finding_id="F-NEG",
                            statement="Claimed verified approved/compliant.",
                            assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED,
                            cited_evidence_ids=["EV-NEG"],
                            cited_claim_ids=["CLM-1"],
                            financial_status=FinancialAssertionStatus.VERIFIED_APPROVED,
                            policy_status=PolicyAssertionStatus.VERIFIED_COMPLIANT,
                        )
                    ],
                ),
            )
            assert out.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
            assert "unverified_financial_approval_claim:F-NEG" in out.validation_metadata.violations_detected

    def test_r42_r06_p6_partial_rejection_replaces_untrusted_summary_and_rejects_bad_conflicts(self) -> None:
        in_ctx = adapt_retrieval_to_agent_input(_make_ctx(), specialist_role="risk_analysis")
        out = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Both Zone North allocation AND INVENTED_EV_GHOST dam collapse confirmed.",
                findings=[
                    DraftFinding(finding_id="F-OK", statement="Zone North approved.", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED, cited_evidence_ids=["EV-1"], cited_claim_ids=["CLM-1"]),
                    DraftFinding(finding_id="F-BAD", statement="Dam collapse", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED, cited_evidence_ids=["INVENTED_EV_GHOST"]),
                ],
                qualifications=["Must ignore INVENTED_EV_GHOST disclaimer."],
                information_gaps=[DraftInformationGap(gap_type=GapType.INSUFFICIENT_EVIDENCE, description="Gap about INVENTED_EV_GHOST")],
                conflicts=[DraftConflictNote(topic="Fake conflict", conflicting_evidence_ids=["INVENTED_EV_GHOST"], summary="Invented")],
            ),
        )
        assert out.response_status == AgentResponseStatus.GROUNDED_SYNTHESIS
        assert "INVENTED_EV_GHOST" not in out.summary
        assert "[F-OK] Zone North approved." in out.summary
        assert "INVENTED_EV_GHOST" in out.internal_diagnostics["untrusted_draft_summary_discarded"]
        assert "invalid_conflict_reference" in out.validation_metadata.violations_detected
        assert all("INVENTED_EV_GHOST" not in q for q in out.qualifications)
        assert all("INVENTED_EV_GHOST" not in g.description for g in out.information_gaps)

    def test_r42_r07_p7_status_content_mismatch_reserved_inference_failed_and_verification_stages(self) -> None:
        in_ctx = adapt_retrieval_to_agent_input(_make_ctx(), specialist_role="risk_analysis")

        # No unhandled ValidationError when draft pairs insufficient_evidence with affirmative finding
        out_mismatch = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.INSUFFICIENT_EVIDENCE,
                summary="Insufficient.",
                findings=[DraftFinding(finding_id="F-7A", statement="Affirmative", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED, cited_evidence_ids=["EV-1"])],
            ),
        )
        assert out_mismatch.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
        assert out_mismatch.findings == ()
        assert "finding_incompatible_with_proposed_status:F-7A" in out_mismatch.validation_metadata.violations_detected

        # Parsed draft cannot force INFERENCE_FAILED
        out_inf = validate_agent_output(
            in_ctx,
            SpecialistDraftOutput(proposed_status=AgentResponseStatus.INFERENCE_FAILED, summary="Model claims failure."),
        )
        assert out_inf.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
        assert "model_proposed_reserved_inference_failed_status" in out_inf.validation_metadata.violations_detected
        assert out_inf.validation_metadata.deterministic_validator_passed is False

        # Incomplete provider VerificationStages produces actual INFERENCE_FAILED
        fake_completion = LLMCompletionResult(
            content="{}",
            finish_reason="stop",
            model="qwen3.5-9b",
            usage=LLMUsage(prompt_tokens=10, completion_tokens=10, total_tokens=20),
            latency_seconds=0.1,
            raw_response={},
        )
        incomplete_res = StructuredGenerationResult(
            parsed=SpecialistDraftOutput(proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS, summary="Should not pass."),
            completion=fake_completion,
            verification=VerificationStages(transport_ok=True, inference_ok=True, json_parsed=True, schema_valid=False, domain_validated=False),
            token_budget={},
            attempts=1,
            attempt_log=[],
            structured_mechanism_used="structured_outputs",
            provider_metadata={},
        )
        out_incomplete = validate_agent_output(in_ctx, incomplete_res)
        assert out_incomplete.response_status == AgentResponseStatus.INFERENCE_FAILED
        assert out_incomplete.validation_metadata.constructed_via_validator is True

    def test_r42_p8_trust_boundary_and_model_visible_scoping(self) -> None:
        in_ctx = adapt_retrieval_to_agent_input(_make_ctx(), specialist_role="risk_analysis")
        assert in_ctx.constructed_via_adapter is True

        # Directly forged CanonicalAgentInput with constructed_via_adapter=False raises a warning
        forged_in = CanonicalAgentInput.model_validate({**in_ctx.model_dump(mode="python"), "constructed_via_adapter": False})
        assert forged_in.constructed_via_adapter is False
        out = validate_agent_output(
            forged_in,
            SpecialistDraftOutput(
                proposed_status=AgentResponseStatus.GROUNDED_SYNTHESIS,
                summary="Test warning.",
                findings=[DraftFinding(finding_id="F-1", statement="Test", assertion_kind=AssertionKind.AFFIRMATIVE_GROUNDED, cited_evidence_ids=["EV-1"], cited_claim_ids=["CLM-1"])],
            ),
        )
        assert "input_not_constructed_via_adapter" in out.validation_metadata.validation_warnings
        assert out.validation_metadata.constructed_via_validator is True


# ---------------------------------------------------------------------------
# Phase 2: Authoritative R4.3 Specialist Responsibility Profiles & Gates
# ---------------------------------------------------------------------------


class TestR43SpecialistProfilesAndEvaluationContract:
    """Tests governing all 5 SpecialistProfiles, dependencies, gates, and JSON scenarios."""

    def test_all_five_specialist_profiles_defined_immutable_and_role_exclusive(self) -> None:
        profiles = list_specialist_profiles()
        assert len(profiles) == 5
        assert {p.specialist_role for p in profiles} == set(SpecialistRole)
        for prof in profiles:
            assert prof.contract_version == SPECIALIST_PROFILE_CONTRACT_VERSION
            assert isinstance(prof, SpecialistProfile)
            assert AgentResponseStatus.INFERENCE_FAILED in prof.abstention_conditions
            with pytest.raises(ValidationError):
                prof.objective = "MUTATED"  # type: ignore[misc]

        with pytest.raises(ValueError):
            get_specialist_profile("decision_mediator")

    def test_domain_specific_guardrails_and_deferred_ontology_awareness(self) -> None:
        risk = get_specialist_profile(SpecialistRole.RISK_ANALYSIS)
        assert "return_periods" in risk.prohibited_fabrications
        assert "numerical_risk_scores" in risk.prohibited_fabrications

        infra = get_specialist_profile(SpecialistRole.INFRASTRUCTURE_PLANNING)
        assert "hydraulic_simulations" in infra.prohibited_fabrications
        assert "channel_dimensions" in infra.prohibited_fabrications

        budget = get_specialist_profile(SpecialistRole.BUDGET_PRIORITIZATION)
        assert budget.requires_deterministic_arithmetic is True
        assert budget.requires_funds_edge_guardrail is True

        policy = get_specialist_profile(SpecialistRole.POLICY_COMPLIANCE)
        assert policy.requires_policy_edge_guardrail is True

        mitig = get_specialist_profile(SpecialistRole.MITIGATION_PREPAREDNESS)
        assert "effectiveness_percentages" in mitig.prohibited_fabrications
        assert set(mitig.deferred_ontology_awareness) == {"Organization", "NaturalFeature", "WeatherEvent"}

    def test_inter_agent_dependencies_and_non_authoritative_trust_rule(self) -> None:
        assert len(SPECIALIST_DEPENDENCIES) >= 5
        for dep in SPECIALIST_DEPENDENCIES:
            assert isinstance(dep, InterAgentDependency)
            assert dep.requires_independent_source_verification is True
            assert dep.producer_role != dep.consumer_role
            assert "never independent factual evidence" in dep.non_authoritative_trust_rule.lower()

    def test_deterministic_acceptance_gates_and_controlled_scenarios_json(self) -> None:
        assert len(DETERMINISTIC_ACCEPTANCE_GATES) == 7
        gate_ids = {g.gate_id for g in DETERMINISTIC_ACCEPTANCE_GATES}
        assert "R43-GATE-B3" in gate_ids

        scenarios_path = (
            Path(__file__).resolve().parents[1]
            / "docs"
            / "stages"
            / "stage8r"
            / "R4_3_SPECIALIST_RESPONSIBILITIES"
            / "R43_CONTROLLED_EVALUATION_SCENARIOS.json"
        )
        data = json.loads(scenarios_path.read_text(encoding="utf-8"))
        scenarios = data["scenarios"]
        assert len(scenarios) >= 35
        roles_covered = {s["specialist_role"] for s in scenarios}
        assert roles_covered == {r.value for r in SpecialistRole}
        for s in scenarios:
            for gid in s["applicable_gates"]:
                assert gid in gate_ids

    def test_legacy_agent_models_still_intact(self) -> None:
        rec = Recommendation(
            recommendation_id="R-1",
            title="Inspect pump",
            description="Check pump status.",
            priority="high",
            supporting_claim_ids=("C-1",),
        )
        res = AgentResult(
            agent_name="risk_analysis",
            analysis="Summary",
            recommendations=(rec,),
            confidence=0.8,
            claim_ids=("C-1",),
            evidence_chunk_ids=("CHK-1",),
        )
        assert res.agent_name == "risk_analysis"
