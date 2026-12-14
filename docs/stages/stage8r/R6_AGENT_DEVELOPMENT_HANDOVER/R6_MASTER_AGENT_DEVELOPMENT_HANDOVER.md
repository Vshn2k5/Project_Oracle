# Project Oracle — R6 Master Agent Development Handover

**Stage:** `R6` (Final Agent Development Handover & Independent Implementation Readiness)  
**Workspace Root:** `D:\Project_new\Project`  
**Audience:** Independent R6 / Stage 9 / Stage 10 Specialist Agent Engineers  
**Status Boundary:** Documents completed foundation (`R1.1` through `R5.2-F` + `R5.3`); **does NOT implement Stage 9 runtime, the five specialist agents (Stage 10), debate (Stage 11), Decision Mediator (Stage 12), or symbolic verification (Stage 13)**.

---

## 1. Purpose of Project Oracle

Project Oracle is a **neuro-symbolic, GraphRAG-based multi-agent decision-support framework** for urban flood disaster preparedness and infrastructure planning (with Kochi / Ernakulam designated as the initial validation domain). Unlike a plain vector-RAG chatbot, Oracle requires:

1. **Strict Evidence Grounding:** Every affirmative claim or recommendation must trace back to verifiable source claims, evidence quotations, chunks, and document metadata (including page references).
2. **Claim-Specific Polarity Integrity:** Supporting (`supports`), refuting (`contradicts`), and uncertain/missing evidence are preserved separately rather than flattened into majority votes.
3. **Conservative Epistemic Honesty:** When retrieved evidence is insufficient, out of geographic/temporal/entity scope, contradictory, or service-degraded, Oracle must abstain or downgrade cleanly rather than synthesizing plausible-sounding guesses.
4. **Separated Reasoning and Verification:** Neural LLM specialist agents propose structured, citation-bound analyses (`SpecialistDraftOutput`); deterministic validators and (later in Stage 13) symbolic checks verify admissibility independently.

---

## 2. Implemented vs. Future Component Map

| Architectural Layer | Current State (`R5.2-F` / `R5.3`) | Authoritative Location (Relative) |
|---|---|---|
| PDF / OCR & Page-Aware Chunking | **Implemented & verified offline** (`PyMuPDF` + existing OCR/chunking) | `src/ingestion/` |
| Structured Knowledge Extraction & Ontology (`r2.1`, `r2.2`) | **Implemented (infrastructure ready);** live Qwen server & full Kochi corpus ingestion remain pending (`ISS-004`, `ISS-003`) | `src/extraction/ontology.py`, `src/extraction/` |
| Neo4j AuraDB Connectivity, Lifecycle & Repositories (`ISS-015`) | **Implemented & verified** on AuraDB Free `d6cee752` (historical pilot: 1 doc `Floods.pdf`, 3 chunks, 32 nodes, 48 relationships) | `src/knowledge_graph/connection.py`, `src/knowledge_graph/` |
| Hybrid GraphRAG Retrieval & Context Construction (`ISS-006`, `ISS-007A`) | **Implemented & verified** (weights `0.5/0.2/0.3`, thresholds `0.62/0.60`, auto entity resolution, multi-evidence preservation) | `src/retrieval/pipeline.py`, `src/retrieval/fusion.py`, `src/retrieval/entity_resolver.py` |
| Contextual Applicability & Evidence Sufficiency (`r1.3` + `R5.2-C/F`) | **Implemented & verified offline** (all 5 `R52C-L01..L05` limitations fixed offline; live R5.2-V re-run pending) | `src/retrieval/applicability.py` |
| Shared OpenAI-Compatible & Gemini Provider Infrastructure (`R3.1`) | **Implemented & offline-verified** (`OpenAICompatibleLLMProvider`, token budgeting, 5 verification stages); live Qwen endpoint pending (`ISS-004`) | `src/extraction/llm.py`, `src/config/settings.py` |
| Canonical Agent Input Adapter (`r4.1`) | **Implemented & verified** (`GraphRAGAgentInputAdapter`, token-budget packing, eligibility gate) | `src/agents/input_adapter.py`, `src/models/agent_input.py` |
| Untrusted Draft Validator & Abstention Builders (`r4.2`) | **Implemented & verified** (`AgentOutputValidator`, zero hidden-evidence fallback, claim/edge guardrails) | `src/agents/output_validator.py`, `src/models/agent_output.py` |
| Specialist Profiles & Acceptance Gates (`r4.3`) | **Implemented (contracts only)** (`SPECIALIST_PROFILES`, `SPECIALIST_DEPENDENCIES`, `DETERMINISTIC_ACCEPTANCE_GATES`) | `src/models/specialist_profiles.py` |
| Controlled Evaluation Fixtures & Loader (`R5.1`, `R5.2`, `R5.2-C`, `R5.2-F`) | **Implemented & verified offline** (`18` live captures, `84` R5.2 fixtures, `33` standalone fixtures, `46` R5.2-F tests) | `tests/fixtures/agent_evaluation_loader.py`, `tests/fixtures/`, `docs/stages/stage8r/` |
| FastAPI Backend & React/TypeScript Frontend | **Implemented for retrieval/documents** (pre-agent UI/API; no specialist execution endpoint wired yet) | `src/api/`, `frontend/` |
| **Stage 9 Reusable Agent Execution Runtime** | **NOT IMPLEMENTED (Next Stage)** — documented blueprint in R6 | Planned under `src/agents/` |
| **Stage 10 Five Specialist Agents** | **NOT IMPLEMENTED (Future Stage 10)** — only legacy dataclass stubs exist in `src/models/agent.py` | Planned under `src/agents/` |
| **Stage 11 Multi-Agent Debate, Stage 12 Mediator, Stage 13 Symbolic Verifier** | **NOT IMPLEMENTED (Future Stages 11–13)** | Planned future modules |

