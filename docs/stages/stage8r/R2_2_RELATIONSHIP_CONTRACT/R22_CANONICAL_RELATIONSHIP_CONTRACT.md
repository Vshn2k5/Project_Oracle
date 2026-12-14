# R2.2 Canonical Relationship Contract

- **Contract Version:** `r2.2_canonical_relationship_contract_v1`
- **Authoritative Sources:** `src/models/knowledge_graph.py`, `src/extraction/ontology.py`, `src/extraction/schemas.py`, `src/knowledge_graph/repository.py`, `frontend/src/types/graph.ts`

## 1. Canonical Domain Relationships (8 Active Types)

| Relationship | Allowed `(Source -> Target)` Signatures | Directionality & Semantic Rule | Edge Properties |
|---|---|---|---|
| `HAS_RISK` | `(Zone -> Risk)` | Directed from spatial `Zone` to standing/projected `Risk`. Never reverse. | `description`, `source_chunk_id` |
| `AFFECTS` | `(Risk -> Infrastructure)` | Directed from flood `Risk` to threatened built `Infrastructure`. | `description`, `source_chunk_id` |
| `REQUIRES` | `(Infrastructure -> Mitigation)`, `(Policy -> Mitigation)` | Engineering requirement or statutory mandate for a mitigation action. | `description`, `source_chunk_id` |
| `FUNDS` | `(Budget -> Mitigation)`, `(Budget -> Project)` | Unifies legacy `ALLOCATES`. Permitted ONLY for explicitly approved/allocated/sanctioned commitments—never proposed/estimated amounts. | `description`, `source_chunk_id`, `financial_period`, `financial_periods` |
| `LOCATED_IN` | `(Project -> Zone)`, `(Infrastructure -> Zone)`, `(Mitigation -> Zone)`, `(Zone -> Zone)` | Spatial containment/jurisdiction. Self-loops (`Z1 -> Z1`) forbidden. | `description`, `source_chunk_id` |
| `ADDRESSES` | `(Project -> Risk)`, `(Mitigation -> Risk)` | Links an intervention to the hazard it mitigates. | `description`, `source_chunk_id` |
| `REGULATES` | `(Policy -> Infrastructure)`, `(Policy -> Zone)` | Binding statutory/zoning control; never implies verified runtime compliance. | `description`, `source_chunk_id` |
| `APPLIES_TO` | `(Policy -> Project)`, `(Policy -> Zone)`, `(Policy -> Infrastructure)`, `(Policy -> Mitigation)` | Policy applicability scope; applicability does not entail factual compliance. | `description`, `source_chunk_id` |

## 2. Canonical Provenance Relationships (5 Active Types)

| Relationship | Allowed `(Source -> Target)` | Semantic Role & Persistence Guard |
|---|---|---|
| `CONTAINS` | `(Document -> Chunk)` | Structural chunking ancestry. |
| `MENTIONS` | `(Chunk -> Canonical Domain Entity)` | Grounds extracted entity occurrence in source chunk. |
| `ABOUT` | `(Claim -> Canonical Domain Entity)` | Associates factual proposition with its subject entity. |
| `SUPPORTED_BY` | `(Claim -> Evidence)` | Carries claim-specific `supports` (`True\|False\|None`) and `polarity` (`supports\|contradicts\|uncertain\|missing`). |
| `DERIVED_FROM` | `(Evidence -> Chunk)` | Anchors verbatim evidence quotation back to persisted source chunk. |

## 3. Retired Legacy Write Aliases & Boundary Enforcement

- **`ALLOCATES`:** Retired for all new extraction schemas (`ExtractedRelationshipSchema`), domain dataclasses (`ExtractedRelationship`), direct Neo4j writes (`LINK_BUDGET_PROJECT` / `link_budget_to_project()` -> `FUNDS`), and `batch_link_relationships()` (`ValueError`). Preserved **strictly read-only** in `KnowledgeGraphRepository.find_relationships()` (`LEGACY_RELATIONSHIP_TYPES`) so pre-migration graphs remain queryable without hidden writes.
- **No Premature Domain Expansion:** Causal (`CAUSES`, `CONTRIBUTES_TO`) and deferred entity relations (`Organization`, `NaturalFeature`, `WeatherEvent`) remain documented in `DEFERRED_ENTITY_RELATIONSHIP_SPECS` and excluded from `RELATIONSHIP_TYPES` and dynamic Cypher writes.
