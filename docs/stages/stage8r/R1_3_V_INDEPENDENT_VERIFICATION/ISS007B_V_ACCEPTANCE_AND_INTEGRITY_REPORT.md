# Project Oracle — Mandatory Acceptance Criteria and Integrity Report (`R1.3-V`)

---

## 1. Section 15 Mandatory Acceptance Matrix (All 33 Criteria)

| # | Mandatory Acceptance Criterion | Classification | Justification & Evidence Reference |
|---|---|---|---|
| 1 | R1.2-V prerequisite status is established | **PASS** | `docs/stages/stage8r/R1_2_V_INDEPENDENT_VERIFICATION/` verified accepted (`VERIFIED — HARDENED`); 72/72 `test_iss007a_v_independent_verification.py` tests pass. |
| 2 | R1.3 production source is independently reviewed | **PASS** | Full line-by-line review of `src/retrieval/applicability.py` plus callers in `pipeline.py`, `schemas.py`, `routes/retrieval.py`, `oracleApi.ts`, `AskOraclePage.tsx`. |
| 3 | Actual response statuses and reports are reconciled | **PASS** | `R13-F01` documented live `Floods.pdf` `jurisdiction=None` -> `uncertain_applicability` vs doc claim `scope_mismatch`, without mutating historical R1.3 docs. |
| 4 | Retrieval execution and evidence sufficiency are clearly distinguished | **PASS** | Added `retrieval_execution_status` and `conclusion_readiness` on `EvidenceCoverageAssessment` (`RV-T02`, `RV-T03`, `RV-T05`). |
| 5 | Conflicting evidence cannot be interpreted as resolved factual support | **PASS** | Conflicting polarity/monetary amounts set `conclusion_readiness="conflict_unresolved_do_not_conclude"`, surfaced via conflict alert in `AskOraclePage.tsx` (`RV-T03`, `RV-T47`). |
| 6 | Requirement-level evidence references are accurate | **PASS** | Per-requirement `supporting_*` and `background_*` IDs verified cleanly against retained items (`RV-T31`, `RV-T32`, `RV-T36`). |
| 7 | Applicable/background overlap has explicit semantics | **PASS** | Disjoint invariant enforced (`applicable_*` ∩ `background_*` = `∅`), documented via `global_applicability_semantics` and `evidence_role_map` (`RV-T31`). |
| 8 | Historical evidence is not represented as current evidence | **PASS** | `FY 2020-21` / explicit text years take precedence over `publication_date` and cannot pass `FY 2025-26` or current-status queries (`RV-T18`..`RV-T22`). |
| 9 | Proposed or estimated funding is not inferred as approved funding | **PASS** | Proposed, estimated, requested, cancelled, denied/rejected, and hypothetical conditionals fail `approved_allocation` (`RV-T07`..`RV-T12`). |
| 10 | Unrelated sources cannot jointly fabricate a supported project fact | **PASS** | Unlinked multi-document combinations rejected by joint consistency check (`RV-T24`, `A6_cross_doc_joint_mismatch`). |
| 11 | Legitimate cross-document support remains functional | **PASS** | Shared project/document linkage allows valid multi-document support (`RV-T25`). |
| 12 | Omitted evidence is not counted as retained evidence | **PASS** | `omitted_evidence_ids` excluded from applicable/supporting IDs (`RV-T33`). |
| 13 | Quarantined evidence cannot be represented as trustworthy structured support | **PASS** | `conflicting_evidence_ids` excluded from `applicable_evidence_ids` (`RV-T35`, Phase E double #5). |
| 14 | Valid text-only evidence remains usable | **PASS** | Retained unlinked/text-only chunks establish applicable coverage when their own text satisfies requirements (`RV-T34`). |
| 15 | High similarity alone is not interpreted as factual entailment | **PASS** | Topical high-vector distractors excluded from `applicable_chunk_ids` when specific requirements fail (`RV-T39`). |
| 16 | Existing provenance remains intact | **PASS** | Document IDs, chunk IDs, pages, and `test_iss006_multi_evidence.py` (`20/20`) pass unchanged. |
| 17 | Public API compatibility is preserved | **PASS** | All existing endpoints/DTOs preserved with strictly additive `evidence_coverage` fields (`RV-T45`). |
| 18 | Existing frontend consumers are inspected | **PASS** | Inspected `frontend/src/types/oracleApi.ts` and `frontend/src/pages/AskOraclePage.tsx` (`R13-F08`). |
| 19 | Mandatory consumer safety limitations are resolved or explicitly blocking | **PASS** | Fixed missing `evidence_coverage` consumption, conflict banners, missing requirements, conservative fallback, and role pills (`tsc` exit 0, `oxlint` 0 errors); live Playwright browser UI remains outside offline test scope and explicitly disclosed. |
| 20 | Independent adversarial tests have traceable results | **PASS** | `RV-T01`–`RV-T54` and 9-mode Phase E doubles implemented and passing (`32/32`) in `tests/test_iss007b_v_independent_verification.py`. |
| 21 | Confirmed in-scope defects are corrected | **PASS** | `R13-F01`..`R13-F09` and `RV-F11`..`RV-F13` corrected; `R13-F10` mitigated via adversarial checks + explicit corpus caveat. |
| 22 | Existing R1.1, R1.2, R1.2-V and R1.3 regressions pass | **PASS** | Combined targeted suite `207/207` passed (`4.49s`). |
| 23 | Safe regression results are recorded accurately | **PASS** | `446/446` offline passed (`18` deselected / `464` discovered); `5/5` live read-only AuraDB passed; `13` mutating/schema withheld. |
| 24 | The rollback path defect is corrected | **PASS** | Historical `rollback_r1_3.patch` preserved untouched; clean `rollback_r1_3_corrected.patch` and `rollback_r1_3_v.patch` generated (`R13-F09`). |
| 25 | Corrected rollback applicability is verified | **PASS** | `git apply --check` returned `0` in isolated temporary copies (`RV-T51`). |
| 26 | Byte-exact rollback restoration is verified where recoverable baselines exist | **PASS** | `5/5` pre-R1.3 baselines (`rollback_r1_3_corrected.patch`, noting expected `pipeline.py` post-R1.2-V drift) and `3/3` pre-R1.3-V baselines (`rollback_r1_3_v.patch`) matched SHA-256 byte-exact (`RV-T52`). |
| 27 | Performance impact is measured | **PASS** | Isolated 10+100 benchmarks (`A1`–`A8`) recorded in `ISS007B_V_BENCHMARK_RESULTS.json` (`+0.0946ms` to `+2.5570ms` median delta). |
| 28 | No unauthorized database operation occurs | **PASS** | Only 5 read-only integration tests executed against AuraDB `d6cee752`; 13 schema/mutating tests withheld (`RV-T53`). |
| 29 | Existing developer work remains protected | **PASS** | No unauthorized `git commit`/`reset`/`checkout`, `Oracle-Team-Repo` and `ORACLE-Dataset` untouched (`RV-T54`). |
| 30 | No unauthorized dependency or architecture change occurs | **PASS** | `requirements.txt` and `pyproject.toml` hashes unchanged; `fusion.py`, `context_builder.py`, `settings.py` unchanged. |
| 31 | Historical reports remain unchanged | **PASS** | `R1_1_ISS006/`, `R1_2_ISS007_SCORING/`, `R1_2_V_INDEPENDENT_VERIFICATION/`, `R1_3_ISS007_RELEVANCE/`, and `docs/audit/2026-12-06/` preserved intact. |
| 32 | Representative-corpus limitations remain explicit | **PENDING (Corpus Expansion)** | Live AuraDB remains limited to 3 chunks of `Floods.pdf` (`32` nodes, `48` rels); representative Kochi municipal corpus ingestion and live evaluation remain open for overall `ISS-007`. |
| 33 | Required verification artifacts are complete and valid | **PASS** | All 10 deliverables + 2 rollback patches under `docs/stages/stage8r/R1_3_V_INDEPENDENT_VERIFICATION/` validated cleanly (strict JSON, uniform CSV, SHA-256 consistency, zero secret leaks). |

---

## 2. Final Scope & Epistemic Limitation Disclosure

- **Stage Classification:** **`VERIFIED — HARDENED`**
- **Overall `ISS-007` Status:** **Remains PARTIALLY RESOLVED** while representative operational Kochi/Ernakulam municipal corpus ingestion, full live hybrid retrieval calibration, and live Qwen agent synthesis validation remain outstanding.
- Deterministic applicability contracts evaluate surface entity/term/scope signals and bounded linguistic patterns; they do **not** claim comprehensive natural-language entailment or real-world municipal decision authority without human-in-the-loop review and representative grounded data.
