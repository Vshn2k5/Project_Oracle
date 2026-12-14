# Project Oracle — R5.2-V Read-Only Execution and Integrity Report

**Stage:** `R5.2-V` (Scoped Read-Only Live AuraDB Verification)  
**Database Target:** Neo4j AuraDB Free `d6cee752` (`Neo4j/5.27-aura`)  
**Execution Guarantees:** Strictly read-only (`readonly_mode = true`), zero graph/schema writes, zero live LLM calls (`live_llm_invoked = false`), zero dependency installs, zero git mutations, zero secret disclosure

---

## 1. Read-Only Execution Path Proof

Static inspection during `preflight` verified that every code path invoked during `R5.2-V` is strictly non-mutating:

1. **Neo4j Connection & Lifecycle ([connection.py](file:///D:/Project_new/Project/src/knowledge_graph/connection.py)):**
   - `Neo4jConnection.read_session()` opens sessions with `default_access_mode=READ_ACCESS` (`neo4j.READ_ACCESS` routing).
   - `Neo4jConnection.check_health()` executes `RETURN 1` and `SHOW INDEXES` exclusively inside `read_session()` + `execute_read()`.
   - `DatabaseLifecycleManager.startup(verify=True)` runs `verify_connectivity()` only and executes **no** schema initialization or index/constraint writes.
2. **Retrieval & Graph Read Services ([pipeline.py](file:///D:/Project_new/Project/src/retrieval/pipeline.py), [controlled.py](file:///D:/Project_new/Project/src/ingestion/controlled.py)):**
   - `EntityResolver`, `VectorRetriever`, `KeywordRetriever`, `GraphRetriever`, `ContextBuilder`, and `GraphReadService` all execute Cypher queries exclusively through `read_session()` + `execute_read()`. Zero `CREATE`, `MERGE`, `SET`, `DELETE`, `REMOVE`, or `apply_schema` calls exist on the retrieval path.
3. **FastAPI Lifespan & Route ([main.py](file:///D:/Project_new/Project/src/api/main.py), [lifespan.py](file:///D:/Project_new/Project/src/api/lifespan.py), [retrieval.py](file:///D:/Project_new/Project/src/api/routes/retrieval.py)):**
   - `build_app_state()` calls `DatabaseLifecycleManager.startup(verify=True)`, instantiates `KnowledgeGraphRepository(conn, owns_connection=False)` (no writes or schema init in `__init__`), instantiates `GraphReadService(conn)`, runs `EntityResolver.refresh()` (`read_session()`), warms up the local CPU embedder, and wires `RetrievalPipeline`.
   - `POST /api/v1/retrieval/search` invokes `pipeline.retrieve(...)` with zero write hooks, confirming `TestClient(create_app(...))` is safe for read-only live verification.
4. **Credential Hygiene:** `.env` presence for AuraDB target `d6cee752` was verified without printing `NEO4J_URI` hostnames, passwords, or API credentials in any log, report, or JSON/CSV artifact.
5. **Zero Live LLM Calls:** Neither Qwen nor Gemini was invoked (`live_llm_invoked = false` in all retrieval, adapter, abstention, and API records).

---

## 2. Pre-Run vs. Post-Run AuraDB `d6cee752` Snapshot Comparison

Both preflight (`preflight_database_counts`) and postflight (`postflight_database_counts` in [R52V_LIVE_RETRIEVAL_RESPONSES.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_V_LIVE_VERIFICATION/R52V_LIVE_RETRIEVAL_RESPONSES.json)) queried `d6cee752` via `GraphReadService` and read-only Cypher `SHOW INDEXES`:

| Metric | Preflight Snapshot | Postflight Snapshot | Exact Match? |
|---|---:|---:|---|
| `database_target` | `d6cee752` | `d6cee752` | `True` |
| `server_agent` | `Neo4j/5.27-aura` | `Neo4j/5.27-aura` | `True` |
| `connected` / `ready` | `True` / `True` | `True` / `True` | `True` |
| `total_nodes_count` | `32` | `32` | `True` |
| `total_relationships_count` | `48` | `48` | `True` |
| `documents_count` | `1` | `1` | `True` |
| `document_ids` | `["DOC-47556119c8318226"]` | `["DOC-47556119c8318226"]` | `True` |
| `document_title` / `source` | `"Floods"` / `"data/raw/Floods.pdf"` | `"Floods"` / `"data/raw/Floods.pdf"` | `True` |
| `chunks_count` | `3` | `3` | `True` |
| `claims_count` | `6` | `6` | `True` |
| `evidence_count` | `6` | `6` | `True` |
| `entities_count` | `16` | `16` | `True` |
| `domain_relationships_count` | `5` | `5` | `True` |
| `entity_types_count` / `relationship_types_count` | `5` / `7` | `5` / `7` | `True` |
| `indexes_total` / `indexes_online` | `17` / `17` | `17` / `17` | `True` |
| `vector_index_state` / `fulltext_index_present` | `ONLINE` / `True` | `ONLINE` / `True` | `True` |

**Result:** `exact_match_with_preflight = true` (`0` nodes, `0` relationships, `0` documents, and `0` index states altered across `3` pytest integration tests + `10` direct queries + `3` API queries).

---

## 3. SHA-256 Integrity Verification (`16 / 16` Files Unchanged)

Preflight recorded SHA-256 digests for `16` protected files (`6` core `src/`/`tests/` files + all `10` files under `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/`) in `pre_r52v_hashes.json`. Postflight re-hashed all `16` files (`checked_files_count = 16`, `mismatches = []`, `all_match_preflight = true`):

| File Path | Verified SHA-256 Digest (Pre & Post R5.2-V Identical) |
|---|---|
| [src/retrieval/applicability.py](file:///D:/Project_new/Project/src/retrieval/applicability.py) | `768ca8c2a53b38a2299e66867d824d37b20ca94f36f931d5d6a9434e94d75871` |
| [src/retrieval/query_analyzer.py](file:///D:/Project_new/Project/src/retrieval/query_analyzer.py) | `98bd5bdc155c164a8329e4ec722d0b71821037efda1cf92d6553056ddfdc1105` |
| [src/retrieval/pipeline.py](file:///D:/Project_new/Project/src/retrieval/pipeline.py) | `ce8588d0028ae4d07b60a2b3695d75fa16be6d0053582b69f6e086d318c5af14` |
| [src/agents/input_adapter.py](file:///D:/Project_new/Project/src/agents/input_adapter.py) | `c4dc54cdaac19872222b53bfea60e2c75a7fb9edd148c7443945711e2a713d43` |
| [tests/test_r5_2_controlled_agent_fixtures.py](file:///D:/Project_new/Project/tests/test_r5_2_controlled_agent_fixtures.py) | `519d100e316db7b94fcc4befdfc2728934dadd00435b2e15c7dd285883fbd91b` |
| [tests/test_r5_2_c_evidence_sufficiency.py](file:///D:/Project_new/Project/tests/test_r5_2_c_evidence_sufficiency.py) | `a70fa6bdb1bf7e322085f4d9c2503b7b44604ea1729c860fe8ef89bfc049c32a` |
| [R51_ACTUAL_RETRIEVAL_RESPONSES.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_ACTUAL_RETRIEVAL_RESPONSES.json) | `e888f79c27a0d73f1e3ff5b2492ed06824cba855b364e96df4e150578bc27a47` |
| [R51_BUDGET_VARIANT_SAMPLES.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_BUDGET_VARIANT_SAMPLES.json) | `784e4f69b1d20705ffc0b8f38f63662a3b4c036a1bea526d9cd6e415de3ead44` |
| [R51_CANONICAL_AGENT_INPUT_SAMPLES.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_CANONICAL_AGENT_INPUT_SAMPLES.json) | `083c34786c046fbe6ad949e2eb16139af4b9bf3ed4d6e33e7f1bd0164d4e263e` |
| [R51_CAPTURE_VALIDATION_AND_INTEGRITY_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_CAPTURE_VALIDATION_AND_INTEGRITY_REPORT.md) | `40bc9db5f6b30556326a33e30ac549bbaa139f7dd724551ca850969a1a3f1e79` |
| [R51_FIELD_MAPPING_AND_CAPTURE_GUIDE.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_FIELD_MAPPING_AND_CAPTURE_GUIDE.md) | `2b97ae6c8f7c4cfcaa4da6db2c88deaf884caa90bf99010e816f1135487d9648` |
| [R51_MASTER_CAPTURE_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_MASTER_CAPTURE_REPORT.md) | `1165b5d47882ce2436969acef493e739d767e208b1931403464f7dc3021293db` |
| [R51_QUERY_WORKLOAD_AND_RATIONALE.csv](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_QUERY_WORKLOAD_AND_RATIONALE.csv) | `69d39fc1fa1fae360bef82427543e82126ce4700b128b8f7942b0bae5017e7b7` |
| [R51_R5_2_FIXTURE_DEPENDENCY_REPORT.md](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_R5_2_FIXTURE_DEPENDENCY_REPORT.md) | `a6c41cfcb6e37dbbd6bbf66a30d7b1255965489fb223a7f2763d22ae4800a98e` |
| [R51_READONLY_CORPUS_INVENTORY.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_READONLY_CORPUS_INVENTORY.json) | `708bcac1347d45bff26ae2919798db2471b2c2666f423345745d1cd78326d0d6` |
| [R51_SAMPLE_MANIFEST.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_SAMPLE_MANIFEST.json) | `c80a40b665fd52369773945c39a76663b7db1b560418d519d53fbf211cd3ce00` |

Protected sibling directories (`docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/*`, `docs/stages/stage8r/R5_2_C_EVIDENCE_SUFFICIENCY/*`, `Oracle-Team-Repo`, and `D:\Project_new\ORACLE-Dataset`) also remained completely unmodified.

---

## 4. Integration Test Scope & Withheld Mutating Tests (`13` Withheld)

Of the `18` total tests collected under `tests/integration/`:

| Integration Test File | Test Count | R5.2-V Execution Status | Notes |
|---|---:|---|---|
| [tests/integration/test_aura_retrieval_readonly.py](file:///D:/Project_new/Project/tests/integration/test_aura_retrieval_readonly.py) | `3` | **EXECUTED — `3 passed` (`137.64s`)** | Strictly read-only live AuraDB retrieval & `GraphReadService` checks |
| `tests/integration/test_neo4j_connection.py` | `2` | **WITHHELD** | Out of scoped read-only runner target |
| [tests/integration/test_neo4j_repository.py](file:///D:/Project_new/Project/tests/integration/test_neo4j_repository.py) | `11` | **WITHHELD (`mutating`)** | Includes `TestRepositoryWrite`, `TestRepositoryRead` (`test_write_then_read_document`), `TestRepositoryBatch` |
| [tests/integration/test_neo4j_schema.py](file:///D:/Project_new/Project/tests/integration/test_neo4j_schema.py) | `2` | **WITHHELD (`mutating`)** | `TestSchemaApplication` (`apply_schema` DDL/index mutations) |
| **Total Integration Tests** | **`18`** | **`3` passed, `13` mutating withheld (`15` total withheld)** | Zero graph or schema writes executed |
