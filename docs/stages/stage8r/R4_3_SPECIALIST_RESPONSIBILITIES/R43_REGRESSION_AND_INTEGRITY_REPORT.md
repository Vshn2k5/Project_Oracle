# R43 Regression, Test, and Integrity Report

---

## 1. Non-Overlapping Execution Results (Verified After Final Source Edit)

| Suite / Command | Result | Distinct Scope |
|---|---|---|
| `pytest tests/test_r4_3_specialist_responsibilities.py tests/test_r4_2_agent_output_contract.py tests/test_r4_1_agent_input_contract.py tests/test_models.py -v` | **81 passed, 0 failed** (`7.09s`) | `13` new R4.3 tests + `30` R4.2 tests + `26` R4.1 tests + `12` legacy model tests |
| `pytest -m "not integration" -q` | **766 passed, 18 deselected, 0 failed** (`65.95s`) | Complete offline Python regression suite (`753` prior + `13` new = `766`, zero double-counting) |
| `pytest tests/integration/test_aura_retrieval_readonly.py tests/integration/test_neo4j_connection.py -v` | **5 passed, 0 failed** (`54.03s`) | Live read-only AuraDB `d6cee752` checks (`13` mutating tests withheld) |
| AuraDB `read_session()` Count Verification | `nodes=32`, `rels=48`, `indexes=17` | Zero graph mutations |
| `node --test frontend/src/utils/evidenceCoverage.test.mjs` | **16 passed, 0 failed** | Frontend coverage/normalization unchanged |
| `cd frontend; npx tsc --noEmit` | **Exit code 0** | Zero TypeScript compile errors |
| Live Qwen / Colab Inference | **BLOCKED / PENDING** | Remote inference intentionally offline |

---

## 2. Change Ledger & SHA-256 Verification

| Status | Workspace Relative Path | Pre-R4.3 SHA-256 | Post-R4.3 SHA-256 |
|---|---|---|---|
| **Modified** | `src/models/agent_input.py` | `1f7c015acf8ccc4217a27e6b99c650941124bc2eb006b42f7c91ba76c338ecc7` | `b2b321ed09fba3b5ada27b255ba63a3732209ada87a9a4be1de57351a23b5d62` |
| **Modified** | `src/agents/input_adapter.py` | `39770b4536f90777584a8a034dce0654ae54be071f896ade856cc993a3a08fac` | `c4dc54cdaac19872222b53bfea60e2c75a7fb9edd148c7443945711e2a713d43` |
| **Modified** | `src/models/agent_output.py` | `b094a80f58cc6ea174291e496b2fa9de90fe01a718f62e4b4b6a28eac075ce6e` | `bdeefbe62a062f74fc69cc2e82454b26e80955e91734500b26c631b98083ec6f` |
| **Modified** | `src/agents/output_validator.py` | `26f4e5a5b562104a795a522ba46d7b0980078d3b520142dc6ec7b6305eae180a` | `086eafa0bd5828b6d40ac767a4eec1ce4df443887e4e8d26034c8fff9c981826` |
| **Modified** | `src/models/agent.py` | `430dac12b176c81521934fd18666a517d2b12839939a1f8b22d0342e6a3fde3d` | `edbc1fc50aab4fd3ae8d2b2db3fc1b49511ce7fc36c62b64c157f17c50afcaa5` |
| **Modified** | `src/models/__init__.py` | `a9717338f35cbb68a9925433c2c90e804541362aa36e50b5c4d19761e4183fdf` | `defff6104ddae460850d7973bc6043b378ba79751830faf8864b3c51206516b4` |
| **Modified** | `src/agents/__init__.py` | `4e1d1d758d2e6c2948a277b6bf4d198118985d4293541812557a044546d99fbd` | `81fe08a829b0c582e66e08cbbaf2c79fe7a44d7da5a4a5249760cbc0b2f7eabc` |
| **Created** | `src/models/specialist_profiles.py` | `N/A (new file)` | `958d045ac31b9d5090fcb0b04547be0eac5c1b2d8213f0ff134ee13606b1e0f3` |
| **Created** | `tests/test_r4_3_specialist_responsibilities.py` | `N/A (new file)` | `d9fb530edd5c6185200f63b54fdb895d4cdfd64aa6912ea3941e2a54f8dba670` |

---

## 3. Isolated Rollback & Repository Preservation Verification

`docs/stages/stage8r/R4_3_SPECIALIST_RESPONSIBILITIES/rollback_r4_3.patch` passed `git apply --check` and `git apply` inside an isolated temporary Git repository (`core.autocrlf=false`):
- Both newly created files (`src/models/specialist_profiles.py`, `tests/test_r4_3_specialist_responsibilities.py`) were cleanly deleted.
- All 7 modified files were restored byte-for-byte to their exact pre-R4.3 SHA-256 hashes listed above.
- Historical reports, `.env`, `ORACLE-Dataset`, and `Oracle-Team-Repo` remain untouched.
