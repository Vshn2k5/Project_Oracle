# Project Oracle — Rectification R2.1 Master Implementation Report
## Ontology Vocabulary Audit, Synchronization, and Controlled Entity-Type Enhancement

- **Date:** 2026-12-11
- **Repository:** `D:\Project_new\Project` (`branch: main`, `HEAD: 2cf8ebe187634cade2614a403815c6330c2f9ee6`)
- **Vocabulary Contract Version:** `r2.1_canonical_entity_vocabulary_v1`
- **Closure Status:** **CLOSED — VERIFIED FOR LOCAL VOCABULARY SYNCHRONIZATION & BOUNDARY HARDENING (OPERATIONAL ACTIVATION OF `Organization` / `NaturalFeature` / `WeatherEvent` DEFERRED PENDING R2.2 RELATIONSHIPS AND AUTHORIZED NEO4J MIGRATION; LIVE LLM VALIDATION PENDING)**

---

## 1. Executive Summary

Rectification R2.1 audited the Project Oracle entity-type vocabulary end-to-end across extraction prompts, structured Pydantic schemas, ontology rules, canonicalization, domain dataclasses, Neo4j persistence/capacity queries, GraphRAG retrieval/applicability, FastAPI serialization, and TypeScript frontend types.

**Key Outcomes:**
1. **Single Authoritative Vocabulary Source of Truth:** Synchronized all active entity and provenance node labels (`ENTITY_TYPES` = 7 domain types; `PROVENANCE_ENTITY_TYPES` = 4 provenance types; `ALL_NODE_LABELS` = 11 labels) from zero-dependency base definitions in `src/models/knowledge_graph.py` through `src/extraction/ontology.py` into `schemas.py`, `prompts.py`, `llm.py`, `canonical.py`, `repository.py`, `capacity.py`, `controlled.py`, `entity_resolver.py`, `graph_retriever.py`, and frontend TypeScript contracts (`graph.ts`, `documents.ts`, `adapters.ts`).
2. **Resolved Critical Cross-Category Alias & Validation Conflations:**
   - Removed erroneous `canonical.py` alias mappings that persisted government organizations (`KSDMA`, `NDMA`, `Ernakulam DDMA`) as `Policy` nodes and merged natural `Chilavannoor Lake` into engineered `Chilavannoor Canal`.
   - Removed `"kochi municipal corporation"` from geographic `_JURISDICTION_SYNONYMS["kochi"]` and guarded institutional modifiers in `_normalize_jurisdiction` so a municipal corporation is never equated with the spatial city `Zone`.
   - Expanded ontology validation in `check_entity_ontology_compatibility()` across all 7 active domain types (blocking organizations forced into `Policy`/`Mitigation`/`Project`/`Zone`/`Infrastructure`/`Budget`, natural waterbodies forced into `Infrastructure`, and dated/named `WeatherEvent` episodes forced into `Risk`, while preserving instrument heads like `Municipal Floodplain Zoning Policy` and general/hypothetical risks like `monsoon flooding` and `projected 2050 sea-level rise flood risk`).
   - Added source-aware `assess_watercourse_classification()` and pipeline warning emission (`AMBIGUOUS_WATERCOURSE_CLASSIFICATION`) so ambiguous canals preserve epistemic uncertainty without blindly coercing into engineered or natural classes.
   - Enforced domain-vs-provenance label boundaries on `Entity.__post_init__()` and `CanonicalEntityResolver.resolve()`.
3. **Formalized Deferred Operational Extensions (Alternative D):** Documented `Organization` (with `Agency`/`Authority`/`Department`/`MunicipalCorporation` modeled as `organization_role` subtypes), `NaturalFeature`, and `WeatherEvent` in `DEFERRED_ENTITY_TYPES` without prematurely activating them in `ExtractedEntitySchema` or `KnowledgeGraphRepository` ahead of R2.2 relationship expansion and authorized Neo4j migration.

---

## 2. Confirmed Baseline Defects Addressed in R2.1

