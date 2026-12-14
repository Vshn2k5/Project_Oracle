# R2.2 Prompt and Extraction Cache Compatibility Report

## 1. Prompt Synchronization (`src/extraction/prompts.py`)

- **`PROMPT_VERSION`:** Preserved at `"oracle-flood-extraction-v3.1"` for downstream tooling compatibility.
- **Deterministic Matrix Derivation:** Both `_NORMAL_RELS_LINE` and `_COMPACT_RELS_LINE` are now programmatically generated from `RELATIONSHIP_TYPES` and `RELATIONSHIP_COMPATIBILITY_MATRIX` via `_format_relationship_signature()`, sorting endpoint labels deterministically so prompts never depend on `frozenset` iteration order or `PYTHONHASHSEED`.
- **Measured Character Budgets:**
  - Normal system prompt length: `2568` characters
  - Compact system prompt length: `907` characters
  - Compact-to-normal ratio: `0.3532` (well within the Stage 5.1 `< 0.65` limit)
- **Recovery Prompts:** `build_targeted_recovery_messages(..., recovery_kind="entities_and_claims")` now explicitly injects `RELATIONSHIP_TYPES` alongside `ENTITY_TYPES` so targeted recovery honors the canonical relationship contract.
- **Fingerprint Update:** `PROMPT_CONTENT_SHA256` incorporates `PROMPT_VERSION`, `RELATIONSHIP_CONTRACT_VERSION`, `RELATIONSHIP_TYPES`, normal/compact system prompts, and recovery relationship signatures -> `PROMPT_FINGERPRINT = "oracle-flood-extraction-v3.1@8ce08aade6bbc63f"`.

## 2. Cache Versioning & Invalidation (`src/extraction/cache.py`)

| Cache Version Field | Value in R2.2 | Purpose / Invalidation Guarantee |
|---|---|---|
| `EXTRACTION_ONTOLOGY_VERSION` | `r2.1_canonical_entity_vocabulary_v1` | Preserves R2.1 entity contract version identifier |
| `EXTRACTION_RELATIONSHIP_CONTRACT_VERSION` | `r2.2_canonical_relationship_contract_v1` | Explicit R2.2 relationship-contract field encoded into `ExtractionCacheIdentity` |
| `EXTRACTION_PROMPT_VERSION` | `oracle-flood-extraction-v3.1@8ce08aade6bbc63f` | Automatic miss on legacy prompt fingerprints (`test_r21_r06` & `REL22-T35`) |
| `EXTRACTION_PIPELINE_VERSION` | `stage5.1-pipeline-1.3` | Reflects updated R2.2 extraction/quality-gate behavior |

## 3. Token-Budget & Operational Limitations

- Compact prompt mode reduces system-instruction budget to `907` characters (`35.32%` of normal prompt) while maintaining all `8` domain relationship signatures and `FUNDS` approval restrictions.
- Live Qwen3.5-9B inference in Colab remains offline per R2.2 authorization constraints; live token counts and extraction quality under live LLM weights remain pending future validation.