---

## 3. End-to-End Pipeline Walkthrough (All 10 Knowledge-Transfer Topics)

### 3.1 Document Preparation and Knowledge Extraction (Implemented)
PDF documents are parsed page-by-page using PyMuPDF (with existing OCR fallbacks when scanned text is absent) and split into page-aware `Chunk` records preserving `chunk_id`, `document_id`, `page_number`, and `source_path`. Structured LLM extraction extracts typed entities and relationships guarded by ontology validation and extraction quality gates under `src/extraction/`.
- **Active Entity Vocabulary (`r2.1_canonical_entity_vocabulary_v1`):** `7` domain types — `Zone`, `Risk`, `Infrastructure`, `Mitigation`, `Budget`, `Policy`, `Project` — plus `4` provenance types (`Document`, `Chunk`, `Claim`, `Evidence`).
- **Deferred Entity Candidates (Pending Schema Activation):** `Organization`, `NaturalFeature`, `WeatherEvent` (explicitly NOT populated in the operational graph; specialist agents must never assume they exist).
- **Active Relationship Contract (`r2.2_canonical_relationship_contract_v1`):** `8` domain relationships (`HAS_RISK`, `AFFECTS`, `REQUIRES`, `FUNDS`, `LOCATED_IN`, `ADDRESSES`, `REGULATES`, `APPLIES_TO`) plus `5` provenance relationships (supporting `supports` / `contradicts` / `uncertain` / `missing` evidence-to-claim polarity).

### 3.2 Neo4j Storage and Provenance (Implemented; Pilot-Only Corpus)
Neo4j AuraDB Free (`d6cee752`) stores source `Document`, `Chunk` (with `384`-dimensional CPU `all-MiniLM-L6-v2` embeddings indexed via cosine `chunk_embedding` and full-text `chunk_text_index`), domain entities, `Claim` nodes, and `Evidence` nodes linked with explicit polarity. Bounded startup/retry/degraded lifecycle behavior is managed by `DatabaseLifecycleManager` (`src/knowledge_graph/connection.py`). Historically verified pilot graph state (`R5.2-V`): `32` nodes, `48` relationships, `1` document (`DOC-47556119c8318226`, `Floods.pdf`, `3` chunks), `0` `Budget`/`Project`/`FUNDS` nodes (`ISS-003` keeps full Kochi corpus pending).

### 3.3 Hybrid GraphRAG Retrieval (Implemented)
Given a query, `RetrievalPipeline.retrieve(query, top_k=10, ...)` (`src/retrieval/pipeline.py`):
1. Runs `QueryAnalyzer` paired with `EntityResolver` (`src/retrieval/entity_resolver.py`) to detect exact domain entities and explicitly flag ambiguous entity candidates without silent guessing.
2. Queries three retrieval channels (`vector`, `keyword`, `graph`) and applies bounded channel fusion (`r1.2_bounded_channel_fusion_v1`) with fixed configuration weights **`0.5` vector / `0.2` keyword / `0.3` graph** and relevance thresholds **`0.62` vector / `0.60` keyword**.
3. Builds an evidence-aware `RetrievedContext` preserving multiple evidence records per claim (`ISS-006`), claim/evidence polarities (`r2.2`), provenance metadata, quarantined/omitted IDs, component health, and per-component latencies.

