# ISS-006 — Change Ledger

> **Task:** R1.1 — Multi-Evidence Preservation & End-to-End Provenance Integrity  
> **Scope Rule:** Only 5 existing files updated + 1 new regression test file + 9 documentation/evidence artifacts created. No unrelated files or issues (`ISS-007`, `ISS-009`, `ISS-015`, `ISS-023`) were altered.

---

## 1. Modified & Added Files

| File Path | Modified / Added Symbols | Reason for Change | Original Behaviour | Corrected Behaviour | Related Tests | API Compatibility Impact |
|---|---|---|---|---|---|---|
| `src/retrieval/context_builder.py` | `_evidence_content_signature`, `_extract_claim_refs`, `ContextBuilder._empty_limits`, `ContextBuilder._empty_result`, `ContextBuilder.build_context` | Root cause of ISS-006: eliminated 1:1 `ev_by_claim` overwrite and added canonical ID indexing, conflict detection, shared M:N edge support, deterministic ordering, and bounded budget omission tracking | Indexed `ev_by_claim[cid_ref] = dict(ev)` once per `claim_id`, silently dropping `E002`, `E003`, etc., and repeated/dropped shared evidence | Indexes clean Evidence by `evidence_id`, reads `claim_evidence_links`, preserves 1..N evidence per claim (`evidence_ids`, `evidence_count`, `omitted_evidence_count`) and M:N `claim_ids`, flags identity conflicts (`conflicting_evidence_ids`), tracks `omitted_evidence_ids` & `warnings` in `context_metadata` | `test_iss006_multi_evidence.py` (`EVID-T01`..`T20`); `test_stage8_retrieval_and_api.py` | Additive-only keys (`evidence_ids`, `claim_ids`, `context_metadata`, `warnings`); existing scalar fields (`claim_id`, `id`, `text`, `evidence_span`, etc.) preserved |
| `src/models/retrieval.py` | `RetrievedContext.context_metadata` | Carry structured evidence count, deduplication, conflict, and budget truncation metadata downstream | `RetrievedContext` lacked `context_metadata` field | Adds default-initialized additive field `context_metadata: dict[str, Any] = field(default_factory=dict)` | `EVID-T17`, `EVID-T19`, `test_models.py` | 100% backward-compatible (optional keyword field with default factory) |
| `src/retrieval/pipeline.py` | `RetrievalPipeline.retrieve` | Propagate `ContextBuilder` warnings and `context_metadata` into `RetrievedContext` | Ignored `graph_context.get("warnings")` and did not pass `context_metadata` | Appends unique `graph_context["warnings"]` and passes `context_metadata=dict(graph_context.get("context_metadata") or {})` | `EVID-T18`, `EVID-T19`, `EVID-T20` | 100% backward-compatible |
| `src/api/schemas.py` | `SearchResponse.context_metadata` | Expose additive truncation/deduplication/conflict metadata in `/api/v1/retrieval/search` without altering existing fields | `SearchResponse` had no `context_metadata` field | Adds `context_metadata: dict[str, Any] = Field(default_factory=dict)` | `EVID-T18`, `test_stage8_retrieval_and_api.py` | Non-breaking additive JSON property; frontend `tsc` verified `0` errors |
| `src/api/routes/retrieval.py` | `search_knowledge_graph` | Forward `ctx.context_metadata` into `SearchResponse` | Omitted `context_metadata` from API response construction | Passes `context_metadata=dict(ctx.context_metadata)` | `EVID-T18`, `test_stage8_retrieval_and_api.py` | Non-breaking additive field propagation |
| `tests/test_iss006_multi_evidence.py` | `TestISS006MultiEvidenceScenarios` (`20` tests) | Validate `EVID-T01` through `EVID-T20` deterministically offline | Did not exist | Comprehensive deterministic tests using explicit synthetic multi-evidence fixtures | Self (`20/20 passed`) | Test-only addition |

---

## 2. Safe Rollback Instructions (Preserving Pre-Existing Developer Edits)

Notice that `src/retrieval/context_builder.py`, `src/retrieval/pipeline.py`, `src/models/retrieval.py`, `src/api/schemas.py`, and `src/api/routes/retrieval.py` already contained uncommitted Stage 8 work prior to R1.1 (recorded in `ISS006_INTEGRITY_VERIFICATION.md`). **Do NOT run blanket `git checkout -- .` or `git reset --hard`, as that would destroy pre-existing Stage 8 work.**

To cleanly isolate or revert ONLY R1.1 changes:
1. Back up current patches with `git diff` targeting those 5 files or compare against Stage 8 SHA-256 baseline (`3aae8621...` for `context_builder.py`, `a8d00178...` for `pipeline.py`, `03b89615...` for `models/retrieval.py`, `4a2049f2...` for `api/schemas.py`, `7237c1fd...` for `api/routes/retrieval.py`).
2. Inside `src/retrieval/context_builder.py`, restore `_empty_result` / `build_context` lines using the pre-R1.1 diff, remove `context_metadata` field from `RetrievedContext` and `SearchResponse`, and remove the 3-line propagation in `pipeline.py` and `routes/retrieval.py`.
3. Optionally remove `tests/test_iss006_multi_evidence.py` and `docs/stages/stage8r/R1_1_ISS006/` without altering `tests/test_stage8_retrieval_and_api.py`, `frontend/`, `docs/audit/2026-12-06/`, or Neo4j AuraDB.
