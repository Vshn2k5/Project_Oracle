"""
Regression and evaluation tests for Stage 5: Ontology-Aware Validation,
Conservative Evidence Matching, Knowledge Quality Gate, and Reference Dataset.
"""

from __future__ import annotations

from contextlib import contextmanager
import json
from pathlib import Path
from typing import Any, Type

import pymupdf
import pytest

from src.embeddings.embedder import EmbeddingModel
from src.extraction.evaluation import evaluate_extraction_against_reference
from src.extraction.llm import LLMProvider, OpenAICompatibleLLMProvider
from src.extraction.ontology import (
    EvidenceMatchType,
    QualityGateStatus,
    check_entity_ontology_compatibility,
    check_relationship_ontology_compatibility,
    match_evidence_quote,
)
from src.extraction.pipeline import ExtractionPipeline
from src.extraction.prompts import PROMPT_VERSION, build_flood_extraction_messages
from src.extraction.schemas import (
    DocumentExtractionSchema,
    ExtractedClaimSchema,
    ExtractedEntitySchema,
    ExtractedRelationshipSchema,
)
from src.ingestion.orchestrator import IngestionOrchestrator
from src.knowledge_graph.repository import KnowledgeGraphRepository
from src.models.document import DocumentChunk

REFERENCE_DATASET_PATH = (
    Path(__file__).parent / "fixtures" / "flood_extraction_reference.json"
)


class _StubLLMProvider(LLMProvider):
    def __init__(self, response: DocumentExtractionSchema) -> None:
        self.response = response

    def extract_structured_data(self, text: str, schema: Type) -> DocumentExtractionSchema:
        return self.response


class TestOntologyCompatibilityRules:
    def test_rejects_out_of_ontology_organization_as_infrastructure(self) -> None:
        v = check_entity_ontology_compatibility(
            "municipal engineering department", "Infrastructure"
        )
        assert any("OUT_OF_ONTOLOGY_ORGANIZATION" in msg for msg in v)

    @pytest.mark.parametrize(
        "concept",
        ["rain", "heavy rainfall", "flash flood", "Mississippi River", "small streams", "ground", "United States", "cities"],
    )
    def test_rejects_natural_weather_hazard_or_location_as_infrastructure(
        self, concept: str
    ) -> None:
        v = check_entity_ontology_compatibility(concept, "Infrastructure")
        assert len(v) >= 1

    @pytest.mark.parametrize(
        "asset",
        ["blocked stormwater drains", "storm drains", "roads", "buildings", "levees", "dams", "underpasses"],
    )
    def test_accepts_valid_built_infrastructure(self, asset: str) -> None:
        assert check_entity_ontology_compatibility(asset, "Infrastructure") == []

    def test_rejects_currency_amount_outside_budget(self) -> None:
        v = check_entity_ontology_compatibility("INR 25 lakh", "Project")
        assert any("MISCLASSIFIED_BUDGET" in msg for msg in v)
        assert check_entity_ontology_compatibility("INR 25 lakh", "Budget") == []

    def test_rejects_invalid_relationship_source_target_and_funds_abuse(self) -> None:
        v1 = check_relationship_ontology_compatibility(
            source_name="Ward 12",
            source_type="Zone",
            relationship_type="FUNDS",
            target_name="drainage rehabilitation project",
            target_type="Project",
            evidence_quote="A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
        )
        assert any("INCOMPATIBLE_RELATIONSHIP_TYPES" in m for m in v1)

        v2 = check_relationship_ontology_compatibility(
            source_name="Ward 12",
            source_type="Zone",
            relationship_type="LOCATED_IN",
            target_name="monsoon flooding",
            target_type="Risk",
            evidence_quote="Ward 12 experiences recurring monsoon flooding.",
        )
        assert any("INCOMPATIBLE_RELATIONSHIP_TYPES" in m for m in v2)

        v3 = check_relationship_ontology_compatibility(
            source_name="rain",
            source_type="Infrastructure",
            relationship_type="FUNDS",
            target_name="flash flood",
            target_type="Infrastructure",
            evidence_quote="Flooding can be caused by rain.",
        )
        assert any("INCOMPATIBLE_RELATIONSHIP_TYPES" in m for m in v3)

    def test_detects_reversed_relationship_direction(self) -> None:
        v = check_relationship_ontology_compatibility(
            source_name="monsoon flooding",
            source_type="Risk",
            relationship_type="HAS_RISK",
            target_name="Ward 12",
            target_type="Zone",
            evidence_quote="Ward 12 experiences recurring monsoon flooding.",
        )
        assert any("REVERSED_RELATIONSHIP_DIRECTION" in m for m in v)

    def test_distinguishes_proposed_estimated_budget_from_approved_funding(self) -> None:
        proposed = check_relationship_ontology_compatibility(
            source_name="INR 25 lakh",
            source_type="Budget",
            relationship_type="FUNDS",
            target_name="drainage rehabilitation project",
            target_type="Project",
            evidence_quote="A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
        )
        assert any("UNCONFIRMED_FUNDING_COMMITMENT" in m for m in proposed)

        approved = check_relationship_ontology_compatibility(
            source_name="INR 40 lakh",
            source_type="Budget",
            relationship_type="FUNDS",
            target_name="permeable pavement retrofits",
            target_type="Mitigation",
            evidence_quote="A sanctioned grant of INR 40 lakh funds permeable pavement retrofits.",
        )
        assert approved == []

    def test_rejects_self_relationship_and_missing_endpoints(self) -> None:
        v_self = check_relationship_ontology_compatibility(
            source_name="Ward 12",
            source_type="Zone",
            relationship_type="LOCATED_IN",
            target_name="ward 12",
            target_type="Zone",
            evidence_quote="Ward 12",
        )
        assert any("UNSUPPORTED_SELF_RELATION" in m for m in v_self)

        v_missing = check_relationship_ontology_compatibility(
            source_name="Ward 12",
            source_type="Zone",
            relationship_type="HAS_RISK",
            target_name="unknown",
            target_type=None,
            evidence_quote="Ward 12",
        )
        assert any("MISSING_TARGET_ENDPOINT" in m for m in v_missing)


