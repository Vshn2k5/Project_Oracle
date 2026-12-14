"""
R5.2-F Final Targeted Identity, Financial Context, and Evidence Integrity Regression Suite.

Strictly offline: zero Neo4j/AuraDB queries, zero live LLM calls, zero edits to
historical R5.1/R5.2/R5.2-C/R5.3 artifacts or external datasets.

All tests execute the real production pipeline:
    QueryAnalyzer -> extract_query_requirements -> assess_evidence_coverage
    -> adapt_retrieval_to_agent_input -> validate_agent_output

Expected coverage statuses and eligibility outcomes are NEVER injected into inputs.
"""

from __future__ import annotations

from dataclasses import asdict, replace
import json
from pathlib import Path
from typing import Any

import pytest

from src.agents import (
    AgentOutputValidator,
    AgentResponseStatus,
    ReasoningEligibility,
    adapt_retrieval_to_agent_input,
    validate_agent_output,
)
from src.models.retrieval import QueryAnalysis, RetrievedChunk
from src.retrieval.applicability import assess_evidence_coverage, extract_query_requirements
from src.retrieval.entity_resolver import (
    EntityCatalogEntry,
    EntityResolver,
    normalize_entity_surface,
)
from src.retrieval.query_analyzer import QueryAnalyzer
from tests.fixtures.agent_evaluation_loader import (
    load_r51_live_captures,
    replay_r51_capture_offline,
)

_FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures" / "r52c_correction_fixtures.json"
_STANDALONE_DATA = json.loads(_FIXTURES_PATH.read_text(encoding="utf-8"))
_STANDALONE_FIXTURES: list[dict[str, Any]] = list(_STANDALONE_DATA.get("fixtures") or ())

_DEFAULT_STATUSES: dict[str, str] = {
    "entity_resolver": "ok",
    "vector": "ok",
    "keyword": "ok",
    "graph": "ok",
    "context_builder": "ok",
}


