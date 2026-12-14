# Project Oracle — Requirement-Level Evidence Contract (`r1.3_contextual_applicability_v1`)

**Authoritative Implementation:** [`src/retrieval/applicability.py`](file:///d:/Project_new/Project/src/retrieval/applicability.py)  
**Contract Version:** `r1.3_contextual_applicability_v1` (additive, backward-compatible hardening applied in `R1.3-V`)

---

## 1. Core Architectural Separation

Downstream specialist agents and UI consumers MUST NEVER conflate three distinct signals:

| Signal Field | Domain / Values | Semantic Meaning |
|---|---|---|
| `retrieval_execution_status` | `"completed"` \| `"degraded"` \| `"rejected_empty"` | Operational status of the retrieval pipeline components (vector/keyword/graph/query validation). Does **NOT** imply factual support. |
| `recommended_retrieval_status` | `"success"` \| `"insufficient_evidence"` \| `"no_relevant_context"` \| `"database_unavailable"` | Legacy public retrieval outcome preserved for Stage 8 / R1.1 compatibility. Note: `REL-T32` conflicting evidence retains `"success"` so competing evidence reaches callers intact. |
| `coverage_status` | `"adequate"` \| `"adequate_with_qualifications"` \| `"partial"` \| `"scope_mismatch"` \| `"uncertain_applicability"` \| `"conflicting_evidence"` \| `"insufficient"` | Requirement-level factual coverage assessment across topic, target entities, geography, financial approval, temporal period, technical IDs, and policy scope. |
| `conclusion_readiness` | `"ready_for_synthesis"` \| `"qualified_for_synthesis"` \| `"conflict_unresolved_do_not_conclude"` \| `"insufficient_do_not_conclude"` | Explicit synthesis permission gate for specialist agents and UI renderers. |

**Mandatory Consumer Rule:**  
A consumer MAY treat retrieved evidence as sufficient to synthesize an affirmative conclusion **only if** `conclusion_readiness == "ready_for_synthesis"` (or `"qualified_for_synthesis"` with explicit citation of qualifications). Whenever `conclusion_readiness` is `"conflict_unresolved_do_not_conclude"` or `"insufficient_do_not_conclude"`, agents MUST abstain from concluding an affirmative project approval/budget/compliance claim regardless of `retrieval_status == "success"`.

---

## 2. Schema Definitions & Requirement-Level Mapping

### 2.1 `QueryRequirement` and `QueryRequirements`
- **Fields on `QueryRequirement`:** `dimension`, `value`, `mandatory`, `source` (`"explicit_user_query" | "entity_resolver" | "deterministic_pattern"`), `aliases`.
- **Dimensions Extracted Deterministically:**
  - `topic`: query topic terms
  - `geographic_scope`: one `QueryRequirement` per explicitly requested geography (e.g., separate assessments for `"kochi"` and `"chennai"` in multi-city queries)
  - `target_entity`: resolved/extracted target infrastructure/project entities (supporting surface aliases)
  - `technical_id`: explicit technical identifiers (`_TECH_ID_PATTERN`)
  - `financial_scope`: `"approved_allocation"` or `"general_budget"`
  - `temporal_scope`: `"explicit_period"` (`FY YYYY-YY` / `YYYY`) or `"current_status"`
  - `policy_scope`: `"regulatory_compliance"` or `"project_approval"`

### 2.2 `RequirementAssessment`
Each extracted requirement produces one `RequirementAssessment`:
- `dimension: str`
- `requirement: str`
- `mandatory: bool`
- `status: "covered" | "broader_applicable" | "partial" | "scope_mismatch" | "uncertain" | "missing" | "conflicting"`
- `reason: str`
- `supporting_evidence_ids: list[str]` — **strictly** those unquarantined, retained evidence IDs that actually support *this specific requirement*
- `supporting_chunk_ids: list[str]` — **strictly** those retained chunk IDs supporting *this specific requirement*
- `background_evidence_ids: list[str]` — retained evidence IDs merely adjacent/historical/proposed relative to *this requirement*
- `background_chunk_ids: list[str]` — retained chunk IDs merely adjacent/historical/topical relative to *this requirement*

### 2.3 Disjoint Global Collections & `evidence_role_map`
On `EvidenceCoverageAssessment`:
- `global_applicability_semantics = "union_of_records_supporting_at_least_one_requirement_verify_requirement_assessments"`
- **Disjoint Invariant:** After all requirements are assessed, `applicable_evidence_ids` is the union of all `supporting_evidence_ids` across requirements, and `background_evidence_ids` excludes every ID in `applicable_evidence_ids` (likewise `applicable_chunk_ids ∩ background_chunk_ids = ∅`).
- `evidence_role_map: dict[str, dict[str, Any]]`: maps every retained `evidence_id` and `chunk_id` to `{"record_type": "evidence"|"chunk", "role": "supporting"|"background", "supports_dimensions": [...], "background_dimensions": [...]}`.
- **Integrity Guarantees:**
  1. **Omitted records excluded:** IDs in `omitted_evidence_ids` cannot appear in `applicable_evidence_ids` or any `supporting_evidence_ids`.
  2. **Quarantined records excluded:** IDs in `conflicting_evidence_ids` cannot appear in `applicable_evidence_ids` or `supporting_evidence_ids`.
  3. **No dangling references:** Every ID in `applicable_*`, `background_*`, and `supporting_*` validates against the retained chunk/evidence catalog.
  4. **No unlinked joint synthesis:** Even if separate documents independently satisfy entity, approval, and year, `joint_consistency_status` verifies same-chunk or explicit entity/document linkage before permitting `coverage_status="adequate"`.

---

## 3. Precedence & Edge-Case Rules

1. **Empty / No Context:** `recommended_retrieval_status="no_relevant_context"`, `retrieval_execution_status="rejected_empty"|"completed"`, `conclusion_readiness="insufficient_do_not_conclude"`.
2. **Conflict Preservation (`potential_conflict_detected == True`):** `coverage_status="conflicting_evidence"`, `conclusion_readiness="conflict_unresolved_do_not_conclude"`, all competing claims/evidence preserved without majority vote; monetary figures normalized across `crore`/`lakh`/`million`/`billion` with distinct clause-level budget categories (`capital` vs `maintenance`) exempted from false conflict.
3. **Broader / Mismatched Jurisdiction:** `"United States"` does not match `"state"` (`_is_broader_jurisdiction_text` strips `"united states"` first). Explicit mismatch (`United States` for `Kochi`) -> `scope_mismatch`; absent jurisdiction (`jurisdiction=None`) -> `uncertain_applicability`; national policy/guidance applicable broadly -> `adequate_with_qualifications` + `qualified_for_synthesis` unless project-specific approval is required.
4. **Financial Status Precision:** Cancelled/withdrawn/denied/rejected/revoked approvals and hypothetical conditionals (`if approved`, `would receive`) yield `financial_scope` status `partial` and `insufficient_do_not_conclude`, never `adequate`.
5. **Temporal Priority:** Explicit `FY YYYY-YY` / `YYYY` inside chunk or evidence text takes precedence over document `publication_date` so retrospective publications about FY 2020-21 never satisfy a FY 2025-26 query.
6. **Topical Distractor Exclusion:** High vector score (`>= max(threshold + 0.12, 0.74)`) with topic-only match never enters `applicable_chunk_ids` when specific mandatory requirements fail.
