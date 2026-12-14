# Project Oracle — R6 Offline Setup and Evaluation Guide

**Workspace Root:** `D:\Project_new\Project`  
**Verified Baseline Python:** `.venv\Scripts\python.exe` (`Python 3.13.14` on Windows, `torch 2.13.0` CPU, `pytest 9.1.1`)  
**Scope:** Strictly offline agent development (`-m "not integration"`), requiring **zero** AuraDB credentials, **zero** live Qwen/Gemini endpoints, and **zero** dependency changes.

---

## 1. Environment & Dependency Reality (Consolidating & Correcting R5.3)

All `10` core agent, provider, contract, and fixture modules import and execute cleanly inside the existing `.venv` with all `NEO4J_*`, `LLM_*`, `GEMINI_*`, `OPENAI_*`, and `EMBEDDING_*` variables unset. Developers onboarding a fresh machine or future live Qwen integration **must** account for seven verified R5.3 facts:

1. **Authoritative Variable Is `LLM_MODEL`, Not `LLM_MODEL_NAME`:** `src/config/settings.py` (line 419) reads `os.getenv("LLM_MODEL", "gemini-2.5-flash")`. The name `LLM_MODEL_NAME` in `docs/stages/stage8r/R5_3_DEPENDENCY_COMPATIBILITY/R53_INDEPENDENT_AGENT_SETUP_GUIDE.md` (line 43) and `R53_PUBLIC_IMPORT_AND_SMOKE_TEST_REPORT.md` (line 14) is ignored by `Settings.from_environment()`. (See `docs/stages/stage8r/R5_2_F_FINAL_CORRECTIONS/R53_HANDOVER_ERRATA_ADDENDUM.md`.)
2. **Default Settings Select Gemini If Unset:** When `LLM_PROVIDER` and `LLM_MODEL` are omitted, `Settings` defaults to `llm_provider="google-genai"` and `llm_model="gemini-2.5-flash"`. Intended Qwen execution **must** set all five Qwen settings explicitly (never rely on defaults).
3. **Optional Extras Are Additive:** `pyproject.toml` declares heavy backend/ML packages (`torch>=2.5.0`, `transformers>=4.45.0`, `sentence-transformers>=3.0.0`, `neo4j>=5.0.0`, `fastapi>=0.115.0`) directly under `[project.dependencies]`. An `[agent]` optional extra alone does not strip mandatory backend dependencies unless core dependencies and eager `src/extraction/__init__.py` imports are decoupled separately.
4. **Fresh Lightweight Install Remains Unverified:** Compatibility has been verified inside the pre-installed Windows `.venv` (`Python 3.13.14`), NOT on a stripped-down fresh virtual environment.
5. **Quote Version Constraints & Extras in PowerShell 5.1:** PowerShell treats unquoted `>` / `[` / `.` specially, so install commands must quote extras and version constraints:
   ```powershell
   # Reference commands only (do NOT run unrequested installs in R6)
   pip install -e ".[dev]"
   pip install "pytest>=8.0.0"
   ```
6. **Configured `LLM_MODEL_REVISION` Is Declarative Metadata Only:** `Settings.llm_model_revision` is stored in `provider_metadata` and `cache_fingerprint_dict()`, NOT automatically verified against the checkpoint loaded by a remote vLLM server (`/v1/models` exposes no revision). Revision parity must be verified out-of-band during live Qwen setup (`ISS-004`).
7. **Windows `.venv` Verified vs. Colab GPU Pending:** Windows `Python 3.13.14` CPU execution (`torch 2.13.0`, `httpx 0.28.1`, `pydantic 2.13.4`, `fastapi 0.165.1`, `neo4j 6.2.0`, `sentence-transformers 6.0.0`, `transformers 5.15.1`, `pytest 9.1.1`, `project-oracle 0.1.0`) is verified. Colab T4 GPU (`vllm` / live `Qwen3.5-9B`) serving remains **BLOCKED / PENDING** (`ISS-004`).

---

## 2. Preserved Authorized Qwen Configuration (Future Live Integration)

When an authorized live vLLM endpoint is active (Stage 10+ / `KB-2` live validation), explicitly configure `.env` or environment variables as:

```env
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=<authorized-openai-compatible-v1-url>
LLM_MODEL=qwen3.5-9b
LLM_MODEL_REVISION=acf12fac67b9591c99f97f6716a9d0e7c20bbff5
LLM_MAX_MODEL_LEN=2048
LLM_STRUCTURED_OUTPUT_MODE=auto
LLM_ENABLE_THINKING=false
```

- **Hugging Face Checkpoint:** `sanskar003/Qwen3.5-9B-AWQ`
- **Pinned Commit Revision:** `acf12fac67b9591c99f97f6716a9d0e7c20bbff5`
- **vLLM Served Model Name:** `qwen3.5-9b`
- **Historical Context Limit:** `2048` tokens (do **not** assume larger context windows unless server configuration explicitly increases `--max-model-len` and `LLM_MAX_MODEL_LEN` matches).

---

## 3. Fixture & Evaluation Resource Taxonomy

**Critical Integrity Rule:** Expected outcomes (`expected_oracle`, expected `coverage_status`, expected findings/abstentions) reside solely in test assertions or fixture verification metadata and must **NEVER** be injected into retrieval inputs or `CanonicalAgentInput.model_visible_context`.

