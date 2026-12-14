# R4.1 Canonical Agent Input Contract Specification

**Contract Identifier:** `r4.1_canonical_agent_input_v1`  
**Import Path (Recommended for Independent R4.2 Development):**
```python
from src.agents import (
    AGENT_INPUT_CONTRACT_VERSION,
    AgentInputContractError,
    CanonicalAgentInput,
    EvidencePolarity,
    GraphRAGAgentInputAdapter,
    PageStatus,
    ReasoningEligibility,
    SpecialistRole,
    adapt_retrieval_to_agent_input,
    normalize_page_reference,
)
```

---

## 1. Required and Optional Top-Level Fields (`CanonicalAgentInput`)

| Field | Type | Required | Semantics |
|---|---|---|---|
| `request` | `AgentRequestContext` | Yes | Validated `request_id`, non-blank `query`, `SpecialistRole`, `contract_version`, `mandatory_evidence_ids`, `role_focus_parameters`. |
| `chunks` | `tuple[AgentChunkRecord, ...]` | Default `()` | Retained chunks preserving verbatim `text`, normalized `page`, `final_score`, `score_components`, and `score_calibration="uncalibrated_heuristic_fusion"`. Quarantined/conflicting chunks excluded. |
| `entities` | `tuple[AgentEntityRecord, ...]` | Default `()` | Deduplicated domain entities; conflicting duplicate IDs excluded. |
| `relationships` | `tuple[AgentRelationshipRecord, ...]` | Default `()` | Domain relationships with semantic cautions attached to `FUNDS`, `REGULATES`, and `APPLIES_TO`. |
| `claims` | `tuple[AgentClaimRecord, ...]` | Default `()` | Evidenced claims reconciled post-packing so every `evidence_ids` entry exists in retained `evidence`. Preserves per-evidence polarities. |
| `evidence` | `tuple[AgentEvidenceRecord, ...]` | Default `()` | Packed non-quarantined evidence with verbatim `text`, normalized `page`, bidirectional `claim_ids`, `claim_links`, `claim_polarities`, and `applicability_role`. |
| `sources` | `tuple[AgentSourceRecord, ...]` | Default `()` | Source metadata (`document_id`, `title`, `document_type`, `jurisdiction`, etc.) with filesystem `source_path` omitted. |
| `retrieval_assessment` | `RetrievalAssessmentSummary` | Yes | Authoritative upstream statuses, requirements, missing requirements, conflict/ambiguity/degradation flags, and quarantine lists. |
| `eligibility_decision` | `ReasoningEligibilityDecision` | Yes | Conservative reasoning permission (`eligibility`, `permits_grounded_synthesis`, `permits_qualified_synthesis`, `requires_explicit_qualification`, `diagnostic_only`, `status_contract_consistent`, `downgrade_reasons`). |
| `resource_budget` | `ResourceBudgetSummary` | Yes | R3.1 packing summary: `max_evidence_tokens`, `estimated_tokens_used`, `retained_evidence_ids`, `omitted_evidence_ids`, `missing_mandatory_evidence_ids`, `omitted_mandatory_evidence_ids`, `truncated_any_item=False`, `estimation_mode`, `exact_tokenization_required=True`. |
| `model_visible_context` | `ModelVisibleContext` | Yes | Prompt-safe subset separating untrusted evidence blocks from system instructions and stripping credentials/paths/unbudgeted metadata. |
| `operational_limitations` | `KnownOperationalLimitations` | Auto | Preserves all 6 Phase J unresolved operational obligations (`FUNDS`, `REGULATES`/`APPLIES_TO`, deferred entities, polarity backfill, Kochi corpus size, live Qwen server). |
| `internal_diagnostics` | `dict[str, Any]` | Default `{}` | Sanitized debug traces, dangling ref reports, excluded conflict/quarantine IDs (never included in model-visible prompts). |

---

## 2. Construction Methods & Errors

- Primary internal path: `GraphRAGAgentInputAdapter().adapt(retrieved_context, specialist_role=...)` or `adapt_retrieval_to_agent_input(retrieved_context, specialist_role=...)`.
- API / Offline Fixture path: accepts `SearchResponse` (FastAPI DTO) or compatible `Mapping[str, Any]` using identical validation and normalization rules—guaranteeing zero semantic divergence between live Neo4j retrieval and synthetic fixture development.
- Validation failures raise `AgentInputContractError(ValueError)` with structured `.code` (`UNSUPPORTED_SPECIALIST_ROLE`, `MISSING_OR_BLANK_QUERY`, `INVALID_BUDGET_CONFIG`, `INVALID_IDENTIFIER`, `UNSAFE_IDENTIFIER_FORMAT`, `MALFORMED_RETRIEVAL_PAYLOAD`, `INVALID_SCORE_VALUE`, `CONTRADICTORY_OR_UNKNOWN_STATUS`).

---

## 3. Consumer Responsibilities for Future Specialist Agents (R4.2+)

1. Always inspect `eligibility_decision` BEFORE generating recommendations (`GROUNDED_SYNTHESIS` vs `QUALIFIED_SYNTHESIS_ONLY` vs blocked diagnostic states).
2. Feed prompts ONLY from `model_visible_context` (or exact re-validated subsets thereof), passing the assembled prompt through `OpenAICompatibleLLMProvider.compute_output_token_budget()` / `POST /tokenize` prior to inference.
3. Do not treat schema validation or a passing `CanonicalAgentInput` as proof of factual truth or statistical calibration.
