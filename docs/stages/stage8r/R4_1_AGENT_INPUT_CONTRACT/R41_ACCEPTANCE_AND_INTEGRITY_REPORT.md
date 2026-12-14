# R4.1 Acceptance and Integrity Report

**Date:** `2026-12-12`  
**Overall Local Contract Readiness:** **ACCEPTED (`PASS`)**  
**Future Live Multi-Agent Reasoning Readiness:** **BLOCKED / PENDING** *(Live Qwen3.5-9B vLLM inference offline, R4.2 output contract not yet implemented, Kochi corpus/polarity backfill pending)*

---

## 1. Mandatory Acceptance Criteria (`AC-01` – `AC-28`)

| ID | Criterion | Verdict | Basis |
|---|---|---|---|
| AC-01 | Actual upstream contracts inspected | **PASS** | Inspected `src/models/{retrieval,knowledge_graph,agent}.py`, `src/retrieval/{pipeline,context_builder,applicability}.py`, `src/extraction/llm.py`, `src/api/schemas.py`, `frontend/src/utils/evidenceCoverage.ts`. |
| AC-02 | Canonical agent input representation established | **PASS** | `CanonicalAgentInput` (`r4.1_canonical_agent_input_v1`) in `src/models/agent_input.py`. |
| AC-03 | Five specialist roles represented consistently | **PASS** | `SpecialistRole` enum has strictly 5 roles (`Decision Mediator` excluded & rejected). |
| AC-04 | Reusable adapter implemented | **PASS** | `GraphRAGAgentInputAdapter` + `adapt_retrieval_to_agent_input()` in `src/agents/input_adapter.py`. |
| AC-05 | Existing retrieval architecture preserved | **PASS** | Zero modifications to `src/retrieval/` or `src/extraction/`. |
| AC-06 | Authoritative statuses consumed conservatively | **PASS** | Validated against `KNOWN_*_STATUSES` in `_evaluate_eligibility()`. |
| AC-07 | Qualified reasoning distinguished from unrestricted synthesis | **PASS** | `QUALIFIED_SYNTHESIS_ONLY` vs `GROUNDED_SYNTHESIS` (`AGIN-T07`, `AGIN-T08`). |
| AC-08 | Missing/malformed statuses cannot authorize unsupported conclusions | **PASS** | `CONTRACT_INCOMPATIBLE` (`AGIN-T14`, `AGIN-T15`). |
| AC-09 | Database unavailability remains distinct from empty retrieval | **PASS** | `SERVICE_DEGRADED` (`AGIN-T12`, `AGIN-T13`). |
| AC-10 | Claim-evidence references remain consistent | **PASS** | Bidirectional pre- and post-packing reconciliation (`AGIN-T16`–`AGIN-T18`, `AGIN-T29`). |
| AC-11 | Claim-specific polarity preserved | **PASS** | Per-edge polarity preserved (`AGIN-T19`). |
| AC-12 | Missing and uncertain stance do not establish affirmative support | **PASS** | Downgrades cleanly to `INSUFFICIENT_EVIDENCE` (`AGIN-T20`, `AGIN-T21`). |
| AC-13 | Quarantined records cannot establish reasoning eligibility | **PASS** | Quarantined chunks/evidence excluded (`AGIN-T22`). |
| AC-14 | Exact quotations and valid provenance preserved | **PASS** | Verbatim source text preserved untouched (`AGIN-T24`, `AGIN-T34`). |
| AC-15 | Unknown-page references handled correctly | **PASS** | Sentinels `-1`, `0`, `None`, invalid -> `page_number=None` + `"Page unknown"` (`AGIN-T33`). |
| AC-16 | Mandatory missing evidence distinguished from budget omission | **PASS** | `missing_mandatory_evidence_ids` vs `omitted_mandatory_evidence_ids` (`AGIN-T27`, `AGIN-T28`). |
| AC-17 | Post-packing context associations remain consistent | **PASS** | Reconciled in Step 9 of `adapt()` (`AGIN-T29`). |
| AC-18 | Model-visible serialization and token accounting agree | **PASS** | Uses `plan_evidence_token_budget()` + `serialize_evidence_item_for_prompt()` with zero post-packing metadata (`AGIN-T30`). |
| AC-19 | Estimated token usage not represented as exact | **PASS** | `estimation_mode="heuristic_estimate_not_upper_bound"`, `exact_tokenization_required=True` (`AGIN-T31`). |
| AC-20 | Financial and policy relationship limitations preserved | **PASS** | `semantic_caution` + `KnownOperationalLimitations` (`AGIN-T35`, `AGIN-T36`). |
| AC-21 | Retrieved evidence distinct from authoritative instructions | **PASS** | `ModelVisibleContext.evidence_data_notice` (`AGIN-T37`). |
| AC-22 | Independent fixture-based development supported | **PASS** | `from src.agents import ...` verified cleanly without DB/Colab (`AGIN-T41`). |
| AC-23 | Existing regression suite passes | **PASS** | `723 passed, 0 failed` offline (`697` pre + `26` new). |
| AC-24 | No unauthorized dependency or architecture changes | **PASS** | Zero new pip packages, zero second pipeline/database. |
| AC-25 | No unauthorized database mutations or live inference | **PASS** | `32` nodes, `48` relationships, `17` indexes unchanged; `13` mutating tests withheld; zero LLM calls. |
| AC-26 | Existing developer work and historical reports preserved | **PASS** | Historical stage artifacts untouched. |
| AC-27 | Complete rollback verified | **PASS** | `rollback_r4_1.patch` verified in isolated temp Git repo (`core.autocrlf=false`). |
| AC-28 | R4.2 dependencies and readiness explicitly established | **PASS** | Documented in `R41_R4_2_OUTPUT_CONTRACT_DEPENDENCY_NOTE.md`. |

