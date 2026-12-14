# R4.1 Reasoning Eligibility & Context Policy

---

## 1. Authoritative Status Consumption Rules

R4.1 never invents a second applicability engine and never infers synthesis permission from HTTP 200, `retrieval_status="success"`, high `final_score`, raw claim presence, or relationship presence. Instead, `_evaluate_eligibility()` cross-validates `retrieval_status`, `retrieval_execution_status`, `coverage_status`, `conclusion_readiness`, `recommended_retrieval_status`, requirement assessments, quarantine exclusions, polarity integrity, and mandatory evidence completeness.

### The Six Canonical `ReasoningEligibility` States

| State | `permits_grounded_synthesis` | `permits_qualified_synthesis` | `diagnostic_only` | Trigger Conditions |
|---|---|---|---|---|
| `grounded_synthesis` | `True` | `True` | `False` | `adequate` + `ready_for_synthesis` + `success` + `completed`, consistent, zero conflict/ambiguity/degradation/missing requirements, zero missing/omitted mandatory or optional evidence, positive non-empty valid context, and not missing/uncertain-only polarity. |
| `qualified_synthesis_only` | `False` | `True` | `False` | Valid `adequate_with_qualifications` + `qualified_for_synthesis` + `success` + (`completed` or `degraded`), OR grounded candidate downgraded because optional evidence was omitted by budget / upstream limits / degraded component (when all mandatory evidence is present). |
| `insufficient_evidence` | `False` | `False` | `True` | `partial`, `scope_mismatch`, `insufficient`, `uncertain_applicability`, `no_relevant_candidates`, `empty_query`, missing mandatory evidence, budget-omitted mandatory evidence, zero surviving valid chunks & evidence after quarantine filtering, or retained claims having only `missing`/`uncertain` polarity. |
| `unresolved_conflict` | `False` | `False` | `True` | `potential_conflict_detected=True`, `coverage_status="conflicting_evidence"`, or `conclusion_readiness="conflict_unresolved_do_not_conclude"`. |
| `service_degraded` | `False` | `False` | `True` | `database_unavailable`, `retrieval_component_unavailable`, `unavailable_database`, `degraded_no_candidates`, `execution_status="failed"`, or `service_degraded_do_not_conclude`. Explicitly documents that service unavailability never proves absence of evidence. |
| `contract_incompatible` | `False` | `False` | `True` (or raises `AgentInputContractError` if `allow_diagnostic_only_output=False`) | Unknown, missing, or internally contradictory status combinations (e.g. `partial` paired with `ready_for_synthesis`). |

---

## 2. Provenance, Polarity & Quarantine Invariants

1. Quarantined chunks (`quarantined_chunk_ids`, `conflicting_chunk_ids`, `review_status in {"quarantined", "rejected"}`) and quarantined/conflicting evidence (`conflicting_evidence_ids`, `is_quarantined=True`) are excluded BEFORE eligibility and packing.
2. Duplicate records with conflicting payloads under the same ID are **excluded completely**, never silently merged.
3. Claim-specific polarities (`supports`, `contradicts`, `uncertain`, `missing`) are resolved per `(claim_id, evidence_id)` edge; shared evidence keeps distinct stances per claim without leakage.
4. `missing` and `uncertain` stances never upgrade to `supports`.
5. Dangling claim->evidence and evidence->claim links are removed prior to packing, and all surviving claims/evidence are bidirectionally reconciled after packing.
6. Physical pages `>= 1` stay intact (`"Page N"`); sentinels `-1` (ingestion) and `0` (retrieval), `None`, and invalid values normalize to `page_number=None` and `"Page unknown"` — never fabricating physical page numbers.
