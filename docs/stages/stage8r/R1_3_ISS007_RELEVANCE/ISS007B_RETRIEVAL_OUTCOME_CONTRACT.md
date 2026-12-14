# Project Oracle — R1.3 Retrieval Outcome Contract (`ISS-007B`)

> **Public API Compatibility:** Preserves all 5 existing `retrieval_status` values without breaking changes while exposing full structured applicability & coverage diagnostics via additive `evidence_coverage`.

---

## 1. Execution-to-Outcome Mapping (`retrieval_status` + `evidence_coverage["coverage_status"]`)

| Scenario / Condition | `retrieval_status` (Compatible Public Status) | `evidence_coverage.coverage_status` | `warnings` / `diagnostic_reasons` |
|---|---|---|---|
| **1. Applicable evidence covers supported requirements** | `"success"` | `"adequate"` *(or `"adequate_with_qualifications"` if broader guidance / degraded channel / budget truncation)* | Broader guidance qualification or component warning when applicable |
| **2. Text-only chunk covers supported requirements (no Claims)** | `"success"` | `"adequate"` | `evidence_basis = "chunk_text_only"` |
| **3. Conflicting evidence on otherwise covered query (`E001-E003`, `REL-T32`)** | `"success"` *(preserves R1.1 parity when applicable records exist)* or `"insufficient_evidence"` *(when unmet requirements also remain)* | `"conflicting_evidence"` (`potential_conflict_detected = True`) | Preserves all `supports=True`/`False` and competing monetary values + explicit conflict warning |
| **4. Multi-part query with partial coverage (`REL-T29`)** | `"insufficient_evidence"` | `"partial"` | Retains supported `applicable_evidence_ids`; lists `missing_requirements` |
| **5. Explicit scope mismatch (geo, FY, unrelated project, `REL-T06`, `T08`, `T18`, `T20`, `T24`)** | `"insufficient_evidence"` | `"scope_mismatch"` | Keeps background records in `background_evidence_ids`; states mismatch reason |
| **6. Ambiguous entities or missing essential metadata (`REL-T12`, `T13`, `T21`, `T27`)** | `"insufficient_evidence"` | `"uncertain_applicability"` | `ambiguity_preserved` / missing temporal or jurisdiction metadata |
| **7. Topical distraction, proposed/estimated-only, negated/omitted/quarantined (`REL-T02`, `T16`, `T17`, `T34`, `T35`, `T45`)** | `"insufficient_evidence"` | `"insufficient"` or `"partial"` | Explicit reason (`approval_status_not_established_*`, `evidence_omitted_under_context_limits`, etc.) |
| **8. Clean empty retrieval (0 candidates above threshold) or blank query** | `"no_relevant_context"` | `"no_relevant_candidates"` or `"empty_query"` | Distinguishes empty retrieval from service failure |
| **9. One+ components unavailable AND 0 candidates retrieved** | `"retrieval_component_unavailable"` | `"degraded_no_candidates"` | `"Cannot infer absence of evidence while retrieval components are degraded."` |
| **10. All active DB channels failed** | `"database_unavailable"` | `"unavailable_database"` | `"Database queries failed across active retrievers."` |

---

## 2. Explicit Semantic Boundaries

- `retrieval_status` and `evidence_coverage` indicate **retrieval execution state, contextual applicability, and requirement coverage** under deterministic checks.
- Neither field guarantees factual truth, legal compliance, calibrated truth probability, or online symbolic verification (Stage 9 / R4).
