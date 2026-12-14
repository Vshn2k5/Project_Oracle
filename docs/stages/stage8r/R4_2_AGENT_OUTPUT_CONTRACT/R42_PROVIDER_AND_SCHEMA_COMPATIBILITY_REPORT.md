# R42 Provider and Schema Compatibility Report

**Provider Evaluated:** `OpenAICompatibleLLMProvider` (`src/extraction/llm.py`)  
**Draft Schema Tested:** `SpecialistDraftOutput` (`src/models/agent_output.py`)  

---

## 1. Compatibility Finding Resolved During R4.2 Verification

`OpenAICompatibleLLMProvider._validate_structured_content(..., strict_validation=True)` parses JSON via `json.loads()` (rejecting duplicate JSON keys and non-standard `NaN`/`Infinity` constants) and then validates the parsed dictionary with `schema.model_validate(parsed_dict, strict=True)`.

In Pydantic v2, plain `(str, Enum)` annotations reject standard JSON string values under `model_validate(..., strict=True)`. Resolving this cleanly required annotating draft enum fields (`proposed_status`, `assertion_kind`, `financial_status`, `policy_status`, `gap_type`) with `Annotated[EnumType, _strict_enum_str(EnumType)]` (`BeforeValidator`):
- Raw JSON enum strings (`"grounded_synthesis"`, etc.) validate cleanly under `strict=True`.
- Python enum instances (`AgentResponseStatus.GROUNDED_SYNTHESIS`) validate cleanly.
- Invalid enum strings, booleans, integers, `NaN`/`Infinity`, duplicate keys, and extra keys are strictly rejected.
- Standard JSON Schema `$defs` enums remain intact in `SpecialistDraftOutput.model_json_schema()`.

---

## 2. Verification Evidence

- Offline HTTP transport double (`_ScriptedOpenAIServer`) verified `provider.generate_structured(..., SpecialistDraftOutput, strict_validation=True)` -> `validate_agent_output(...)` round-trip (`AGOUT-T09`–`AGOUT-T15`).
- Verified `VerificationStages` separation: `verification.schema_valid == True` and `verification.domain_validated == False`; `OutputValidationMetadata` preserves `domain_validated=False`, `semantic_entailment_verified=False`, and `symbolic_verification_completed=False`.
- Live Qwen 3.5-9B / Colab endpoint inference was **not invoked** (intentionally offline; classified `BLOCKED / PENDING` for live end-to-end inference validation).
