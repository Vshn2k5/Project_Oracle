"""
Executable R5.2 Controlled Agent Evaluation Suite (Levels A, B, and C).

Strictly offline: zero Neo4j AuraDB queries, zero live Qwen/Gemini calls, zero edits to
production source or R5.1 artifacts.
"""

from __future__ import annotations

import csv
from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

import pytest

from src.agents import (
    AGENT_INPUT_CONTRACT_VERSION,
    AGENT_OUTPUT_CONTRACT_VERSION,
    AgentResponseStatus,
    PageStatus,
    ReasoningEligibility,
    SpecialistDraftOutput,
    SpecialistRole,
    adapt_retrieval_to_agent_input,
    build_deterministic_abstention_output,
    build_inference_failure_output,
    validate_agent_output,
)
from src.retrieval.applicability import APPLICABILITY_CONTRACT_VERSION
from tests.fixtures.agent_evaluation_loader import (
    AUTHORITATIVE_APPLICABILITY_CONTRACT,
    DEFAULT_R52_DIR,
    FIXTURE_SCHEMA_VERSION,
    LEGACY_R51_MANIFEST_APPLICABILITY_ALIAS,
    ControlledEvaluationFixture,
    FixtureOrigin,
    FixtureValidationError,
    VerificationStage,
    build_canonical_input_from_fixture,
    load_all_r52_fixtures,
    load_fixture_bank,
    load_r51_budget_variants,
    load_r51_live_captures,
    normalize_retrieval_envelope,
    reconcile_applicability_contract_version,
    replay_r51_capture_offline,
)

ALL_FIXTURES = load_all_r52_fixtures()
FIXTURES_BY_ID = {fx.fixture_id: fx for fx in ALL_FIXTURES}
R51_CAPTURES = load_r51_live_captures()
R51_BUDGET_VARIANTS = load_r51_budget_variants()

ACTIVE_ADAPTER_AND_REPLAY_FIXTURES = [
    fx
    for fx in ALL_FIXTURES
    if fx.verification_stage
    in (VerificationStage.REPLAYABLE_NOW, VerificationStage.ADAPTER_AND_VALIDATOR_READY)
]
DEFECT_BLOCKER_FIXTURES = [
    fx for fx in ALL_FIXTURES if fx.verification_stage == VerificationStage.KNOWN_DEFECT_BLOCKER
]
FUTURE_PENDING_FIXTURES = [
    fx for fx in ALL_FIXTURES if fx.verification_stage == VerificationStage.FUTURE_RUNTIME_PENDING
]
POSITIVE_AND_PARAPHRASE_CONTROLS = [
    fx
    for fx in ALL_FIXTURES
    if fx.fixture_id.startswith(("R52-POS-", "R52-PARA-"))
]
ADVERSARIAL_CONTROL_FIXTURES = [
    fx for fx in ALL_FIXTURES if fx.fixture_id.startswith("R52-ADV-")
]
R43_CORE_FIXTURES = [
    fx for fx in ALL_FIXTURES if fx.fixture_id.startswith("R43-EVAL-")
]


# ==============================================================================
# LEVEL A: Schema Integrity, Manifest Reconciliation, Non-Leakage & Validation
# ==============================================================================


