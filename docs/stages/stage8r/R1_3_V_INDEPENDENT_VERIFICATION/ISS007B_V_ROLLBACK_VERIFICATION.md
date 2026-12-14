# Project Oracle — Rollback Verification Report (`R1.3-V`, Addressing `R13-F09`)

---

## 1. Historical `rollback_r1_3.patch` Defect Reproduction

The original R1.3 rollback patch at [`docs/stages/stage8r/R1_3_ISS007_RELEVANCE/rollback_r1_3.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_3_ISS007_RELEVANCE/rollback_r1_3.patch) (`SHA-256: 44db2afc437fcbeff213b13d8a927547c94eaced553f292490cb348262c4c511`) was **preserved untouched**.

- **Observed failure under `git apply --numstat` / `git apply --check`:** `rc = 1` because diff headers include non-standard parenthetical suffixes (`--- a/src/retrieval/pipeline.py (post-R1.3)` / `+++ b/src/retrieval/pipeline.py (pre-R1.3)`), causing Git to look for nonexistent files ending with ` (pre-R1.3)`.

---

## 2. Corrected R1.3 Rollback Artifact (`rollback_r1_3_corrected.patch`)

- **Path:** [`rollback_r1_3_corrected.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_3_V_INDEPENDENT_VERIFICATION/rollback_r1_3_corrected.patch) (`12,501 bytes`, `SHA-256: 415e44ca276bec2aa82ee5cefc334d1143150d31a7a196ceb79fa929d14734dd`)
- **Targets Covered (R1.3 -> pre-R1.3):**
  - `src/retrieval/applicability.py` (deleted on rollback)
  - `tests/test_iss007b_relevance_applicability.py` (deleted on rollback)
  - `src/models/retrieval.py`
  - `src/api/schemas.py`
  - `src/api/routes/retrieval.py`
  - `src/retrieval/pipeline.py`
  - `tests/test_stage8_retrieval_and_api.py`
- **Isolated Temporary Verification Results:**
  - Verified cleanly under `git apply --check` (`rc=0`) against isolated pre-rollback R1.3 baseline tree and restored **5/5** recoverable pre-R1.3 baselines byte-exact against `scratch/pre_r1_3/` matching [`ISS007B_CHANGE_LEDGER.md`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_3_ISS007_RELEVANCE/ISS007B_CHANGE_LEDGER.md).
  - **Honest Stack-Ordering Disclosure:** When tested against current post-R1.2-V + post-R1.3-V disk state, **4/5** modified targets pass (`rc=0`) once R1.3-V is reversed first; `src/retrieval/pipeline.py` shows expected context drift (`rc=1`) solely because R1.2-V subsequently hardened `pipeline.py` after R1.3 (`pipeline.py` pre-R1.3 hunk is documented accurately without faking cross-stage merge edits).

---

## 3. R1.3-V Hardening Rollback Artifact (`rollback_r1_3_v.patch`)

- **Path:** [`rollback_r1_3_v.patch`](file:///d:/Project_new/Project/docs/stages/stage8r/R1_3_V_INDEPENDENT_VERIFICATION/rollback_r1_3_v.patch) (`64,772 bytes`, `SHA-256: 679c8b8c1f09ce15b65e14c4c29eb8b8b41ec7428fc4dcbcb1f711ba2ea862f0`)
- **Generated With:** `git diff` style clean `a/` & `b/` headers under `core.autocrlf=false`.
- **Targets Covered (`R1.3-V` -> exact pre-R1.3-V baseline):**
  - `src/retrieval/applicability.py`
  - `frontend/src/types/oracleApi.ts`
  - `frontend/src/pages/AskOraclePage.tsx`
  - `tests/test_iss007b_v_independent_verification.py` (removed cleanly)
- **Isolated Temporary Verification Result:**
  - `git apply --check`: **`rc=0`**
  - Byte-exact SHA-256 match against `scratch/pre_r1_3_v/`: **`3/3` PASS** (`applicability.py`, `oracleApi.ts`, `AskOraclePage.tsx`), and operational working tree remained untouched.
