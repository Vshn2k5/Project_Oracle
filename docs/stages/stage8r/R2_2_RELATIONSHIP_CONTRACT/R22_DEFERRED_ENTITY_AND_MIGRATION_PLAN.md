# R2.2 Deferred Entity Relationships and Operational Migration-Impact Plan

**Status:** Planning & specification artifact only. **No Neo4j schema mutations, data backfills, or deferred label activations were executed in R2.2.**

## 1. Proposed Relationships for Deferred Entities (Inactive Outside Active 7-Type Graph)

Captured formally in `src/extraction/ontology.py` (`DEFERRED_ENTITY_RELATIONSHIP_SPECS`) pending future R3 schema approval:

- **`Organization`:** `OWNS(Organization->Infrastructure)`, `ISSUES(Organization->Policy)`, `APPROVES(Organization->Project|Budget)`, `FUNDS(Organization|Budget->Project|Mitigation)`, `IMPLEMENTS(Organization->Mitigation|Project)`, `COORDINATES(Organization->Zone|Mitigation)`.
- **`NaturalFeature`:** `LOCATED_IN(NaturalFeature->Zone)`, `AFFECTS(Risk->NaturalFeature)`, `DRAINS_INTO(Infrastructure|Zone->NaturalFeature)`, `REGULATES(Policy->NaturalFeature)`.
- **`WeatherEvent`:** `OCCURRED_IN(WeatherEvent->Zone)`, `CAUSES(WeatherEvent->Risk)`, `TRIGGERED_IMPACT_ON(WeatherEvent->Infrastructure)`.

## 2. Operational Neo4j AuraDB Migration-Impact Assessment (Pending Future Stage)

1. **Current Live Graph (`d6cee752`):** Contains `32` nodes, `48` relationships (`ABOUT: 6`, `AFFECTS: 2`, `CONTAINS: 3`, `DERIVED_FROM: 6`, `HAS_RISK: 3`, `MENTIONS: 22`, `SUPPORTED_BY: 6`), `17` indexes. Contains `0` active `ALLOCATES` edges today, though historical/external exports or legacy fixtures could hold them.
2. **Legacy `ALLOCATES` -> Canonical `FUNDS` Migration:** If migrating a graph containing `(b:Budget)-[r:ALLOCATES]->(p:Project)`, copy properties (`description`, `source_chunk_id`, `source_chunk_ids`, `financial_period`) onto `MERGE (b)-[r2:FUNDS]->(p)`, verify edge counts match before deleting legacy `:ALLOCATES`.
3. **Claim-Specific `SUPPORTED_BY` Polarity Backfill:** Existing live `SUPPORTED_BY` edges lack `r.supports` / `r.polarity` properties. For single-claim `Evidence` nodes, backfill `sb.supports = ev.supports` and `sb.polarity = CASE WHEN ev.supports=true THEN 'supports' WHEN ev.supports=false THEN 'contradicts' ELSE 'uncertain' END`. For any shared multi-claim `Evidence`, keep `sb.polarity = 'uncertain'` and `sb.supports = null` until human or verified-LLM claim-pair adjudication completes.
4. **Relationship Identity & `FUNDS` Periods:** Legacy multi-period `Budget -> Project` merges aggregate `financial_periods` on a single `:FUNDS` edge rather than splitting physical edges when Cypher `MERGE` keys omit `financial_period`. Future constraint/key design should decide whether distinct fiscal periods require composite edge keys or temporal `BudgetAllocation` nodes.
5. **Deferred Entity Constraints & Reprocessing:** Before activating `Organization`, `NaturalFeature`, or `WeatherEvent`:
   - Add Neo4j uniqueness constraints (`organization_id_unique`, `natural_feature_id_unique`, `weather_event_id_unique`).
   - Update `CANONICAL_DOMAIN_ENTITY_TYPES`, Pydantic `ExtractedEntitySchema.entity_type`, `KnowledgeGraphRepository`, `GraphReadService` label allowlists, and `frontend/src/types/graph.ts`.
   - Reprocess historical extractions (`PersistentExtractionCache` automatically misses due to bumped `EXTRACTION_ONTOLOGY_VERSION`, `EXTRACTION_RELATIONSHIP_CONTRACT_VERSION`, `PROMPT_FINGERPRINT`, and `EXTRACTION_PIPELINE_VERSION`).
6. **Migration Ordering & Safety Gate:** Back up / snapshot graph -> apply additive constraints -> dry-run read/count audit -> backfill `SUPPORTED_BY` polarities -> backfill `ALLOCATES -> FUNDS` -> run read-only GraphRAG verification -> keep pre-migration Cypher restore scripts ready for rollback.