def _build_chunks(raw_chunks: list[dict[str, Any]]) -> tuple[RetrievedChunk, ...]:
    return tuple(
        RetrievedChunk(
            chunk_id=str(c["chunk_id"]),
            text=str(c["text"]),
            page_number=int(c.get("page_number") or 0),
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
        for c in raw_chunks
    )


def _run_standalone_fixture(fx: dict[str, Any]):
    matched = [dict(m) for m in (fx.get("matched_entities") or ())]
    ambig = [dict(a) for a in (fx.get("ambiguous_entities") or ())]
    catalog = [
        EntityCatalogEntry(
            entity_id=str(m.get("entity_id") or m.get("id") or f"ENT-{m.get('name')}"),
            label=str(m.get("label") or ""),
            name=str(m.get("name") or ""),
            normalized_name=normalize_entity_surface(str(m.get("name") or "")),
            mention_count=2,
        )
        for m in matched
        if m.get("name")
    ]
    resolver = EntityResolver(None, static_catalog=catalog) if catalog else None
    qa = QueryAnalyzer(entity_resolver=resolver).analyze(fx["query"])
    if matched or ambig:
        qa = replace(qa, resolved_entities=tuple(matched), ambiguous_entities=tuple(ambig))

    ri = fx["retrieval_inputs"]
    chunks = _build_chunks(ri.get("chunks") or [])
    entities = tuple(dict(e) for e in (ri.get("entities") or ()))
    claims = tuple(dict(c) for c in (ri.get("claims") or ()))
    evidence = tuple(dict(e) for e in (ri.get("evidence") or ()))
    sources = tuple(dict(s) for s in (ri.get("sources") or ()))
    comp_statuses = dict(ri.get("component_statuses") or _DEFAULT_STATUSES)
    ctx_meta = dict(ri.get("context_metadata") or {})

    qreq = extract_query_requirements(qa)
    cov = assess_evidence_coverage(
        qa,
        chunks=chunks,
        entities=entities,
        claims=claims,
        evidence=evidence,
        sources=sources,
        context_metadata=ctx_meta,
        component_statuses=comp_statuses,
    )
    payload = {
        "query": fx["query"],
        "chunks": list(chunks),
        "entities": list(entities),
        "relationships": list(ri.get("relationships") or ()),
        "claims": list(claims),
        "evidence": list(evidence),
        "sources": list(sources),
        "retrieval_status": "success",
        "matched_entities": [dict(m) for m in qa.resolved_entities],
        "ambiguous_entities": [dict(a) for a in qa.ambiguous_entities],
        "evidence_coverage": asdict(cov),
        "component_statuses": comp_statuses,
        "warnings": list(cov.warnings),
        "limitations": list(cov.epistemic_limitations),
        "context_metadata": ctx_meta,
    }
    canon = adapt_retrieval_to_agent_input(
        payload,
        specialist_role=fx.get("specialist_role") or "risk_analysis",
        request_id=fx["fixture_id"],
    )
    return qa, qreq, cov, canon


def _run_synthetic(
    query: str,
    *,
    text: str,
    chunk_id: str = "CHK-1",
    doc_id: str = "DOC-SYN-1",
    jurisdiction: str | None = None,
    publication_date: str | None = None,
    claims: tuple[dict[str, Any], ...] = (),
    evidence: tuple[dict[str, Any], ...] = (),
    matched_entities: list[dict[str, Any]] | None = None,
    specialist_role: str = "risk_analysis",
):
    qa = QueryAnalyzer().analyze(query)
    if matched_entities:
        qa = replace(qa, resolved_entities=tuple(matched_entities))
    qreq = extract_query_requirements(qa)
    chunk = RetrievedChunk(
        chunk_id=chunk_id,
        text=text,
        page_number=1,
        document_id=doc_id,
        source_path=f"synthetic/{doc_id}.pdf",
        source_title=f"Synthetic {doc_id}",
        source_origin="synthetic_controlled_test",
        vector_score_raw=0.9,
        keyword_score_raw=0.85,
        graph_score_raw=0.9,
        vector_score_normalized=0.9,
        keyword_score_normalized=0.85,
        graph_score_normalized=0.85,
        final_score=0.88,
        retrieval_sources=("vector", "keyword", "graph"),
        entity_ids=tuple(str(m["entity_id"]) for m in (matched_entities or ()) if m.get("entity_id")),
    )
    src: dict[str, Any] = {
        "id": doc_id,
        "document_id": doc_id,
        "title": f"Synthetic {doc_id}",
        "source_path": f"synthetic/{doc_id}.pdf",
        "source_origin": "synthetic_controlled_test",
    }
    if jurisdiction:
        src["jurisdiction"] = jurisdiction
    if publication_date:
        src["publication_date"] = publication_date

    cov = assess_evidence_coverage(
        qa,
        chunks=(chunk,),
        entities=tuple(matched_entities or ()),
        claims=claims,
        evidence=evidence,
        sources=(src,),
        context_metadata={},
        component_statuses=_DEFAULT_STATUSES,
    )
    canon = adapt_retrieval_to_agent_input(
        {
            "query": query,
            "chunks": [chunk],
            "entities": list(matched_entities or ()),
            "relationships": [],
            "claims": list(claims),
            "evidence": list(evidence),
            "sources": [src],
            "retrieval_status": "success",
            "matched_entities": [dict(m) for m in qa.resolved_entities],
            "ambiguous_entities": [],
            "evidence_coverage": asdict(cov),
            "component_statuses": dict(_DEFAULT_STATUSES),
            "warnings": list(cov.warnings),
            "limitations": list(cov.epistemic_limitations),
            "context_metadata": {},
        },
        specialist_role=specialist_role,
        request_id="SYN-CTRL",
    )
    return qreq, cov, canon


def _make_single_support_bundle(
    text: str, *, ev_id: str = "EV-SYN-1", claim_id: str = "CLM-SYN-1", chunk_id: str = "CHK-1", doc_id: str = "DOC-SYN-1"
) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, Any], ...]]:
    cl = {
        "claim_id": claim_id,
        "id": claim_id,
        "statement": text,
        "document_id": doc_id,
        "source_chunk_id": chunk_id,
        "page_number": 1,
        "evidence_ids": [ev_id],
        "evidence_links": [{"evidence_id": ev_id, "polarity": "supports", "supports": True}],
        "evidence_polarities": {ev_id: "supports"},
    }
    ev = {
        "evidence_id": ev_id,
        "id": ev_id,
        "quote": text,
        "text": text,
        "chunk_id": chunk_id,
        "document_id": doc_id,
        "page_number": 1,
        "claim_ids": [claim_id],
        "claim_links": [{"claim_id": claim_id, "polarity": "supports", "supports": True}],
        "claim_polarities": {claim_id: "supports"},
    }
    return (cl,), (ev,)