class TestConservativeEvidenceQuotationMatching:
    def test_exact_match_returns_exact_span(self) -> None:
        src = "Ward 12 experiences recurring monsoon flooding."
        res = match_evidence_quote("Ward 12 experiences recurring monsoon flooding.", src)
        assert res.matched is True
        assert res.match_type == EvidenceMatchType.EXACT
        assert res.original_span == (0, len(src))
        assert res.matched_source_excerpt == src

    def test_pdf_line_wrap_and_hyphenation_normalized_match_preserves_original_span(self) -> None:
        src = (
            "During periods of heavy rainfall, storm drains may become\n"
            "overwhelmed and flood roads and buildings. Reha-\nbilitation helps."
        )
        res_wrap = match_evidence_quote(
            "During periods of heavy rainfall, storm drains may become overwhelmed and flood roads and buildings.",
            src,
        )
        assert res_wrap.matched is True
        assert res_wrap.match_type == EvidenceMatchType.NORMALIZED_EXACT
        assert res_wrap.original_span is not None
        assert "\n" in (res_wrap.matched_source_excerpt or "")

        res_hyph = match_evidence_quote("Rehabilitation helps.", src)
        assert res_hyph.matched is True
        assert res_hyph.match_type == EvidenceMatchType.NORMALIZED_EXACT

    def test_paraphrase_or_added_words_rejected_as_unsupported(self) -> None:
        src = "During periods of heavy rainfall, storm drains may become\noverwhelmed and flood roads and buildings."
        res = match_evidence_quote(
            "Heavy rain often causes urban storm drains to overflow into nearby homes.",
            src,
        )
        assert res.matched is False
        assert res.match_type == EvidenceMatchType.UNSUPPORTED
        assert res.original_span is None


