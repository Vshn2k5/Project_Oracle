# Project Oracle — Canonical Entity Vocabulary Contract (`r2.1_canonical_entity_vocabulary_v1`)

**Authoritative Python Constants:** `CANONICAL_DOMAIN_ENTITY_TYPES`, `CANONICAL_PROVENANCE_NODE_TYPES`, `CANONICAL_NODE_LABELS` in [`src/models/knowledge_graph.py`](../../../src/models/knowledge_graph.py), re-exported and governed by [`src/extraction/ontology.py`](../../../src/extraction/ontology.py).

---

## 1. Active Operational Domain Entity Types (7 Types)

Every domain node persisted in Neo4j AuraDB Free, emitted by structured extraction, indexed by `EntityResolver`, or traversed by `GraphRetriever` MUST belong to one of these 7 canonical labels:

### 1.1 `Zone`
- **Definition:** Named or general geographic/spatial area, municipal ward, district, city, coastal belt, or flood-prone corridor.
- **Required Properties:** `id`, `name`, `entity_type`.
- **Optional Properties:** `description`, `source_chunk_id`.
- **Identity & Deduplication:** `ENT-{sha256[:12]}` from normalized lowercase name scoped by normalized geographic `jurisdiction` (`_LOCAL_SCOPED_LABELS`). Distinct cities/districts (e.g., `Ward 12` in Kochi vs `Ward 12` in Chennai) never collide.
- **Validation Rules:** Accepts spatial designations (`Ward 12`, `Kochi`, `densely populated areas`); rejects institutions/corporations (`Kochi Municipal Corporation`), strict natural waterbodies without zone framing (`Vembanad Lake`), pure weather phenomena, and financial amounts.
- **Agent-Facing Evidentiary Boundary:** Presence of a `Zone` node proves only that the location was extracted; it does NOT establish exposure, risk severity, or applicability without grounded `Claim` + `Evidence` records.

### 1.2 `Risk`
- **Definition:** General flood or inundation hazard type, structural failure hazard, or projected/hypothetical risk category (e.g., `monsoon flooding`, `flash floods`, `dam failures`, `100-year flood hazard`, `projected 2050 sea-level rise flood risk`).
- **Required Properties:** `id`, `name`, `type`, `entity_type`.
- **Optional Properties:** `severity`, `description`, `source_chunk_id`.
- **Identity & Deduplication:** Normalized lowercase hazard type (`ENT-{sha256[:12]}`).
- **Validation Rules:** Accepts general and projected/hypothetical hazards; **rejects** dated/named observed weather episodes (`Cyclone Ockhi 2017`, `August 2018 Kerala extreme rainfall event`, `15 August 2018 cloudburst`) via `classify_hazard_vs_event()`.
- **Agent-Facing Evidentiary Boundary:** A general `Risk` type is NOT proof that a specific historical event occurred or that a zone's risk is quantified.

### 1.3 `Infrastructure`
- **Definition:** Built civil, stormwater, drainage, pumping, flood-defense, transport, or critical structural asset (e.g., `storm drains`, `roads`, `buildings`, `underpasses`, `levees`, `dams`, `coastal pumping stations`, engineered drainage canals).
- **Required Properties:** `id`, `name`, `type`, `entity_type`.
- **Optional Properties:** `description`, `source_chunk_id`.
- **Identity & Deduplication:** Verified regional built-asset aliases merge strictly under matching jurisdiction (`TP Canal` / `Thevara-Perandoor Canal` in Kochi/Ernakulam -> `perandoor canal`); generic assets (`canal`, `road`, `drain`) stay separate from named assets.
- **Validation Rules:** Rejects locations (`United States`, `cities`), organizations (`municipal engineering department`), strict natural waterbodies (`Periyar River`, `Vembanad Lake`, `Mangalavanam Wetland`, `Chilavannoor Lake`), and explicitly natural-described watercourses (`Karamana Canal` described as `natural watercourse`). Unqualified canals (e.g., `Champakkara Canal`) return `classification="ambiguous_watercourse"` and emit `AMBIGUOUS_WATERCOURSE_CLASSIFICATION` warning so uncertainty is preserved.

### 1.4 `Mitigation`
- **Definition:** Flood-reduction, preparedness, retrofitting, operational clearance, or non-structural safety measure (`permeable pavement retrofits`, `community safety plan`, `sea-wall strengthening`, `operation breakthrough`).
- **Required Properties:** `id`, `name`, `type`, `entity_type`.
- **Optional Properties:** `description`, `source_chunk_id`.
- **Validation Rules:** Rejects bare organizations, natural waterbodies, meteorological episodes, and financial amounts.