class TestStandalone33FixturesEndToEnd:
    """All 33 standalone fixtures pass end-to-end without injecting expected statuses."""

    @pytest.mark.parametrize(
        "fixture",
        _STANDALONE_FIXTURES,
        ids=lambda fx: str(fx["fixture_id"]),
    )
    def test_standalone_fixture_contract(self, fixture: dict[str, Any]) -> None:
        _, _, cov, canon = _run_standalone_fixture(fixture)
        exp = fixture.get("expected_oracle") or {}

        exp_covs = list(exp.get("expected_coverage_statuses") or ())
        if exp_covs:
            assert cov.coverage_status in exp_covs, (
                f"{fixture['fixture_id']}: got coverage_status={cov.coverage_status!r}, "
                f"expected one of {exp_covs!r}; reasons={cov.diagnostic_reasons}"
            )

        exp_elig = exp.get("expected_eligibility")
        if exp_elig:
            assert canon.eligibility_decision.eligibility.value == exp_elig, (
                f"{fixture['fixture_id']}: got eligibility={canon.eligibility_decision.eligibility.value!r}, "
                f"expected {exp_elig!r}; reasons={canon.eligibility_decision.downgrade_reasons}"
            )

        sim_draft = fixture.get("simulated_specialist_draft")
        if isinstance(sim_draft, dict):
            payload = dict(sim_draft)
            payload.setdefault("model_confidence", 0.75)
            out = validate_agent_output(canon, payload)
            if exp.get("expected_output_status"):
                assert out.response_status.value == exp["expected_output_status"]
            if exp.get("expected_retained_finding_ids"):
                assert [f.finding_id for f in out.findings] == list(exp["expected_retained_finding_ids"])
            if exp.get("expected_rejected_finding_ids"):
                assert out.validation_metadata.rejected_finding_count >= len(
                    exp["expected_rejected_finding_ids"]
                )


class TestR52CL01EntitySuffixPreservation:
    """R52C-L01: distinguishing entity suffixes and multi-asset conjunction isolation."""

    def test_greek_and_letter_suffix_isolation_generalized(self) -> None:
        text = (
            "Synthetic Floodway Gamma carried 42 cumecs in October 2020 flood gauge records "
            "with 195 mm 24-hour rainfall."
        )
        claims, ev = _make_single_support_bundle(text)
        qreq, cov, canon = _run_synthetic(
            "What flood risks and historical rainfall amounts apply to Synthetic Floodway Delta?",
            text=text,
            claims=claims,
            evidence=ev,
        )
        assert "synthetic floodway delta" in qreq.target_entities
        assert cov.coverage_status in ("insufficient", "scope_mismatch")
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE

    def test_numbered_pump_station_suffix_isolation(self) -> None:
        text = "Pump Station 2 has a pumping capacity of 18 cumecs and undergoes monthly inspections."
        claims, ev = _make_single_support_bundle(text)
        qreq, cov, canon = _run_synthetic(
            "What pumping capacity applies to Pump Station 1?",
            text=text,
            claims=claims,
            evidence=ev,
            specialist_role="infrastructure_planning",
        )
        assert "pump station 1" in qreq.target_entities
        assert cov.coverage_status in ("insufficient", "scope_mismatch")
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE

    def test_multi_asset_conjunction_not_fused(self) -> None:
        q = "What are the discharge capacities of Synthetic Drain D-4 and Synthetic Weir W-9?"
        text = (
            "Synthetic Drain D-4 has a hydraulic discharge capacity of 12 cumecs. "
            "Synthetic Weir W-9 has a hydraulic discharge capacity of 30 cumecs."
        )
        claims, ev = _make_single_support_bundle(text)
        qreq, cov, canon = _run_synthetic(
            q, text=text, claims=claims, evidence=ev, specialist_role="infrastructure_planning"
        )
        assert not any(" and " in ent for ent in qreq.target_entities)
        assert any("d-4" in ent for ent in qreq.target_entities)
        assert any("w-9" in ent for ent in qreq.target_entities)
        assert cov.coverage_status == "adequate"
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.GROUNDED_SYNTHESIS

    def test_positive_matching_qualified_entity_succeeds(self) -> None:
        text = (
            "Synthetic Canal Corridor Delta experienced flash flooding and recorded "
            "240 mm of rainfall in 24 hours on October 4, 2021."
        )
        claims, ev = _make_single_support_bundle(text)
        qreq, cov, canon = _run_synthetic(
            "What flash flood risks and historical rainfall amounts affect Synthetic Canal Corridor Delta?",
            text=text,
            claims=claims,
            evidence=ev,
        )
        assert "synthetic canal corridor delta" in qreq.target_entities
        assert cov.coverage_status == "adequate"
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.GROUNDED_SYNTHESIS


