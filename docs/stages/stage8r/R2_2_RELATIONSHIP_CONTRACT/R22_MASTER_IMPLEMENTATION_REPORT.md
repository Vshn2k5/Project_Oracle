# R2.2 Master Implementation Report — ISS-009 Relationship Contract Synchronization

- **Work Package:** Project Oracle — Rectification R2.2 (`ISS-009`)
- **Contract Identifier:** `r2.2_canonical_relationship_contract_v1`
- **Entity Vocabulary Baseline:** `r2.1_canonical_entity_vocabulary_v1`
- **Prompt Fingerprint:** `oracle-flood-extraction-v3.1@8ce08aade6bbc63f` (`oracle-flood-extraction-v3.1`)
- **Pipeline / Cache Versions:** `stage5.1-pipeline-1.3`, `EXTRACTION_RELATIONSHIP_CONTRACT_VERSION = "r2.2_canonical_relationship_contract_v1"`
- **Live AuraDB Instance (`d6cee752`):** Unmutated (`32` nodes, `48` relationships, `17` indexes)

## 1. Executive Summary

R2.2 synchronizes the Project Oracle relationship contract across domain dataclasses, ontology specifications, extraction prompts, persistent extraction cache versioning, direct and batch Neo4j repository persistence, document ingestion orchestrators, hybrid GraphRAG context construction, and evidence-coverage assessment—plus resolves the bounded R2.1 prerequisite items (`P1`–`P4`).

All local contract enforcement, unit/offline tests (`613` offline tests including `25` new R2.2 test functions), frontend type/unit checks (`16` Node tests + `tsc --noEmit`), read-only AuraDB integration tests (`5` passed, `13` mutating integration tests withheld), and isolated surgical rollback verification (`rollback_r2_2.patch` restoring bit-exact SHA-256 hashes across `11` tracked source paths) passed. Operational live-graph migration (adding edge `polarity` metadata onto historical `SUPPORTED_BY` edges or activating deferred entity labels) and live remote Qwen LLM inference extraction remain explicitly **pending** and were not executed.

## 2. Bounded R2.1 Prerequisites (`P1`–`P4`)

1. **P1 (Entity-Specific Watercourse Clause Association & Proximity Guards — Fixed in `src/extraction/ontology.py`):**
   - `_NAMED_WATERCOURSE_MENTION_RE` now requires proper capitalization or alphanumeric identifier tokens so ordinary passive/participial phrases (e.g., `"stormwater canal expanded..."`) are never misclassified as sibling named canals.
   - `_extract_target_watercourse_clauses()` splits coordinated clauses across `"and <subject> <verb>"` and isolates the syntactic span owned by the target canal (`_isolate_target_span_around_other_watercourses()`).
   - `_has_affirmative_observed_cue()` ignores adjacent structural nouns (`culvert`, `sluice`, `bund`, `outfall`, `retaining wall`, `embankment`, `pumping`) introduced by spatial proximity prepositions (`beside`, `near`, `adjacent to`, etc.).
   - Result: All three reproduced `P1` leakage sentences classify `Canal A` as `ambiguous_watercourse` (`requires_review=True`), while positive controls remain `engineered_infrastructure` (`requires_review=False`).
2. **P2 (Partial Persistence Isolation — Verified in `src/extraction/pipeline.py` & `src/ingestion/controlled.py`):**
   - When an entity endpoint (e.g., `KSDMA` coerced as `Policy`) is quarantined, dependent relationships and claims are quarantined and rejected from the accepted bundle, and `QualityGateDecision.safe_for_persistence` is `False`, preventing `ControlledIngestionService` from writing partial chunks to Neo4j.
3. **P3 (Unknown-Page Sentinel `-1` vs `0` — Fixed in `src/knowledge_graph/repository.py`):**
   - `ResultFusionEngine` intentionally quarantines malformed `page_number=-1` retrieval inputs and emits `0` when persisted `page` is `None`.
   - `KnowledgeGraphRepository.upsert_chunk()` and `batch_upsert_chunks()` now normalize `page == -1` to `None` before Neo4j writes while keeping `_validate_page_number()` strict against invalid non-positive runtime retrieval inputs.
4. **P4 (Model-Layer Relationship Validation — Fixed in `src/models/knowledge_graph.py`):**
   - Added `CANONICAL_DOMAIN_RELATIONSHIP_TYPES`, `CANONICAL_PROVENANCE_RELATIONSHIP_TYPES`, `CANONICAL_RELATIONSHIP_TYPES`, and `SUPPORTED_BY_POLARITY_VALUES`.
   - `ExtractedRelationship.__post_init__` rejects non-canonical types (such as `"ALLOCATES"`), empty endpoints, self-loops, and missing `source_chunk_id`.
   - `Evidence.supports` expanded to `bool | None = True` to represent tri-state and un-disambiguated legacy stances without falsifying polarity.

## 3. Core R2.2 Synchronizations

- **ALLOCATES vs FUNDS Resolution:** Direct `LINK_BUDGET_PROJECT` / `link_budget_to_project()` and batch `batch_link_relationships()` now write canonical `FUNDS` exclusively; `batch_link_relationships("ALLOCATES", ...)` raises `ValueError`; `find_relationships()` retains read-only compatibility for legacy `ALLOCATES` edges on un-migrated graphs (`LEGACY_RELATIONSHIP_TYPES`).
- **Directionality & Endpoint Guards:** `RELATIONSHIP_DEFINITIONS`, `resolve_relationship_type()`, and `check_relationship_ontology_compatibility()` distinguish canonical domain links, canonical provenance links, retired legacy aliases (`ALLOCATES`), case/delimiter variants, malformed inputs, self-loops (`UNSUPPORTED_SELF_RELATION`), reversed directions (`REVERSED_RELATIONSHIP_DIRECTION`), and speculative funding (`UNCONFIRMED_FUNDING_COMMITMENT`).
- **Claim-Specific `SUPPORTED_BY` Evidence Polarity:**
  - `repository.py`, `orchestrator.py`, and `controlled.py` persist per-claim `supports` and `polarity` (`supports`, `contradicts`, `uncertain`, `missing`) on `(Claim)-[r:SUPPORTED_BY]->(Evidence)`.
  - `ContextBuilder` removes `supports` from `_evidence_content_signature()`, extracts `sb.supports` and `sb.polarity`, exposes per-claim `evidence_links` / `evidence_polarities` on claims and `claim_links` / `claim_polarities` on evidence, preserves shared passages across opposing claims, preserves single-claim fallback, and conservatively downgrades un-disambiguated shared multi-claim legacy Booleans to `uncertain` (`supports=None`) with explicit warnings.
  - `assess_evidence_coverage()` inspects both node-level booleans and per-claim edge polarities when flagging `conflicting_evidence_polarity`.
- **Prompt & Cache Alignment:** `_NORMAL_RELS_LINE` and `_COMPACT_RELS_LINE` in `src/extraction/prompts.py` are programmatically derived from `RELATIONSHIP_TYPES` + `RELATIONSHIP_COMPATIBILITY_MATRIX` (maintaining compact/normal ratio `0.3532 < 0.65`). `EXTRACTION_ONTOLOGY_VERSION` remains `VOCABULARY_CONTRACT_VERSION` for R2.1 backwards compatibility while `ExtractionCacheIdentity` incorporates `EXTRACTION_RELATIONSHIP_CONTRACT_VERSION`, updated `PROMPT_FINGERPRINT`, and `EXTRACTION_PIPELINE_VERSION = "stage5.1-pipeline-1.3"`.