class TestKnowledgeQualityGate:
    def test_baseline_synthetic_passage_quarantines_invalid_items(self) -> None:
        """Replays the exact baseline Colab synthetic failure and verifies all bad items are blocked."""
        src = (
            "Ward 12 experiences recurring monsoon flooding. "
            "The municipal engineering department identified blocked stormwater drains as a contributing factor. "
            "A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh."
        )
        baseline_bad = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="monsoon flooding", entity_type="Risk", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="municipal engineering department", entity_type="Infrastructure", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="blocked stormwater drains", entity_type="Infrastructure", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="drainage rehabilitation project", entity_type="Project", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="INR 25 lakh", entity_type="Budget", properties={}, confidence=0.9),
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity="Ward 12",
                    relationship_type="FUNDS",
                    target_entity="drainage rehabilitation project",
                    evidence_quote="A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh.",
                    confidence=0.9,
                ),
                ExtractedRelationshipSchema(
                    source_entity="Ward 12",
                    relationship_type="LOCATED_IN",
                    target_entity="monsoon flooding",
                    evidence_quote="Ward 12 experiences recurring monsoon flooding.",
                    confidence=0.9,
                ),
                ExtractedRelationshipSchema(
                    source_entity="municipal engineering department",
                    relationship_type="FUNDS",
                    target_entity="blocked stormwater drains",
                    evidence_quote="The municipal engineering department identified blocked stormwater drains as a contributing factor.",
                    confidence=0.9,
                ),
            ],
            claims=[
                ExtractedClaimSchema(
                    claim_text="Ward 12 experiences recurring monsoon flooding.",
                    subject_entity="Ward 12",
                    evidence_quote="Ward 12 experiences recurring monsoon flooding.",
                    confidence=0.9,
                )
            ],
        )
        pipeline = ExtractionPipeline(_StubLLMProvider(baseline_bad))
        chunk = DocumentChunk("C1", "D1", "synthetic", 1, 0, src)
        out = pipeline.extract_from_chunk(chunk)

        decision = pipeline.last_quality_gate_decision
        assert decision is not None
        assert decision.status == QualityGateStatus.REVIEW_REQUIRED
        assert decision.confidence_calibration_status == "UNCALIBRATED_MODEL_REPORTED"
        assert decision.semantically_entailed is False
        # Zero invalid relationships pass through; municipal engineering department quarantined
        assert len(out["relationships"]) == 0
        assert all("department" not in e.name for e in out["entities"])
        assert len(decision.quarantined_records) == 4  # 1 bad entity + 3 bad relationships
        assert any("uniform confidence=0.9" in w for w in decision.warnings)

    def test_baseline_pdf_collapse_triggers_chunk_level_rejection(self) -> None:
        """Replays the baseline Floods.pdf collapse (all Infrastructure + all FUNDS) -> REJECTED."""
        ref_data = json.loads(REFERENCE_DATASET_PATH.read_text(encoding="utf-8"))
        pdf_example = next(e for e in ref_data["examples"] if e["example_id"] == "floods_pdf_p04_c0006")
        src = pdf_example["source_text"]

        collapsed = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name=n, entity_type="Infrastructure", properties={}, confidence=0.9)
                for n in [
                    "rain", "flash flood", "cities", "ground", "United States",
                    "Mississippi River", "small streams", "buildings", "storm drains", "dams",
                ]
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity="rain",
                    relationship_type="FUNDS",
                    target_entity="flash flood",
                    evidence_quote="Paraphrased unsupported quote.",
                    confidence=0.9,
                ),
                ExtractedRelationshipSchema(
                    source_entity="storm drains",
                    relationship_type="FUNDS",
                    target_entity="flash flood",
                    evidence_quote="Another unsupported quote.",
                    confidence=0.9,
                ),
            ],
            claims=[],
        )
        pipeline = ExtractionPipeline(_StubLLMProvider(collapsed))
        chunk = DocumentChunk("DOC-47556119c8318226-P04-C0006", "DOC-47556119c8318226", "data/raw/Floods.pdf", 4, 6, src)
        out = pipeline.extract_from_chunk(chunk)

        decision = pipeline.last_quality_gate_decision
        assert decision is not None
        assert decision.status == QualityGateStatus.REJECTED
        assert decision.safe_for_persistence is False
        # Catastrophic collapse: ZERO records survive for Neo4j persistence
        assert out == {"entities": [], "relationships": [], "claims": [], "evidence": []}
        assert any("ENTITY_CLASSIFICATION_COLLAPSE" in v for v in decision.chunk_violations)
        # Raw output is preserved for audit
        assert pipeline.last_raw_extraction is collapsed

    def test_empty_but_legitimate_extraction_is_accepted(self) -> None:
        src = "Warm moist air rising over steep terrain cools rapidly and forms dense thunderclouds."
        empty = DocumentExtractionSchema(entities=[], relationships=[], claims=[])
        pipeline = ExtractionPipeline(_StubLLMProvider(empty))
        chunk = DocumentChunk("C-EMPTY", "D1", "weather", 1, 0, src)
        out = pipeline.extract_from_chunk(chunk)

        decision = pipeline.last_quality_gate_decision
        assert decision is not None
        assert decision.status == QualityGateStatus.ACCEPTED
        assert decision.safe_for_persistence is True
        assert out == {"entities": [], "relationships": [], "claims": [], "evidence": []}

    def test_numerical_inconsistency_in_claim_is_quarantined(self) -> None:
        src = "Ward 12 experiences recurring monsoon flooding."
        hallucinated = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
            ],
            relationships=[],
            claims=[
                ExtractedClaimSchema(
                    claim_text="Ward 12 suffered 450 fatalities in 2019.",
                    subject_entity="Ward 12",
                    evidence_quote="Ward 12 experiences recurring monsoon flooding.",
                    confidence=0.9,
                )
            ],
        )
        pipeline = ExtractionPipeline(_StubLLMProvider(hallucinated))
        out = pipeline.extract_from_chunk(DocumentChunk("C1", "D1", "s", 1, 0, src))
        assert len(out["claims"]) == 0
        assert pipeline.last_quality_gate_decision is not None
        assert any(
            "UNGROUNDED_NUMBERS" in r
            for q in pipeline.last_quality_gate_decision.quarantined_records
            for r in q.reasons
        )

    def test_orchestrator_never_persists_invalid_funds_or_misclassified_entities(self, tmp_path: Path) -> None:
        pdf_path = tmp_path / "gate_test.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text(
            (72, 72),
            "Ward 12 experiences recurring monsoon flooding. "
            "The municipal engineering department proposed a drainage rehabilitation project with an estimated budget of INR 25 lakh.",
        )
        doc.save(pdf_path)
        doc.close()

        class _Embedder(EmbeddingModel):
            @property
            def dimension(self) -> int:
                return 4

            def embed_text(self, text: str) -> list[float]:
                return [0.1, 0.2, 0.3, 0.4]

            def embed_batch(self, texts) -> list[list[float]]:
                return [[0.1, 0.2, 0.3, 0.4] for _ in texts]

        calls: list[tuple[str, dict[str, Any]]] = []

        class _Conn:
            @contextmanager
            def session(self):
                class _Tx:
                    def run(self, cypher: str, parameters: dict[str, Any] | None = None):
                        params = dict(parameters or {})
                        calls.append((cypher, params))

                        class _Res:
                            def single(self):
                                return {"node_id": params.get("id", "N1")}

                            def __iter__(self):
                                return iter([{"node_id": "N1", "relationship_type": "R"}])

                        return _Res()

                class _Sess:
                    def execute_write(self, fn, *args, **kwargs):
                        return fn(_Tx(), *args, **kwargs)

                yield _Sess()

        bad_llm = _StubLLMProvider(
            DocumentExtractionSchema(
                entities=[
                    ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
                    ExtractedEntitySchema(name="monsoon flooding", entity_type="Risk", properties={}, confidence=0.9),
                    ExtractedEntitySchema(name="municipal engineering department", entity_type="Infrastructure", properties={}, confidence=0.9),
                ],
                relationships=[
                    ExtractedRelationshipSchema(
                        source_entity="Ward 12",
                        relationship_type="HAS_RISK",
                        target_entity="monsoon flooding",
                        evidence_quote="Ward 12 experiences recurring monsoon flooding.",
                        confidence=0.9,
                    ),
                    ExtractedRelationshipSchema(
                        source_entity="Ward 12",
                        relationship_type="FUNDS",
                        target_entity="monsoon flooding",
                        evidence_quote="Ward 12 experiences recurring monsoon flooding.",
                        confidence=0.9,
                    ),
                ],
                claims=[],
            )
        )
        orchestrator = IngestionOrchestrator(
            KnowledgeGraphRepository(_Conn()),  # type: ignore[arg-type]
            _Embedder(),
            bad_llm,
        )
        assert orchestrator.process_document(pdf_path) is True
        all_cypher = "\n".join(c for c, _ in calls)
        assert "HAS_RISK" in all_cypher
        assert "FUNDS" not in all_cypher
        assert "MERGE (n:Infrastructure" not in all_cypher


