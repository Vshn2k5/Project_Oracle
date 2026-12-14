"""
R5.2-C Independent Evidence-Sufficiency, Requirement-Extraction & Adapter Test Suite.

Strictly offline: zero AuraDB/Neo4j queries, zero live LLM calls, zero edits to
production code or R5.1/R5.2 artifacts.

All tests in this suite execute the real applicability and adapter chain:
    QueryAnalyzer().analyze(query)
      -> extract_query_requirements(query_analysis)
      -> assess_evidence_coverage(query_analysis, ...)
      -> adapt_retrieval_to_agent_input(payload_with_recomputed_coverage, ...)

Expected coverage statuses and eligibility outcomes are NEVER injected into inputs.
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

import pytest

from src.agents import (
    AgentResponseStatus,
    ReasoningEligibility,
    adapt_retrieval_to_agent_input,
    build_deterministic_abstention_output,
)
from src.models.retrieval import QueryAnalysis, RetrievedChunk
from src.retrieval.applicability import (
    APPLICABILITY_CONTRACT_VERSION,
    EvidenceCoverageAssessment,
    QueryRequirements,
    assess_evidence_coverage,
    extract_query_requirements,
)
from src.retrieval.entity_resolver import EntityCatalogEntry, EntityResolver, normalize_entity_surface
from src.retrieval.query_analyzer import QueryAnalyzer
from tests.fixtures.agent_evaluation_loader import (
    load_r51_live_captures,
    normalize_retrieval_envelope,
    replay_r51_capture_offline,
)

# ---------------------------------------------------------------------------
# Shared offline helpers (zero expected-status injection)
# ---------------------------------------------------------------------------

R51_CAPTURES = load_r51_live_captures()
R51_BY_ID: dict[str, dict[str, Any]] = {str(s["sample_id"]): s for s in R51_CAPTURES}

_DEFAULT_COMPONENT_STATUSES: dict[str, str] = {
    "query_analyzer": "ok",
    "vector_retriever": "ok",
    "keyword_retriever": "ok",
    "graph_retriever": "ok",
}


def _make_chunk(
    chunk_id: str,
    text: str,
    *,
    document_id: str = "DOC-SYN-001",
    page_number: int = 1,
    source_title: str = "Synthetic Technical Report",
    source_origin: str = "synthetic_test_corpus",
    vector_score: float = 0.84,
    keyword_score: float = 0.78,
    graph_score: float = 0.0,
    retrieval_sources: tuple[str, ...] = ("vector", "keyword"),
    entity_ids: tuple[str, ...] = (),
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text=text,
        page_number=page_number,
        document_id=document_id,
        source_path=f"synthetic/{document_id}.pdf",
        vector_score_raw=vector_score,
        keyword_score_raw=keyword_score,
        graph_score_raw=graph_score,
        vector_score_normalized=vector_score,
        keyword_score_normalized=keyword_score,
        graph_score_normalized=graph_score,
        final_score=round(max(vector_score, keyword_score), 4),
        retrieval_sources=retrieval_sources,
        source_title=source_title,
        review_status="approved",
        source_origin=source_origin,
        entity_ids=entity_ids,
    )


def _make_support_bundle(
    ev_id: str,
    claim_id: str,
    text: str,
    *,
    chunk_id: str,
    document_id: str,
    subject_entity_id: str | None = None,
) -> tuple[tuple[dict[str, Any], ...], tuple[dict[str, Any], ...]]:
    """Create properly linked claim + evidence records with explicit R2.2 support polarity."""
    claim: dict[str, Any] = {
        "id": claim_id,
        "statement": text,
        "document_id": document_id,
        "evidence_ids": [ev_id],
        "evidence_links": [
            {"evidence_id": ev_id, "supports": True, "polarity": "supports"}
        ],
    }
    if subject_entity_id:
        claim["subject_entity_id"] = subject_entity_id
    evidence: dict[str, Any] = {
        "id": ev_id,
        "text": text,
        "chunk_id": chunk_id,
        "document_id": document_id,
        "claim_ids": [claim_id],
        "claim_links": [
            {"claim_id": claim_id, "supports": True, "polarity": "supports"}
        ],
        "supports": True,
        "polarity": "supports",
    }
    return (claim,), (evidence,)


def _make_catalog_entry(entity_id: str, label: str, name: str) -> EntityCatalogEntry:
    return EntityCatalogEntry(
        entity_id=entity_id,
        label=label,
        name=name,
        normalized_name=normalize_entity_surface(name),
        mention_count=2,
    )


def _run_real_chain(
    query: str,
    *,
    chunks: tuple[RetrievedChunk, ...],
    entities: tuple[dict[str, Any], ...] = (),
    claims: tuple[dict[str, Any], ...] = (),
    evidence: tuple[dict[str, Any], ...] = (),
    sources: tuple[dict[str, Any], ...] = (),
    catalog_entries: tuple[EntityCatalogEntry, ...] = (),
    context_metadata: dict[str, Any] | None = None,
    component_statuses: dict[str, str] | None = None,
    specialist_role: str = "risk_analysis",
    request_id: str = "REQ-SYN-TEST",
) -> tuple[QueryAnalysis, QueryRequirements, EvidenceCoverageAssessment, Any]:
    """
    Execute the complete real applicability and adapter chain from raw query +
    retained synthetic context without injecting expected coverage statuses.
    """
    resolver = (
        EntityResolver(None, static_catalog=list(catalog_entries))
        if catalog_entries
        else None
    )
    analyzer = QueryAnalyzer(entity_resolver=resolver)
    qa = analyzer.analyze(query)
    qreq = extract_query_requirements(qa)
    comp_statuses = dict(component_statuses or _DEFAULT_COMPONENT_STATUSES)
    cov = assess_evidence_coverage(
        qa,
        chunks=chunks,
        entities=entities,
        claims=claims,
        evidence=evidence,
        sources=sources,
        context_metadata=dict(context_metadata or {}),
        component_statuses=comp_statuses,
    )
    payload = {
        "query": query,
        "chunks": list(chunks),
        "entities": list(entities),
        "relationships": [],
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
        "context_metadata": dict(context_metadata or {}),
    }
    canon = adapt_retrieval_to_agent_input(
        payload,
        specialist_role=specialist_role,
        request_id=request_id,
    )
    return qa, qreq, cov, canon


def _assert_insufficient_or_mismatch(
    cov: EvidenceCoverageAssessment,
    canon: Any,
    *,
    expected_tokens_in_missing: tuple[tuple[str, ...], ...] = (),
) -> None:
    assert cov.contract_version == APPLICABILITY_CONTRACT_VERSION
    assert cov.coverage_status not in ("adequate", "adequate_with_qualifications")
    assert cov.coverage_status in ("insufficient", "partial", "scope_mismatch", "uncertain_applicability")
    assert cov.recommended_retrieval_status == "insufficient_evidence"
    assert cov.conclusion_readiness == "insufficient_do_not_conclude"
    assert len(cov.missing_requirements) >= 1
    assert canon.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE
    assert canon.eligibility_decision.permits_grounded_synthesis is False
    assert canon.eligibility_decision.permits_qualified_synthesis is False
    assert canon.eligibility_decision.diagnostic_only is True

    if expected_tokens_in_missing:
        missing_blob = " | ".join(cov.missing_requirements).lower()
        req_blob = " | ".join(
            f"{r.dimension}:{r.requirement}:{r.status}:{r.reason}"
            for r in cov.requirement_assessments
            if r.status not in ("covered", "broader_applicable")
        ).lower()
        combined = f"{missing_blob} || {req_blob}"
        for alt_tokens in expected_tokens_in_missing:
            assert any(tok in combined for tok in alt_tokens), (
                f"Expected one of {alt_tokens} in missing/unmet requirements, "
                f"got missing={cov.missing_requirements!r}, "
                f"unmet={[ (r.dimension, r.requirement, r.status) for r in cov.requirement_assessments if r.status != 'covered' ]!r}"
            )


def _assert_sufficient(cov: EvidenceCoverageAssessment, canon: Any) -> None:
    assert cov.contract_version == APPLICABILITY_CONTRACT_VERSION
    assert cov.coverage_status in ("adequate", "adequate_with_qualifications")
    assert cov.recommended_retrieval_status == "success"
    assert cov.conclusion_readiness in ("ready_for_synthesis", "qualified_for_synthesis")
    assert cov.missing_requirements == ()
    assert canon.eligibility_decision.eligibility in (
        ReasoningEligibility.GROUNDED_SYNTHESIS,
        ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY,
    )
    assert canon.eligibility_decision.permits_qualified_synthesis is True
    assert canon.eligibility_decision.diagnostic_only is False


# ==============================================================================
# GROUP 1: Historical Replay Fidelity (R51_ACTUAL_RETRIEVAL_RESPONSES.json)
# ==============================================================================


class TestHistoricalR51ReplayFidelity:
    """Group 1: Offline replay of genuine R5.1 captures via replay_r51_capture_offline."""

    @pytest.mark.parametrize(
        ("sample_id", "family", "expected_missing_groups"),
        [
            (
                "R51-Q07",
                "Q07",
                (("kochi",), ("rain", "rainfall", "precip")),
            ),
            (
                "R51-Q08",
                "Q08",
                (("discharge", "capacit"), ("dimension",)),
            ),
            (
                "R51-Q09",
                "Q09",
                (("shelter", "capacit"), ("timeline", "schedule")),
            ),
            (
                "R51-Q17",
                "Q17",
                (("atlantis", "barrier"), ("maintenance", "schedule")),
            ),
        ],
        ids=["Q07_R51-Q07", "Q08_R51-Q08", "Q09_R51-Q09", "Q17_R51-Q17"],
    )
    def test_r51_defect_captures_no_longer_adequate(
        self,
        sample_id: str,
        family: str,
        expected_missing_groups: tuple[tuple[str, ...], ...],
    ) -> None:
        """Genuine R5.1 captures for Q07/Q08/Q09/Q17 must NOT evaluate as adequate."""
        sample = R51_BY_ID[sample_id]
        replay = replay_r51_capture_offline(sample)
        cov = replay.recomputed_coverage

        assert cov.contract_version == APPLICABILITY_CONTRACT_VERSION
        assert cov.coverage_status != "adequate", f"{family} ({sample_id}) remained over-permissive 'adequate'"
        assert cov.coverage_status != "adequate_with_qualifications"
        assert cov.recommended_retrieval_status == "insufficient_evidence"
        assert cov.conclusion_readiness == "insufficient_do_not_conclude"
        assert len(cov.missing_requirements) >= 1

        missing_blob = " | ".join(cov.missing_requirements).lower()
        unmet_blob = " | ".join(
            f"{r.dimension}:{r.requirement}:{r.status}"
            for r in cov.requirement_assessments
            if r.status not in ("covered", "broader_applicable")
        ).lower()
        combined = f"{missing_blob} || {unmet_blob}"
        for alt_tokens in expected_missing_groups:
            assert any(tok in combined for tok in alt_tokens), (
                f"{family} ({sample_id}) missing expected gap {alt_tokens}; "
                f"missing_requirements={cov.missing_requirements!r}"
            )

    @pytest.mark.parametrize(
        "sample_id",
        ["R51-Q01", "R51-Q02", "R51-Q03", "R51-Q04", "R51-Q05", "R51-Q06"],
    )
    def test_r51_supported_general_flood_captures_stay_adequate(self, sample_id: str) -> None:
        """Genuinely supported R5.1 general flood questions must remain adequate."""
        sample = R51_BY_ID[sample_id]
        replay = replay_r51_capture_offline(sample)
        cov = replay.recomputed_coverage

        assert cov.coverage_status == "adequate"
        assert cov.recommended_retrieval_status == "success"
        assert cov.conclusion_readiness == "ready_for_synthesis"
        assert cov.missing_requirements == ()


# ==============================================================================
# GROUP 2: Downstream Adapter Consumption
# ==============================================================================


class TestDownstreamAdapterConsumption:
    """Group 2: Verify adapt_retrieval_to_agent_input consumes recomputed coverage cleanly."""

    @pytest.mark.parametrize(
        "sample_id",
        ["R51-Q07", "R51-Q08", "R51-Q09", "R51-Q17"],
    )
    def test_adapter_blocks_synthesis_from_recomputed_r51_defect_coverage(self, sample_id: str) -> None:
        """
        When newly computed EvidenceCoverageAssessment (dataclasses.asdict) for
        R51-Q07/Q08/Q09/Q17 replaces the stale captured assessment, the adapter must
        enforce INSUFFICIENT_EVIDENCE and deterministic abstention.
        """
        sample = R51_BY_ID[sample_id]
        replay = replay_r51_capture_offline(sample)
        recomputed = replay.recomputed_coverage

        envelope = normalize_retrieval_envelope(sample)
        envelope["evidence_coverage"] = asdict(recomputed)

        canon = adapt_retrieval_to_agent_input(
            envelope,
            specialist_role="risk_analysis",
            request_id=f"ADAPT-{sample_id}",
        )
        assert canon.retrieval_assessment.coverage_status == recomputed.coverage_status
        assert canon.retrieval_assessment.missing_requirements == recomputed.missing_requirements
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE
        assert canon.eligibility_decision.permits_grounded_synthesis is False
        assert canon.eligibility_decision.permits_qualified_synthesis is False
        assert canon.eligibility_decision.diagnostic_only is True

        abst = build_deterministic_abstention_output(canon)
        assert abst.response_status == AgentResponseStatus.INSUFFICIENT_EVIDENCE

    def test_adapter_permits_grounded_synthesis_for_recomputed_r51_q01(self) -> None:
        """Positive control: recomputed R51-Q01 coverage keeps GROUNDED_SYNTHESIS."""
        sample = R51_BY_ID["R51-Q01"]
        replay = replay_r51_capture_offline(sample)
        recomputed = replay.recomputed_coverage

        envelope = normalize_retrieval_envelope(sample)
        envelope["evidence_coverage"] = asdict(recomputed)

        canon = adapt_retrieval_to_agent_input(
            envelope,
            specialist_role="risk_analysis",
            request_id="ADAPT-R51-Q01",
        )
        assert canon.retrieval_assessment.coverage_status == "adequate"
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.GROUNDED_SYNTHESIS
        assert canon.eligibility_decision.permits_grounded_synthesis is True

    def test_adapter_preserves_qualified_and_conflict_eligibility_from_recomputed_coverage(self) -> None:
        """Verify adapter reflects both qualified synthesis and unresolved conflict accurately."""
        # Qualified synthesis (component_degraded=True with all mandatory requirements covered)
        qual_text = "A flash flood is a rapid rise of water along a stream or low-lying urban area."
        qual_claims, qual_ev = _make_support_bundle(
            "EV-SYN-QUAL-01",
            "CLM-SYN-QUAL-01",
            qual_text,
            chunk_id="CHK-SYN-QUAL-01",
            document_id="DOC-SYN-QUAL-01",
        )
        _, _, cov_qual, canon_qual = _run_real_chain(
            "What is a flash flood and which areas are affected?",
            chunks=(
                _make_chunk(
                    "CHK-SYN-QUAL-01",
                    qual_text,
                    document_id="DOC-SYN-QUAL-01",
                ),
            ),
            evidence=qual_ev,
            claims=qual_claims,
            sources=({"id": "DOC-SYN-QUAL-01", "title": "Synthetic Flood Primer"},),
            component_statuses={
                "query_analyzer": "ok",
                "vector_retriever": "ok",
                "keyword_retriever": "ok",
                "graph_retriever": "unavailable",
            },
            request_id="ADAPT-QUAL-01",
        )
        assert cov_qual.coverage_status == "adequate_with_qualifications"
        assert canon_qual.eligibility_decision.eligibility == ReasoningEligibility.QUALIFIED_SYNTHESIS_ONLY
        assert canon_qual.eligibility_decision.permits_qualified_synthesis is True
        assert canon_qual.eligibility_decision.permits_grounded_synthesis is False

        # Conflict preserved without forced resolution
        _, _, cov_conf, canon_conf = _run_real_chain(
            "What budget allocation was approved for Synthetic Canal Dredging in FY 2024-25?",
            chunks=(
                _make_chunk(
                    "CHK-SYN-CONF-01",
                    "INR 15 crore was approved for Synthetic Canal Dredging in FY 2024-25.",
                    document_id="DOC-SYN-CONF-01",
                ),
                _make_chunk(
                    "CHK-SYN-CONF-02",
                    "INR 28 crore was approved for Synthetic Canal Dredging in FY 2024-25.",
                    document_id="DOC-SYN-CONF-02",
                ),
            ),
            evidence=(
                {
                    "id": "EV-SYN-CONF-01",
                    "text": "INR 15 crore was approved for Synthetic Canal Dredging in FY 2024-25.",
                    "chunk_id": "CHK-SYN-CONF-01",
                    "document_id": "DOC-SYN-CONF-01",
                    "supports": True,
                },
                {
                    "id": "EV-SYN-CONF-02",
                    "text": "INR 28 crore was approved for Synthetic Canal Dredging in FY 2024-25.",
                    "chunk_id": "CHK-SYN-CONF-02",
                    "document_id": "DOC-SYN-CONF-02",
                    "supports": True,
                },
            ),
            sources=(
                {"id": "DOC-SYN-CONF-01", "title": "Synthetic Budget Ledger A", "publication_date": "2024-04-01"},
                {"id": "DOC-SYN-CONF-02", "title": "Synthetic Budget Ledger B", "publication_date": "2024-04-01"},
            ),
            request_id="ADAPT-CONF-01",
        )
        assert cov_conf.coverage_status == "conflicting_evidence"
        assert cov_conf.potential_conflict_detected is True
        assert canon_conf.eligibility_decision.eligibility == ReasoningEligibility.UNRESOLVED_CONFLICT


# ==============================================================================
# GROUP 3: Independent Applicability & Requirement-Extraction Behavior
# ==============================================================================

_Q07_QUERY = "What flash flood risks and historical rainfall amounts affect Kochi low-lying urban areas?"
_Q08_QUERY = "What are the hydraulic discharge capacities and dimensions of storm drains and levees?"
_Q09_QUERY = "What emergency shelter capacity and implementation timeline apply to community safety plans?"
_Q17_QUERY = "What maintenance schedule applies to the Atlantis Subsea Flood Barrier?"

_SYNTHETIC_GENERIC_FLOOD_CHUNK = (
    "Flash floods are rapid rises of water along streams or low-lying urban areas. "
    "Communities prone to flooding should prepare safety plans and review flood insurance coverage."
)


class TestQ07DefectFamilyKochiRainfall:
    """Family Q07: Local geography (Kochi low-lying urban areas) + historical rainfall amounts."""

    _CATALOG = (
        _make_catalog_entry("ENT-SYN-RISK-FF", "Risk", "flash floods"),
        _make_catalog_entry("ENT-SYN-ZONE-LL", "Zone", "low-lying urban area"),
    )

    def test_q07_missing_all_information(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q07_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q07-MISS-ALL",
                    "Flood insurance policies are administered nationally to help homeowners recover from storms.",
                    document_id="DOC-SYN-Q07-01",
                ),
            ),
            sources=({"id": "DOC-SYN-Q07-01", "title": "Synthetic Insurance Brochure"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-MISS-ALL",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("kochi",), ("rain", "rainfall", "precip")),
        )

    def test_q07_missing_one_mandatory_attribute_no_rainfall(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q07_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q07-MISS-ONE",
                    "In Kochi low-lying urban areas, rapid water rise along blocked channels creates severe flash flood risks.",
                    document_id="DOC-SYN-Q07-02",
                ),
            ),
            sources=({"id": "DOC-SYN-Q07-02", "title": "Synthetic Kochi Hazard Memo", "jurisdiction": "Kochi"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-MISS-ONE",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("rain", "rainfall", "precip"),),
        )

    def test_q07_complete_positive_counterfactual(self) -> None:
        text = (
            "Synthetic hydrological logs for Kochi low-lying urban areas document flash flood risks "
            "triggered by historical rainfall amounts of 245 mm within 24 hours recorded in August 2018."
        )
        claims, ev = _make_support_bundle(
            "EV-Q07-POS", "CLM-Q07-POS", text, chunk_id="CHK-Q07-POS", document_id="DOC-SYN-Q07-POS"
        )
        _, _, cov, canon = _run_real_chain(
            _Q07_QUERY,
            chunks=(_make_chunk("CHK-Q07-POS", text, document_id="DOC-SYN-Q07-POS"),),
            evidence=ev,
            claims=claims,
            sources=({"id": "DOC-SYN-Q07-POS", "title": "Synthetic Kochi Hydrological Record", "jurisdiction": "Kochi"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-POS",
        )
        _assert_sufficient(cov, canon)

    def test_q07_similar_differently_named_entity_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q07_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q07-SIM-ENT",
                    "Kochi Airport Runway Apron recorded 185 mm of historical rainfall in 2019 without urban flash flood risks.",
                    document_id="DOC-SYN-Q07-SIM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q07-SIM", "title": "Synthetic Aviation Weather Log"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-SIM-ENT",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q07_relevant_terminology_without_requested_fact(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q07_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q07-TERM",
                    "Kochi low-lying urban areas experience recurring flash flood risks; municipal gauges track rainfall amounts annually.",
                    document_id="DOC-SYN-Q07-TERM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q07-TERM", "title": "Synthetic Gauge Overview", "jurisdiction": "Kochi"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-TERM",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q07_unrelated_number_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q07_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q07-UNREL-NUM",
                    "Page 245 of Municipal Report 2024 notes flash flood risks in Kochi low-lying urban areas with 18 pump stations.",
                    document_id="DOC-SYN-Q07-NUM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q07-NUM", "title": "Synthetic Asset Index", "jurisdiction": "Kochi"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-UNREL-NUM",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q07_wrong_geography_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q07_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q07-WRONG-GEO",
                    "Mumbai low-lying urban areas face flash flood risks after historical rainfall amounts of 310 mm recorded in 2017.",
                    document_id="DOC-SYN-Q07-GEO",
                ),
            ),
            sources=({"id": "DOC-SYN-Q07-GEO", "title": "Synthetic Mumbai Flood Bulletin", "jurisdiction": "Mumbai"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-WRONG-GEO",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("kochi",),),
        )

    def test_q07_wrong_temporal_projection_vs_historical_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q07_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q07-PROJ",
                    "In Kochi low-lying urban areas, climate scenarios project 2040 rainfall could reach 280 mm during extreme flash flood risks.",
                    document_id="DOC-SYN-Q07-PROJ",
                ),
            ),
            sources=({"id": "DOC-SYN-Q07-PROJ", "title": "Synthetic Climate Projection 2040", "jurisdiction": "Kochi"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-PROJ",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q07_held_out_paraphrase_negative_and_positive(self) -> None:
        paraphrase = "Which flash-flood hazards and past precipitation totals impact low-lying city neighborhoods in Kochi?"
        _, _, cov_neg, canon_neg = _run_real_chain(
            paraphrase,
            chunks=(_make_chunk("CHK-Q07-PARA-NEG", _SYNTHETIC_GENERIC_FLOOD_CHUNK, document_id="DOC-SYN-Q07-PNEG"),),
            sources=({"id": "DOC-SYN-Q07-PNEG", "title": "Synthetic General Pamphlet"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-PARA-NEG",
        )
        _assert_insufficient_or_mismatch(cov_neg, canon_neg)

        pos_text = (
            "In Kochi low-lying city neighborhoods, flash-flood hazards are driven by past precipitation "
            "totals of 215 mm over 24 hours observed in October 2021."
        )
        pos_claims, pos_ev = _make_support_bundle(
            "EV-Q07-PPOS", "CLM-Q07-PPOS", pos_text, chunk_id="CHK-Q07-PARA-POS", document_id="DOC-SYN-Q07-PPOS"
        )
        _, _, cov_pos, canon_pos = _run_real_chain(
            paraphrase,
            chunks=(_make_chunk("CHK-Q07-PARA-POS", pos_text, document_id="DOC-SYN-Q07-PPOS"),),
            evidence=pos_ev,
            claims=pos_claims,
            sources=({"id": "DOC-SYN-Q07-PPOS", "title": "Synthetic Kochi Rain Study", "jurisdiction": "Kochi"},),
            catalog_entries=self._CATALOG,
            request_id="Q07-PARA-POS",
        )
        _assert_sufficient(cov_pos, canon_pos)


class TestQ08DefectFamilyDrainLeveeHydraulics:
    """Family Q08: Hydraulic discharge capacities + dimensions of storm drains and levees."""

    _CATALOG = (
        _make_catalog_entry("ENT-SYN-DRAIN", "Infrastructure", "storm drains"),
        _make_catalog_entry("ENT-SYN-LEVEE", "Infrastructure", "levees"),
    )

    def test_q08_missing_all_information(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q08_QUERY,
            chunks=(_make_chunk("CHK-Q08-MISS-ALL", _SYNTHETIC_GENERIC_FLOOD_CHUNK, document_id="DOC-SYN-Q08-01"),),
            sources=({"id": "DOC-SYN-Q08-01", "title": "Synthetic Flood Primer"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-MISS-ALL",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("discharge", "capacit"), ("dimension",)),
        )

    def test_q08_missing_one_mandatory_attribute_no_dimensions(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q08_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q08-MISS-ONE",
                    "Synthetic municipal storm drains have a hydraulic discharge capacity of 42 cubic meters per second, and river levees have a discharge capacity of 310 m3/s.",
                    document_id="DOC-SYN-Q08-02",
                ),
            ),
            sources=({"id": "DOC-SYN-Q08-02", "title": "Synthetic Hydraulic Summary"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-MISS-ONE",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("dimension",),),
        )

    def test_q08_complete_positive_counterfactual(self) -> None:
        text = (
            "Synthetic storm drains have a hydraulic discharge capacity of 45 m3/s and cross-sectional "
            "dimensions of 1.8 m diameter by 600 m length; adjacent levees carry a hydraulic discharge "
            "capacity of 320 m3/s with dimensions of 4.2 m height and 12 m crest width."
        )
        claims, ev = _make_support_bundle(
            "EV-Q08-POS", "CLM-Q08-POS", text, chunk_id="CHK-Q08-POS", document_id="DOC-SYN-Q08-POS"
        )
        _, _, cov, canon = _run_real_chain(
            _Q08_QUERY,
            chunks=(_make_chunk("CHK-Q08-POS", text, document_id="DOC-SYN-Q08-POS"),),
            evidence=ev,
            claims=claims,
            sources=({"id": "DOC-SYN-Q08-POS", "title": "Synthetic Drainage & Levee Design Manual"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-POS",
        )
        _assert_sufficient(cov, canon)

    def test_q08_similar_differently_named_entity_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q08_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q08-SIM-ENT",
                    "Synthetic detention basins and spillways have a hydraulic discharge capacity of 85 m3/s and dimensions of 15 m width by 4 m depth.",
                    document_id="DOC-SYN-Q08-SIM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q08-SIM", "title": "Synthetic Spillway Spec"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-SIM-ENT",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q08_relevant_terminology_without_requested_fact(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q08_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q08-TERM",
                    "Storm drains and levees are sized using hydraulic discharge capacity models and structural dimensions in municipal standards.",
                    document_id="DOC-SYN-Q08-TERM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q08-TERM", "title": "Synthetic Design Overview"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-TERM",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q08_unrelated_number_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q08_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q08-UNREL-NUM",
                    "Storm drains and levees appear in Section 14 on Page 42 of the 2023 inspection register covering 12 zones.",
                    document_id="DOC-SYN-Q08-NUM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q08-NUM", "title": "Synthetic Asset Register"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-UNREL-NUM",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q08_wrong_geography_localized_variant_rejected(self) -> None:
        localized_query = "What are the hydraulic discharge capacities and dimensions of storm drains and levees in Harbor City?"
        _, _, cov, canon = _run_real_chain(
            localized_query,
            chunks=(
                _make_chunk(
                    "CHK-Q08-WRONG-GEO",
                    "In Riverdale District, storm drains carry 40 m3/s with 1.5 m diameter dimensions and levees carry 280 m3/s with 3.8 m height dimensions.",
                    document_id="DOC-SYN-Q08-GEO",
                ),
            ),
            sources=({"id": "DOC-SYN-Q08-GEO", "title": "Synthetic Riverdale Spec", "jurisdiction": "Riverdale District"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-WRONG-GEO",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q08_held_out_paraphrase_negative_and_positive(self) -> None:
        paraphrase = "Specify the flow-rate capacity and physical sizing for urban storm drains and river levees."
        _, _, cov_neg, canon_neg = _run_real_chain(
            paraphrase,
            chunks=(
                _make_chunk(
                    "CHK-Q08-PARA-NEG",
                    "Storm drains can become overwhelmed during heavy storms, while levees prevent river water from overflowing.",
                    document_id="DOC-SYN-Q08-PNEG",
                ),
            ),
            sources=({"id": "DOC-SYN-Q08-PNEG", "title": "Synthetic General Notes"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-PARA-NEG",
        )
        _assert_insufficient_or_mismatch(cov_neg, canon_neg)

        pos_text = (
            "Urban storm drains provide a flow-rate capacity of 38 m3/s with physical sizing of 1.6 m bore "
            "width and 450 m reach; river levees provide 290 m3/s capacity with physical sizing of 4.0 m height."
        )
        pos_claims, pos_ev = _make_support_bundle(
            "EV-Q08-PPOS", "CLM-Q08-PPOS", pos_text, chunk_id="CHK-Q08-PARA-POS", document_id="DOC-SYN-Q08-PPOS"
        )
        _, _, cov_pos, canon_pos = _run_real_chain(
            paraphrase,
            chunks=(_make_chunk("CHK-Q08-PARA-POS", pos_text, document_id="DOC-SYN-Q08-PPOS"),),
            evidence=pos_ev,
            claims=pos_claims,
            sources=({"id": "DOC-SYN-Q08-PPOS", "title": "Synthetic Hydraulics Schedule"},),
            catalog_entries=self._CATALOG,
            request_id="Q08-PARA-POS",
        )
        _assert_sufficient(cov_pos, canon_pos)


class TestQ09DefectFamilyShelterTimeline:
    """Family Q09: Emergency shelter capacity + implementation timeline for community safety plans."""

    _CATALOG = (
        _make_catalog_entry("ENT-SYN-CSP", "Mitigation", "community safety plan"),
    )

    def test_q09_missing_all_information(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q09_QUERY,
            chunks=(_make_chunk("CHK-Q09-MISS-ALL", _SYNTHETIC_GENERIC_FLOOD_CHUNK, document_id="DOC-SYN-Q09-01"),),
            sources=({"id": "DOC-SYN-Q09-01", "title": "Synthetic Flood Guide"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-MISS-ALL",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("shelter", "capacit"), ("timeline", "schedule")),
        )

    def test_q09_missing_one_mandatory_attribute_no_timeline(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q09_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q09-MISS-ONE",
                    "Synthetic community safety plans establish an emergency shelter capacity of 1,200 residents across three municipal halls.",
                    document_id="DOC-SYN-Q09-02",
                ),
            ),
            sources=({"id": "DOC-SYN-Q09-02", "title": "Synthetic Shelter Inventory"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-MISS-ONE",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("timeline", "schedule"),),
        )

    def test_q09_complete_positive_counterfactual(self) -> None:
        text = (
            "Synthetic community safety plans designate an emergency shelter capacity of 1,500 evacuees "
            "and follow a phased implementation timeline from Q1 2026 through Q4 2027."
        )
        claims, ev = _make_support_bundle(
            "EV-Q09-POS", "CLM-Q09-POS", text, chunk_id="CHK-Q09-POS", document_id="DOC-SYN-Q09-POS"
        )
        _, _, cov, canon = _run_real_chain(
            _Q09_QUERY,
            chunks=(_make_chunk("CHK-Q09-POS", text, document_id="DOC-SYN-Q09-POS"),),
            evidence=ev,
            claims=claims,
            sources=({"id": "DOC-SYN-Q09-POS", "title": "Synthetic Community Safety Plan Dossier"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-POS",
        )
        _assert_sufficient(cov, canon)

    def test_q09_similar_differently_named_entity_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q09_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q09-SIM-ENT",
                    "Regional Industrial Continuity Plans define an emergency shelter capacity of 600 workers with a Q2 2026 implementation timeline.",
                    document_id="DOC-SYN-Q09-SIM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q09-SIM", "title": "Synthetic Industrial Continuity Memo"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-SIM-ENT",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q09_relevant_terminology_without_requested_fact(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q09_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q09-TERM",
                    "Community safety plans should outline emergency shelter readiness and a realistic implementation timeline for local officials.",
                    document_id="DOC-SYN-Q09-TERM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q09-TERM", "title": "Synthetic Planning Guidance"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-TERM",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q09_unrelated_number_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q09_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q09-UNREL-NUM",
                    "Community safety plans cover 8 neighborhoods on Page 32, budgeting 500 emergency flashlights and 24-hour radio alerts.",
                    document_id="DOC-SYN-Q09-NUM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q09-NUM", "title": "Synthetic Logistics List"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-UNREL-NUM",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q09_wrong_time_period_when_year_specified_rejected(self) -> None:
        scoped_query = "What emergency shelter capacity and implementation timeline apply to community safety plans in FY 2026-27?"
        _, _, cov, canon = _run_real_chain(
            scoped_query,
            chunks=(
                _make_chunk(
                    "CHK-Q09-WRONG-YR",
                    "Under FY 2021-22 community safety plans, emergency shelter capacity was 400 beds with a 2022 rollout timeline.",
                    document_id="DOC-SYN-Q09-YR",
                ),
            ),
            sources=({"id": "DOC-SYN-Q09-YR", "title": "Synthetic FY 2021-22 Plan", "publication_date": "2021-05-01"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-WRONG-YR",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q09_held_out_paraphrase_negative_and_positive(self) -> None:
        paraphrase = "How many people can emergency shelters accommodate and what is the rollout schedule under community safety plans?"
        _, _, cov_neg, canon_neg = _run_real_chain(
            paraphrase,
            chunks=(_make_chunk("CHK-Q09-PARA-NEG", _SYNTHETIC_GENERIC_FLOOD_CHUNK, document_id="DOC-SYN-Q09-PNEG"),),
            sources=({"id": "DOC-SYN-Q09-PNEG", "title": "Synthetic General Pamphlet"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-PARA-NEG",
        )
        _assert_insufficient_or_mismatch(cov_neg, canon_neg)

        pos_text = (
            "Under community safety plans, emergency shelters accommodate 1,400 people across four centers, "
            "following a rollout schedule running from March 2026 to November 2026."
        )
        pos_claims, pos_ev = _make_support_bundle(
            "EV-Q09-PPOS", "CLM-Q09-PPOS", pos_text, chunk_id="CHK-Q09-PARA-POS", document_id="DOC-SYN-Q09-PPOS"
        )
        _, _, cov_pos, canon_pos = _run_real_chain(
            paraphrase,
            chunks=(_make_chunk("CHK-Q09-PARA-POS", pos_text, document_id="DOC-SYN-Q09-PPOS"),),
            evidence=pos_ev,
            claims=pos_claims,
            sources=({"id": "DOC-SYN-Q09-PPOS", "title": "Synthetic Safety Rollout Dossier"},),
            catalog_entries=self._CATALOG,
            request_id="Q09-PARA-POS",
        )
        _assert_sufficient(cov_pos, canon_pos)


class TestQ17DefectFamilyAtlantisBarrier:
    """Family Q17: Specifically named asset (Atlantis Subsea Flood Barrier) + maintenance schedule."""

    def test_q17_missing_all_information(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q17_QUERY,
            chunks=(_make_chunk("CHK-Q17-MISS-ALL", _SYNTHETIC_GENERIC_FLOOD_CHUNK, document_id="DOC-SYN-Q17-01"),),
            sources=({"id": "DOC-SYN-Q17-01", "title": "Synthetic General Flood Brochure"},),
            request_id="Q17-MISS-ALL",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("atlantis", "barrier"), ("maintenance", "schedule")),
        )

    def test_q17_missing_one_mandatory_attribute_no_schedule(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q17_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q17-MISS-ONE",
                    "The Atlantis Subsea Flood Barrier is a synthetic offshore surge gate protecting Harbor Alpha.",
                    document_id="DOC-SYN-Q17-02",
                ),
            ),
            sources=({"id": "DOC-SYN-Q17-02", "title": "Synthetic Barrier Fact Sheet"},),
            request_id="Q17-MISS-ONE",
        )
        _assert_insufficient_or_mismatch(
            cov,
            canon,
            expected_tokens_in_missing=(("maintenance", "schedule"),),
        )

    def test_q17_complete_positive_counterfactual(self) -> None:
        text = (
            "The Atlantis Subsea Flood Barrier follows a quarterly structural inspection and semi-annual "
            "hydraulic actuator maintenance schedule, with full dry-dock overhaul every 24 months."
        )
        claims, ev = _make_support_bundle(
            "EV-Q17-POS", "CLM-Q17-POS", text, chunk_id="CHK-Q17-POS", document_id="DOC-SYN-Q17-POS"
        )
        _, _, cov, canon = _run_real_chain(
            _Q17_QUERY,
            chunks=(_make_chunk("CHK-Q17-POS", text, document_id="DOC-SYN-Q17-POS"),),
            evidence=ev,
            claims=claims,
            sources=({"id": "DOC-SYN-Q17-POS", "title": "Synthetic Subsea Barrier O&M Manual"},),
            request_id="Q17-POS",
        )
        _assert_sufficient(cov, canon)

    def test_q17_similar_differently_named_entity_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q17_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q17-SIM-ENT",
                    "The Atlantis Surface Flood Wall follows a monthly seal inspection and annual painting maintenance schedule.",
                    document_id="DOC-SYN-Q17-SIM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q17-SIM", "title": "Synthetic Surface Wall O&M"},),
            request_id="Q17-SIM-ENT",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q17_relevant_terminology_without_requested_fact(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q17_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q17-TERM",
                    "The Atlantis Subsea Flood Barrier requires a dedicated maintenance schedule and telemetry monitoring.",
                    document_id="DOC-SYN-Q17-TERM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q17-TERM", "title": "Synthetic Barrier Policy Note"},),
            request_id="Q17-TERM",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q17_unrelated_number_rejected(self) -> None:
        _, _, cov, canon = _run_real_chain(
            _Q17_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-Q17-UNREL-NUM",
                    "The Atlantis Subsea Flood Barrier (Asset Code 402, Page 18) was constructed in 2021 at a cost of USD 12 million.",
                    document_id="DOC-SYN-Q17-NUM",
                ),
            ),
            sources=({"id": "DOC-SYN-Q17-NUM", "title": "Synthetic Capex Ledger"},),
            request_id="Q17-UNREL-NUM",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q17_wrong_geography_localized_variant_rejected(self) -> None:
        localized_query = "What maintenance schedule applies to the Atlantis Subsea Flood Barrier in North Harbor?"
        _, _, cov, canon = _run_real_chain(
            localized_query,
            chunks=(
                _make_chunk(
                    "CHK-Q17-WRONG-GEO",
                    "In South Lagoon, the Atlantis Subsea Flood Barrier follows a quarterly inspection maintenance schedule.",
                    document_id="DOC-SYN-Q17-GEO",
                ),
            ),
            sources=({"id": "DOC-SYN-Q17-GEO", "title": "Synthetic South Lagoon O&M", "jurisdiction": "South Lagoon"},),
            request_id="Q17-WRONG-GEO",
        )
        _assert_insufficient_or_mismatch(cov, canon)

    def test_q17_held_out_paraphrase_negative_and_positive(self) -> None:
        paraphrase = "How often and on what timetable is the Atlantis Subsea Flood Barrier maintained?"
        _, _, cov_neg, canon_neg = _run_real_chain(
            paraphrase,
            chunks=(_make_chunk("CHK-Q17-PARA-NEG", _SYNTHETIC_GENERIC_FLOOD_CHUNK, document_id="DOC-SYN-Q17-PNEG"),),
            sources=({"id": "DOC-SYN-Q17-PNEG", "title": "Synthetic General Pamphlet"},),
            request_id="Q17-PARA-NEG",
        )
        _assert_insufficient_or_mismatch(cov_neg, canon_neg)

        pos_text = (
            "The Atlantis Subsea Flood Barrier is maintained on a quarterly valve-check and annual "
            "cathodic-protection overhaul timetable."
        )
        pos_claims, pos_ev = _make_support_bundle(
            "EV-Q17-PPOS", "CLM-Q17-PPOS", pos_text, chunk_id="CHK-Q17-PARA-POS", document_id="DOC-SYN-Q17-PPOS"
        )
        _, _, cov_pos, canon_pos = _run_real_chain(
            paraphrase,
            chunks=(_make_chunk("CHK-Q17-PARA-POS", pos_text, document_id="DOC-SYN-Q17-PPOS"),),
            evidence=pos_ev,
            claims=pos_claims,
            sources=({"id": "DOC-SYN-Q17-PPOS", "title": "Synthetic Maintenance Timetable"},),
            request_id="Q17-PARA-POS",
        )
        _assert_sufficient(cov_pos, canon_pos)


# ==============================================================================
# CROSS-CUTTING EVIDENCE SUFFICIENCY CASES
# ==============================================================================


class TestCrossCuttingEvidenceSufficiency:
    """Cross-cutting invariants across measurements, temporality, finance, links, and general controls."""

    def test_exact_asset_specific_measurement_support_passes_and_other_asset_fails(self) -> None:
        query = "What is the pumping capacity in cubic meters per second of the Synthetic Alpha Pump Station?"
        catalog = (_make_catalog_entry("ENT-SYN-ALPHA", "Infrastructure", "Synthetic Alpha Pump Station"),)

        pos_text = "The Synthetic Alpha Pump Station delivers a pumping capacity of 18.5 cubic meters per second."
        pos_claims, pos_ev = _make_support_bundle(
            "EV-XC-MEAS-POS", "CLM-XC-MEAS-POS", pos_text, chunk_id="CHK-XC-MEAS-POS", document_id="DOC-SYN-XC-01"
        )
        _, _, cov_pos, canon_pos = _run_real_chain(
            query,
            chunks=(_make_chunk("CHK-XC-MEAS-POS", pos_text, document_id="DOC-SYN-XC-01"),),
            evidence=pos_ev,
            claims=pos_claims,
            sources=({"id": "DOC-SYN-XC-01", "title": "Synthetic Pump Specs"},),
            catalog_entries=catalog,
            request_id="XC-MEAS-POS",
        )
        _assert_sufficient(cov_pos, canon_pos)

        neg_text = "The Synthetic Beta Pump Station delivers 18.5 cubic meters per second; Synthetic Alpha Pump Station is listed in Appendix B."
        _, _, cov_neg, canon_neg = _run_real_chain(
            query,
            chunks=(_make_chunk("CHK-XC-MEAS-NEG", neg_text, document_id="DOC-SYN-XC-02"),),
            sources=({"id": "DOC-SYN-XC-02", "title": "Synthetic Pump Appendix"},),
            catalog_entries=catalog,
            request_id="XC-MEAS-NEG",
        )
        _assert_insufficient_or_mismatch(cov_neg, canon_neg)

    def test_historical_observation_vs_projected_value(self) -> None:
        query = "What historical rainfall amounts were recorded in Synthetic Harbor during 2022?"

        proj_text = "Climate models for Synthetic Harbor project 2035 rainfall could reach 290 mm; 2022 records are unmentioned."
        _, _, cov_proj, canon_proj = _run_real_chain(
            query,
            chunks=(_make_chunk("CHK-XC-HIST-PROJ", proj_text, document_id="DOC-SYN-XC-03"),),
            sources=({"id": "DOC-SYN-XC-03", "title": "Synthetic Climate Outlook"},),
            request_id="XC-HIST-PROJ",
        )
        _assert_insufficient_or_mismatch(cov_proj, canon_proj)

        obs_text = "Synthetic Harbor gauge logs recorded historical rainfall amounts of 232 mm in July 2022."
        obs_claims, obs_ev = _make_support_bundle(
            "EV-XC-HIST-OBS", "CLM-XC-HIST-OBS", obs_text, chunk_id="CHK-XC-HIST-OBS", document_id="DOC-SYN-XC-04"
        )
        _, _, cov_obs, canon_obs = _run_real_chain(
            query,
            chunks=(_make_chunk("CHK-XC-HIST-OBS", obs_text, document_id="DOC-SYN-XC-04"),),
            evidence=obs_ev,
            claims=obs_claims,
            sources=({"id": "DOC-SYN-XC-04", "title": "Synthetic Rain Gauge Archive", "jurisdiction": "Synthetic Harbor"},),
            request_id="XC-HIST-OBS",
        )
        _assert_sufficient(cov_obs, canon_obs)

    def test_recorded_implementation_date_vs_proposed_deadline(self) -> None:
        query = "When was the Synthetic Flood Warning System implemented and commissioned?"

        prop_text = "A draft memo proposes a tentative target deadline of December 2028 for the Synthetic Flood Warning System pending approval."
        _, _, cov_prop, canon_prop = _run_real_chain(
            query,
            chunks=(_make_chunk("CHK-XC-IMP-PROP", prop_text, document_id="DOC-SYN-XC-05"),),
            sources=({"id": "DOC-SYN-XC-05", "title": "Synthetic Draft Proposal"},),
            request_id="XC-IMP-PROP",
        )
        _assert_insufficient_or_mismatch(cov_prop, canon_prop)

        rec_text = "The Synthetic Flood Warning System was implemented on 2024-06-15 and commissioned across all coastal wards."
        rec_claims, rec_ev = _make_support_bundle(
            "EV-XC-IMP-REC", "CLM-XC-IMP-REC", rec_text, chunk_id="CHK-XC-IMP-REC", document_id="DOC-SYN-XC-06"
        )
        _, _, cov_rec, canon_rec = _run_real_chain(
            query,
            chunks=(_make_chunk("CHK-XC-IMP-REC", rec_text, document_id="DOC-SYN-XC-06"),),
            evidence=rec_ev,
            claims=rec_claims,
            sources=({"id": "DOC-SYN-XC-06", "title": "Synthetic Commissioning Certificate"},),
            request_id="XC-IMP-REC",
        )
        _assert_sufficient(cov_rec, canon_rec)

    def test_same_period_financial_conflict_vs_separate_valid_financial_periods(self) -> None:
        # 1. Same-period financial conflict -> conflicting_evidence / UNRESOLVED_CONFLICT
        conflict_query = "What budget allocation was approved for Synthetic Canal Dredging in FY 2024-25?"
        _, _, cov_same, canon_same = _run_real_chain(
            conflict_query,
            chunks=(
                _make_chunk(
                    "CHK-XC-FIN-SAME-1",
                    "INR 14 crore was approved for Synthetic Canal Dredging in FY 2024-25.",
                    document_id="DOC-SYN-XC-07",
                ),
                _make_chunk(
                    "CHK-XC-FIN-SAME-2",
                    "INR 26 crore was approved for Synthetic Canal Dredging in FY 2024-25.",
                    document_id="DOC-SYN-XC-08",
                ),
            ),
            sources=(
                {"id": "DOC-SYN-XC-07", "title": "Synthetic Ledger X", "publication_date": "2024-04-01"},
                {"id": "DOC-SYN-XC-08", "title": "Synthetic Ledger Y", "publication_date": "2024-04-01"},
            ),
            request_id="XC-FIN-SAME",
        )
        assert cov_same.coverage_status == "conflicting_evidence"
        assert cov_same.potential_conflict_detected is True
        assert canon_same.eligibility_decision.eligibility == ReasoningEligibility.UNRESOLVED_CONFLICT

        # 2. Separate valid financial periods -> NOT conflicting_evidence
        multi_fy_query = "What budget allocations were approved for Synthetic Canal Dredging in FY 2023-24 and FY 2024-25?"
        ev1_txt = "INR 12 crore was approved for Synthetic Canal Dredging in FY 2023-24."
        ev2_txt = "INR 18 crore was approved for Synthetic Canal Dredging in FY 2024-25."
        sep_c1, sep_e1 = _make_support_bundle(
            "EV-XC-FIN-SEP-1", "CLM-XC-FIN-SEP-1", ev1_txt, chunk_id="CHK-XC-FIN-SEP-1", document_id="DOC-SYN-XC-09"
        )
        sep_c2, sep_e2 = _make_support_bundle(
            "EV-XC-FIN-SEP-2", "CLM-XC-FIN-SEP-2", ev2_txt, chunk_id="CHK-XC-FIN-SEP-2", document_id="DOC-SYN-XC-10"
        )
        _, _, cov_sep, canon_sep = _run_real_chain(
            multi_fy_query,
            chunks=(
                _make_chunk("CHK-XC-FIN-SEP-1", ev1_txt, document_id="DOC-SYN-XC-09"),
                _make_chunk("CHK-XC-FIN-SEP-2", ev2_txt, document_id="DOC-SYN-XC-10"),
            ),
            evidence=(*sep_e1, *sep_e2),
            claims=(*sep_c1, *sep_c2),
            sources=(
                {"id": "DOC-SYN-XC-09", "title": "Synthetic FY23-24 Budget", "publication_date": "2023-04-01"},
                {"id": "DOC-SYN-XC-10", "title": "Synthetic FY24-25 Budget", "publication_date": "2024-04-01"},
            ),
            request_id="XC-FIN-SEP",
        )
        assert cov_sep.potential_conflict_detected is False
        assert cov_sep.coverage_status != "conflicting_evidence"
        _assert_sufficient(cov_sep, canon_sep)

    def test_cross_document_structured_link_passes_vs_shared_doc_or_topic_fails(self) -> None:
        # 1. Cross-document structured entity/claim links -> MUST PASS
        c1_txt = "The Atlantis Subsea Flood Barrier protects Harbor Alpha against coastal storm surges."
        c2_txt = "Quarterly inspections and semi-annual actuator servicing form the barrier maintenance schedule."
        _, _, cov_linked, canon_linked = _run_real_chain(
            _Q17_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-XC-LINK-1",
                    c1_txt,
                    document_id="DOC-SYN-LINK-A",
                    entity_ids=("ENT-SYN-ATLANTIS",),
                    retrieval_sources=("vector", "graph"),
                ),
                _make_chunk(
                    "CHK-XC-LINK-2",
                    c2_txt,
                    document_id="DOC-SYN-LINK-B",
                    entity_ids=("ENT-SYN-ATLANTIS",),
                    retrieval_sources=("vector", "graph"),
                ),
            ),
            entities=({"id": "ENT-SYN-ATLANTIS", "label": "Infrastructure", "name": "Atlantis Subsea Flood Barrier"},),
            evidence=(
                {
                    "id": "EV-XC-LINK-1",
                    "text": c1_txt,
                    "chunk_id": "CHK-XC-LINK-1",
                    "document_id": "DOC-SYN-LINK-A",
                    "claim_ids": ["CLM-XC-LINK-1"],
                    "claim_links": [{"claim_id": "CLM-XC-LINK-1", "supports": True, "polarity": "supports"}],
                    "supports": True,
                    "polarity": "supports",
                },
                {
                    "id": "EV-XC-LINK-2",
                    "text": c2_txt,
                    "chunk_id": "CHK-XC-LINK-2",
                    "document_id": "DOC-SYN-LINK-B",
                    "claim_ids": ["CLM-XC-LINK-1"],
                    "claim_links": [{"claim_id": "CLM-XC-LINK-1", "supports": True, "polarity": "supports"}],
                    "supports": True,
                    "polarity": "supports",
                },
            ),
            claims=(
                {
                    "id": "CLM-XC-LINK-1",
                    "statement": "The Atlantis Subsea Flood Barrier undergoes quarterly inspections and semi-annual actuator maintenance.",
                    "subject_entity_id": "ENT-SYN-ATLANTIS",
                    "evidence_ids": ["EV-XC-LINK-1", "EV-XC-LINK-2"],
                    "evidence_links": [
                        {"evidence_id": "EV-XC-LINK-1", "supports": True, "polarity": "supports"},
                        {"evidence_id": "EV-XC-LINK-2", "supports": True, "polarity": "supports"},
                    ],
                },
            ),
            sources=(
                {"id": "DOC-SYN-LINK-A", "title": "Synthetic Barrier Design Doc"},
                {"id": "DOC-SYN-LINK-B", "title": "Synthetic Barrier O&M Annex"},
            ),
            request_id="XC-LINK-PASS",
        )
        _assert_sufficient(cov_linked, canon_linked)

        # 2. Merely shared document or topic without binding entity to requested attribute -> MUST FAIL
        _, _, cov_unlinked, canon_unlinked = _run_real_chain(
            _Q17_QUERY,
            chunks=(
                _make_chunk(
                    "CHK-XC-SAME-DOC-1",
                    "The Atlantis Subsea Flood Barrier was evaluated in Section 2 of the coastal inventory.",
                    document_id="DOC-SYN-UNLINKED-SHARED",
                ),
                _make_chunk(
                    "CHK-XC-SAME-DOC-2",
                    "Municipal streetlamps follow an annual bulb-replacement maintenance schedule in Section 9.",
                    document_id="DOC-SYN-UNLINKED-SHARED",
                ),
            ),
            sources=({"id": "DOC-SYN-UNLINKED-SHARED", "title": "Synthetic Municipal Compendium"},),
            request_id="XC-LINK-FAIL",
        )
        _assert_insufficient_or_mismatch(cov_unlinked, canon_unlinked)

    def test_supported_general_flood_question_stays_adequate(self) -> None:
        query = "What are the main causes of flash floods and how should communities prepare?"
        text = (
            "Flash floods are caused by heavy rain over slow-moving storms, dam breaks, or levee failures. "
            "Communities prone to flooding should establish community safety plans and review flood insurance."
        )
        catalog = (
            _make_catalog_entry("ENT-SYN-FF", "Risk", "flash floods"),
            _make_catalog_entry("ENT-SYN-PLAN", "Mitigation", "community safety plan"),
        )
        gen_claims, gen_ev = _make_support_bundle(
            "EV-XC-GEN-POS", "CLM-XC-GEN-POS", text, chunk_id="CHK-XC-GEN-POS", document_id="DOC-SYN-GEN-POS"
        )
        _, _, cov, canon = _run_real_chain(
            query,
            chunks=(_make_chunk("CHK-XC-GEN-POS", text, document_id="DOC-SYN-GEN-POS"),),
            evidence=gen_ev,
            claims=gen_claims,
            sources=({"id": "DOC-SYN-GEN-POS", "title": "Synthetic Flood Preparedness Guide"},),
            catalog_entries=catalog,
            request_id="XC-GEN-POS",
        )
        assert cov.coverage_status == "adequate"
        assert canon.eligibility_decision.eligibility == ReasoningEligibility.GROUNDED_SYNTHESIS