### 3.4 Contextual Applicability & Evidence Sufficiency (Implemented; Updated in R5.2-F)
Before any agent reasons over retrieved text, `assess_evidence_coverage(...)` (`src/retrieval/applicability.py`, contract `r1.3_contextual_applicability_v1`) compares **extracted query requirements** (`extract_query_requirements`) against **final retained context only**:
- Distinguishes retrieval execution success (`retrieved 3 chunks`) from epistemic sufficiency (`adequate`, `adequate_with_qualifications`, `partial`, `scope_mismatch`, `uncertain_applicability`, `insufficient`, `conflicting_evidence`).
- R5.2-C and R5.2-F closed five critical failure modes offline: preserving distinguishing entity designators/suffixes (`R52C-L01`), preserving multi-word geographic and directional qualifiers (`R52C-L02`), separating valid multi-period annual budgets and documented supersessions from unlinked rollovers, unestablished cumulative totals, and same-period contradictions (`R52C-L03`), routing mixed-polarity claims to qualification while eliminating validator fallback leaks (`R52C-L04`), and matching exact coverage status labels (`R52C-L05`).

### 3.5 `CanonicalAgentInput` Construction (Implemented)
`adapt_retrieval_to_agent_input(retrieval_payload, specialist_role=..., ...)` (`src/agents/input_adapter.py`) converts raw retrieval payloads (`RetrievedContext`, `dict`, or compatible objects) into a frozen Pydantic `CanonicalAgentInput` (`r4.1_canonical_agent_input_v1` / `v1.1`):
- Normalizes page numbers into `NormalizedPageReference` (preserving unknown sentinels cleanly rather than fabricating Page 1).
- Packs retained evidence under `max_evidence_tokens` (whole-item, mandatory-first) while tracking `retained_evidence_ids`, `omitted_evidence_ids`, and `omitted_chunk_ids`.
- Computes conservative `ReasoningEligibilityDecision` across `6` states (`grounded_synthesis`, `qualified_synthesis_only`, `insufficient_evidence`, `unresolved_conflict`, `service_degraded`, `contract_incompatible`). Note R5.2-F requires `QUALIFIED_SYNTHESIS_ONLY` whenever both `SUPPORTS` and `CONTRADICTS` claim links appear (`mixed_supporting_and_contradicting_claim_polarity`).
- Produces a prompt-safe `ModelVisibleContext` stripping local filesystem paths (`source_path`), credentials, internal diagnostics, and quarantined/omitted records.

### 3.6 Specialist Reasoning via the Shared LLM Provider (Future Stage 9 / 10 Calling Existing R3.1 Provider)
Future Stage 9 execution infrastructure will take `CanonicalAgentInput` and its role's `SpecialistProfile`, check `eligibility_decision`, abstain deterministically if synthesis is blocked, build prompts **exclusively** from `model_visible_context` + profile rules, measure full prompt tokens via `provider.count_prompt_tokens(...)` and `provider.compute_output_token_budget(...)`, and invoke `provider.generate_structured(..., schema=SpecialistDraftOutput)` (`src/extraction/llm.py`). During offline unit tests, developers pass a deterministic `transport` callable into `OpenAICompatibleLLMProvider` without any running Qwen server.

### 3.7 `SpecialistDraftOutput` Validation (Implemented)
`validate_agent_output(agent_input, draft_or_result)` (`src/agents/output_validator.py`) treats all LLM outputs as **untrusted drafts** and checks:
- **Referential Containment:** Cited `evidence_ids`, `chunk_ids`, and `claim_ids` must belong strictly to model-visible retained sets (`ev_by_id` uses `retained_evidence_ids` with **zero fallback** to unretained `agent_input.evidence`, verified in R5.2-F; chunk fallback strictly uses `model_visible_chunk_ids`).
- **Claim-Specific Polarity Alignment:** `AFFIRMATIVE_GROUNDED` / `QUALIFIED_OBSERVATION` cannot affirm `CONTRADICTS` claims without valid supporting links; `NEGATIVE_REFUTATION` requires `CONTRADICTS` links.
- **Financial & Policy Guardrails:** `FinancialAssertionStatus.VERIFIED_APPROVED` rejects bare `FUNDS` edges or negated/hypothetical approval text; `PolicyAssertionStatus.VERIFIED_COMPLIANT` rejects bare `REGULATES`/`APPLIES_TO` edges without clause-level compliance verification.
- **Eligibility Ceiling & Free-Text Integrity:** Never promotes `QUALIFIED_SYNTHESIS_ONLY` to `GROUNDED_SYNTHESIS`, downgrades if all findings/recommendations are rejected (`-> INSUFFICIENT_EVIDENCE`), and **replaces untrusted LLM `summary` text** whenever any finding/recommendation is rejected or status is downgraded.

