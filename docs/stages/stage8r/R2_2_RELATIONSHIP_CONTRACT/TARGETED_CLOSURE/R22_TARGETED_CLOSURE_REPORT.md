# R2.2 Targeted Relationship Closure Report (`R22-R01` through `R22-R06`)

- **Scope:** Focused hardening & verification of six residual findings following R2.2 (`ISS-009`).
- **Repository:** `D:\Project_new\Project`
- **Active Contracts Preserved:** `r2.2_canonical_relationship_contract_v1`, `r2.1_canonical_entity_vocabulary_v1`, `oracle-flood-extraction-v3.1@8ce08aade6bbc63f`, `stage5.1-pipeline-1.3`.
- **Live AuraDB Instance (`d6cee752`):** Unmutated (`32` nodes, `48` relationships, `17` indexes; `5/5` read-only tests passed; `13` mutating tests withheld).

## Summary Matrix

| Finding | Title | Closure Status | Blocking for R3.1 |
|---|---|---|---|
| **R22-R01** | Missing polarity must not silently imply support | **CLOSED — VERIFIED** | No |
| **R22-R02** | Canonical polarity normalization | **CLOSED — VERIFIED** | No |
| **R22-R03** | Enforce the relationship persistence boundary | **CLOSED — VERIFIED** | No (live DB schema/label constraints on legacy nodes still require offline-mode Cypher/ingest guarantees; zero bypasses locally) |
| **R22-R04** | Financial-period & conflict-preserving `SUPPORTED_BY` updates | **CLOSED — VERIFIED (with explicit multi-period edge limitation)** | No |
| **R22-R05** | Claim-specific and query-relevant conflict handling | **CLOSED — VERIFIED** | No |
| **R22-R06** | Cross-stage association referential integrity | **CLOSED — VERIFIED** | No |

---

## Detailed Finding-by-Finding Evidence

