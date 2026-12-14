"""
Result Fusion Engine for Project Oracle (Rectification R1.2 / ISS-007A).

Uses fixed-domain, bounded, monotonic channel score transformations rather than
relative per-query min-max normalization so singleton and homogeneous results
preserve absolute channel strength without arbitrary ``1.0`` inflation.
"""

from __future__ import annotations

from collections import defaultdict
import logging
import math
from typing import Any

from src.models.retrieval import RetrievedChunk

from ._thread_state import ThreadLocalField

logger = logging.getLogger(__name__)

SCORING_CONTRACT_VERSION = "r1.2_bounded_channel_fusion_v1"
_VECTOR_EPSILON = 1e-6
_WEIGHT_SUM_TOLERANCE = 1e-6
_VALID_CHANNELS = frozenset({"vector", "keyword", "graph"})
_EXACT_PROVENANCE_FIELDS = ("text",)
_CANONICAL_METADATA_FIELDS = (
    "document_id",
    "source_path",
    "source_title",
    "source_origin",
    "review_status",
)
_STRING_PROVENANCE_FIELDS = (*_EXACT_PROVENANCE_FIELDS, *_CANONICAL_METADATA_FIELDS)


class ResultFusionEngine:
    """Validates, transforms, deduplicates, and fuses retrieval channel scores."""

    last_invalid_score_count = ThreadLocalField(0)
    last_metadata_conflict_count = ThreadLocalField(0)
    last_metadata_conflict_chunk_ids = ThreadLocalField(())

    def __init__(self, vector_weight: float, keyword_weight: float, graph_weight: float):
        raw_weights = {
            "vector": vector_weight,
            "keyword": keyword_weight,
            "graph": graph_weight,
        }
        validated: dict[str, float] = {}
        for channel, weight in raw_weights.items():
            if isinstance(weight, bool) or not isinstance(weight, (int, float)):
                raise ValueError(
                    f"Channel weight '{channel}' must be a finite non-negative number, got {weight!r}."
                )
            f_weight = float(weight)
            if not math.isfinite(f_weight) or f_weight < 0.0:
                raise ValueError(
                    f"Channel weight '{channel}' must be a finite non-negative number, got {weight!r}."
                )
            validated[channel] = f_weight

        weight_sum = sum(validated.values())
        if weight_sum <= 0.0:
            raise ValueError("At least one retrieval channel weight must be positive.")
        if not math.isclose(weight_sum, 1.0, rel_tol=0.0, abs_tol=_WEIGHT_SUM_TOLERANCE):
            raise ValueError(
                f"Retrieval channel weights must sum to 1.0 (±{_WEIGHT_SUM_TOLERANCE:g}), "
                f"got {weight_sum:.6f}."
            )

        self.weights = validated
        self.last_invalid_score_count = 0
        self.last_metadata_conflict_count = 0
        self.last_metadata_conflict_chunk_ids = ()

    @staticmethod
    def _sanitize_score(raw_value: Any, channel: str) -> float | None:
        """
        Validate and coerce a channel raw score according to channel domain semantics.

        - ``vector``: bounded Neo4j cosine similarity ``(1 + cos) / 2`` in ``[0.0, 1.0]``.
          Small floating-point jitter within ``1e-6`` of boundaries is clamped to ``[0.0, 1.0]``.
        - ``keyword`` / ``graph``: unbounded non-negative score in ``[0.0, +inf)``.

        Returns ``None`` for non-numeric inputs, booleans, ``NaN``, ``±inf``, or
        out-of-domain values rather than silently inflating them.
        """
        if channel not in _VALID_CHANNELS:
            raise ValueError(f"Unknown retrieval channel '{channel}'.")

        if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
            return None

        val = float(raw_value)
        if not math.isfinite(val):
            return None

        if channel == "vector":
            if val < -_VECTOR_EPSILON or val > 1.0 + _VECTOR_EPSILON:
                return None
            return min(1.0, max(0.0, val))

        if val < 0.0:
            return None
        return val

    @staticmethod
    def _validate_page_number(raw_page: Any) -> tuple[bool, int | None]:
        """
        Validate a candidate ``page_number`` under Project Oracle's 1-based integer contract.

        Returns ``(is_valid, validated_page)``:
        - ``None`` -> ``(True, None)`` (legitimate sparse/missing metadata).
        - ``int`` (not ``bool``) >= 1 -> ``(True, raw_page)``.
        - ``bool``, ``float`` (fractional, ``inf``, ``-inf``, ``nan``), numeric/text ``str``,
          non-positive ``int``, or unsupported container types -> ``(False, None)`` so
          malformed provenance is quarantined without truncation or ``OverflowError``.
        """
        if raw_page is None:
            return True, None
        if isinstance(raw_page, bool) or not isinstance(raw_page, int):
            return False, None
        if raw_page < 1:
            return False, None
        return True, raw_page

    @staticmethod
    def _transform_score(raw_score: float, channel: str) -> float:
        """
        Map a validated raw channel score onto ``[0.0, 1.0]`` monotonically.

        - ``vector``: identity ``raw_score`` (preserves Neo4j ``[0.0, 1.0]`` similarity magnitude).
        - ``keyword`` / ``graph``: rational saturation ``raw / (1.0 + raw)`` in ``[0.0, 1.0)``.
          These transforms bound unbounded Lucene/graph magnitudes for fixed-weight fusion
          without claiming statistical cross-channel probability calibration.
        """
        if channel == "vector":
            return raw_score
        return raw_score / (1.0 + raw_score)

    def describe_scoring_contract(
        self,
        *,
        invalid_scores_filtered: int | None = None,
        metadata_conflicts_quarantined: int | None = None,
        conflicting_chunk_ids: tuple[str, ...] | list[str] | None = None,
    ) -> dict[str, Any]:
        """Return machine-readable metadata describing R1.2 fusion and score semantics."""
        filtered = (
            self.last_invalid_score_count
            if invalid_scores_filtered is None
            else int(invalid_scores_filtered)
        )
        conflicts = (
            self.last_metadata_conflict_count
            if metadata_conflicts_quarantined is None
            else int(metadata_conflicts_quarantined)
        )
        conflict_ids = (
            list(self.last_metadata_conflict_chunk_ids)
            if conflicting_chunk_ids is None
            else [str(cid) for cid in conflicting_chunk_ids]
        )
        return {
            "scoring_contract_version": SCORING_CONTRACT_VERSION,
            "score_calibration": "uncalibrated_heuristic_fusion",
            "is_calibrated_probability": False,
            "weighting_mode": "fixed_configured_weights_no_redistribution",
            "weight_sum_tolerance": _WEIGHT_SUM_TOLERANCE,
            "weights": dict(self.weights),
            "final_score_domain": [0.0, 1.0],
            "channel_transforms": {
                "vector": {
                    "raw_domain": [0.0, 1.0],
                    "transform": "bounded_identity",
                    "formula": "clamp(raw, 0.0, 1.0)",
                    "normalized_domain": [0.0, 1.0],
                },
                "keyword": {
                    "raw_domain": "[0.0, +inf)",
                    "transform": "rational_saturation",
                    "formula": "raw / (1.0 + raw)",
                    "normalized_domain": "[0.0, 1.0)",
                },
                "graph": {
                    "raw_domain": "[0.0, +inf)",
                    "transform": "rational_saturation",
                    "formula": "raw / (1.0 + raw)",
                    "normalized_domain": "[0.0, 1.0)",
                },
            },
            "threshold_application": "pre_fusion_raw_score",
            "within_channel_deduplication": "max_valid_raw_score_per_chunk_id",
            "provenance_conflict_policy": "quarantine_conflicting_chunk_id",
            "provenance_field_policies": {
                "text": "exact_str_no_strip_quarantine_on_mismatch",
                "metadata_fields": {
                    "fields": list(_CANONICAL_METADATA_FIELDS),
                    "policy": "strip_canonical_str_quarantine_on_mismatch",
                },
                "page_number": "strict_positive_int_or_none_quarantine_on_invalid_or_mismatch",
                "entity_ids": "sequence_or_set_of_str_quarantine_on_malformed",
            },
            "tie_breaker": [
                "-final_score",
                "-vector_score_raw",
                "-graph_score_raw",
                "-keyword_score_raw",
                "chunk_id",
            ],
            "invalid_scores_filtered": filtered,
            "metadata_conflicts_quarantined": conflicts,
            "conflicting_chunk_ids": conflict_ids,
        }

    def _normalize_scores(
        self,
        results: list[dict[str, Any]],
        score_key: str,
        *,
        channel: str = "vector",
    ) -> None:
        """
        Apply channel-aware bounded score transformation in-place inside ``results``.

        Retained for backward compatibility with direct callers; ``fuse()`` uses
        immutable copies so caller dictionaries are not mutated.
        """
        if not results:
            return

        for r in results:
            valid = self._sanitize_score(r.get(score_key), channel)
            if valid is None:
                r["normalized_score"] = 0.0
            else:
                r["normalized_score"] = self._transform_score(valid, channel)

    def fuse(
        self,
        vector_results: list[dict[str, Any]],
        keyword_results: list[dict[str, Any]],
        graph_results: list[dict[str, Any]],
        top_k: int = 10,
    ) -> list[RetrievedChunk]:
        """Validate, transform, deduplicate, fuse, and deterministically rank chunks."""
        self.last_invalid_score_count = 0
        self.last_metadata_conflict_count = 0
        self.last_metadata_conflict_chunk_ids = ()
        if top_k <= 0:
            return []

        invalid_count = 0
        conflicting_ids: set[str] = set()

        fused_map: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                "vector_score_raw": 0.0,
                "keyword_score_raw": 0.0,
                "graph_score_raw": 0.0,
                "vector_score_normalized": 0.0,
                "keyword_score_normalized": 0.0,
                "graph_score_normalized": 0.0,
                "retrieval_sources": set(),
                "entity_ids": set(),
                "text": None,
                "page_number": None,
                "document_id": None,
                "source_path": None,
                "source_title": None,
                "source_origin": None,
                "review_status": None,
                "_norm_prov": {},
            }
        )

        def _check_and_merge_provenance(fm: dict[str, Any], cid: str, r: dict[str, Any]) -> None:
            norm_prov: dict[str, str] = fm["_norm_prov"]

            for field_name in _EXACT_PROVENANCE_FIELDS:
                raw_v = r.get(field_name)
                if raw_v is None:
                    continue
                if not isinstance(raw_v, str):
                    conflicting_ids.add(cid)
                    continue
                if raw_v == "":
                    continue
                prev_exact = fm[field_name]
                if prev_exact is None:
                    fm[field_name] = raw_v
                elif prev_exact != raw_v:
                    conflicting_ids.add(cid)

            for field_name in _CANONICAL_METADATA_FIELDS:
                raw_v = r.get(field_name)
                if raw_v is None:
                    continue
                if not isinstance(raw_v, str):
                    conflicting_ids.add(cid)
                    continue
                val_norm = raw_v.strip()
                if not val_norm:
                    continue
                prev_norm = norm_prov.get(field_name)
                if prev_norm is None:
                    norm_prov[field_name] = val_norm
                    fm[field_name] = val_norm
                elif prev_norm != val_norm:
                    conflicting_ids.add(cid)

            page_ok, page_val = self._validate_page_number(r.get("page_number"))
            if not page_ok:
                conflicting_ids.add(cid)
            elif page_val is not None:
                if fm["page_number"] is None:
                    fm["page_number"] = page_val
                elif fm["page_number"] != page_val:
                    conflicting_ids.add(cid)

            raw_eids = r.get("entity_ids")
            if raw_eids is not None:
                if not isinstance(raw_eids, (list, tuple, set, frozenset)):
                    conflicting_ids.add(cid)
                else:
                    for eid in raw_eids:
                        if not isinstance(eid, str):
                            conflicting_ids.add(cid)
                            break
                        eid_str = eid.strip()
                        if eid_str:
                            fm["entity_ids"].add(eid_str)

        def _merge_results(results_list: list[dict[str, Any]], source: str) -> None:
            nonlocal invalid_count
            best_in_channel: dict[str, tuple[float, float]] = {}

            for r in results_list:
                if not isinstance(r, dict):
                    invalid_count += 1
                    continue
                cid_raw = r.get("chunk_id")
                if not isinstance(cid_raw, str) or not cid_raw.strip():
                    invalid_count += 1
                    logger.warning(
                        "Skipping %s candidate with missing or invalid 'chunk_id': %r.",
                        source,
                        cid_raw,
                    )
                    continue
                cid = cid_raw.strip()

                valid_raw = self._sanitize_score(r.get("raw_score"), source)
                if valid_raw is None:
                    invalid_count += 1
                    logger.warning(
                        "Ignoring invalid %s score %r for chunk '%s'.",
                        source,
                        r.get("raw_score"),
                        cid,
                    )
                    continue

                transformed = self._transform_score(valid_raw, source)

                fm = fused_map[cid]
                _check_and_merge_provenance(fm, cid, r)

                prev = best_in_channel.get(cid)
                if prev is None or valid_raw > prev[0]:
                    best_in_channel[cid] = (valid_raw, transformed)

            for cid in sorted(best_in_channel.keys()):
                if cid in conflicting_ids:
                    continue
                best_raw, best_norm = best_in_channel[cid]
                fm = fused_map[cid]
                fm[f"{source}_score_raw"] = best_raw
                fm[f"{source}_score_normalized"] = best_norm
                fm["retrieval_sources"].add(source)

        _merge_results(vector_results, "vector")
        _merge_results(keyword_results, "keyword")
        _merge_results(graph_results, "graph")

        self.last_invalid_score_count = invalid_count
        sorted_conflicts = tuple(sorted(conflicting_ids))
        self.last_metadata_conflict_count = len(sorted_conflicts)
        self.last_metadata_conflict_chunk_ids = sorted_conflicts
        if sorted_conflicts:
            logger.warning(
                "Quarantined %d candidate(s) with conflicting provenance metadata: %s",
                len(sorted_conflicts),
                ", ".join(sorted_conflicts[:10]),
            )

        final_chunks: list[RetrievedChunk] = []
        for cid, fm in fused_map.items():
            if cid in conflicting_ids or not fm["retrieval_sources"]:
                continue
            final_score = (
                (fm["vector_score_normalized"] * self.weights["vector"])
                + (fm["keyword_score_normalized"] * self.weights["keyword"])
                + (fm["graph_score_normalized"] * self.weights["graph"])
            )
            final_score = min(1.0, max(0.0, final_score))

            final_chunks.append(
                RetrievedChunk(
                    chunk_id=cid,
                    text=fm["text"] or "",
                    page_number=int(fm["page_number"] if fm["page_number"] is not None else 0),
                    document_id=fm["document_id"] or "",
                    source_path=fm["source_path"] or "",
                    vector_score_raw=fm["vector_score_raw"],
                    keyword_score_raw=fm["keyword_score_raw"],
                    graph_score_raw=fm["graph_score_raw"],
                    vector_score_normalized=fm["vector_score_normalized"],
                    keyword_score_normalized=fm["keyword_score_normalized"],
                    graph_score_normalized=fm["graph_score_normalized"],
                    final_score=final_score,
                    retrieval_sources=tuple(sorted(fm["retrieval_sources"])),
                    source_title=fm["source_title"],
                    review_status=fm["review_status"],
                    source_origin=fm["source_origin"],
                    entity_ids=tuple(sorted(fm["entity_ids"])),
                )
            )

        final_chunks.sort(
            key=lambda c: (
                -c.final_score,
                -c.vector_score_raw,
                -c.graph_score_raw,
                -c.keyword_score_raw,
                c.chunk_id,
            )
        )
        return final_chunks[:top_k]
