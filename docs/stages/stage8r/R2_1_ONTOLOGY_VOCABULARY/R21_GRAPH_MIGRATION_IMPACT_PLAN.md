# Project Oracle — Operational Graph Migration Impact Plan (R2.1)

> **IMPORTANT:** This is a read-only planning document prepared under R2.1 Phase I. **ZERO operational database writes, constraint changes, index changes, or schema initializations were executed during R2.1.**

---

## 1. Current Operational Neo4j AuraDB `d6cee752` Snapshot (Verified Read-Only)

- **Database:** `d6cee752`
- **Total Nodes:** `32` (`Document: 1`, `Chunk: 3`, `Claim: 6`, `Evidence: 6`, `Infrastructure: 8`, `Zone: 4`, `Risk: 2`, `Mitigation: 1`, `Policy: 1`, `Budget: 0`, `Project: 0`)
- **Total Relationships:** `48`
- **Indexes:** `17` (including `chunk_embedding` vector index `384-dim cosine ONLINE`, `chunk_text_index` full-text index `ONLINE`, and 11 uniqueness constraints for 7 domain + 4 provenance labels).

---

## 2. Migration Impact of R2.1 Completed Changes

**Impact on existing AuraDB `d6cee752` records: ZERO breaking changes.**
- All 32 existing nodes (`Floods.pdf` chunks, entities `storm drains`, `roads`, `flash floods`, `flood insurance policy`, `flood-prone community`, etc.) use valid canonical labels among the 7 active domain + 4 provenance types.
- No existing persisted node in `d6cee752` contains `KSDMA`, `NDMA`, `DDMA`, or `Chilavannoor Lake`.
- Canonical IDs (`ENT-{sha256[:12]}`) for all 7 active domain types remain byte-for-byte unchanged (`ONT-T16`), so zero existing relationships or `(Claim)-[:ABOUT]->(Entity)` / `(Chunk)-[:MENTIONS]->(Entity)` links break.

---

## 3. Future Migration Prerequisites for Deferred Categories (`Organization`, `NaturalFeature`, `WeatherEvent`)

When authorized **after R2.2 relationship contract completion**, activating each deferred category requires:

### 3.1 Schema & Constraint Additions (`src/knowledge_graph/schema.py` — NOT executed in R2.1)
1. `CREATE CONSTRAINT organization_id_unique IF NOT EXISTS FOR (n:Organization) REQUIRE n.id IS UNIQUE`
2. `CREATE CONSTRAINT naturalfeature_id_unique IF NOT EXISTS FOR (n:NaturalFeature) REQUIRE n.id IS UNIQUE`
3. `CREATE CONSTRAINT weatherevent_id_unique IF NOT EXISTS FOR (n:WeatherEvent) REQUIRE n.id IS UNIQUE`
4. Update `tests/test_schema.py::test_total_count` and expected constraint sets alongside schema activation.

### 3.2 Historical Record Audit & Reclassification (Pre-Write Check)
Before ingesting expanded Kochi corpora into operational AuraDB:
- Run a read-only Cypher audit across `:Policy`, `:Infrastructure`, `:Zone`, and `:Risk` nodes matching `_ORGANIZATION_PATTERN`, `_WATERBODY_NATURAL_STRICT_PATTERN`, or `_NAMED_MET_EVENT_PATTERN`/`_DATED_OR_MONTH_EVENT_PATTERN` to confirm whether any pre-R2.1 external ingestion caches or JSON extractions (`ORACLE-Dataset/12_extraction_cache/` or future batches) contain mislabeled records.
- Do NOT auto-mutate labels in place without explicit batch provenance tracking; prefer re-extraction or reviewed migration Cypher scripts using backup exports.

### 3.3 Persistence, Retrieval & API Synchronization Prerequisites
- Add `MERGE_ORGANIZATION`, `MERGE_NATURAL_FEATURE`, `MERGE_WEATHER_EVENT` and corresponding `BATCH_MERGE_ENTITY_QUERIES` + `_normalize_entity_item` handlers in `src/knowledge_graph/repository.py`.
- Because `repository.py`, `capacity.py`, `controlled.py`, `entity_resolver.py`, and `graph_retriever.py` now read `ENTITY_TYPES` / `ALL_NODE_LABELS` dynamically from `src/extraction/ontology.py`, flipping a category from `DEFERRED_ENTITY_TYPES` to active automatically updates read queries—ONLY after schema constraints, relationship signatures (R2.2), extraction schemas (`schemas.py` `Literal`), and frontend badge mappings (`entityTypeConfig.ts`, `graph.ts`) are aligned.

### 3.4 Migration Validation & Rollback Strategy
1. Capture pre-migration full read-only JSON export (`nodes`, `relationships`, `constraints`, `indexes`).
2. Apply additive constraints cleanly via `apply_schema` with `IF NOT EXISTS` and verify `ONLINE` state.
3. Validate capacity budget against AuraDB Free limits (`200k` nodes / `400k` rels) via `AuraDBCapacityGuard` before ingesting expanded batches.
4. Rollback strategy: detach/delete newly added migration-tagged nodes (`source_migration_batch`) or drop newly added empty constraints while preserving pre-migration `Document`/`Chunk`/`Claim`/`Evidence` nodes untouched.
