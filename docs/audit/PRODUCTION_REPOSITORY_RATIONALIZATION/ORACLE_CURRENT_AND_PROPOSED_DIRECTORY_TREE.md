# Project Oracle — Current and Proposed Directory Tree

**Audit Date:** 2026-12-14  
**Phase:** O — Recommended Final Production Repository Structure  
**Constraint:** Preserves Phase I neuro-symbolic GraphRAG architecture, `src/` Python import namespace, and `tests/fixtures/agent_evaluation_loader.py` contracts. **Not executed during this audit.**

---

## 1. Actual Current Directory Tree (`D:\Project_new\Project` & Siblings)

```text
D:\Project_new\
├── LLM-before-reset.ipynb               [DUPLICATE of Project/LLM.ipynb]
├── Neo4j-b56a0597-Created-2026-12-03.txt [SECURITY_REMEDIATION: plaintext creds]
├── venv\                                [STRAY partial venv, 1.49 MB]
├── ORACLE-Dataset\                      [SPLIT: only .venv (252.41 MB) & .pytest_cache]
├── Project-working\                     [MIRROR Git repo + tracked .env + embedded ORACLE-Dataset (540 MB)]
└── Project\                             [AUTHORITATIVE PRIMARY CODE WORKSPACE, 1,551.06 MB]
    ├── .env / .env.example / .gitignore
    ├── .gemini/  .impeccable/           [Local IDE configs]
    ├── .git/  .venv/  venv/  .pytest_cache/  __pycache__/
    ├── Oracle-Team-Repo\                [NESTED clone of Final-year-Project_Oracle.git, 26.59 MB]
    ├── Audits\                          [14 stage reports + screenshots/ (8 PNGs)]
    ├── artifacts\                       [oracle_extraction_bundle_v3.zip]
    ├── data\raw\Floods.pdf              [3.33 MB test/pilot PDF]
    ├── docs\
    │   ├── Stage2_Final_Report.md, Stage3_Final_Report.md, query_workload.md
    │   ├── audit\2026-12-06\            [9 prior audit artifacts]
    │   ├── audit\PRODUCTION_REPOSITORY_RATIONALIZATION\ [Current 11 audit deliverables]
    │   └── stages\stage8r\              [20 subdirs, 228 files, 6.11 MB]
    ├── frontend\                        [React 19 + Vite SPA + build/ + node_modules/ + .kilo/ + .env.local]
    ├── notebooks\                       [EMPTY dir]
    ├── reports\phase1\                  [EMPTY dir]
    ├── scratch\                         [pre_r4_2/, pre_r4_3/, r5_1/]
    ├── src\                             [agents/, api/, config/, embeddings/, evaluation/, extraction/, ingestion/, knowledge_graph/, models/, retrieval/]
    ├── tests\                           [43 root test files + fixtures/ (7) + integration/ (6)]
    ├── LLM.ipynb                        [21-cell Colab vLLM notebook]
    ├── launch_oracle.py / start_oracle.bat
    ├── ingest.py / ingest_smoke_test.py / retrieve.py
    ├── oracle_backend.log / oracle_frontend.log
    ├── oracleFrontend (2).zip           [48.97 MB teammate frontend zip]
    └── pyproject.toml / requirements.txt / pytest.ini
```

---

## 2. Proposed Final Production Directory Tree

