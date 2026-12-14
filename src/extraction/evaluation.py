"""
Deterministic Evaluation Metrics & Resilient Harness for Project Oracle (Stage 5.1).

Separates:
- Raw model-generated candidates vs. post-quality-gate accepted records.
- Relevant (non-empty reference) examples vs. abstention (empty reference) examples.
- False abstentions vs. correct abstentions.
- Claim extraction & provenance/evidence coverage.
- Deterministic structural checks vs. human-reviewed semantic judgments.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any

from src.extraction.llm import LLMFailureCategory, LLMProviderError
from src.extraction.ontology import (
    EvidenceMatchType,
    QualityGateDecision,
    check_entity_ontology_compatibility,
    check_relationship_evidence_alignment,
    check_relationship_ontology_compatibility,
    match_evidence_quote,
)
from src.extraction.pipeline import ExtractionPipeline
from src.extraction.schemas import (
    DocumentExtractionSchema,
    ExtractedClaimSchema,
    ExtractedEntitySchema,
    ExtractedRelationshipSchema,
)
from src.models.document import DocumentChunk


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def _prf1(tp: int, pred_count: int, ref_count: int) -> tuple[float, float, float]:
    if pred_count == 0 and ref_count == 0:
        return 1.0, 1.0, 1.0
    precision = tp / pred_count if pred_count > 0 else 0.0
    recall = tp / ref_count if ref_count > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return round(precision, 4), round(recall, 4), round(f1, 4)


@dataclass(frozen=True, slots=True)
class ExtractionEvaluationMetrics:
    """Quantitative metrics for one extraction (either raw or post-gate accepted)."""

    example_id: str
    entity_precision: float
    entity_recall: float
    entity_f1: float
    entity_type_accuracy: float | None
    relationship_precision: float
    relationship_recall: float
    relationship_f1: float
    relationship_type_accuracy: float | None
    evidence_matching_rate: float | None
    exact_evidence_matches: int
    normalized_evidence_matches: int
    unsupported_evidence_quotes: int
    ontology_violation_count: int
    ontology_violation_rate: float
    unsupported_fact_rate: float
    predicted_entity_count: int
    reference_entity_count: int
    predicted_relationship_count: int
    reference_relationship_count: int
    predicted_claim_count: int = 0
    reference_claim_count: int = 0
    claim_quote_grounding_rate: float | None = None
    is_reference_empty: bool = False
    false_abstention: bool = False
    correct_abstention: bool = False
    latency_seconds: float | None = None
    token_usage: dict[str, Any] = field(default_factory=dict)
    quality_gate_status: str | None = None
    human_semantic_review_completed: bool = False


def evaluate_extraction_against_reference(
    *,
    example_id: str,
    source_text: str,
    predicted: DocumentExtractionSchema,
    reference_entities: list[dict[str, str]],
    reference_relationships: list[dict[str, str]],
    reference_claims: list[dict[str, str]] | None = None,
    quality_gate_decision: QualityGateDecision | None = None,
    latency_seconds: float | None = None,
    token_usage: dict[str, Any] | None = None,
) -> ExtractionEvaluationMetrics:
    """Evaluate a ``DocumentExtractionSchema`` (raw or accepted) against reference annotations."""
    ref_ent_map = {_norm(e["name"]): e["entity_type"] for e in reference_entities}
    pred_ent_map = {
        _norm(e.name): e.entity_type for e in predicted.entities if e.name.strip()
    }

    matched_ent_names = set(pred_ent_map.keys()) & set(ref_ent_map.keys())
    ent_type_correct = sum(
        1 for n in matched_ent_names if pred_ent_map[n] == ref_ent_map[n]
    )
    ent_p, ent_r, ent_f1 = _prf1(len(matched_ent_names), len(pred_ent_map), len(ref_ent_map))
    ent_type_acc = (
        round(ent_type_correct / len(matched_ent_names), 4) if matched_ent_names else None
    )

    ref_rel_triples = {
        (_norm(r["source_entity"]), r["relationship_type"], _norm(r["target_entity"]))
        for r in reference_relationships
    }
    pred_rel_triples = {
        (_norm(r.source_entity), r.relationship_type, _norm(r.target_entity))
        for r in predicted.relationships
    }
    rel_tp = len(pred_rel_triples & ref_rel_triples)
    rel_p, rel_r, rel_f1 = _prf1(rel_tp, len(pred_rel_triples), len(ref_rel_triples))

    ref_pair_types: dict[tuple[str, str], set[str]] = {}
    for s, rt, t in ref_rel_triples:
        ref_pair_types.setdefault((s, t), set()).add(rt)
    matched_rel_pairs = 0
    correct_rel_types = 0
    for s, rt, t in pred_rel_triples:
        if (s, t) in ref_pair_types:
            matched_rel_pairs += 1
            if rt in ref_pair_types[(s, t)]:
                correct_rel_types += 1
    rel_type_acc = (
        round(correct_rel_types / matched_rel_pairs, 4) if matched_rel_pairs else None
    )

    # Evidence matching (relationships + claims)
    exact_ev = 0
    norm_ev = 0
    unsup_ev = 0
    claim_grounded = 0
    for r in predicted.relationships:
        m = match_evidence_quote(r.evidence_quote, source_text)
        if m.match_type == EvidenceMatchType.EXACT:
            exact_ev += 1
        elif m.match_type == EvidenceMatchType.NORMALIZED_EXACT:
            norm_ev += 1
        else:
            unsup_ev += 1
    for c in predicted.claims:
        m = match_evidence_quote(c.evidence_quote, source_text)
        if m.match_type == EvidenceMatchType.EXACT:
            exact_ev += 1
            claim_grounded += 1
        elif m.match_type == EvidenceMatchType.NORMALIZED_EXACT:
            norm_ev += 1
            claim_grounded += 1
        else:
            unsup_ev += 1

    total_quotes = len(predicted.relationships) + len(predicted.claims)
    ev_rate = round((exact_ev + norm_ev) / total_quotes, 4) if total_quotes else None
    claim_grounding_rate = (
        round(claim_grounded / len(predicted.claims), 4) if predicted.claims else None
    )

    # Deterministic ontology + evidence-alignment violations
    ent_viol_items = sum(
        1 for e in predicted.entities if check_entity_ontology_compatibility(e.name, e.entity_type)
    )
    rel_viol_items = 0
    for r in predicted.relationships:
        v_ont = check_relationship_ontology_compatibility(
            source_name=r.source_entity,
            source_type=pred_ent_map.get(_norm(r.source_entity)),
            relationship_type=r.relationship_type,
            target_name=r.target_entity,
            target_type=pred_ent_map.get(_norm(r.target_entity)),
            evidence_quote=r.evidence_quote,
        )
        v_sem = check_relationship_evidence_alignment(
            source_name=r.source_entity,
            relationship_type=r.relationship_type,
            target_name=r.target_entity,
            evidence_quote=r.evidence_quote,
        )
        if v_ont or v_sem:
            rel_viol_items += 1

    total_ent_rel = len(predicted.entities) + len(predicted.relationships)
    ont_viol_count = ent_viol_items + rel_viol_items
    ont_viol_rate = round(ont_viol_count / total_ent_rel, 4) if total_ent_rel > 0 else 0.0

    total_raw_records = total_ent_rel + len(predicted.claims)
    if quality_gate_decision is not None and total_raw_records > 0:
        unsupported_rate = round(
            len(quality_gate_decision.quarantined_records) / total_raw_records, 4
        )
    elif total_raw_records > 0:
        unsupported_rate = round((ont_viol_count + unsup_ev) / total_raw_records, 4)
    else:
        unsupported_rate = 0.0

    ref_is_empty = len(ref_ent_map) == 0 and len(ref_rel_triples) == 0
    pred_is_empty = len(pred_ent_map) == 0 and len(pred_rel_triples) == 0 and len(predicted.claims) == 0

    return ExtractionEvaluationMetrics(
        example_id=example_id,
        entity_precision=ent_p,
        entity_recall=ent_r,
        entity_f1=ent_f1,
        entity_type_accuracy=ent_type_acc,
        relationship_precision=rel_p,
        relationship_recall=rel_r,
        relationship_f1=rel_f1,
        relationship_type_accuracy=rel_type_acc,
        evidence_matching_rate=ev_rate,
        exact_evidence_matches=exact_ev,
        normalized_evidence_matches=norm_ev,
        unsupported_evidence_quotes=unsup_ev,
        ontology_violation_count=ont_viol_count,
        ontology_violation_rate=ont_viol_rate,
        unsupported_fact_rate=unsupported_rate,
        predicted_entity_count=len(pred_ent_map),
        reference_entity_count=len(ref_ent_map),
        predicted_relationship_count=len(pred_rel_triples),
        reference_relationship_count=len(ref_rel_triples),
        predicted_claim_count=len(predicted.claims),
        reference_claim_count=len(reference_claims or []),
        claim_quote_grounding_rate=claim_grounding_rate,
        is_reference_empty=ref_is_empty,
        false_abstention=(not ref_is_empty and pred_is_empty),
        correct_abstention=(ref_is_empty and pred_is_empty),
        latency_seconds=latency_seconds,
        token_usage=dict(token_usage or {}),
        quality_gate_status=(
            quality_gate_decision.status.value if quality_gate_decision else None
        ),
        human_semantic_review_completed=False,
    )


def _domain_records_to_schema(accepted_domain: dict[str, list[Any]]) -> DocumentExtractionSchema:
    """Project accepted post-gate domain models back into DocumentExtractionSchema for honest scoring."""
    ent_by_id = {e.entity_id: e for e in accepted_domain.get("entities", [])}
    ev_by_claim = {ev.claim_id: ev for ev in accepted_domain.get("evidence", [])}

    entities = [
        ExtractedEntitySchema(
            name=e.name,
            entity_type=e.label,  # type: ignore[arg-type]
            properties={},
            confidence=1.0,
        )
        for e in accepted_domain.get("entities", [])
    ]
    relationships = [
        ExtractedRelationshipSchema(
            source_entity=ent_by_id[r.source_entity_id].name,
            relationship_type=r.relationship_type,  # type: ignore[arg-type]
            target_entity=ent_by_id[r.target_entity_id].name,
            evidence_quote=r.description,
            confidence=1.0,
        )
        for r in accepted_domain.get("relationships", [])
        if r.source_entity_id in ent_by_id and r.target_entity_id in ent_by_id
    ]
    claims = [
        ExtractedClaimSchema(
            claim_text=c.statement,
            subject_entity=ent_by_id[c.subject_entity_id].name,
            evidence_quote=ev_by_claim[c.claim_id].text if c.claim_id in ev_by_claim else "",
            confidence=c.confidence,
        )
        for c in accepted_domain.get("claims", [])
        if c.subject_entity_id in ent_by_id
    ]
    return DocumentExtractionSchema(
        entities=entities,
        relationships=relationships,
        claims=claims,
    )


@dataclass(frozen=True, slots=True)
class EvaluationRunRecord:
    """Explicit outcome for a single evaluation example (separating raw vs accepted metrics)."""

    example_id: str
    status: str  # "SUCCEEDED" | "FAILED"
    is_reference_empty: bool = False
    quality_gate_status: str | None = None
    completeness_status: str | None = None
    safe_for_persistence: bool = False
    false_abstention: bool = False
    correct_abstention: bool = False
    accepted_domain_counts: dict[str, int] = field(default_factory=dict)
    quarantined_count: int = 0
    quarantined_records: list[dict[str, Any]] = field(default_factory=list)
    chunk_violations: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metrics: dict[str, Any] | None = None  # Accepted post-gate metrics (backwards-compatible field)
    raw_metrics: dict[str, Any] | None = None
    accepted_metrics: dict[str, Any] | None = None
    provenance_report: dict[str, Any] | None = None
    execution_telemetry: dict[str, Any] = field(default_factory=dict)
    provider_metadata: dict[str, Any] = field(default_factory=dict)
    segmentation_info: dict[str, Any] = field(default_factory=dict)
    raw_extracted: dict[str, Any] | None = None
    failure_category: str | None = None
    error_message: str | None = None
    neo4j_writes: int = 0


def run_resilient_evaluation_batch(
    *,
    pipeline: ExtractionPipeline,
    examples: list[dict[str, Any]],
) -> list[EvaluationRunRecord]:
    """
    Run strict ``extract_from_chunk(..., raise_on_error=True)`` across evaluation
    examples, recording separate raw and accepted metrics, abstention counts,
    provenance coverage, and execution telemetry without hiding failures.
    """
    records: list[EvaluationRunRecord] = []
    provider = pipeline._llm

    for ex in examples:
        ex_id = ex["example_id"]
        ref_entities = ex.get("expected_entities", [])
        ref_relationships = ex.get("expected_relationships", [])
        ref_claims = ex.get("expected_claims", [])
        ref_is_empty = len(ref_entities) == 0 and len(ref_relationships) == 0

        chunk = DocumentChunk(
            chunk_id=f"EVAL-{ex_id}",
            document_id=f"DOC-{ex_id}",
            source_path=ex.get("source_name", ex_id),
            page_number=4 if "pdf" in ex_id else 1,
            chunk_index=0,
            text=ex["source_text"],
        )
        try:
            accepted_domain = pipeline.extract_from_chunk(chunk, raise_on_error=True)
            raw_ext = pipeline.last_raw_extraction
            gate_dec = pipeline.last_quality_gate_decision
            prov_rep = pipeline.last_provenance_report
            exec_tel = dict(pipeline.last_execution_telemetry or {})
            prov_meta = dict(getattr(provider, "last_extraction_metadata", None) or {})
            assert raw_ext is not None and gate_dec is not None

            total_lat = exec_tel.get("total_latency_seconds") or prov_meta.get("latency_seconds")
            total_usage = {
                "prompt_tokens": exec_tel.get("total_prompt_tokens"),
                "completion_tokens": exec_tel.get("total_completion_tokens"),
                "total_tokens": exec_tel.get("total_tokens"),
            } if exec_tel.get("total_tokens") else (prov_meta.get("usage") or {})

            raw_metrics = evaluate_extraction_against_reference(
                example_id=ex_id,
                source_text=ex["source_text"],
                predicted=raw_ext,
                reference_entities=ref_entities,
                reference_relationships=ref_relationships,
                reference_claims=ref_claims,
                quality_gate_decision=gate_dec,
                latency_seconds=total_lat,
                token_usage=total_usage,
            )
            accepted_schema = _domain_records_to_schema(accepted_domain)
            accepted_metrics = evaluate_extraction_against_reference(
                example_id=ex_id,
                source_text=ex["source_text"],
                predicted=accepted_schema,
                reference_entities=ref_entities,
                reference_relationships=ref_relationships,
                reference_claims=ref_claims,
                quality_gate_decision=None,
                latency_seconds=total_lat,
                token_usage=total_usage,
            )

            records.append(
                EvaluationRunRecord(
                    example_id=ex_id,
                    status="SUCCEEDED",
                    is_reference_empty=ref_is_empty,
                    quality_gate_status=gate_dec.status.value,
                    completeness_status=gate_dec.completeness_status.value,
                    safe_for_persistence=gate_dec.safe_for_persistence,
                    false_abstention=accepted_metrics.false_abstention,
                    correct_abstention=accepted_metrics.correct_abstention,
                    accepted_domain_counts={k: len(v) for k, v in accepted_domain.items()},
                    quarantined_count=len(gate_dec.quarantined_records),
                    quarantined_records=[asdict(q) for q in gate_dec.quarantined_records],
                    chunk_violations=list(gate_dec.chunk_violations),
                    warnings=list(gate_dec.warnings),
                    metrics=asdict(accepted_metrics),
                    raw_metrics=asdict(raw_metrics),
                    accepted_metrics=asdict(accepted_metrics),
                    provenance_report=asdict(prov_rep) if prov_rep else None,
                    execution_telemetry=exec_tel,
                    provider_metadata=prov_meta,
                    segmentation_info=dict(pipeline.last_segmentation_info),
                    raw_extracted=raw_ext.model_dump(),
                    neo4j_writes=0,
                )
            )
        except LLMProviderError as exc:
            prov_meta = dict(getattr(provider, "last_extraction_metadata", None) or {})
            records.append(
                EvaluationRunRecord(
                    example_id=ex_id,
                    status="FAILED",
                    is_reference_empty=ref_is_empty,
                    quality_gate_status="FAILED_EXTRACTION",
                    completeness_status="FAILED_EXTRACTION",
                    safe_for_persistence=False,
                    false_abstention=False,
                    correct_abstention=False,
                    accepted_domain_counts={
                        "entities": 0,
                        "relationships": 0,
                        "claims": 0,
                        "evidence": 0,
                    },
                    execution_telemetry=dict(pipeline.last_execution_telemetry or {}),
                    provider_metadata=prov_meta,
                    segmentation_info=dict(pipeline.last_segmentation_info),
                    failure_category=exc.category,
                    error_message=str(exc),
                    neo4j_writes=0,
                )
            )
            if exc.category == LLMFailureCategory.TRANSPORT_ERROR.value:
                break

    return records


def summarize_evaluation_batch(records: list[EvaluationRunRecord]) -> dict[str, Any]:
    """
    Compute honest aggregate metrics separating relevant (non-empty reference)
    examples from abstention (empty reference) examples.

    Failed examples are never treated as successful empty extractions.
    """
    relevant = [r for r in records if not r.is_reference_empty]
    abstention = [r for r in records if r.is_reference_empty]

    def _avg(values: list[float]) -> float | None:
        return round(sum(values) / len(values), 4) if values else None

    rel_succeeded = [r for r in relevant if r.status == "SUCCEEDED"]
    abs_succeeded = [r for r in abstention if r.status == "SUCCEEDED"]

    return {
        "total_examples": len(records),
        "succeeded_count": sum(1 for r in records if r.status == "SUCCEEDED"),
        "failed_count": sum(1 for r in records if r.status == "FAILED"),
        "relevant_examples": {
            "count": len(relevant),
            "succeeded": len(rel_succeeded),
            "failed": len(relevant) - len(rel_succeeded),
            "false_abstentions": sum(1 for r in rel_succeeded if r.false_abstention),
            "raw_avg_entity_f1": _avg([r.raw_metrics["entity_f1"] for r in rel_succeeded if r.raw_metrics]),
            "accepted_avg_entity_f1": _avg([r.accepted_metrics["entity_f1"] for r in rel_succeeded if r.accepted_metrics]),
            "raw_avg_relationship_f1": _avg([r.raw_metrics["relationship_f1"] for r in rel_succeeded if r.raw_metrics]),
            "accepted_avg_relationship_f1": _avg([r.accepted_metrics["relationship_f1"] for r in rel_succeeded if r.accepted_metrics]),
            "total_accepted_entities": sum(r.accepted_domain_counts.get("entities", 0) for r in rel_succeeded),
            "total_accepted_relationships": sum(r.accepted_domain_counts.get("relationships", 0) for r in rel_succeeded),
            "total_accepted_claims": sum(r.accepted_domain_counts.get("claims", 0) for r in rel_succeeded),
            "total_accepted_evidence": sum(r.accepted_domain_counts.get("evidence", 0) for r in rel_succeeded),
            "total_quarantined_records": sum(r.quarantined_count for r in rel_succeeded),
        },
        "abstention_examples": {
            "count": len(abstention),
            "succeeded": len(abs_succeeded),
            "correct_abstentions": sum(1 for r in abs_succeeded if r.correct_abstention),
            "spurious_extractions": sum(1 for r in abs_succeeded if not r.correct_abstention),
        },
        "total_llm_calls": sum(int(r.execution_telemetry.get("total_llm_calls") or 0) for r in records),
        "total_latency_seconds": round(
            sum(float(r.execution_telemetry.get("total_latency_seconds") or 0.0) for r in records), 3
        ),
        "total_tokens": sum(int(r.execution_telemetry.get("total_tokens") or 0) for r in records),
        "neo4j_writes": 0,
    }
