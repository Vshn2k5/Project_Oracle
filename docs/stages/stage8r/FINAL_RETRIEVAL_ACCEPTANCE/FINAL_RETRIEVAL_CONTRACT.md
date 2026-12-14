# Project Oracle — Authoritative Combined Retrieval & Evidence Contract

**Active Modules:** [`src/retrieval/fusion.py`](file:///d:/Project_new/Project/src/retrieval/fusion.py) (`r1.2_bounded_channel_fusion_v1`), [`src/retrieval/pipeline.py`](file:///d:/Project_new/Project/src/retrieval/pipeline.py), [`src/retrieval/applicability.py`](file:///d:/Project_new/Project/src/retrieval/applicability.py) (`r1.3_contextual_applicability_v1`), [`frontend/src/utils/evidenceCoverage.ts`](file:///d:/Project_new/Project/frontend/src/utils/evidenceCoverage.ts)

---

## 1. Reconciled Complete Status-Field Domains (`CAV-F02`)

Every status field emitted by `EvidenceCoverageAssessment` and serialized in `SearchResponse.evidence_coverage` has the exact verified domain below:

| Field | Exhaustive Verified Source Domain | Operational Meaning |
|---|---|---|
| `retrieval_execution_status` | `"completed"` \| `"degraded"` \| `"failed"` \| `"rejected_empty"` | Operational health of pipeline channels (`rejected_empty` for blank query; `failed` when `all_db_failed=True`; `degraded` when non-all component failure occurred; `completed` otherwise). |
| `coverage_status` | `"empty_query"` \| `"unavailable_database"` \| `"degraded_no_candidates"` \| `"no_relevant_candidates"` \| `"conflicting_evidence"` \| `"uncertain_applicability"` \| `"adequate_with_qualifications"` \| `"adequate"` \| `"partial"` \| `"scope_mismatch"` \| `"insufficient"` | Contextual requirement satisfaction across retained records. Must NOT be read alone without `conclusion_readiness`. |
| `recommended_retrieval_status` *(exposed as `retrieval_status`)* | `"success"` \| `"insufficient_evidence"` \| `"no_relevant_context"` \| `"retrieval_component_unavailable"` \| `"database_unavailable"` | Legacy public outcome status preserved for Stage 8 / R1.1 parity. Note: `conflicting_evidence` with met mandatory fields emits `"success"` so competing evidence reaches callers, paired strictly with `conclusion_readiness="conflict_unresolved_do_not_conclude"`. |
| `conclusion_readiness` | `"ready_for_synthesis"` \| `"qualified_for_synthesis"` \| `"conflict_unresolved_do_not_conclude"` \| `"service_degraded_do_not_conclude"` \| `"insufficient_do_not_conclude"` | Authoritative gate for agents and UI consumers. Affirmative conclusions are safe ONLY on `"ready_for_synthesis"` (or explicitly qualified on `"qualified_for_synthesis"`). |

**Conservative Consumer Rule:** If `evidence_coverage` is `undefined`, `null`, `{}` (empty), or presents an unknown/unsupported status string, frontend and agent consumers MUST default to `conclusion_readiness = "insufficient_do_not_conclude"` and treat retrieved items as non-conclusive (`"Background Only"` or `"Partial / Scope-Limited"`).

---

## 2. Reconciled `evidence_role_map` Schema & Global Semantics (`CAV-F03`)

- `global_applicability_semantics = "union_of_records_supporting_at_least_one_requirement_verify_requirement_assessments"`
  *(Global `applicable_evidence_ids` / `applicable_chunk_ids` identify records supporting at least one query requirement — NOT necessarily the complete proposition!)*
- Disjoint invariant: `applicable_evidence_ids ∩ background_evidence_ids = ∅` and `applicable_chunk_ids ∩ background_chunk_ids = ∅`.
- Exact serialized schema for each entry in `evidence_role_map[item_id]`:
  ```json
  {
    "record_type": "evidence | chunk",
    "role": "supporting | background_only",
    "covered_dimensions": ["topic", "geographic_scope"],
    "partial_dimensions": ["financial_scope"],
    "mismatched_or_unestablished_dimensions": ["temporal_scope"]
  }
  ```
- Note: Historical docs mentioning `supports_dimensions`, `background_dimensions`, or `"background"` are superseded by the real serialized keys above.

---

## 3. Provenance & Cross-Stage Quarantine Contract (`R1.2-V Final` & `Section 8`)

1. **`text` (`_EXACT_PROVENANCE_FIELDS`):** Exact `str` equality without stripping (`"Text Alpha"` vs `" Text Alpha "` quarantines chunk); single verbatim whitespace preserved for exact `evidence_span` offsets.
2. **Metadata (`_CANONICAL_METADATA_FIELDS`: `document_id`, `source_path`, `source_title`, `source_origin`, `review_status`):** Validated as `str`, trimmed to canonical form for both comparison and output storage; sparse empty/`None` values merge safely.
3. **`page_number`:** Strictly `None` (missing) or 1-based positive non-bool `int >= 1`; `float` (`1.9`, `±inf`, `nan`), `bool`, `str`, and `<= 0` integers quarantine `chunk_id` without exception or silent truncation.
4. **Quarantined Isolation:** Both `RetrievalPipeline` (filtering `ContextBuilder` secondary evidence/claims/entities/relationships) and standalone `assess_evidence_coverage()` (filtering `context_metadata["quarantined_chunk_ids"]`) block quarantined chunks from ever regaining applicability.
5. **Cross-Requirement Binding (`CAV-F01`):** `_units_are_linked()` requires same-unit, shared `claim_ids`, shared explicit technical IDs, or shared non-generic project/infrastructure entity IDs (never bare `document_id` or generic `Zone`/`Risk`/`Mitigation`/`Policy` entities), paired with clause-level `explicit_period` financial binding.