### 1.5 `Budget`
- **Definition:** Explicit monetary allocation, grant, estimate, or fund amount (`INR 25 lakh`, `INR 40 lakh`, `INR 18 crore`).
- **Required Properties:** `id`, `name`, `entity_type`.
- **Optional Properties:** `amount`, `currency`, `fiscal_year`, `description`, `source_chunk_id`.
- **Validation Rules:** Currency/amount phrases classified outside `Budget` raise `MISCLASSIFIED_BUDGET`.
- **Agent-Facing Evidentiary Boundary:** A `Budget` node NEVER establishes sanctioned approval, disbursement, or fiscal-year validity on its own; `FUNDS` edges require explicit commitment wording and are blocked for proposed/estimated quotes.

### 1.6 `Policy`
- **Definition:** Statutory act, regulation, zoning rule, building code, guideline, plan, or formal policy instrument (`Disaster Management Act 2005`, `Urban Flood Building Code`, `Municipal Floodplain Zoning Policy`, `KSDMA Flood Action Plan`).
- **Required Properties:** `id`, `name`, `title`, `policy_type`, `entity_type`.
- **Optional Properties:** `description`, `source_chunk_id`.
- **Validation Rules:** Rejects issuing organizations (`KSDMA`, `NDMA`, `Ernakulam DDMA`, `Kochi Municipal Corporation`) when named alone without a policy/act/plan/code instrument head (`OUT_OF_ONTOLOGY_ORGANIZATION`).

### 1.7 `Project`
- **Definition:** Named or proposed civil engineering, drainage rehabilitation, or capital works project (`drainage rehabilitation project`, `Integrated Urban Regeneration and Water Transport System` / `IURWTS`).
- **Required Properties:** `id`, `name`, `entity_type`.
- **Optional Properties:** `status`, `description`, `source_chunk_id`.
- **Validation Rules:** Rejects bare organizations without a project/program/scheme head, natural features, weather phenomena, and financial amounts.

---

## 2. Provenance Node Vocabulary (4 Types — Strictly Non-Domain)

- `Document` — ingested source document metadata and SHA-256 / original-source provenance.
- `Chunk` — page-aware text segment (`page_number=-1` when unknown) and optional 384-dim `all-MiniLM-L6-v2` vector.
- `Claim` — standalone atomic assertion extracted from text and deduplicated safely by `compute_canonical_claim_identity()`.
- `Evidence` — verbatim quotation and support polarity (`supports: bool`) linked via `(Claim)-[:SUPPORTED_BY]->(Evidence)-[:DERIVED_FROM]->(Chunk)`.

**Invariant:** Provenance labels are rejected by `Entity.__post_init__()`, `CanonicalEntityResolver.resolve()`, `check_entity_ontology_compatibility()`, and `KnowledgeGraphRepository.batch_upsert_entities()`.

---

## 3. Alias Normalization & Rejection Contract (`resolve_entity_type`)

- **Permitted Case/Synonym Aliases (`ENTITY_TYPE_ALIASES`):** Exact lowercase/case-folded canonical names plus unambiguous equivalents (`hazard`/`flood_risk -> Risk`, `asset -> Infrastructure`, `intervention -> Mitigation`, `funding -> Budget`, `regulation -> Policy`). Note that `check_entity_ontology_compatibility()` and `ExtractedEntitySchema` still enforce exact TitleCase canonical labels (`ENTITY_TYPES`) at extraction boundaries.
- **Conservative Non-Coercion:** Unknown strings (`SensorReading`) -> `status="unsupported"`; malformed inputs (`""`, `" Zone "`, `"Zone; DROP"`, `"Zone123"`, `None`, `42`) -> `status="malformed"`; provenance strings (`"Claim"`) -> `status="provenance_not_domain"`; deferred candidates (`"Organization"`, `"Agency"`, `"NaturalFeature"`, `"WeatherEvent"`) -> `status="deferred_not_active"`.

---

## 4. Deferred Operational Extensions (`DEFERRED_ENTITY_TYPES`)

| Deferred Type | Subtypes / Roles | Status | Prerequisite to Activate |
|---|---|---|---|
| `Organization` | `agency`, `authority`, `department`, `municipal_corporation`, `ministry`, `board` | `pending_relationship_and_schema_activation` | R2.2 relationships (`OWNS`, `ISSUES`, `APPROVES`, `ALLOCATES`, `IMPLEMENTS`, `COORDINATES`) + Neo4j `organization_id_unique` constraint |
| `NaturalFeature` | `river`, `stream`, `lake`, `wetland`, `backwater`, `estuary`, `natural_drainage`, `watershed` | `pending_relationship_and_schema_activation` | R2.2 relationships (`FLOWS_THROUGH`, `CONTRIBUTES_TO`, `AFFECTED_BY`, `CONNECTED_TO`) + Neo4j `naturalfeature_id_unique` constraint |
| `WeatherEvent` | `rainfall_episode`, `cyclone`, `cloudburst`, `storm_surge_event`, `historical_flood_event` | `pending_relationship_and_schema_activation` | R2.2 relationships (`OCCURRED_IN`, `TRIGGERED`, `IMPACTED`) + temporal schema + `weatherevent_id_unique` constraint |
