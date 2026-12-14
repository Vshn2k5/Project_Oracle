# R42 Validation Rules and Eligibility Ceiling Matrix

**Validator:** `AgentOutputValidator` (`src/agents/output_validator.py`)

---

## 1. Input Eligibility Ceiling Mapping

| Input `ReasoningEligibility` | Max Allowed `AgentResponseStatus` | Behavior on Optimistic LLM Draft |
|---|---|---|
| `GROUNDED_SYNTHESIS` | `grounded_synthesis` | Permits `grounded_synthesis` or `qualified_synthesis` if all items pass provenance/polarity/Phase-J validation; if all items fail -> downgrades to `insufficient_evidence` |
| `QUALIFIED_SYNTHESIS_ONLY` | `qualified_synthesis` | Any `grounded_synthesis` proposal is deterministically downgraded to `qualified_synthesis`; `AFFIRMATIVE_GROUNDED` findings downgrade to `QUALIFIED_OBSERVATION`; input qualifications/omissions are propagated |
| `INSUFFICIENT_EVIDENCE` | `insufficient_evidence` | Deterministic abstention enforced (`build_deterministic_abstention_output`), zero recommendations allowed |
| `UNRESOLVED_CONFLICT` | `unresolved_conflict` | Deterministic abstention enforced, zero recommendations allowed, conflicting claim/evidence IDs preserved in `conflicts` |
| `SERVICE_DEGRADED` | `service_degraded` | Deterministic abstention enforced; distinguishes outage/degradation from absence of corpus knowledge |
| `CONTRACT_INCOMPATIBLE` | `contract_incompatible` | Deterministic abstention enforced |
| *(LLM Failure)* | `inference_failed` | Explicit `build_inference_failure_output()`, never masked as sufficient or insufficient corpus evidence |

---

## 2. Deterministic Provenance, Polarity, and Semantic Checks

1. **ID & Quarantine Integrity:** Any finding or recommendation citing an ID absent from `CanonicalAgentInput` (`evidence`, `chunks`, `claims`) or listed in `quarantined_chunk_ids`, `conflicting_evidence_ids`, `omitted_evidence_ids`, `missing_mandatory_evidence_ids`, or `upstream_omitted_evidence_ids` is rejected with explicit violation code (`excluded_or_hallucinated_evidence_id`, `quarantined_or_hallucinated_chunk_id`, `hallucinated_claim_id`).
2. **Page Sentinel & Provenance Fidelity:** Explicit `DraftSourceCitation.page_number` on a citation whose canonical `NormalizedPageReference.page_status` is not `KNOWN` (e.g. `-1` ingestion sentinel or `0` retrieval sentinel -> `"Page unknown"`), or whose page mismatches the canonical page number, is rejected (`fabricated_or_mismatched_page_number`).
3. **Polarity & `ClaimAssertionPermission` Enforcement:**
   - Affirmative findings (`AFFIRMATIVE_GROUNDED`, `QUALIFIED_OBSERVATION`) and recommendations are rejected if they affirm any claim with `NEGATIVE_REFUTABLE_ONLY`, `CONFLICTED_PRESERVE_BOTH`, or `UNASSERTABLE_INSUFFICIENT`, or if cited evidence carries zero `SUPPORTS` polarities.
   - `NEGATIVE_REFUTATION` requires at least one `CONTRADICTS` link in cited claims or evidence (`negative_refutation_without_contradicting_polarity`).
4. **Phase J Financial (`FUNDS`) & Policy (`REGULATES`/`APPLIES_TO`) Guardrails:**
   - `FinancialAssertionStatus.VERIFIED_APPROVED` is rejected if backed only by a `FUNDS` relationship without supporting evidence/claim text confirming approval/allocation (`unverified_financial_approval_claim`), or if cited text indicates non-approval/proposal/estimation only.
   - `PolicyAssertionStatus.VERIFIED_COMPLIANT` is rejected if backed only by `REGULATES`/`APPLIES_TO` without supporting compliance text (`unverified_policy_compliance_claim`), or if cited text indicates non-compliance/pending clearance.
5. **Non-Empty Synthesis Guarantee & Strict Rejection Mode:** If all findings and recommendations under a synthesis draft are rejected, output downgrades to `insufficient_evidence`. Setting `strict_reject_on_violation=True` raises `AgentOutputValidationError` on any violation.
6. **Secret & Local Path Sanitization:** `_sanitize_output_text()` and `_sanitize_output_structure()` scrub secrets (`sk-...`, `Bearer ...`, URL credentials) and Windows/Unix local filesystem paths from summaries, qualifications, gaps, provider metadata, and diagnostics.
