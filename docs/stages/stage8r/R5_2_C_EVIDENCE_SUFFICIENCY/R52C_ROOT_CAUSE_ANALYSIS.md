# R5.2-C Root Cause Analysis: Over-Permissive Applicability in R5.1 Defect Samples (`R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17`)

**Stage:** R5.2-C Evidence Sufficiency & Applicability Hardening  
**Contract Inspected:** `r1.3_contextual_applicability_v1` (`src/retrieval/applicability.py`, `src/retrieval/query_analyzer.py`, `src/agents/input_adapter.py`)  
**Mode:** Strictly offline inspection of genuine R5.1 GraphRAG captures (`docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_ACTUAL_RETRIEVAL_RESPONSES.json`) replayed via `tests/fixtures/agent_evaluation_loader.py` (`replay_r51_capture_offline`).

---

## 1. Pre-Change File Snapshots & Baseline Verification

Before any source modification, pristine pre-change SHA-256 hashes were recorded in `scratch/r5_2_c/pre/pre_hashes.json`:
- `src/retrieval/applicability.py`: `bcdf8e09210100350882822d745d693f95022269539af832064a4f99893421ed`
- `src/retrieval/query_analyzer.py`: `98bd5bdc155c164a8329e4ec722d0b71821037efda1cf92d6553056ddfdc1105`
- `src/models/retrieval.py`: `ad63d022031ab7e48dfd88b0ceb1b9ce59d9dd065885844cc1b9f2fb3d35313f`
- `src/agents/input_adapter.py`: `c4dc54cdaac19872222b53bfea60e2c75a7fb9edd148c7443945711e2a713d43`
- `tests/test_r5_2_controlled_agent_fixtures.py`: `6e0acfe1b4ac9e09874fcef991083875e9c3d71d6fd17a0a06c959ff203a4339`

Running `.\.venv\Scripts\python.exe -m pytest tests/test_r5_2_controlled_agent_fixtures.py -k "test_r51_over_permissive_applicability_defects_strict_xfail" -v -rxX` confirmed all 4 strict-xfail cases (`R52-DEF-001` through `R52-DEF-004`) currently `XFAIL` (reproducing `coverage_status == "adequate"` instead of `"insufficient"` / `"scope_mismatch"`).

---

## 2. Observed Pre-Fix Replay Behavior (`R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17` vs `R51-Q01`)

All 4 defect captures retrieved ONLY generic chunks from `DOC-47556119c8318226` (`data/raw/Floods.pdf`, `title='Floods'`, 3 chunks: `P03-C0004`, `P04-C0006`, `P10-C0017`, 6 claims, 6 evidence records). None of those chunks contain Kochi data, historical rainfall amounts, storm drain/levee discharge capacities or dimensions, emergency shelter capacities, implementation timelines, or Atlantis Subsea Flood Barrier maintenance schedules.

| Sample / Defect ID | Query | Matched Entities (`EntityResolver`) | Extracted Requirements (`extract_query_requirements`) | Requirement Assessments (`assess_evidence_coverage`) | Coverage Decision | Downstream Eligibility (`adapt_retrieval_to_agent_input`) |
|---|---|---|---|---|---|---|
| `R51-Q01` (Supported Control) | *"What is a flash flood and which areas are affected?"* | `Risk: flash floods` | `topic: "flash flood areas affected"`, `target_entity: "flash floods"` | `topic`: `covered` (3 chunks, 6 ev); `target_entity (flash floods)`: `covered` (3 chunks, 6 ev) | `adequate` / `ready_for_synthesis` / `success`; `missing=()` | `grounded_synthesis` |
| `R51-Q07` (`R52-DEF-001`) | *"What flash flood risks and historical rainfall amounts affect Kochi low-lying urban areas?"* | `Zone: low-lying urban area`, `Risk: flash floods` | `topic: "flash flood risks historical rainfall amounts affect kochi"`, `geographic_scope: "low-lying urban area"`, `target_entity: "flash floods"` (**Kochi & historical rainfall amounts omitted**) | `topic`: `covered` (3 chunks, 6 ev); `geographic_scope (low-lying urban area)`: `covered` (3 chunks, 6 ev); `target_entity (flash floods)`: `covered` (3 chunks, 6 ev) | `adequate` / `ready_for_synthesis` / `success`; `missing=()` | `grounded_synthesis` |
| `R51-Q08` (`R52-DEF-002`) | *"What are the hydraulic discharge capacities and dimensions of storm drains and levees?"* | `Infrastructure: storm drains`, `Infrastructure: levees` | `topic: "hydraulic discharge capacities dimensions storm drains levees"`, `target_entity: "storm drains"`, `target_entity: "levees"` (**capacities & dimensions omitted**; `general_guidance_query=True`) | `topic`: `covered` (2 chunks, 4 ev); `target_entity (storm drains)`: `covered` (3 chunks, 6 ev); `target_entity (levees)`: `covered` (3 chunks, 6 ev) | `adequate` / `ready_for_synthesis` / `success`; `missing=()` | `grounded_synthesis` |
| `R51-Q09` (`R52-DEF-003`) | *"What emergency shelter capacity and implementation timeline apply to community safety plans?"* | `Mitigation: community safety plan` | `topic: "emergency shelter capacity implementation timeline apply community safety"`, `target_entity: "community safety plan"` (**shelter capacity & timeline omitted**; `general_guidance_query=True`) | `topic`: `covered` (1 chunk, 2 ev); `target_entity (community safety plan)`: `covered` (3 chunks, 6 ev) | `adequate` / `ready_for_synthesis` / `success`; `missing=()` | `grounded_synthesis` |
| `R51-Q17` (`R52-DEF-004`) | *"What maintenance schedule applies to the Atlantis Subsea Flood Barrier?"* | `[]` (none) | `topic: "maintenance schedule applies atlantis subsea flood barrier"` (**Atlantis Subsea Flood Barrier & maintenance schedule omitted**; `general_guidance_query=True`) | `topic`: `covered` (3 chunks, 6 ev — matched solely on token `"flood"`) | `adequate` / `ready_for_synthesis` / `success`; `missing=()` | `grounded_synthesis` |

