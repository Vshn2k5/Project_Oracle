"""
Controlled Regression and Integration Tests for Project Oracle Rectification R2.1:
Ontology Vocabulary Audit, Synchronization, and Controlled Entity-Type Enhancement.

Maps explicitly to scenarios ONT-T01 through ONT-T34 (with ONT-T29..T34 referencing
the existing regression suites, database invariance, and verified rollback checks).
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
import re
from typing import Any, get_args

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest

from src.api.dependencies import get_graph_read_service
from src.api.main import app
from src.config.settings import Settings
from src.extraction.cache import (
    EXTRACTION_ONTOLOGY_VERSION,
    EXTRACTION_PROMPT_VERSION,
    ExtractionCacheIdentity,
    PersistentExtractionCache,
)
from src.extraction.llm import LLMProvider
from src.extraction.ontology import (
    ALL_NODE_LABELS,
    DEFERRED_ENTITY_TYPES,
    ENTITY_TYPE_ALIASES,
    ENTITY_TYPE_DEFINITIONS,
    ENTITY_TYPES,
    PROVENANCE_ENTITY_TYPES,
    RELATIONSHIP_COMPATIBILITY_MATRIX,
    RELATIONSHIP_TYPES,
    VOCABULARY_CONTRACT_VERSION,
    assess_watercourse_classification,
    check_entity_ontology_compatibility,
    check_relationship_ontology_compatibility,
    classify_hazard_vs_event,
    resolve_entity_type,
)
from src.extraction.pipeline import ExtractionPipeline
from src.extraction.prompts import (
    PROMPT_CONTENT_SHA256,
    PROMPT_FINGERPRINT,
    PROMPT_VERSION,
    build_flood_extraction_messages,
    build_targeted_recovery_messages,
    inspect_prompt_construction,
)
from src.extraction.schemas import (
    DocumentExtractionSchema,
    ExtractedClaimSchema,
    ExtractedEntitySchema,
    ExtractedRelationshipSchema,
)
from src.ingestion.controlled import GraphReadService
from src.ingestion.orchestrator import IngestionOrchestrator
from src.embeddings.embedder import EmbeddingModel
from src.knowledge_graph.canonical import CanonicalEntityResolver
from src.knowledge_graph.repository import (
    BATCH_MERGE_ENTITY_QUERIES,
    KnowledgeGraphRepository,
)
from src.knowledge_graph.schema import SCHEMA_STATEMENTS
from src.models.document import DocumentChunk
from src.models.knowledge_graph import (
    CANONICAL_DOMAIN_ENTITY_TYPES,
    CANONICAL_NODE_LABELS,
    CANONICAL_PROVENANCE_NODE_TYPES,
    Entity,
)
from src.models.retrieval import QueryAnalysis, RetrievedChunk
from src.retrieval.applicability import assess_evidence_coverage
from src.retrieval.context_builder import ContextBuilder
from src.retrieval.entity_resolver import (
    EntityCatalogEntry,
    EntityResolver,
    _DOMAIN_LABELS,
)
from src.retrieval.fusion import ResultFusionEngine
from src.retrieval.graph_retriever import GraphRetriever

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class _StubLLMProvider(LLMProvider):
    def __init__(self, payload: DocumentExtractionSchema) -> None:
        self._payload = payload

    def extract_structured_data(self, text: str, schema: Any) -> DocumentExtractionSchema:
        return self._payload


class _RecordingMockConnection:
    """In-memory mock Neo4j connection for offline repository/retrieval/API tests."""

    def __init__(self, *, graph_rows: list[dict[str, Any]] | None = None, context_row: dict[str, Any] | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.graph_rows = graph_rows or []
        self.context_row = context_row

    @contextmanager
    def session(self):
        conn = self

        class _Tx:
            def run(self, cypher: str, parameters: dict[str, Any] | None = None, **kwargs: Any):
                params = dict(parameters or {})
                params.update(kwargs)
                conn.calls.append((cypher, params))

                class _Res:
                    def single(self):
                        return {"node_id": params.get("id", "N-1")}

                    def __iter__(self):
                        return iter([{"node_id": "N-1", "relationship_type": "REL"}])

                return _Res()

        class _Sess:
            def execute_write(self, fn, *args, **kwargs):
                return fn(_Tx(), *args, **kwargs)

            def execute_read(self, fn, *args, **kwargs):
                return fn(_Tx(), *args, **kwargs)

        yield _Sess()

    @contextmanager
    def read_session(self):
        conn = self

        class _Tx:
            def run(self, cypher: str, parameters: dict[str, Any] | None = None, **kwargs: Any):
                params = dict(parameters or {})
                params.update(kwargs)
                conn.calls.append((cypher, params))

                class _Res:
                    def __init__(self, rows: list[dict[str, Any]]) -> None:
                        self._rows = rows

                    def data(self):
                        return list(self._rows)

                    def single(self):
                        return self._rows[0] if self._rows else None

                    def __iter__(self):
                        return iter(self._rows)

                if "collect(DISTINCT entity) AS entities" in cypher:
                    return _Res([conn.context_row] if conn.context_row else [])
                if "specificity_score" in cypher:
                    return _Res(conn.graph_rows)
                if "OPTIONAL MATCH (c:Chunk)-[:MENTIONS]->(e)" in cypher:
                    return _Res(
                        [{"id": "ENT-ZONE-1", "labels": ["Zone"], "name": "Ward 12", "mention_count": 1}]
                    )
                return _Res([])

        class _Sess:
            def execute_read(self, fn, *args, **kwargs):
                return fn(_Tx(), *args, **kwargs)

        yield _Sess()


# ---------------------------------------------------------------------------
# Vocabulary & Validation (ONT-T01 .. ONT-T08)
# ---------------------------------------------------------------------------


class TestVocabularyAndValidation:
    def test_ont_t01_canonical_domain_entity_types_accepted_consistently(self) -> None:
        assert VOCABULARY_CONTRACT_VERSION == "r2.1_canonical_entity_vocabulary_v1"
        assert ENTITY_TYPES == ("Zone", "Risk", "Infrastructure", "Mitigation", "Budget", "Policy", "Project")
        assert ENTITY_TYPES == CANONICAL_DOMAIN_ENTITY_TYPES

        valid_samples = {
            "Zone": "Ward 12",
            "Risk": "monsoon flooding",
            "Infrastructure": "stormwater pump station",
            "Mitigation": "permeable pavement retrofits",
            "Budget": "INR 25 lakh",
            "Policy": "Urban Flood Building Code",
            "Project": "drainage rehabilitation project",
        }
        resolver = CanonicalEntityResolver()
        for label, sample_name in valid_samples.items():
            assert label in ENTITY_TYPE_DEFINITIONS
            assert check_entity_ontology_compatibility(sample_name, label) == []
            res = resolve_entity_type(label)
            assert res.status == "canonical"
            assert res.canonical_type == label
            ent = Entity(
                entity_id=f"ENT-{label}",
                label=label,
                name=sample_name,
                entity_type="test",
                description="test",
                source_chunk_id="C1",
            )
            assert ent.label == label
            schema_ent = ExtractedEntitySchema(
                name=sample_name, entity_type=label, properties={}, confidence=0.8  # type: ignore[arg-type]
            )
            assert schema_ent.entity_type == label
            canon = resolver.resolve(label=label, raw_name=sample_name, jurisdiction="Kochi")
            assert canon.label == label

    def test_ont_t02_provenance_types_distinct_from_domain_types(self) -> None:
        assert PROVENANCE_ENTITY_TYPES == ("Document", "Chunk", "Claim", "Evidence")
        assert PROVENANCE_ENTITY_TYPES == CANONICAL_PROVENANCE_NODE_TYPES
        assert set(ENTITY_TYPES).isdisjoint(set(PROVENANCE_ENTITY_TYPES))
        assert ALL_NODE_LABELS == CANONICAL_NODE_LABELS == ENTITY_TYPES + PROVENANCE_ENTITY_TYPES

        for prov in PROVENANCE_ENTITY_TYPES:
            res = resolve_entity_type(prov)
            assert res.status == "provenance_not_domain"
            assert res.canonical_type is None
            assert res.category_kind == "provenance"

            violations = check_entity_ontology_compatibility("sample item", prov)
            assert any("PROVENANCE_TYPE_NOT_DOMAIN" in v for v in violations)

            with pytest.raises(ValueError, match="PROVENANCE_TYPE_NOT_DOMAIN"):
                Entity("ENT-1", prov, "sample", "type", "", "C1")

            with pytest.raises(ValidationError):
                ExtractedEntitySchema(name="sample", entity_type=prov, properties={}, confidence=0.8)  # type: ignore[arg-type]

    def test_ont_t03_unknown_and_deferred_entity_categories_handled_conservatively(self) -> None:
        # Unknown category
        res_unk = resolve_entity_type("SensorReading")
        assert res_unk.status == "unsupported"
        assert res_unk.canonical_type is None
        v_unk = check_entity_ontology_compatibility("water gauge", "SensorReading")
        assert any("UNSUPPORTED_ENTITY_TYPE" in v for v in v_unk)
        with pytest.raises(ValueError, match="UNSUPPORTED_ENTITY_LABEL"):
            Entity("ENT-1", "SensorReading", "water gauge", "sensor", "", "C1")

        # Deferred candidate categories must NOT be prematurely activated
        for deferred in ("Organization", "Agency", "NaturalFeature", "WeatherEvent"):
            res_def = resolve_entity_type(deferred)
            assert res_def.status == "deferred_not_active"
            assert res_def.canonical_type is None
            assert res_def.category_kind == "deferred"
            v_def = check_entity_ontology_compatibility("sample", deferred)
            assert any("DEFERRED_ENTITY_TYPE_NOT_ACTIVE" in v for v in v_def)
            with pytest.raises(ValueError, match="UNSUPPORTED_ENTITY_LABEL"):
                Entity("ENT-1", deferred, "sample", "sub", "", "C1")

    @pytest.mark.parametrize("bad_type", ["", "   ", " Zone ", "Zone; DROP", "Zone123", None, 42])
    def test_ont_t04_malformed_entity_type_rejected(self, bad_type: Any) -> None:
        res = resolve_entity_type(bad_type)
        assert res.status == "malformed"
        assert res.canonical_type is None
        v = check_entity_ontology_compatibility("Ward 12", bad_type)
        assert any("MALFORMED_ENTITY_TYPE" in msg for msg in v)
        with pytest.raises(ValueError, match="MALFORMED_ENTITY_LABEL"):
            Entity("ENT-1", bad_type, "Ward 12", "ward", "", "C1")

    def test_ont_t05_supported_aliases_resolve_consistently(self) -> None:
        for alias, expected in ENTITY_TYPE_ALIASES.items():
            res = resolve_entity_type(alias)
            assert res.status == "alias_resolved"
            assert res.canonical_type == expected
            # Case insensitivity of supported domain alias
            res_upper = resolve_entity_type(alias.upper())
            assert res_upper.status == "alias_resolved"
            assert res_upper.canonical_type == expected

    def test_ont_t06_semantically_distinct_categories_never_merged_as_aliases(self) -> None:
        for forbidden_alias in (
            "Organization",
            "Agency",
            "Authority",
            "NaturalFeature",
            "WeatherEvent",
            "Location",
            "Metric",
        ):
            res = resolve_entity_type(forbidden_alias)
            assert res.canonical_type is None

        # Previous canonical.py bugs: KSDMA != Policy, Chilavannoor Lake != Chilavannoor Canal
        resolver = CanonicalEntityResolver()
        lake = resolver.resolve(label="Infrastructure", raw_name="Chilavannoor Lake", jurisdiction="Ernakulam")
        canal = resolver.resolve(label="Infrastructure", raw_name="Chilavannoor Canal", jurisdiction="Ernakulam")
        assert lake.canonical_name == "chilavannoor lake"
        assert canal.canonical_name == "chilavannoor canal"
        assert lake.entity_id != canal.entity_id

    def test_ont_t07_extraction_prompt_and_schema_vocabulary_agree(self) -> None:
        assert PROMPT_VERSION == "oracle-flood-extraction-v3.1"
        schema_entity_types = get_args(ExtractedEntitySchema.model_fields["entity_type"].annotation)
        schema_rel_types = get_args(ExtractedRelationshipSchema.model_fields["relationship_type"].annotation)
        assert schema_entity_types == ENTITY_TYPES
        assert schema_rel_types == RELATIONSHIP_TYPES

        norm_msgs = build_flood_extraction_messages("Sample flood passage.", compact_mode=False)
        comp_msgs = build_flood_extraction_messages("Sample flood passage.", compact_mode=True)
        rec_msgs = build_targeted_recovery_messages("Sample passage.", recovery_kind="entities_and_claims")
        for label in ENTITY_TYPES:
            assert label in norm_msgs[0]["content"]
            assert label in comp_msgs[0]["content"]
            assert label in rec_msgs[0]["content"]
        for rel in RELATIONSHIP_TYPES:
            assert rel in norm_msgs[0]["content"]
            assert rel in comp_msgs[0]["content"]

        # Compact mode invariant preserved for token budget
        info_norm = inspect_prompt_construction("Sample passage.", compact_mode=False)
        info_comp = inspect_prompt_construction("Sample passage.", compact_mode=True)
        assert info_comp["system_chars"] < info_norm["system_chars"] * 0.65

    def test_ont_t08_schema_repository_retrieval_and_ontology_validator_agree(self) -> None:
        schema_constraint_names = {s.name for s in SCHEMA_STATEMENTS}
        for lbl in ENTITY_TYPES:
            assert f"{lbl.lower()}_id_unique" in schema_constraint_names
            assert lbl in BATCH_MERGE_ENTITY_QUERIES
        for lbl in PROVENANCE_ENTITY_TYPES:
            assert f"{lbl.lower()}_id_unique" in schema_constraint_names
        assert set(BATCH_MERGE_ENTITY_QUERIES.keys()) == set(ENTITY_TYPES)
        assert _DOMAIN_LABELS == frozenset(ENTITY_TYPES)


# ---------------------------------------------------------------------------
# Domain Modeling Distinctions (ONT-T09 .. ONT-T16)
# ---------------------------------------------------------------------------


class TestDomainModelingDistinctions:
    def test_ont_t09_municipality_zone_vs_municipal_corporation_organization(self) -> None:
        # Kochi as geographic Zone is valid
        assert check_entity_ontology_compatibility("Kochi", "Zone") == []
        # Kochi Municipal Corporation forced into Policy/Zone/Infrastructure/Project must be rejected
        for wrong_lbl in ("Zone", "Policy", "Infrastructure", "Project", "Mitigation", "Budget"):
            v = check_entity_ontology_compatibility("Kochi Municipal Corporation", wrong_lbl)
            assert any("OUT_OF_ONTOLOGY_ORGANIZATION" in msg for msg in v), f"Failed on {wrong_lbl}"

        # Canonical jurisdiction must NOT equate "Kochi Municipal Corporation" to geographic "Kochi"
        resolver = CanonicalEntityResolver()
        city_ward = resolver.resolve(label="Zone", raw_name="Ward 12", jurisdiction="Kochi")
        corp_ward = resolver.resolve(
            label="Zone", raw_name="Ward 12", jurisdiction="Kochi Municipal Corporation"
        )
        assert city_ward.jurisdiction_scope == "kochi"
        assert corp_ward.jurisdiction_scope != "kochi"

        # Legitimate instrument named with municipal modifier stays valid Policy/Project
        assert check_entity_ontology_compatibility("Municipal Floodplain Zoning Policy", "Policy") == []
        assert check_entity_ontology_compatibility("KSDMA Flood Action Plan", "Policy") == []
        # Plain agency abbreviations rejected across all active categories
        assert any(
            "OUT_OF_ONTOLOGY_ORGANIZATION" in m
            for m in check_entity_ontology_compatibility("KSDMA", "Policy")
        )
        assert any(
            "OUT_OF_ONTOLOGY_ORGANIZATION" in m
            for m in check_entity_ontology_compatibility("Ernakulam DDMA", "Policy")
        )

    def test_ont_t10_organization_canonical_with_agency_role_in_deferred_contract(self) -> None:
        assert "Organization" in DEFERRED_ENTITY_TYPES
        assert "Agency" not in DEFERRED_ENTITY_TYPES
        org_spec = DEFERRED_ENTITY_TYPES["Organization"]
        assert "agency" in org_spec.subtypes_or_roles
        assert "authority" in org_spec.subtypes_or_roles
        assert "municipal_corporation" in org_spec.subtypes_or_roles
        assert "organization_role" in org_spec.required_properties
        assert len(org_spec.r2_2_relationship_dependencies) >= 4

    def test_ont_t11_natural_river_lake_wetland_vs_engineered_infrastructure(self) -> None:
        for natural in ("Periyar River", "Vembanad Lake", "Mangalavanam Wetland", "Kochi Backwaters"):
            v = check_entity_ontology_compatibility(natural, "Infrastructure")
            assert any("OUT_OF_ONTOLOGY_NATURAL_FEATURE" in msg for msg in v), f"Not rejected: {natural}"
            wc = assess_watercourse_classification(natural)
            assert wc.classification == "natural_watercourse"
            assert wc.compatible_with_infrastructure is False

        # Engineered drainage assets stay valid
        for built in ("Perandoor stormwater canal", "Kochi pumping station", "riverside drainage culverts"):
            assert check_entity_ontology_compatibility(built, "Infrastructure") == []

    def test_ont_t12_ambiguous_canal_classification_preserves_uncertainty(self) -> None:
        # 1. Engineered evidence -> engineered_infrastructure, no review flag
        wc_eng = assess_watercourse_classification(
            "Edappally Canal",
            source_text="Edappally Canal is a lined stormwater canal expanded with retaining walls and sluice gates.",
        )
        assert wc_eng.classification == "engineered_infrastructure"
        assert wc_eng.compatible_with_infrastructure is True
        assert wc_eng.requires_review is False

        # 2. Explicit natural description -> natural_watercourse, rejected from Infrastructure
        wc_nat = assess_watercourse_classification(
            "Karamana Canal",
            source_text="Karamana Canal is a natural watercourse meandering through low-lying marshes.",
        )
        assert wc_nat.classification == "natural_watercourse"
        assert wc_nat.compatible_with_infrastructure is False
        v_nat = check_entity_ontology_compatibility(
            "Karamana Canal",
            "Infrastructure",
            source_text="Karamana Canal is a natural watercourse meandering through low-lying marshes.",
        )
        assert any("OUT_OF_ONTOLOGY_NATURAL_FEATURE" in msg for msg in v_nat)

        # 3. Unqualified ambiguous canal -> requires_review=True preserved & surfaced by pipeline warning
        wc_amb = assess_watercourse_classification(
            "Champakkara Canal",
            source_text="Water levels rose near Champakkara Canal following continuous downpours.",
        )
        assert wc_amb.classification == "ambiguous_watercourse"
        assert wc_amb.requires_review is True

    def test_ont_t13_general_flood_risk_vs_specific_historical_weather_event(self) -> None:
        # General Risk types remain accepted
        for risk_name in ("monsoon flooding", "flash floods", "urban waterlogging risk", "tidal surge flooding"):
            assert check_entity_ontology_compatibility(risk_name, "Risk") == []
            assert classify_hazard_vs_event(risk_name).compatible_with_risk is True

        # Specific historical/dated WeatherEvent occurrences must NOT be silently forced into Risk
        for event_name in (
            "August 2018 Kerala extreme rainfall event",
            "Cyclone Ockhi 2017",
            "15 August 2018 cloudburst",
        ):
            cls = classify_hazard_vs_event(event_name)
            assert cls.classification == "observed_weather_event"
            assert cls.compatible_with_risk is False
            v = check_entity_ontology_compatibility(event_name, "Risk")
            assert any("OUT_OF_ONTOLOGY_WEATHER_EVENT" in msg for msg in v)

    def test_ont_t14_observed_weather_event_vs_hypothetical_future_hazard(self) -> None:
        observed = classify_hazard_vs_event("August 2018 Kerala deluge episode")
        assert observed.classification == "observed_weather_event"
        assert observed.compatible_with_risk is False

        for hypothetical in ("100-year flood hazard", "projected 2050 sea-level rise flood risk"):
            hyp = classify_hazard_vs_event(hypothetical)
            assert hyp.classification == "general_or_hypothetical_hazard"
            assert hyp.compatible_with_risk is True
            assert check_entity_ontology_compatibility(hypothetical, "Risk") == []

    def test_ont_t15_distinct_entities_sharing_name_stay_separate(self) -> None:
        resolver = CanonicalEntityResolver()
        e1 = resolver.resolve(label="Zone", raw_name="Ward 12", jurisdiction="Kochi")
        e2 = resolver.resolve(label="Zone", raw_name="Ward 12", jurisdiction="Chennai")
        assert e1.entity_id != e2.entity_id

    def test_ont_t16_entity_identity_stability_for_canonical_records(self) -> None:
        resolver = CanonicalEntityResolver()
        d1 = resolver.resolve(label="Infrastructure", raw_name="TP Canal", jurisdiction="Ernakulam")
        d2 = resolver.resolve(label="Infrastructure", raw_name="Thevara-Perandoor Canal", jurisdiction="Kochi")
        assert d1.canonical_name == "perandoor canal"
        assert d1.entity_id == d2.entity_id
        # Exact deterministic ID preserved for existing canonical rules
        assert d1.entity_id == resolver.resolve(
            label="Infrastructure", raw_name="Perandoor Canal", jurisdiction="Ernakulam"
        ).entity_id
        with pytest.raises(ValueError, match="INVALID_CANONICAL_ENTITY_LABEL"):
            resolver.resolve(label="Claim", raw_name="some claim")


# ---------------------------------------------------------------------------
# End-to-End Integration & Preservation (ONT-T17 .. ONT-T28)
# ---------------------------------------------------------------------------


class TestIntegrationAndPreservation:
    def test_ont_t17_controlled_valid_extraction_output_and_ambiguous_canal_review_gate(self) -> None:
        # Part A: Clean engineered canal + unambiguous domain entities -> ACCEPTED & safe_for_persistence=True
        clean_src = (
            "Ward 12 has high monsoon flooding exposure near Edappally stormwater canal, "
            "and Urban Flood Building Code regulates storm drains in Ward 12."
        )
        clean_payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="monsoon flooding", entity_type="Risk", properties={}, confidence=0.85),
                ExtractedEntitySchema(name="Edappally stormwater canal", entity_type="Infrastructure", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="storm drains", entity_type="Infrastructure", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Urban Flood Building Code", entity_type="Policy", properties={}, confidence=0.9),
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity="Ward 12",
                    relationship_type="HAS_RISK",
                    target_entity="monsoon flooding",
                    evidence_quote="Ward 12 has high monsoon flooding exposure",
                    confidence=0.9,
                )
            ],
            claims=[
                ExtractedClaimSchema(
                    claim_text="Ward 12 has high monsoon flooding exposure.",
                    subject_entity="Ward 12",
                    evidence_quote="Ward 12 has high monsoon flooding exposure",
                    confidence=0.9,
                )
            ],
        )
        clean_pipe = ExtractionPipeline(_StubLLMProvider(clean_payload))
        clean_out = clean_pipe.extract_from_chunk(DocumentChunk("C-R21-OK", "D-R21", "kochi.pdf", 1, 0, clean_src))
        clean_dec = clean_pipe.last_quality_gate_decision
        assert clean_dec is not None
        assert clean_dec.safe_for_persistence is True
        assert clean_dec.status.value == "ACCEPTED"
        assert len(clean_out["entities"]) == 5
        assert len(clean_out["claims"]) == 1
        assert len(clean_out["evidence"]) == 1

        # Part B: Unqualified ambiguous canal -> quarantined for review, safe_for_persistence=False, legitimate partial records preserved
        amb_src = (
            "Ward 12 has high monsoon flooding exposure near Champakkara Canal, "
            "and Urban Flood Building Code regulates storm drains in Ward 12."
        )
        amb_payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="monsoon flooding", entity_type="Risk", properties={}, confidence=0.85),
                ExtractedEntitySchema(name="Champakkara Canal", entity_type="Infrastructure", properties={}, confidence=0.8),
                ExtractedEntitySchema(name="storm drains", entity_type="Infrastructure", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Urban Flood Building Code", entity_type="Policy", properties={}, confidence=0.9),
            ],
            relationships=[clean_payload.relationships[0]],
            claims=[clean_payload.claims[0]],
        )
        amb_pipe = ExtractionPipeline(_StubLLMProvider(amb_payload))
        amb_out = amb_pipe.extract_from_chunk(DocumentChunk("C-R21-AMB", "D-R21", "kochi.pdf", 2, 1, amb_src))
        amb_dec = amb_pipe.last_quality_gate_decision
        assert amb_dec is not None
        assert amb_dec.safe_for_persistence is False
        assert amb_dec.status.value == "REVIEW_REQUIRED"
        assert any("AMBIGUOUS_WATERCOURSE_CLASSIFICATION" in w for w in amb_dec.warnings)
        assert "champakkara canal" not in [e.name for e in amb_out["entities"]]
        assert len(amb_out["entities"]) == 4
        assert len(amb_out["claims"]) == 1

    def test_ont_t18_unsupported_extraction_output_quarantined(self) -> None:
        src = (
            "Kochi Municipal Corporation reviewed flood risks near Vembanad Lake after "
            "Cyclone Ockhi 2017, while storm drains in Ward 12 were cleaned."
        )
        payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Kochi Municipal Corporation", entity_type="Policy", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Vembanad Lake", entity_type="Infrastructure", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Cyclone Ockhi 2017", entity_type="Risk", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="storm drains", entity_type="Infrastructure", properties={}, confidence=0.9),
            ],
            relationships=[],
            claims=[
                ExtractedClaimSchema(
                    claim_text="Storm drains in Ward 12 were cleaned.",
                    subject_entity="storm drains",
                    evidence_quote="storm drains in Ward 12 were cleaned.",
                    confidence=0.9,
                )
            ],
        )
        # 3/5 (60% > 50%) invalid -> catastrophic classification collapse (REJECTED)
        pipeline = ExtractionPipeline(_StubLLMProvider(payload))
        out = pipeline.extract_from_chunk(DocumentChunk("C-BAD", "D-BAD", "kochi.pdf", 2, 1, src))
        dec = pipeline.last_quality_gate_decision
        assert dec is not None
        assert dec.safe_for_persistence is False
        assert dec.status.value == "REJECTED"
        assert out["entities"] == []
        assert len(dec.quarantined_records) == 3

        # 1/3 (<= 50%) invalid -> REVIEW_REQUIRED, bad item quarantined, valid items preserved in out for audit
        payload_partial = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Kochi Municipal Corporation", entity_type="Policy", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="storm drains", entity_type="Infrastructure", properties={}, confidence=0.9),
            ],
            relationships=[],
            claims=[],
        )
        pipe_partial = ExtractionPipeline(_StubLLMProvider(payload_partial))
        out_partial = pipe_partial.extract_from_chunk(DocumentChunk("C-PART", "D-PART", "kochi.pdf", 2, 1, src))
        assert pipe_partial.last_quality_gate_decision is not None
        assert pipe_partial.last_quality_gate_decision.status.value == "REVIEW_REQUIRED"
        assert pipe_partial.last_quality_gate_decision.safe_for_persistence is False
        assert [e.name for e in out_partial["entities"]] == ["ward 12", "storm drains"]
        assert len(pipe_partial.last_quality_gate_decision.quarantined_records) == 1

    def test_ont_t19_persistence_interface_compatibility(self) -> None:
        conn = _RecordingMockConnection()
        repo = KnowledgeGraphRepository(conn)  # type: ignore[arg-type]
        for lbl in ENTITY_TYPES:
            count = repo.batch_upsert_entities(
                lbl,
                [{"id": f"{lbl[:3].upper()}-1", "name": f"sample {lbl.lower()}", "source_chunk_id": "C1"}],
            )
            assert count == 1
            res = repo.find_entities_by_label(lbl)
            assert isinstance(res, list)
        for deferred_or_invalid in ("Organization", "NaturalFeature", "WeatherEvent", "Unknown"):
            with pytest.raises(ValueError, match="not a recognized"):
                repo.batch_upsert_entities(deferred_or_invalid, [])
            with pytest.raises(ValueError, match="not a recognized"):
                repo.find_entities_by_label(deferred_or_invalid)

    def test_ont_t20_existing_relationship_constraints_intact(self) -> None:
        assert RELATIONSHIP_TYPES == (
            "HAS_RISK", "AFFECTS", "REQUIRES", "FUNDS", "LOCATED_IN", "ADDRESSES", "REGULATES", "APPLIES_TO"
        )
        assert all(
            pair[0] in ENTITY_TYPES and pair[1] in ENTITY_TYPES
            for pairs in RELATIONSHIP_COMPATIBILITY_MATRIX.values()
            for pair in pairs
        )
        # Reversed and invalid edges still rejected
        v = check_relationship_ontology_compatibility(
            source_name="Budget X",
            source_type="Budget",
            relationship_type="FUNDS",
            target_name="Project Y",
            target_type="Project",
            evidence_quote="Estimated budget X for proposed Project Y.",
        )
        assert any("UNCONFIRMED_FUNDING_COMMITMENT" in m for m in v)

    def test_ont_t21_entity_resolution_compatibility(self) -> None:
        resolver = EntityResolver(
            None,
            static_catalog=[
                EntityCatalogEntry("E-Z1", "Zone", "Ward 12", "ward 12"),
                EntityCatalogEntry("E-I1", "Infrastructure", "storm drains", "storm drains"),
            ],
        )
        out = resolver.resolve("Do storm drains in Ward 12 need maintenance?")
        assert set(out.resolved_names) == {"storm drains", "Ward 12"}

    def test_ont_t22_graph_retrieval_compatibility(self) -> None:
        conn = _RecordingMockConnection(
            graph_rows=[
                {
                    "chunk_id": "C1",
                    "text": "Storm drains in Ward 12 face flood risk.",
                    "page_number": 1,
                    "document_id": "D1",
                    "source_path": "doc.pdf",
                    "source_title": "Doc",
                    "source_origin": "pdf",
                    "matched_entity_ids": ["ENT-ZONE-1"],
                    "matched_entity_names": ["Ward 12"],
                    "distinct_entity_hits": 1,
                    "specificity_score": 0.5,
                }
            ]
        )
        gr = GraphRetriever(conn)  # type: ignore[arg-type]
        hits = gr.retrieve(QueryAnalysis("Ward 12", "ward 12", "nl", ("Ward 12",), ("ward",), "risk"))
        assert len(hits) == 1
        assert any("e:Zone OR e:Risk" in c[0] and "e:Project" in c[0] for c in conn.calls)

    def test_ont_t23_context_construction_compatibility(self) -> None:
        conn = _RecordingMockConnection(
            context_row={
                "entities": [{"id": "ENT-1", "name": "Ward 12", "labels": ["Zone"], "source_chunk_id": "C1"}],
                "relationships": [],
                "claims": [{"id": "CLM-1", "statement": "Ward 12 floods.", "subject_entity_id": "ENT-1", "source_chunk_id": "C1"}],
                "evidence": [{"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C1", "text": "Ward 12 floods.", "supports": True}],
                "sources": [{"id": "DOC-1", "title": "Doc 1"}],
            }
        )
        cb = ContextBuilder(conn)  # type: ignore[arg-type]
        chunk = RetrievedChunk("C1", "Ward 12 floods.", 1, "DOC-1", "doc.pdf", 0.9, 1.0, 0.5, 0.9, 1.0, 0.5, 0.8, ("vector",))
        ctx = cb.build_context([chunk])
        assert len(ctx["entities"]) == 1
        assert len(ctx["claims"]) == 1
        assert len(ctx["evidence"]) == 1

    def test_ont_t24_api_serialization_uses_synchronized_labels(self) -> None:
        class _FakeGraphService(GraphReadService):
            def __init__(self) -> None:
                pass

            def get_graph_summary(self) -> dict[str, Any]:
                return {
                    "entities": 7,
                    "relationships": 5,
                    "total_nodes": 11,
                    "total_relationships": 10,
                    "documents": 1,
                    "chunks": 1,
                    "claims": 1,
                    "evidence": 1,
                    "entity_types": len(ENTITY_TYPES),
                    "relationship_types": 5,
                    "domain_entity_labels": list(ENTITY_TYPES),
                    "relationship_type_names": ["HAS_RISK"],
                    "bounded": False,
                }

        app.dependency_overrides[get_graph_read_service] = lambda: _FakeGraphService()
        try:
            client = TestClient(app)
            resp = client.get("/api/v1/graph/summary")
            assert resp.status_code == 200
            data = resp.json()
            assert data["domain_entity_labels"] == list(ENTITY_TYPES)
        finally:
            app.dependency_overrides.clear()

    def test_ont_t25_frontend_entity_type_handling_synchronized(self) -> None:
        graph_ts = (PROJECT_ROOT / "frontend" / "src" / "types" / "graph.ts").read_text(encoding="utf-8")
        docs_ts = (PROJECT_ROOT / "frontend" / "src" / "types" / "documents.ts").read_text(encoding="utf-8")
        adapters_ts = (PROJECT_ROOT / "frontend" / "src" / "services" / "api" / "adapters.ts").read_text(encoding="utf-8")
        config_ts = (PROJECT_ROOT / "frontend" / "src" / "components" / "graph" / "entityTypeConfig.ts").read_text(encoding="utf-8")

        for lbl in ENTITY_TYPES:
            assert f"'{lbl}'" in graph_ts
            assert f"{lbl}:" in config_ts
        for prov in PROVENANCE_ENTITY_TYPES:
            assert f"'{prov}'" in graph_ts
        assert "GraphDomainEntityType" in docs_ts
        assert "GRAPH_ENTITY_TYPES" in adapters_ts
        assert "PREFERRED_LABELS: readonly string[] = GRAPH_ENTITY_TYPES" in adapters_ts

    def test_ont_t26_provenance_and_ont_t28_unknown_page_and_quarantine_preserved(self) -> None:
        src = "Perandoor canal desilting requires INR 50 lakh."
        payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="KSDMA", entity_type="Policy", properties={}, confidence=0.8),
                ExtractedEntitySchema(name="INR 50 lakh", entity_type="Budget", properties={}, confidence=0.9),
            ],
            relationships=[],
            claims=[
                ExtractedClaimSchema(
                    claim_text="Perandoor canal desilting requires INR 50 lakh.",
                    subject_entity="INR 50 lakh",
                    evidence_quote="Perandoor canal desilting requires INR 50 lakh.",
                    confidence=0.9,
                )
            ],
        )
        pipeline = ExtractionPipeline(_StubLLMProvider(payload), reject_on_review_required=True)
        out = pipeline.extract_from_chunk(DocumentChunk("C-UNK", "D-UNK", "kochi.pdf", -1, 0, src))
        # Page -1 unknown-page sentinel preserved on provenance report; KSDMA quarantined; reject_on_review_required blocks persistence output
        assert pipeline.last_provenance_report is not None
        assert pipeline.last_provenance_report.page_number == -1
        dec = pipeline.last_quality_gate_decision
        assert dec is not None
        assert dec.safe_for_persistence is False
        assert out["entities"] == []
        assert any("KSDMA" in q.summary for q in dec.quarantined_records)

    def test_ont_t27_existing_retrieval_applicability_preserved(self) -> None:
        cov = assess_evidence_coverage(
            QueryAnalysis(
                "What budget allocation is approved for Kochi Perandoor canal drainage?",
                "what budget allocation is approved for kochi perandoor canal drainage",
                "nl",
                (),
                ("budget", "allocation", "approved", "kochi", "perandoor", "canal", "drainage"),
                "budget",
            ),
            chunks=[
                RetrievedChunk("C-FEMA", "Flood insurance from FEMA helps families.", 10, "DOC-FEMA", "Floods.pdf", 0.65, 0.0, 0.0, 0.5, 0.0, 0.0, 0.3, ("vector",))
            ],
            entities=[{"id": "E1", "name": "flood insurance policy", "labels": ["Policy"], "source_chunk_id": "C-FEMA"}],
            claims=[{"id": "CLM-1", "statement": "Flood insurance helps families.", "subject_entity_id": "E1", "source_chunk_id": "C-FEMA"}],
            evidence=[{"id": "EV-1", "claim_id": "CLM-1", "chunk_id": "C-FEMA", "text": "Flood insurance from FEMA helps families.", "supports": True}],
            sources=[{"id": "DOC-FEMA", "title": "Floods", "jurisdiction": "United States"}],
            context_metadata={"conflicting_evidence_ids": [], "omitted_evidence_count": 0},
            component_statuses={"vector": "ok", "keyword": "ok", "graph": "ok"},
        )
        assert cov.recommended_retrieval_status == "insufficient_evidence"
        assert cov.conclusion_readiness != "ready_for_synthesis"


# ---------------------------------------------------------------------------
# R2.1 Targeted Closure (R21-R01 .. R21-R07)
# ---------------------------------------------------------------------------


class TestTargetedClosureR21:
    """Focused verification of R21-R01..R21-R07 with independent expected outcomes."""

    def test_r21_r01_entity_specific_watercourse_association_no_sibling_leakage(self) -> None:
        # Unrelated engineered canal in the same passage must NOT make Canal A engineered_infrastructure
        passage = "Canal A is beside a village. Canal B was excavated and lined."
        wc_a = assess_watercourse_classification("Canal A", source_text=passage)
        wc_b = assess_watercourse_classification("Canal B", source_text=passage)
        assert wc_a.classification == "ambiguous_watercourse"
        assert wc_a.requires_review is True
        assert wc_b.classification == "engineered_infrastructure"
        assert wc_b.requires_review is False

        # Unrelated natural watercourse in the same passage must NOT taint engineered Canal A
        mixed = "Canal A was excavated and lined. River B is a natural watercourse."
        wc_a2 = assess_watercourse_classification("Canal A", source_text=mixed)
        assert wc_a2.classification == "engineered_infrastructure"
        assert wc_a2.requires_review is False

        # Same-sentence clause split isolates opposite descriptions cleanly
        same_sent = "Canal A is a natural watercourse, whereas Canal B was excavated and lined."
        wc_s_a = assess_watercourse_classification("Canal A", source_text=same_sent)
        wc_s_b = assess_watercourse_classification("Canal B", source_text=same_sent)
        assert wc_s_a.classification == "natural_watercourse"
        assert wc_s_a.compatible_with_infrastructure is False
        assert wc_s_b.classification == "engineered_infrastructure"
        assert wc_s_b.requires_review is False

        # Nearby unrelated infrastructure (culvert) in another clause/sentence does not leak into Canal A
        nearby = "Champakkara Canal lies near residential homes. A nearby culvert was upgraded."
        wc_near = assess_watercourse_classification("Champakkara Canal", source_text=nearby)
        assert wc_near.classification == "ambiguous_watercourse"
        assert wc_near.requires_review is True

        # Bounded cross-sentence anaphora works when prior sentence had sole target, stops when interrupted
        anaphora_ok = "Edappally Canal crosses Ward 12. It was excavated and lined with concrete."
        assert assess_watercourse_classification("Edappally Canal", source_text=anaphora_ok).classification == "engineered_infrastructure"

        anaphora_blocked = "Edappally Canal crosses Ward 12. Pumping Station X overlooks Vembanad Lake. It was excavated and lined."
        assert assess_watercourse_classification("Edappally Canal", source_text=anaphora_blocked).classification == "ambiguous_watercourse"

    def test_r21_r02_negation_proposed_hypothetical_and_maintenance_distinctions(self) -> None:
        # Negated engineering must NOT yield engineered_infrastructure
        for neg_text in (
            "Canal A is not a constructed watercourse.",
            "Canal A is unlined and was never excavated.",
            "Canal A has no concrete lining or sluice gates.",
        ):
            wc = assess_watercourse_classification("Canal A", source_text=neg_text)
            assert wc.classification == "ambiguous_watercourse", neg_text
            assert wc.requires_review is True

        # Proposed / conditional / hypothetical engineering must NOT prove existing built asset
        for prop_text in (
            "Canal A is proposed to be excavated and lined.",
            "Canal A is planned to be widened under the future drainage scheme.",
            "If Canal A were excavated and lined, peak waterlogging would drop.",
        ):
            wc = assess_watercourse_classification("Canal A", source_text=prop_text)
            assert wc.classification == "ambiguous_watercourse", prop_text
            assert wc.requires_review is True

        # Conflicting natural + engineered cues -> preserve ambiguity / review_required
        conflict_text = "Canal A is a natural watercourse that was later lined with concrete embankments."
        wc_conf = assess_watercourse_classification("Canal A", source_text=conflict_text)
        assert wc_conf.classification == "ambiguous_watercourse"
        assert wc_conf.requires_review is True

        # Positive maintenance control from existing corpus MUST remain engineered_infrastructure
        maint_text = "Perandoor Canal requires regular desilting before monsoon."
        wc_maint = assess_watercourse_classification("Perandoor Canal", source_text=maint_text)
        assert wc_maint.classification == "engineered_infrastructure"
        assert wc_maint.requires_review is False

    def test_r21_r03_hazard_vs_observed_event_and_pipeline_integration(self) -> None:
        expected_cases = [
            ("Cyclone risk", "general_or_hypothetical_hazard", True, False),
            ("Cyclone hazard", "general_or_hypothetical_hazard", True, False),
            ("Projected cyclone risk", "general_or_hypothetical_hazard", True, False),
            ("Monsoon flooding", "general_or_hypothetical_hazard", True, False),
            ("Projected 2050 flood risk", "general_or_hypothetical_hazard", True, False),
            ("2018 flood risk", "general_or_hypothetical_hazard", True, False),
            ("2018 Kerala floods", "observed_weather_event", False, False),
            ("August 2018 rainfall event", "observed_weather_event", False, False),
            ("Cyclone Ockhi 2017", "observed_weather_event", False, False),
            ("2030 coastal flooding", "uncertain_hazard_or_event", True, True),
        ]
        for term, exp_cls, exp_compat, exp_review in expected_cases:
            res = classify_hazard_vs_event(term)
            assert res.classification == exp_cls, f"{term}: got {res}"
            assert res.compatible_with_risk is exp_compat, f"{term}: compat={res.compatible_with_risk}"
            assert res.requires_review is exp_review, f"{term}: review={res.requires_review}"

        # Verify ExtractionPipeline preserves "Cyclone risk" / "Projected cyclone risk" and quarantines "2018 Kerala floods"
        src = "Zone A faces Projected cyclone risk, whereas 2018 Kerala floods caused severe damage."
        payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Zone A", entity_type="Zone", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Projected cyclone risk", entity_type="Risk", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="2018 Kerala floods", entity_type="Risk", properties={}, confidence=0.9),
            ],
            relationships=[],
            claims=[],
        )
        pipe = ExtractionPipeline(_StubLLMProvider(payload))
        out = pipe.extract_from_chunk(DocumentChunk("C-HAZ", "D-HAZ", "k.pdf", 1, 0, src))
        assert [e.name for e in out["entities"]] == ["zone a", "projected cyclone risk"]
        assert pipe.last_quality_gate_decision is not None
        assert pipe.last_quality_gate_decision.status.value == "REVIEW_REQUIRED"
        assert any("2018 Kerala floods" in q.summary for q in pipe.last_quality_gate_decision.quarantined_records)

    def test_r21_r04_ambiguous_watercourse_blocked_from_cache_and_orchestrator_writes(self, tmp_path: Path) -> None:
        import pymupdf

        pdf_path = tmp_path / "amb_canal.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        text = "Canal A is beside a village. Canal B was excavated and lined in Ward 12."
        page.insert_text((50, 50), text)
        doc.save(pdf_path)
        doc.close()

        class _SimpleEmbedder(EmbeddingModel):
            @property
            def dimension(self) -> int:
                return 4

            def embed_text(self, t: str) -> list[float]:
                return [0.5, 0.5, 0.5, 0.5]

            def embed_batch(self, ts):
                return [[0.5, 0.5, 0.5, 0.5] for _ in ts]

        payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Canal A", entity_type="Infrastructure", properties={}, confidence=0.8),
                ExtractedEntitySchema(name="Canal B", entity_type="Infrastructure", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
            ],
            relationships=[],
            claims=[],
        )
        cache = PersistentExtractionCache(tmp_path / "ext_cache")
        conn = _RecordingMockConnection()
        orch = IngestionOrchestrator(
            KnowledgeGraphRepository(conn),  # type: ignore[arg-type]
            _SimpleEmbedder(),
            _StubLLMProvider(payload),
            extraction_cache=cache,
        )
        assert orch.process_document(pdf_path) is True
        dec = orch.extractor.last_quality_gate_decision
        assert dec is not None
        assert dec.status.value == "REVIEW_REQUIRED"
        assert dec.safe_for_persistence is False
        assert any("AMBIGUOUS_WATERCOURSE_CLASSIFICATION" in w for w in dec.warnings)

        # PersistentExtractionCache refuses to cache unsafe REVIEW_REQUIRED result
        assert list((tmp_path / "ext_cache").rglob("*.json")) == []

        # Recording connection proves Canal A was NOT persisted as :Infrastructure while Canal B & Ward 12 were
        inf_writes = [params["items"] for cypher, params in conn.calls if "MERGE (n:Infrastructure" in cypher]
        written_names = {item["name"] for batch in inf_writes for item in batch}
        assert "canal a" not in written_names
        assert "canal b" in written_names

    def test_r21_r05_semantic_validation_bypass_blocked_across_ingestion_paths(self, tmp_path: Path) -> None:
        # Direct CanonicalEntityResolver is intentionally an identity-mapping utility;
        # semantic validation is owned by ExtractionPipeline and enforced before persistence.
        resolver = CanonicalEntityResolver()
        direct = resolver.resolve(label="Policy", raw_name="KSDMA", jurisdiction="Kerala")
        assert direct.entity_id.startswith("ENT-")

        # Any attempt by LLM output or Orchestrator to persist KSDMA as Policy is blocked before DB write
        src = "KSDMA coordinated emergency flood preparedness in Ward 12."
        bad_payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="KSDMA", entity_type="Policy", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
            ],
            relationships=[],
            claims=[],
        )
        pipe = ExtractionPipeline(_StubLLMProvider(bad_payload))
        out = pipe.extract_from_chunk(DocumentChunk("C-BYP", "D-BYP", "k.pdf", 1, 0, src))
        assert [e.name for e in out["entities"]] == ["ward 12"]
        dec = pipe.last_quality_gate_decision
        assert dec is not None
        assert dec.safe_for_persistence is False
        assert any("KSDMA" in q.summary and "OUT_OF_ONTOLOGY_ORGANIZATION" in r for q in dec.quarantined_records for r in q.reasons)

    def test_r21_r06_prompt_and_ontology_fingerprints_invalidate_stale_cache(self, tmp_path: Path) -> None:
        assert PROMPT_VERSION == "oracle-flood-extraction-v3.1"
        assert PROMPT_FINGERPRINT == f"{PROMPT_VERSION}@{PROMPT_CONTENT_SHA256}"
        assert EXTRACTION_PROMPT_VERSION == PROMPT_FINGERPRINT
        assert EXTRACTION_ONTOLOGY_VERSION == VOCABULARY_CONTRACT_VERSION

        cache = PersistentExtractionCache(tmp_path / "ext_cache")
        chunk = DocumentChunk("C1", "D1", "k.pdf", 1, 0, "Ward 12 faces monsoon flooding.")
        payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="monsoon flooding", entity_type="Risk", properties={}, confidence=0.9),
            ],
            relationships=[],
            claims=[
                ExtractedClaimSchema(
                    claim_text="Ward 12 faces monsoon flooding.",
                    subject_entity="Ward 12",
                    evidence_quote="Ward 12 faces monsoon flooding.",
                    confidence=0.9,
                )
            ],
        )

        # Write entry under stale pre-R2.1 prompt/ontology versions
        stale_id = ExtractionCacheIdentity.from_components(
            chunk_text=chunk.text,
            provider_name="_StubLLMProvider",
            model_name="_StubLLMProvider",
            prompt_version="flood-extraction-prompt-1.0",
            ontology_version="stage5.1-ontology-1.0",
        )
        assert cache.put(
            stale_id,
            raw_extraction=payload,
            quality_gate_status="ACCEPTED",
            completeness_status="VALID_NON_EMPTY",
            safe_for_persistence=True,
        ) is True

        # Pipeline configured with updated EXTRACTION_PROMPT_VERSION misses stale cache cleanly and never overwrites it
        pipe = ExtractionPipeline(_StubLLMProvider(payload), extraction_cache=cache)
        pipe.extract_from_chunk(chunk)
        assert pipe.last_execution_telemetry["cache_hit"] is False
        assert pipe._extraction_cache._entry_path(stale_id).is_file()  # historical cache file preserved intact

    def test_r21_r07_unknown_page_sentinels_reconciled_across_boundaries(self) -> None:
        # 1. Ingestion side preserves page_number=-1 sentinel on DocumentChunk and ProvenanceReport
        pipe = ExtractionPipeline(
            _StubLLMProvider(
                DocumentExtractionSchema(
                    entities=[ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9)],
                    relationships=[],
                    claims=[
                        ExtractedClaimSchema(
                            claim_text="Ward 12 faces flooding.",
                            subject_entity="Ward 12",
                            evidence_quote="Ward 12 faces flooding.",
                            confidence=0.9,
                        )
                    ],
                )
            )
        )
        pipe.extract_from_chunk(DocumentChunk("C-UNK-P", "D-UNK-P", "k.pdf", -1, 0, "Ward 12 faces flooding."))
        assert pipe.last_provenance_report is not None
        assert pipe.last_provenance_report.page_number == -1

        # 2. Fusion strictly rejects invalid <= 0 pages (-1, 0) as non-positive ints while converting None -> 0 output sentinel
        assert ResultFusionEngine._validate_page_number(-1) == (False, None)
        assert ResultFusionEngine._validate_page_number(0) == (False, None)
        assert ResultFusionEngine._validate_page_number(None) == (True, None)
        assert ResultFusionEngine._validate_page_number(4) == (True, 4)

        # 3. ContextBuilder leaves claim/evidence page_number unset (None) when chunk has retrieval sentinel 0,
        # while propagating valid positive page numbers (>= 1).
        conn = _RecordingMockConnection(
            context_row={
                "entities": [{"id": "ENT-1", "name": "Ward 12", "labels": ["Zone"], "source_chunk_id": "C0"}],
                "relationships": [],
                "claims": [{"id": "CLM-0", "statement": "Ward 12 floods.", "subject_entity_id": "ENT-1", "source_chunk_id": "C0"}],
                "evidence": [{"id": "EV-0", "claim_id": "CLM-0", "chunk_id": "C0", "text": "Ward 12 floods.", "supports": True}],
                "sources": [{"id": "D1", "title": "Doc"}],
            }
        )
        cb = ContextBuilder(conn)  # type: ignore[arg-type]
        ctx_unk = cb.build_context(
            [RetrievedChunk("C0", "Ward 12 floods.", 0, "D1", "d.pdf", 0.9, 1.0, 0.5, 0.9, 1.0, 0.5, 0.8, ("vector",))]
        )
        assert ctx_unk["evidence"][0].get("page_number") is None
        assert ctx_unk["claims"][0].get("page_number") is None

        ctx_pos = cb.build_context(
            [RetrievedChunk("C0", "Ward 12 floods.", 7, "D1", "d.pdf", 0.9, 1.0, 0.5, 0.9, 1.0, 0.5, 0.8, ("vector",))]
        )
        assert ctx_pos["evidence"][0].get("page_number") == 7
        assert ctx_pos["claims"][0].get("page_number") == 7
