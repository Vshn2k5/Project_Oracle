# Project Oracle — Query Requirements & Evidence Coverage Specification (`ISS-007B`)

> **Contract:** `r1.3_contextual_applicability_v1` | **Module:** `src/retrieval/applicability.py`

---

## 1. Extracted Information-Requirement Dimensions (`extract_query_requirements`)

| Dimension | When Mandatory | Extraction Basis | False-Negative Safeguard |
|---|---|---|---|
| `topic` | Always (for non-blank query) | Normalized non-stopword tokens + vector/keyword/graph alignment | Accepts `strong_semantic` (`>= max(vec_thresh + 0.12, 0.74)`) or keyword/graph overlap so synonyms survive |
| `geographic_scope` | **Only** when query explicitly specifies a place/Zone | `EntityResolver` `Zone` entities + generic preposition/municipal suffix patterns (`in/for/at <Place>`, `<Place> Municipal Corporation`) | Queries with no location (`REL-T14`) create zero geographic constraints |
| `technical_identifier` | When alphanumeric ID matches | `\b[A-Z]{2,6}(?:-[A-Z]{2,8})*-\d{1,6}(?:-[A-Z0-9]+)*\b` | Case-insensitive whole-token boundary check |
| `target_entity` | **Only** when catalog entity or capitalized asset phrase appears | `EntityResolver` resolved entities (expanded with `_surface_variants` plural/singular aliases) + `<ProperName> <canal/river/pump/...>` | Generic `Risk`/`Mitigation` concepts in general queries accept strong semantic synonym matches (`REL-T03`) |
| `financial_scope` | **Only** when financial terms appear | Subtypes: `approved_allocation`, `project_estimate`, `proposed_allocation`, `actual_expenditure`, `general_financial` | Approval terms (`approved`, `sanctioned`) required only when `approved_allocation` requested |
| `temporal_scope` | **Only** when year/FY or explicit currency words appear | Normalized FY (`YYYY-YY`), 4-digit year, or `current_status` (`current`, `latest`, etc.) | Unspecified periods create no temporal gate |
| `policy_scope` | **Only** when regulatory/policy terms appear | Distinguishes `policy_guidance` vs `policy_and_approval` | Broader national/state rules remain usable for municipalities |

---

## 2. Evidence-Coverage Rules (`assess_evidence_coverage`)

1. **Retained-Only Evaluation:** Strips any `evidence_id` listed in `context_metadata["omitted_evidence_ids"]` or `context_metadata["conflicting_evidence_ids"]` prior to evaluation.
2. **Clause-Scoped Co-Occurrence & Negation Check (`REL-T16`, `T17`, `T18`, `T45`):** Financial approval patterns reject negated/disclaimed clauses (`not approved`, `no budget`, `unrelated to`, `pending approval`), reject `proposed`/`estimated` proxies, and verify clauses do not attach figures from a different project asset.
3. **Broader Guidance vs Foreign Background (`REL-T09`, `T10`, `T25`):** National/state (`India`, `NDMA`, `national`, `state`) guidance is classified `broader_applicable` -> `success` with qualification warnings unless project-specific funding approval was requested; foreign technical research stays `background_evidence_ids` on local factual queries while remaining usable for general technical questions.
4. **Missing Metadata Integrity (`REL-T13`, `T27`, `T33`):** Nonessential missing provenance fields never block valid content; missing essential jurisdiction/date marks `uncertain_applicability` rather than fabricating metadata or assuming mismatch.
5. **Partial Multi-Part Preservation (`REL-T29`):** Supported aspects (e.g. storm drain blockage) remain populated in `applicable_evidence_ids` / `applicable_chunk_ids` while missing requirements populate `missing_requirements` (`coverage_status = "partial"`).
6. **Contradiction Preservation (`REL-T32`):** Mixed `supports=True`/`False` polarity or multiple distinct monetary figures set `potential_conflict_detected = True`, `coverage_status = "conflicting_evidence"`, preserving all records without majority-vote resolution.
7. **Text-Only Support (`REL-T30`):** Valid chunks lacking graph `Claim` nodes are assessed directly (`evidence_basis = "chunk_text_only"`).
8. **Empty vs Unavailable Distinction (`REL-T36`–`T38`):** Database outages -> `database_unavailable`; component failure with 0 hits -> `retrieval_component_unavailable`; clean empty run -> `no_relevant_context`; component failure with surviving applicable evidence sets `component_degraded = True` with explicit warning.