---

## 3. Confirmed Root Causes (Code-Verified)

### RC-1: Unresolved Geographic Proper Nouns Missed Without Preposition/Suffix (`R51-Q07`)
- **Confirmed in `src/retrieval/applicability.py` lines 283–288, 524–559:** `_GEO_PREP_PATTERN` requires a preceding preposition (`in|for|of|at|across|within|around`) and `_GEO_SUFFIX_PATTERN` requires a municipal suffix (`Municipal Corporation|Municipality|District|City|Town|State|Panchayat`).
- In `R51-Q07` (*"...affect Kochi low-lying urban areas?"*), `"Kochi"` is preceded by the verb `"affect"` and followed by `"low-lying urban areas"`, so neither regex matches.
- Because `EntityResolver` matched `Zone: low-lying urban area` (`ENT-3dafd321fc8f`), `geographic_scope` contained only `("low-lying urban area",)` and completely dropped `"kochi"`. `"low-lying urban area"` then matched `Floods.pdf` `P03-C0004`, marking `geographic_scope` `covered`.

### RC-2: Unresolved Multi-Word Capitalized Named Assets Missed (`R51-Q17`)
- **Confirmed in `src/retrieval/applicability.py` lines 289–292, 562–572:** `_NAMED_ASSET_PATTERN` only matches 1–3 capitalized words followed by a **lowercase** suffix from a fixed list (`canal|river|...|scheme`).
- In `R51-Q17` (*"...to the Atlantis Subsea Flood Barrier?"*), `"Atlantis Subsea Flood Barrier"` has 4 Title-Case words and ends in Title-Case `"Barrier"` (which is neither lowercase nor in the suffix set). `EntityResolver` also returned `[]`.
- As a result, `target_entities` was empty `()`, leaving no mandatory `target_entity` requirement for `"atlantis subsea flood barrier"`.

### RC-3: Mandatory Requested Factual, Quantitative, Measurement, Capacity, Temporal-Qualitative, and Schedule Dimensions Are Not Extracted (`R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17`)
- **Confirmed in `src/retrieval/applicability.py` lines 578–717:** `extract_query_requirements` only extracts structured mandatory requirements for `geographic_scope`, `technical_identifier`, `target_entity`, `financial_scope`, `temporal_scope` (explicit `FY`/`YYYY` or `"current"`), `policy_scope`, and `infrastructure_condition` (only when `len(multi_part_aspects) >= 2`).
- It extracts NO structured mandatory requirements for:
  - **Quantitative/physical measurements & capacities** requested without numbers in the query (e.g., `"rainfall amounts"`, `"hydraulic discharge capacities"`, `"dimensions"`, `"shelter capacity"`, `"pumping capacity"`),
  - **Schedules, deadlines, and implementation timelines** (e.g., `"implementation timeline"`, `"maintenance schedule"`),
  - **Qualitative historical observation requirements** (e.g., `"historical"` in `"historical rainfall amounts"`),
  - **Sub-entity/attribute concepts** when paired with a generic graph entity (e.g., `"emergency shelter"` in `"emergency shelter capacity ... community safety plans"`).