### 3.8 `CanonicalAgentOutput` Production (Implemented)
Validation returns an immutable `CanonicalAgentOutput` (`r4.2_canonical_agent_output_v1`) carrying `response_status`, `findings`, `recommendations`, `qualifications`, `information_gaps`, `conflicts`, `uncalibrated_confidence` (`is_calibrated_probability=False`), `validation_metadata` (including `semantic_entailment_verified=False`, `symbolic_verification_completed=False`, `domain_validated=False`, `constructed_via_validator=True`), and `operational_limitations`.  
*(Note: The legacy dataclasses `AgentResult` and `Recommendation` in `src/models/agent.py` are older Stage 1–5 compatibility stubs and do not enforce R4.2 provenance/honesty invariants — new R6/Stage 9/10 development targets `CanonicalAgentOutput`.)*

### 3.9 Downstream Consumption: Debate (Stage 11), Mediator (Stage 12), Symbolic Verifier (Stage 13) — NOT Implemented
Future stages will consume verified `CanonicalAgentOutput` objects as follows:
- **Stage 11 (Multi-Agent Debate):** Compares outputs across specialists using `SPECIALIST_DEPENDENCIES` (`src/models/specialist_profiles.py`), enforcing `non_authoritative_trust_rule`: one specialist's finding never substitutes for missing GraphRAG source evidence in another specialist's reasoning.
- **Stage 12 (Decision Mediator):** Synthesizes cross-specialist findings, unresolved conflicts (`UNRESOLVED_CONFLICT`), and `information_gaps` into decision options without overriding specialist abstentions or fabricated-metric blocks.
- **Stage 13 (Symbolic Verification):** Runs formal rule/constraint checks (e.g., deterministic arithmetic, spatial/regulatory invariants) before setting `symbolic_verification_completed=True` or domain certification. **Do NOT implement symbolic verification inside R6 or Stage 9.**

---

## 4. Authoritative Project Roadmap

| Stage | Scope | Status at R6 Handover |
|---|---|---|
| **R1.1 – R5.3 + R5.2-F** | Provenance, fusion scoring, applicability sufficiency, DB lifecycle, ontology `r2.1`/`r2.2`, shared LLM provider `r3.1`, canonical contracts `r4.1`/`r4.2`/`r4.3`, captures `R5.1`, fixtures `R5.2`, live scoped pilot verification `R5.2-V`, dependency/env audit `R5.3`, final L01..L05 fixes `R5.2-F` | **COMPLETED** (within offline + scoped read-only pilot bounds; `R6` closes handover) |
| **Stage 8.2** | Document ingestion API completion (where still pending) & representative Kochi corpus preparation/ingestion (`ISS-003`) | Pending |
| **Stage 9** | Reusable agent execution foundation (11-step prompt/token-budget/provider/validator wrapper) | **Next immediate engineering stage** |
| **Stage 10** | Five specialist agents (`risk_analysis`, `infrastructure_planning`, `budget_prioritization`, `policy_compliance`, `mitigation_preparedness`) + deterministic financial arithmetic + live Qwen evaluation | Future (depends on Stage 9; live eval depends on `ISS-004`) |
| **Stage 11** | Multi-agent debate & cross-specialist contradiction challenge | Future |
| **Stage 12** | Decision Mediator synthesis layer | Future |
| **Stage 13** | Symbolic verification engine (neuro-symbolic rule verification) | Future (**must remain separate from R6/Stage 9**) |
| **Stage 14** | Complete API + UI + end-to-end backend/frontend integration | Future |
| **Stage 15** | Functional, ablation, and scientific evaluation (`KB-0..KB-7` / Kochi corpus) | Future |
| **Stage 16+** | Advanced technology enhancements & `PERF-1` scaling optimizations | Future |
