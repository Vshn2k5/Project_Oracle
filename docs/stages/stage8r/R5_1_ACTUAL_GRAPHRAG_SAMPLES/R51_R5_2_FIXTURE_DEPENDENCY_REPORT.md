# R51 to R5.2 Fixture Dependency and Integration Obligation Report

**Purpose:** Establishes the exact live corpus coverage gaps identified during R5.1 capture and defines the synthetic/controlled fixture requirements required in **R5.2 — Controlled Agent Evaluation Fixtures** before specialist runtime testing.

---

## 1. Unavailable Live Sample Categories (Verified Against AuraDB `d6cee752`)

Because AuraDB `d6cee752` contains only 3 chunks from `Floods.pdf` (pages 3, 4, 10), the following categories are **UNAVAILABLE** from genuine live retrieval and MUST be constructed cleanly as labeled `synthetic_control` / `controlled_fixture` cases in R5.2:
1. **Positive Financial Allocation & Multi-Project Isolation (`budget_prioritization`):** `Budget=0`, `Project=0`, `FUNDS=0`. Needed for approved allocation vs estimated cost, fiscal-period conflict, and bare `FUNDS`-edge guardrail fixtures.
2. **Municipal Policy Compliance, Jurisdictional Mismatch & Negated Clearances (`policy_compliance`):** Only general US NFIP entity exists (`REGULATES=0`, `APPLIES_TO=0`). Needed for CRZ/municipal setback provisions, superseded policy editions, and explicit non-compliance text.
3. **Claim-Specific `CONTRADICTS` / `UNCERTAIN` Polarity & `UNRESOLVED_CONFLICT`:** Live AuraDB has `0` contradicting or uncertain evidence records and lacks backfilled `SUPPORTED_BY.polarity` edge properties.
4. **Kochi/Ernakulam Municipal Infrastructure & Historical Flood Measurements:** Hydraulic capacities, Ward-level water depths, and canal/pump-station engineering records reside in external uningested `ORACLE-Dataset` or future controlled fixtures.
5. **Quarantined Chunks, Duplicate Identity Conflicts, and Unknown-Page Sentinels (`-1` / `0`):** Live AuraDB chunks use valid pages `3`, `4`, and `10` with zero quarantined items.
6. **Over-Permissive Upstream Applicability Cases:** Live captures `R51-Q07`, `Q08`, `Q09`, and `Q17` demonstrate that `assess_evidence_coverage()` returned `adequate` when domain keywords co-occurred with unrepresented local/technical/unknown terms — proving the necessity of R4.3/R5.2 specialist negative-control fixtures.

---

## 2. Carry-Forward Integration Obligations Preserved for R5.2+

1. Direct Pydantic construction flags (`constructed_via_adapter` / `constructed_via_validator`) are structural provenance hints, never cryptographic authentication.
2. Empty retained-evidence collections must never authorize access to hidden evidence.
3. Claim-specific support must not be inferred from unrelated polarity associations (`R42-R01`).
4. Clause-level financial and policy keyword/negation checks are not full semantic entailment or legal verification (`R42-R05`).
5. Free-text draft summaries must not become authoritative evidence (`R42-R06`).
6. Exact financial arithmetic requires deterministic host implementation and explicit regression tests (`R43-GATE-B3`).
7. Different financial periods do not inherently represent contradictory facts without linkage analysis.
8. Representative Kochi municipal corpus coverage remains `PENDING`.
9. Operational relationship writes and `SUPPORTED_BY.polarity` migration remain `PENDING`.
10. Deferred ontology categories (`Organization`, `NaturalFeature`, `WeatherEvent`) remain inactive/`PENDING`.
11. Live Qwen 3.5-9B / Colab structured inference remains `BLOCKED / PENDING`.