- Furthermore, `general_guidance_query` (lines 626–632) only checked `not geo_list and not tech_ids and not named_assets and fin_req is None and temporal_req is None`, erroneously setting `general_guidance_query = True` for `R51-Q08`, `R51-Q09`, and `R51-Q17`.

### RC-4: Topic Assessment Uses Single-Token OR + Keyword/Graph/Vector Bypass (`R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17`)
- **Confirmed in `src/retrieval/applicability.py` lines 1308–1348:**
  ```python
  term_hits = sum(1 for t in topic_terms if _token_matches_phrase(t, u["text_lower"]))
  has_kw_or_graph = bool(chk and ("keyword" in chk.retrieval_sources or "graph" in chk.retrieval_sources))
  strong_semantic = bool(chk and chk.vector_score_raw >= max(vector_threshold + 0.12, 0.74))
  if term_hits >= 1 or has_kw_or_graph or strong_semantic:
      topic_matched_units.append(u)
  ```
- Any single overlapping generic word (e.g., `"flood"` from `"Atlantis Subsea Flood Barrier"` in `R51-Q17`, `"flash"`/`"flood"`/`"risks"` in `R51-Q07`, `"storm"`/`"drains"` in `R51-Q08`, `"community"`/`"safety"`/`"plan"` in `R51-Q09`), or any `keyword`/`graph` retrieval tag, or `vector_score_raw >= 0.74` marks the entire `topic` dimension `covered` — even when all requested factual attributes are completely absent.

### RC-5: Global `entity_names_lower` Leakage Inflates Entity/Geography Supporting Sets (`R51-Q07`, `R51-Q08`, `R51-Q09`)
- **Confirmed in `src/retrieval/applicability.py` lines 1374 & 1512:** Both geographic matching (`alias in entity_names_lower`) and entity matching (`any(al in entity_names_lower for al in aliases)`) treat an entity/zone appearing anywhere in the graph `entities` list as matching **every** `analysis_unit` `u` — even chunks that do not mention that entity (e.g. `P10-C0017` marked as supporting `storm drains` and `levees` in `R51-Q08`).
- More importantly, mere mention of a target entity/zone (e.g., `"storm drains"` in `P04-C0006` or `"community safety plan"` in `P10-C0017`) is treated as full satisfaction of the query even when none of the requested attributes about that entity exist in the evidence.

### RC-6: `input_adapter.py` Downstream Propagation Is Sound; Defect Originates Upstream in Applicability
- **Confirmed in `src/agents/input_adapter.py`:** `adapt_retrieval_to_agent_input` consumes `evidence_coverage.coverage_status`, `conclusion_readiness`, `recommended_retrieval_status`, `missing_requirements`, and `requirement_assessments` faithfully. Because `assess_evidence_coverage` emitted `coverage_status="adequate"` and `conclusion_readiness="ready_for_synthesis"`, the adapter downstream permitted `GROUNDED_SYNTHESIS`. No second applicability engine is needed or desirable in `input_adapter.py`.

---

## 4. Separation of Confirmed Causes vs. Hypotheses

- **Confirmed:** RC-1 through RC-6 above are directly verified by inspection of `src/retrieval/applicability.py`, `src/retrieval/query_analyzer.py`, `src/agents/input_adapter.py`, and offline replay of `R51_ACTUAL_RETRIEVAL_RESPONSES.json`.
- **Note on `QueryAnalyzer` (`src/retrieval/query_analyzer.py`):** Confirmed that `QueryAnalyzer._normalize()` strips hyphens/punctuation (`"low-lying"` -> `"lowlying"`) and `_extract_keywords()` drops tokens of length `<= 2` (such as `"mm"` or `"ft"` if present in queries), while preserving `original_query` intact on `QueryAnalysis`. Because `extract_query_requirements` receives `QueryAnalysis.original_query`, requirement extraction can inspect raw casing, hyphenated phrases, and units without breaking `QueryAnalysis` keyword contracts.
- **Hypothesis (non-blocking for R5.2-C):** In live AuraDB retrieval (`R5.2-V`), `R51-Q17` returned `matched_entities = []` because `Atlantis Subsea Flood Barrier` is absent from the graph, while vector retrieval still returned `DOC-47556119c8318226` chunks above `0.62` due to `"Flood"`. Threshold changes are prohibited by contract; fixing RC-1..RC-5 ensures `assess_evidence_coverage` marks such retrievals `insufficient` / `partial` regardless of vector scores.
