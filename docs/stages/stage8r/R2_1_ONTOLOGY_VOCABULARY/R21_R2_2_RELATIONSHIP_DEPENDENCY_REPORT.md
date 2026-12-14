# Project Oracle — R2.2 Relationship Contract Dependency Handover Report

> Prepared at closure of **R2.1**. Per R2.1 scope boundaries, zero relationship types or compatibility rules were altered during R2.1.

---

## 1. Authoritative Entity Vocabulary Baseline Going Into R2.2

- **Active Domain Entity Types (7):** `Zone`, `Risk`, `Infrastructure`, `Mitigation`, `Budget`, `Policy`, `Project` (`VOCABULARY_CONTRACT_VERSION = "r2.1_canonical_entity_vocabulary_v1"`).
- **Provenance Node Types (4 — Non-Domain):** `Document`, `Chunk`, `Claim`, `Evidence`.
- **Deferred Domain Candidates Requiring R2.2 Relationship Contracts:** `Organization` (with `organization_role` subtypes), `NaturalFeature`, `WeatherEvent`.

---

## 2. Current Relationship Contract & Confirmed R2.2 Defects to Resolve

### 2.1 Currently Permitted Signatures (`src/extraction/ontology.py`)
`RELATIONSHIP_TYPES`:
- `HAS_RISK`: `(Zone -> Risk)`
- `AFFECTS`: `(Risk -> Infrastructure)`
- `REQUIRES`: `(Infrastructure -> Mitigation)`, `(Policy -> Mitigation)`
- `FUNDS`: `(Budget -> Mitigation)`, `(Budget -> Project)`
- `LOCATED_IN`: `(Project -> Zone)`, `(Infrastructure -> Zone)`, `(Mitigation -> Zone)`, `(Zone -> Zone)`
- `ADDRESSES`: `(Project -> Risk)`, `(Mitigation -> Risk)`
- `REGULATES`: `(Policy -> Infrastructure)`, `(Policy -> Zone)`
- `APPLIES_TO`: `(Policy -> Project)`, `(Policy -> Zone)`, `(Policy -> Infrastructure)`, `(Policy -> Mitigation)`

Provenance edges (persisted by `repository.py`, excluded from domain extraction schema):
- `CONTAINS` (`Document -> Chunk`), `MENTIONS` (`Chunk -> DomainEntity`), `ABOUT` (`Claim -> DomainEntity`), `SUPPORTED_BY` (`Claim -> Evidence`), `DERIVED_FROM` (`Evidence -> Chunk`).

### 2.2 Confirmed `ALLOCATES` vs `FUNDS` Schema Mismatch (`ISS-009` Part 2)
- `src/knowledge_graph/repository.py` defines `LINK_BUDGET_PROJECT` (line 333) using `:ALLOCATES` (`(Budget)-[:ALLOCATES]->(Project)`), while `LINK_BUDGET_MITIGATION` (line 276) uses `:FUNDS` (`(Budget)-[:FUNDS]->(Mitigation)`).
- **HOWEVER**, `src/extraction/ontology.py` and `src/extraction/schemas.py` ONLY permit `FUNDS` (allowing both `(Budget -> Mitigation)` and `(Budget -> Project)`), and omit `ALLOCATES` completely!
- **Impact:** If `Orchestrator._write_to_neo4j()` writes extraction outputs via `batch_link_relationships("FUNDS", ...)`, `Budget -> Project` uses `:FUNDS`; if `repository.link_budget_to_project()` is called directly, it writes `:ALLOCATES` — creating split relationship labels for identical semantics across single vs batch paths!
- **R2.2 Action Required:** Unify `FUNDS` vs `ALLOCATES` semantics (either standardize both single and batch paths on `FUNDS` vs distinguish sanctioned/proposed or `Organization -[:ALLOCATES]-> Budget` vs `Budget -[:FUNDS]-> Project|Mitigation`), and synchronize `repository.py`, `ontology.py`, `schemas.py`, `prompts.py`, and frontend `GRAPH_RELATIONSHIP_TYPES`.

### 2.3 Missing Domain Relationships Required for Future Activation of Deferred Types
| Deferred Entity Type | Required R2.2 Relationship Signatures & Directionality | Persistence & Retrieval Implication |
|---|---|---|
| `Organization` | `OWNS(Organization->Infrastructure)`, `ISSUES(Organization->Policy)`, `APPROVES(Organization->Project|Budget)`, `ALLOCATES(Organization->Budget|Project)`, `IMPLEMENTS(Organization->Mitigation|Project)`, `COORDINATES(Organization->Zone|Mitigation)` | Must keep clear directionality (`Organization -> Instrument/Asset`) so agencies do not conflate with `Policy` (`ISSUES` instead of `Policy` owning things). |
| `NaturalFeature` | `FLOWS_THROUGH(NaturalFeature->Zone)`, `CONTRIBUTES_TO(NaturalFeature->Risk)`, `CONNECTED_TO(Infrastructure->NaturalFeature)` (or bidirectional/explicit directional engineering interface), `AFFECTED_BY(NaturalFeature->WeatherEvent|Risk)` | Needed before extracting `Periyar River`, `Vembanad Lake`, or natural watercourses safely into Neo4j. |
| `WeatherEvent` | `OCCURRED_IN(WeatherEvent->Zone)`, `TRIGGERED(WeatherEvent->Risk)`, `IMPACTED(WeatherEvent->Infrastructure|NaturalFeature)` | Required alongside temporal metadata (`event_date`, `year`) so historical events (`Cyclone Ockhi 2017`) link cleanly without polluting standing `Risk` nodes. |

### 2.4 Shared-Evidence, Speculative Funding & Contradiction Semantics for R2.2
- `FUNDS` currently rejects speculative/proposed budget quotes via `_SPECULATIVE_FUNDING_PATTERN`, leaving proposed/estimated project funding unrepresented as a graph edge (`Budget` + `Project` both sit disconnected except via `Claim`s). R2.2 should evaluate an explicit `ESTIMATES` / `PROPOSED_BUDGET` relation (or explicit commitment qualifier on funding edges) while preserving the strict `UNCONFIRMED_FUNDING_COMMITMENT` guard on sanctioned `FUNDS`!
- Multiple `Evidence` records linked via `(Claim)-[:SUPPORTED_BY]->(Evidence)` (with `supports=True` and `supports=False`) are already preserved in `ContextBuilder` (`R1.1`); R2.2 must ensure relationship extraction/persistence never flattens contradictory edge quotations into single unattributed strings.
