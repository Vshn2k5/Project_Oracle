"""
Extraction pipeline for Project Oracle (Stage 5.1).

Coordinates domain-aware structured extraction, deterministic ontology-aware
validation, semantic quote-endpoint alignment, conservative evidence matching,
completeness-aware quality gating, bounded single-shot conditional recovery,
and full provenance reporting before extracted models can reach Neo4j.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
import inspect
import logging
import re
from typing import Any, Callable

from src.extraction.cache import (
    EXTRACTION_PROMPT_VERSION,
    ExtractionCacheIdentity,
    PersistentExtractionCache,
)
from src.extraction.llm import LLMFailureCategory, LLMProvider, LLMProviderError
from src.knowledge_graph.canonical import (
    CanonicalEntityResolver,
    compute_canonical_claim_identity,
)
from src.extraction.ontology import (
    CompletenessStatus,
    EvidenceMatchType,
    ProvenanceReport,
    QualityGateDecision,
    QualityGateStatus,
    QuarantinedRecord,
    SourceRelevanceAssessment,
    assess_source_relevance,
    assess_watercourse_classification,
    check_entity_ontology_compatibility,
    check_relationship_evidence_alignment,
    check_relationship_ontology_compatibility,
    classify_hazard_vs_event,
    match_evidence_quote,
)
from src.extraction.prompts import (
    build_flood_extraction_messages,
    build_targeted_recovery_messages,
)
from src.extraction.schemas import DocumentExtractionSchema
from src.models.document import DocumentChunk
from src.models.knowledge_graph import (
    Claim,
    Entity,
    Evidence,
    ExtractedRelationship,
)

logger = logging.getLogger(__name__)


def segment_text_by_sentences(
    text: str,
    *,
    max_segment_chars: int = 700,
    overlap_sentences: int = 1,
) -> list[tuple[int, int, str]]:
    """
    Split dense source text along sentence boundaries with sentence overlap,
    preserving exact ``(start_offset, end_offset, segment_text)`` spans in the
    original source chunk.

    Limitation: relationships whose endpoints appear only in non-overlapping
    segments may not be extracted; single-pass extraction is always attempted first.
    """
    if max_segment_chars <= 0:
        raise ValueError("max_segment_chars must be positive.")
    if overlap_sentences < 0:
        raise ValueError("overlap_sentences must be non-negative.")

    sent_spans: list[tuple[int, int, str]] = []
    for match in re.finditer(r"[^.!?\n]+(?:[.!?]+|$)|\S[^\n]*", text):
        s_start, s_end = match.span()
        seg = text[s_start:s_end].strip()
        if seg:
            lead = text[s_start:s_end].find(seg)
            sent_spans.append((s_start + lead, s_start + lead + len(seg), seg))

    if len(sent_spans) <= 1 or len(text) <= max_segment_chars:
        return [(0, len(text), text)]

    segments: list[tuple[int, int, str]] = []
    idx = 0
    total = len(sent_spans)
    while idx < total:
        seg_start = sent_spans[idx][0]
        end_idx = idx
        while end_idx + 1 < total:
            cand_end = sent_spans[end_idx + 1][1]
            if (cand_end - seg_start) <= max_segment_chars:
                end_idx += 1
            else:
                break
        seg_end = sent_spans[end_idx][1]
        segments.append((seg_start, seg_end, text[seg_start:seg_end]))
        if end_idx + 1 >= total:
            break
        next_idx = max(idx + 1, end_idx + 1 - overlap_sentences)
        idx = next_idx

    return segments


@dataclass(frozen=True, slots=True)
class ExtractionValidationReport:
    """
    Diagnostic report separating schema validity, ontology compatibility,
    evidence matching, completeness, and semantic entailment.

    Note: Schema validity, domain/range compatibility, and verbatim quotation
    matching do NOT prove logical semantic entailment; human or neuro-symbolic
    verification is still required.
    """

    schema_valid: bool
    entity_count: int
    relationship_count: int
    claim_count: int
    dangling_relationships: tuple[str, ...] = field(default_factory=tuple)
    dangling_claims: tuple[str, ...] = field(default_factory=tuple)
    entity_ontology_violations: tuple[str, ...] = field(default_factory=tuple)
    relationship_ontology_violations: tuple[str, ...] = field(default_factory=tuple)
    relationship_semantic_warnings: tuple[str, ...] = field(default_factory=tuple)
    duplicate_relationships: tuple[str, ...] = field(default_factory=tuple)
    exact_evidence_matches: int = 0
    normalized_evidence_matches: int = 0
    ungrounded_relationship_quotes: tuple[str, ...] = field(default_factory=tuple)
    ungrounded_claim_quotes: tuple[str, ...] = field(default_factory=tuple)
    ungrounded_numbers: tuple[str, ...] = field(default_factory=tuple)
    semantically_reviewed: bool = False
    semantic_entailment_verified: bool = False
    confidence_calibration_status: str = "UNCALIBRATED_MODEL_REPORTED"
    semantic_note: str = (
        "Schema validity, ontology compatibility, and verbatim quotation matching "
        "do not prove logical semantic entailment; review or neuro-symbolic "
        "verification is required."
    )

    @property
    def ontology_compatible(self) -> bool:
        return (
            self.schema_valid
            and not self.entity_ontology_violations
            and not self.relationship_ontology_violations
            and not self.dangling_relationships
            and not self.dangling_claims
        )

    @property
    def evidence_matched(self) -> bool:
        return (
            not self.ungrounded_relationship_quotes
            and not self.ungrounded_claim_quotes
        )

    @property
    def structurally_grounded(self) -> bool:
        """True when schema-valid, ontology-compatible, evidence-matched, and numerically grounded."""
        return (
            self.ontology_compatible
            and self.evidence_matched
            and not self.relationship_semantic_warnings
            and not self.ungrounded_numbers
        )


class ExtractionPipeline:
    """
    Coordinates knowledge extraction from document chunks with deterministic
    ontology validation, quote-endpoint semantic alignment, traceable evidence
    verification, completeness-aware quality gating, and bounded conditional recovery.
    """

    QUALITY_GATE_POLICY = "completeness_aware_record_quarantine_with_chunk_threshold"

    def __init__(
        self,
        llm_provider: LLMProvider,
        *,
        messages_builder: Callable[..., list[dict[str, str]]] | None = None,
        enforce_quality_gate: bool = True,
        reject_on_review_required: bool = False,
        enable_segmentation_fallback: bool = True,
        max_segment_chars: int = 700,
        enable_conditional_recovery: bool = True,
        extraction_cache: PersistentExtractionCache | None = None,
        canonical_resolver: CanonicalEntityResolver | None = None,
        use_canonical_claims: bool = False,
        prompt_version: str = EXTRACTION_PROMPT_VERSION,
    ) -> None:
        self._llm = llm_provider
        self._messages_builder = messages_builder or build_flood_extraction_messages
        self.enforce_quality_gate = enforce_quality_gate
        self.reject_on_review_required = reject_on_review_required
        self.enable_segmentation_fallback = enable_segmentation_fallback
        self.max_segment_chars = max_segment_chars
        self.enable_conditional_recovery = enable_conditional_recovery
        self._extraction_cache = extraction_cache
        self._canonical_resolver = canonical_resolver
        self._use_canonical_claims = bool(use_canonical_claims)
        self._prompt_version = prompt_version

        self.last_raw_extraction: DocumentExtractionSchema | None = None
        self.last_validation_report: ExtractionValidationReport | None = None
        self.last_quality_gate_decision: QualityGateDecision | None = None
        self.last_provenance_report: ProvenanceReport | None = None
        self.last_segmentation_info: dict[str, Any] = {"used": False, "segment_count": 1}
        self.last_execution_telemetry: dict[str, Any] = {}

    def _generate_id(self, prefix: str, content: str) -> str:
        """Generate a deterministic ID based on content."""
        hash_digest = hashlib.sha256(content.encode("utf-8")).hexdigest()[:12]
        return f"{prefix}-{hash_digest}"

    def _normalize_entity_name(self, name: str) -> str:
        name = name.lower().strip()
        name = re.sub(r"\s+", " ", name)
        return name

    def _provider_supports_messages_builder(self) -> bool:
        sig = inspect.signature(self._llm.extract_structured_data)
        return "messages_builder" in sig.parameters

    def _invoke_llm_extraction(
        self,
        text: str,
        *,
        messages_builder: Callable[..., list[dict[str, str]]] | None = None,
        max_retries_override: int | None = None,
    ) -> DocumentExtractionSchema:
        """Invoke the LLM provider, passing custom prompt builder and retry bound when supported."""
        sig = inspect.signature(self._llm.extract_structured_data)
        kwargs: dict[str, Any] = {}
        if "messages_builder" in sig.parameters:
            kwargs["messages_builder"] = messages_builder or self._messages_builder
        if "max_retries_override" in sig.parameters and max_retries_override is not None:
            kwargs["max_retries_override"] = max_retries_override
        return self._llm.extract_structured_data(
            text=text,
            schema=DocumentExtractionSchema,
            **kwargs,
        )

    def _merge_segment_extractions(
        self,
        segment_results: list[DocumentExtractionSchema],
    ) -> DocumentExtractionSchema:
        """Merge and deduplicate extractions across overlapping segments or recovery passes."""
        seen_ents: set[tuple[str, str]] = set()
        merged_ents = []
        for res in segment_results:
            for e in res.entities:
                key = (e.entity_type, self._normalize_entity_name(e.name))
                if key not in seen_ents:
                    seen_ents.add(key)
                    merged_ents.append(e)

        seen_rels: set[tuple[str, str, str]] = set()
        merged_rels = []
        for res in segment_results:
            for r in res.relationships:
                key = (
                    self._normalize_entity_name(r.source_entity),
                    r.relationship_type,
                    self._normalize_entity_name(r.target_entity),
                )
                if key not in seen_rels:
                    seen_rels.add(key)
                    merged_rels.append(r)

        seen_claims: set[tuple[str, str]] = set()
        merged_claims = []
        for res in segment_results:
            for c in res.claims:
                key = (
                    self._normalize_entity_name(c.subject_entity),
                    self._normalize_entity_name(c.claim_text),
                )
                if key not in seen_claims:
                    seen_claims.add(key)
                    merged_claims.append(c)

        return DocumentExtractionSchema(
            entities=merged_ents,
            relationships=merged_rels,
            claims=merged_claims,
        )

    def _extract_provider_call_stats(self) -> tuple[int, float, int, int, int]:
        """Read attempts, latency, and token usage from provider metadata when available."""
        meta = getattr(self._llm, "last_extraction_metadata", None) or {}
        attempts = meta.get("attempt_log") or []
        if attempts:
            calls = len(attempts)
            latency = round(sum(float(a.get("latency_seconds") or 0.0) for a in attempts), 3)
            pt = sum(int(a.get("prompt_tokens") or 0) for a in attempts)
            ct = sum(int(a.get("completion_tokens") or 0) for a in attempts)
            tt = sum(int(a.get("total_tokens") or 0) for a in attempts)
            return calls, latency, pt, ct, tt
        usage = meta.get("usage") or {}
        return (
            int(meta.get("attempts_used") or 1),
            float(meta.get("latency_seconds") or 0.0),
            int(usage.get("prompt_tokens") or 0),
            int(usage.get("completion_tokens") or 0),
            int(usage.get("total_tokens") or 0),
        )

    def _invoke_with_optional_segmentation(self, text: str) -> tuple[DocumentExtractionSchema, int, float, int, int, int]:
        """
        Strategy A: single-pass extraction first.
        Strategy C fallback: sentence-boundary segmentation with 1-sentence overlap
        ONLY if single-pass hits context exhaustion or truncation on multi-sentence text.
        """
        self.last_segmentation_info = {"used": False, "segment_count": 1, "offsets": [(0, len(text))]}
        try:
            res = self._invoke_llm_extraction(text)
            calls, lat, pt, ct, tt = self._extract_provider_call_stats()
            return res, calls, lat, pt, ct, tt
        except LLMProviderError as exc:
            if not self.enable_segmentation_fallback or exc.category not in (
                LLMFailureCategory.CONTEXT_WINDOW_INSUFFICIENT.value,
                LLMFailureCategory.TRUNCATED_OUTPUT.value,
            ):
                raise
            segments = segment_text_by_sentences(
                text,
                max_segment_chars=self.max_segment_chars,
                overlap_sentences=1,
            )
            if len(segments) <= 1:
                raise
            logger.warning(
                "Single-pass extraction hit %s; falling back to %d sentence-boundary segments.",
                exc.category,
                len(segments),
            )
            primary_calls, primary_lat, primary_pt, primary_ct, primary_tt = self._extract_provider_call_stats()
            total_calls, total_lat, total_pt, total_ct, total_tt = (
                primary_calls, primary_lat, primary_pt, primary_ct, primary_tt
            )
            segment_results: list[DocumentExtractionSchema] = []
            for _, _, seg_text in segments:
                segment_results.append(self._invoke_llm_extraction(seg_text))
                c, l, p, cp, t = self._extract_provider_call_stats()
                total_calls += c
                total_lat = round(total_lat + l, 3)
                total_pt += p
                total_ct += cp
                total_tt += t
            self.last_segmentation_info = {
                "used": True,
                "segment_count": len(segments),
                "offsets": [(s, e) for s, e, _ in segments],
                "limitation": "Relationships spanning non-overlapping sentence segments may not be captured.",
            }
            return (
                self._merge_segment_extractions(segment_results),
                total_calls,
                total_lat,
                total_pt,
                total_ct,
                total_tt,
            )

    def validate_extraction_grounding(
        self,
        raw_extraction: DocumentExtractionSchema,
        source_text: str,
    ) -> ExtractionValidationReport:
        """
        Run deterministic schema, ontology, evidence-alignment, and numeric checks
        without conflating structural checks with semantic entailment.
        """
        entity_type_map: dict[str, str] = {}
        entity_violations: list[str] = []

        for ent in raw_extraction.entities:
            v_list = check_entity_ontology_compatibility(ent.name, ent.entity_type)
            if v_list:
                entity_violations.extend(v_list)
            if ent.name.strip():
                norm_name = self._normalize_entity_name(ent.name)
                entity_type_map.setdefault(norm_name, ent.entity_type)

        dangling_rels: list[str] = []
        rel_ontology_violations: list[str] = []
        rel_semantic_warnings: list[str] = []
        duplicate_rels: list[str] = []
        ungrounded_rel_quotes: list[str] = []
        exact_matches = 0
        normalized_matches = 0
        seen_rels: set[tuple[str, str, str]] = set()

        for rel in raw_extraction.relationships:
            src_norm = self._normalize_entity_name(rel.source_entity)
            tgt_norm = self._normalize_entity_name(rel.target_entity)
            src_type = entity_type_map.get(src_norm)
            tgt_type = entity_type_map.get(tgt_norm)
            if src_type is None or tgt_type is None:
                dangling_rels.append(
                    f"{rel.source_entity} -[{rel.relationship_type}]-> {rel.target_entity}"
                )

            rel_key = (src_norm, rel.relationship_type, tgt_norm)
            if rel_key in seen_rels:
                duplicate_rels.append(
                    f"{rel.source_entity} -[{rel.relationship_type}]-> {rel.target_entity}"
                )
            seen_rels.add(rel_key)

            rel_ontology_violations.extend(
                check_relationship_ontology_compatibility(
                    source_name=rel.source_entity,
                    source_type=src_type,
                    relationship_type=rel.relationship_type,
                    target_name=rel.target_entity,
                    target_type=tgt_type,
                    evidence_quote=rel.evidence_quote,
                )
            )
            rel_semantic_warnings.extend(
                check_relationship_evidence_alignment(
                    source_name=rel.source_entity,
                    relationship_type=rel.relationship_type,
                    target_name=rel.target_entity,
                    evidence_quote=rel.evidence_quote,
                )
            )

            ev_match = match_evidence_quote(rel.evidence_quote, source_text)
            if ev_match.match_type == EvidenceMatchType.EXACT:
                exact_matches += 1
            elif ev_match.match_type == EvidenceMatchType.NORMALIZED_EXACT:
                normalized_matches += 1
            else:
                ungrounded_rel_quotes.append(rel.evidence_quote)

        dangling_claims: list[str] = []
        ungrounded_claim_quotes: list[str] = []
        for clm in raw_extraction.claims:
            subj_norm = self._normalize_entity_name(clm.subject_entity)
            if subj_norm not in entity_type_map:
                dangling_claims.append(f"{clm.subject_entity}: {clm.claim_text}")
            ev_match = match_evidence_quote(clm.evidence_quote, source_text)
            if ev_match.match_type == EvidenceMatchType.EXACT:
                exact_matches += 1
            elif ev_match.match_type == EvidenceMatchType.NORMALIZED_EXACT:
                normalized_matches += 1
            else:
                ungrounded_claim_quotes.append(clm.evidence_quote)

        source_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", source_text))
        extracted_texts = (
            [e.name for e in raw_extraction.entities]
            + [v for e in raw_extraction.entities for v in e.properties.values()]
            + [c.claim_text for c in raw_extraction.claims]
        )
        ungrounded_nums = sorted(
            {
                num
                for txt in extracted_texts
                for num in re.findall(r"\b\d+(?:\.\d+)?\b", txt)
                if num not in source_nums
            }
        )

        return ExtractionValidationReport(
            schema_valid=isinstance(raw_extraction, DocumentExtractionSchema),
            entity_count=len(raw_extraction.entities),
            relationship_count=len(raw_extraction.relationships),
            claim_count=len(raw_extraction.claims),
            dangling_relationships=tuple(dangling_rels),
            dangling_claims=tuple(dangling_claims),
            entity_ontology_violations=tuple(entity_violations),
            relationship_ontology_violations=tuple(rel_ontology_violations),
            relationship_semantic_warnings=tuple(rel_semantic_warnings),
            duplicate_relationships=tuple(duplicate_rels),
            exact_evidence_matches=exact_matches,
            normalized_evidence_matches=normalized_matches,
            ungrounded_relationship_quotes=tuple(ungrounded_rel_quotes),
            ungrounded_claim_quotes=tuple(ungrounded_claim_quotes),
            ungrounded_numbers=tuple(ungrounded_nums),
            semantically_reviewed=False,
            semantic_entailment_verified=False,
            confidence_calibration_status="UNCALIBRATED_MODEL_REPORTED",
        )

    def _run_conditional_recovery(
        self,
        *,
        chunk_text: str,
        primary_extraction: DocumentExtractionSchema,
        relevance: SourceRelevanceAssessment,
    ) -> tuple[DocumentExtractionSchema, dict[str, Any]]:
        """
        Execute AT MOST ONE bounded, targeted recovery pass when primary extraction
        is suspiciously empty or omits factual claims on relevant source text.

        Never runs nested retries (``max_retries_override=0``) and never runs on
        irrelevant passages or non-configurable provider stubs.
        """
        telemetry: dict[str, Any] = {
            "recovery_attempted": False,
            "recovery_reason": None,
            "recovery_succeeded": False,
            "recovery_calls": 0,
            "recovery_latency_seconds": 0.0,
            "recovery_prompt_tokens": 0,
            "recovery_completion_tokens": 0,
            "recovery_total_tokens": 0,
        }

        if not self.enable_conditional_recovery or not self._provider_supports_messages_builder():
            return primary_extraction, telemetry

        recovery_kind: str | None = None
        valid_entity_names: list[str] = []

        if (
            not primary_extraction.entities
            and not primary_extraction.relationships
            and not primary_extraction.claims
            and relevance.is_likely_domain_relevant
        ):
            recovery_kind = "entities_and_claims"
        elif (
            primary_extraction.entities
            and not primary_extraction.claims
            and relevance.has_factual_claim_signals
        ):
            valid_entity_names = [
                e.name.strip()
                for e in primary_extraction.entities
                if e.name.strip() and not check_entity_ontology_compatibility(e.name, e.entity_type)
            ]
            if valid_entity_names:
                recovery_kind = "claims_only"

        if recovery_kind is None:
            return primary_extraction, telemetry

        telemetry["recovery_attempted"] = True
        telemetry["recovery_reason"] = recovery_kind

        def _recovery_builder(
            txt: str,
            *,
            compact_mode: bool = False,
            retry_feedback: str | None = None,
        ) -> list[dict[str, str]]:
            return build_targeted_recovery_messages(
                txt,
                recovery_kind=recovery_kind,
                existing_entity_names=valid_entity_names,
                compact_mode=compact_mode,
                retry_feedback=retry_feedback,
            )

        try:
            recovered = self._invoke_llm_extraction(
                chunk_text,
                messages_builder=_recovery_builder,
                max_retries_override=0,  # Strictly single bounded recovery call — no nested retry loops
            )
            c, l, pt, ct, tt = self._extract_provider_call_stats()
            telemetry.update(
                {
                    "recovery_calls": c,
                    "recovery_latency_seconds": l,
                    "recovery_prompt_tokens": pt,
                    "recovery_completion_tokens": ct,
                    "recovery_total_tokens": tt,
                }
            )
        except LLMProviderError as exc:
            logger.warning("Conditional recovery (%s) failed: %s", recovery_kind, exc)
            telemetry["recovery_error"] = str(exc)
            return primary_extraction, telemetry

        if recovery_kind == "entities_and_claims":
            if recovered.entities or recovered.claims:
                telemetry["recovery_succeeded"] = True
                return recovered, telemetry
            return primary_extraction, telemetry

        # claims_only: preserve primary entities/relationships and merge recovered claims only
        if recovered.claims:
            merged = self._merge_segment_extractions(
                [
                    primary_extraction,
                    DocumentExtractionSchema(entities=[], relationships=[], claims=recovered.claims),
                ]
            )
            telemetry["recovery_succeeded"] = True
            return merged, telemetry

        return primary_extraction, telemetry

    def _build_cache_identity(self, chunk: DocumentChunk) -> ExtractionCacheIdentity:
        model_name = str(
            getattr(self._llm, "model_name", None)
            or getattr(self._llm, "_model_name", None)
            or type(self._llm).__name__
        )
        model_rev = str(getattr(self._llm, "model_revision", "unspecified") or "unspecified")
        config_dict: dict[str, Any] = {
            "enforce_quality_gate": self.enforce_quality_gate,
            "reject_on_review_required": self.reject_on_review_required,
            "enable_segmentation_fallback": self.enable_segmentation_fallback,
            "max_segment_chars": self.max_segment_chars,
            "enable_conditional_recovery": self.enable_conditional_recovery,
        }
        fp_fn = getattr(self._llm, "cache_fingerprint_dict", None)
        if callable(fp_fn):
            config_dict["provider_fingerprint"] = fp_fn()
        return ExtractionCacheIdentity.from_components(
            chunk_text=chunk.text,
            provider_name=type(self._llm).__name__,
            model_name=model_name,
            model_revision=model_rev,
            prompt_version=self._prompt_version,
            config_dict=config_dict,
            is_fixture_provider=bool(getattr(self._llm, "is_deterministic_fixture_provider", False)),
        )

    def extract_from_chunk(
        self,
        chunk: DocumentChunk,
        *,
        raise_on_error: bool = False,
        jurisdiction: str | None = None,
        effective_date: str | None = None,
        financial_period: str | None = None,
        source_authority: str | None = None,
        conditions: str | None = None,
    ) -> dict[str, list[Any]]:
        """
        Process a single chunk through primary extraction, optional single-shot
        conditional recovery, ontology + semantic-alignment validation, and the
        completeness-aware Knowledge Quality Gate, with optional persistent caching.
        """
        relevance = assess_source_relevance(chunk.text)
        cache_identity: ExtractionCacheIdentity | None = None
        cache_hit = False
        if self._extraction_cache is not None:
            cache_identity = self._build_cache_identity(chunk)
            cached_entry = self._extraction_cache.get(cache_identity)
            if cached_entry is not None:
                cache_hit = True
                raw_extraction = cached_entry.raw_extraction
                p_calls = 0
                rec_telemetry = {
                    "recovery_calls": 0,
                    "recovery_attempted": False,
                    "recovery_reason": None,
                    "recovery_succeeded": False,
                    "recovery_latency_seconds": 0.0,
                    "recovery_prompt_tokens": 0,
                    "recovery_completion_tokens": 0,
                    "recovery_total_tokens": 0,
                }
                p_lat = 0.0
                p_pt = 0
                p_ct = 0
                p_tt = 0

        if not cache_hit:
            try:
                primary_extraction, p_calls, p_lat, p_pt, p_ct, p_tt = (
                    self._invoke_with_optional_segmentation(chunk.text)
                )
            except LLMProviderError as exc:
                logger.warning("Extraction failed for chunk %s: %s", chunk.chunk_id, exc)
                self.last_execution_telemetry = {
                    "total_llm_calls": self._extract_provider_call_stats()[0],
                    "recovery_attempted": False,
                    "cache_hit": False,
                    "status": "FAILED",
                    "failure_category": exc.category,
                }
                if raise_on_error:
                    raise
                return {"entities": [], "relationships": [], "claims": [], "evidence": []}

            # Conditional bounded single-shot recovery (only if suspiciously empty or missing factual claims)
            raw_extraction, rec_telemetry = self._run_conditional_recovery(
                chunk_text=chunk.text,
                primary_extraction=primary_extraction,
                relevance=relevance,
            )

        self.last_execution_telemetry = {
            "primary_llm_calls": p_calls,
            "recovery_calls": rec_telemetry["recovery_calls"],
            "total_llm_calls": p_calls + rec_telemetry["recovery_calls"],
            "recovery_attempted": rec_telemetry["recovery_attempted"],
            "recovery_reason": rec_telemetry["recovery_reason"],
            "recovery_succeeded": rec_telemetry["recovery_succeeded"],
            "total_latency_seconds": round(p_lat + rec_telemetry["recovery_latency_seconds"], 3),
            "total_prompt_tokens": p_pt + rec_telemetry["recovery_prompt_tokens"],
            "total_completion_tokens": p_ct + rec_telemetry["recovery_completion_tokens"],
            "total_tokens": p_tt + rec_telemetry["recovery_total_tokens"],
            "segmentation_used": False if cache_hit else self.last_segmentation_info.get("used", False),
            "cache_hit": cache_hit,
        }

        self.last_raw_extraction = raw_extraction
        report = self.validate_extraction_grounding(raw_extraction, chunk.text)
        self.last_validation_report = report

        source_nums = set(re.findall(r"\b\d+(?:\.\d+)?\b", chunk.text))
        quarantined: list[QuarantinedRecord] = []
        warnings: list[str] = []
        chunk_violations: list[str] = []

        if rec_telemetry["recovery_attempted"]:
            warnings.append(
                f"Conditional recovery ({rec_telemetry['recovery_reason']}) executed "
                f"(succeeded={rec_telemetry['recovery_succeeded']}, calls={rec_telemetry['recovery_calls']})."
            )

        entities: list[Entity] = []
        relationships: list[ExtractedRelationship] = []
        claims: list[Claim] = []
        evidence: list[Evidence] = []
        rel_spans: list[tuple[str, tuple[int, int] | None, str]] = []

        # 1. Process & Gate Entities
        entity_map: dict[str, str] = {}
        entity_type_map: dict[str, str] = {}
        rejected_entity_count = 0
        ambiguous_review_records = 0

        for raw_ent in raw_extraction.entities:
            ent_reasons = (
                check_entity_ontology_compatibility(
                    raw_ent.name,
                    raw_ent.entity_type,
                    source_text=chunk.text,
                )
                if self.enforce_quality_gate
                else ([] if raw_ent.name.strip() else ["EMPTY_ENTITY_NAME"])
            )
            ent_nums = {
                n
                for txt in ([raw_ent.name] + list(raw_ent.properties.values()))
                for n in re.findall(r"\b\d+(?:\.\d+)?\b", txt)
                if n not in source_nums
            }
            if self.enforce_quality_gate and ent_nums:
                ent_reasons.append(
                    f"UNGROUNDED_NUMBERS: Entity references number(s) absent from source: {sorted(ent_nums)}"
                )

            if ent_reasons:
                rejected_entity_count += 1
                quarantined.append(
                    QuarantinedRecord(
                        record_kind="entity",
                        summary=f"{raw_ent.name!r} ({raw_ent.entity_type})",
                        reasons=tuple(ent_reasons),
                        raw_record=raw_ent.model_dump(),
                    )
                )
                continue

            # Ambiguous watercourse or year-qualified hazard/event requires human/domain review
            # before it can enter definitive Neo4j domain persistence.
            if self.enforce_quality_gate and raw_ent.entity_type == "Infrastructure":
                wc = assess_watercourse_classification(raw_ent.name, source_text=chunk.text)
                if wc.classification == "ambiguous_watercourse" and wc.requires_review:
                    msg = f"AMBIGUOUS_WATERCOURSE_CLASSIFICATION: {wc.reason}"
                    warnings.append(msg)
                    ambiguous_review_records += 1
                    quarantined.append(
                        QuarantinedRecord(
                            record_kind="entity",
                            summary=f"{raw_ent.name!r} ({raw_ent.entity_type}) [review_required]",
                            reasons=(msg,),
                            raw_record=raw_ent.model_dump(),
                        )
                    )
                    continue
            elif self.enforce_quality_gate and raw_ent.entity_type == "Risk":
                ev_cls = classify_hazard_vs_event(raw_ent.name, source_text=chunk.text)
                if ev_cls.classification == "uncertain_hazard_or_event" and ev_cls.requires_review:
                    msg = f"UNCERTAIN_HAZARD_OR_EVENT_CLASSIFICATION: {ev_cls.reason}"
                    warnings.append(msg)
                    ambiguous_review_records += 1
                    quarantined.append(
                        QuarantinedRecord(
                            record_kind="entity",
                            summary=f"{raw_ent.name!r} ({raw_ent.entity_type}) [review_required]",
                            reasons=(msg,),
                            raw_record=raw_ent.model_dump(),
                        )
                    )
                    continue

            normalized_name = self._normalize_entity_name(raw_ent.name)
            if self._canonical_resolver is not None or jurisdiction is not None:
                resolver = self._canonical_resolver or CanonicalEntityResolver()
                decision = resolver.resolve(
                    label=raw_ent.entity_type,
                    raw_name=normalized_name,
                    jurisdiction=jurisdiction,
                    admin_identifier=raw_ent.properties.get("admin_id") or raw_ent.properties.get("code"),
                )
                entity_id = decision.entity_id
                canonical_name = decision.canonical_name
                if decision.resolution_status == "review_required":
                    warnings.extend(decision.ambiguity_reasons)
            else:
                entity_id = self._generate_id(
                    prefix="ENT",
                    content=f"{raw_ent.entity_type}:{normalized_name}",
                )
                canonical_name = normalized_name
            if normalized_name not in entity_map:
                entity_map[normalized_name] = entity_id
                entity_type_map[normalized_name] = raw_ent.entity_type
                description = raw_ent.properties.get("description", "")
                if not description:
                    description = ", ".join(
                        f"{k}: {v}" for k, v in raw_ent.properties.items()
                    )
                entities.append(
                    Entity(
                        entity_id=entity_id,
                        label=raw_ent.entity_type,
                        name=canonical_name,
                        entity_type=raw_ent.properties.get("type", "generic"),
                        description=description,
                        source_chunk_id=chunk.chunk_id,
                    )
                )

        # 2. Process & Gate Relationships (Ontology + Quote Match + Endpoint Alignment)
        seen_rel_keys: set[tuple[str, str, str]] = set()
        for raw_rel in raw_extraction.relationships:
            norm_source = self._normalize_entity_name(raw_rel.source_entity)
            norm_target = self._normalize_entity_name(raw_rel.target_entity)
            rel_reasons: list[str] = []

            if norm_source not in entity_map or norm_target not in entity_map:
                rel_reasons.append(
                    f"MISSING_OR_QUARANTINED_ENDPOINT: ({raw_rel.source_entity!r} -> {raw_rel.target_entity!r}) "
                    "does not resolve to accepted entities."
                )

            ev_span: tuple[int, int] | None = None
            ev_match_type = "UNCHECKED"
            if self.enforce_quality_gate:
                rel_reasons.extend(
                    check_relationship_ontology_compatibility(
                        source_name=raw_rel.source_entity,
                        source_type=entity_type_map.get(norm_source),
                        relationship_type=raw_rel.relationship_type,
                        target_name=raw_rel.target_entity,
                        target_type=entity_type_map.get(norm_target),
                        evidence_quote=raw_rel.evidence_quote,
                    )
                )
                rel_reasons.extend(
                    check_relationship_evidence_alignment(
                        source_name=raw_rel.source_entity,
                        relationship_type=raw_rel.relationship_type,
                        target_name=raw_rel.target_entity,
                        evidence_quote=raw_rel.evidence_quote,
                    )
                )
                ev_match = match_evidence_quote(raw_rel.evidence_quote, chunk.text)
                ev_span = ev_match.original_span
                ev_match_type = ev_match.match_type.value
                if not ev_match.matched:
                    rel_reasons.append(
                        f"UNSUPPORTED_EVIDENCE_QUOTE: {ev_match.reason} ({raw_rel.evidence_quote!r})"
                    )
                elif ev_match.match_type == EvidenceMatchType.NORMALIZED_EXACT:
                    warnings.append(
                        f"Relationship ({raw_rel.source_entity} -[{raw_rel.relationship_type}]-> {raw_rel.target_entity}) "
                        f"matched source via whitespace/Unicode normalization at span {ev_match.original_span}."
                    )

            rel_key = (
                entity_map.get(norm_source, norm_source),
                raw_rel.relationship_type,
                entity_map.get(norm_target, norm_target),
            )
            if rel_key in seen_rel_keys:
                rel_reasons.append(
                    f"DUPLICATE_RELATIONSHIP: Duplicate ({raw_rel.source_entity} -[{raw_rel.relationship_type}]-> {raw_rel.target_entity})."
                )

            if rel_reasons:
                quarantined.append(
                    QuarantinedRecord(
                        record_kind="relationship",
                        summary=f"{raw_rel.source_entity} -[{raw_rel.relationship_type}]-> {raw_rel.target_entity}",
                        reasons=tuple(rel_reasons),
                        raw_record=raw_rel.model_dump(),
                    )
                )
                continue

            seen_rel_keys.add(rel_key)
            rel_spans.append(
                (
                    f"{raw_rel.source_entity} -[{raw_rel.relationship_type}]-> {raw_rel.target_entity}",
                    ev_span,
                    ev_match_type,
                )
            )
            relationships.append(
                ExtractedRelationship(
                    source_entity_id=entity_map[norm_source],
                    target_entity_id=entity_map[norm_target],
                    relationship_type=raw_rel.relationship_type,
                    description=raw_rel.evidence_quote,
                    source_chunk_id=chunk.chunk_id,
                )
            )

        # 3. Process & Gate Claims & Evidence
        for raw_claim in raw_extraction.claims:
            norm_subject = self._normalize_entity_name(raw_claim.subject_entity)
            clm_reasons: list[str] = []

            if norm_subject not in entity_map:
                clm_reasons.append(
                    f"MISSING_OR_QUARANTINED_SUBJECT: Claim subject {raw_claim.subject_entity!r} not in accepted entities."
                )
            if not raw_claim.claim_text.strip():
                clm_reasons.append("EMPTY_CLAIM_TEXT: Claim statement is empty.")

            if self.enforce_quality_gate:
                ev_match = match_evidence_quote(raw_claim.evidence_quote, chunk.text)
                if not ev_match.matched:
                    clm_reasons.append(
                        f"UNSUPPORTED_EVIDENCE_QUOTE: {ev_match.reason} ({raw_claim.evidence_quote!r})"
                    )
                elif ev_match.match_type == EvidenceMatchType.NORMALIZED_EXACT:
                    warnings.append(
                        f"Claim on {raw_claim.subject_entity!r} matched source via whitespace/Unicode "
                        f"normalization at span {ev_match.original_span}."
                    )
                clm_nums = sorted(
                    {
                        n
                        for n in re.findall(r"\b\d+(?:\.\d+)?\b", raw_claim.claim_text)
                        if n not in source_nums
                    }
                )
                if clm_nums:
                    clm_reasons.append(
                        f"UNGROUNDED_NUMBERS: Claim contains number(s) absent from source: {clm_nums}"
                    )

            if clm_reasons:
                quarantined.append(
                    QuarantinedRecord(
                        record_kind="claim",
                        summary=f"{raw_claim.subject_entity}: {raw_claim.claim_text[:80]}",
                        reasons=tuple(clm_reasons),
                        raw_record=raw_claim.model_dump(),
                    )
                )
                continue

            if (
                self._use_canonical_claims
                or jurisdiction is not None
                or effective_date is not None
                or financial_period is not None
                or source_authority is not None
                or conditions is not None
            ):
                claim_id = compute_canonical_claim_identity(
                    statement=raw_claim.claim_text,
                    subject_entity_id=entity_map[norm_subject],
                    jurisdiction=jurisdiction,
                    effective_date=effective_date,
                    financial_period=financial_period,
                    source_authority=source_authority,
                    conditions=conditions,
                ).claim_id
            else:
                claim_id = self._generate_id("CLM", raw_claim.claim_text)
            claims.append(
                Claim(
                    claim_id=claim_id,
                    statement=raw_claim.claim_text,
                    subject_entity_id=entity_map[norm_subject],
                    source_chunk_id=chunk.chunk_id,
                    confidence=raw_claim.confidence,
                )
            )
            evidence_id = self._generate_id("EVD", claim_id + chunk.chunk_id)
            evidence.append(
                Evidence(
                    evidence_id=evidence_id,
                    claim_id=claim_id,
                    chunk_id=chunk.chunk_id,
                    text=raw_claim.evidence_quote,
                    supports=True,
                )
            )

        # 4. Completeness-Aware Chunk-Level Quality Gate
        raw_ent_total = len(raw_extraction.entities)
        raw_rel_total = len(raw_extraction.relationships)

        all_confs = (
            [e.confidence for e in raw_extraction.entities]
            + [r.confidence for r in raw_extraction.relationships]
            + [c.confidence for c in raw_extraction.claims]
        )
        if len(all_confs) >= 3 and len(set(all_confs)) == 1:
            warnings.append(
                f"Model emitted uniform confidence={all_confs[0]} across all {len(all_confs)} items; "
                "treat confidence as uncalibrated."
            )

        catastrophic_collapse = False
        if self.enforce_quality_gate:
            if raw_ent_total >= 4 and (rejected_entity_count / raw_ent_total) > 0.5:
                catastrophic_collapse = True
                chunk_violations.append(
                    f"ENTITY_CLASSIFICATION_COLLAPSE: {rejected_entity_count}/{raw_ent_total} entities "
                    "failed ontology validation (>50% threshold); rejecting entire chunk."
                )
            elif (raw_ent_total > 0 or raw_rel_total > 0) and not entities and not claims and ambiguous_review_records == 0:
                catastrophic_collapse = True
                chunk_violations.append(
                    "NO_VALID_RECORDS_SURVIVED: All extracted records failed quality-gate checks."
                )

        if catastrophic_collapse:
            gate_status = QualityGateStatus.REJECTED
            completeness = CompletenessStatus.REVIEW_REQUIRED
            entities, relationships, claims, evidence = [], [], [], []
            rel_spans = []
            safe_for_persistence = False
        elif not entities and not relationships and not claims and not quarantined:
            if self.enforce_quality_gate and relevance.is_likely_domain_relevant:
                gate_status = QualityGateStatus.REVIEW_REQUIRED
                completeness = CompletenessStatus.SUSPICIOUS_EMPTY
                chunk_violations.append(
                    f"SUSPICIOUS_EMPTY_EXTRACTION: Empty extraction from likely domain-relevant passage "
                    f"(signals={list(relevance.matched_signal_categories)}); not safe to accept as complete."
                )
                safe_for_persistence = False
            else:
                gate_status = QualityGateStatus.ACCEPTED
                completeness = CompletenessStatus.LEGITIMATE_ABSTENTION
                safe_for_persistence = True
        elif quarantined:
            gate_status = QualityGateStatus.REVIEW_REQUIRED
            completeness = CompletenessStatus.REVIEW_REQUIRED
            if self.reject_on_review_required:
                entities, relationships, claims, evidence = [], [], [], []
                rel_spans = []
            safe_for_persistence = False
        elif self.enforce_quality_gate and not claims and relevance.has_factual_claim_signals:
            gate_status = QualityGateStatus.REVIEW_REQUIRED
            completeness = CompletenessStatus.INCOMPLETE_EXTRACTION
            warnings.append(
                f"INCOMPLETE_EXTRACTION: Source contains factual claim signals "
                f"({list(relevance.matched_signal_categories)}) but zero claims were extracted."
            )
            if self.reject_on_review_required:
                entities, relationships, claims, evidence = [], [], [], []
                rel_spans = []
            safe_for_persistence = False
        else:
            gate_status = QualityGateStatus.ACCEPTED
            completeness = CompletenessStatus.VALID_NON_EMPTY
            safe_for_persistence = True

        self.last_quality_gate_decision = QualityGateDecision(
            status=gate_status,
            policy=self.QUALITY_GATE_POLICY,
            schema_valid=report.schema_valid,
            ontology_compatible=report.ontology_compatible,
            evidence_matched=report.evidence_matched,
            completeness_status=completeness,
            semantically_reviewed=False,
            semantically_entailed=False,
            confidence_calibration_status="UNCALIBRATED_MODEL_REPORTED",
            accepted_entity_count=len(entities),
            accepted_relationship_count=len(relationships),
            accepted_claim_count=len(claims),
            quarantined_records=tuple(quarantined),
            chunk_violations=tuple(chunk_violations),
            warnings=tuple(warnings),
            relevance_assessment=asdict(relevance),
            safe_for_persistence=safe_for_persistence,
        )

        self.last_provenance_report = ProvenanceReport(
            document_id=chunk.document_id,
            chunk_id=chunk.chunk_id,
            source_path=str(chunk.source_path),
            page_number=chunk.page_number,
            entity_count_with_chunk_id=sum(1 for e in entities if e.source_chunk_id == chunk.chunk_id),
            relationship_count_with_quote_and_chunk_id=sum(
                1 for r in relationships if r.description.strip() and r.source_chunk_id == chunk.chunk_id
            ),
            relationship_evidence_spans=tuple(rel_spans),
            claim_count_with_evidence_node=len(claims),
            evidence_node_count=len(evidence),
            provenance_complete=(
                all(e.source_chunk_id == chunk.chunk_id for e in entities)
                and all(r.description.strip() and r.source_chunk_id == chunk.chunk_id for r in relationships)
                and len(claims) == len(evidence)
            ),
        )

        if self._extraction_cache is not None and cache_identity is not None and not cache_hit:
            self._extraction_cache.put(
                cache_identity,
                raw_extraction=raw_extraction,
                quality_gate_status=gate_status.value,
                completeness_status=completeness.value,
                safe_for_persistence=safe_for_persistence,
                telemetry=self.last_execution_telemetry,
                warnings=tuple(warnings),
            )

        return {
            "entities": entities,
            "relationships": relationships,
            "claims": claims,
            "evidence": evidence,
        }