```text
D:\Project_new\
├── ORACLE-Dataset\                      [REUNIFIED EXTERNAL DATASET WORKSPACE (outside app Git)]
│   ├── 01_raw\ .. 15_rejected\
│   ├── scripts\  tests\  pyproject.toml  requirements.txt  README.md  .venv\
├── Oracle-Team-Repo\                    [RELOCATED SIBLING TEAM CLONE]
└── Project\                             [CLEAN AUTHORITATIVE PRODUCTION REPOSITORY]
    ├── .env (untracked, gitignored) / .env.example / .gitignore
    ├── pyproject.toml                   [Consolidated extras: core, [agent], [gemini], [dataset], [dev] + lockfile]
    ├── pytest.ini / README.md (updated to Stage 8.1/R6)
    ├── launch_oracle.py / start_oracle.bat
    ├── src\                             [Preserved package layout -> zero breaking import churn]
    │   ├── models\                      [Shared Pydantic/dataclass contracts; agent.py deprecated later]
    │   ├── config\                      [Settings & future DomainPack loader]
    │   ├── ingestion\                   [pdf_reader, text_cleaner, chunker, controlled, deduplication, orchestrator, recovery]
    │   ├── extraction\                  [llm, pipeline, prompts, ontology, schemas, cache, evaluation, fixture_provider]
    │   ├── embeddings\                  [embedder, cache]
    │   ├── knowledge_graph\             [connection, schema, repository, canonical, capacity]
    │   ├── retrieval\                   [pipeline, query_analyzer, entity_resolver, vector/keyword/graph_retriever, fusion, context_builder, applicability]
    │   ├── agents\                      [input_adapter, output_validator + future Stage 9-12 modules]
    │   ├── verification\                [Future Stage 13 symbolic verification engine]
    │   ├── evaluation\                  [Future Stage 15 ablation & IR metrics harness]
    │   └── api\                         [main.py, lifespan.py, dependencies.py, schemas.py, routes/]
    ├── frontend\                        [React + Vite SPA; dead files removed, build/ & node_modules/ gitignored]
    ├── scripts\
    │   └── cli\                         [ingest.py, retrieve.py, ingest_smoke_test.py]
    ├── notebooks\
    │   └── LLM_Qwen35_Colab_vLLM.ipynb  [Renamed/moved from root LLM.ipynb; Cell 17 stays synced]
    ├── data\
    │   └── raw\Floods.pdf               [Kept for conftest.py & smoke tests; or symlinked/kept small]
    ├── tests\                           [Unit, integration/, fixtures/]
    ├── docs\
    │   ├── architecture\                [Stage2/3 summaries, query_workload.md, canonical contracts]
    │   ├── api\                         [Stage 8.1/8.2 API reference]
    │   ├── handover\                    [Or keep R5_3 & R6 under stages/stage8r/ if links preserved]
    │   ├── audit\                       [2026-12-06/ + PRODUCTION_REPOSITORY_RATIONALIZATION/]
    │   ├── evidence\                    [Moved from Audits/ + screenshots/]
    │   └── stages\stage8r\              [Preserved in place for agent_evaluation_loader.py & test_iss007* paths]
    └── archive\
        └── historical\                  [artifacts/oracle_extraction_bundle_v3.zip, scratch/r5_1/raw_captures.json, unreferenced stage8r/*.patch]
```

---

## 3. Current-to-Proposed Path Mapping & Impact Analysis

| Current Path | Proposed Path | Reason for Change | Affected References / Compatibility Requirements | Migration Risk |
|---|---|---|---|---|
| `Project/LLM.ipynb` | `Project/notebooks/LLM_Qwen35_Colab_vLLM.ipynb` | Populates empty `notebooks/` dir and removes root clutter | Update references in `README.md` & R5.3/R6 docs; zero Python imports | Low |
| `Project/ingest.py`, `retrieve.py`, `ingest_smoke_test.py` | `Project/scripts/cli/*` | Separate legacy Stage 1-3 CLIs from app root launcher | `ingest_smoke_test.py` uses relative `Path("data/raw/Floods.pdf")`; fix path resolution (`Path(__file__).resolve().parents[2]`) | Low |
| `Project/Audits/*` | `Project/docs/evidence/audits/*` & `screenshots/stage8_1/` | Consolidate scattered audit docs under `docs/` | Update relative links in `README.md` & Stage 8.1 report; check zero pytest path assertions (`0` found) | Low |
| `Project/artifacts/oracle_extraction_bundle_v3.zip`, `scratch/r5_1/raw_captures.json`, unreferenced `stage8r/*.patch` | `Project/archive/historical/*` | Declutter active tree while retaining reproducibility | Keep `rollback_r1_2.patch` & `rollback_r1_3.patch` in `docs/stages/stage8r/` because `test_iss007a_v` & `test_iss007b_v` assert them | Medium if test-referenced patches moved |
| `Project/Oracle-Team-Repo/` | `D:\Project_new\Oracle-Team-Repo\` | Eliminate nested `.git` clone inside `Project/` | Preserve `ai_agents/README.md` sync | Low |
| `Project-working/ORACLE-Dataset/` | `D:\Project_new\ORACLE-Dataset\` | Restore canonical external dataset path referenced by manifests & `README.md` | Reconcile with orphaned `.venv` at `D:\Project_new\ORACLE-Dataset\`; verify `ingest_approved_corpus.py --mode preview` | Medium |
| `Project/src/*`, `Project/tests/*`, `Project/data/raw/Floods.pdf`, `Project/docs/stages/stage8r/R5_1_*` & `R5_2_*` | **Unchanged** | Preserves all Python imports, `pyproject.toml` `include=["src*"]`, `conftest.py`, and `agent_evaluation_loader.py` | Zero breakage to 1,005 tests or delegated R6 agent team | None |
