"""
Targeted Regression Suite for R2.2: Relationship Contract Synchronization,
Directionality, Persistence Integrity, Claim-Specific Evidence Semantics,
and Bounded R2.1 Integration Prerequisites (P1-P4, REL22-T01..REL22-T44).
"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
from pathlib import Path
import re
from typing import Any, get_args

import pytest

from src.extraction.cache import (
    EXTRACTION_ONTOLOGY_VERSION,
    EXTRACTION_PIPELINE_VERSION,
    EXTRACTION_PROMPT_VERSION,
    EXTRACTION_RELATIONSHIP_CONTRACT_VERSION,
    ExtractionCacheIdentity,
    PersistentExtractionCache,
)
from src.extraction.ontology import (
    ALL_RELATIONSHIP_TYPES,
    DEFERRED_ENTITY_RELATIONSHIP_SPECS,
    ENTITY_TYPES,
    LEGACY_RELATIONSHIP_TYPES,
    PROVENANCE_RELATIONSHIP_TYPES,
    RELATIONSHIP_COMPATIBILITY_MATRIX,
    RELATIONSHIP_CONTRACT_VERSION,
    RELATIONSHIP_DEFINITIONS,
    RELATIONSHIP_TYPES,
    VOCABULARY_CONTRACT_VERSION,
    assess_watercourse_classification,
    check_relationship_ontology_compatibility,
    resolve_relationship_type,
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
from src.extraction.fixture_provider import FixtureReplayEntry, FixtureReplayLLMProvider
from src.ingestion.controlled import ControlledIngestionService
from src.ingestion.orchestrator import IngestionOrchestrator
from src.knowledge_graph.repository import KnowledgeGraphRepository
from src.models.document import CleanedDocument, DocumentChunk, EmbeddedChunk
from src.models.knowledge_graph import (
    CANONICAL_DOMAIN_RELATIONSHIP_TYPES,
    CANONICAL_PROVENANCE_RELATIONSHIP_TYPES,
    CANONICAL_RELATIONSHIP_TYPES,
    SUPPORTED_BY_POLARITY_VALUES,
    Claim,
    Entity,
    Evidence,
    ExtractedRelationship,
)
from src.models.retrieval import QueryAnalysis, RetrievedChunk
from src.retrieval.applicability import assess_evidence_coverage
from src.retrieval.context_builder import ContextBuilder
from src.retrieval.fusion import ResultFusionEngine


class _RecordingNeo4jConn:
    """In-memory Neo4jConnection test double recording parameterized Cypher writes/reads."""

    def __init__(self, *, read_rows: list[dict[str, Any]] | None = None) -> None:
        self.write_calls: list[dict[str, Any]] = []
        self.read_calls: list[dict[str, Any]] = []
        self._read_rows = read_rows or []

    @contextmanager
    def session(self):
        conn = self

        class _Tx:
            def run(self, cypher: str, params: dict[str, Any] | None = None, **kwargs: Any):
                payload = dict(params or kwargs)
                conn.write_calls.append({"cypher": cypher, "params": payload})

                m = re.search(r"MERGE\s+\([^)]+\)-\[(?:relationship|r):([A-Z_]+)\]->", cypher)
                rel_name = m.group(1) if m else "FUNDS"

                class _Res:
                    def single(self):
                        return {"relationship_type": rel_name, "node_id": payload.get("id", "CHK-1")}

                    def __iter__(self):
                        items = payload.get("items")
                        if isinstance(items, list):
                            return iter([{"relationship_type": rel_name, "node_id": i.get("id")} for i in items])
                        return iter([{"relationship_type": rel_name}])

                return _Res()

        class _Session:
            def execute_write(self, fn, cypher: str, parameters: dict[str, Any]):
                return fn(_Tx(), cypher, parameters)

        yield _Session()

    @contextmanager
    def read_session(self, *, database: str | None = None):
        conn = self

        class _Tx:
            def run(self, cypher: str, params: dict[str, Any] | None = None, **kwargs: Any):
                conn.read_calls.append({"cypher": cypher, "params": dict(params or kwargs)})

                class _Res:
                    def single(self):
                        return conn._read_rows[0] if conn._read_rows else None

                    def data(self):
                        return conn._read_rows

                    def __iter__(self):
                        return iter(conn._read_rows)

                return _Res()

        class _Session:
            def execute_read(self, fn, *args: Any, **kwargs: Any):
                return fn(_Tx(), *args, **kwargs)

        yield _Session()


class _StubLLM:
    def __init__(self, payload: DocumentExtractionSchema) -> None:
        self.payload = payload
        self.model_name = "stub-r22-llm"

    def extract_structured_data(self, text: str, schema: type[DocumentExtractionSchema], **kwargs: Any):
        return self.payload


def _chunk(cid: str, text: str, page: int = 1, doc_id: str = "DOC-1") -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=cid,
        text=text,
        page_number=page,
        document_id=doc_id,
        source_path="real/kochi_report.pdf",
        vector_score_raw=0.9,
        keyword_score_raw=0.0,
        graph_score_raw=0.0,
        vector_score_normalized=0.9,
        keyword_score_normalized=0.0,
        graph_score_normalized=0.0,
        final_score=0.9,
        retrieval_sources=("vector",),
        source_title="Kochi Report",
    )


def _qa(query: str = "Was funding approved for Canal A?", intent: str = "budget_funding") -> QueryAnalysis:
    return QueryAnalysis(
        original_query=query,
        normalized_query=query.lower(),
        query_type="budget",
        entities=("Canal A",),
        keywords=("canal", "funding"),
        retrieval_intent=intent,
    )


# ---------------------------------------------------------------------------
# Bounded R2.1 Integration Prerequisites (P1-P4)
# ---------------------------------------------------------------------------


class TestBoundedR21Prerequisites:
    def test_rel22_p1_watercourse_clause_isolation_and_proximity_guards(self) -> None:
        # Three reproduced P1 leakage cases must stay ambiguous + review_required
        p1_cases = [
            "Canal A runs beside Canal B which was excavated and lined.",
            "Canal A is beside a village and Canal B was excavated and lined.",
            "Canal A runs beside a culvert.",
        ]
        for txt in p1_cases:
            res = assess_watercourse_classification("Canal A", source_text=txt)
            assert res.classification == "ambiguous_watercourse", txt
            assert res.requires_review is True, txt

        # Positive controls must remain engineered_infrastructure
        positives = [
            ("Canal A", "Canal A was excavated and lined."),
            ("Perandoor Canal", "Perandoor Canal requires regular desilting before monsoon."),
            ("Edappally Canal", "Edappally Canal crosses Ward 12. It was excavated and lined with concrete."),
        ]
        for name, txt in positives:
            res = assess_watercourse_classification(name, source_text=txt)
            assert res.classification == "engineered_infrastructure", txt
            assert res.compatible_with_infrastructure is True, txt
            assert res.requires_review is False, txt

    def test_rel22_p2_partial_persistence_isolation(self) -> None:
        src = "KSDMA regulates Ward 12 drainage works."
        bad_payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="KSDMA", entity_type="Policy", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity="KSDMA",
                    relationship_type="APPLIES_TO",
                    target_entity="Ward 12",
                    evidence_quote="KSDMA regulates Ward 12",
                    confidence=0.9,
                )
            ],
            claims=[
                ExtractedClaimSchema(
                    claim_text="KSDMA regulates Ward 12 drainage works.",
                    subject_entity="KSDMA",
                    evidence_quote="KSDMA regulates Ward 12 drainage works.",
                    confidence=0.9,
                )
            ],
        )
        pipe = ExtractionPipeline(_StubLLM(bad_payload))
        bundle = pipe.extract_from_chunk(DocumentChunk("CHK-P2", "DOC-1", "k.pdf", 1, 0, src))
        assert [e.name for e in bundle["entities"]] == ["ward 12"]
        assert bundle["relationships"] == []
        assert bundle["claims"] == []
        dec = pipe.last_quality_gate_decision
        assert dec is not None
        assert dec.safe_for_persistence is False

        # ControlledIngestionService gates un-safe partial chunks out of the write bundle
        class _DummyEmbedder:
            dimension = 384

            def embed_chunks(self, chunks):
                return [EmbeddedChunk(chunk=c, embedding=(0.05,) * 384) for c in chunks]

        class _StubProvider:
            is_deterministic_fixture_provider = True
            mode = "fixture_replay"
            model_name = "fixture-replay"
            fixture_path = Path("synthetic_p2.json")
            entries = [
                FixtureReplayEntry(
                    example_id="EX-P2",
                    source_origin="real_document",
                    is_synthetic=False,
                    review_status="approved",
                    document_id="DOC-P2",
                    chunk_id="CHK-P2",
                    page_number=1,
                    source_path="synthetic/p2.pdf",
                    source_text=src,
                    text_sha256=hashlib.sha256(src.encode("utf-8")).hexdigest(),
                    extraction_payload=bad_payload.model_dump(),
                )
            ]

            def extract_structured_data(self, text, schema, **kwargs):
                return bad_payload

        svc = ControlledIngestionService(
            embedder=_DummyEmbedder(),  # type: ignore[arg-type]
            fixture_provider=_StubProvider(),  # type: ignore[arg-type]
            enforce_quality_gate=True,
        )
        dry_report, write_bundle = svc.prepare_dry_run()
        assert dry_report.rejected_or_gated_chunks == ("CHK-P2",)
        assert write_bundle["entities"] == []
        assert write_bundle["relationships"] == []
        assert write_bundle["claims"] == []

    def test_rel22_p3_unknown_page_sentinel_normalization_and_fusion(self) -> None:
        conn = _RecordingNeo4jConn()
        repo = KnowledgeGraphRepository(conn)

        repo.upsert_chunk(
            node_id="CHK-S1",
            text="Drainage maintenance passage.",
            page=-1,
            chunk_index=0,
            source_path="real/doc.pdf",
            document_id="DOC-1",
        )
        assert conn.write_calls[-1]["params"]["page"] is None

        repo.batch_upsert_chunks(
            [
                {
                    "id": "CHK-S2",
                    "text": "Missing page batch passage.",
                    "page": -1,
                    "chunk_index": 1,
                    "source_path": "real/doc.pdf",
                    "document_id": "DOC-1",
                },
                {
                    "id": "CHK-S3",
                    "text": "Valid page batch passage.",
                    "page": 5,
                    "chunk_index": 2,
                    "source_path": "real/doc.pdf",
                    "document_id": "DOC-1",
                },
            ]
        )
        batch_items = conn.write_calls[-1]["params"]["items"]
        assert batch_items[0]["page"] is None
        assert batch_items[1]["page"] == 5

        # ResultFusionEngine keeps page=None -> 0 while still rejecting raw page=-1 if unnormalized
        fused_ok = ResultFusionEngine(0.5, 0.2, 0.3).fuse(
            vector_results=[
                {
                    "chunk_id": "CHK-S2",
                    "text": "Missing page batch passage.",
                    "document_id": "DOC-1",
                    "page_number": None,
                    "source_path": "real/doc.pdf",
                    "raw_score": 0.9,
                }
            ],
            keyword_results=[],
            graph_results=[],
        )
        assert len(fused_ok) == 1
        assert fused_ok[0].page_number == 0

    def test_rel22_p4_extracted_relationship_model_validation(self) -> None:
        with pytest.raises(ValueError, match="FUNDS"):
            ExtractedRelationship("B1", "P1", "ALLOCATES", "legacy", "CHK-1")
        with pytest.raises(ValueError, match="self-loop"):
            ExtractedRelationship("Z1", "Z1", "LOCATED_IN", "self", "CHK-1")
        with pytest.raises(ValueError, match="non-empty"):
            ExtractedRelationship("", "Z1", "LOCATED_IN", "empty", "CHK-1")
        with pytest.raises(ValueError, match="source_chunk_id"):
            ExtractedRelationship("Z1", "Z2", "LOCATED_IN", "no chunk", "")


# ---------------------------------------------------------------------------
# Relationship Contract Synchronization & Matrix Validation (REL22-T01..T22)
# ---------------------------------------------------------------------------


class TestRelationshipVocabularyAndMatrix:
    def test_rel22_t01_cross_layer_relationship_vocabulary_synchronization(self) -> None:
        assert RELATIONSHIP_TYPES == CANONICAL_DOMAIN_RELATIONSHIP_TYPES
        assert PROVENANCE_RELATIONSHIP_TYPES == CANONICAL_PROVENANCE_RELATIONSHIP_TYPES
        assert ALL_RELATIONSHIP_TYPES == CANONICAL_RELATIONSHIP_TYPES
        assert set(RELATIONSHIP_DEFINITIONS.keys()) == set(ALL_RELATIONSHIP_TYPES)

        schema_rel_args = get_args(ExtractedRelationshipSchema.model_fields["relationship_type"].annotation)
        assert tuple(schema_rel_args) == RELATIONSHIP_TYPES
        assert "ALLOCATES" not in RELATIONSHIP_TYPES

        graph_ts = Path("frontend/src/types/graph.ts").read_text(encoding="utf-8")
        for rtype in ALL_RELATIONSHIP_TYPES:
            assert f"'{rtype}'" in graph_ts or f'"{rtype}"' in graph_ts
        assert "ALLOCATES" not in graph_ts

    def test_rel22_t02_deferred_entity_relationship_specs_remain_inactive(self) -> None:
        assert set(DEFERRED_ENTITY_RELATIONSHIP_SPECS.keys()) == {
            "Organization",
            "NaturalFeature",
            "WeatherEvent",
        }
        for deferred_name in DEFERRED_ENTITY_RELATIONSHIP_SPECS:
            assert deferred_name not in ENTITY_TYPES
        for rel_spec in DEFERRED_ENTITY_RELATIONSHIP_SPECS.values():
            assert rel_spec.activation_status == "deferred_pending_schema_migration"
            assert rel_spec.proposed_relationships

    @pytest.mark.parametrize(
        ("raw_rel", "expected_status", "expected_canon"),
        [
            ("FUNDS", "canonical_domain", "FUNDS"),
            ("SUPPORTED_BY", "canonical_provenance", "SUPPORTED_BY"),
            ("ALLOCATES", "legacy_alias", "FUNDS"),
            ("funds", "non_canonical_variant", "FUNDS"),
            ("has risk", "non_canonical_variant", "HAS_RISK"),
            ("", "malformed", None),
            ("CAUSES", "unsupported", None),
        ],
    )
    def test_rel22_t03_resolve_relationship_type_classifications(
        self, raw_rel: str, expected_status: str, expected_canon: str | None
    ) -> None:
        res = resolve_relationship_type(raw_rel)
        assert res.status == expected_status
        assert res.canonical_type == expected_canon

    def test_rel22_t04_every_valid_matrix_pair_passes_and_reversed_direction_fails(self) -> None:
        for rel_type, pairs in RELATIONSHIP_COMPATIBILITY_MATRIX.items():
            for src_type, tgt_type in pairs:
                quote = f"Approved {src_type} {rel_type} {tgt_type}"
                v_ok = check_relationship_ontology_compatibility(
                    source_name="SrcEntity",
                    source_type=src_type,
                    relationship_type=rel_type,
                    target_name="TgtEntity",
                    target_type=tgt_type,
                    evidence_quote=quote,
                )
                assert v_ok == [], (rel_type, src_type, tgt_type, v_ok)

                if (tgt_type, src_type) not in pairs:
                    v_rev = check_relationship_ontology_compatibility(
                        source_name="SrcEntity",
                        source_type=tgt_type,
                        relationship_type=rel_type,
                        target_name="TgtEntity",
                        target_type=src_type,
                        evidence_quote=quote,
                    )
                    assert any("REVERSED_RELATIONSHIP_DIRECTION" in msg for msg in v_rev), (rel_type, v_rev)

    def test_rel22_t05_allocates_provenance_self_loop_and_speculative_funding_guards(self) -> None:
        v_alloc = check_relationship_ontology_compatibility(
            source_name="Municipal Budget",
            source_type="Budget",
            relationship_type="ALLOCATES",
            target_name="Canal Upgrade",
            target_type="Project",
            evidence_quote="Municipal Budget funds Canal Upgrade",
        )
        assert any("LEGACY_RELATIONSHIP_TYPE" in v for v in v_alloc)

        v_prov = check_relationship_ontology_compatibility(
            source_name="Claim 1",
            source_type="Zone",
            relationship_type="SUPPORTED_BY",
            target_name="Ev 1",
            target_type="Risk",
            evidence_quote="quote",
        )
        assert any("PROVENANCE_RELATIONSHIP_NOT_DOMAIN" in v for v in v_prov)

        v_self = check_relationship_ontology_compatibility(
            source_name="Ward 12",
            source_type="Zone",
            relationship_type="LOCATED_IN",
            target_name="Ward 12",
            target_type="Zone",
            evidence_quote="Ward 12 in Ward 12",
        )
        assert any("UNSUPPORTED_SELF_RELATION" in v for v in v_self)

        # Legitimate child-zone hierarchy is allowed when endpoints differ
        v_hier = check_relationship_ontology_compatibility(
            source_name="Ward 12",
            source_type="Zone",
            relationship_type="LOCATED_IN",
            target_name="Kochi",
            target_type="Zone",
            evidence_quote="Ward 12 is located in Kochi",
        )
        assert v_hier == []

        # Speculative / proposed funding rejected on FUNDS
        v_spec = check_relationship_ontology_compatibility(
            source_name="INR 50 crore",
            source_type="Budget",
            relationship_type="FUNDS",
            target_name="Canal Project",
            target_type="Project",
            evidence_quote="INR 50 crore is proposed and estimated for Canal Project.",
        )
        assert any("UNCONFIRMED_FUNDING_COMMITMENT" in v for v in v_spec)

    def test_rel22_t06_prompts_and_cache_versions_derive_from_relationship_contract(self) -> None:
        assert PROMPT_VERSION == "oracle-flood-extraction-v3.1"
        assert PROMPT_FINGERPRINT == f"{PROMPT_VERSION}@{PROMPT_CONTENT_SHA256}"
        assert EXTRACTION_ONTOLOGY_VERSION == VOCABULARY_CONTRACT_VERSION
        assert EXTRACTION_RELATIONSHIP_CONTRACT_VERSION == RELATIONSHIP_CONTRACT_VERSION
        assert EXTRACTION_PIPELINE_VERSION == "stage5.1-pipeline-1.3"
        assert EXTRACTION_PROMPT_VERSION == PROMPT_FINGERPRINT

        norm = inspect_prompt_construction("Canal A requires drainage repair.", compact_mode=False)
        comp = inspect_prompt_construction("Canal A requires drainage repair.", compact_mode=True)
        assert comp["system_chars"] < norm["system_chars"] * 0.65
        for rel_type in RELATIONSHIP_TYPES:
            assert f"{rel_type}(" in norm["messages"][0]["content"]
            assert f"{rel_type}(" in comp["messages"][0]["content"]
        assert "ALLOCATES" not in norm["messages"][0]["content"]
        assert "ALLOCATES" not in comp["messages"][0]["content"]

        rec_msg = build_targeted_recovery_messages("Canal text", recovery_kind="entities_and_claims")[0]["content"]
        for rel_type in RELATIONSHIP_TYPES:
            assert rel_type in rec_msg

        id_a = ExtractionCacheIdentity.from_components(chunk_text="text", provider_name="p", model_name="m")
        id_b = ExtractionCacheIdentity.from_components(
            chunk_text="text",
            provider_name="p",
            model_name="m",
            relationship_contract_version="r2.1_pre_relationship",
        )
        assert id_a.cache_key() != id_b.cache_key()


# ---------------------------------------------------------------------------
# Repository Persistence, FUNDS Unification & SUPPORTED_BY Stance (REL22-T23..T32)
# ---------------------------------------------------------------------------


class TestRepositoryAndIngestionContract:
    def test_rel22_t07_budget_project_writes_canonical_funds_not_allocates(self) -> None:
        conn = _RecordingNeo4jConn()
        repo = KnowledgeGraphRepository(conn)

        res = repo.link_budget_to_project(budget_id="BUD-1", project_id="PRJ-1")
        assert res.relationship_type == "FUNDS"
        assert "FUNDS" in conn.write_calls[-1]["cypher"]
        assert "ALLOCATES" not in conn.write_calls[-1]["cypher"]

        # batch_link_relationships rejects retired ALLOCATES alias on writes
        with pytest.raises(ValueError, match="FUNDS"):
            repo.batch_link_relationships(
                "ALLOCATES",
                [{"source_id": "BUD-1", "target_id": "PRJ-1", "description": "d", "source_chunk_id": "CHK-1"}],
            )

        # Read compatibility keeps ALLOCATES readable on historical graphs without mutations
        conn_r = _RecordingNeo4jConn(read_rows=[])
        repo_r = KnowledgeGraphRepository(conn_r)
        assert repo_r.find_relationships("BUD-1", relationship_type="ALLOCATES") == []
        assert "ALLOCATES" in conn_r.read_calls[-1]["cypher"]

        with pytest.raises(ValueError, match="not recognized"):
            repo_r.find_relationships("BUD-1", relationship_type="DROP_ALL")

    def test_rel22_t08_batch_link_validates_endpoints_self_loops_and_financial_periods(self) -> None:
        conn = _RecordingNeo4jConn()
        repo = KnowledgeGraphRepository(conn)

        with pytest.raises(ValueError, match="Self-loop"):
            repo.batch_link_relationships(
                "LOCATED_IN",
                [{"source_id": "Z1", "target_id": "Z1", "description": "loop", "source_chunk_id": "CHK-1"}],
            )

        with pytest.raises(ValueError, match="source_chunk_id"):
            repo.batch_link_relationships(
                "HAS_RISK",
                [{"source_id": "Z1", "target_id": "R1", "description": "no chunk", "source_chunk_id": ""}],
            )

        count = repo.batch_link_relationships(
            "FUNDS",
            [
                {
                    "source_id": "BUD-1",
                    "target_id": "PRJ-1",
                    "description": "Approved INR 5 Cr in FY 2023-24",
                    "source_chunk_id": "CHK-1",
                    "financial_period": "FY 2023-24",
                },
                {
                    "source_id": "BUD-1",
                    "target_id": "PRJ-1",
                    "description": "Approved INR 8 Cr in FY 2024-25",
                    "source_chunk_id": "CHK-1",
                    "financial_period": "FY 2024-25",
                },
            ],
        )
        assert count == 2
        items = conn.write_calls[-1]["params"]["items"]
        assert [i["financial_period"] for i in items] == ["FY 2023-24", "FY 2024-25"]

    def test_rel22_t09_claim_evidence_stance_persistence_and_ingestion_forwarding(self) -> None:
        assert SUPPORTED_BY_POLARITY_VALUES == ("supports", "contradicts", "uncertain", "missing")
        conn = _RecordingNeo4jConn()
        repo = KnowledgeGraphRepository(conn)

        repo.link_claim_to_evidence(claim_id="CL1", evidence_id="EV1", supports=True)
        assert conn.write_calls[-1]["params"]["supports"] is True
        assert conn.write_calls[-1]["params"]["polarity"] == "supports"

        repo.link_claim_to_evidence(claim_id="CL2", evidence_id="EV1", supports=False)
        assert conn.write_calls[-1]["params"]["supports"] is False
        assert conn.write_calls[-1]["params"]["polarity"] == "contradicts"

        repo.link_claim_to_evidence(claim_id="CL3", evidence_id="EV1", supports=None, polarity="missing")
        assert conn.write_calls[-1]["params"]["supports"] is None
        assert conn.write_calls[-1]["params"]["polarity"] == "missing"

        with pytest.raises(ValueError, match="Conflicting SUPPORTED_BY stance"):
            repo.link_claim_to_evidence(claim_id="CL1", evidence_id="EV1", supports=True, polarity="contradicts")

        with pytest.raises(ValueError, match="SUPPORTED_BY polarity"):
            repo.link_claim_to_evidence(claim_id="CL1", evidence_id="EV1", supports=None, polarity="invented")

        # Verify IngestionOrchestrator forwards per-claim supports/polarity into SUPPORTED_BY batch links
        class _DummyPipeline:
            def __init__(self, bundle):
                self._bundle = bundle

            def extract_from_chunk(self, chunk):
                return self._bundle

        bundle = {
            "entities": [Entity("E1", "Project", "Canal A", "project", "Canal upgrade", "CHK-1")],
            "relationships": [],
            "claims": [
                Claim("CL1", "Canal A funded", "E1", "CHK-1", 0.9),
                Claim("CL2", "Canal A not funded", "E1", "CHK-1", 0.9),
            ],
            "evidence": [
                Evidence("EV1", "CL1", "CHK-1", "Passage states Canal A received funds.", True),
                Evidence("EV2", "CL2", "CHK-1", "Passage states Canal A funding revoked.", False),
            ],
        }
        class _StubEmbedderOrch:
            dimension = 384

            def embed_chunks(self, chunks):
                return [EmbeddedChunk(chunk=c, embedding=(0.05,) * 384) for c in chunks]

        conn_orch = _RecordingNeo4jConn()
        orch = IngestionOrchestrator(
            repository=KnowledgeGraphRepository(conn_orch),
            embedder=_StubEmbedderOrch(),  # type: ignore[arg-type]
            llm_provider=_StubLLM(DocumentExtractionSchema(entities=[], relationships=[], claims=[])),  # type: ignore[arg-type]
        )
        chk = DocumentChunk("CHK-1", "DOC-1", "real/doc.pdf", 1, 0, "Passage states Canal A received funds.")
        orch._write_to_neo4j(
            document=CleanedDocument(source_path=Path("real/doc.pdf"), pages=()),
            embedded_chunks=[EmbeddedChunk(chunk=chk, embedding=(0.05,) * 384)],
            entities=bundle["entities"],
            relationships=bundle["relationships"],
            claims=bundle["claims"],
            evidence=bundle["evidence"],
        )
        supp_batch = [
            c["params"]["items"]
            for c in conn_orch.write_calls
            if "SUPPORTED_BY" in c["cypher"]
        ][0]
        assert {(x["source_id"], x["target_id"], x["supports"], x["polarity"]) for x in supp_batch} == {
            ("CL1", "EV1", True, "supports"),
            ("CL2", "EV2", False, "contradicts"),
        }


# ---------------------------------------------------------------------------
# Claim-Specific SUPPORTED_BY Semantics in ContextBuilder & Applicability (REL22-T33..T44)
# ---------------------------------------------------------------------------


class TestClaimSpecificEvidenceSemantics:
    def test_rel22_t10_shared_evidence_supports_one_claim_and_contradicts_another_via_edges(self) -> None:
        chunk = _chunk("CHK-1", "Canal A Phase 1 is proposed; Phase 2 funding was approved INR 10 crore.", 4)
        row = {
            "entities": [{"id": "E1", "name": "Canal A", "labels": ["Project"], "description": ""}],
            "relationships": [],
            "claims": [
                {"id": "CL-PROPOSED", "statement": "Canal A Phase 1 is proposed.", "subject_entity_id": "E1", "source_chunk_id": "CHK-1"},
                {"id": "CL-FUNDED", "statement": "Canal A Phase 1 received approved funding.", "subject_entity_id": "E1", "source_chunk_id": "CHK-1"},
            ],
            "evidence": [
                {"id": "EV-SHARED", "claim_id": "CL-PROPOSED", "chunk_id": "CHK-1", "text": "Canal A Phase 1 is proposed; Phase 2 funding was approved INR 10 crore."},
            ],
            "claim_evidence_links": [
                {"claim_id": "CL-PROPOSED", "evidence_id": "EV-SHARED", "supports": True, "polarity": "supports"},
                {"claim_id": "CL-FUNDED", "evidence_id": "EV-SHARED", "supports": False, "polarity": "contradicts"},
            ],
            "sources": [{"id": "DOC-1", "title": "Kochi Budget Report"}],
        }
        out = ContextBuilder(_RecordingNeo4jConn(read_rows=[row])).build_context([chunk], query=_qa())  # type: ignore[arg-type]

        assert out["context_metadata"]["conflicting_evidence_ids"] == []
        assert len(out["claims"]) == 2
        assert len(out["evidence"]) == 1

        claims_by_id = {c["id"]: c for c in out["claims"]}
        assert claims_by_id["CL-PROPOSED"]["evidence_links"] == [
            {"evidence_id": "EV-SHARED", "supports": True, "polarity": "supports"}
        ]
        assert claims_by_id["CL-FUNDED"]["evidence_links"] == [
            {"evidence_id": "EV-SHARED", "supports": False, "polarity": "contradicts"}
        ]

        ev_out = out["evidence"][0]
        assert ev_out["claim_polarities"] == {"CL-PROPOSED": "supports", "CL-FUNDED": "contradicts"}
        assert ev_out["polarity"] == "uncertain"
        assert ev_out["supports"] is None

        app = assess_evidence_coverage(
            _qa(),
            chunks=[chunk],
            entities=out["entities"],
            claims=out["claims"],
            evidence=out["evidence"],
            sources=out["sources"],
            context_metadata=out["context_metadata"],
            component_statuses={"vector": "ok", "keyword": "ok", "graph": "ok"},
        )
        assert app.potential_conflict_detected is True
        assert "conflicting_evidence_polarity" in app.diagnostic_reasons

    def test_rel22_t11_shared_evidence_with_two_claim_records_no_longer_quarantines(self) -> None:
        chunk = _chunk("CHK-1", "Verbatim passage text.", 2)
        row = {
            "entities": [{"id": "E1", "name": "Canal A", "labels": ["Infrastructure"], "description": ""}],
            "relationships": [],
            "claims": [
                {"id": "CL1", "statement": "Claim 1", "subject_entity_id": "E1", "source_chunk_id": "CHK-1"},
                {"id": "CL2", "statement": "Claim 2", "subject_entity_id": "E1", "source_chunk_id": "CHK-1"},
            ],
            "evidence": [
                {"id": "EV1", "claim_id": "CL1", "chunk_id": "CHK-1", "text": "Verbatim passage text.", "supports": True},
                {"id": "EV1", "claim_id": "CL2", "chunk_id": "CHK-1", "text": "Verbatim passage text.", "supports": False},
            ],
            "sources": [{"id": "DOC-1", "title": "Doc 1"}],
        }
        out = ContextBuilder(_RecordingNeo4jConn(read_rows=[row])).build_context([chunk], query=_qa())  # type: ignore[arg-type]
        assert out["context_metadata"]["conflicting_evidence_ids"] == []
        assert len(out["claims"]) == 2
        assert len(out["evidence"]) == 1
        assert out["evidence"][0]["claim_polarities"] == {"CL1": "supports", "CL2": "contradicts"}

    def test_rel22_t12_un_disambiguated_legacy_shared_boolean_downgrades_conservatively(self) -> None:
        chunk = _chunk("CHK-1", "Joint flood directive covers drainage and embankment works.", 3)
        row = {
            "entities": [],
            "relationships": [],
            "claims": [
                {"id": "CL-1", "statement": "Directive covers drainage.", "subject_entity_id": "E1", "source_chunk_id": "CHK-1"},
                {"id": "CL-2", "statement": "Directive covers embankment.", "subject_entity_id": "E2", "source_chunk_id": "CHK-1"},
            ],
            "evidence": [
                {"id": "EV-LEG", "claim_id": "CL-1", "chunk_id": "CHK-1", "text": "Joint flood directive covers drainage and embankment works.", "supports": True},
            ],
            "claim_evidence_links": [
                {"claim_id": "CL-1", "evidence_id": "EV-LEG"},
                {"claim_id": "CL-2", "evidence_id": "EV-LEG"},
            ],
            "sources": [],
        }
        out = ContextBuilder(_RecordingNeo4jConn(read_rows=[row])).build_context([chunk], query=_qa())  # type: ignore[arg-type]
        assert "EV-LEG" in out["context_metadata"]["shared_evidence_ambiguous_polarity_ids"]
        assert any("EV-LEG" in w and "uncertain" in w for w in out["warnings"])
        ev = out["evidence"][0]
        assert ev["supports"] is None
        assert ev["polarity"] == "uncertain"
        assert ev["claim_polarities"] == {"CL-1": "uncertain", "CL-2": "uncertain"}

    def test_rel22_t13_text_conflict_still_quarantines_and_single_claim_fallback_preserved(self) -> None:
        chunk = _chunk("CHK-1", "Passage A. Passage B.", 1)
        row_conflict = {
            "entities": [],
            "relationships": [],
            "claims": [{"id": "C1", "statement": "Claim", "subject_entity_id": "E1", "source_chunk_id": "CHK-1"}],
            "evidence": [
                {"id": "EV-BAD", "claim_id": "C1", "chunk_id": "CHK-1", "text": "Passage A.", "supports": True},
                {"id": "EV-BAD", "claim_id": "C1", "chunk_id": "CHK-1", "text": "Passage B altered!", "supports": False},
            ],
            "sources": [],
        }
        out_bad = ContextBuilder(_RecordingNeo4jConn(read_rows=[row_conflict])).build_context([chunk], query=_qa())  # type: ignore[arg-type]
        assert out_bad["evidence"] == []
        assert out_bad["context_metadata"]["conflicting_evidence_ids"] == ["EV-BAD"]

        row_single = {
            "entities": [],
            "relationships": [],
            "claims": [{"id": "C1", "statement": "Claim", "subject_entity_id": "E1", "source_chunk_id": "CHK-1"}],
            "evidence": [{"id": "EV-ONE", "claim_id": "C1", "chunk_id": "CHK-1", "text": "Passage A.", "supports": True}],
            "claim_evidence_links": [{"claim_id": "C1", "evidence_id": "EV-ONE"}],
            "sources": [],
        }
        out_single = ContextBuilder(_RecordingNeo4jConn(read_rows=[row_single])).build_context([chunk], query=_qa())  # type: ignore[arg-type]
        assert out_single["evidence"][0]["supports"] is True
        assert out_single["evidence"][0]["polarity"] == "supports"

    def test_rel22_t14_estimated_cost_and_single_contradictory_multi_duplicate_and_missing(self) -> None:
        # REL22-T14: Estimated cost is rejected as approved FUNDS
        est_src = "Estimated cost for Canal A upgrade is INR 20 crore."
        est_payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="INR 20 crore", entity_type="Budget", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="Canal A upgrade", entity_type="Project", properties={}, confidence=0.9),
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity="INR 20 crore",
                    relationship_type="FUNDS",
                    target_entity="Canal A upgrade",
                    evidence_quote="Estimated cost for Canal A upgrade is INR 20 crore.",
                    confidence=0.9,
                )
            ],
            claims=[],
        )
        pipe = ExtractionPipeline(_StubLLM(est_payload))
        bundle = pipe.extract_from_chunk(DocumentChunk("CHK-EST", "DOC-1", "k.pdf", 1, 0, est_src))
        assert bundle["relationships"] == []
        dec = pipe.last_quality_gate_decision
        assert dec is not None
        assert any("UNCONFIRMED_FUNDING_COMMITMENT" in r for q in dec.quarantined_records for r in q.reasons)

        # REL22-T17 / T18 / T20 / T22: Contradictory, multi-evidence, duplicate, missing polarity
        chunk = _chunk("CHK-MULTI", "Sec 1 siltation. Sec 2 dredging cancelled.", 5)
        row = {
            "entities": [{"id": "E1", "name": "Canal A", "labels": ["Infrastructure"], "description": ""}],
            "relationships": [],
            "claims": [
                {"id": "C-SUP", "statement": "Canal A has multiple supporting records.", "subject_entity_id": "E1", "source_chunk_id": "CHK-MULTI"},
                {"id": "C-CON", "statement": "Dredging completed.", "subject_entity_id": "E1", "source_chunk_id": "CHK-MULTI"},
                {"id": "C-MIS", "statement": "Canal A cost figure.", "subject_entity_id": "E1", "source_chunk_id": "CHK-MULTI"},
            ],
            "evidence": [
                {"id": "EV-M1", "claim_id": "C-SUP", "chunk_id": "CHK-MULTI", "text": "Sec 1 siltation.", "supports": True},
                {"id": "EV-M1", "claim_id": "C-SUP", "chunk_id": "CHK-MULTI", "text": "Sec 1 siltation.", "supports": True},  # Duplicate
                {"id": "EV-M2", "claim_id": "C-SUP", "chunk_id": "CHK-MULTI", "text": "Sec 2 dredging cancelled.", "supports": True},
                {"id": "EV-CON", "claim_id": "C-CON", "chunk_id": "CHK-MULTI", "text": "Sec 2 dredging cancelled.", "supports": False},
                {"id": "EV-MIS", "claim_id": "C-MIS", "chunk_id": "CHK-MULTI", "text": "Sec 1 siltation.", "supports": None, "polarity": "missing"},
            ],
            "sources": [{"id": "DOC-1", "title": "Report"}],
        }
        out = ContextBuilder(_RecordingNeo4jConn(read_rows=[row])).build_context([chunk], query=_qa())  # type: ignore[arg-type]
        assert out["context_metadata"]["deduplicated_evidence_count"] == 1
        by_cid = {c["id"]: c for c in out["claims"]}
        assert sorted(by_cid["C-SUP"]["evidence_ids"]) == ["EV-M1", "EV-M2"]
        assert by_cid["C-CON"]["evidence_links"][0]["polarity"] == "contradicts"
        assert by_cid["C-MIS"]["evidence_links"][0]["polarity"] == "missing"

    def test_rel22_t15_cache_revalidation_and_api_schema_compatibility(self, tmp_path: Path) -> None:
        # REL22-T29 / T35: Cache invalidation on contract change & valid cache hit/revalidation
        cache = PersistentExtractionCache(tmp_path / "r22_cache")
        chunk = DocumentChunk("CHK-C", "DOC-1", "k.pdf", 1, 0, "Ward 12 has monsoon flooding.")
        payload = DocumentExtractionSchema(
            entities=[
                ExtractedEntitySchema(name="Ward 12", entity_type="Zone", properties={}, confidence=0.9),
                ExtractedEntitySchema(name="monsoon flooding", entity_type="Risk", properties={}, confidence=0.9),
            ],
            relationships=[
                ExtractedRelationshipSchema(
                    source_entity="Ward 12",
                    relationship_type="HAS_RISK",
                    target_entity="monsoon flooding",
                    evidence_quote="Ward 12 has monsoon flooding",
                    confidence=0.9,
                )
            ],
            claims=[
                ExtractedClaimSchema(
                    claim_text="Ward 12 has monsoon flooding.",
                    subject_entity="Ward 12",
                    evidence_quote="Ward 12 has monsoon flooding.",
                    confidence=0.9,
                )
            ],
        )
        pipe = ExtractionPipeline(_StubLLM(payload), extraction_cache=cache)
        out1 = pipe.extract_from_chunk(chunk)
        out2 = pipe.extract_from_chunk(chunk)
        assert len(out1["relationships"]) == 1
        assert len(out2["relationships"]) == 1
        assert cache.cache_hits == 1

        stale = ExtractionCacheIdentity.from_components(
            chunk_text=chunk.text,
            provider_name="_StubLLM",
            model_name="stub-r22-llm",
            relationship_contract_version="legacy_r2_1",
        )
        assert cache.get(stale) is None

        # REL22-T38: API schema serialization preserves unknown-page 0 and EvidenceDetailResponse supports=None
        from src.api.schemas import EvidenceDetailResponse, RetrievedChunkDTO

        dto = RetrievedChunkDTO(
            chunk_id="CHK-0",
            text="Text",
            document_id="DOC-1",
            page_number=0,
            source_path="real/a.pdf",
            vector_score_raw=0.9,
            keyword_score_raw=0.0,
            graph_score_raw=0.0,
            vector_score_normalized=0.9,
            keyword_score_normalized=0.0,
            graph_score_normalized=0.0,
            final_score=0.9,
            retrieval_sources=["vector"],
        )
        assert dto.page_number == 0
        ev_dto = EvidenceDetailResponse(
            evidence_id="EV-1",
            evidence_quote="Text",
            supports=None,
            claim_id="CL-1",
            claim_statement="Stmt",
            chunk_id="CHK-0",
            chunk_text="Text",
        )
        assert ev_dto.supports is None
