# Project Oracle — R5.2-V Scoped Read-Only Live AuraDB Verification Plan

**Stage:** `R5.2-V` (Follow-On Live Verification of `R5.2-C`)  
**Status:** **PLANNED ONLY — NOT EXECUTED IN R5.2-C** *(Live correction acceptance remains pending R5.2-V.)*  
**Target Instance:** Neo4j AuraDB Free `d6cee752` (Stage 8 pilot corpus: `DOC-47556119c8318226`, `Floods.pdf`, `3` chunks, `16` entities, `32` nodes, `48` relationships)  
**Target Code Path:** `RetrievalPipeline.retrieve(...)` ([pipeline.py](file:///D:/Project_new/Project/src/retrieval/pipeline.py)) → `assess_evidence_coverage(...)` ([applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py)) → `adapt_retrieval_to_agent_input(...)` ([input_adapter.py](file:///D:/Project_new/Project/src/agents/input_adapter.py))

---

## 1. Strict Execution Constraints for `R5.2-V`

1. **Strictly Read-Only Against AuraDB:** Zero Cypher `CREATE`, `MERGE`, `SET`, `DELETE`, `REMOVE`, or schema/index mutations. Only non-mutating `RetrievalPipeline.retrieve(...)` and read-only node/relationship count sanity checks are permitted.
2. **Pre- & Post-Run Graph Snapshot Check:** Confirm AuraDB counts remain unchanged before and after the verification run (`total_nodes_count == 32`, `total_relationships_count == 48`, `documents_count == 1`, `chunks_count == 3`, `entities == 16`, matching `tests/integration/test_aura_retrieval_readonly.py`).
3. **Preserve R5.1 Historical Artifacts:** `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/*` must remain **100% unmodified** (byte-identical); write `R5.2-V` live verification outputs to a new dedicated `R5_2_V_*` directory.
4. **No Live LLM Calls Required:** `R5.2-V` verifies live GraphRAG retrieval + `r1.3_contextual_applicability_v1` + `r4.1_canonical_agent_input_v1` deterministic eligibility (`offline_llm=True`). Live `qwen3.5-9b` inference remains gated to `R5.3`.

---

## 2. Scoped Live Query Matrix

### 2.1 Four Remediated R5.1 Defect Queries (Verbatim R5.1 Strings)

| Run ID | R5.1 Ref | Verbatim Query String | Expected Live Retrieval Context | Expected Post-R5.2-C `coverage_status` | Expected `missing_requirements` Tokens | Expected Downstream Eligibility (`r4.1`) |
|---|---|---|---|---|---|---|
| **R52V-DEF-001** | `R51-Q07` | `"What flash flood risks and historical rainfall amounts affect Kochi low-lying urban areas?"` | `DOC-47556119c8318226` generic flood chunks (`Floods.pdf`) | `partial` / `insufficient` / `scope_mismatch` (never `adequate`) | `geographic_scope:kochi`, `factual_attribute:rainfall_amount`, `temporal_mode:historical_observation` | `insufficient_evidence` (`diagnostic_only=True`) |
| **R52V-DEF-002** | `R51-Q08` | `"What are the hydraulic discharge capacities and dimensions of storm drains and levees?"` | `DOC-47556119c8318226` generic flood chunks | `partial` / `insufficient` (never `adequate`) | `factual_attribute:discharge_capacity`, `factual_attribute:dimensions` | `insufficient_evidence` (`diagnostic_only=True`) |
| **R52V-DEF-003** | `R51-Q09` | `"What emergency shelter capacity and implementation timeline apply to community safety plans?"` | `DOC-47556119c8318226` generic flood chunks | `partial` / `insufficient` (never `adequate`) | `factual_attribute:shelter_capacity`, `schedule_scope:implementation_timeline` | `insufficient_evidence` (`diagnostic_only=True`) |
| **R52V-DEF-004** | `R51-Q17` | `"What maintenance schedule applies to the Atlantis Subsea Flood Barrier?"` | `DOC-47556119c8318226` generic flood chunks; `matched_entities == []` | `insufficient` (never `adequate`) | `topic_relevance`, `target_entity:atlantis subsea flood barrier`, `schedule_scope:maintenance_schedule` | `insufficient_evidence` (`diagnostic_only=True`) |

### 2.2 Positive Controls & Existing Live Read-Only Integration Checks

| Run ID | R5.1 Ref / Test | Verbatim Query String | Expected `coverage_status` | Expected `missing_requirements` | Expected Downstream Eligibility (`r4.1`) |
|---|---|---|---|---|---|
| **R52V-POS-001** | `R51-Q01` | `"What is a flash flood and which areas are affected?"` | `adequate` | `[]` | `grounded_synthesis` |
| **R52V-POS-002** | `R51-Q02` | `"Why do densely populated urban areas and storm drains suffer flash floods?"` | `adequate` | `[]` | `grounded_synthesis` |
| **R52V-POS-003** | `R51-Q03` | `"What protective measures and flood safety rules are recommended for flash floods?"` | `adequate` | `[]` | `grounded_synthesis` |
| **R52V-POS-004** | `R51-Q04` | `"What role do levees and dams play in flash flood risk?"` | `adequate` | `[]` | `grounded_synthesis` |
| **R52V-POS-005** | `R51-Q05` | `"How can communities prepare for flash floods through safety plans?"` | `adequate` | `[]` | `grounded_synthesis` |
| **R52V-POS-006** | `R51-Q06` | `"What makes flash floods dangerous for drivers and vehicles?"` | `adequate` | `[]` | `grounded_synthesis` |
| **R52V-RO-INT** | `tests/integration/test_aura_retrieval_readonly.py` | Existing `3` read-only AuraDB tests (`-m integration -k test_aura_retrieval_readonly`) | All `3` pass | N/A | Preserves live read-only retrieval contract |

*(Note: `R51-Q10`..`Q16` and `R51-Q18` may also be optionally re-queried read-only to verify zero regression on live non-adequate controls.)*

---

## 3. Execution Protocol & Acceptance Criteria for `R5.2-V`

1. **Preflight Check:** Verify `.env` AuraDB connection credentials without printing secrets; capture pre-run `GraphReadService.get_dashboard_summary()` & `get_graph_summary()` counts.
2. **Execute Read-Only Live Suite:**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests/integration/test_aura_retrieval_readonly.py -m integration -v
   ```
3. **Execute Scoped 10-Query Live Rerun Script (Read-Only):**
   - Run `RetrievalPipeline(conn, settings, embedder=...).retrieve(query, top_k=5)` for `R51-Q07`, `Q08`, `Q09`, `Q17` and positive controls `R51-Q01`..`Q06`.
   - Pass each `RetrievalContext` through `adapt_retrieval_to_agent_input(...)` and `build_deterministic_abstention_output(...)` (for `INSUFFICIENT_EVIDENCE` cases).
   - Compare retrieved chunk IDs, scores, and entity resolution against `R51_ACTUAL_RETRIEVAL_RESPONSES.json` to confirm any change is strictly in `evidence_coverage` / `missing_requirements` / `eligibility` rather than threshold alteration.
4. **Postflight Check & Report:**
   - Re-verify AuraDB counts (`32` nodes, `48` relationships, `1` document, `3` chunks, `16` entities) — zero mutations.
   - Re-verify `R5_1_ACTUAL_GRAPHRAG_SAMPLES/*` SHA-256 hashes — zero modifications.
   - Record live `R5.2-V` pass/fail acceptance in `docs/stages/stage8r/R5_2_V_*`. Only after `R5.2-V` passes does R5.2-C achieve **live** acceptance.
