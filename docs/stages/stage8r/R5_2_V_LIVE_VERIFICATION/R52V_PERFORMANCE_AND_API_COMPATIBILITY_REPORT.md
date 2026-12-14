# Project Oracle — R5.2-V Performance and API Compatibility Report

**Stage:** `R5.2-V` (Scoped Read-Only Live AuraDB Verification)  
**Database Target:** Neo4j AuraDB Free `d6cee752` (`3` chunks, `1` document `DOC-47556119c8318226`, `32` nodes, `48` relationships)  
**Embedding Model:** `all-MiniLM-L6-v2` (`384`-dim CPU)  
**LLM Inference Latency Included:** **Zero (`0 ms`, `live_llm_invoked = false`)**  
**Source Artifacts:** [R52V_LIVE_RETRIEVAL_RESPONSES.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_V_LIVE_VERIFICATION/R52V_LIVE_RETRIEVAL_RESPONSES.json), [R52V_AGENT_ELIGIBILITY_AND_ABSTENTION_RESULTS.json](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_V_LIVE_VERIFICATION/R52V_AGENT_ELIGIBILITY_AND_ABSTENTION_RESULTS.json), [R52V_BEFORE_AFTER_LIVE_COMPARISON.csv](file:///D:/Project_new/Project/docs/stages/stage8r/R5_2_V_LIVE_VERIFICATION/R52V_BEFORE_AFTER_LIVE_COMPARISON.csv)

---

## 1. Cold Initialization Breakdown (Measured Separately)

Cold process initialization was measured separately prior to the `10`-query warm retrieval workload:

| Initialization Step | Elapsed (ms) | Share of Cold Init | Notes |
|---|---:|---:|---|
| `Settings.from_environment()` | `9.56` | `0.02%` | Loads `.env` and validates settings |
| `DatabaseLifecycleManager.startup(verify=True)` | `4,009.73` | `9.33%` | Neo4j AuraDB TLS handshake + `verify_connectivity()` |
| `create_embedder(settings)` (`all-MiniLM-L6-v2`) | `37,577.82` | `87.48%` | Local CPU SentenceTransformer model load |
| `embedder.embed_text("flood risk")` | `63.06` | `0.15%` | One-time CPU allocator/JIT warmup |
| `RetrievalPipeline(...)` | `0.13` | `<0.01%` | Retriever/fusion/context-builder wiring |
| `entity_resolver.refresh(force=False)` | `1,296.57` | `3.02%` | Read-only load of `16` graph entities from `d6cee752` |
| **Total Cold Initialization** | **`42,956.93`** | **`100.00%`** | Comparable to R5.1 cold init (`43,316.95 ms`) |

*(Note: Separate FastAPI `TestClient(create_app(settings=settings, embedder=embedder))` lifespan startup reusing the pre-loaded `embedder` took `2,532.53 ms` with `app_startup_errors = {}`.)*

---

## 2. Warm Retrieval, Applicability, Adapter & Abstention Summary (`n=10`)

After cold initialization and entity catalog warmup, all `10` verbatim R5.1 queries (`4` negative controls + `6` positive controls) were executed sequentially via `RetrievalPipeline.retrieve(query, top_k=5)`, followed by `adapt_retrieval_to_agent_input(...)` (`n=10`) and `build_deterministic_abstention_output(...)` (`n=4` negative controls):

| Stage / Component | Call Count (`n`) | Min (ms) | Median (ms) | Mean (ms) | Max (ms) | Zero LLM Latency? |
|---|---:|---:|---:|---:|---:|---|
| **Total Warm Retrieval (`RetrievalPipeline.retrieve`)** | `10` | `1,705.93` | `3,269.66` | `3,910.35` | `7,841.69` | Yes (`0 ms`) |
| **Applicability (`assess_evidence_coverage` / `applicability_ms`)** | `10` | `2.23` | `10.36` | `11.01` | `25.79` | Yes (`0 ms`) |
| **Downstream Adapter (`adapt_retrieval_to_agent_input`)** | `10` | `1.85` | `4.78` | `5.94` | `21.83` | Yes (`0 ms`) |
| **Deterministic Abstention (`build_deterministic_abstention_output`)** | `4` | `0.31` | `0.62` | `0.73` | `1.38` | Yes (`0 ms`) |

---

## 3. Per-Query Component Latency Breakdown & R5.1 Comparison

Every live call recorded `component_latencies_ms` directly from `RetrievalPipeline.retrieve`:

| Run ID | R5.1 Ref | Control | Analysis (ms) | Vector (ms) | Keyword (ms) | Graph (ms) | Fusion (ms) | Context Builder (ms) | Applicability (ms) | R5.2-V Total (ms) | R5.1 Total (ms) | Adapt (ms) | Abstain (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **R52V-DEF-001** | `R51-Q07` | Neg | `4.73` | `612.21` | `790.40` | `684.49` | `0.17` | `1,280.32` | `25.79` | **`3,398.40`** | `2,154.86` | `21.83` | `0.74` |
| **R52V-DEF-002** | `R51-Q08` | Neg | `0.48` | `746.64` | `517.16` | `958.31` | `0.14` | `2,696.79` | `12.08` | **`4,931.86`** | `1,314.01` | `5.00` | `0.50` |
| **R52V-DEF-003** | `R51-Q09` | Neg | `0.62` | `1,304.93` | `759.58` | `626.21` | `0.16` | `435.57` | `13.58` | **`3,140.93`** | `1,359.72` | `5.64` | `0.31` |
| **R52V-DEF-004** | `R51-Q17` | Neg | `0.48` | `709.04` | `677.96` | `0.01` | `0.18` | `1,317.71` | `8.63` | **`2,714.26`** | `1,258.22` | `3.04` | `1.38` |
| **R52V-POS-001** | `R51-Q01` | Pos | `0.47` | `1,384.10` | `774.16` | `774.48` | `0.15` | `518.96` | `2.23` | **`3,454.75`** | `2,186.97` | `4.61` | — |
| **R52V-POS-002** | `R51-Q02` | Pos | `0.44` | `606.98` | `363.71` | `354.32` | `0.18` | `375.51` | `4.62` | **`1,705.93`** | `1,479.51` | `3.89` | — |
| **R52V-POS-003** | `R51-Q03` | Pos | `0.33` | `550.23` | `420.93` | `3,440.76` | `0.13` | `2,489.21` | `6.40` | **`6,908.16`** | `1,439.77` | `3.62` | — |
| **R52V-POS-004** | `R51-Q04` | Pos | `0.26` | `2,874.72` | `3,124.46` | `615.95` | `0.15` | `1,220.87` | `5.02` | **`7,841.69`** | `1,636.71` | `1.85` | — |
| **R52V-POS-005** | `R51-Q05` | Pos | `0.29` | `793.98` | `753.80` | `678.52` | `0.12` | `472.42` | `12.08` | **`2,711.40`** | `1,886.93` | `4.97` | — |
| **R52V-POS-006** | `R51-Q06` | Pos | `0.38` | `481.10` | `347.99` | `523.46` | `0.12` | `923.25` | `19.63` | **`2,296.15`** | `1,728.25` | `4.94` | — |

### Latency Attribution Observation
- **Applicability Is Not the Bottleneck:** Across all `10` queries, `applicability_ms` accounted for only `2.23`–`25.79 ms` (`0.06%`–`0.86%` of total warm duration), and `fusion_ms` accounted for `0.12`–`0.18 ms`.
- **Database WAN / Cloud Round-Trip Dominance:** `98.8%`+ of warm retrieval duration came from the four sequential Neo4j AuraDB Free network queries (`vector_ms` + `keyword_ms` + `graph_ms` + `context_builder_ms`). Latency spikes in `R52V-POS-004` (`vector_ms=2,874.72`, `keyword_ms=3,124.46`) and `R52V-POS-003` (`graph_ms=3,440.76`, `context_builder_ms=2,489.21`) reflect AuraDB Free cloud/WAN variance compared to R5.1 (`1,258.22`–`2,186.97 ms`), not CPU applicability logic.

---

## 4. FastAPI `TestClient` API Compatibility & Latency Comparison

`TestClient(create_app(settings=settings, embedder=embedder))` executed read-only lifespan startup (`2,532.53 ms`, `app_startup_errors = {}`) and dispatched `POST /api/v1/retrieval/search` (`top_k=5`) for `3` representative queries (`2` negative controls, `1` positive control):

| Run ID | R5.1 Ref | HTTP | API Total (ms) | Direct Total (ms) | API vs. Direct Delta (ms) | API `applicability_ms` | `coverage_status` Match | `missing_requirements` Match | Chunks / Claims / Evidence Match |
|---|---|---:|---:|---:|---:|---:|---|---|---|
| **R52V-DEF-001** | `R51-Q07` | `200` | `2,803.72` | `3,398.40` | `-594.68` | `21.96` | `True` (`partial`) | `True` | `True` / `True` / `True` |
| **R52V-DEF-004** | `R51-Q17` | `200` | `2,571.65` | `2,714.26` | `-142.61` | `5.45` | `True` (`insufficient`) | `True` | `True` / `True` / `True` |
| **R52V-POS-001** | `R51-Q01` | `200` | `3,220.37` | `3,454.75` | `-234.38` | `4.88` | `True` (`adequate`) | `True` | `True` / `True` / `True` |

All `3 / 3` FastAPI responses returned HTTP `200`, matched direct `RetrievalPipeline.retrieve` `100%` on `retrieval_status`, `coverage_status`, `missing_requirements`, `conclusion_readiness`, `chunk_ids`, `claim_ids`, and `evidence_ids`, and emitted matching `warnings` for insufficient coverage.

---

## 5. Comparison Against the 3-Second (`3,000 ms`) Pilot Target

- **Observed Result vs. `3,000 ms` Target:**
  - Direct warm retrieval (`n=10`): `4 / 10` queries completed under `3,000 ms` (`R52V-DEF-004`, `R52V-POS-002`, `R52V-POS-005`, `R52V-POS-006`); `6 / 10` exceeded `3,000 ms` (median `3,269.66 ms`, mean `3,910.35 ms`, max `7,841.69 ms`).
  - FastAPI `TestClient` (`n=3`): `2 / 3` queries completed under `3,000 ms` (`R51-Q07` at `2,803.72 ms`, `R51-Q17` at `2,571.65 ms`); `1 / 3` exceeded `3,000 ms` (`R51-Q01` at `3,220.37 ms`).
- **Mandatory Small-Sample & Scope Caveats:**
  1. **Small-Sample (`n=10`) Caveat:** This workload comprises only `10` queries on a `3`-chunk single-document AuraDB Free instance (`DOC-47556119c8318226`). Tail percentiles such as P95/P99 are omitted as statistically non-representative on `n=10`.
  2. **Zero LLM Inference Latency Included:** Every measurement in this report reflects retrieval, applicability, adaptation, and deterministic abstention only (`live_llm_invoked = false`). Future end-to-end specialist agent latency will additionally include Qwen (`qwen3.5-9b`) generation and `/tokenize` checks.
  3. **Performance Verdict:** Performance against the `3,000 ms` pilot target is **PROVISIONAL / VARIANCE-EXPOSED** due to Neo4j AuraDB Free WAN round-trip jitter (`vector` + `keyword` + `graph` + `context_builder` executed sequentially over remote TLS), whereas the R5.2-C applicability logic itself contributes only `2.23`–`25.79 ms` (`10.36 ms` median).
