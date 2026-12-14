# Project Oracle — Agent-Facing Retrieval Context Contract Note (Post-R1.3 / `ISS-007B`)

> **Target Readers:** Future Stage 9 / R4 Specialist Agent & Verification Developers  
> **Contract Versions:** `score_calibration = "uncalibrated_heuristic_fusion"` | `scoring_metadata.scoring_contract_version = "r1.2_bounded_channel_fusion_v1"` | `evidence_coverage.contract_version = "r1.3_contextual_applicability_v1"`

---

## 1. Authoritative Boundary Contract (`RetrievedContext` & `/api/v1/retrieval/search`)

Agents consume:
- **Execution & Applicability Status:** `retrieval_status`, `component_statuses`, `warnings`, `limitations`, `evidence_coverage` (`coverage_status`, `evidence_basis`, `applicable_evidence_ids`, `applicable_chunk_ids`, `background_evidence_ids`, `missing_requirements`, `potential_conflict_detected`, `ambiguity_preserved`, `component_degraded`, `diagnostic_reasons`, `epistemic_limitations`).
- **Evidence & Provenance (R1.1 Preserved):** `chunks`, `claims` (`evidence_ids`, `evidence_count`, `omitted_evidence_count`), `evidence` (`claim_id`, `claim_ids`, `supports`, `text`, `document_id`, `page_number`), `sources`, `context_metadata` (`omitted_evidence_ids`, `conflicting_evidence_ids`, `evidence_truncated`).
- **Scores (R1.2 Preserved):** `vector_score_raw`, `keyword_score_raw`, `graph_score_raw`, `vector_score_normalized`, `keyword_score_normalized`, `graph_score_normalized`, `final_score`, `retrieval_sources`, `scoring_metadata`.

### Agent Interpretation Decision Rules
1. Check `retrieval_status`: never synthesize an affirmative municipal answer when `retrieval_status in {"no_relevant_context", "database_unavailable", "retrieval_component_unavailable"}` or `evidence_coverage["coverage_status"] in {"scope_mismatch", "insufficient", "uncertain_applicability"}`.
2. When `coverage_status == "partial"`, use ONLY records listed in `applicable_evidence_ids` / `applicable_chunk_ids` for supported sub-questions, and abstain cleanly on `missing_requirements`.
3. When `potential_conflict_detected` is `True`, report competing evidence/amounts explicitly (`EV-1` vs `EV-2`) — never resolve by majority vote or treat `supports=False` alone as falsehood proof.
4. Distinguish `evidence_basis == "chunk_text_only"` (text chunks) from `"structured_claims_and_text"`.
5. Never treat `omitted_evidence_ids` or `conflicting_evidence_ids` as usable evidence.

---

## 2. Specialist-Specific Guidance

- **Risk Analysis Agent:** Inspect hazard/zone entities (`matched_entities`), check `geographic_scope` requirement coverage and `broader_guidance_qualified_not_local_fact` before treating national guidance as local flood metrics.
- **Infrastructure Planning Agent:** Verify `technical_identifier` and `target_entity` matches; check `ambiguity_preserved` when asset names collide across zones/projects.
- **Budget Prioritization Agent:** Strictly verify `financial_scope == "approved_allocation"` vs `approval_status_not_established_proposed_only` / `estimate_only` / `unrelated_project_budget`; abstain on missing approvals.
- **Policy & Compliance Agent:** Distinguish `broader_applicable` NDMA/CRZ national guidance from `geographic_scope_mismatch` foreign ordinances and `policy_obligation_does_not_establish_project_approval`.
- **Mitigation & Preparedness Agent:** Preserve `background_evidence_ids` (including general/national preparedness guidance) with explicit distinction from funded local implementation.

---

## 3. Illustrative Integration Snippet *(Not an Implemented Agent)*

```python
def inspect_for_specialist(ctx: RetrievedContext) -> str:
    cov = ctx.evidence_coverage
    if ctx.retrieval_status in ("database_unavailable", "retrieval_component_unavailable"):
        return "SERVICE_DEGRADED: abstain; evidence absence not established."
    if cov.get("potential_conflict_detected"):
        return f"CONFLICT_DETECTED: surface all records ({len(ctx.evidence)} items) without majority voting."
    if ctx.retrieval_status == "insufficient_evidence":
        return f"INCOMPLETE ({cov.get('coverage_status')}): missing={cov.get('missing_requirements')}"
    return f"APPLICABLE ({cov.get('evidence_basis')}): {len(cov.get('applicable_evidence_ids', []))} ev, {len(cov.get('applicable_chunk_ids', []))} chunks"
```

---

## 4. Actual Sanitized Outcome Samples (Post-R1.3)

- **Adequate Controlled Query (`C3` Kochi Budget):** `retrieval_status="success"`, `coverage_status="adequate"`, `applicable_evidence_ids=["EVD-KMC1"]`, `missing_requirements=[]`.
- **Partial Multi-Part (`REL-T29` Ernakulam):** `retrieval_status="insufficient_evidence"`, `coverage_status="partial"`, `applicable_evidence_ids=["E-INFRA"]`, `missing_requirements=["financial_scope:approved_allocation"]`.
- **Unsupported Live AuraDB `d6cee752` (`Kochi Perandoor Budget` vs real `Floods.pdf`):** `retrieval_status="insufficient_evidence"`, `coverage_status="scope_mismatch"`, `background_evidence_ids=["EVD-..."]` (2 FEMA P10 evidence records kept as background), `missing_requirements=["geographic_scope:kochi", "target_entity:perandoor canal", "financial_scope:approved_allocation"]`.
- **Grounded Live AuraDB `d6cee752` (`Why do densely populated urban areas and storm drains suffer flash floods?`):** `retrieval_status="success"`, `coverage_status="adequate"`, `applicable_evidence_ids` (all 6 real `Floods.pdf` records retained).
- **Degraded Channel (`REL-T37` vector failed, keyword ok):** `retrieval_status="success"`, `coverage_status="adequate_with_qualifications"`, `component_degraded=True`.
