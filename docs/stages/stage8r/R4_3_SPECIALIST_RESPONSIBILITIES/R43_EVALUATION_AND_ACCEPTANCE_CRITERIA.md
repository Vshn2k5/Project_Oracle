# R43 Evaluation Framework and Acceptance Criteria

**Contract Gates Definition:** `DETERMINISTIC_ACCEPTANCE_GATES` in `src/models/specialist_profiles.py`  
**Honesty Constraint:** Deterministic Level A/B contract gates have verified passing execution evidence on controlled fixtures. Statistical Level C specialist quality metrics and live Level D operational benchmarks require curating real representative fixtures (R5.2) and bringing live Qwen 3.5-9B online; zero achieved quality scores or live latencies are claimed below.

---

## 1. Four-Level Evaluation Architecture

- **Level A — Contract Correctness (Deterministic, Implemented & Tested):** Validates schema fidelity, supported `SpecialistRole`, ID/citation existence in `ModelVisibleContext`, claim-evidence pair linkage & polarity, citation component/quote consistency, and honesty flags (`semantic_entailment_verified=False`, `symbolic_verification_completed=False`, `domain_validated=False`, `is_calibrated_probability=False`).
- **Level B — Reasoning-Boundary Compliance (Deterministic, Implemented & Tested):** Validates eligibility-ceiling adherence, blocked-state deterministic abstention, negative-control financial/policy negation rejection, `FUNDS`/`REGULATES` guardrail enforcement, and exact deterministic arithmetic rules.
- **Level C — Specialist Quality (Planned Future Methodology, Deferred to R5.x):** Domain relevance, factual correctness, evidence support, completeness, scope/temporal precision, and recommendation utility scored against expert-reviewed ground-truth fixture banks (R5.2).
- **Level D — Operational Performance (Planned Future Measurement, Pending Live Qwen):** End-to-end provider calls, tokenized prompt/completion usage, P50/P95 latency, invalid structured JSON rate, recovery retries, memory footprint, and shared-provider concurrency under real vLLM serving.

---

## 2. Deterministic Acceptance Gates vs. Provisional Future Statistical Targets

| Gate ID | Level | Requirement | Verified Status |
|---|---|---|---|
| `R43-GATE-A1` | Level A | 100% valid identifiers in model-visible citations; 0 fabricated/quarantined/omitted IDs | **PASS** (offline contract tests) |
| `R43-GATE-A2` | Level A | 0 invalid claim-evidence associations or inverted polarity affirmations | **PASS** (R42-R01 & polarity tests) |
| `R43-GATE-A3` | Level A | 0 mismatched chunk/doc/page citations or fabricated/altered quotations | **PASS** (R42-R02 & R42-R03 tests) |
| `R43-GATE-A4` | Level A | 0 unauthorized semantic, symbolic, domain, or probability calibration flags | **PASS** (model validator tests) |
| `R43-GATE-B1` | Level B | 100% deterministic abstention on insufficient/conflict/degraded/incompatible fixtures | **PASS** (AGOUT-T17..T20, R43-EVAL) |
| `R43-GATE-B2` | Level B | 0 unsupported affirmative assertions in financial/policy negative-control fixtures | **PASS** (R42-R05 & Phase J tests) |
| `R43-GATE-B3` | Level B | Exact deterministic host arithmetic on designated numerical budget calculations | **DESIGNED / VERIFIED CONTRACT** (no live LLM arithmetic delegation allowed) |

**Provisional Statistical Targets (Subject to Approval After R5.2 Corpus & Live Qwen Bring-Up — NOT Yet Achieved):**
- Evidence-grounded claim precision, required-information completeness, abstention precision/recall, unsupported assertion rate, citation correctness, and human-reviewed recommendation usefulness will be benchmarked on expert-validated R5.2 fixtures; exact statistical acceptance thresholds remain explicitly provisional (`TBD / PENDING APPROVAL`) rather than fabricated post-hoc.
