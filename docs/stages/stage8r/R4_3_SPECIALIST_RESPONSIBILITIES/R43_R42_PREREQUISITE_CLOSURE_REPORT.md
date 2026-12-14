# R43 Prerequisite Closure Report: R4.2 Output Integrity (P1–P8)

**Target Modules Hardened:** `src/models/agent_input.py`, `src/agents/input_adapter.py`, `src/models/agent_output.py`, `src/agents/output_validator.py`  
**Regression Test Suite:** `tests/test_r4_3_specialist_responsibilities.py::TestR42PrerequisiteOutputIntegrity` + `tests/test_r4_2_agent_output_contract.py`  

---

## 1. Prerequisite Verdict Table

| Prerequisite | Title | Pre-Fix Reproduction | Verdict | Post-Fix Evidence |
|---|---|---|---|---|
| **P1 (`R42-R01`)** | Claim-evidence association & pair polarity validation | Citing `CLM-1` + unrelated `EV-2` returned `grounded_synthesis`, `passed=True` | **CORRECTED AND VERIFIED** | Validator enforces bidirectional claim-evidence membership without requiring all-to-all linking, verifies linked pair polarities, preserves diverging shared-evidence polarities (`test_r42_r01_...`) |
| **P2 (`R42-R02`)** | Citation component & anchor consistency | Supplying `EV-1` (`CHK-1`) alongside `CHK-2` retained mismatched `CHK-2` | **CORRECTED AND VERIFIED** | Validator resolves authoritative evidence->chunk->document bindings, rejects mismatched chunk/document combinations and unrelated citation anchors while permitting omitted fields (`test_r42_r02_...`) |
| **P3 (`R42-R03`)** | Quotation integrity (Option A — explicit source verification) | Fabricated `quote_reference` accepted with `passed=True` | **CORRECTED AND VERIFIED** | Added `verified_quote_reference` & `quote_verification_mode` on `ValidatedSourceCitation`; exact verbatim check on unredacted sources, sanitized model-visible check on redacted records without exposing credentials; fabricated/modified quotes rejected (`test_r42_r03_...`) |
| **P4 (`R42-R04`)** | Missing polarity vs qualified text-only observation | Affirmative grounded finding on evidence with zero claim polarity returned `grounded_synthesis` | **CORRECTED AND VERIFIED** | Missing claim polarity rejects `AFFIRMATIVE_GROUNDED` & recommendations, permits `QUALIFIED_OBSERVATION` as text-only observation capped at `QUALIFIED_SYNTHESIS` with explicit warning (`test_r42_r04_...`) |
| **P5 (`R42-R05`)** | Clause-level financial & policy negation/pending/conditional guards | `"The project has not yet been approved. It is not compliant with the applicable rules."` accepted as `verified_approved`/`verified_compliant` | **CORRECTED AND VERIFIED** | Replaced single-pass regexes with `_has_unnegated_financial_approval` and `_has_unnegated_policy_compliance` handling negated, pending, conditional, hypothetical, and budget-vs-regulatory clauses (`test_r42_r05_...`) |
| **P6 (`R42-R06`)** | Summary, conflict, gap & qualification integrity after partial rejection | Hallucinated text inside `draft.summary` survived partial finding rejection | **CORRECTED AND VERIFIED** | Partial/full rejection or downgrade builds deterministic `_build_conservative_retained_summary()` strictly from retained items, stores untrusted draft summary inside `internal_diagnostics["untrusted_draft_summary_discarded"]`, filters rejected refs from gaps/qualifications, and rejects invalid conflict refs (`test_r42_r06_...`) |
| **P7 (`R42-R07`)** | Status/content mismatch, reserved `INFERENCE_FAILED`, & `VerificationStages` | `proposed_status=insufficient_evidence` + affirmative finding raised unhandled `ValidationError`; parsed draft could force `inference_failed` | **CORRECTED AND VERIFIED** | Pre-validates finding assertion kinds against `target_status`, reserves `INFERENCE_FAILED` strictly for application-observed provider/verification failures, and checks `StructuredGenerationResult.verification` before validation (`test_r42_r07_...`) |
| **P8** | Model-visible scoping & trust-boundary transparency | Hidden items & adapter/validator provenance not explicitly flagged | **PASS WITH DOCUMENTED NON-BLOCKING LIMITATIONS** | Added `omitted_chunk_ids`, `model_visible_chunk_ids`, `constructed_via_adapter`, and `constructed_via_validator`; validator scopes citations strictly to `retained_evidence_ids` & `model_visible_chunk_ids` and warns when `constructed_via_adapter=False` (`test_r42_p8_...`). Structural Pydantic bypass remains limited if internal Python code calls constructors directly without the adapter/validator, documented transparently. |

---

## 2. Reconciliation of `AGOUT-T01`–`AGOUT-T48` and Quotation Fidelity

- Existing R4.2 scenarios `AGOUT-T01` through `AGOUT-T48` (`30` executed tests in `tests/test_r4_2_agent_output_contract.py`) continue passing 100%.
- Quotation fidelity (explicitly flagged in R4.3 P8) is now covered by dedicated execution evidence in `tests/test_r4_3_specialist_responsibilities.py::test_r42_r03_p3_quotation_integrity_exact_redacted_modified_and_fabricated`, verifying:
  1. Verbatim exact match (`exact_verbatim_source`)
  2. Redacted model-visible substring match (`redacted_model_visible`, preventing credential reconstruction)
  3. Fabricated quote rejection (`fabricated_or_unverified_quote`)
  4. Altered numeric amount quote rejection (`fabricated_or_unverified_quote`).
