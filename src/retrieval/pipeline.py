"""
Hybrid Retrieval Pipeline for Project Oracle (Stage 8).

Coordinates automatic entity resolution, threshold-gated Vector/Keyword/Graph
retrieval, heuristic score fusion, evidence-aware context construction, and
explicit degraded/insufficient-evidence status reporting with zero live LLM calls.
"""

from __future__ import annotations

from collections.abc import Mapping
import logging
import time
from typing import Any

from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel, create_embedder
from src.knowledge_graph.connection import Neo4jConnection
from src.models.retrieval import QueryAnalysis, RetrievedContext

from .applicability import assess_evidence_coverage
from .context_builder import ContextBuilder
from .entity_resolver import EntityResolver
from .fusion import ResultFusionEngine
from .graph_retriever import GraphRetriever
from .keyword_retriever import KeywordRetriever
from .query_analyzer import QueryAnalyzer
from .vector_retriever import VectorRetriever

logger = logging.getLogger(__name__)


class RetrievalPipeline:
    """Orchestrates Hybrid Retrieval and Evidence-Aware GraphRAG Context Construction."""

    def __init__(
        self,
        connection: Neo4jConnection,
        settings: Settings,
        *,
        embedder: EmbeddingModel | None = None,
        entity_resolver: EntityResolver | None = None,
    ) -> None:
        self._connection = connection
        self._settings = settings

        self._entity_resolver = entity_resolver or EntityResolver(
            connection,
            ttl_seconds=settings.entity_cache_ttl_seconds,
        )
        self._analyzer = QueryAnalyzer(entity_resolver=self._entity_resolver)

        self._embedder = embedder or create_embedder(settings)
        self._vector_retriever = VectorRetriever(
            connection,
            self._embedder,
            min_score=settings.vector_score_threshold,
        )
        self._keyword_retriever = KeywordRetriever(
            connection,
            min_score=settings.keyword_score_threshold,
        )
        self._graph_retriever = GraphRetriever(
            connection,
            max_hops=settings.graph_max_hops,
            max_nodes=settings.graph_max_nodes,
        )

        self._fusion = ResultFusionEngine(
            vector_weight=settings.vector_weight,
            keyword_weight=settings.keyword_weight,
            graph_weight=settings.graph_weight,
        )

        self._context_builder = ContextBuilder(
            connection,
            max_entities=settings.context_max_entities,
            max_relationships=settings.context_max_relationships,
            max_claims=settings.context_max_claims,
            max_evidence=settings.context_max_evidence,
            max_total_chars=settings.context_max_chars,
        )

    @property
    def entity_resolver(self) -> EntityResolver:
        return self._entity_resolver

    def invalidate_entity_cache(self) -> None:
        """Invalidate the cached entity catalog (call after ingesting new entities)."""
        self._entity_resolver.invalidate()

    def retrieve(
        self,
        query: str,
        top_k: int = 10,
        *,
        vector_threshold: float | None = None,
        keyword_threshold: float | None = None,
    ) -> RetrievedContext:
        """Execute automatic entity resolution, threshold-filtered hybrid retrieval, and provenance expansion."""
        t_total_start = time.perf_counter()
        latencies_ms: dict[str, float] = {}
        warnings: list[str] = []
        component_statuses: dict[str, str] = {}

        if not query or not query.strip():
            blank_analysis = QueryAnalysis(
                original_query=query,
                normalized_query="",
                query_type="natural_language",
                entities=(),
                keywords=(),
                retrieval_intent="general",
            )
            cov = assess_evidence_coverage(
                blank_analysis,
                chunks=(),
                entities=(),
                claims=(),
                evidence=(),
                sources=(),
                context_metadata={},
                component_statuses={"query_analyzer": "empty_query"},
            )
            latencies_ms["total_ms"] = round((time.perf_counter() - t_total_start) * 1000.0, 2)
            return RetrievedContext(
                query=query,
                chunks=(),
                entities=(),
                relationships=(),
                claims=(),
                evidence=(),
                sources=(),
                retrieval_status=cov.recommended_retrieval_status,
                warnings=("Empty or whitespace-only query rejected cleanly.",),
                limitations=("No retrieval executed for blank query.", *cov.epistemic_limitations),
                scoring_metadata=self._fusion.describe_scoring_contract(
                    invalid_scores_filtered=0,
                    metadata_conflicts_quarantined=0,
                    conflicting_chunk_ids=(),
                ),
                evidence_coverage=cov.to_dict(),
                component_latencies_ms=latencies_ms,
                component_statuses={"query_analyzer": "empty_query"},
            )

        # 1. Analyze & Resolve Graph Entities Automatically
        t0 = time.perf_counter()
        analysis = self._analyzer.analyze(query)
        latencies_ms["entity_resolution_and_analysis_ms"] = round(
            (time.perf_counter() - t0) * 1000.0, 2
        )
        if analysis.ambiguous_entities:
            warnings.append(
                f"Ambiguous entity mention(s) detected ({len(analysis.ambiguous_entities)}); "
                "preserved all matching candidates without silent disambiguation."
            )
        if self._entity_resolver.last_error:
            component_statuses["entity_resolver"] = "degraded"
            warnings.append("Entity catalog refresh degraded; used fallback/cached state.")
        else:
            component_statuses["entity_resolver"] = "ok"

        # 2. Independent Threshold-Filtered Retrievals (sequential over shared warm TLS pool)
        candidate_k = top_k * 2
        self._vector_retriever.last_invalid_score_count = 0
        self._keyword_retriever.last_invalid_score_count = 0
        self._graph_retriever.last_invalid_score_count = 0

        t_vec = time.perf_counter()
        vector_results = self._vector_retriever.retrieve(
            analysis, top_k=candidate_k, min_score=vector_threshold
        )
        latencies_ms["vector_ms"] = round((time.perf_counter() - t_vec) * 1000.0, 2)

        t_kw = time.perf_counter()
        keyword_results = self._keyword_retriever.retrieve(
            analysis, top_k=candidate_k, min_score=keyword_threshold
        )
        latencies_ms["keyword_ms"] = round((time.perf_counter() - t_kw) * 1000.0, 2)

        t_gr = time.perf_counter()
        graph_results = self._graph_retriever.retrieve(analysis, top_k=candidate_k)
        latencies_ms["graph_ms"] = round((time.perf_counter() - t_gr) * 1000.0, 2)

        # Track per-component errors cleanly
        db_errors = 0
        non_db_errors = 0
        for comp_name, err in (
            ("vector", self._vector_retriever.last_error),
            ("keyword", self._keyword_retriever.last_error),
            ("graph", self._graph_retriever.last_error),
        ):
            if err is None:
                component_statuses[comp_name] = "ok"
            elif err.startswith("database_error"):
                db_errors += 1
                component_statuses[comp_name] = "database_unavailable"
            else:
                non_db_errors += 1
                component_statuses[comp_name] = "unavailable"

        # All active DB components failed -> database_unavailable
        expected_db_comps = 3 if analysis.entities else 2
        if db_errors >= expected_db_comps:
            cov = assess_evidence_coverage(
                analysis,
                chunks=(),
                entities=(),
                claims=(),
                evidence=(),
                sources=(),
                context_metadata={},
                component_statuses=component_statuses,
                had_retriever_errors=True,
                all_db_failed=True,
            )
            latencies_ms["total_ms"] = round((time.perf_counter() - t_total_start) * 1000.0, 2)
            return RetrievedContext(
                query=query,
                chunks=(),
                entities=(),
                relationships=(),
                claims=(),
                evidence=(),
                sources=(),
                retrieval_status=cov.recommended_retrieval_status,
                matched_entities=analysis.resolved_entities,
                ambiguous_entities=analysis.ambiguous_entities,
                warnings=("Database queries failed across active retrievers.",),
                limitations=("Neo4j database unavailable during retrieval.", *cov.epistemic_limitations),
                scoring_metadata=self._fusion.describe_scoring_contract(
                    invalid_scores_filtered=0,
                    metadata_conflicts_quarantined=0,
                    conflicting_chunk_ids=(),
                ),
                evidence_coverage=cov.to_dict(),
                component_latencies_ms=latencies_ms,
                component_statuses=component_statuses,
            )

        if non_db_errors > 0 or db_errors > 0:
            warnings.append(
                "One or more retrieval components were unavailable; continuing with surviving signals."
            )

        # 3. Fusion (preserves useful keyword/graph hits even when vector dropped below threshold)
        t_fus = time.perf_counter()
        fused_chunks = self._fusion.fuse(
            vector_results=vector_results,
            keyword_results=keyword_results,
            graph_results=graph_results,
            top_k=top_k,
        )
        latencies_ms["fusion_ms"] = round((time.perf_counter() - t_fus) * 1000.0, 2)
        retriever_invalid_count = (
            int(getattr(self._vector_retriever, "last_invalid_score_count", 0))
            + int(getattr(self._keyword_retriever, "last_invalid_score_count", 0))
            + int(getattr(self._graph_retriever, "last_invalid_score_count", 0))
        )
        invalid_scores_filtered = retriever_invalid_count + int(self._fusion.last_invalid_score_count)
        metadata_conflicts = int(self._fusion.last_metadata_conflict_count)
        conflict_ids = tuple(self._fusion.last_metadata_conflict_chunk_ids)
        if invalid_scores_filtered > 0:
            inv_warn = (
                f"Ignored {invalid_scores_filtered} invalid or out-of-domain retrieval "
                "score(s) during retrieval/fusion."
            )
            if inv_warn not in warnings:
                warnings.append(inv_warn)
        if metadata_conflicts > 0:
            preview_ids = ", ".join(conflict_ids[:5])
            suffix = ", ..." if len(conflict_ids) > 5 else ""
            conf_warn = (
                f"Quarantined {metadata_conflicts} candidate(s) with conflicting "
                f"provenance metadata for identical chunk_id ({preview_ids}{suffix})."
            )
            if conf_warn not in warnings:
                warnings.append(conf_warn)
        scoring_metadata = self._fusion.describe_scoring_contract(
            invalid_scores_filtered=invalid_scores_filtered,
            metadata_conflicts_quarantined=metadata_conflicts,
            conflicting_chunk_ids=conflict_ids,
        )

        eff_vec_threshold = (
            self._settings.vector_score_threshold
            if vector_threshold is None
            else float(vector_threshold)
        )

        if not fused_chunks:
            if self._vector_retriever.last_filtered_out_count > 0:
                warnings.append(
                    f"Filtered {self._vector_retriever.last_filtered_out_count} vector candidate(s) "
                    f"below threshold ({eff_vec_threshold:.2f})."
                )
            empty_ctx_meta: dict[str, Any] = (
                {"quarantined_chunk_ids": list(conflict_ids)} if conflict_ids else {}
            )
            cov = assess_evidence_coverage(
                analysis,
                chunks=(),
                entities=(),
                claims=(),
                evidence=(),
                sources=(),
                context_metadata=empty_ctx_meta,
                component_statuses=component_statuses,
                vector_threshold=eff_vec_threshold,
                had_retriever_errors=(non_db_errors > 0 or db_errors > 0),
                all_db_failed=False,
            )
            for cw in cov.warnings:
                if cw not in warnings:
                    warnings.append(cw)
            latencies_ms["total_ms"] = round((time.perf_counter() - t_total_start) * 1000.0, 2)
            return RetrievedContext(
                query=query,
                chunks=(),
                entities=(),
                relationships=(),
                claims=(),
                evidence=(),
                sources=(),
                retrieval_status=cov.recommended_retrieval_status,
                matched_entities=analysis.resolved_entities,
                ambiguous_entities=analysis.ambiguous_entities,
                warnings=tuple(warnings),
                limitations=(
                    "No source chunks met configured relevance thresholds.",
                    "Retrieved chunks reflect current ingested corpus scope only.",
                    *cov.epistemic_limitations,
                ),
                scoring_metadata=scoring_metadata,
                evidence_coverage=cov.to_dict(),
                component_latencies_ms=latencies_ms,
                component_statuses=component_statuses,
                context_metadata=empty_ctx_meta,
            )

        # 4. Evidence-Aware Context Expansion
        t_ctx = time.perf_counter()
        graph_context = self._context_builder.build_context(fused_chunks, query=analysis)
        latencies_ms["context_builder_ms"] = round((time.perf_counter() - t_ctx) * 1000.0, 2)

        if self._context_builder.last_error:
            component_statuses["context_builder"] = "database_unavailable"
            warnings.append("Graph context expansion failed due to database error.")
        else:
            component_statuses["context_builder"] = "ok"

        for ctx_warn in graph_context.get("warnings") or ():
            if ctx_warn not in warnings:
                warnings.append(str(ctx_warn))

        # 5. Deterministic Contextual Applicability & Post-Context Evidence Coverage (R1.3)
        raw_entities = tuple(graph_context["entities"])
        raw_relationships = tuple(graph_context["relationships"])
        raw_claims = tuple(graph_context["claims"])
        raw_evidence = tuple(graph_context["evidence"])
        ctx_meta = dict(graph_context.get("context_metadata") or {})

        raw_sources = tuple(graph_context["sources"])
        if conflict_ids:
            conflict_set = set(conflict_ids)
            removed_ev_ids = {
                str(ev.get("id"))
                for ev in raw_evidence
                if ev.get("id") and str(ev.get("chunk_id") or "") in conflict_set
            }
            candidate_ev = [
                dict(ev) for ev in raw_evidence if str(ev.get("chunk_id") or "") not in conflict_set
            ]
            clean_ev_ids = {str(ev.get("id")) for ev in candidate_ev if ev.get("id")}
            clean_ev_by_id = {str(ev.get("id")): ev for ev in candidate_ev if ev.get("id")}

            filtered_claims: list[dict[str, Any]] = []
            for cl in raw_claims:
                cl_copy = dict(cl)
                cl_id = str(cl_copy.get("id") or "")
                if "evidence_ids" in cl_copy and isinstance(cl_copy["evidence_ids"], list):
                    surv_eids = [
                        str(eid) for eid in cl_copy["evidence_ids"] if str(eid) in clean_ev_ids
                    ]
                else:
                    surv_eids = [
                        str(ev.get("id"))
                        for ev in candidate_ev
                        if ev.get("id")
                        and (
                            str(ev.get("claim_id") or "") == cl_id
                            or cl_id in [str(x) for x in (ev.get("claim_ids") or ())]
                        )
                    ]
                if not surv_eids:
                    continue
                cl_copy["evidence_ids"] = surv_eids
                cl_copy["evidence_count"] = len(surv_eids)
                surv_set = set(surv_eids)
                if isinstance(cl_copy.get("evidence_links"), list):
                    cl_copy["evidence_links"] = [
                        dict(lnk)
                        for lnk in cl_copy["evidence_links"]
                        if isinstance(lnk, Mapping) and str(lnk.get("evidence_id") or "") in surv_set
                    ]
                if isinstance(cl_copy.get("evidence_polarities"), Mapping):
                    cl_copy["evidence_polarities"] = {
                        str(eid): pol
                        for eid, pol in cl_copy["evidence_polarities"].items()
                        if str(eid) in surv_set
                    }
                if str(cl_copy.get("source_chunk_id") or "") in conflict_set:
                    anchor_ev = clean_ev_by_id.get(surv_eids[0], {})
                    if anchor_ev.get("chunk_id"):
                        cl_copy["source_chunk_id"] = anchor_ev["chunk_id"]
                    if anchor_ev.get("document_id"):
                        cl_copy["document_id"] = anchor_ev["document_id"]
                    if isinstance(anchor_ev.get("page_number"), int) and anchor_ev["page_number"] > 0:
                        cl_copy["page_number"] = anchor_ev["page_number"]
                    else:
                        cl_copy.pop("page_number", None)
                    if anchor_ev.get("source_path"):
                        cl_copy["source_path"] = anchor_ev["source_path"]
                    if anchor_ev.get("source_title"):
                        cl_copy["source_title"] = anchor_ev["source_title"]
                filtered_claims.append(cl_copy)

            retained_claim_ids = {str(cl.get("id")) for cl in filtered_claims if cl.get("id")}
            final_ev: list[dict[str, Any]] = []
            for ev_copy in candidate_ev:
                if "claim_ids" in ev_copy and isinstance(ev_copy["claim_ids"], list):
                    ev_copy["claim_ids"] = [
                        str(cid) for cid in ev_copy["claim_ids"] if str(cid) in retained_claim_ids
                    ]
                elif retained_claim_ids:
                    sc = str(ev_copy.get("claim_id") or "")
                    ev_copy["claim_ids"] = [sc] if sc in retained_claim_ids else []
                if ev_copy.get("claim_id") and str(ev_copy["claim_id"]) not in retained_claim_ids:
                    ev_copy["claim_id"] = ev_copy["claim_ids"][0] if ev_copy.get("claim_ids") else None
                if raw_claims and not ev_copy.get("claim_id") and not ev_copy.get("claim_ids"):
                    continue
                surv_cids_for_ev = set(str(x) for x in (ev_copy.get("claim_ids") or ()) if x)
                if isinstance(ev_copy.get("claim_links"), list):
                    pruned_clinks = [
                        dict(lnk)
                        for lnk in ev_copy["claim_links"]
                        if isinstance(lnk, Mapping) and str(lnk.get("claim_id") or "") in surv_cids_for_ev
                    ]
                    ev_copy["claim_links"] = pruned_clinks
                    stance_pairs = {
                        (lnk.get("supports"), lnk.get("polarity")) for lnk in pruned_clinks
                    }
                    if len(stance_pairs) == 1:
                        only_supp, only_pol = next(iter(stance_pairs))
                        ev_copy["supports"] = only_supp
                        ev_copy["polarity"] = only_pol
                    elif stance_pairs:
                        ev_copy["supports"] = None
                        ev_copy["polarity"] = "uncertain"
                    else:
                        ev_copy["supports"] = None
                        ev_copy["polarity"] = "missing"
                if isinstance(ev_copy.get("claim_polarities"), Mapping):
                    ev_copy["claim_polarities"] = {
                        str(cid): pol
                        for cid, pol in ev_copy["claim_polarities"].items()
                        if str(cid) in surv_cids_for_ev
                    }
                final_ev.append(ev_copy)

            surviving_doc_ids = (
                {str(c.document_id) for c in fused_chunks if c.document_id}
                | {str(ev.get("document_id")) for ev in final_ev if ev.get("document_id")}
                | {str(cl.get("document_id")) for cl in filtered_claims if cl.get("document_id")}
            )
            sources = tuple(s for s in raw_sources if str(s.get("id") or "") in surviving_doc_ids)

            final_ev_ids = {str(ev.get("id")) for ev in final_ev if ev.get("id")}
            ctx_meta["quarantined_chunk_ids"] = list(conflict_ids)
            ctx_meta["quarantined_chunk_evidence_ids"] = sorted(removed_ev_ids)
            ctx_meta["retained_evidence_count"] = len(final_ev)
            if isinstance(ctx_meta.get("shared_evidence_ambiguous_polarity_ids"), list):
                ctx_meta["shared_evidence_ambiguous_polarity_ids"] = [
                    str(eid)
                    for eid in ctx_meta["shared_evidence_ambiguous_polarity_ids"]
                    if str(eid) in final_ev_ids
                ]
            cleaned_omitted = [
                eid for eid in (ctx_meta.get("omitted_evidence_ids") or []) if str(eid) not in removed_ev_ids
            ]
            ctx_meta["omitted_evidence_ids"] = cleaned_omitted
            ctx_meta["omitted_evidence_count"] = len(cleaned_omitted)

            filtered_entities = [
                ent for ent in raw_entities if str(ent.get("source_chunk_id") or "") not in conflict_set
            ]
            filtered_rels = [
                rel for rel in raw_relationships if str(rel.get("source_chunk_id") or "") not in conflict_set
            ]
            entities = tuple(filtered_entities)
            relationships = tuple(filtered_rels)
            claims = tuple(filtered_claims)
            evidence = tuple(final_ev)
        else:
            entities = raw_entities
            relationships = raw_relationships
            claims = raw_claims
            evidence = raw_evidence
            sources = raw_sources

        t_app = time.perf_counter()
        cov = assess_evidence_coverage(
            analysis,
            chunks=fused_chunks,
            entities=entities,
            claims=claims,
            evidence=evidence,
            sources=sources,
            context_metadata=ctx_meta,
            component_statuses=component_statuses,
            vector_threshold=eff_vec_threshold,
            had_retriever_errors=(non_db_errors > 0 or db_errors > 0),
            all_db_failed=False,
        )
        latencies_ms["applicability_ms"] = round((time.perf_counter() - t_app) * 1000.0, 2)
        retrieval_status = cov.recommended_retrieval_status
        for cw in cov.warnings:
            if cw not in warnings:
                warnings.append(cw)

        limitations = (
            "Heuristic fused scores are ranking signals only, not calibrated probabilities.",
            "Current graph knowledge reflects persisted real-document corpus scope (check source jurisdiction/dates).",
            *cov.epistemic_limitations,
        )
        latencies_ms["total_ms"] = round((time.perf_counter() - t_total_start) * 1000.0, 2)

        return RetrievedContext(
            query=query,
            chunks=tuple(fused_chunks),
            entities=entities,
            relationships=relationships,
            claims=claims,
            evidence=evidence,
            sources=sources,
            retrieval_status=retrieval_status,
            matched_entities=analysis.resolved_entities,
            ambiguous_entities=analysis.ambiguous_entities,
            score_calibration="uncalibrated_heuristic_fusion",
            scoring_metadata=scoring_metadata,
            evidence_coverage=cov.to_dict(),
            component_latencies_ms=latencies_ms,
            warnings=tuple(warnings),
            limitations=limitations,
            component_statuses=component_statuses,
            context_metadata=ctx_meta,
        )
