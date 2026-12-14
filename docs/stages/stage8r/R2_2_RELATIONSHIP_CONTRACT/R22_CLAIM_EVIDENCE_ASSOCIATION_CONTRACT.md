# R2.2 Claim-Specific Evidence Association Contract (`SUPPORTED_BY`)

## 1. Root Cause Corrected

Previously, `Evidence.supports` was modeled solely as a scalar Boolean property on `Evidence`, and `ContextBuilder._evidence_content_signature()` included `ev.get("supports")` in the `Evidence` node identity fingerprint. Consequently:
1. Reusing one `Evidence` passage (`EV1`) across Claim A (supported, `supports=True`) and Claim B (contradicted, `supports=False`) triggered false `Evidence identity conflict` quarantine and wiped both claims.
2. Sharing one `Evidence` node with a single legacy Boolean via bare `SUPPORTED_BY` edges silently risked projecting Claim A's stance onto Claim B.

## 2. Authoritative R2.2 Design

- **Edge-Level Stance (`SUPPORTED_BY`):**
  - Repository writes (`LINK_CLAIM_EVIDENCE` via `link_claim_to_evidence()` and `batch_link_relationships("SUPPORTED_BY", ...)`) persist `supports` (`bool | None`) and `polarity` (`"supports" | "contradicts" | "uncertain" | "missing"`).
  - Contradictory combinations (e.g., `supports=True, polarity="contradicts"`) raise `ValueError`.
  - Both `IngestionOrchestrator._write_to_neo4j()` and `ControlledIngestionService` forward per-claim `supports` and `polarity` into `SUPPORTED_BY` batches.
- **Node Identity Separation (`ContextBuilder`):**
  - `_evidence_content_signature()` validates intrinsic passage & provenance identity (`chunk_id`, `text`, `document_id`, `page_number`, `source_path`, `original_document_*`, `original_pdf_pages`) and **excludes** `supports`.
  - Altered quotations or source metadata on the same `evidence_id` continue to quarantine cleanly (`conflicting_evidence_ids`).
- **Stance Resolution Rules in `ContextBuilder.build_context()`:**
  1. Explicit per-edge `SUPPORTED_BY` (`sb.supports`, `sb.polarity`) is authoritative per `(claim_id, evidence_id)`.
  2. Opposing explicit per-claim records on identical verbatim passage/metadata keep canonical node identity while storing distinct stances per `(claim_id, evidence_id)`.
  3. Safe legacy fallback applies when an `Evidence` node links to **exactly one** claim.
  4. **Conservative Multi-Claim Legacy Downgrade:** If one legacy node (`ev.supports = True|False`) is linked to `>= 2` distinct claims without per-claim edge disambiguation, `ContextBuilder` retains verbatim passage/provenance, sets un-disambiguated links to `supports=None, polarity="uncertain"`, records the ID in `context_metadata["shared_evidence_ambiguous_polarity_ids"]`, and emits an explicit warning.
- **Consumer & Coverage Integration:**
  - Retained claims include `evidence_links` (`[{"evidence_id", "supports", "polarity"}]`) and `evidence_polarities`.
  - Retained evidence includes `claim_links` and `claim_polarities`; scalar `ev["polarity"]` becomes `"uncertain"` (`supports=None`) when retained claims hold mixed polarities on the shared evidence.
  - `assess_evidence_coverage()` inspects both scalar node `supports` and claim-specific `claim_polarities` / `evidence_links` to detect `conflicting_evidence_polarity`.