| Resource Family | Path (Relative to Repo Root) | Count | What It Represents | Safe Offline Without DB/LLM? |
|---|---|---|---|---|
| **R5.1 Genuine Live Captures** | `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_ACTUAL_RETRIEVAL_RESPONSES.json` | `18` captures | Frozen real Neo4j `d6cee752` (`Floods.pdf`) retrieval outputs (`R51-Q01..Q18`) | **Yes** (`replay_r51_capture_offline`) |
| **R5.1 Retrieval-Derived Inputs & Budget Variants** | `docs/stages/stage8r/R5_1_ACTUAL_GRAPHRAG_SAMPLES/R51_CANONICAL_AGENT_INPUT_SAMPLES.json`, `R51_BUDGET_VARIANT_SAMPLES.json` | `19` inputs + `6` budget variants | Real retrieval captures already converted via `adapt_retrieval_to_agent_input` (`25` total envelopes, including low-budget truncation tests) | **Yes** |
| **R5.2 Controlled Fixtures (Specialist & Adversarial)** | `docs/stages/stage8r/R5_2_CONTROLLED_AGENT_FIXTURES/R52_SPECIALIST_EVALUATION_CASES.json`, `R52_ADVERSARIAL_AND_NEGATIVE_CONTROL_CASES.json` | `84` fixtures | Synthetic controlled cases (`synthetic_controlled_test`) covering specialist cases + adversarial negative controls (conflicts, omissions, redactions, bad citations, wrong polarity, degraded DB) | **Yes** (`load_all_r52_fixtures`) |
| **R5.2-C Standalone Correction Fixtures** | `tests/fixtures/r52c_correction_fixtures.json` | `33` fixtures | Standalone synthetic scenarios targeting `Q07`, `Q08`, `Q09`, `Q17`, multi-FY `P4-BP03` (`5`), and mixed-polarity `P5-CROSS07` (`2`) | **Yes** (0 DB/LLM) |
| **R4.3 Evaluation Criteria & Scenarios** | `docs/stages/stage8r/R4_3_SPECIALIST_RESPONSIBILITIES/R43_CONTROLLED_EVALUATION_SCENARIOS.json`, `R43_EVALUATION_AND_ACCEPTANCE_CRITERIA.md` | `35` scenarios + `7` gates | Authoritative acceptance definitions (`R43-GATE-A1..A4`, `B1..B3`) | **Yes** (reference specs) |
| **R5.2-F Final Regression Suite** | `tests/test_r5_2_f_final_corrections.py` | `46` tests | Automated regression covering all `33` standalone fixtures + `13` generalized `L01..L05` + R5.1 replay checks | **Yes** |
| **Future Live Reasoning Evals (Stage 10 / KB-2)** | *(Not yet created)* | Pending | Actual end-to-end live Qwen `qwen3.5-9b` + expanded Kochi corpus (`ISS-003`/`ISS-004`) specialist reasoning runs | **No** (requires live vLLM & expanded AuraDB) |

---

## 4. How to Test an Individual Specialist Completely Offline

To develop and test any specialist in Stage 9 / Stage 10 without Neo4j AuraDB or a live Qwen server:

1. **Load inputs strictly through `tests.fixtures.agent_evaluation_loader`:**
   - Use `load_all_r52_fixtures()` filtered by `fixture.specialist_role` + `build_canonical_input_from_fixture(fixture)`, OR `load_r51_live_captures()` + `replay_r51_capture_offline(sample, specialist_role=...)`.
   - Keep `fixture.expected_outcome` / `expected_oracle` only in `assert` statements after running the specialist!
2. **Inject an offline transport double into `OpenAICompatibleLLMProvider`:**
   - Instantiate `OpenAICompatibleLLMProvider(..., transport=your_fake_http_callable)` returning valid `/v1/models` and `/v1/chat/completions` JSON payloads containing `SpecialistDraftOutput` JSON (or simulated bad drafts / timeouts / thinking-tag leakage / malformed JSON to test error handling).
   - Consult `tests/test_r3_1_targeted_provider_closure.py` and `tests/test_r4_2_agent_output_contract.py` for existing deterministic transport doubles.
3. **Assert validator enforcement (`validate_agent_output`):**
   - On blocked `eligibility_decision`, verify **0 HTTP calls** reached your fake transport and `build_deterministic_abstention_output` returned `INSUFFICIENT_EVIDENCE` / `UNRESOLVED_CONFLICT` / `SERVICE_DEGRADED` cleanly.
   - On synthesis-eligible inputs, verify clean drafts pass all `DETERMINISTIC_ACCEPTANCE_GATES` (`A1..A4`, `B1..B3`) and adversarial drafts (invented citations, affirmed contradicted claims, unverified financial approvals) are deterministically rejected/downgraded.

---

## 5. Exact PowerShell Verification Commands (Run from `D:\Project_new\Project`)

```powershell
# 1. Read-only contract & fixture loader smoke check
.\.venv\Scripts\python.exe -c "from src.agents import adapt_retrieval_to_agent_input, validate_agent_output, get_specialist_profile; from tests.fixtures.agent_evaluation_loader import load_all_r52_fixtures; print('profiles:', 5, 'r52:', len(load_all_r52_fixtures()))"

# 2. Run R5.2-F final correction regression suite (46 tests, strictly offline)
.\.venv\Scripts\python.exe -m pytest tests/test_r5_2_f_final_corrections.py -v

# 3. Run all agent, contract, fixture, applicability & provider tests offline
.\.venv\Scripts\python.exe -m pytest -m "not integration" tests/test_r3_1_llm_provider_compatibility.py tests/test_r3_1_targeted_provider_closure.py tests/test_r4_1_agent_input_contract.py tests/test_r4_2_agent_output_contract.py tests/test_r4_3_specialist_responsibilities.py tests/test_r5_2_controlled_agent_fixtures.py tests/test_r5_2_c_evidence_sufficiency.py tests/test_r5_2_f_final_corrections.py -q

# 4. Run full confirmed-safe offline suite (withholds all 18 integration tests)
.\.venv\Scripts\python.exe -m pytest -m "not integration" -rsxXfE -q
```
