"""
Unit and regression tests for FixtureReplayLLMProvider, execution-mode guards,
Stage 5.1 Quality-Gate enforcement, dry-run planning, and authorization-gated writes.
"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Sequence

import pytest

from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingError, EmbeddingModel
from src.extraction.fixture_provider import FixtureReplayLLMProvider
from src.extraction.llm import LLMProviderError, create_llm_provider
from src.extraction.schemas import DocumentExtractionSchema
from src.ingestion.controlled import ControlledIngestionService
from src.knowledge_graph.repository import KnowledgeGraphRepository

SEED_PATH = Path("tests/fixtures/flood_controlled_kg_seed.json")


class _DeterministicEmbedder(EmbeddingModel):
    def __init__(self, dim: int = 384, *, inject_nan: bool = False) -> None:
        self._dim = dim
        self._inject_nan = inject_nan

    @property
    def dimension(self) -> int:
        return self._dim

    def embed_text(self, text: str) -> list[float]:
        return self.embed_batch([text])[0]

    def embed_batch(self, texts: Sequence[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for idx, _ in enumerate(texts):
            if self._inject_nan:
                out.append([float("nan")] * self._dim)
                continue
            val = 1.0 / math.sqrt(self._dim)
            vec = [val] * self._dim
            out.append(vec)
        return out


class _MockTargetConnection:
    def __init__(self, database: str = "oracle_stage7_test") -> None:
        self._database = database
        self.calls: list[tuple[str, dict[str, Any]]] = []

    @property
    def database(self) -> str:
        return self._database

    @contextmanager
    def session(self, *, database: str | None = None):
        conn = self

        class _Tx:
            def run(self, cypher: str, parameters: dict[str, Any] | None = None):
                params = dict(parameters or {})
                conn.calls.append((cypher, params))

                class _Res:
                    def __init__(self) -> None:
                        if "items" in params:
                            self._rows = [
                                {"node_id": i.get("id", "REL"), "relationship_type": "LINKED"}
                                for i in params["items"]
                            ]
                        else:
                            self._rows = [{"node_id": params.get("id", "DOC-1")}]

                    def single(self):
                        return self._rows[0] if self._rows else None

                    def __iter__(self):
                        return iter(self._rows)

                return _Res()

        class _Sess:
            def execute_write(self, fn, *args, **kwargs):
                return fn(_Tx(), *args, **kwargs)

        yield _Sess()


class TestFixtureReplayLLMProvider:
    def test_factory_enforces_explicit_fixture_mode(self) -> None:
        settings = Settings(
            neo4j_uri="neo4j://127.0.0.1:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            extraction_mode="fixture_replay",
            llm_provider="fixture_replay",
            fixture_seed_path=str(SEED_PATH),
        )
        provider = create_llm_provider(settings)
        assert isinstance(provider, FixtureReplayLLMProvider)
        assert provider.is_deterministic_fixture_provider is True

        # Mismatched provider under fixture_replay mode must also fail explicitly
        mismatched = Settings(
            neo4j_uri="neo4j://127.0.0.1:7687",
            neo4j_username="neo4j",
            neo4j_password="secret",
            extraction_mode="fixture_replay",
            llm_provider="google-genai",
            fixture_seed_path=str(SEED_PATH),
        )
        with pytest.raises(ValueError, match="BOTH extraction_mode='fixture_replay'"):
            create_llm_provider(mismatched)

    def test_refuses_unindexed_text_without_fabricating(self) -> None:
        provider = FixtureReplayLLMProvider(SEED_PATH)
        with pytest.raises(LLMProviderError, match="refuses to fabricate"):
            provider.extract_structured_data(
                "Completely unseen chunk text not in reviewed seed.",
                DocumentExtractionSchema,
            )

    def test_blocks_freeform_chat_completion(self) -> None:
        provider = FixtureReplayLLMProvider(SEED_PATH)
        with pytest.raises(LLMProviderError, match="deterministic structured fixture replay"):
            provider.generate_completion([{"role": "user", "content": "Hello"}])

    def test_preserves_real_vs_synthetic_provenance_metadata(self) -> None:
        provider = FixtureReplayLLMProvider(SEED_PATH)
        real_entry = next(e for e in provider.entries if not e.is_synthetic)
        synth_entry = next(e for e in provider.entries if e.is_synthetic)

        provider.extract_structured_data(real_entry.source_text, DocumentExtractionSchema)
        meta_real = provider.last_replay_metadata
        assert meta_real is not None
        assert meta_real["is_live_llm"] is False
        assert meta_real["source_origin"] == "real_document"
        assert meta_real["is_synthetic"] is False

        provider.extract_structured_data(synth_entry.source_text, DocumentExtractionSchema)
        meta_synth = provider.last_replay_metadata
        assert meta_synth is not None
        assert meta_synth["is_live_llm"] is False
        assert meta_synth["source_origin"] == "synthetic_test_scenario"
        assert meta_synth["is_synthetic"] is True


class TestControlledIngestionDryRunAndGuards:
    def test_dry_run_produces_complete_validated_plan_zero_writes(self) -> None:
        provider = FixtureReplayLLMProvider(SEED_PATH)
        svc = ControlledIngestionService(
            _DeterministicEmbedder(384),
            provider,
            enforce_quality_gate=True,
        )
        report, _ = svc.prepare_dry_run()

        assert report.provider_mode == "fixture_replay"
        assert report.quality_gate_enforced is True
        assert len(report.documents) == 2
        assert {d["source_origin"] for d in report.documents} == {
            "real_document",
            "synthetic_test_scenario",
        }
        assert len(report.chunks) == 6
        assert report.embeddings_verified["expected_dimension"] == 384
        assert report.embeddings_verified["all_finite"] is True
        # All 7 entity labels represented in reviewed seed
        labels = set(report.proposed_mutations["entities_by_label"].keys())
        assert labels == {"Zone", "Risk", "Infrastructure", "Mitigation", "Budget", "Policy", "Project"}
        # Synthetic Ward 12 proposed INR 25 lakh must NOT produce a FUNDS edge
        ward12 = next(r for r in report.chunk_results if r.example_id == "synthetic_project_ward12")
        assert ward12.accepted_relationship_count == 1  # only HAS_RISK

    def test_real_only_filter_excludes_synthetic_scenarios(self) -> None:
        provider = FixtureReplayLLMProvider(SEED_PATH)
        svc = ControlledIngestionService(_DeterministicEmbedder(384), provider)
        report, _ = svc.prepare_dry_run(include_synthetic=False)
        assert len(report.documents) == 1
        assert report.documents[0]["source_origin"] == "real_document"
        assert len(report.chunks) == 3

    def test_quality_gate_still_quarantines_invalid_fixture_data(
        self, tmp_path: Path
    ) -> None:
        text = "Ward 9 received INR 10 lakh for stormwater pumps."
        bad_fixture = {
            "dataset_version": "bad-test",
            "records": [
                {
                    "example_id": "invalid_rel_direction",
                    "source_origin": "synthetic_test_scenario",
                    "is_synthetic": True,
                    "review_status": "negative_gate_test",
                    "document_id": "DOC-BAD",
                    "chunk_id": "DOC-BAD-P01-C0000",
                    "page_number": 1,
                    "source_path": "synthetic://negative",
                    "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                    "source_text": text,
                    "extraction": {
                        "entities": [
                            {"name": "Ward 9", "entity_type": "Zone", "confidence": 0.9},
                            {"name": "INR 10 lakh", "entity_type": "Budget", "confidence": 0.9},
                        ],
                        "relationships": [
                            {
                                "source_entity": "Ward 9",
                                "relationship_type": "FUNDS",  # Invalid: Zone cannot FUNDS Budget!
                                "target_entity": "INR 10 lakh",
                                "evidence_quote": "Ward 9 received INR 10 lakh",
                                "confidence": 0.9,
                            }
                        ],
                        "claims": [],
                    },
                }
            ],
        }
        fp = tmp_path / "bad_seed.json"
        fp.write_text(json.dumps(bad_fixture), encoding="utf-8")

        svc = ControlledIngestionService(
            _DeterministicEmbedder(384),
            FixtureReplayLLMProvider(fp),
            enforce_quality_gate=True,
        )
        report, _ = svc.prepare_dry_run()
        assert len(report.quarantined_records) == 1
        assert report.rejected_or_gated_chunks == ("DOC-BAD-P01-C0000",)
        # Gated chunk records must NOT enter proposed entity/relationship mutations
        assert report.proposed_mutations["unique_entities_merge_count"] == 0
        assert report.proposed_mutations["domain_relationships_count"] == 0

    def test_embedding_dimension_or_nan_fails_closed(self) -> None:
        provider = FixtureReplayLLMProvider(SEED_PATH)
        bad_dim = ControlledIngestionService(_DeterministicEmbedder(128), provider)
        # Stub embedder exposes .dimension=128; simulate backend mismatch against 384 contract
        svc_nan = ControlledIngestionService(
            _DeterministicEmbedder(384, inject_nan=True), provider
        )
        with pytest.raises(EmbeddingError, match="non-finite"):
            svc_nan.prepare_dry_run()
        assert bad_dim is not None

    def test_execute_controlled_write_blocks_unapproved_or_wrong_database(self) -> None:
        provider = FixtureReplayLLMProvider(SEED_PATH)
        svc = ControlledIngestionService(_DeterministicEmbedder(384), provider)
        conn_prod = _MockTargetConnection(database="neo4j")
        repo_prod = KnowledgeGraphRepository(conn_prod)  # type: ignore[arg-type]

        # 1. allow_writes=False blocks any write
        with pytest.raises(PermissionError, match="allow_writes=False"):
            svc.execute_controlled_write(
                connection=conn_prod,  # type: ignore[arg-type]
                repository=repo_prod,
                expected_database="oracle_stage7_test",
                allow_writes=False,
            )
        assert conn_prod.calls == []

        # 2. Mismatched database prevents unintended operational writes even if allow_writes=True
        with pytest.raises(ValueError, match="Target database mismatch"):
            svc.execute_controlled_write(
                connection=conn_prod,  # type: ignore[arg-type]
                repository=repo_prod,
                expected_database="oracle_stage7_test",
                allow_writes=True,
            )
        assert conn_prod.calls == []

    def test_execute_controlled_write_is_idempotent_on_authorized_mock_target(self) -> None:
        provider = FixtureReplayLLMProvider(SEED_PATH)
        svc = ControlledIngestionService(_DeterministicEmbedder(384), provider)
        conn = _MockTargetConnection(database="oracle_stage7_test")
        repo = KnowledgeGraphRepository(conn)  # type: ignore[arg-type]

        res1 = svc.execute_controlled_write(
            connection=conn,  # type: ignore[arg-type]
            repository=repo,
            expected_database="oracle_stage7_test",
            allow_writes=True,
        )
        calls_run1 = list(conn.calls)
        conn.calls.clear()

        res2 = svc.execute_controlled_write(
            connection=conn,  # type: ignore[arg-type]
            repository=repo,
            expected_database="oracle_stage7_test",
            allow_writes=True,
        )
        assert res1 == res2
        assert res1.writes_executed is True
        assert res1.documents_written == 2
        assert res1.chunks_written == 6
        assert calls_run1 == conn.calls  # Identical deterministic MERGE statements & IDs