class TestR52CL02GeographicQualifierPreservation:
    """R52C-L02: multi-word geographic place names and directional/ward qualifiers."""

    @pytest.mark.parametrize(
        ("query", "text", "jurisdiction", "expected_geo"),
        [
            (
                "What storm drain discharge capacities are recorded in Ward 14 East?",
                "In Ward 14 West, storm drains carry 22 cumecs.",
                "Ward 14 West",
                "ward 14 east",
            ),
            (
                "What levee heights apply in Harbor Zone B?",
                "In Harbor Zone A, coastal levees have 4.2 m height.",
                "Harbor Zone A",
                "harbor zone b",
            ),
            (
                "What shelter capacity exists in Synthetic Valley Sector South?",
                "In Synthetic Valley Sector North, emergency shelters accommodate 600 people.",
                "Synthetic Valley Sector North",
                "synthetic valley sector south",
            ),
        ],
    )
    def test_geographic_qualifier_mismatch_detected(
        self, query: str, text: str, jurisdiction: str, expected_geo: str
    ) -> None:
        claims, ev = _make_single_support_bundle(text)
        qreq, cov, canon = _run_synthetic(
            query, text=text, jurisdiction=jurisdiction, claims=claims, evidence=ev
        )
        assert expected_geo in qreq.geographic_scope
        assert cov.coverage_status == "scope_mismatch"
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE


class TestR52CL03MultiPeriodFinancialSemantics:
    """R52C-L03: separate annual budgets & documented revisions vs uncertain rollover/total & same-period conflicts."""

    def test_single_chunk_separate_annual_allocations_grounded(self) -> None:
        text = (
            "FY 2021-22 budget approves INR 4 crore for Synthetic Conduit C-9 Phase 1; "
            "FY 2023-24 budget separately approves INR 9 crore for Synthetic Conduit C-9 Phase 2."
        )
        claims, ev = _make_single_support_bundle(text)
        _, cov, canon = _run_synthetic(
            "What annual allocations were approved for Synthetic Conduit C-9 in FY 2021-22 and FY 2023-24?",
            text=text,
            claims=claims,
            evidence=ev,
            specialist_role="budget_prioritization",
        )
        assert cov.potential_conflict_detected is False
        assert cov.coverage_status in ("adequate", "adequate_with_qualifications")
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.GROUNDED_SYNTHESIS

    def test_single_chunk_documented_supersession_grounded(self) -> None:
        text = (
            "Revision Order RO-2024 explicitly supersedes the FY 2022-23 allocation of INR 6 crore "
            "and approves INR 10 crore for FY 2024-25 for Synthetic Conduit C-9."
        )
        claims, ev = _make_single_support_bundle(text)
        _, cov, canon = _run_synthetic(
            "What is the revised FY 2024-25 allocation superseding FY 2022-23 for Synthetic Conduit C-9?",
            text=text,
            claims=claims,
            evidence=ev,
            specialist_role="budget_prioritization",
        )
        assert cov.potential_conflict_detected is False
        assert cov.coverage_status in ("adequate", "adequate_with_qualifications")
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.GROUNDED_SYNTHESIS

    def test_cumulative_total_without_linkage_rejected(self) -> None:
        text = (
            "FY 2022-23 ledger approves INR 6 crore while FY 2024-25 budget ledger separately "
            "approves INR 10 crore for Synthetic Conduit C-9."
        )
        claims, ev = _make_single_support_bundle(text)
        _, cov, canon = _run_synthetic(
            "What is the cumulative total approved funding for Synthetic Conduit C-9 across FY 2022-23 and FY 2024-25?",
            text=text,
            claims=claims,
            evidence=ev,
            specialist_role="budget_prioritization",
        )
        assert cov.potential_conflict_detected is False
        assert cov.coverage_status in ("insufficient", "uncertain_applicability")
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE


