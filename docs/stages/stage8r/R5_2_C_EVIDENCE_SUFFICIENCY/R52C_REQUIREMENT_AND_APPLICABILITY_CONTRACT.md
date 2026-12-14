# R5.2-C Requirement Extraction & Evidence-Sufficiency Applicability Contract

**Contract Identifier:** `r1.3_contextual_applicability_v1` (R5.2-C hardened semantics)  
**Authoritative Implementation:** `src/retrieval/applicability.py` (`extract_query_requirements`, `assess_evidence_coverage`)  
**Downstream Consumer:** `src/agents/input_adapter.py` (`adapt_retrieval_to_agent_input`) — unchanged; consumes `EvidenceCoverageAssessment` directly without a second applicability engine.

---

## 1. Design Principles & Hard Invariants

1. **Zero Sample/Place Hardcoding:** No query IDs (`R51-*`, `R52-*`), city names (`Kochi`), or fictional asset names (`Atlantis`) appear in `src/`. All extraction and sufficiency checks operate via general structural, lexical, and graph-link rules.
2. **Zero Score/Weight Manipulation:** Vector/keyword/graph fusion weights (`0.5 / 0.2 / 0.3`) and score thresholds (`0.62 / 0.60`) remain untouched. Sufficiency is evaluated strictly on the retained context after R1.1 deduplication, quarantine, and budget limits.
3. **Structured Link Preservation:** Cross-document support via shared `claim_ids`, non-generic `entity_ids`, or `technical_identifier` tokens is permitted via `_units_are_linked`, whereas unlinked clauses in the same document or unrelated entities are rejected.
4. **Epistemic Honesty:** Missing, partial, scope-mismatched, projected-vs-historical, proposed-vs-recorded, and conflicting evidence states remain explicitly distinct (`partial`, `insufficient`, `scope_mismatch`, `uncertain_applicability`, `conflicting_evidence`, `unavailable_database`).

---

## 2. Requirement Extraction Contract (`extract_query_requirements`)

Given `QueryAnalysis`, `extract_query_requirements` deterministically builds `QueryRequirements` containing:

| Dimension | Extraction Rule | Mandatory | Source |
|---|---|---|---|
| `topic` | Top normalized query keywords (`query.keywords[:8]`) | Yes | `explicit_user_query` |
| `geographic_scope` | Resolved `Zone` entities + `<Place> <AssetHead> <asset_tail>` prefixes + prepositional/impacted capitalized places (`in\|for\|of\|at\|across\|within\|around\|affect\|near\|along [the] <Place>`) + municipal/place suffixes (`City`, `District`, `Municipality`, `Corporation`, `Harbor`, `Lagoon`, etc.), deduplicated against `entity_aliases` and excluding Title-Case named-asset spans | Yes | `entity_resolver` / `deterministic_pattern` |
| `technical_identifier` | Alphanumeric engineering IDs (`_TECH_ID_PATTERN`, e.g., `KMC-DRN-204`, `PRJ-KOC-01`) | Yes | `deterministic_pattern` |
| `target_entity` | Non-`Zone` resolved entities + multi-word capitalized named assets (`_NAMED_ASSET_PATTERN`: 1–6 Title-Case words + infrastructure/project/system/barrier/station/canal suffix, stripping leading `geo_list`/`tech_ids` tokens) | Yes | `entity_resolver` / `deterministic_pattern` |
| `financial_scope` | Explicit financial trigger words classified into `approved_allocation`, `project_estimate`, `proposed_allocation`, `actual_expenditure`, or `general_financial` | Yes | `deterministic_pattern` |
| `temporal_scope` | Explicit `FY YYYY-YY` / `YYYY` tokens (`explicit_period`) or `current/latest/present` (`current_status`) | Yes | `deterministic_pattern` |
| `policy_scope` | Statutory/regulatory triggers classified into `policy_and_approval` vs `policy_guidance` | Yes | `deterministic_pattern` |
| `factual_attribute` | Quantitative/empirical attributes requested without requiring query numbers: `rainfall_amount`, `discharge_capacity`, `dimensions`, `shelter_capacity`, `percentage_share` | Yes | `deterministic_pattern` |
| `schedule_scope` | Explicitly requested timetables, milestones, or recorded completion dates: `maintenance_schedule`, `implementation_timeline`, `recorded_implementation_date` | Yes | `deterministic_pattern` |
| `temporal_mode` | `historical_observation` when the query requests `historical`/`past`/`recorded`/`observed` measurements or flood/rainfall records | Yes | `deterministic_pattern` |