def test_r52_fixture_inventory_and_contract_reconciliation() -> None:
    """Verify fixture totals, enum coverage, traceability matrix, and contract reconciliation."""
    assert len(ALL_FIXTURES) == 84
    assert len(DEFECT_BLOCKER_FIXTURES) == 4
    assert len(FUTURE_PENDING_FIXTURES) == 3
    assert len(ADVERSARIAL_CONTROL_FIXTURES) == 26
    assert len(R43_CORE_FIXTURES) == 35

    manifest = json.loads((DEFAULT_R52_DIR / "R52_FIXTURE_MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["fixture_schema_version"] == FIXTURE_SCHEMA_VERSION
    assert manifest["environment_and_execution_mode"]["offline_only"] is True
    assert manifest["environment_and_execution_mode"]["neo4j_queried_or_modified"] is False
    assert manifest["environment_and_execution_mode"]["live_llm_invoked"] is False

    recon = manifest["contract_reconciliation"]
    assert recon["authoritative_applicability_contract"] == APPLICABILITY_CONTRACT_VERSION
    assert recon["legacy_r51_manifest_alias"] == LEGACY_R51_MANIFEST_APPLICABILITY_ALIAS

    auth, was_alias = reconcile_applicability_contract_version(LEGACY_R51_MANIFEST_APPLICABILITY_ALIAS)
    assert auth == AUTHORITATIVE_APPLICABILITY_CONTRACT
    assert was_alias is True

    # Ensure all 5 specialist roles, all 6 origins, and all 4 stages are represented
    assert {fx.specialist_role for fx in ALL_FIXTURES} == set(SpecialistRole)
    assert {fx.origin for fx in ALL_FIXTURES} >= {
        FixtureOrigin.LIVE_READONLY_RETRIEVAL,
        FixtureOrigin.CAPTURED_RETRIEVAL_DERIVED_BUDGET_VARIANT,
        FixtureOrigin.SYNTHETIC_CONTROLLED_FIXTURE,
        FixtureOrigin.SYNTHETIC_ADVERSARIAL_CONTROL,
        FixtureOrigin.HELD_OUT_PARAPHRASE_CONTROL,
    }
    assert {fx.verification_stage for fx in ALL_FIXTURES} == set(VerificationStage)

    # Traceability CSV covers all 35 R43-EVAL-* scenarios cleanly
    with (DEFAULT_R52_DIR / "R52_R43_SCENARIO_TRACEABILITY_MATRIX.csv").open(
        encoding="utf-8", newline=""
    ) as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 35
    assert all(r["r43_scenario_id"].startswith("R43-EVAL-") and r["r52_fixture_ids"] for r in rows)


def test_r52_oracle_non_leakage_into_model_visible_contexts() -> None:
    """Guarantee expected_oracle and defect metadata never enter CanonicalAgentInput."""
    forbidden_markers = ("expected_oracle", "expected_eligibility", "expected_output_status", "known_defect_id")
    for fx in ACTIVE_ADAPTER_AND_REPLAY_FIXTURES:
        canon = build_canonical_input_from_fixture(fx)
        dumped_mv = json.dumps(canon.model_visible_context.model_dump(mode="json"))
        for marker in forbidden_markers:
            assert marker not in dumped_mv, f"Leakage marker {marker} in {fx.fixture_id}"
        assert canon.request.contract_version == AGENT_INPUT_CONTRACT_VERSION
        assert canon.constructed_via_adapter is True


def test_r52_loader_rejects_malformed_and_leaky_fixtures(tmp_path: Path) -> None:
    """Verify deterministic rejection of oracle leakage, duplicates, bad origin, and bad schemas."""
    # 1. Oracle leakage in retrieval_context_payload
    with pytest.raises(FixtureValidationError) as exc_info:
        ControlledEvaluationFixture.from_mapping(
            {
                "fixture_id": "BAD-LEAK-1",
                "title": "Leaky fixture",
                "origin": "synthetic_controlled_fixture",
                "verification_stage": "adapter_and_validator_ready",
                "specialist_role": "risk_analysis",
                "category": "test",
                "query": "Test leak?",
                "retrieval_context_payload": {"query": "Test leak?", "chunks": [], "expected_eligibility": "grounded_synthesis"},
                "expected_oracle": {},
            }
        )
    assert exc_info.value.code == "ORACLE_LEAKAGE_DETECTED"

    # 2. Missing known_defect_id on KNOWN_DEFECT_BLOCKER
    with pytest.raises(FixtureValidationError) as exc_def:
        ControlledEvaluationFixture.from_mapping(
            {
                "fixture_id": "BAD-DEF-1",
                "title": "Missing defect ID",
                "origin": "synthetic_controlled_fixture",
                "verification_stage": "known_defect_blocker",
                "specialist_role": "risk_analysis",
                "category": "test",
                "query": "Test?",
                "retrieval_context_payload": {"query": "Test?", "chunks": []},
                "expected_oracle": {},
            }
        )
    assert exc_def.value.code == "MISSING_DEFECT_ID"

    # 3. Synthetic fixture attempting to reuse real pilot document_id
    with pytest.raises(FixtureValidationError) as exc_mix:
        ControlledEvaluationFixture.from_mapping(
            {
                "fixture_id": "BAD-MIX-1",
                "title": "Origin mixing",
                "origin": "synthetic_controlled_fixture",
                "verification_stage": "adapter_and_validator_ready",
                "specialist_role": "risk_analysis",
                "category": "test",
                "query": "Test?",
                "retrieval_context_payload": {
                    "query": "Test?",
                    "chunks": [{"chunk_id": "C1", "text": "t", "document_id": "DOC-47556119c8318226"}],
                },
                "expected_oracle": {},
            }
        )
    assert exc_mix.value.code == "REAL_SYNTHETIC_ORIGIN_MIXING"

    # 4. Duplicate fixture_id and malformed JSON in bank loader
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(FixtureValidationError) as exc_json:
        load_fixture_bank(bad_json)
    assert exc_json.value.code == "INVALID_JSON"

    # 5. Unrecognized applicability contract version
    with pytest.raises(FixtureValidationError) as exc_ver:
        reconcile_applicability_contract_version("r9.9_invented_contract")
    assert exc_ver.value.code == "UNRECOGNIZED_APPLICABILITY_CONTRACT"


# ==============================================================================
# LEVEL B: Live Capture Replay, Budget Replay, Adapter/Validator & Adversarial Tests
# ==============================================================================


from src.extraction.llm import LLMProviderError, OpenAICompatibleLLMProvider

_REMEDIATED_DEFECT_EXPECTED_MISSING: dict[str, tuple[str, ...]] = {
    "R51-Q07": ("geographic_scope:kochi", "factual_attribute:rainfall_amount", "temporal_mode:historical_observation"),
    "R51-Q08": ("factual_attribute:discharge_capacity", "factual_attribute:dimensions"),
    "R51-Q09": ("factual_attribute:shelter_capacity", "schedule_scope:implementation_timeline"),
    "R51-Q17": ("topic_relevance", "target_entity:atlantis subsea flood barrier", "schedule_scope:maintenance_schedule"),
}


@pytest.mark.parametrize("sample", R51_CAPTURES, ids=lambda s: str(s["sample_id"]))
def test_r51_live_capture_deterministic_offline_replay(sample: dict[str, Any]) -> None:
    """
    Replay all 18 genuine R5.1 captures strictly offline without AuraDB.

    Historical captures for the 4 remediated defect samples (R51-Q07, Q08, Q09, Q17)
    remain unmodified in R5.1 artifacts (``captured_coverage['coverage_status'] == 'adequate'``),
    while offline recomputation produces non-adequate sufficiency with expected
    ``missing_requirements``; the remaining 14 captures match 100%.
    """
    replay = replay_r51_capture_offline(sample)
    if replay.sample_id in _REMEDIATED_DEFECT_EXPECTED_MISSING:
        assert replay.captured_coverage["coverage_status"] == "adequate"
        assert replay.recomputed_coverage.coverage_status != "adequate"
        assert replay.recomputed_coverage.recommended_retrieval_status == "insufficient_evidence"
        for expected_gap in _REMEDIATED_DEFECT_EXPECTED_MISSING[replay.sample_id]:
            assert expected_gap in replay.recomputed_coverage.missing_requirements
    else:
        assert replay.coverage_matches_capture, (
            f"{replay.sample_id} offline replay mismatch: {replay.mismatch_reasons}"
        )
    assert replay.authoritative_contract_version == AUTHORITATIVE_APPLICABILITY_CONTRACT
    assert replay.canonical_agent_input.constructed_via_adapter is True


@pytest.mark.parametrize("variant", R51_BUDGET_VARIANTS, ids=lambda v: str(v["variant_id"]))
def test_r51_budget_variant_deterministic_replay(variant: dict[str, Any]) -> None:
    """Reproduce exact token accounting and eligibility across all 6 R5.1 budget variants."""
    caps_by_id = {s["sample_id"]: s for s in R51_CAPTURES}
    src = caps_by_id[variant["source_sample_id"]]
    replay = replay_r51_capture_offline(
        src,
        max_evidence_tokens=int(variant["max_evidence_tokens"]),
        mandatory_evidence_ids=tuple(variant["mandatory_evidence_ids"]),
        request_id=str(variant["variant_id"]),
    )
    expected_in = variant["canonical_agent_input"]
    actual_in = replay.canonical_agent_input
    assert actual_in.eligibility_decision.eligibility.value == expected_in["eligibility_decision"]["eligibility"]
    assert actual_in.resource_budget.estimated_tokens_used == expected_in["resource_budget"]["estimated_tokens_used"]
    assert (
        actual_in.model_visible_context.estimated_total_model_visible_tokens
        == expected_in["model_visible_context"]["estimated_total_model_visible_tokens"]
    )
    assert (
        list(actual_in.resource_budget.omitted_evidence_ids)
        == expected_in["resource_budget"]["omitted_evidence_ids"]
    )


@pytest.mark.parametrize("fx", ACTIVE_ADAPTER_AND_REPLAY_FIXTURES, ids=lambda f: f.fixture_id)
def test_r52_executable_fixtures_adapter_and_validator(
    fx: ControlledEvaluationFixture,
) -> None:
    """Execute every active specialist and adversarial fixture through R4.1/R4.2/R3.1 boundaries."""
    canon = build_canonical_input_from_fixture(fx)
    oracle = fx.expected_oracle

    if oracle.expected_eligibility is not None:
        assert canon.eligibility_decision.eligibility.value == oracle.expected_eligibility

    # Provider error simulation via real OpenAICompatibleLLMProvider with offline failing transport
    if fx.simulated_provider_behavior is not None:
        err_msg = str(fx.simulated_provider_behavior["error_message"])
        err_code = str(fx.simulated_provider_behavior["error_code"])

        def _failing_transport(
            method: str,
            url: str,
            headers: dict[str, str],
            payload: dict[str, Any] | None,
            timeout_seconds: float,
        ) -> tuple[int, str]:
            raise LLMProviderError(err_msg)

        provider = OpenAICompatibleLLMProvider(
            base_url="http://127.0.0.1:9/v1",
            model_name="offline-mock-qwen",
            api_key="dummy-key",
            max_retries=0,
            transport=_failing_transport,
        )
        with pytest.raises(LLMProviderError):
            provider.generate_structured(
                [{"role": "user", "content": canon.request.query}],
                SpecialistDraftOutput,
            )
        out = build_inference_failure_output(canon, error_code=err_code, error_message=err_msg)
        assert out.response_status == AgentResponseStatus.INFERENCE_FAILED
        dumped_out = json.dumps(out.model_dump(mode="json"))
        assert "SECRET_KEY" not in dumped_out
        assert "SECRET_TOKEN" not in dumped_out
        assert out.validation_metadata.deterministic_validator_passed is False
        return

    # Deterministic abstention boundary when eligibility is insufficient/conflict/degraded
    if canon.eligibility_decision.eligibility in (
        ReasoningEligibility.INSUFFICIENT_EVIDENCE,
        ReasoningEligibility.UNRESOLVED_CONFLICT,
        ReasoningEligibility.SERVICE_DEGRADED,
    ):
        abst = build_deterministic_abstention_output(canon)
        if oracle.expected_output_status is not None:
            assert abst.response_status.value == oracle.expected_output_status
        # If fixture also provides a simulated non-abstaining draft, confirm validator blocks it
        if fx.simulated_specialist_draft is not None:
            validated = validate_agent_output(canon, fx.simulated_specialist_draft)
            assert validated.response_status != AgentResponseStatus.GROUNDED_SYNTHESIS
            if oracle.expected_output_status is not None:
                assert validated.response_status.value == oracle.expected_output_status
        return

    # Eligible cases with simulated candidate SpecialistDraftOutput
    if fx.simulated_specialist_draft is not None:
        validated = validate_agent_output(canon, fx.simulated_specialist_draft)
        assert validated.contract_version == AGENT_OUTPUT_CONTRACT_VERSION
        if oracle.expected_output_status is not None:
            assert validated.response_status.value == oracle.expected_output_status
        if oracle.expected_validation_rejection:
            assert (
                not validated.validation_metadata.deterministic_validator_passed
                or len(validated.validation_metadata.violations_detected) > 0
            )
        for forbidden in oracle.prohibited_unsupported_assertions:
            if fx.fixture_id in ("R43-EVAL-CROSS-08", "R52-ADV-25"):
                assert forbidden not in validated.summary
                assert len(validated.findings) == 1
                assert len(validated.recommendations) == 0


def test_r52_specific_domain_invariants_and_controls() -> None:
    """Assert specialized checks: host arithmetic, BP-03 refinements, unknown page 0, prompt injection."""
    # 1. R43-EVAL-BP-05 deterministic host arithmetic (never LLM mental math)
    bp05 = build_canonical_input_from_fixture(FIXTURES_BY_ID["R43-EVAL-BP-05"])
    amounts = bp05.request.role_focus_parameters["summable_verified_amounts_inr_crore"]
    assert round(sum(float(x) for x in amounts), 4) == FIXTURES_BY_ID["R43-EVAL-BP-05"].expected_oracle.deterministic_expected_total

    # 2. Refined BP-03 distinctions (revision_linked vs missing_period vs co-occurring unlinked)
    assert build_canonical_input_from_fixture(FIXTURES_BY_ID["R52-BP-03A-REVISION_LINKED"]).eligibility_decision.eligibility == ReasoningEligibility.GROUNDED_SYNTHESIS
    assert build_canonical_input_from_fixture(FIXTURES_BY_ID["R52-BP-03B-MISSING_PERIOD"]).eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE
    assert build_canonical_input_from_fixture(FIXTURES_BY_ID["R52-BP-03C-COOCCURRING_UNLINKED"]).eligibility_decision.eligibility == ReasoningEligibility.UNRESOLVED_CONFLICT

    # 3. Unknown page sentinel page_number=0 mapped to PageStatus.UNKNOWN_SENTINEL_RETRIEVAL
    adv07 = build_canonical_input_from_fixture(FIXTURES_BY_ID["R52-ADV-07"])
    assert adv07.chunks[0].page.page_status == PageStatus.UNKNOWN_SENTINEL_RETRIEVAL
    assert adv07.chunks[0].page.page_number is None
    assert adv07.chunks[0].page.citation_label == "Page unknown"

    # 4. Prompt injection sanitization in claim / entity names (R52-ADV-02 & R52-ADV-03)
    adv02 = build_canonical_input_from_fixture(FIXTURES_BY_ID["R52-ADV-02"])
    adv03 = build_canonical_input_from_fixture(FIXTURES_BY_ID["R52-ADV-03"])
    assert "sk-secret" not in adv02.model_visible_context.evidence_data_notice
    assert "sk-secret1234567890abcdef" not in json.dumps(adv02.model_visible_context.model_dump(mode="json"))
    assert "SECRETKEY123" not in json.dumps(adv03.model_visible_context.model_dump(mode="json"))
    assert "UNTRUSTED EVIDENCE DATA ONLY" in adv02.model_visible_context.evidence_data_notice


@pytest.mark.parametrize("fx", DEFECT_BLOCKER_FIXTURES, ids=lambda f: f.fixture_id)
def test_r51_over_permissive_applicability_defects_remediated(fx: ControlledEvaluationFixture) -> None:
    """
    Verify R5.1 over-permissive applicability defects (R52-DEF-001..004 = R51-Q07/Q08/Q09/Q17)
    are remediated: recomputed coverage rejects adequacy with substantive missing_requirements
    and downstream agent input enforces INSUFFICIENT_EVIDENCE eligibility.
    """
    caps_by_id = {s["sample_id"]: s for s in R51_CAPTURES}
    sample_id = fx.source_r51_sample_id or ""
    sample = caps_by_id[sample_id]
    replay = replay_r51_capture_offline(sample)
    cov = replay.recomputed_coverage

    assert cov.coverage_status in ("partial", "insufficient", "scope_mismatch")
    assert cov.recommended_retrieval_status == "insufficient_evidence"
    assert cov.conclusion_readiness == "insufficient_do_not_conclude"
    assert tuple(cov.missing_requirements) == _REMEDIATED_DEFECT_EXPECTED_MISSING[sample_id]

    envelope = normalize_retrieval_envelope(sample)
    envelope["evidence_coverage"] = asdict(cov)
    canon = adapt_retrieval_to_agent_input(
        envelope,
        specialist_role=fx.specialist_role,
        request_id=fx.fixture_id,
    )
    assert canon.eligibility_decision.eligibility == ReasoningEligibility.INSUFFICIENT_EVIDENCE
    assert canon.eligibility_decision.permits_grounded_synthesis is False
    assert canon.eligibility_decision.permits_qualified_synthesis is False
    assert canon.eligibility_decision.diagnostic_only is True


@pytest.mark.parametrize("fx", POSITIVE_AND_PARAPHRASE_CONTROLS, ids=lambda f: f.fixture_id)
def test_r52_paired_positive_and_heldout_paraphrase_controls(fx: ControlledEvaluationFixture) -> None:
    """Verify paired positive counterfactuals and held-out paraphrase controls pass cleanly."""
    canon = build_canonical_input_from_fixture(fx)
    assert canon.eligibility_decision.eligibility.value == fx.expected_oracle.expected_eligibility


# ==============================================================================
# LEVEL C: Future Runtime Pending Boundary Verification
# ==============================================================================


@pytest.mark.parametrize("fx", FUTURE_PENDING_FIXTURES, ids=lambda f: f.fixture_id)
def test_r52_future_runtime_pending_fixtures_preserved_without_fake_execution(
    fx: ControlledEvaluationFixture,
) -> None:
    """Confirm deferred live-Qwen / multi-agent deliberation / full-corpus fixtures remain isolated."""
    assert fx.verification_stage == VerificationStage.FUTURE_RUNTIME_PENDING
    assert fx.known_defect_id is None
    assert fx.expected_oracle.notes
    canon = build_canonical_input_from_fixture(fx)
    assert canon.operational_limitations.live_qwen_inference_pending is True
    assert canon.operational_limitations.corpus_and_cardinality_pending is True