### 1. R22-R01 — Missing Polarity Must Not Silently Imply Support
- **Actual Reproduction & Observed Before Fix:** `KnowledgeGraphRepository._normalize_supported_by_stance()` returned `(True, 'supports')`, `Evidence("E1","C1","CHK1","txt").supports` defaulted to `True`, and `link_claim_to_evidence(claim_id="CL1", evidence_id="EV1")` wrote `supports=True, polarity='supports'`.
- **Expected Behavior:** Omitted/unstated evidence stance must persist conservatively as `supports=None, polarity='missing'` (never fabricating affirmative support), while explicit `True`/`False`/`uncertain` values remain intact.
- **Source Reference:** [knowledge_graph.py](file:///D:/Project_new/Project/src/models/knowledge_graph.py), [repository.py](file:///D:/Project_new/Project/src/knowledge_graph/repository.py), [orchestrator.py](file:///D:/Project_new/Project/src/ingestion/orchestrator.py), [controlled.py](file:///D:/Project_new/Project/src/ingestion/controlled.py).
- **Correction Implemented:** Changed `Evidence.supports` default to `None`; changed `_normalize_supported_by_stance()` and `link_claim_to_evidence()` defaults to `(None, "missing")`; normalized all `batch_link_relationships("SUPPORTED_BY")` entries through `_normalize_supported_by_stance()`; updated `orchestrator.py` and `controlled.py` to forward `"missing"` when `supports is None` (`ExtractionPipeline` continues to guarantee explicit `supports=True` only on verified verbatim extractions).
- **Regression Evidence:** `TestR22R01MissingPolarityDoesNotImplySupport` (`2/2` tests passed in `test_r2_2_targeted_closure.py`).

### 2. R22-R02 — Canonical Polarity Normalization
- **Actual Reproduction & Observed Before Fix:** `_normalize_stance()` returned `(False, 'uncertain')` for `(False, 'supports')` and coerced `(True, 'invented')` -> `(True, 'supports')` and `(False, 'invented')` -> `(False, 'contradicts')` by falling through to `isinstance(supports, bool)`.
- **Expected Behavior:** Strictly enforce `supports -> True`, `contradicts -> False`, `uncertain -> None`, `missing -> None`; degrade any malformed polarity, non-Boolean `supports`, or contradictory pair to `(None, 'uncertain')` without unsafe legacy fallback.
- **Source Reference:** `_stance_anomaly_reason()`, `_normalize_stance()`, and `build_context()` in [context_builder.py](file:///D:/Project_new/Project/src/retrieval/context_builder.py).
- **Correction Implemented:** Unified anomaly detection via `_stance_anomaly_reason()`; malformed/contradictory metadata short-circuits to `(None, 'uncertain')` immediately before Boolean fallback, appends a structured warning, and records the `evidence_id` in `shared_evidence_ambiguous_polarity_ids`. Explicit edge metadata (`missing`/`uncertain`/malformed) blocks unsafe node-level fallback.
- **Regression Evidence:** `TestR22R02CanonicalPolarityNormalization` (`19` parameterized + E2E tests passed).

### 3. R22-R03 — Relationship Persistence Boundary Enforcement
- **Actual Reproduction & Observed Before Fix:** `batch_link_relationships("HAS_RISK", ...)` matched `MATCH (source {id: ...}) MATCH (target {id: ...})` without Cypher node-label predicates, `LINK_CLAIM_ENTITY` lacked domain-label checks, domain batch writes allowed blank `description`, ID validation did not block ASCII control chars, and direct `link_budget_to_project()` lacked an approval-wording check when a quote was provided.
- **Expected Behavior:** Enforce endpoint node labels at Cypher level across all 13 canonical relationships, reject bad labels/directions/self-loops/control-char IDs/missing quotes/speculative funding before execution, keep `ALLOCATES` rejected on writes, and keep dynamic labels whitelisted.
- **Source Reference:** [repository.py](file:///D:/Project_new/Project/src/knowledge_graph/repository.py) (`_validate_id`, `_build_endpoint_label_where_clause`, `LINK_CLAIM_ENTITY`, `link_budget_to_project`, `batch_link_relationships`).
- **Correction & Honest Verification Limitation:** Recording-transaction offline tests prove exact parameterized Cypher label predicates (`WHERE (source:... AND target:...)`), `LINK_CLAIM_ENTITY` domain filter, and Python boundary rejections; actual live Neo4j transaction execution of rejected node-label mismatches remains unexecuted offline because mutating integration tests are intentionally withheld.
- **Regression Evidence:** `TestR22R03RelationshipPersistenceBoundary` (`2/2` tests covering all 13 relationships and negative controls).

### 4. R22-R04 — Financial-Period Preservation & Order-Independent `SUPPORTED_BY` Updates
- **Actual Reproduction & Observed Before Fix:** `batch_link_relationships("FUNDS", ...)` aggregated `financial_periods` onto one `FUNDS` edge while scalar `r.description` retained only the first period's description; `LINK_CLAIM_EVIDENCE` and `batch_link_relationships("SUPPORTED_BY")` performed unconditional `SET r.supports = ..., r.polarity = ...`, letting later writes overwrite earlier opposing stances in input-order-dependent fashion.
- **Expected Behavior:** Multi-period `FUNDS` edges must not let scalar metadata masquerade as single-period truth; conflicting `SUPPORTED_BY` updates for the same `(Claim, Evidence)` pair must preserve conflict conservatively (`uncertain`/`None`, `stance_conflict=True`) regardless of ordering unless explicitly overridden.
- **Source Reference:** [repository.py](file:///D:/Project_new/Project/src/knowledge_graph/repository.py) (`LINK_CLAIM_EVIDENCE`, `link_claim_to_evidence`, `batch_link_relationships`).
- **Correction & Documented Limitation:**
  - `FUNDS`: Stores deterministic `financial_period_records` JSON tuples (`{financial_period, description, source_chunk_id}`) and sets `r.multi_period_aggregated = true` when >1 periods accumulate on one edge; Claim + Evidence nodes remain the authoritative independent per-period records until a future composite-edge schema migration (documented in [R22_AUTHORITATIVE_ASSOCIATION_CONTRACT_ADDENDUM.md](file:///D:/Project_new/Project/docs/stages/stage8r/R2_2_RELATIONSHIP_CONTRACT/TARGETED_CLOSURE/R22_AUTHORITATIVE_ASSOCIATION_CONTRACT_ADDENDUM.md)).
  - `SUPPORTED_BY`: Both Python batch grouping and Cypher `CASE` expressions resolve conflicting opposing writes order-independently to `supports=None, polarity='uncertain', stance_conflict=True, observed_polarities=[...]`; `missing` never overwrites an existing `'supports'`/`'contradicts'` stance (`allow_overwrite=True` explicit opt-in on direct calls only).
- **Regression Evidence:** `TestR22R04FinancialPeriodAndOrderIndependence` (`2/2` tests passed).

### 5. R22-R05 — Claim-Specific and Query-Relevant Conflict Handling
- **Actual Reproduction & Observed Before Fix:** `assess_evidence_coverage()` pooled all node and claim polarity booleans into one global `supports_flags` set, causing unrelated claim pairs (`Canal A funded [supports]` + `Park bench painted [contradicts]`) to trigger `potential_conflict_detected=True` and `conflict_unresolved_do_not_conclude`. Also appended contradicted claim statements indiscriminately into `analysis_units` and lacked explicit contradiction-only / uncertain-only readiness guards.
- **Expected Behavior:** Flag query conflicts only when a query-relevant claim is self-contradicted or when competing query-relevant claims share subject/evidence/target with opposing polarities; emit warning-only diagnostics for unrelated background contradictions; never allow contradiction-only or uncertain/missing-only claims to yield `ready_for_synthesis`.
- **Source Reference:** `assess_evidence_coverage()` in [applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py).
- **Regression Evidence:** `TestR22R05ClaimSpecificAndQueryRelevantConflict` (`2/2` tests + all `97` prior retrieval regression tests passed).

### 6. R22-R06 — Cross-Stage Association Referential Integrity
- **Actual Reproduction & Observed Before Fix:** When `RetrievalPipeline` filtered quarantined chunks and dropped dangling claims/evidence (`conflict_ids`), surviving claim `evidence_links` / `evidence_polarities` and surviving evidence `claim_links` / `claim_polarities` + scalar `supports`/`polarity` were not pruned or recomputed; similarly, `assess_evidence_coverage()` did not filter removed claims when `omitted_evidence_ids`/`conflicting_evidence_ids` dropped their only evidence.
- **Expected Behavior:** Every link ID and polarity key across `claims`, `evidence`, `assess_evidence_coverage()`, and `/api/v1/retrieval/search` must resolve strictly to retained IDs, with scalar `supports`/`polarity` recomputed from surviving links and quotes/pages preserved.
- **Source Reference:** `ContextBuilder.build_context()`, `RetrievalPipeline.retrieve()` in [pipeline.py](file:///D:/Project_new/Project/src/retrieval/pipeline.py), `assess_evidence_coverage()` in [applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py).
- **Regression Evidence:** `test_r22_r06_pipeline_quarantine_prunes_dangling_links_and_recomputes_polarity` verified both full `RetrievalPipeline` + FastAPI `/api/v1/retrieval/search` JSON serialization and shared-evidence scalar polarity recomputation.

## Final Acceptance & R3.1 Readiness
All six targeted closure items (`R22-R01`–`R22-R06`) are **CLOSED — VERIFIED** within local and read-only AuraDB validation scope (`642` offline tests passed, `5` read-only AuraDB tests passed, `16` frontend Node tests + `tsc --noEmit` passed, isolated rollback bit-exact). Operational polarity backfill, deferred entity activation, and live Qwen extraction evaluation remain explicit pending obligations ahead of production use; downstream agent-layer **R3.1** implementation can proceed safely on this verified local contract.