class TestPromptSeparationAndEvaluationMetrics:
    def test_generic_provider_has_no_flood_domain_prompt_and_pipeline_injects_domain_prompt(self) -> None:
        generic_msgs = OpenAICompatibleLLMProvider._build_extraction_messages("Sample text.")
        assert "flood" not in generic_msgs[0]["content"].lower()

        domain_msgs = build_flood_extraction_messages("Sample text.")
        assert PROMPT_VERSION.startswith("oracle-flood-extraction")
        for et in ("Zone", "Risk", "Infrastructure", "Mitigation", "Budget", "Policy", "Project"):
            assert et in domain_msgs[0]["content"]
        for rt in ("HAS_RISK", "AFFECTS", "REQUIRES", "FUNDS", "LOCATED_IN", "ADDRESSES", "REGULATES", "APPLIES_TO"):
            assert rt in domain_msgs[0]["content"]

    def test_reference_dataset_and_metrics_computation(self) -> None:
        data = json.loads(REFERENCE_DATASET_PATH.read_text(encoding="utf-8"))
        assert len(data["examples"]) == 4

        ex = data["examples"][0]
        perfect = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name=e["name"], entity_type=e["entity_type"], properties={}, confidence=0.9)
                for e in ex["expected_entities"]
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity=r["source_entity"],
                    relationship_type=r["relationship_type"],
                    target_entity=r["target_entity"],
                    evidence_quote=r["evidence_quote"],
                    confidence=0.9,
                )
                for r in ex["expected_relationships"]
            ],
            claims=[],
        )
        metrics = evaluate_extraction_against_reference(
            example_id=ex["example_id"],
            source_text=ex["source_text"],
            predicted=perfect,
            reference_entities=ex["expected_entities"],
            reference_relationships=ex["expected_relationships"],
        )
        assert metrics.entity_f1 == 1.0
        assert metrics.entity_type_accuracy == 1.0
        assert metrics.relationship_f1 == 1.0
        assert metrics.relationship_type_accuracy == 1.0
        assert metrics.evidence_matching_rate == 1.0
        assert metrics.ontology_violation_count == 0
        assert metrics.human_semantic_review_completed is False