---

## 2. SHA-256 Change Ledger & Rollback Verification Proof

| File | Pre-R4.1 SHA-256 | Post-R4.1 SHA-256 | Bytes |
|---|---|---|---|
| `src/models/agent.py` | `0ac4f94be26d19516f692912de09980e498b94d6994036d87ac9171b993f66e0` | `8b55667e2fb1b05bb33e60ed1ffd58445b947883ac8c555bd6e1e0c7907e00de` | `2,065` |
| `src/models/__init__.py` | `893fbc21ff523dd985d66d695303f08acc7267aff05874084f1e829fbe40cf79` | `6c19be83c132247e2dcacfce7bf38ddf1324b5c4a6c5a00de926785ce858d633` | `2,605` |
| `src/agents/__init__.py` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` | `bda2d59d4a89b70d7015fef3a8c6f95fbb90f3cb35f43c4c36865635753a4441` | `1,569` |
| `src/models/agent_input.py` | *(new)* | `a58620fa78ff8fdb17513bc422eeef3a27773b759d09fd0b9b296f7526e8c72c` | `13,660` |
| `src/agents/input_adapter.py` | *(new)* | `a546b62cf65d4771033c90f82c93b826b2dff911fc505eaa72d1838cf9a44d59` | `60,685` |
| `tests/test_r4_1_agent_input_contract.py` | *(new)* | `95f9946178ade746096203d1909e4f08150fc1991e20f0a22fd3f4e4eabe2a29` | `31,492` |

- **Rollback Patch:** [rollback_r4_1.patch](file:///D:/Project_new/Project/docs/stages/stage8r/R4_1_AGENT_INPUT_CONTRACT/rollback_r4_1.patch) (`113,170` bytes, SHA-256 `7f199240575c5ab947c2c501cd2db29997bbe9e80d949065020468f73e2daa30`).
- **Isolated Verification:** Executed `git apply --check` and `git apply` inside a clean temporary Git repository (`core.autocrlf=false`): all 3 created files removed cleanly and all 3 modified files matched pre-R4.1 SHA-256 hashes byte-for-byte.
