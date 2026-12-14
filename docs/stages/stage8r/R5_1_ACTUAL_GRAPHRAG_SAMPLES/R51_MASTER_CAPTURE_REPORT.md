# R51 Master Capture Report: Actual GraphRAG Responses and Canonical Inputs

**Stage:** R5.1 — Actual GraphRAG Response Capture and Canonical Agent Input Sample Collection  
**Database Target:** Neo4j AuraDB Free `d6cee752` (strictly read-only; zero writes)  
**LLM Inference:** Intentionally NOT invoked (`BLOCKED / PENDING` on Colab Qwen)  
**Production Code Changes:** Zero (`0` files modified in `src/` or `tests/`)  

---

## 1. Corpus & Execution Scope

Live read-only inventory (`R51_READONLY_CORPUS_INVENTORY.json`) established the actual state of `d6cee752`:
- **Totals:** `32` nodes, `48` relationships, `17` ONLINE indexes (`chunk_embedding` 384-dim cosine VECTOR, `chunk_text_index` FULLTEXT, `2` LOOKUP, `13` RANGE/unique).
- **Documents & Chunks:** `1` real fixture document (`DOC-47556119c8318226`, `"Floods"`, `data/raw/Floods.pdf`, `pdf_fixture_controlled`) with `3` indexed chunks on physical pages `3`, `4`, and `10` (out of 33 total chunks in `Floods.pdf`). External `ORACLE-Dataset` (10 PDFs / 1,683 audited pages) remains uningested.
- **Entities & Relationships:** `16` domain entities (`Infrastructure`[8], `Zone`[4], `Risk`[2], `Mitigation`[1], `Policy`[1]), `0` `Budget` nodes, `0` `Project` nodes; `5` domain relationships (`HAS_RISK`[3], `AFFECTS`[2]), `0` `FUNDS`/`REGULATES`/`APPLIES_TO` edges, plus provenance edges (`MENTIONS`[22], `SUPPORTED_BY`[6], `ABOUT`[6], `DERIVED_FROM`[6], `CONTAINS`[3]).
- **Claims & Evidence:** `6` `Claim` nodes linked 1-to-1 to `6` `Evidence` nodes (`supports=True`, lacking backfilled `SUPPORTED_BY.polarity` edge property; zero `contradicts` or `uncertain` records).

---

## 2. Capture Counts & Origin Classification

- `live_readonly_retrieval`: **18** distinct queries executed via `RetrievalPipeline.retrieve(query, top_k=5)` + **3** matching API calls (`POST /api/v1/retrieval/search` on `R51-Q01`, `R51-Q11`, `R51-Q16`).
- `captured_retrieval_derived_agent_input`: **19** locally derived `CanonicalAgentInput` instances (`18` primary queries + multi-role reuse `AGIN-R51-Q03-RA` reusing `R51-Q03` without repeating DB queries), spanning all 5 `SpecialistRole` values.
- `captured_retrieval_derived_budget_variant`: **6** derived budget variants across `R51-Q01` (`risk_analysis`) and `R51-Q03` (`infrastructure_planning`) at `1200`, `65`, and `5` token budgets.
- `offline_replayed_capture`: **0** | `synthetic_control`: **0** (reserved for R5.2).

---

## 3. Observed Status Distributions & Timings (Small-Sample Scope Only)

| Metric | Observed Distribution / Values |
|---|---|
| **Cold Pipeline/AppState Init** | `43,316.95 ms` (includes CPU `all-MiniLM-L6-v2` load, warm vector probe, and Neo4j entity catalog refresh) |
| **Warm Live Query Duration (`n=18`)** | `min = 802.08 ms`, `median = 1,459.64 ms`, `max = 2,186.97 ms` (small-sample `n=18` on 3-chunk corpus; P95 is omitted as non-representative; measures retrieval only, not future LLM reasoning) |
| **Failure Count** | `0` failed retrieval calls (`18/18` returned structured `RetrievedContext`; `3/3` API calls returned HTTP `200`) |
| **Retrieval Status (`18` live queries)** | `success=10`, `insufficient_evidence=4`, `no_relevant_context=4` |
| **Coverage Status (`18` live queries)** | `adequate=10`, `partial=2`, `scope_mismatch=2`, `no_relevant_candidates=4` |
| **`CanonicalAgentInput` Eligibility (`19` derived)** | `grounded_synthesis=11`, `insufficient_evidence=8` |
| **Budget Variants Eligibility (`6` derived)** | `grounded_synthesis=2` (`1200` tokens), `qualified_synthesis_only=2` (`65` tokens), `insufficient_evidence=2` (`5` tokens) |

---

## 4. Documented Live Anomalies & Limitations

1. **Over-Permissive Upstream Applicability (`R51-Q07`, `R51-Q08`, `R51-Q09`, `R51-Q17`):** Four queries requesting absent Kochi rainfall figures, storm-drain hydraulic capacities, emergency shelter counts, or a nonexistent `"Atlantis Subsea Flood Barrier"` still returned `retrieval_status="success"` / `coverage_status="adequate"` (`grounded_synthesis`) because general flood tokens (`flash flood`, `storm drains`, `community safety plan`, `flood`) matched the 3 ingested `Floods.pdf` chunks cleanly under vector/keyword retrieval without detecting absent specific qualifiers. Recorded honestly without altering thresholds.
2. **Neo4j Property/Deprecation Notices:** Live Cypher execution logged DBMS warnings for un-backfilled `sb.polarity` (`SUPPORTED_BY` edge property absent; 1-to-1 `Evidence.supports=True` resolved polarity inside adapter) and deprecated `db.index.vector.queryNodes` / `db.index.fulltext.queryNodes` procedure calls.
3. **Unavailable Live Categories:** No genuine positive `budget_prioritization` synthesis sample exists (corpus has `0` Budget/Project/FUNDS records), and no `CONTRADICTS`/unresolved conflict or deferred entity samples exist in AuraDB `d6cee752`.
