# Project Oracle — R2.1 Targeted Regression and Integrity Report

## 1. Test Execution Summary (Post-Final-Edit — No Double-Counting)

| Verification Suite | Exact Command | Passed | Failed | Deselected / Withheld | Notes |
|---|---|---|---|---|---|
| **Full Confirmed-Safe Offline Python Suite** *(includes all 40 tests in `tests/test_r2_1_ontology_vocabulary.py`, 47 lifecycle tests, 60 extraction/quality-gate/storage tests, 256 Stage 8R retrieval tests, and all other offline modules)* | `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q` | **588** | **0** | **18** (`integration`) | Baseline before targeted closure was `581`; `+7` distinct new tests (`TestTargetedClosureR21`) = `588`. |
| *Targeted Suite — R2.1 Vocabulary + Targeted Closure* *(included in 588 above)* | `.\.venv\Scripts\python.exe -m pytest tests/test_r2_1_ontology_vocabulary.py -v` | *40* | *0* | *0* | Covers `ONT-T01`–`ONT-T28` plus `test_r21_r01` through `test_r21_r07`. |
| **Live Read-Only AuraDB `d6cee752` Integration Tests** | `.\.venv\Scripts\python.exe -m pytest tests/integration/test_aura_retrieval_readonly.py tests/integration/test_neo4j_connection.py -v` | **5** | **0** | **13** (`test_neo4j_repository.py`, `test_neo4j_schema.py` withheld) | Read-only retrieval & connection checks verified on `d6cee752`. |
| **Frontend Node Coverage Tests** | `node --test frontend/src/utils/evidenceCoverage.test.mjs` | **16** | **0** | **0** | Unknown-page sentinel `0` & conservative badge normalization verified. |
| **Frontend TypeScript Check** | `npx --prefix frontend tsc -p frontend/tsconfig.app.json --noEmit` | **Exit 0** | **0 errors** | N/A | Clean compilation. |

---

## 2. Section 11 Scenario Coverage Matrix (`TestTargetedClosureR21` + `TestIntegrationAndPreservation`)

| Required Scenario | Test Location | Independent Expected Outcome | Observed Result |
|---|---|---|---|
| Unrelated engineered canal (`Canal A` beside village; `Canal B` excavated and lined) | `test_r21_r01_entity_specific_watercourse_association_no_sibling_leakage` | `Canal A`: `ambiguous_watercourse`, `requires_review=True`; `Canal B`: `engineered_infrastructure` | **PASS** |
| Unrelated natural watercourse (`Canal A` excavated; `River B` natural) | `test_r21_r01_entity_specific_watercourse_association_no_sibling_leakage` | `Canal A`: `engineered_infrastructure`, `requires_review=False` | **PASS** |
| Same-sentence contrast + nearby culvert + bounded anaphora | `test_r21_r01_entity_specific_watercourse_association_no_sibling_leakage` | Clauses isolated per named watercourse; sole-subject anaphora works; interrupted anaphora stays ambiguous | **PASS** |
| Negated engineering (`not a constructed watercourse`, `unlined`, `no concrete lining`) | `test_r21_r02_negation_proposed_hypothetical_and_maintenance_distinctions` | `ambiguous_watercourse`, `requires_review=True` | **PASS** |
| Proposed / planned / conditional construction (`proposed to be`, `planned to be`, `if ... were`) | `test_r21_r02_negation_proposed_hypothetical_and_maintenance_distinctions` | `ambiguous_watercourse`, `requires_review=True` | **PASS** |
| Conflicting natural + engineered cues & maintenance positive control (`Perandoor Canal requires regular desilting`) | `test_r21_r02_negation_proposed_hypothetical_and_maintenance_distinctions` | Conflict -> `ambiguous_watercourse` (`requires_review=True`); maintenance -> `engineered_infrastructure` (`requires_review=False`) | **PASS** |
| All 8 `R21-R03` inputs + `2018 flood risk` + `2030 coastal flooding` + pipeline gating | `test_r21_r03_hazard_vs_observed_event_and_pipeline_integration` | Risk/projected cyclone -> `Risk`-compatible; `2018 Kerala floods` / `Cyclone Ockhi 2017` / `August 2018 rainfall event` -> `observed_weather_event` (`compat=False`); `2030 coastal flooding` -> `uncertain_hazard_or_event` | **PASS** |
| Ambiguous watercourse review propagation (`ExtractionPipeline`, `PersistentExtractionCache`, `IngestionOrchestrator` recording writes) | `test_ont_t17_*` & `test_r21_r04_ambiguous_watercourse_blocked_from_cache_and_orchestrator_writes` | `REVIEW_REQUIRED`, `safe_for_persistence=False`, cache rejects storage, orchestrator writes `Canal B` & `Ward 12` but never `Canal A` | **PASS** |
| Semantic-validation bypass attempts (`KSDMA as Policy`) | `test_r21_r05_semantic_validation_bypass_blocked_across_ingestion_paths` | Direct `CanonicalEntityResolver` stays low-level utility; `ExtractionPipeline` blocks `KSDMA` before resolver/`Entity`/orchestrator persistence | **PASS** |
| Prompt/cache identity & historical cache preservation | `test_r21_r06_prompt_and_ontology_fingerprints_invalidate_stale_cache` | Stale entry under `flood-extraction-prompt-1.0` / `stage5.1-ontology-1.0` misses cleanly and remains untouched on disk | **PASS** |
| Unknown-page sentinel contract (`-1` vs `0` vs `None` + positive pages) | `test_r21_r07_unknown_page_sentinels_reconciled_across_boundaries` | `-1` preserved on `ProvenanceReport`; Fusion rejects invalid `<= 0` & outputs `0` only for `None`; `ContextBuilder` retains `None` when chunk has `0` and preserves `>= 1` | **PASS** |

