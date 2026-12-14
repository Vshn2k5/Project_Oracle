# R2.2 Authoritative Association Contract Addendum

This addendum locks the post-closure invariants established across `R22-R01` through `R22-R06`.

## 1. Canonical Stance Normalization Invariant
- Authoritative polarity domain (`SUPPORTED_BY_POLARITY_VALUES`):
  - `"supports"` -> `supports = True`
  - `"contradicts"` -> `supports = False`
  - `"uncertain"` -> `supports = None`
  - `"missing"` -> `supports = None`
- Missing stance in domain model (`Evidence.supports` default) and repository links (`link_claim_to_evidence`, `batch_link_relationships("SUPPORTED_BY")`) always defaults conservatively to `(None, "missing")`.
- Malformed (`"invented"`, non-Boolean `supports`) or contradictory (`(False, "supports")`, `(True, "contradicts")`, `(bool, "missing"|"uncertain")`) metadata in `ContextBuilder` degrades strictly to `(None, "uncertain")` + warning + `shared_evidence_ambiguous_polarity_ids`, and blocks fallback to legacy node-level booleans.

## 2. Authoritative Multi-Period `FUNDS` Limitation & Identity Rule
- In the current Neo4j schema (`MERGE (source:Budget)-[r:FUNDS]->(target:Project|Mitigation)`), one physical `:FUNDS` relationship exists per `(Budget, Target)` node pair.
- **Mandatory Constraint on Consumers:** Scalar `r.description` and `r.financial_period` on a `:FUNDS` edge where `r.multi_period_aggregated = true` MUST NOT be interpreted as binding every fiscal period's amount.
- **Authoritative Per-Period Sources:**
  1. Individual per-period `Claim` nodes (`compute_canonical_claim_identity` keyed by `financial_period`) linked via `SUPPORTED_BY` to verbatim period-specific `Evidence` chunks.
  2. Edge `r.financial_period_records` list carrying serialized `{"financial_period", "description", "source_chunk_id"}` tuples.
- Converting physical `:FUNDS` edges into composite `(financial_period)`-keyed edges or `BudgetAllocation` nodes remains a deferred R3 schema migration.

## 3. Order-Independent `SUPPORTED_BY` Conflict Update Contract
- Under default conflict-preserving mode (`allow_overwrite=False`), repeated `(Claim)-[:SUPPORTED_BY]->(Evidence)` updates follow commutative lattice rules:
  - `missing` + `X` -> `X`
  - `supports` + `supports` -> `supports`
  - `contradicts` + `contradicts` -> `contradicts`
  - `supports` + `contradicts` -> `polarity="uncertain", supports=None, stance_conflict=True` (irreversible without `allow_overwrite=True`).

## 4. Cross-Stage Association Referential Integrity Guarantee
- After quarantine/truncation in `ContextBuilder`, `RetrievalPipeline`, and `assess_evidence_coverage()`:
  - All `Claim.evidence_ids`, `Claim.evidence_links[*].evidence_id`, and `Claim.evidence_polarities` keys are a strict subset of surviving clean `Evidence` IDs.
  - All `Evidence.claim_ids`, `Evidence.claim_links[*].claim_id`, and `Evidence.claim_polarities` keys are a strict subset of surviving clean `Claim` IDs.
  - Whenever an `Evidence`'s retained claims change post-quarantine, `Evidence.supports` and `Evidence.polarity` are recomputed solely from surviving `claim_links`.
  - Query-level conflict detection (`potential_conflict_detected`) requires either same-claim opposing polarity on a query-relevant claim or competing query-relevant claims sharing evidence/subject/query-target. Unrelated background contradictions remain non-blocking warnings only.