class TestR52CL04MixedPolarityAndHiddenEvidenceGuard:
    """R52C-L04: mixed polarity requires qualification; empty retained_evidence_ids never falls back."""

    def test_hidden_evidence_fallback_removed_even_with_nonzero_support_count(self) -> None:
        text = "Ward 8 canal desilting allocation of INR 8 crore was approved in FY 2024-25."
        claims, ev = _make_single_support_bundle(text, ev_id="EV-HIDDEN-1", claim_id="CLM-HIDDEN-1")
        _, cov, canon = _run_synthetic(
            "What budget was approved for Ward 8 canal desilting in FY 2024-25?",
            text=text,
            jurisdiction="Ward 8",
            claims=claims,
            evidence=ev,
            specialist_role="budget_prioritization",
        )
        assert cov.coverage_status == "adequate"
        mutated = canon.model_copy(
            update={
                "resource_budget": canon.resource_budget.model_copy(
                    update={"retained_evidence_ids": ()}
                ),
                "model_visible_context": canon.model_visible_context.model_copy(
                    update={"model_visible_support_count": 1}
                ),
            }
        )
        out = AgentOutputValidator().validate(
            mutated,
            {
                "proposed_status": "grounded_synthesis",
                "summary": "Cites unretained evidence.",
                "findings": [
                    {
                        "finding_id": "F-HIDDEN",
                        "statement": "Allocation approved.",
                        "assertion_kind": "affirmative_grounded",
                        "cited_evidence_ids": ["EV-HIDDEN-1"],
                        "cited_chunk_ids": [],
                        "cited_claim_ids": [],
                        "citations": [
                            {
                                "evidence_id": "EV-HIDDEN-1",
                                "chunk_id": "CHK-1",
                                "document_id": "DOC-SYN-1",
                                "page_number": 1,
                            }
                        ],
                        "financial_status": "verified_approved",
                        "policy_status": "not_applicable",
                        "qualifications": [],
                    }
                ],
                "recommendations": [],
                "qualifications": [],
                "information_gaps": [],
                "conflicts": [],
                "model_confidence": 0.9,
            },
        )
        assert out.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
        assert len(out.findings) == 0
        assert out.validation_metadata.rejected_finding_count == 1
        assert "excluded_or_hallucinated_evidence_id:F-HIDDEN" in out.validation_metadata.violations_detected

    def test_chunk_fallback_empty_mv_chunk_ids_does_not_leak(self) -> None:
        text = "Ward 8 canal desilting note."
        _, _, canon = _run_synthetic(
            "What maintenance is documented for Ward 8 canal?",
            text=text,
            jurisdiction="Ward 8",
            specialist_role="infrastructure_planning",
        )
        mutated = canon.model_copy(
            update={
                "resource_budget": canon.resource_budget.model_copy(
                    update={"retained_evidence_ids": ()}
                ),
                "model_visible_context": canon.model_visible_context.model_copy(
                    update={
                        "model_visible_support_count": 1,
                        "model_visible_support_basis": "chunk_text_fallback",
                        "model_visible_chunk_ids": (),
                    }
                ),
            }
        )
        out = AgentOutputValidator().validate(
            mutated,
            {
                "proposed_status": "grounded_synthesis",
                "summary": "Cites unretained chunk.",
                "findings": [
                    {
                        "finding_id": "F-CHK-HIDDEN",
                        "statement": "Channel note.",
                        "assertion_kind": "qualified_observation",
                        "cited_evidence_ids": [],
                        "cited_chunk_ids": ["CHK-1"],
                        "cited_claim_ids": [],
                        "citations": [
                            {
                                "chunk_id": "CHK-1",
                                "document_id": "DOC-SYN-1",
                                "page_number": 1,
                            }
                        ],
                        "financial_status": "not_applicable",
                        "policy_status": "not_applicable",
                        "qualifications": [],
                    }
                ],
                "recommendations": [],
                "qualifications": [],
                "information_gaps": [],
                "conflicts": [],
                "model_confidence": 0.8,
            },
        )
        assert out.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE
        assert len(out.findings) == 0
        assert out.validation_metadata.rejected_finding_count == 1


class TestR52CL05CoverageStatusAndR51Regression:
    """R52C-L05: exact coverage labels and preservation of R5.1 live-capture behavior."""

    def test_r51_positive_and_defect_controls_preserved(self) -> None:
        by_id = {str(s["sample_id"]): s for s in load_r51_live_captures()}
        for sid in ("R51-Q01", "R51-Q02", "R51-Q05", "R51-Q06"):
            rep = replay_r51_capture_offline(by_id[sid])
            assert rep.recomputed_coverage.coverage_status in ("adequate", "adequate_with_qualifications")
        for sid in ("R51-Q07", "R51-Q08", "R51-Q09", "R51-Q17"):
            rep = replay_r51_capture_offline(by_id[sid])
            assert rep.recomputed_coverage.coverage_status in ("insufficient", "scope_mismatch", "partial")
            assert rep.recomputed_coverage.recommended_retrieval_status == "insufficient_evidence"
        rep_q18 = replay_r51_capture_offline(by_id["R51-Q18"])
        assert rep_q18.recomputed_coverage.coverage_status == "partial"