| Defect ID | Severity | Pre-R2.1 Finding | R2.1 Resolution |
|---|---|---|---|
| **VOC-01** | High | `canonical.py` mapped `("Policy", "ksdma")`, `("Policy", "ndma")`, `("Policy", "ernakulam ddma")` into `Policy` nodes and `("Infrastructure", "chilavannoor lake")` into `chilavannoor canal`. | Removed all 6 invalid alias entries; enforced canonical domain label validation in `CanonicalEntityResolver.resolve()`. |
| **VOC-02** | High | `ontology.py` only blocked `_ORGANIZATION_PATTERN` on `("Infrastructure", "Zone", "Risk", "Budget")`, silently accepting organizations (`KSDMA`, `Kochi Municipal Corporation`) as `Policy`, `Mitigation`, or `Project`. | Enforced `_ORGANIZATION_PATTERN` across all 7 active domain types while exempting explicit policy/project/mitigation/budget instrument heads (e.g., `Municipal Floodplain Zoning Policy`). |
| **VOC-03** | Medium | `_NATURAL_OR_WEATHER_PATTERN` omitted `lake`, `wetland`, `backwater`, `estuary`, `lagoon`, `cyclone`, `cloudburst`; `_INFRASTRUCTURE_EXEMPT_PATTERN` unconditionally exempted every `canal`/`channel`. | Added strict natural waterbody detection, dated/named `WeatherEvent` detection (`classify_hazard_vs_event`), and evidence-aware `assess_watercourse_classification()`. |
| **VOC-04** | Medium | `_JURISDICTION_SYNONYMS["kochi"]` included `"kochi municipal corporation"`, collapsing institutional and spatial city scopes. | Removed corporate literal and added `_INSTITUTIONAL_JURISDICTION_RE` guard. |
| **VOC-05** | Medium | `Entity` dataclass accepted provenance labels (`Claim`, `Document`), deferred labels, unknown strings, and malformed values without validation. | Added `__post_init__` domain label enforcement in `src/models/knowledge_graph.py`. |
| **VOC-06** | Medium | Hardcoded copies of the 7/11 node label sets existed in `llm.py`, `schemas.py`, `prompts.py`, `repository.py`, `capacity.py`, `controlled.py`, `entity_resolver.py`, `graph_retriever.py`, `frontend/src/types/documents.ts`, and `frontend/src/services/api/adapters.ts`. | Synchronized Python modules to `src/models/knowledge_graph.py` / `src/extraction/ontology.py` (with import-time Pydantic assertion in `schemas.py`) and synchronized frontend `documents.ts` / `adapters.ts` to `graph.ts`. |

---

## 3. Modified & Added Files

- **Modified Backend Source (12 files):** `src/models/knowledge_graph.py`, `src/extraction/ontology.py`, `src/extraction/schemas.py`, `src/extraction/prompts.py`, `src/extraction/llm.py`, `src/extraction/pipeline.py`, `src/knowledge_graph/canonical.py`, `src/knowledge_graph/repository.py`, `src/knowledge_graph/capacity.py`, `src/ingestion/controlled.py`, `src/retrieval/entity_resolver.py`, `src/retrieval/graph_retriever.py`.
- **Modified Frontend Source (2 files):** `frontend/src/types/documents.ts`, `frontend/src/services/api/adapters.ts`.
- **Added Test Suite (1 file):** `tests/test_r2_1_ontology_vocabulary.py` (33 test cases covering `ONT-T01`–`ONT-T28`; `ONT-T29`–`ONT-T34` covered via regression/DB/rollback verifications).

---

## 4. Explicit Limitations & Pending Work

1. **Relationship Semantics Untouched (R2.2 Scope):** `RELATIONSHIP_TYPES`, `RELATIONSHIP_COMPATIBILITY_MATRIX`, and `repository.py` `ALLOCATES` vs `FUNDS` mismatch remain intentionally unchanged in R2.1 and are documented in `R21_R2_2_RELATIONSHIP_DEPENDENCY_REPORT.md`.
2. **Operational Neo4j Unchanged:** Zero schema statements or node/relationship writes were executed. Live AuraDB `d6cee752` remains invariant (`32` nodes, `48` relationships, `17` indexes).
3. **Live LLM Inference Still Pending (`ISS-004`):** Prompt/schema/validator synchronization and fixture tests verify local contract and deterministic gate behavior only; empirical accuracy of Qwen3.5-9B-AWQ on the 7 active (or future deferred) entity categories remains pending live evaluation.
4. **Domain-Pack Generalization (`ISS-008`):** Flood-domain ontology remains fixed for Urban Flood Preparedness rather than dynamically swapped via a DomainPack loader.