`general_guidance_query` is `True` **only** when none of `geographic_scope`, `technical_identifiers`, `named_assets`, `financial_requirement`, `temporal_requirement`, `requested_attributes`, `schedule_requirements`, or `temporal_mode` are present.

---

## 3. Evidence Sufficiency & Applicability Contract (`assess_evidence_coverage`)

1. **Clause-Safe Segmentation (`_split_clauses`):** Splits on sentence boundaries `(?:(?<!\d)\.(?!\d)|[!?\n;])+` so decimal numbers (e.g., `18.5 m3/s`, `1.8 m`) stay intact within their clause while preventing cross-clause contamination between competing entities.
2. **Hyphen-Tolerant Token Matching (`_token_matches_phrase`):** Matches space- and hyphen-separated variants uniformly (e.g., `"flash flood"` matches `"flash-flood"`).
3. **Chunk-Scoped Graph Entity Matching (`_unit_matches_entity_aliases`):** Entities/zones match an analysis unit only via unit text, source jurisdiction (for geo), or the chunk's own `entity_ids` mapped through `entity_id_to_names` (preventing global `entity_names_lower` leakage to unrelated chunks).
4. **Topic Coverage Gate:**
   - For `general_guidance_query == True`, preserves strong semantic or lexical/graph alignment (`RV-T40`, `R51-Q01`).
   - For queries without specialized attribute/schedule/temporal-mode demands, retains lexical/identifier/strong-semantic alignment (`R51-Q02..Q06`, `test_rel_t04`, `test_rel_t11`).
   - When `requested_attributes`, `schedule_requirements`, or `temporal_mode` are present, single generic keyword hits or keyword/graph flags alone cannot mark `topic` `covered` (`min_hits = 2` when `len(topic_terms) >= 3`, or `term_hits >= 1 and strong_semantic`).
5. **Factual Attribute Verification (`_clause_satisfies_attribute`):**
   - `rainfall_amount`: requires numeric value + precipitation/depth unit (`mm`, `cm`, `inch`, etc.) in a precipitation context (rejects page numbers, years, and unrelated asset counts).
   - `discharge_capacity`: requires numeric value + hydraulic flow-rate unit (`m3/s`, `m³/s`, `cubic meters per second`, `cumecs`, `cusecs`, `cfs`, `l/s`, `gpm`, `mgd`, etc.).
   - `dimensions`: requires numeric value + linear/spatial dimension unit (excluding flow-rate `/s`) paired with dimension descriptors (`diameter`, `width`, `height`, `depth`, `length`, `bore`, `crest`, `sizing`, etc.).
   - `shelter_capacity`: requires shelter/evacuation center terminology + quantitative headcount/occupancy (`people`, `residents`, `evacuees`, `beds`, `accommodate`, etc.).
   - `percentage_share`: requires numeric value + `%` / `percent` / `percentage`.
6. **Schedule & Implementation Date Verification (`_clause_schedule_status`):**
   - `maintenance_schedule`: requires maintenance/inspection/servicing terminology + actual recurrence cadence (`daily`, `weekly`, `monthly`, `quarterly`, `semi-annual`, `annual`, `every N months`, etc.) or calendar milestones; mere mention of `"requires a maintenance schedule"` is rejected.
   - `implementation_timeline`: requires implementation/rollout terminology + explicit calendar milestones/quarters/dates/bounded durations.
   - `recorded_implementation_date`: requires past/completed implementation/commissioning verb + date/year **without** proposed/tentative/draft/deadline qualifiers (proposed deadlines yield `partial`).
7. **Temporal Mode (`historical_observation`):** Rejects future climate/model projections (`climate scenarios project`, `forecast`, `could reach`, etc.) as `scope_mismatch` when historical/recorded observations are requested.
8. **Entity-Attribute & Geo-Temporal Joint Binding (`_clause_bound_targets`, `_unit_geo_temporal_ok`):**
   - Each satisfying clause must not belong to a competing named asset (`_NAMED_ASSET_PATTERN`).
   - When non-Risk `target_entities` exist, the clause must mention the target directly or reside in a distinct analysis unit linked via `_units_are_linked` (shared `claim_ids`, non-generic `entity_ids`, or `technical_identifiers`).
   - When `len(asset_targets) >= 2`, all requested target entities must be covered for the requested attribute (`partial` otherwise).
   - Geographic and explicit-period filters enforce consistent geography and period binding.
9. **Multi-Period Financial Conflict Distinction:** Same-period differing monetary amounts remain `conflicting_evidence` (`UNRESOLVED_CONFLICT`). When a query explicitly requests `>= 2` distinct periods and structured supporting claims (`clean_claims`) map each monetary figure cleanly to a single distinct requested period (at most one distinct figure per period), no false conflict is raised.