---

## 3. Repository, Database, and Rollback Integrity

### 3.1 Live AuraDB `d6cee752` Invariance
- **Before:** `32` nodes, `48` relationships, `17` indexes.
- **After:** `32` nodes, `48` relationships, `17` indexes (`invariant: true`).
- **Mutations Executed:** `0` (`13` schema/mutating integration tests withheld).

### 3.2 Modified File SHA-256 Ledger & Isolated Rollback Verification
- **Supplementary Rollback Patch:** `docs/stages/stage8r/R2_1_ONTOLOGY_VOCABULARY/TARGETED_CLOSURE/rollback_r2_1_targeted_closure.patch`
  - **Paths:** `5`
  - **Size:** `51,634` bytes
  - **Patch SHA-256:** `b96982104f71589f163904a3141c7c68ab8e12d35d223cc909174b61fad321a6`
  - **Isolated Temp Verification (`git -c core.autocrlf=false apply --check` + `apply`):** **PASSED — `0` SHA-256 mismatches across all 5 files.**

| File Path | Pre-Targeted-Closure SHA-256 | Post-Targeted-Closure SHA-256 |
|---|---|---|
| `src/extraction/ontology.py` | `ab980ac9dbbc1904e4fbfbe06a8397d2e56b1cc650058a76532ae4c3428c2fae` | `c57e843c5a0021ed25bf530bde4a07dcddb58c5397f46f3d01672370ea0c9ddb` |
| `src/extraction/pipeline.py` | `a9399c9bd6e39b177b5d0bbd1e090a867fc4a059b4b04c0f6fa03c2f238c3093` | `44911aad7191c88ebb4f5ba18006a339f9221c71709e53f39128307dd564711f` |
| `src/extraction/prompts.py` | `1cea5d1420e22f2f2ceb88a2fef5c4860e9783531f6c8da41cde008a1da8c231` | `703345166b03e8d9dd2169eb151b65c139f13ef76d32599597c7efc66a845fe5` |
| `src/extraction/cache.py` | `4abcd68b71d7c5d5558dff0580d6c2da09c6784cd690d16717398b10cdec8a30` | `565eeb562286e9af74140084b2ff356e287e8b45320977c00db2848b7988f8a8` |
| `tests/test_r2_1_ontology_vocabulary.py` | `06394aca5d89d4eda8ef1f86d6771e2b874abc35bf499929ea75ff5878940278` | `e143e4b7b21083ca1f6a2c859771c8427d872839280ecff04d59e19f0b6a7b0d` |
