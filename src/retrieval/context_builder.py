"""
Evidence-Aware GraphRAG Context Builder for Project Oracle (Stage 8).

Expands retrieved chunks with bounded, query-prioritized graph context while
verifying claim-to-evidence linkage, computing exact character offsets in chunk
text, and preserving source qualifiers & review metadata.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import logging
from typing import Any

from src.knowledge_graph.connection import Neo4jConnection
from src.models.knowledge_graph import SUPPORTED_BY_POLARITY_VALUES
from src.models.retrieval import QueryAnalysis, RetrievedChunk

from ._thread_state import ThreadLocalField

logger = logging.getLogger(__name__)


def _resolve_quote_span(chunk_text: str, quote: str) -> list[int] | None:
    if not chunk_text or not quote:
        return None
    idx = chunk_text.find(quote)
    if idx != -1:
        return [idx, idx + len(quote)]
    return None


def _stance_anomaly_reason(supports: Any, polarity: Any = None) -> str | None:
    """Detect malformed or internally contradictory stance metadata before fallback coercion."""
    if supports is not None and not isinstance(supports, bool):
        return f"non_boolean_supports({supports!r})"
    if polarity is not None:
        pol_str = str(polarity).strip().lower()
        if pol_str != "":
            if pol_str not in SUPPORTED_BY_POLARITY_VALUES:
                return f"unsupported_polarity({polarity!r})"
            if pol_str == "supports" and supports is False:
                return "contradictory_supports(False)_and_polarity('supports')"
            if pol_str == "contradicts" and supports is True:
                return "contradictory_supports(True)_and_polarity('contradicts')"
            if pol_str in ("uncertain", "missing") and isinstance(supports, bool):
                return f"contradictory_supports({supports!r})_and_polarity({pol_str!r})"
    return None


def _normalize_stance(supports: Any, polarity: Any = None) -> tuple[bool | None, str] | None:
    """
    Conservatively normalize edge/record stance metadata enforcing:
    supports -> True, contradicts -> False, uncertain -> None, missing -> None.

    Malformed or contradictory metadata never falls back to an unsafe legacy Boolean
    and always degrades to ``(None, "uncertain")``. Returns ``None`` only when both inputs are absent.
    """
    anomaly = _stance_anomaly_reason(supports, polarity)
    if anomaly is not None:
        return (None, "uncertain")

    if polarity is not None:
        pol = str(polarity).strip().lower()
        if pol == "supports":
            return (True, "supports")
        if pol == "contradicts":
            return (False, "contradicts")
        if pol in ("uncertain", "missing"):
            return (None, pol)

    if isinstance(supports, bool):
        return (True, "supports") if supports else (False, "contradicts")

    return None


def _evidence_content_signature(ev: Mapping[str, Any]) -> tuple[Any, ...]:
    """Build a canonical content/provenance signature (excluding claim associations & link polarity)."""
    orig_pages = ev.get("original_pdf_pages")
    orig_pages_key = (
        tuple(orig_pages)
        if isinstance(orig_pages, (list, tuple))
        else orig_pages
    )
    return (
        str(ev.get("chunk_id") or ""),
        str(ev.get("text") or ""),
        str(ev.get("document_id") or ""),
        ev.get("page_number"),
        str(ev.get("source_path") or ""),
        str(ev.get("original_document_id") or ""),
        str(ev.get("original_document_hash") or ""),
        orig_pages_key,
        ev.get("original_page_number"),
    )


def _extract_claim_refs(ev: Mapping[str, Any]) -> list[str]:
    refs: list[str] = []
    scalar = str(ev.get("claim_id") or "").strip()
    if scalar:
        refs.append(scalar)
    extra = ev.get("claim_ids")
    if isinstance(extra, Iterable) and not isinstance(extra, (str, bytes, Mapping)):
        for item in extra:
            val = str(item or "").strip()
            if val and val not in refs:
                refs.append(val)
    return refs


class ContextBuilder:
    """Expands the graph neighborhood for retrieved chunks with strict provenance."""

    last_error = ThreadLocalField(None)

    def __init__(
        self,
        connection: Neo4jConnection,
        *,
        max_entities: int = 25,
        max_relationships: int = 25,
        max_claims: int = 15,
        max_evidence: int = 15,
        max_total_chars: int = 12000,
    ) -> None:
        self._connection = connection
        self._max_entities = max_entities
        self._max_relationships = max_relationships
        self._max_claims = max_claims
        self._max_evidence = max_evidence
        self._max_total_chars = max_total_chars
        self.last_error = None

    def _empty_limits(self) -> dict[str, int]:
        return {
            "max_entities": self._max_entities,
            "max_relationships": self._max_relationships,
            "max_claims": self._max_claims,
            "max_evidence": self._max_evidence,
            "max_total_chars": self._max_total_chars,
        }

    def _empty_result(self) -> dict[str, Any]:
        return {
            "entities": [],
            "relationships": [],
            "claims": [],
            "evidence": [],
            "sources": [],
            "warnings": [],
            "context_metadata": {
                "input_evidence_count": 0,
                "distinct_evidence_count": 0,
                "retained_evidence_count": 0,
                "deduplicated_evidence_count": 0,
                "omitted_evidence_count": 0,
                "omitted_evidence_ids": [],
                "conflicting_evidence_ids": [],
                "malformed_evidence_count": 0,
                "claims_omitted_count": 0,
                "evidence_truncated": False,
                "truncation_reasons": [],
                "limits": self._empty_limits(),
            },
        }

    def build_context(
        self,
        chunks: list[RetrievedChunk],
        *,
        query: QueryAnalysis | None = None,
    ) -> dict[str, Any]:
        """
        Expand local graph context for ``chunks`` while prioritizing query-matched
        entities, preserving one-to-many / shared Claim-Evidence associations,
        detecting identity conflicts, and enforcing configurable context-size bounds.
        """
        self.last_error = None
        if not chunks:
            return self._empty_result()

        chunk_ids = [c.chunk_id for c in chunks]
        chunk_by_id = {c.chunk_id: c for c in chunks}
        chunk_rank = {c.chunk_id: idx for idx, c in enumerate(chunks)}
        query_entity_names = {
            e.lower() for e in (query.entities if query is not None else ())
        }
        query_keywords = {
            kw.lower() for kw in (query.keywords if query is not None else ())
        }

        cypher = """
        UNWIND $chunk_ids AS chunk_id
        MATCH (c:Chunk {id: chunk_id})

        OPTIONAL MATCH (c)-[:MENTIONS]->(entity)
        OPTIONAL MATCH (doc:Document)-[:CONTAINS]->(c)
        OPTIONAL MATCH (c)<-[:DERIVED_FROM]-(evidence:Evidence)<-[sb:SUPPORTED_BY]-(claim:Claim)

        WITH collect(DISTINCT entity) AS entities,
             collect(DISTINCT claim) AS claims,
             collect(DISTINCT evidence) AS evidences,
             collect(DISTINCT CASE WHEN claim IS NOT NULL AND evidence IS NOT NULL
                              THEN {
                                  claim_id: claim.id,
                                  evidence_id: evidence.id,
                                  supports: sb.supports,
                                  polarity: sb.polarity
                              } END) AS raw_ce_links,
             collect(DISTINCT doc) AS sources

        OPTIONAL MATCH (e1)-[r]->(e2)
        WHERE e1 IN entities AND e2 IN entities
          AND NOT type(r) IN ['MENTIONS', 'ABOUT', 'SUPPORTED_BY', 'DERIVED_FROM', 'CONTAINS']

        RETURN
            [e IN entities | e{.*, labels: labels(e)}] AS entities,
            [rel IN collect(DISTINCT r) | rel{.*, type: type(rel), source_id: startNode(rel).id, target_id: endNode(rel).id}] AS relationships,
            [cl IN claims | cl{.*}] AS claims,
            [ev IN evidences | ev{.*}] AS evidence,
            [lnk IN raw_ce_links WHERE lnk IS NOT NULL] AS claim_evidence_links,
            [s IN sources | s{.*}] AS sources
        """

        try:
            with self._connection.read_session() as session:
                result = session.execute_read(
                    lambda tx: tx.run(cypher, chunk_ids=chunk_ids).single()
                )
        except Exception as exc:
            self.last_error = f"database_error: {exc}"
            logger.error("Context expansion query failed: %s", exc)
            return self._empty_result()

        if not result:
            return self._empty_result()

        result_map = dict(result)
        raw_entities = list(result_map.get("entities") or [])
        raw_rels = list(result_map.get("relationships") or [])
        raw_claims = [c for c in (result_map.get("claims") or []) if isinstance(c, Mapping)]
        raw_evidence = [e for e in (result_map.get("evidence") or []) if isinstance(e, Mapping)]
        raw_ce_links = [
            lnk for lnk in (result_map.get("claim_evidence_links") or []) if isinstance(lnk, Mapping)
        ]
        raw_sources = [s for s in (result_map.get("sources") or []) if isinstance(s, Mapping)]
        sources_by_id = {str(s.get("id")): s for s in raw_sources if s.get("id")}

        # Prioritize entities matched by the query first, then by highest-ranked source chunk
        def _entity_sort_key(ent: dict[str, Any]) -> tuple[int, int, str]:
            name_low = str(ent.get("name") or ent.get("title") or "").lower()
            is_query_match = 0 if name_low in query_entity_names else 1
            c_rank = chunk_rank.get(str(ent.get("source_chunk_id") or ""), 999)
            return (is_query_match, c_rank, str(ent.get("id") or ""))

        raw_entities.sort(key=_entity_sort_key)
        entities = raw_entities[: self._max_entities]
        kept_entity_ids = {str(e.get("id")) for e in entities if e.get("id")}

        # Keep relationships connecting retained entities
        filtered_rels = [
            rel
            for rel in raw_rels
            if str(rel.get("source_id")) in kept_entity_ids
            and str(rel.get("target_id")) in kept_entity_ids
        ]
        filtered_rels.sort(
            key=lambda r: (
                chunk_rank.get(str(r.get("source_chunk_id") or ""), 999),
                str(r.get("type") or ""),
            )
        )
        relationships = filtered_rels[: self._max_relationships]

        # 1. Index canonical evidence strictly by evidence_id (never overwrite multi-evidence per claim)
        warnings: list[str] = []
        canonical_evidence: dict[str, dict[str, Any]] = {}
        ev_signatures: dict[str, tuple[Any, ...]] = {}
        ev_to_claim_ids: dict[str, list[str]] = {}
        conflicting_evidence_ids: set[str] = set()
        deduplicated_evidence_count = 0
        malformed_evidence_count = 0
        raw_record_stances: dict[tuple[str, str], list[tuple[bool | None, str]]] = {}
        node_fallback_stances: dict[str, list[tuple[bool | None, str]]] = {}
        raw_edge_stances: dict[tuple[str, str], list[tuple[bool | None, str]]] = {}
        stance_anomaly_ev_ids: set[str] = set()

        for ev in raw_evidence:
            ev_id = str(ev.get("id") or "").strip()
            if not ev_id:
                malformed_evidence_count += 1
                logger.warning("Skipping malformed Evidence record without stable 'id'.")
                continue

            if ev_id in conflicting_evidence_ids:
                continue

            sig = _evidence_content_signature(ev)
            claim_refs = _extract_claim_refs(ev)
            rec_anomaly = _stance_anomaly_reason(ev.get("supports"), ev.get("polarity"))
            if rec_anomaly is not None:
                stance_anomaly_ev_ids.add(ev_id)
                warn_msg = (
                    f"Malformed or contradictory stance metadata on Evidence {ev_id!r} ({rec_anomaly}); "
                    "conservatively treated as 'uncertain'."
                )
                logger.warning(warn_msg)
                warnings.append(warn_msg)
            rec_stance = _normalize_stance(ev.get("supports"), ev.get("polarity"))
            if rec_stance is not None:
                node_fallback_stances.setdefault(ev_id, []).append(rec_stance)
                if len(claim_refs) == 1:
                    raw_record_stances.setdefault((claim_refs[0], ev_id), []).append(rec_stance)
                elif len(claim_refs) > 1:
                    # Legacy evidence node shared claim_ids list with one scalar boolean; cannot prove uniform polarity
                    raw_record_stances.setdefault((claim_refs[0], ev_id), []).append((None, "uncertain"))

            if ev_id not in canonical_evidence:
                ev_copy = dict(ev)
                ev_copy["id"] = ev_id
                canonical_evidence[ev_id] = ev_copy
                ev_signatures[ev_id] = sig
                ev_to_claim_ids[ev_id] = list(claim_refs)
            elif ev_signatures[ev_id] == sig:
                deduplicated_evidence_count += 1
                for cid_ref in claim_refs:
                    if cid_ref not in ev_to_claim_ids[ev_id]:
                        ev_to_claim_ids[ev_id].append(cid_ref)
            else:
                conflicting_evidence_ids.add(ev_id)
                canonical_evidence.pop(ev_id, None)
                ev_signatures.pop(ev_id, None)
                ev_to_claim_ids.pop(ev_id, None)
                node_fallback_stances.pop(ev_id, None)
                msg = (
                    f"Evidence identity conflict detected for id {ev_id!r}: "
                    "conflicting quotation or source metadata across records; excluded pending review."
                )
                logger.warning(msg)
                warnings.append(msg)

        if malformed_evidence_count > 0:
            warnings.append(
                f"Ignored {malformed_evidence_count} malformed Evidence record(s) missing an evidence identifier."
            )

        # Incorporate explicit SUPPORTED_BY links from Cypher projection (supports shared M:N evidence & per-claim polarity)
        for lnk in raw_ce_links:
            cid_ref = str(lnk.get("claim_id") or "").strip()
            eid_ref = str(lnk.get("evidence_id") or "").strip()
            if cid_ref and eid_ref and eid_ref in canonical_evidence:
                if cid_ref not in ev_to_claim_ids[eid_ref]:
                    ev_to_claim_ids[eid_ref].append(cid_ref)
                edge_anomaly = _stance_anomaly_reason(lnk.get("supports"), lnk.get("polarity"))
                if edge_anomaly is not None:
                    stance_anomaly_ev_ids.add(eid_ref)
                    warn_msg = (
                        f"Malformed or contradictory SUPPORTED_BY edge stance on ({cid_ref!r} -> {eid_ref!r}) "
                        f"({edge_anomaly}); downgraded to 'uncertain' without legacy fallback."
                    )
                    logger.warning(warn_msg)
                    warnings.append(warn_msg)
                edge_stance = _normalize_stance(lnk.get("supports"), lnk.get("polarity"))
                if edge_stance is not None:
                    raw_edge_stances.setdefault((cid_ref, eid_ref), []).append(edge_stance)

        # Resolve per-(claim_id, evidence_id) stances cleanly without cross-claim leakage
        resolved_link_stances: dict[tuple[str, str], tuple[bool | None, str]] = {}
        shared_ambiguous_polarity_ids: set[str] = set(stance_anomaly_ev_ids & set(canonical_evidence.keys()))
        for ev_id, cid_refs in ev_to_claim_ids.items():
            unique_cids = list(dict.fromkeys(cid_refs))
            multi_claim = len(unique_cids) > 1
            for cid_ref in unique_cids:
                edge_list = raw_edge_stances.get((cid_ref, ev_id), [])
                rec_list = raw_record_stances.get((cid_ref, ev_id), [])
                if edge_list:
                    uniq_edges = set(edge_list)
                    if len(uniq_edges) == 1:
                        resolved_link_stances[(cid_ref, ev_id)] = edge_list[0]
                    else:
                        resolved_link_stances[(cid_ref, ev_id)] = (None, "uncertain")
                        shared_ambiguous_polarity_ids.add(ev_id)
                        warnings.append(
                            f"Conflicting SUPPORTED_BY edge polarities for claim {cid_ref!r} and evidence {ev_id!r}; marked 'uncertain'."
                        )
                elif rec_list and (not multi_claim or all((c, ev_id) in raw_record_stances for c in unique_cids)):
                    uniq_recs = set(rec_list)
                    if len(uniq_recs) == 1:
                        resolved_link_stances[(cid_ref, ev_id)] = rec_list[0]
                    else:
                        resolved_link_stances[(cid_ref, ev_id)] = (None, "uncertain")
                        shared_ambiguous_polarity_ids.add(ev_id)
                        warnings.append(
                            f"Conflicting stance flags for claim {cid_ref!r} and evidence {ev_id!r}; marked 'uncertain'."
                        )
                elif not multi_claim:
                    fallback_list = node_fallback_stances.get(ev_id, [])
                    resolved_link_stances[(cid_ref, ev_id)] = (
                        fallback_list[0] if len(set(fallback_list)) == 1 else (None, "uncertain")
                    )
                else:
                    # Un-disambiguated shared multi-claim node without per-claim SUPPORTED_BY polarity -> conservative uncertain
                    resolved_link_stances[(cid_ref, ev_id)] = (None, "uncertain")
                    shared_ambiguous_polarity_ids.add(ev_id)
            if ev_id in shared_ambiguous_polarity_ids:
                warnings.append(
                    f"Shared multi-claim Evidence {ev_id!r} lacks disambiguated per-claim SUPPORTED_BY polarity; "
                    "preserved node provenance and marked un-disambiguated link stance as 'uncertain'."
                )

        # Enrich clean canonical evidence without fabricating missing metadata or overwriting original_* fields
        for ev_id, ev_dict in canonical_evidence.items():
            src_chunk = chunk_by_id.get(str(ev_dict.get("chunk_id") or ""))
            if src_chunk is not None:
                if not ev_dict.get("document_id") and src_chunk.document_id:
                    ev_dict["document_id"] = src_chunk.document_id
                if ev_dict.get("page_number") is None and src_chunk.page_number is not None and src_chunk.page_number > 0:
                    ev_dict["page_number"] = src_chunk.page_number
                if not ev_dict.get("source_path") and src_chunk.source_path:
                    ev_dict["source_path"] = src_chunk.source_path
                if not ev_dict.get("source_title") and src_chunk.source_title:
                    ev_dict["source_title"] = src_chunk.source_title
                if ev_dict.get("evidence_span") is None:
                    ev_dict["evidence_span"] = _resolve_quote_span(
                        src_chunk.text, str(ev_dict.get("text") or "")
                    )
            doc_id = str(ev_dict.get("document_id") or "")
            if doc_id and not ev_dict.get("source_title") and doc_id in sources_by_id:
                src_meta = sources_by_id[doc_id]
                if src_meta.get("title"):
                    ev_dict["source_title"] = src_meta.get("title")

        # Build deterministic per-claim ordered lists of eligible clean evidence IDs
        claim_to_ev_ids: dict[str, list[str]] = {}
        for ev_id, cid_refs in ev_to_claim_ids.items():
            for cid_ref in cid_refs:
                bucket = claim_to_ev_ids.setdefault(cid_ref, [])
                if ev_id not in bucket:
                    bucket.append(ev_id)

        def _evidence_sort_key(eid: str) -> tuple[int, str, int, str, str]:
            ev_obj = canonical_evidence[eid]
            chk_id = str(ev_obj.get("chunk_id") or "")
            page_val = ev_obj.get("page_number")
            page_sort = int(page_val) if isinstance(page_val, int) and not isinstance(page_val, bool) else 10**9
            return (
                chunk_rank.get(chk_id, 999),
                str(ev_obj.get("document_id") or ""),
                page_sort,
                chk_id,
                eid,
            )

        for cid_ref, eids in claim_to_ev_ids.items():
            eids.sort(key=_evidence_sort_key)

        # Deduplicate raw claims by claim_id while preserving deterministic relevance ordering
        claims_by_id: dict[str, dict[str, Any]] = {}
        for cl in raw_claims:
            cl_id = str(cl.get("id") or "").strip()
            if not cl_id or cl_id in claims_by_id:
                continue
            claims_by_id[cl_id] = dict(cl)

        # Score claims backed by at least one valid canonical Evidence record
        scored_claims: list[tuple[tuple[int, int, int, str], dict[str, Any]]] = []
        for cl_id, enriched_cl in claims_by_id.items():
            eligible_eids = claim_to_ev_ids.get(cl_id)
            if not eligible_eids:
                # Only surface claims backed by a valid Evidence record (no fabricated evidence)
                continue
            subj_id = str(enriched_cl.get("subject_entity_id") or "")
            src_chunk_id = str(enriched_cl.get("source_chunk_id") or "")
            stmt_lower = str(enriched_cl.get("statement") or "").lower()
            subj_match = 0 if (subj_id in kept_entity_ids and any(
                str(e.get("id")) == subj_id and str(e.get("name") or "").lower() in query_entity_names
                for e in entities
            )) else 1
            kw_overlap = -sum(1 for kw in query_keywords if kw in stmt_lower)
            best_ev_rank = min(
                chunk_rank.get(str(canonical_evidence[eid].get("chunk_id") or ""), 999)
                for eid in eligible_eids
            )
            c_rank = min(chunk_rank.get(src_chunk_id, 999), best_ev_rank)
            chunk_obj = chunk_by_id.get(src_chunk_id)
            if chunk_obj is not None:
                if not enriched_cl.get("document_id") and chunk_obj.document_id:
                    enriched_cl["document_id"] = chunk_obj.document_id
                if enriched_cl.get("page_number") is None and chunk_obj.page_number is not None and chunk_obj.page_number > 0:
                    enriched_cl["page_number"] = chunk_obj.page_number
                if not enriched_cl.get("source_path") and chunk_obj.source_path:
                    enriched_cl["source_path"] = chunk_obj.source_path
                if not enriched_cl.get("source_title") and chunk_obj.source_title:
                    enriched_cl["source_title"] = chunk_obj.source_title
            scored_claims.append(((subj_match, kw_overlap, c_rank, cl_id), enriched_cl))

        scored_claims.sort(key=lambda item: item[0])

        # Enforce both item counts and cumulative character budget without discarding multi-evidence
        claims: list[dict[str, Any]] = []
        retained_evidence_by_id: dict[str, dict[str, Any]] = {}
        retained_evidence_order: list[str] = []
        ev_retained_claim_ids: dict[str, list[str]] = {}
        omitted_evidence_ids_set: set[str] = set()
        truncation_reasons: set[str] = set()
        claims_omitted_count = 0
        total_chars = sum(len(c.text) for c in chunks)

        all_eligible_clean_eids = {
            eid for _, cl_dict in scored_claims for eid in claim_to_ev_ids.get(str(cl_dict["id"]), ())
        }

        for _, cl_dict in scored_claims:
            cl_id = str(cl_dict["id"])
            eligible_eids = claim_to_ev_ids.get(cl_id, [])
            if len(claims) >= self._max_claims:
                claims_omitted_count += 1
                truncation_reasons.add("max_claims")
                for eid in eligible_eids:
                    if eid not in retained_evidence_by_id:
                        omitted_evidence_ids_set.add(eid)
                continue

            claim_chars = len(str(cl_dict.get("statement") or ""))
            admitted_eids: list[str] = []
            new_eids_for_claim: list[str] = []
            omitted_for_claim = 0
            pending_chars = claim_chars

            for eid in eligible_eids:
                if eid in retained_evidence_by_id:
                    admitted_eids.append(eid)
                    continue

                if len(retained_evidence_by_id) + len(new_eids_for_claim) >= self._max_evidence:
                    truncation_reasons.add("max_evidence")
                    omitted_evidence_ids_set.add(eid)
                    omitted_for_claim += 1
                    continue

                ev_text_len = len(str(canonical_evidence[eid].get("text") or ""))
                allow_first_override = not claims and not admitted_eids and not new_eids_for_claim
                if total_chars + pending_chars + ev_text_len > self._max_total_chars and not allow_first_override:
                    truncation_reasons.add("max_total_chars")
                    omitted_evidence_ids_set.add(eid)
                    omitted_for_claim += 1
                    continue

                pending_chars += ev_text_len
                new_eids_for_claim.append(eid)
                admitted_eids.append(eid)

            if not admitted_eids:
                claims_omitted_count += 1
                continue

            for eid in new_eids_for_claim:
                retained_evidence_by_id[eid] = dict(canonical_evidence[eid])
                retained_evidence_order.append(eid)

            for eid in admitted_eids:
                cl_refs = ev_retained_claim_ids.setdefault(eid, [])
                if cl_id not in cl_refs:
                    cl_refs.append(cl_id)

            total_chars += pending_chars
            cl_dict["evidence_ids"] = list(admitted_eids)
            cl_dict["evidence_count"] = len(admitted_eids)
            cl_dict["omitted_evidence_count"] = omitted_for_claim
            cl_dict["evidence_links"] = [
                {
                    "evidence_id": eid,
                    "supports": resolved_link_stances.get((cl_id, eid), (None, "missing"))[0],
                    "polarity": resolved_link_stances.get((cl_id, eid), (None, "missing"))[1],
                }
                for eid in admitted_eids
            ]
            cl_dict["evidence_polarities"] = {
                eid: resolved_link_stances.get((cl_id, eid), (None, "missing"))[1]
                for eid in admitted_eids
            }
            claims.append(cl_dict)

        evidence: list[dict[str, Any]] = []
        for eid in retained_evidence_order:
            ev_out = dict(retained_evidence_by_id[eid])
            retained_cids = list(ev_retained_claim_ids.get(eid, ()))
            ev_out["claim_ids"] = retained_cids
            if not ev_out.get("claim_id") and retained_cids:
                ev_out["claim_id"] = retained_cids[0]
            claim_links = [
                {
                    "claim_id": cid,
                    "supports": resolved_link_stances.get((cid, eid), (None, "missing"))[0],
                    "polarity": resolved_link_stances.get((cid, eid), (None, "missing"))[1],
                }
                for cid in retained_cids
            ]
            ev_out["claim_links"] = claim_links
            ev_out["claim_polarities"] = {lnk["claim_id"]: lnk["polarity"] for lnk in claim_links}
            stance_pairs = {(lnk["supports"], lnk["polarity"]) for lnk in claim_links}
            if len(stance_pairs) == 1:
                only_supp, only_pol = next(iter(stance_pairs))
                ev_out["supports"] = only_supp
                ev_out["polarity"] = only_pol
            elif stance_pairs:
                ev_out["supports"] = None
                ev_out["polarity"] = "uncertain"
            else:
                ev_out["supports"] = None
                ev_out["polarity"] = "missing"
            evidence.append(ev_out)

        final_omitted = sorted(
            (all_eligible_clean_eids | omitted_evidence_ids_set) - set(retained_evidence_by_id)
        )
        if final_omitted or claims_omitted_count > 0:
            warnings.append(
                f"Context budget truncated {len(final_omitted)} evidence record(s) and "
                f"{claims_omitted_count} claim(s) under limits ({sorted(truncation_reasons)})."
            )

        context_metadata: dict[str, Any] = {
            "input_evidence_count": len(raw_evidence),
            "distinct_evidence_count": len(canonical_evidence),
            "retained_evidence_count": len(evidence),
            "deduplicated_evidence_count": deduplicated_evidence_count,
            "omitted_evidence_count": len(final_omitted),
            "omitted_evidence_ids": final_omitted,
            "conflicting_evidence_ids": sorted(conflicting_evidence_ids),
            "shared_evidence_ambiguous_polarity_ids": sorted(shared_ambiguous_polarity_ids),
            "malformed_evidence_count": malformed_evidence_count,
            "claims_omitted_count": claims_omitted_count,
            "evidence_truncated": bool(final_omitted or claims_omitted_count > 0),
            "truncation_reasons": sorted(truncation_reasons),
            "limits": self._empty_limits(),
        }

        return {
            "entities": entities,
            "relationships": relationships,
            "claims": claims,
            "evidence": evidence,
            "sources": raw_sources,
            "warnings": warnings,
            "context_metadata": context_metadata,
        }
