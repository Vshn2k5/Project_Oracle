# R51 Field Mapping, Public Interfaces and Capture Guide

---

## 1. Established Interfaces & Signatures

| Component | Import Path | Verified Interface |
|---|---|---|
| **Internal Retrieval** | `from src.retrieval.pipeline import RetrievalPipeline` | `retrieve(query: str, top_k: int = 10, *, vector_threshold: float | None = None, keyword_threshold: float | None = None) -> RetrievedContext` |
| **API App Lifespan** | `from src.api.lifespan import build_app_state, OracleAppState` | Initializes `DatabaseLifecycleManager`, `GraphReadService`, `EntityResolver`, CPU `EmbeddingModel`, and `RetrievalPipeline` using strictly read-only startup queries |
| **Public Retrieval API** | `POST /api/v1/retrieval/search` (`src/api/routes/retrieval.py`) | Request: `SearchRequest(query, top_k=5, vector_threshold=None, keyword_threshold=None, refresh_entity_catalog=False)` -> Response: `SearchResponse` |
| **Input Adapter** | `from src.agents import GraphRAGAgentInputAdapter, adapt_retrieval_to_agent_input` | `adapt_retrieval_to_agent_input(retrieval_payload, *, specialist_role, request_id=None, mandatory_evidence_ids=(), max_evidence_tokens=1200, ...)` -> `CanonicalAgentInput` |
| **Specialist Contract** | `from src.agents import SpecialistRole, CanonicalAgentInput, ModelVisibleContext, ReasoningEligibilityDecision, ResourceBudgetSummary, get_specialist_profile` | Exposes all 5 roles (`risk_analysis`, `infrastructure_planning`, `budget_prioritization`, `policy_compliance`, `mitigation_preparedness`) and role boundaries (`r4.3_specialist_profiles_v1`) |

OpenAPI specification for `POST /api/v1/retrieval/search` was verified live via `/openapi.json`.

---

## 2. Internal (`RetrievedContext`) vs. Public API (`SearchResponse`) Comparison

Verified directly across `R51-Q01`, `R51-Q11`, and `R51-Q16` (`status_code=200`, `status_match=True`, `chunk_ids_match=True`, `claim_ids_match=True`, `evidence_ids_match=True`):

| Concept | Internal `RetrievedContext` | Public `SearchResponse` | Key Serialization Notes |
|---|---|---|---|
| **Request Identity** | Not stored on `RetrievedContext` | Generated `request_id` (`req-<hex>`) | Adapter creates deterministic `agin-<hash>` if caller omits `request_id` |
| **Chunks** | `tuple[RetrievedChunk, ...]` | `list[RetrievedChunkDTO]` | Both carry verbatim chunk text, `page_number`, `document_id`, `source_title`, `source_origin`, raw & normalized scores; `R51_ACTUAL_RETRIEVAL_RESPONSES.json` sanitizes `source_path` to basename |
| **Catalog Refresh** | Caller invokes `invalidate_entity_cache()` directly | `SearchRequest.refresh_entity_catalog: bool` | Exposed safely on API request |
| **Applicability & Evidence** | `evidence_coverage: Mapping`, `claims`, `evidence`, `sources`, `relationships`, `entities`, `component_statuses`, `component_latencies_ms` | Equivalent JSON dicts/lists | Preserved identically across both routes; adapter normalizes page numbers (`-1`/`0` -> `Page unknown`) |
