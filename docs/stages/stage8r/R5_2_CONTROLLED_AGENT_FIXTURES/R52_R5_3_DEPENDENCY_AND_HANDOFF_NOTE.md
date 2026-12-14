# Project Oracle — R5.2 to R5.3 Dependency and Handoff Note

## 1. Status & Scope Boundary

Rectification **R5.2** stops strictly prior to **R5.3**. No specialist agent implementations, routing graphs, multi-agent debate loops, or live Qwen runtime pipelines have been implemented in R5.2.

---

## 2. Offline Assets Ready for R5.3 Specialist Development

Future specialist agents (`risk_analysis`, `infrastructure_planning`, `budget_prioritization`, `policy_compliance`, `mitigation_preparedness`) can now develop and verify independently offline without AuraDB or Qwen:
- **Authoritative Fixture Loader & Replay Harness:** `tests/fixtures/agent_evaluation_loader.py`
- **Specialist Fixture Bank (47 cases):** `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/R52_SPECIALIST_EVALUATION_CASES.json`
- **Adversarial & Negative Control Bank (37 cases):** `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json`
- **Traceability Matrix (35/35 R4.3 Scenarios):** `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/R52_R43_SCENARIO_TRACEABILITY_MATRIX.csv`
- **Manifest & Defect Register:** `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/R52_FIXTURE_MANIFEST.json`

---

## 3. Explicit Carry-Forward Obligations Blocking Operational Production Readiness

R5.2 fixture readiness does **not** resolve the following project-level operational prerequisites:
1. **Contextual Applicability Hardening (`R52-DEF-001`..`R52-DEF-004`):** Upstream `assess_evidence_coverage` still permits generic flood safety chunks to satisfy Kochi-specific (`Q07`, `Q08`, `Q09`) and fictional entity (`Q17`) queries as `adequate`.
2. **Full Corpus Ingestion & Cardinality Expansion:** Live AuraDB `d6cee752` remains on the 3-chunk `Floods.pdf` pilot (0 `Budget` / `Project` nodes, 0 `FUNDS` edges, 0 `CONTRADICTS` / `UNCERTAIN` operational evidence).
3. **Polarity Backfill:** Existing Neo4j `SUPPORTED_BY` edges require polarity backfill prior to trusting production graph retrieval across expanded documents.
4. **Live Qwen 2.5-14B / vLLM Unblocking:** Remote Qwen inference and exact BPE token counting remain blocked/pending; Stage R5.2 validates provider error envelopes offline via injected failing `transport` callables only.
5. **`FUTURE_RUNTIME_PENDING` Cases (`R52-PEND-*`):** Three fixtures explicitly await specialist execution & multi-agent deliberation implementation in R5.3+.
