# PROJECT ORACLE — STAGE 5: KNOWLEDGE EXTRACTION QUALITY REMEDIATION & ONTOLOGY-AWARE VALIDATION REPORT

> **Report Date:** 2026-12-03 (Updated for Stage 5.1 Completeness, Provenance & Git Deployment Remediation)  
> **Workspace:** `d:\Project_new\Project`  
> **Final Verdict:** **`B. QUALITY GATE IMPLEMENTED — LIVE SEMANTIC VALIDATION PENDING.`** *(Stage 5 v3.0 live results confirmed token-budget compliance with 0 truncations and high entity/relationship precision on Ward 12 & Policy examples, while exposing false abstention on `Floods.pdf` Page 4, 0 claims/Evidence across all 4 examples, and a budget-only quote on Ward 12 `ADDRESSES`. All Stage 5.1 fixes are implemented and verified across **179/179** unit tests; awaiting developer Git push & remote execution of Cells `[17]`–`[18]`.)*  
> **Primary Deliverables:**  
> - [src/extraction/ontology.py](file:///d:/Project_new/Project/src/extraction/ontology.py) (Authoritative ontology matrix, symbolic checks, traceable evidence matcher, quality gate models)  
> - [src/extraction/prompts.py](file:///d:/Project_new/Project/src/extraction/prompts.py) (Compressed domain-aware prompts `oracle-flood-extraction-v3.0`, genuine compact mode, `inspect_prompt_construction`)  
> - [src/extraction/evaluation.py](file:///d:/Project_new/Project/src/extraction/evaluation.py) (Deterministic evaluation metrics + `run_resilient_evaluation_batch`)  
> - [src/extraction/llm.py](file:///d:/Project_new/Project/src/extraction/llm.py) (Domain-agnostic provider, per-attempt token telemetry, non-improving retry guard)  
> - [src/extraction/pipeline.py](file:///d:/Project_new/Project/src/extraction/pipeline.py) (Ontology-aware validation, Knowledge Quality Gate, Strategy C sentence-boundary segmentation fallback)  
> - [tests/fixtures/flood_extraction_reference.json](file:///d:/Project_new/Project/tests/fixtures/flood_extraction_reference.json) (Manually annotated 4-passage reference dataset)  
> - [tests/test_extraction_quality_gate.py](file:///d:/Project_new/Project/tests/test_extraction_quality_gate.py) & [tests/test_token_budget_remediation.py](file:///d:/Project_new/Project/tests/test_token_budget_remediation.py) (**171/171** unit tests passing)  
> - [artifacts/oracle_extraction_bundle_v3.zip](file:///d:/Project_new/Project/artifacts/oracle_extraction_bundle_v3.zip) (Non-sensitive v3.0 bundle with `bundle_manifest.json` SHA-256 provenance)  
> - [LLM.ipynb](file:///d:/Project_new/Project/LLM.ipynb) (Cell `[15]` baseline preserved; Cell `[16]` updated for v3.0 `/tokenize` profiling & resilient evaluation)

---

## 1. Original Semantic Failure Analysis (Preserved Baseline Evidence)

Live execution of Cell `[15]` (`exec=35`, preserved untouched in [LLM.ipynb](file:///d:/Project_new/Project/LLM.ipynb)) against `qwen3.5-9b` (`vllm==0.29.0`, `max_model_len=2048`, `structured_outputs`) confirmed API/JSON/schema compliance while exposing severe semantic extraction defects:

| Baseline Test | Tokens / Latency | Schema Valid | Observed Semantic Failures |
|---|---|---|---|
| **Synthetic Passage** (`Ward 12 ... INR 25 lakh`) | `206` prompt / `449` comp / `655` total; `12.503s`; `finish=stop` | Yes | 1. `municipal engineering department` forced into `Infrastructure` (out-of-ontology organization).<br>2. `Ward 12 -[:FUNDS]-> drainage rehabilitation project` (invalid source type + unconfirmed estimated budget).<br>3. `Ward 12 -[:LOCATED_IN]-> monsoon flooding` (invalid target `Risk` for `LOCATED_IN`).<br>4. `municipal engineering department -[:FUNDS]-> blocked stormwater drains` (invalid source/target + fabricated funding).<br>5. Uniform `confidence=0.9` across all items. |
| **Real PDF Chunk** (`data/raw/Floods.pdf`, `DOC-47556119c8318226-P04-C0006`, Page 4) | `420` prompt / `1021` comp / `1441` total; `29.366s`; `finish=stop` | Yes | 1. **Total entity category collapse:** all **22/22** entities classified as `Infrastructure`, including `rain`, `flash flood`, `cities`, `ground`, `United States`, and natural rivers.<br>2. **Total relationship collapse:** all **5/5** relationships classified as `FUNDS` (`Rain/Buildings/Storm drains/Levees/Dams -[:FUNDS]-> flash flood`).<br>3. **Evidence mismatch:** 4 relationship quotes + 1 claim quote failed naive substring matching against raw PDF text containing mid-sentence `\n` line breaks.<br>4. Uniform `confidence=0.9` across all items. |

Zero operational Neo4j writes occurred.

---

## 2. Confirmed & Suspected Root Causes

1. **Confirmed Primary Cause — Missing Ontology Definitions in Prompt Under Constrained Decoding:**
   - Under vLLM's `structured_outputs={"json": schema}`, XGrammar enforces the JSON schema via logit masking at decode time, so **the model does not see field descriptions or enum definitions in its prompt context**.
   - Stage 4's prompt (`OpenAICompatibleLLMProvider._build_extraction_messages`) omitted the 7 entity type definitions, omitted the 8 relationship types and their domain/range directions, and mentioned `"infrastructure planning"` in sentence 1—priming `Infrastructure` and causing Qwen3.5-9B (`temperature=0.0`, `enable_thinking=False`) to collapse 22/22 PDF entities into `Infrastructure` and 5/5 relationships into `FUNDS`.
2. **Confirmed Secondary Cause — Hard PDF Line Wraps Breaking Naive Substring Evidence Checks:**
   - Inspection of the exact `repr()` of `DOC-47556119c8318226-P04-C0006` confirmed mid-sentence `\n` line breaks (e.g., `"storm drains may become\noverwhelmed and flood roads and buildings"`, `"The\nUnited States has about 76,000 dams, and about 80 percent of those are of\nearthfill construction"`). Compact single-line JSON emits spaces instead of raw `\n`, causing exact verbatim quotations to fail naive `quote in chunk.text`.
3. **Confirmed Tertiary Cause — Absence of Symbolic Ontology & Quality-Gate Enforcement:**
   - `ExtractionPipeline` previously verified only endpoint existence and returned every schema-valid relationship directly to `IngestionOrchestrator`, with no domain/range matrix, no directionality check, no proposed-vs-approved funding guard, no out-of-ontology entity check, and no quarantine gate.
4. **Confirmed Structural Cause — Ontology Coverage Gaps (Section 3):**
   - Forcing non-represented concepts (`Organization`, `WeatherEvent`, `NaturalFeature`, causal links, estimated budgets) into the 7 entity / 8 relationship schema without explicit abstention instructions encouraged hallucinated labels.

---

## 3. Authoritative Ontology Audit & Coverage Gaps

### 3.1 Authoritative Entity & Relationship Matrix (Aligned with [src/knowledge_graph/repository.py](file:///d:/Project_new/Project/src/knowledge_graph/repository.py))
No Neo4j schema changes were performed.

| Relationship Type | Authoritative `(Source -> Target)` Types | Directionality & Evidence Policy |
|---|---|---|
| `HAS_RISK` | `Zone -> Risk` | Geographic zone exposed to a flood hazard (never reversed). |
| `AFFECTS` | `Risk -> Infrastructure` | Hazard impacting built physical assets. |
| `REQUIRES` | `Infrastructure -> Mitigation`, `Policy -> Mitigation` | Asset or policy requiring a mitigation measure. |
| `FUNDS` | `Budget -> Mitigation`, `Budget -> Project` | Strictly requires `Budget` source **and** explicit funding/allocation commitment (rejects `"estimated"`/`"proposed"` without approval verbs). *(Alignment note: `repository.py` defines `Budget -[:FUNDS]-> Mitigation` and `Budget -[:ALLOCATES]-> Project`, while `schemas.py` currently exposes `FUNDS` only.)* |
| `LOCATED_IN` | `Project/Infrastructure/Mitigation/Zone -> Zone` | Spatial containment in a `Zone` (target must be `Zone`; self-loops rejected). |
| `ADDRESSES` | `Project -> Risk`, `Mitigation -> Risk` | Project or mitigation reducing a risk. |
| `REGULATES` | `Policy -> Infrastructure`, `Policy -> Zone` | Formal policy regulating infrastructure or a zone. |
| `APPLIES_TO` | `Policy -> Project/Zone/Infrastructure/Mitigation` | Formal policy scope. |

### 3.2 Documented Ontology Coverage Gaps (Not Forced Into Existing Labels)
1. **Organization / Agency** (e.g., `municipal engineering department`, `FEMA`, `NOAA`) — must not be classified as `Infrastructure`.
2. **NaturalFeature / HydrologicFeature** (e.g., `rivers`, `Mississippi River`, `small streams`, `canyons`, `soil`, `ground`) — must not be classified as `Infrastructure`.
3. **WeatherEvent / HydrologicProcess / HazardFactor** (e.g., `rain`, `heavy rainfall`, `runoff`, `thunderstorms`, `snowmelt`) — must not be classified as `Infrastructure`.
4. **Causal / Contributing Relationships** (`CAUSES`, `CONTRIBUTES_TO`, `INCREASES_RISK_OF`) — not present in the 8-type extraction schema; capture via grounded `Claim` records rather than forcing `FUNDS` or `LOCATED_IN`.
5. **Estimated / Proposed Budget Qualification** — distinct from approved/allocated funding commitments (`FUNDS` / `ALLOCATES`).

### 3.3 Confidence Handling Audit (Task H)
- Inspected all `confidence` references across `src/`: currently persisted on `Claim` nodes (`src/extraction/pipeline.py` → `src/ingestion/orchestrator.py` → `src/knowledge_graph/repository.py`) and present on `Recommendation` (`src/models/agent.py`), and **unused** in retrieval ranking (`src/retrieval/`), filtering, or symbolic verification.
- Preserved existing schema fields untouched while explicitly tagging `confidence_calibration_status = "UNCALIBRATED_MODEL_REPORTED"` and emitting a warning whenever uniform confidence values (e.g., constant `0.9`) appear. No arbitrary replacement scores were invented.

---

## 4. Implemented Corrections

1. **Domain-Aware Prompt Layer ([src/extraction/prompts.py](file:///d:/Project_new/Project/src/extraction/prompts.py)) & Generic Provider Decoupling ([src/extraction/llm.py](file:///d:/Project_new/Project/src/extraction/llm.py)):**
   - Removed flood-domain instructions from generic `OpenAICompatibleLLMProvider._build_extraction_messages()` and added `messages_builder` injection so domain prompts live cleanly in `src/extraction/prompts.py` (`PROMPT_VERSION = "oracle-flood-extraction-v2.0"`).
   - Explicitly defines all 7 entity types, all 8 relationship types with strict source→target directionality, out-of-ontology abstention rules, proposed-vs-approved funding rules, and concise positive/negative examples (~450 prompt tokens, leaving >1,250 output tokens inside `max_model_len=2048`).
2. **Deterministic Ontology Validator & Conservative Evidence Matcher ([src/extraction/ontology.py](file:///d:/Project_new/Project/src/extraction/ontology.py)):**
   - `check_entity_ontology_compatibility()`: rejects organizations, weather/hydrologic/natural features, hazards, and locations forced into `Infrastructure`, and rejects currency amounts typed outside `Budget`.
   - `check_relationship_ontology_compatibility()`: enforces `RELATIONSHIP_COMPATIBILITY_MATRIX`, detects reversed directions (`REVERSED_RELATIONSHIP_DIRECTION`), forbids self-relations, detects missing endpoints, and rejects `FUNDS` when evidence mentions only `estimated`/`proposed` without approval/allocation verbs (`UNCONFIRMED_FUNDING_COMMITMENT`).
   - `match_evidence_quote()`: distinguishes `EXACT`, `NORMALIZED_EXACT` (NFKC + hyphenated line-break + whitespace collapse + outer boundary punctuation, preserving exact raw `(start, end)` span in original source text), and `UNSUPPORTED` (paraphrases rejected without fabrication).
3. **Knowledge Quality Gate ([src/extraction/pipeline.py](file:///d:/Project_new/Project/src/extraction/pipeline.py)):**
   - **Chosen Policy (`record_level_quarantine_with_chunk_threshold`):**
     - Every invalid entity, ontology-incompatible/duplicate/ungrounded relationship, and ungrounded/numerically-inconsistent claim is **quarantined** in `last_quality_gate_decision.quarantined_records` and **never** returned to `IngestionOrchestrator` or Neo4j.
     - Catastrophic collapse (`>50%` of entities violating ontology when `>= 4` entities extracted, or zero valid records surviving from a non-empty extraction) triggers chunk-level **`REJECTED`** (returns empty lists for persistence).
     - Partial valid survival with `>= 1` quarantined item sets **`REVIEW_REQUIRED`** (invalid records strictly excluded; raw output preserved on `last_raw_extraction`; optional `reject_on_review_required=True` blocks the entire chunk).
     - Clean valid extraction (including legitimate empty extractions) sets **`ACCEPTED`**.
   - Clearly separates `schema_valid`, `ontology_compatible`, `evidence_matched`, `semantically_reviewed=False`, and `semantically_entailed=False`.
4. **Reference Dataset & Evaluation Metrics ([tests/fixtures/flood_extraction_reference.json](file:///d:/Project_new/Project/tests/fixtures/flood_extraction_reference.json), [src/extraction/evaluation.py](file:///d:/Project_new/Project/src/extraction/evaluation.py)):**
   - Manually annotated 4 flood passages (`synthetic_ward_12`, `floods_pdf_p04_c0006`, `synthetic_policy_mitigation`, `synthetic_weather_only_abstention`) with explicit `out_of_ontology_concepts` and `ambiguous_items_for_review`.
   - Computes real Entity P/R/F1, Entity-Type Accuracy, Relationship P/R/F1, Relationship-Type Accuracy, Evidence Matching Rate, Ontology Violation Rate, and Unsupported Fact Rate.

---

## 5. Regression Test Results & Baseline Replay Verification

Executed locally via `.\.venv\Scripts\python.exe -m pytest -m "not integration" -v`:
- **Result:** **`164 passed, 15 deselected in 4.79s`** (133 prior tests preserved + 31 new tests in [tests/test_extraction_quality_gate.py](file:///d:/Project_new/Project/tests/test_extraction_quality_gate.py)).
- **Deterministic Replay of Baseline Failures (Unit-Verified):**
  - Baseline synthetic failure (`municipal engineering department` as `Infrastructure` + 3 invalid `FUNDS`/`LOCATED_IN` edges) → **`REVIEW_REQUIRED`**, all 4 invalid records quarantined, **0** invalid relationships passed to Neo4j.
  - Baseline `Floods.pdf` collapse (`Infrastructure` collapse + `FUNDS` edges + unsupported quotes) → **`REJECTED`** (`ENTITY_CLASSIFICATION_COLLAPSE`), **0** records passed to Neo4j.
  - End-to-end `IngestionOrchestrator` regression test confirmed zero `FUNDS` edges and zero misclassified `Infrastructure` nodes reached `KnowledgeGraphRepository`.

---

## 6. Live Revalidation Status & Remaining Limitations

- **Updated Non-Sensitive Colab Bundle:** Rebuilt and offline-verified (`42,689` bytes, 22 files: 20 `src/` modules + `floods_sample_chunk.json` + `flood_extraction_reference.json`, zero `.env`/credentials, zero `pymupdf`/`neo4j` required):
  `C:\Users\Vishnu R\.gemini\antigravity\brain\8e6e6fba-6b9b-4a6c-b29b-96ae252ef83a\scratch\oracle_extraction_bundle_v2.zip`
- **Updated Colab Notebook ([LLM.ipynb](file:///d:/Project_new/Project/LLM.ipynb)):** Preserved baseline Cell `[15]` (`exec=35`) untouched and inserted **Cell `[16]` (`Section 11C`)** to run the Stage 5 prompt, ontology validator, quality gate, and evaluation metrics across all 4 annotated reference passages against the running Colab Qwen server with zero Neo4j writes.
- **Concrete Blocker for Live Semantic Verification:** This local IDE agent cannot upload the bundle or execute cells remotely on the connected Colab kernel. Live corrected extraction outputs and post-fix quantitative metrics are therefore **pending developer execution of Cell `[16]`** (not fabricated).
- **Remaining Semantic Limitations:**
  - Deterministic ontology rules and verbatim/normalized evidence matching prevent structural/domain-range/funding-qualifier errors, **not** subtle factual distortion within valid types; human review or downstream neuro-symbolic entailment verification remains required before operational Neo4j ingestion.
  - Ontology coverage gaps (`Organization`, `NaturalFeature`, `WeatherEvent`, causal edges, `Budget -[:ALLOCATES]-> Project` vs. `FUNDS`) should be reviewed in a dedicated ontology revision task if the research scope requires representing agencies or physical causality as first-class graph nodes/edges.

---

## 7. Knowledge Graph Ingestion Readiness & Final Verdict

- **Neo4j Ingestion Readiness:** **Not yet authorized for operational writes** until live Cell `[16]` revalidation confirms that `oracle-flood-extraction-v2.0` eliminates the `Infrastructure`/`FUNDS` collapse on Qwen3.5-9B and extracted facts pass human semantic review.
- **Final Verdict:** **`B. QUALITY GATE IMPLEMENTED — LIVE SEMANTIC VALIDATION PENDING.`**
  - **Justification:** Domain-aware prompting (`oracle-flood-extraction-v2.0`), deterministic ontology validation, traceable conservative evidence matching, record+chunk quality gating (`ACCEPTED` / `REVIEW_REQUIRED` / `REJECTED`), manually annotated reference examples, and deterministic evaluation metrics are implemented and verified across **164/164** offline unit/regression tests (including orchestrator persistence-blocking tests and exact replays of both baseline failures). Actual remote Colab execution of Cell `[16]` against the running Qwen3.5-9B server is still required before upgrading the verdict to **A**.

## 8. Stage 5B — Token-Budget Optimization & Structured Extraction Remediation

### 8.1 Original Truncation Failure & Confirmed Root Cause
- **Observed Live Failure (Stage 5 v2.0 bundle, Cell `[16]`):**
  - Attempt 1: `LLMProviderError: Generation truncated (finish_reason='length', prompt_tokens=1015, completion_tokens=969, total_tokens=1984)` inside `max_model_len=2048` (`safety_margin=64`, `allocated_max_tokens=969`).
  - Attempt 2 (compact retry): `LLMProviderError: Structured extraction remained truncated even in ultra-compact mode with allocated max_tokens=969 inside max_model_len=2048.`
  - Truncation detection properly rejected incomplete JSON without artificial repair.
- **Confirmed Root Causes:**
  1. **Verbose v2.0 System Prompt:** `_FLOOD_SYSTEM_PROMPT` in `v2.0` was **`2,852` characters (`365` words)** — leaving only `969` completion tokens on the dense `Floods.pdf` Page 4 chunk (`1,181` chars), which already required `1,021` completion tokens in Stage 4!
  2. **Broken `compact_mode` Appending Bug:** In `v2.0`, `build_flood_extraction_messages(..., compact_mode=True)` **appended** `148` extra characters (`3,000` chars / `388` words) onto the full normal prompt instead of replacing it with a shorter prompt—and imposed arbitrary `<= 10 / <= 6 / <= 4` count caps. Consequently, compact mode increased prompt tokens instead of freeing output capacity!
  3. **Non-Resilient Harness:** Cell `[16]` invoked `extract_from_chunk(..., raise_on_error=True)` without per-example harness exception capture, halting the entire 4-example benchmark at the first truncation failure.

### 8.2 Prompt Size Reduction (Normal vs. Genuine Compact Mode — `oracle-flood-extraction-v3.0`)
*(Note: Local character measurements are shown below for static verification; exact server-side `/tokenize` token counts are measured live by Cell `[16]` against the running Qwen server without using character heuristics as exact token counts.)*

| Prompt Version / Mode | System Chars | `synthetic_ward_12` Total Chars | `floods_pdf_p04_c0006` Total Chars | Change vs. v2.0 Normal |
|---|---:|---:|---:|---|
| v2.0 Normal (baseline failure) | 2,852 | 3,147 | 4,095 | — |
| v2.0 Compact (buggy append) | 3,000 | 3,295 | 4,243 | **+148 chars (bloated!)** |
| **v3.0 Normal** (`oracle-flood-extraction-v3.0`) | **1,413** | **1,657** | **2,608** | **-50.5% system chars (-1,439 chars)** |
| **v3.0 Compact** (genuine replacement, no count caps) | **703** | **941** | **1,892** | **-75.4% system chars (-2,149 chars; -50.2% vs v3.0 Normal)** |

- **Preserved Semantics:** Both v3.0 Normal and v3.0 Compact retain all 7 entity types, all 8 directed relationship signatures (`Src->Tgt`), explicit out-of-ontology abstention (`agencies/departments, weather/rain/runoff, rivers/streams/soil/ground, countries`), approved-only `FUNDS` rules (rejecting proposed/estimated budgets), verbatim `evidence_quote` rules, exact numbers/qualifiers, and compact single-line JSON formatting—while keeping full deterministic ontology validation unchanged in `src/extraction/ontology.py` and `src/extraction/pipeline.py`.

### 8.3 Provider Telemetry, Retry Safety & Token-Aware Fallback Strategy
- **Per-Attempt Diagnostics ([src/extraction/llm.py](file:///d:/Project_new/Project/src/extraction/llm.py)):** Every attempt now records `prompt_mode`, `served_max_model_len`, `tokenized_prompt_tokens`, `safety_margin_tokens`, `allocated_max_tokens`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `finish_reason`, and `latency_seconds`.
- **Non-Improving Retry Guard:** Aborts retry cleanly with `CONTEXT_WINDOW_INSUFFICIENT` if a non-transient retry repeats an identical request or if `compact_mode=True` increases prompt tokens after truncation (while preserving bounded retries for transient `TIMEOUT_ERROR` and HTTP `502`/`503`/`504`).
- **Strategy Hierarchy Implemented ([src/extraction/pipeline.py](file:///d:/Project_new/Project/src/extraction/pipeline.py)):**
  - **Strategy A (Default):** Single-pass extraction using compressed `v3.0` Normal → genuine `v3.0` Compact prompt.
  - **Strategy C (Automatic Fallback for Dense Chunks):** `segment_text_by_sentences(..., overlap_sentences=1)` activates **only** if Strategy A exhausts context (`CONTEXT_WINDOW_INSUFFICIENT` / `TRUNCATED_OUTPUT`) on multi-sentence text, preserving `document_id`, `chunk_id`, `page_number`, and raw source offsets, deduplicating entities/relationships/claims across overlapping sentences, running the exact same full ontology Quality Gate against the full chunk text, and recording transparent cross-segment limitation metadata.
  - **Strategy B (Multi-Pass Entity → Relationship → Claim):** Deferred unless live v3.0 testing shows single-pass + segmentation still loses significant recall, avoiding unnecessary extra latency and architectural complexity.
- **Resilient Evaluation Harness ([src/extraction/evaluation.py](file:///d:/Project_new/Project/src/extraction/evaluation.py)):** `run_resilient_evaluation_batch()` preserves `raise_on_error=True` inside `ExtractionPipeline`, catches `LLMProviderError` per example at the harness boundary, records failed examples explicitly (`status="FAILED"`, `failure_category`, `provider_metadata`, `neo4j_writes=0`), never counts a failure as an empty success, and continues remaining examples while the server remains healthy.

### 8.4 Controlled `max_model_len=4096` Evaluation (From Live T4 vLLM Logs — No Restart Performed)
- **Measured Live Tesla T4 Engine Telemetry (Cell `[11]` `exec=19` `/content/vllm_server.log`):**
  - GPU: Tesla T4 (`14.56 GiB` total; `14.46 GiB` free at launch).
  - At `gpu_memory_utilization=0.80` (`11.65 GiB` budget): `8.78 GiB` weights/non-torch + `2.03 GiB` peak activation + `0.01 GiB` CUDA graphs → **`0.84 GiB` KV cache = `10,649` KV tokens (`5.20×` concurrency at `2,048`)**.
- **Feasibility Assessment for `max_model_len=4096`:**
  - Theoretical KV concurrency at `4096`: `10,649 / 4,096 ≈ 2.60×`.
  - Candidate config if ever needed: `--dtype float16 --max-model-len 4096 --max-num-seqs 4 --gpu-memory-utilization 0.80 --tensor-parallel-size 1` (lowering `max_num_seqs` from `8` → `4` bounds hybrid GDN/Mamba recurrent state and peak activation memory on T4 without raising `gpu_memory_utilization`).
- **Recommendation:** **Keep the currently healthy `2048`-token server running without restarting.** Validate `v3.0` compressed prompts + Strategy C fallback first in Cell `[16]`; only authorize a controlled `4096` restart (~10–12 min cold start) if live `/tokenize` + extraction results demonstrate that `2048` remains insufficient even after `v3.0` optimization.

### 8.5 Regression Test Results & Versioned Bundle v3.0 Provenance
- **Regression Suite (`.\.venv\Scripts\python.exe -m pytest -m "not integration" -q`):** **`171 passed, 15 deselected in 3.96s`** (all 164 prior tests + 7 new tests in [tests/test_token_budget_remediation.py](file:///d:/Project_new/Project/tests/test_token_budget_remediation.py)).
- **Versioned Non-Sensitive Bundle:** [artifacts/oracle_extraction_bundle_v3.zip](file:///d:/Project_new/Project/artifacts/oracle_extraction_bundle_v3.zip) (`47,102` bytes, 23 files including `bundle_manifest.json` with `bundle_version="v3.0"`, `prompt_version="oracle-flood-extraction-v3.0"`, and per-file SHA-256 hashes; bundle SHA-256: `bdf203307a2cdc9892a7b9ac8a005da6175166a3d5a67f1ba3ed9e948d4aa5ea`; zero `.env`, credentials, or private keys; offline isolated import verified with `pymupdf=None` and `neo4j=None`).
- **Notebook Integration Cell ([LLM.ipynb](file:///d:/Project_new/Project/LLM.ipynb) Cell `[16]`):** Updated directly in live IDE buffer to enforce `bundle_version == "v3.0"` + SHA-256 verification, scrub stale v1/v2 `sys.path`/`sys.modules` entries, measure actual `/tokenize` normal vs. compact prompt tokens, and execute `run_resilient_evaluation_batch()` across all 4 annotated examples with zero Neo4j writes.

---

## 9. Stage 5.1 — Completeness-Aware Validation, Claim Restoration, Provenance & Git Deployment

### 9.1 Verified Live Stage 5 v3.0 Results (Preserved in [LLM.ipynb](file:///d:/Project_new/Project/LLM.ipynb) Cell `[16]`, `exec=55`)
- **Token-Budget Success (Zero Truncations, Attempt 1 on 4/4 Examples, Zero Neo4j Writes):**
  - `synthetic_ward_12`: normal `396` tok (`1,588` out budget) / compact `234` tok; completed in `9.564s` (`318` completion tokens, `finish=stop`), Entity F1 `0.8` (`type_acc=1.0`, `municipal engineering department` omitted), Relationship F1 `0.5` (`blocked stormwater drains -[:AFFECTS]-> monsoon flooding` quarantined for reversed direction), Gate=`REVIEW_REQUIRED`.
  - `floods_pdf_p04_c0006`: normal `610` tok (`1,374` out budget) / compact `448` tok; **false abstention** (empty `entities=[]`, `relationships=[]`, `claims=[]`; recall `0.0`), yet v3.0 gate erroneously returned `ACCEPTED` / `safe_for_persistence=True`.
  - `synthetic_policy_mitigation`: normal `401` tok / compact `239` tok; Entity F1 `1.0`, Relationship F1 `0.8889` (`6` entities, `5` relationships, `0` claims, `0` Evidence).
  - `synthetic_weather_only_abstention`: normal `378` tok / compact `216` tok; correct empty abstention.
- **Confirmed Stage 5.1 Root Causes:**
  1. **False Abstention on General Flood Passages:** v3.0 opened with an aggressive `OMIT` list (`streams`, `rain`) and defined `Zone` as `"named ward/city"` — causing Qwen3.5-9B to skip the entire educational `Floods.pdf` Page 4 passage whose opening two sentences mention `small streams` and `rain` without a named ward, aided by `default_factory=list` making empty arrays schema-valid.
  2. **Zero Claims & Zero Domain `Evidence` Nodes:** v3.0's system prompt omitted any instruction to populate `claims` (optional under `DocumentExtractionSchema` defaults). Inspection of [src/models/knowledge_graph.py](file:///d:/Project_new/Project/src/models/knowledge_graph.py), [src/extraction/pipeline.py](file:///d:/Project_new/Project/src/extraction/pipeline.py), and [src/knowledge_graph/repository.py](file:///d:/Project_new/Project/src/knowledge_graph/repository.py) (`batch_link_relationships`) confirmed:
     - **Relationship provenance IS preserved:** every accepted `ExtractedRelationship` persists `r.description` (verbatim `evidence_quote`) and `r.source_chunk_id` directly on the Neo4j edge.
     - **Domain `Evidence` nodes are generated exclusively from `Claim` nodes** (`(Claim)-[:SUPPORTED_BY]->(Evidence)-[:DERIVED_FROM]->(Chunk)`). Zero claims therefore produced zero `Evidence` nodes without losing relationship quotes. No redundant `Evidence` nodes were fabricated for relationships.
  3. **Ward 12 `ADDRESSES` Budget-Only Quote:** `(Project -[:ADDRESSES]-> Risk)` passed ontology type compatibility and verbatim matching even though its cited quote (`"A proposed drainage rehabilitation project has an estimated budget of INR 25 lakh."`) never mentioned `"monsoon flooding"`.

### 9.2 Implemented Stage 5.1 Corrections
1. **Prompt Correction (`oracle-flood-extraction-v3.1`, [src/extraction/prompts.py](file:///d:/Project_new/Project/src/extraction/prompts.py)):**
   - Explicitly instructs extracting **both named and general** flood-domain concepts and scoping `OMIT` strictly to non-ontology items (never abandoning valid built assets or flood risks in the same passage).
   - Explicitly requests independently meaningful factual **`CLAIMS`** (numerical stats, dates, estimated/proposed budgets, policy obligations, causal/risk facts not already captured by a single edge) while allowing `[]` when unsupported and forbidding blind duplication of every edge.
   - Requires every relationship `evidence_quote` to mention **both endpoints** and directly support that relation type.
   - Adds `build_targeted_recovery_messages()` for focused single-pass `entities_and_claims` or `claims_only` recovery.
2. **Completeness-Aware Validation & Semantic Support Checks ([src/extraction/ontology.py](file:///d:/Project_new/Project/src/extraction/ontology.py)):**
   - Added `CompletenessStatus` (`VALID_NON_EMPTY`, `LEGITIMATE_ABSTENTION`, `SUSPICIOUS_EMPTY`, `INCOMPLETE_EXTRACTION`, `FAILED_EXTRACTION`, `REVIEW_REQUIRED`).
   - Added `assess_source_relevance()` as a preliminary multi-signal heuristic (never using reference labels and explicitly flagged `is_preliminary_indicator=True`): distinguishes `SUSPICIOUS_EMPTY` on relevant flood passages (`safe_for_persistence=False`, `REVIEW_REQUIRED`) from `LEGITIMATE_ABSTENTION` on pure meteorology (`ACCEPTED`, `safe_for_persistence=True`).
   - Added `check_relationship_evidence_alignment()`: flags `EVIDENCE_MISSING_ENDPOINT_MENTION` when a relationship quote omits meaningful terms for either endpoint (directly quarantining Ward 12's budget-only `ADDRESSES` quote!) and `UNCERTAIN_POLICY_ASSERTION` when `REGULATES`/`APPLIES_TO`/`REQUIRES` quotes lack regulatory/requirement cues.
   - Added `ProvenanceReport` verifying `document_id`, `chunk_id`, `source_path`, `page_number`, `ExtractedRelationship` quotes/spans, and `Claim`↔`Evidence` linkage.
3. **Bounded Single-Shot Conditional Recovery ([src/extraction/pipeline.py](file:///d:/Project_new/Project/src/extraction/pipeline.py) & [src/extraction/llm.py](file:///d:/Project_new/Project/src/extraction/llm.py)):**
   - Added `max_retries_override` on `OpenAICompatibleLLMProvider.extract_structured_data()` so conditional recovery executes with `max_retries_override=0` (**strictly at most 1 bounded recovery call — zero nested retry loops**).
   - Runs ONLY on `SUSPICIOUS_EMPTY` (`entities_and_claims`) or `MISSING_CLAIMS` (`claims_only` using already-validated entity names) on relevant factual chunks; never fires on irrelevant passages (1 call total on weather-only abstention!).
   - Records `last_execution_telemetry` (`primary_llm_calls`, `recovery_calls`, `total_llm_calls`, `recovery_attempted`, `recovery_reason`, `recovery_succeeded`, `total_latency_seconds`, `total_tokens`) and `last_provenance_report`.
4. **Honest Evaluation Reporting & Held-Out Dataset ([src/extraction/evaluation.py](file:///d:/Project_new/Project/src/extraction/evaluation.py), [tests/fixtures/flood_extraction_heldout.json](file:///d:/Project_new/Project/tests/fixtures/flood_extraction_heldout.json)):**
   - Separates `raw_metrics` (before quality gate) vs. `accepted_metrics` (post-gate domain records), records `false_abstention` and `correct_abstention`, tracks claim counts & quote grounding, and adds `summarize_evaluation_batch()` separating relevant non-empty examples from abstention examples so empty predictions never inflate extraction accuracy.
   - Added 2 independently annotated held-out passages (`heldout_coastal_levee_upgrade`, `heldout_building_code_regulation`) without modifying the original 4 reference annotations.
5. **Regression Test Suite (`179/179` Passed):**
   - Added 8 new tests in [tests/test_stage5_1_completeness_and_provenance.py](file:///d:/Project_new/Project/tests/test_stage5_1_completeness_and_provenance.py).
   - Executed `.\.venv\Scripts\python.exe -m pytest -m "not integration" -q`: **`179 passed, 15 deselected in 4.58s`**.

### 9.3 Git-Based Colab Deployment Workflow & Security Sanitation Blocker (Task 8)
- **Repository Inspection:** `origin` is configured at `https://github.com/Vshn2k5/Project_Oracle.git` (`HEAD` at `2cf8ebe`); all Stage 1–5.1 improvements are currently uncommitted in the local workspace (per strict constraint: no unauthorized commits/pushes).
- **Security Sanitation Finding (`git log --all --full-history --stat -- .env`):** Historical commit **`8ddcb163aa055bdaf606dc67a446cb16b8c38652`** still contains `.env` in Git history (`4 insertions(+)`). Although `.env` is untracked in the current index (`D .env` staged removal), any credentials present in `8ddcb16` **must be rotated** before pushing or syncing remotely.
- **Notebook Deployment Architecture ([LLM.ipynb](file:///d:/Project_new/Project/LLM.ipynb) Cells `[17]` & `[18]`):**
  - Preserved Cells `[15]` (`exec=50`) and `[16]` (`exec=55`) untouched.
  - Inserted **Cell `[17]` (`STAGE 5.1 — DEPLOYMENT: Reproducible Git Application Sync`)** separated cleanly from document extraction: clones/fetches `origin` into `/content/project_oracle_repo` **only when target commit differs**, verifies `git rev-parse HEAD` and `PROMPT_VERSION == "oracle-flood-extraction-v3.1"`, blocks `.env` presence, scrubs stale `/content/oracle_app*` paths and `src.*` modules, keeps Google Drive strictly for persistent Qwen model storage, and leaves the running vLLM server untouched. No new manual versioned ZIP was created as the default workflow.
  - Inserted **Cell `[18]` (`STAGE 5.1 — LIVE EVALUATION`)** running all 4 reference + 2 held-out examples with `/tokenize` measurements, raw vs. accepted metrics, provenance reports, and separate relevant vs. abstention summaries (zero Neo4j writes).

---

## 10. Single Immediate Next Development Task

1. **Developer Git Sanitation & Push (Authorized Developer Action):**
   - Rotate any credentials that existed in historical commit `8ddcb16`'s `.env` (confirm `.env` remains in `.gitignore` and untracked).
   - Commit the verified Stage 1–5.1 source & test files (excluding `.env` and `artifacts/*.zip`) and push to `origin` (e.g. `main` or a dedicated branch matching `TARGET_GIT_REF` in Cell `[17]`).
2. **Execute Cells `[17]` → `[18]` in [LLM.ipynb](file:///d:/Project_new/Project/LLM.ipynb)** against your already-running healthy Colab Qwen server (zero server restart, zero manual ZIP upload, zero Neo4j writes), press **`Ctrl+S`**, and share the output so we can record live Stage 5.1 reference + held-out metrics and finalize the Stage 5 verdict.
