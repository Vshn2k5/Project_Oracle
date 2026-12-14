# Project Oracle — R5.2 Live Capture and Budget-Variant Offline Replay Report

## 1. Objective

Verify that genuine GraphRAG captures stored under `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/` (`R51_ACTUAL_RETRIEVAL_RESPONSES.json` and `R51_BUDGET_VARIANT_SAMPLES.json`) replay deterministically offline via `replay_r51_capture_offline()` with **zero live Neo4j AuraDB connectivity** and **zero live Qwen/Gemini calls**.

---

## 2. Full 18-Capture Offline Replay Results

- **Source File:** `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_ACTUAL_RETRIEVAL_RESPONSES.json` (unmodified)
- **Samples Replayed:** 18 / 18 (`R51-Q01` through `R51-Q18`)
- **Authoritative Contract Verified:** `r1.3_contextual_applicability_v1` (reconciling R5.1 manifest alias `r1.3_evidence_coverage_v1`)
- **Deterministic Coverage Mismatches:** `0` across all 18 samples (`coverage_status`, `conclusion_readiness`, `recommended_retrieval_status`, and `contract_version` reproduced identically)
- **Canonical Input Construction:** All 18 replayed samples constructed valid `CanonicalAgentInput` instances via `adapt_retrieval_to_agent_input()` with `constructed_via_adapter=True`.

---

## 3. Budget-Variant Offline Replay Results (6 / 6 Parity)

All 6 variants in `R51_BUDGET_VARIANT_SAMPLES.json` (`BVAR-R51-Q01-*` and `BVAR-R51-Q03-*`) reproduced exact heuristic token counts, omitted evidence sets, and conservative eligibility transitions:

| Variant ID | Source Sample | `max_evidence_tokens` | `estimated_tokens_used` | `estimated_total_model_visible_tokens` | Omitted Evidence IDs | Reproduced `eligibility` | Delta vs Captured |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- | :---: |
| `BVAR-R51-Q01-sufficient_budget` | `R51-Q01` | 1200 | 394 | 1232 | `[]` | `grounded_synthesis` | 0 tokens |
| `BVAR-R51-Q01-restricted_optional_budget` | `R51-Q01` | 65 | 62 | 423 | 5 optional IDs omitted | `qualified_synthesis_only` | 0 tokens |
| `BVAR-R51-Q01-mandatory_omitted_by_capacity` | `R51-Q01` | 5 | 0 | 366 | All 6 IDs omitted (`EVD-4ea089ecf97a` mandatory omitted) | `insufficient_evidence` | 0 tokens |
| `BVAR-R51-Q03-sufficient_budget` | `R51-Q03` | 1200 | 394 | 1235 | `[]` | `grounded_synthesis` | 0 tokens |
| `BVAR-R51-Q03-restricted_optional_budget` | `R51-Q03` | 65 | 63 | 427 | 5 optional IDs omitted | `qualified_synthesis_only` | 0 tokens |
| `BVAR-R51-Q03-mandatory_omitted_by_capacity` | `R51-Q03` | 5 | 0 | 369 | All 6 IDs omitted (`EVD-4ea089ecf97a` mandatory omitted) | `insufficient_evidence` | 0 tokens |

---

## 4. Boundary Caveat Preserved

Token counts rely on R4.1's heuristic estimator (`chars_per_token=3.2`, `per_item_overhead_tokens=12`) rather than exact Qwen BPE tokenization (`exact_tokenization_required=True` remains flagged on `ResourceBudgetSummary`).
