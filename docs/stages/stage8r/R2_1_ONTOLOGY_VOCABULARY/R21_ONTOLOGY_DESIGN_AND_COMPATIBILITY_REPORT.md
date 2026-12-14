# Project Oracle — Ontology Design, Alternatives Analysis, and Compatibility Report (R2.1)

## 1. Alternatives Comparison Matrix (Phase D)

| Candidate Concept / Issue | Alt A: Preserve Existing Only | Alt B: Immediate Full Schema + Extraction Activation | Alt C: Properties / Roles on Existing Types | Alt D: Defer Operational Activation + Enforce Boundary Hardening Now | **Selected Decision & Justification** |
|---|---|---|---|---|---|
| **7 Canonical Domain Types** (`Zone`, `Risk`, `Infrastructure`, `Mitigation`, `Budget`, `Policy`, `Project`) | Synchronized across all backend + frontend consumers | N/A | N/A | N/A | **Synchronized Existing 7 Types (Alt A + Cross-Layer Sync):** Backed by all 11 Neo4j constraints, repository batch queries, retrieval Cypher, API DTOs, and UI badges. |
| **Organization vs Agency / Authority / Municipal Corp** | Leave `KSDMA` / `NDMA` / `DDMA` under `Policy` (FAILS semantic correctness) | Add `:Organization` immediately (VIOLATES R2.1 no-DB-migration & no-R2.2-relationship constraints) | Add `organization_role` on `:Policy`/`:Zone` (FAILS semantic integrity: Kochi Municipal Corp is neither a Policy nor a Zone) | Model `Organization` formally in `DEFERRED_ENTITY_TYPES` (subtypes via `organization_role`, rejecting separate `Agency` top-level type), clean `canonical.py` & `_JURISDICTION_SYNONYMS`, block coercion across all 7 active types | **Alternative D + Boundary Hardening:** Preserves DB & R2.2 boundaries while immediately stopping misclassifications (`KSDMA as Policy`, `Kochi Corp == Kochi`). |
| **NaturalFeature** (Rivers, Lakes, Wetlands, Natural Watercourses vs Canals) | Leave `Chilavannoor Lake -> Chilavannoor Canal` & allow any `canal` (FAILS) | Add `:NaturalFeature` immediately (VIOLATES R2.1 no-migration & R2.2 relationship constraints) | Force lakes/rivers into `Infrastructure` or `Zone` (semantic error) | Model `NaturalFeature` formally in `DEFERRED_ENTITY_TYPES`; fix `Chilavannoor Lake` conflation; add strict natural waterbody rejection + `assess_watercourse_classification()` preserving uncertainty for ambiguous canals | **Alternative D + Watercourse Disambiguation:** Stops natural feature absorption into `Infrastructure` while handling hybrid/ambiguous canals conservatively. |
| **WeatherEvent** (Observed Rainfall Episodes / Cyclones vs General `Risk`) | Allow `"Cyclone Ockhi 2017"` and `"August 2018 rainfall event"` inside `Risk` (conflates episode with hazard type) | Add `:WeatherEvent` immediately (VIOLATES R2.1 temporal/schema/R2.2 constraints) | Tag `is_event` property on `Risk` (risks polluting hazard risk graph with single weather events) | Model `WeatherEvent` in `DEFERRED_ENTITY_TYPES`; add `classify_hazard_vs_event()` rejecting dated/named weather episodes from `Risk` while preserving general & projected/hypothetical flood risks | **Alternative D + Episode/Risk Separation:** Prevents conflating historical events with standing risks without premature label activation. |
| **Agency vs Organization Redundancy** | Dual `Organization` + `Agency` types | Add two top-level labels | Canonical `Organization` with `organization_role` attribute (`agency`, `authority`, `department`, `municipal_corporation`, `ministry`, `board`) | Combined into Alt D spec for `Organization` | **Alternative C/D Unified (`Organization` + `organization_role`):** Avoids redundant top-level categories. |

---

## 2. Backward Compatibility & Non-Breaking Guarantees

- **Existing Persisted Nodes Unaltered:** All existing valid entities using `Zone`, `Risk`, `Infrastructure`, `Mitigation`, `Budget`, `Policy`, `Project` produce **100% identical canonical `ENT-{sha256[:12]}` IDs** (verified by `test_ont_t16_entity_identity_stability_for_canonical_records` and `tests/test_foundational_storage_and_ingestion.py`).
- **Existing Fixtures Compatible:** Verified offline against all records in `flood_controlled_kg_seed.json`, `flood_extraction_reference.json`, and `flood_extraction_heldout.json` (zero false rejections of valid built assets, policies, budgets, zones, mitigations, projects, or general flood risks).
- **Frontend UI Preserved:** `frontend/src/types/documents.ts` introduces `DocumentEntityCategory = GraphDomainEntityType | LegacyPreviewEntityCategory`, making the canonical backend vocabulary primary while keeping existing mock preview fixtures compiling with zero TypeScript errors.
- **Relationship Matrix Untouched:** `RELATIONSHIP_TYPES` (8 domain types) and `RELATIONSHIP_COMPATIBILITY_MATRIX` remain completely intact for R2.2.

---

## 3. Extraction Prompt Size Impact (Measured via `inspect_prompt_construction`)

No external tokenizer or model was downloaded. Using existing `src.extraction.prompts.inspect_prompt_construction("Sample passage.", ...)`:

| Metric | Pre-R2.1 | Post-R2.1 | Delta | Threshold Check |
|---|---|---|---|---|
| `PROMPT_VERSION` | `oracle-flood-extraction-v3.1` | `oracle-flood-extraction-v3.1` | Unchanged | Satisfies `test_stage5_1` exact check |
| `system_chars` (Normal mode) | `2,152` chars | `2,568` chars | `+416` chars (`+19.3%`) | Well within 2048-token chunk budget |
| `system_chars` (Compact mode) | `897` chars | `901` chars | `+4` chars (`+0.4%`) | Minimal footprint preserved |
| `compact / normal` ratio | `0.4168` | `0.3509` | `-0.0659` | Strictly `< 0.65` (`test_stage5_1` invariant satisfied) |

---

## 4. Three-Level Extraction Verification Distinction (Mandatory Epistemic Honesty)

1. **Local Contract Correctness (VERIFIED IN R2.1):** `prompts.py`, `schemas.py`, `llm.py`, `ontology.py`, `canonical.py`, `pipeline.py`, `repository.py`, and retrieval/frontend layers share one synchronized active 7-type + 4-provenance vocabulary, with runtime drift assertions and deterministic validation/quarantine rules.
2. **Fixture-Based Extraction Compatibility (VERIFIED IN R2.1):** `_StubLLMProvider` and existing deterministic reference/heldout fixtures pass end-to-end quality gating, provenance linking, unknown-page preservation, and quarantine rules (`test_ont_t17`, `test_ont_t18`, `test_extraction_quality_gate.py`, `test_stage5_1_completeness_and_provenance.py`).
3. **Actual Live LLM Extraction Accuracy (PENDING — NOT TESTED IN R2.1):** Live Qwen3.5-9B-AWQ inference (`ISS-004`) remains offline/out of scope for R2.1. Passing deterministic fixture tests does NOT prove live LLM entity classification accuracy or recall on real Kochi documents.
