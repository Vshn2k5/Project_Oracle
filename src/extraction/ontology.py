"""
Authoritative Project Oracle Extraction Ontology, Evidence Matcher, and Quality Gate.

Defines deterministic symbolic rules aligned with ``src/extraction/schemas.py``
and ``src/knowledge_graph/repository.py`` without modifying the Neo4j schema.

Explicitly separates five verification levels:
1. Schema-valid (Pydantic structural compliance).
2. Ontology-compatible (valid entity categories, domain/range, directionality, no out-of-ontology forcing).
3. Evidence-matched (exact or whitespace/Unicode-normalized verbatim span traceable to source).
4. Semantically reviewed (human or domain-expert inspection).
5. Semantically entailed (logical entailment verified — never assumed from syntax or quotes alone).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import re
from typing import Any, Final, Sequence
import unicodedata

from src.models.knowledge_graph import (
    CANONICAL_DOMAIN_ENTITY_TYPES,
    CANONICAL_DOMAIN_RELATIONSHIP_TYPES,
    CANONICAL_NODE_LABELS,
    CANONICAL_PROVENANCE_NODE_TYPES,
    CANONICAL_PROVENANCE_RELATIONSHIP_TYPES,
    CANONICAL_RELATIONSHIP_TYPES,
    SUPPORTED_BY_POLARITY_VALUES,
)

# ---------------------------------------------------------------------------
# Authoritative Entity & Relationship Ontology Definitions
# ---------------------------------------------------------------------------

VOCABULARY_CONTRACT_VERSION: Final[str] = "r2.1_canonical_entity_vocabulary_v1"
RELATIONSHIP_CONTRACT_VERSION: Final[str] = "r2.2_canonical_relationship_contract_v1"

ENTITY_TYPES: Final[tuple[str, ...]] = CANONICAL_DOMAIN_ENTITY_TYPES

PROVENANCE_ENTITY_TYPES: Final[tuple[str, ...]] = CANONICAL_PROVENANCE_NODE_TYPES

ALL_NODE_LABELS: Final[tuple[str, ...]] = CANONICAL_NODE_LABELS

RELATIONSHIP_TYPES: Final[tuple[str, ...]] = CANONICAL_DOMAIN_RELATIONSHIP_TYPES

PROVENANCE_RELATIONSHIP_TYPES: Final[tuple[str, ...]] = CANONICAL_PROVENANCE_RELATIONSHIP_TYPES

ALL_RELATIONSHIP_TYPES: Final[tuple[str, ...]] = CANONICAL_RELATIONSHIP_TYPES

LEGACY_RELATIONSHIP_TYPES: Final[dict[str, dict[str, str]]] = {
    "ALLOCATES": {
        "canonical": "FUNDS",
        "status": "legacy_alias_retired_for_writes",
        "read_compatibility": "allowed_in_find_relationships",
        "reason": "Unified budget-to-project/mitigation funding semantics on canonical FUNDS.",
    }
}

# Authoritative (source_entity_type, target_entity_type) matrix derived from
# src/knowledge_graph/repository.py and Project Oracle domain semantics.
RELATIONSHIP_COMPATIBILITY_MATRIX: Final[dict[str, frozenset[tuple[str, str]]]] = {
    "HAS_RISK": frozenset({("Zone", "Risk")}),
    "AFFECTS": frozenset({("Risk", "Infrastructure")}),
    "REQUIRES": frozenset(
        {
            ("Infrastructure", "Mitigation"),
            ("Policy", "Mitigation"),
        }
    ),
    "FUNDS": frozenset(
        {
            ("Budget", "Mitigation"),
            ("Budget", "Project"),
        }
    ),
    "LOCATED_IN": frozenset(
        {
            ("Project", "Zone"),
            ("Infrastructure", "Zone"),
            ("Mitigation", "Zone"),
            ("Zone", "Zone"),
        }
    ),
    "ADDRESSES": frozenset(
        {
            ("Project", "Risk"),
            ("Mitigation", "Risk"),
        }
    ),
    "REGULATES": frozenset(
        {
            ("Policy", "Infrastructure"),
            ("Policy", "Zone"),
        }
    ),
    "APPLIES_TO": frozenset(
        {
            ("Policy", "Project"),
            ("Policy", "Zone"),
            ("Policy", "Infrastructure"),
            ("Policy", "Mitigation"),
        }
    ),
}

PROVENANCE_RELATIONSHIP_MATRIX: Final[dict[str, frozenset[tuple[str, str]]]] = {
    "CONTAINS": frozenset({("Document", "Chunk")}),
    "MENTIONS": frozenset(tuple(("Chunk", lbl) for lbl in CANONICAL_DOMAIN_ENTITY_TYPES)),
    "ABOUT": frozenset(tuple(("Claim", lbl) for lbl in CANONICAL_DOMAIN_ENTITY_TYPES)),
    "SUPPORTED_BY": frozenset({("Claim", "Evidence")}),
    "DERIVED_FROM": frozenset({("Evidence", "Chunk")}),
}


@dataclass(frozen=True, slots=True)
class RelationshipTypeSpec:
    """Formal specification for each canonical domain or provenance relationship."""

    name: str
    category: str  # "domain" | "provenance"
    source_types: tuple[str, ...]
    target_types: tuple[str, ...]
    allowed_pairs: frozenset[tuple[str, str]]
    directionality_note: str
    semantic_rule: str
    description: str
    edge_properties: tuple[str, ...] = ()


RELATIONSHIP_DEFINITIONS: Final[dict[str, RelationshipTypeSpec]] = {
    "HAS_RISK": RelationshipTypeSpec(
        name="HAS_RISK",
        category="domain",
        source_types=("Zone",),
        target_types=("Risk",),
        allowed_pairs=RELATIONSHIP_COMPATIBILITY_MATRIX["HAS_RISK"],
        directionality_note="Directed exclusively from spatial Zone to flood/hazard Risk.",
        semantic_rule="Requires explicit exposure or hazard association in the quoted chunk.",
        description="Associates an administrative or geographic Zone with a flood Risk.",
        edge_properties=("description", "source_chunk_id"),
    ),
    "AFFECTS": RelationshipTypeSpec(
        name="AFFECTS",
        category="domain",
        source_types=("Risk",),
        target_types=("Infrastructure",),
        allowed_pairs=RELATIONSHIP_COMPATIBILITY_MATRIX["AFFECTS"],
        directionality_note="Directed exclusively from Risk to physical Infrastructure.",
        semantic_rule="Captures physical impact, vulnerability, inundation, or failure exposure.",
        description="Links a flood Risk to the Infrastructure asset it impacts or threatens.",
        edge_properties=("description", "source_chunk_id"),
    ),
    "REQUIRES": RelationshipTypeSpec(
        name="REQUIRES",
        category="domain",
        source_types=("Infrastructure", "Policy"),
        target_types=("Mitigation",),
        allowed_pairs=RELATIONSHIP_COMPATIBILITY_MATRIX["REQUIRES"],
        directionality_note="Directed from Infrastructure or Policy to required Mitigation.",
        semantic_rule="Represents an explicit engineering need or statutory mitigation mandate.",
        description="Specifies a Mitigation measure required by an Infrastructure asset or Policy.",
        edge_properties=("description", "source_chunk_id"),
    ),
    "FUNDS": RelationshipTypeSpec(
        name="FUNDS",
        category="domain",
        source_types=("Budget",),
        target_types=("Mitigation", "Project"),
        allowed_pairs=RELATIONSHIP_COMPATIBILITY_MATRIX["FUNDS"],
        directionality_note="Directed exclusively from Budget to funded Mitigation or Project (unifies legacy ALLOCATES).",
        semantic_rule="Emit ONLY for explicitly approved, sanctioned, released, or allocated funding — NEVER estimated/proposed.",
        description="Canonical financial-commitment edge linking a Budget allocation to a Project or Mitigation.",
        edge_properties=("description", "source_chunk_id", "financial_period"),
    ),
    "LOCATED_IN": RelationshipTypeSpec(
        name="LOCATED_IN",
        category="domain",
        source_types=("Project", "Infrastructure", "Mitigation", "Zone"),
        target_types=("Zone",),
        allowed_pairs=RELATIONSHIP_COMPATIBILITY_MATRIX["LOCATED_IN"],
        directionality_note="Directed from situated Project, Infrastructure, Mitigation, or child Zone to enclosing Zone (no self-loops).",
        semantic_rule="Requires explicit spatial containment or jurisdictional placement.",
        description="Places a Project, Infrastructure asset, Mitigation action, or sub-Zone inside a Zone.",
        edge_properties=("description", "source_chunk_id"),
    ),
    "ADDRESSES": RelationshipTypeSpec(
        name="ADDRESSES",
        category="domain",
        source_types=("Project", "Mitigation"),
        target_types=("Risk",),
        allowed_pairs=RELATIONSHIP_COMPATIBILITY_MATRIX["ADDRESSES"],
        directionality_note="Directed from intervention (Project or Mitigation) to target Risk.",
        semantic_rule="Requires explicit statement that the intervention reduces, prevents, or mitigates the Risk.",
        description="Connects a Project or Mitigation measure to the flood Risk it reduces.",
        edge_properties=("description", "source_chunk_id"),
    ),
    "REGULATES": RelationshipTypeSpec(
        name="REGULATES",
        category="domain",
        source_types=("Policy",),
        target_types=("Infrastructure", "Zone"),
        allowed_pairs=RELATIONSHIP_COMPATIBILITY_MATRIX["REGULATES"],
        directionality_note="Directed exclusively from Policy to regulated Infrastructure or Zone.",
        semantic_rule="Represents direct binding zoning, design, setback, or operational regulation.",
        description="Links a Policy instrument to the Infrastructure or Zone it governs.",
        edge_properties=("description", "source_chunk_id"),
    ),
    "APPLIES_TO": RelationshipTypeSpec(
        name="APPLIES_TO",
        category="domain",
        source_types=("Policy",),
        target_types=("Project", "Zone", "Infrastructure", "Mitigation"),
        allowed_pairs=RELATIONSHIP_COMPATIBILITY_MATRIX["APPLIES_TO"],
        directionality_note="Directed exclusively from Policy to scoped Project, Zone, Infrastructure, or Mitigation.",
        semantic_rule="Captures applicability scope, compliance eligibility, or guideline coverage.",
        description="Identifies the domain entity governed by or subject to a Policy.",
        edge_properties=("description", "source_chunk_id"),
    ),
    "CONTAINS": RelationshipTypeSpec(
        name="CONTAINS",
        category="provenance",
        source_types=("Document",),
        target_types=("Chunk",),
        allowed_pairs=PROVENANCE_RELATIONSHIP_MATRIX["CONTAINS"],
        directionality_note="Directed exclusively from Document to Chunk.",
        semantic_rule="Structural document decomposition link.",
        description="Connects an ingested Document node to each constituent Chunk.",
    ),
    "MENTIONS": RelationshipTypeSpec(
        name="MENTIONS",
        category="provenance",
        source_types=("Chunk",),
        target_types=CANONICAL_DOMAIN_ENTITY_TYPES,
        allowed_pairs=PROVENANCE_RELATIONSHIP_MATRIX["MENTIONS"],
        directionality_note="Directed exclusively from Chunk to mentioned domain Entity.",
        semantic_rule="Every persisted domain Entity extracted from a Chunk should carry source provenance.",
        description="Records which domain Entity appears in a Chunk.",
    ),
    "ABOUT": RelationshipTypeSpec(
        name="ABOUT",
        category="provenance",
        source_types=("Claim",),
        target_types=CANONICAL_DOMAIN_ENTITY_TYPES,
        allowed_pairs=PROVENANCE_RELATIONSHIP_MATRIX["ABOUT"],
        directionality_note="Directed exclusively from Claim to its subject domain Entity.",
        semantic_rule="Links a proposition Claim node to its grounded subject entity.",
        description="Identifies the primary domain Entity that a Claim makes an assertion about.",
    ),
    "SUPPORTED_BY": RelationshipTypeSpec(
        name="SUPPORTED_BY",
        category="provenance",
        source_types=("Claim",),
        target_types=("Evidence",),
        allowed_pairs=PROVENANCE_RELATIONSHIP_MATRIX["SUPPORTED_BY"],
        directionality_note="Directed exclusively from Claim to Evidence with claim-specific polarity metadata.",
        semantic_rule="Carries per-claim supports/polarity ('supports'|'contradicts'|'uncertain'|'missing') so shared Evidence supports distinct stances across Claims.",
        description="Associates a Claim with a verbatim Evidence excerpt and its claim-specific stance.",
        edge_properties=("supports", "polarity"),
    ),
    "DERIVED_FROM": RelationshipTypeSpec(
        name="DERIVED_FROM",
        category="provenance",
        source_types=("Evidence",),
        target_types=("Chunk",),
        allowed_pairs=PROVENANCE_RELATIONSHIP_MATRIX["DERIVED_FROM"],
        directionality_note="Directed exclusively from Evidence to originating Chunk.",
        semantic_rule="Anchors verbatim Evidence text back to the persisted source Chunk.",
        description="Links an Evidence quote to the Chunk from which it was extracted.",
    ),
}


@dataclass(frozen=True, slots=True)
class DeferredEntityRelationshipSpec:
    """Planned R2.2/R3 relationship specification for a deferred entity candidate (not yet active in Neo4j)."""

    entity_type: str
    activation_status: str
    proposed_relationships: tuple[str, ...]
    migration_notes: str


DEFERRED_ENTITY_RELATIONSHIP_SPECS: Final[dict[str, DeferredEntityRelationshipSpec]] = {
    "Organization": DeferredEntityRelationshipSpec(
        entity_type="Organization",
        activation_status="deferred_pending_schema_migration",
        proposed_relationships=(
            "OWNS(Organization->Infrastructure)",
            "ISSUES(Organization->Policy)",
            "APPROVES(Organization->Project|Budget)",
            "FUNDS(Organization|Budget->Project|Mitigation)",
            "IMPLEMENTS(Organization->Mitigation|Project)",
            "COORDINATES(Organization->Zone|Mitigation)",
        ),
        migration_notes="Requires Organization uniqueness constraint and entity migration before activation.",
    ),
    "NaturalFeature": DeferredEntityRelationshipSpec(
        entity_type="NaturalFeature",
        activation_status="deferred_pending_schema_migration",
        proposed_relationships=(
            "LOCATED_IN(NaturalFeature->Zone)",
            "AFFECTS(Risk->NaturalFeature)",
            "DRAINS_INTO(Infrastructure|Zone->NaturalFeature)",
            "REGULATES(Policy->NaturalFeature)",
        ),
        migration_notes="Requires NaturalFeature uniqueness constraint and re-classification of natural rivers/wetlands.",
    ),
    "WeatherEvent": DeferredEntityRelationshipSpec(
        entity_type="WeatherEvent",
        activation_status="deferred_pending_schema_migration",
        proposed_relationships=(
            "OCCURRED_IN(WeatherEvent->Zone)",
            "CAUSES(WeatherEvent->Risk)",
            "TRIGGERED_IMPACT_ON(WeatherEvent->Infrastructure)",
        ),
        migration_notes="Requires WeatherEvent uniqueness constraint and separation from standing flood Risk nodes.",
    ),
}


@dataclass(frozen=True, slots=True)
class RelationshipResolution:
    """Explicit outcome when resolving a candidate relationship name."""

    raw_type: str
    canonical_type: str | None
    status: str  # canonical_domain | canonical_provenance | legacy_alias | non_canonical_variant | unsupported | malformed
    reason: str


_ALLOWED_REL_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_\s-]{0,63}$")


def resolve_relationship_type(relationship_type: str) -> RelationshipResolution:
    """Classify a candidate relationship label against canonical R2.2 domain/provenance/legacy contracts."""
    raw = "" if relationship_type is None else str(relationship_type)
    cleaned = raw.strip()
    if not cleaned or not _ALLOWED_REL_NAME_RE.match(cleaned):
        return RelationshipResolution(
            raw_type=raw,
            canonical_type=None,
            status="malformed",
            reason=f"Relationship type {raw!r} is empty or contains invalid characters.",
        )

    if cleaned in RELATIONSHIP_TYPES:
        return RelationshipResolution(
            raw_type=raw,
            canonical_type=cleaned,
            status="canonical_domain",
            reason="Canonical active domain relationship type.",
        )

    if cleaned in PROVENANCE_RELATIONSHIP_TYPES:
        return RelationshipResolution(
            raw_type=raw,
            canonical_type=cleaned,
            status="canonical_provenance",
            reason="Canonical provenance relationship type.",
        )

    upper_norm = re.sub(r"[\s-]+", "_", cleaned).upper()
    if upper_norm in LEGACY_RELATIONSHIP_TYPES:
        meta = LEGACY_RELATIONSHIP_TYPES[upper_norm]
        return RelationshipResolution(
            raw_type=raw,
            canonical_type=meta["canonical"],
            status="legacy_alias",
            reason=(
                f"{cleaned!r} is a retired legacy write alias; canonical relationship is {meta['canonical']!r} "
                f"({meta['reason']})."
            ),
        )

    if upper_norm in RELATIONSHIP_TYPES or upper_norm in PROVENANCE_RELATIONSHIP_TYPES:
        return RelationshipResolution(
            raw_type=raw,
            canonical_type=upper_norm,
            status="non_canonical_variant",
            reason=f"Non-canonical case/delimiter variant {cleaned!r}; canonical spelling is {upper_norm!r}.",
        )

    return RelationshipResolution(
        raw_type=raw,
        canonical_type=None,
        status="unsupported",
        reason=f"Unsupported relationship type {cleaned!r}; active domain types: {RELATIONSHIP_TYPES}.",
    )

# Documented ontology coverage gaps (for transparency; do not expand Neo4j schema here)
KNOWN_ONTOLOGY_COVERAGE_GAPS: Final[tuple[str, ...]] = (
    "Organization / Agency (deferred operational activation; do not coerce into Policy/Infrastructure/Zone)",
    "NaturalFeature / HydrologicFeature (deferred operational activation; do not coerce into Infrastructure)",
    "WeatherEvent / HydrologicEpisode (deferred operational activation; do not conflate dated episodes with general Risk)",
    "Causal / Contributing relationships (e.g., CAUSES, CONTRIBUTES_TO, INCREASES_RISK_OF — deferred beyond R2.2)",
    "Estimated / Proposed Budget link distinct from approved FUNDS commitment (unified ALLOCATES -> FUNDS in R2.2)",
)


@dataclass(frozen=True, slots=True)
class DeferredEntityTypeSpec:
    """Formal specification for an entity category deferred pending R2.2 relationships and DB migration."""

    canonical_name: str
    operational_status: str
    description: str
    subtypes_or_roles: tuple[str, ...]
    aliases: tuple[str, ...]
    required_properties: tuple[str, ...]
    optional_properties: tuple[str, ...]
    identity_rules: str
    r2_2_relationship_dependencies: tuple[str, ...]
    migration_prerequisites: tuple[str, ...]


DEFERRED_ENTITY_TYPES: Final[dict[str, DeferredEntityTypeSpec]] = {
    "Organization": DeferredEntityTypeSpec(
        canonical_name="Organization",
        operational_status="pending_relationship_and_schema_activation",
        description=(
            "Formal institutional body, government agency, statutory authority, municipal corporation, "
            "or department that owns infrastructure, approves projects, allocates funds, issues policies, "
            "or coordinates disaster preparedness."
        ),
        subtypes_or_roles=("agency", "authority", "department", "municipal_corporation", "ministry", "board"),
        aliases=("organization", "agency", "authority", "institution", "department", "municipal_body"),
        required_properties=("id", "name", "organization_role"),
        optional_properties=("jurisdiction", "description", "source_chunk_id"),
        identity_rules=(
            "Normalized official organization name + jurisdiction_scope where applicable; must remain strictly "
            "distinct from spatial Zone names (e.g., Kochi Municipal Corporation != Kochi Zone) and from issued Policies."
        ),
        r2_2_relationship_dependencies=(
            "OWNS(Organization->Infrastructure)",
            "ISSUES(Organization->Policy)",
            "APPROVES(Organization->Project|Budget)",
            "ALLOCATES(Organization|Budget->Project|Mitigation)",
            "IMPLEMENTS(Organization->Mitigation|Project)",
            "COORDINATES(Organization->Zone|Mitigation)",
        ),
        migration_prerequisites=(
            "Add Neo4j uniqueness constraint organization_id_unique ON (n:Organization) REQUIRE n.id IS UNIQUE",
            "Reprocess historical records or migrate any agencies erroneously stored under Policy/Infrastructure",
            "Update ExtractionSchema, Repository BATCH_MERGE_ENTITY_QUERIES, and GraphReadService allowlists after R2.2",
        ),
    ),
    "NaturalFeature": DeferredEntityTypeSpec(
        canonical_name="NaturalFeature",
        operational_status="pending_relationship_and_schema_activation",
        description=(
            "Natural hydrological, topographic, or ecological feature such as a river, stream, lake, "
            "backwater, wetland, estuary, floodplain, watershed, or natural terrain feature."
        ),
        subtypes_or_roles=("river", "stream", "lake", "wetland", "backwater", "estuary", "natural_drainage", "watershed"),
        aliases=("naturalfeature", "natural_feature", "hydrologicfeature", "hydrologic_feature"),
        required_properties=("id", "name", "feature_type"),
        optional_properties=("jurisdiction", "description", "source_chunk_id"),
        identity_rules=(
            "Normalized name + basin/jurisdiction scope; distinct from engineered Infrastructure assets "
            "(e.g., Chilavannoor Lake must not silently merge into Chilavannoor Canal)."
        ),
        r2_2_relationship_dependencies=(
            "FLOWS_THROUGH(NaturalFeature->Zone)",
            "CONTRIBUTES_TO(NaturalFeature->Risk)",
            "AFFECTED_BY(NaturalFeature->Risk|WeatherEvent)",
            "CONNECTED_TO(Infrastructure->NaturalFeature)",
        ),
        migration_prerequisites=(
            "Add Neo4j uniqueness constraint naturalfeature_id_unique ON (n:NaturalFeature) REQUIRE n.id IS UNIQUE",
            "Add canonical disambiguation policy for modified/hybrid canals vs natural rivers/lakes",
            "Update ExtractionSchema, Repository BATCH_MERGE_ENTITY_QUERIES, and GraphReadService allowlists after R2.2",
        ),
    ),
    "WeatherEvent": DeferredEntityTypeSpec(
        canonical_name="WeatherEvent",
        operational_status="pending_relationship_and_schema_activation",
        description=(
            "Specific time-bounded observed meteorological or hydrological episode (e.g., dated cyclone, "
            "cloudburst, monsoon deluge, or historical flood event), distinct from standing Risk categories."
        ),
        subtypes_or_roles=("rainfall_episode", "cyclone", "cloudburst", "storm_surge_event", "historical_flood_event"),
        aliases=("weatherevent", "weather_event", "meteorological_event", "hydrologic_event"),
        required_properties=("id", "name", "event_type"),
        optional_properties=("event_date", "season_or_year", "severity", "jurisdiction", "source_chunk_id"),
        identity_rules=(
            "Normalized event name + temporal identifier (date/year) + geographic scope; general or projected "
            "future hazards stay Risk rather than WeatherEvent."
        ),
        r2_2_relationship_dependencies=(
            "OCCURRED_IN(WeatherEvent->Zone)",
            "TRIGGERED(WeatherEvent->Risk)",
            "IMPACTED(WeatherEvent->Infrastructure)",
        ),
        migration_prerequisites=(
            "Add Neo4j uniqueness constraint weatherevent_id_unique ON (n:WeatherEvent) REQUIRE n.id IS UNIQUE",
            "Define temporal property normalization before activating extraction persistence",
            "Update ExtractionSchema, Repository BATCH_MERGE_ENTITY_QUERIES, and GraphReadService allowlists after R2.2",
        ),
    ),
}

ENTITY_TYPE_DEFINITIONS: Final[dict[str, dict[str, Any]]] = {
    "Zone": {
        "description": "Named geographic or administrative spatial area, ward, district, city, coastal belt, or flood-prone corridor.",
        "required_properties": ("id", "name", "entity_type"),
        "optional_properties": ("description", "source_chunk_id"),
        "identity_rule": "Lowercase normalized name; scoped by jurisdiction when local (e.g., Ward 12).",
        "agent_limitation": "Presence of a Zone node does not establish flood exposure or vulnerability without grounded Claims and Evidence.",
    },
    "Risk": {
        "description": "General flood or inundation hazard type, failure mode, or projected/hypothetical flood risk category.",
        "required_properties": ("id", "name", "type", "entity_type"),
        "optional_properties": ("severity", "description", "source_chunk_id"),
        "identity_rule": "Lowercase normalized hazard category; excludes dated observed WeatherEvent occurrences.",
        "agent_limitation": "A Risk category is not proof of an observed historical event or quantified probability without sourced Claims.",
    },
    "Infrastructure": {
        "description": "Built civil, stormwater, drainage, pumping, transport, or critical structural asset.",
        "required_properties": ("id", "name", "type", "entity_type"),
        "optional_properties": ("description", "source_chunk_id"),
        "identity_rule": "Canonical built-asset name scoped by jurisdiction; excludes natural rivers/lakes/wetlands and organizations.",
        "agent_limitation": "Existence of an Infrastructure node does not imply operational readiness, damage, or ownership without supporting Evidence.",
    },
    "Mitigation": {
        "description": "Specific flood-reduction, preparedness, retrofitting, or drainage improvement measure.",
        "required_properties": ("id", "name", "type", "entity_type"),
        "optional_properties": ("description", "source_chunk_id"),
        "identity_rule": "Lowercase normalized measure name (with verified regional aliases when jurisdiction matches).",
        "agent_limitation": "A Mitigation node does not establish funding approval, implementation completion, or effectiveness.",
    },
    "Budget": {
        "description": "Explicit financial amount, fund, grant, or fiscal outlay associated with flood preparedness or works.",
        "required_properties": ("id", "name", "entity_type"),
        "optional_properties": ("amount", "currency", "fiscal_year", "description", "source_chunk_id"),
        "identity_rule": "Normalized budget label scoped by jurisdiction; distinct from estimated vs approved status carried in Claims.",
        "agent_limitation": "Presence of a Budget node does NOT imply sanctioned funding approval or disbursement unless supported by grounded Claims.",
    },
    "Policy": {
        "description": "Statutory act, rule, zoning regulation, building code, guideline, plan, or formal policy instrument (not the issuing agency).",
        "required_properties": ("id", "name", "title", "policy_type", "entity_type"),
        "optional_properties": ("description", "source_chunk_id"),
        "identity_rule": "Normalized instrument title/name; never merges issuing Organizations (KSDMA/NDMA/DDMA) as Policy aliases.",
        "agent_limitation": "A Policy node does not prove regulatory compliance or current enforceability without temporal/jurisdiction Evidence.",
    },
    "Project": {
        "description": "Named or proposed engineering, drainage rehabilitation, or capital works project.",
        "required_properties": ("id", "name", "entity_type"),
        "optional_properties": ("status", "description", "source_chunk_id"),
        "identity_rule": "Canonical project name scoped by jurisdiction.",
        "agent_limitation": "A Project node does not prove approval, funding commitment, or completion.",
    },
}

# Explicit unambiguous semantic aliases to canonical active domain types.
# Never aliases Organization, Agency, NaturalFeature, WeatherEvent, Location, Metric, or Provenance types.
ENTITY_TYPE_ALIASES: Final[dict[str, str]] = {
    "zone": "Zone",
    "risk": "Risk",
    "hazard": "Risk",
    "flood_risk": "Risk",
    "infrastructure": "Infrastructure",
    "asset": "Infrastructure",
    "mitigation": "Mitigation",
    "intervention": "Mitigation",
    "budget": "Budget",
    "funding": "Budget",
    "policy": "Policy",
    "regulation": "Policy",
    "project": "Project",
}

_ALLOWED_TYPE_CHARS_RE = re.compile(r"^[A-Za-z][A-Za-z_\s-]{0,63}$")


@dataclass(frozen=True, slots=True)
class EntityTypeResolution:
    """Result of resolving a candidate entity-type string against the R2.1 vocabulary contract."""

    raw_input: Any
    status: str  # canonical | alias_resolved | provenance_not_domain | deferred_not_active | unsupported | malformed
    canonical_type: str | None
    category_kind: str  # domain | provenance | deferred | unknown | malformed
    reason: str


def resolve_entity_type(raw_type: Any) -> EntityTypeResolution:
    """Resolve an entity-type input conservatively without silent coercion across semantic boundaries."""
    if not isinstance(raw_type, str):
        return EntityTypeResolution(
            raw_input=raw_type,
            status="malformed",
            canonical_type=None,
            category_kind="malformed",
            reason=f"Entity type must be a string, got {type(raw_type).__name__}.",
        )
    if not raw_type.strip() or raw_type != raw_type.strip() or not _ALLOWED_TYPE_CHARS_RE.match(raw_type):
        return EntityTypeResolution(
            raw_input=raw_type,
            status="malformed",
            canonical_type=None,
            category_kind="malformed",
            reason=f"Entity type {raw_type!r} is empty, has surrounding whitespace, or contains malformed characters.",
        )

    if raw_type in ENTITY_TYPES:
        return EntityTypeResolution(
            raw_input=raw_type,
            status="canonical",
            canonical_type=raw_type,
            category_kind="domain",
            reason="Exact match in active canonical domain vocabulary.",
        )

    norm_key = re.sub(r"[\s-]+", "_", raw_type.lower())
    provenance_map = {p.lower(): p for p in PROVENANCE_ENTITY_TYPES}
    if norm_key in provenance_map:
        prov_name = provenance_map[norm_key]
        return EntityTypeResolution(
            raw_input=raw_type,
            status="provenance_not_domain",
            canonical_type=None,
            category_kind="provenance",
            reason=f"{prov_name!r} is a provenance node type and must not be used as a domain entity type.",
        )

    for def_name, spec in DEFERRED_ENTITY_TYPES.items():
        if norm_key == def_name.lower() or norm_key in spec.aliases:
            return EntityTypeResolution(
                raw_input=raw_type,
                status="deferred_not_active",
                canonical_type=None,
                category_kind="deferred",
                reason=f"{raw_type!r} maps to deferred entity type {def_name!r} (pending R2.2 relationships and DB migration).",
            )

    if norm_key in ENTITY_TYPE_ALIASES:
        target = ENTITY_TYPE_ALIASES[norm_key]
        return EntityTypeResolution(
            raw_input=raw_type,
            status="alias_resolved",
            canonical_type=target,
            category_kind="domain",
            reason=f"Normalized domain alias {raw_type!r} -> {target!r}.",
        )

    return EntityTypeResolution(
        raw_input=raw_type,
        status="unsupported",
        canonical_type=None,
        category_kind="unknown",
        reason=f"{raw_type!r} is not recognized in active canonical domain vocabulary {ENTITY_TYPES}.",
    )


# ---------------------------------------------------------------------------
# Evidence Quotation Matching (Conservative, Traceable, Zero Fabrication)
# ---------------------------------------------------------------------------

class EvidenceMatchType(str, Enum):
    EXACT = "EXACT"
    NORMALIZED_EXACT = "NORMALIZED_EXACT"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True, slots=True)
class EvidenceMatchResult:
    """Traceable result of matching a model-emitted quote against raw source text."""

    raw_quote: str
    match_type: EvidenceMatchType
    matched: bool
    original_span: tuple[int, int] | None = None
    matched_source_excerpt: str | None = None
    reason: str = ""


def _normalize_with_span_map(text: str) -> tuple[str, list[int]]:
    """
    Conservatively normalize PDF whitespace & Unicode while mapping every
    normalized character index back to its original character offset in ``text``.

    Handles:
    - Unicode NFKC normalization (e.g. smart quotes, non-breaking spaces).
    - Hyphenated PDF line breaks (``word-\\nnext`` -> ``wordnext``).
    - Line breaks and repeated whitespace collapsed to a single ASCII space.
    """
    norm_chars: list[str] = []
    span_map: list[int] = []
    n = len(text)
    i = 0
    in_space = False

    while i < n:
        ch = text[i]

        # Handle hyphenated PDF line break: "-\n" or "-\r\n" followed by optional spaces + letter
        if ch == "-" and i + 1 < n and text[i + 1] in ("\n", "\r"):
            j = i + 1
            while j < n and text[j] in ("\r", "\n", " ", "\t"):
                j += 1
            if j < n and text[j].isalpha():
                i = j
                continue

        # Normalize curly/typographic quotes & dashes to ASCII equivalents
        nfkc = unicodedata.normalize("NFKC", ch)
        if nfkc in ("\u2018", "\u2019"):
            nfkc = "'"
        elif nfkc in ("\u201c", "\u201d"):
            nfkc = '"'
        elif nfkc in ("\u2013", "\u2014"):
            nfkc = "-"

        for sub_ch in nfkc:
            if sub_ch.isspace():
                if not in_space and norm_chars:
                    norm_chars.append(" ")
                    span_map.append(i)
                    in_space = True
            else:
                norm_chars.append(sub_ch)
                span_map.append(i)
                in_space = False
        i += 1

    # Strip trailing space if any
    if norm_chars and norm_chars[-1] == " ":
        norm_chars.pop()
        span_map.pop()

    return "".join(norm_chars), span_map


def match_evidence_quote(raw_quote: str, source_text: str) -> EvidenceMatchResult:
    """
    Verify whether ``raw_quote`` traces reliably to ``source_text``.

    Distinguishes:
    - ``EXACT``: literal substring in raw ``source_text``.
    - ``NORMALIZED_EXACT``: exact match after conservative PDF line-break/whitespace/
      Unicode normalization (with optional outer boundary punctuation trimmed),
      preserving the exact character span in the original ``source_text``.
    - ``UNSUPPORTED``: empty, paraphrased, or untraceable quotation.
    """
    if not isinstance(raw_quote, str) or not raw_quote.strip():
        return EvidenceMatchResult(
            raw_quote=raw_quote or "",
            match_type=EvidenceMatchType.UNSUPPORTED,
            matched=False,
            reason="Evidence quotation is empty.",
        )

    # 1. Exact literal substring check
    exact_idx = source_text.find(raw_quote)
    if exact_idx != -1:
        end_idx = exact_idx + len(raw_quote)
        return EvidenceMatchResult(
            raw_quote=raw_quote,
            match_type=EvidenceMatchType.EXACT,
            matched=True,
            original_span=(exact_idx, end_idx),
            matched_source_excerpt=source_text[exact_idx:end_idx],
            reason="Exact verbatim substring match.",
        )

    # 2. Conservative normalized match with exact span traceability
    norm_source, source_map = _normalize_with_span_map(source_text)
    norm_quote, _ = _normalize_with_span_map(raw_quote)

    candidates = [norm_quote]
    trimmed_quote = norm_quote.strip(".,;:\"'()[]")
    if trimmed_quote and trimmed_quote != norm_quote:
        candidates.append(trimmed_quote)

    for cand in candidates:
        # Guard against trivial 1-2 character accidental matches
        if sum(c.isalnum() for c in cand) < 3:
            continue
        pos = norm_source.find(cand)
        if pos != -1:
            raw_start = source_map[pos]
            raw_end = source_map[pos + len(cand) - 1] + 1
            return EvidenceMatchResult(
                raw_quote=raw_quote,
                match_type=EvidenceMatchType.NORMALIZED_EXACT,
                matched=True,
                original_span=(raw_start, raw_end),
                matched_source_excerpt=source_text[raw_start:raw_end],
                reason="Exact match after conservative PDF whitespace/Unicode normalization.",
            )

    return EvidenceMatchResult(
        raw_quote=raw_quote,
        match_type=EvidenceMatchType.UNSUPPORTED,
        matched=False,
        reason="Quotation does not match source text (exact or whitespace-normalized).",
    )


# ---------------------------------------------------------------------------
# Deterministic Symbolic Ontology Compatibility Checks
# ---------------------------------------------------------------------------

_ORGANIZATION_PATTERN = re.compile(
    r"\b("
    r"department|ministry|agency|authority|municipality|municipal\s+corporation|corporation|"
    r"council|board|administration|bureau|committee|commission|organization|institute|"
    r"collectorate|directorate|ksdma|ndma|ddma|imd|cwc|"
    r"noaa|fema|national\s+weather\s+service|weather\s+service|government"
    r")\b",
    re.IGNORECASE,
)

# Policy, plan, project, mitigation, or budget instrument heads that legitimately belong to
# Policy/Mitigation/Project/Budget even when named alongside an institutional modifier
# (e.g. "Municipal Floodplain Zoning Policy", "KSDMA Flood Action Plan").
_DOMAIN_INSTRUMENT_HEAD_PATTERN = re.compile(
    r"\b("
    r"policy|policies|plan|plans|act|code|codes|rule|rules|regulation|regulations|"
    r"ordinance|bylaw|bylaws|guideline|guidelines|standard|standards|framework|"
    r"manual|directive|notification|scheme|program|programme|project|projects|"
    r"retrofit|retrofits|measure|measures|strategy|grant|grants|fund|funds|budget|allocation"
    r")\b",
    re.IGNORECASE,
)

_NATURAL_FEATURE_PATTERN = re.compile(
    r"\b("
    r"river|rivers|stream|streams|creek|creeks|arroyo|canyon|canyons|"
    r"lake|lakes|wetland|wetlands|backwater|backwaters|estuary|estuaries|lagoon|lagoon?s|"
    r"pond|ponds|marsh|marshes|mangrove|mangroves|watershed|watersheds|floodplain|floodplains|"
    r"soil|soils|ground|mountain|mountains|hill|hills|valley|valleys|coastline|shoreline|"
    r"natural\s+watercourse|natural\s+drainage"
    r")\b",
    re.IGNORECASE,
)

_WATERBODY_NATURAL_STRICT_PATTERN = re.compile(
    r"\b("
    r"river|rivers|stream|streams|creek|creeks|arroyo|canyon|canyons|"
    r"lake|lakes|wetland|wetlands|backwater|backwaters|estuary|estuaries|lagoon|lagoons|"
    r"pond|ponds|marsh|marshes|mangrove|mangroves"
    r")\b",
    re.IGNORECASE,
)

_WATERCOURSE_CANAL_PATTERN = re.compile(
    r"\b(canal|canals|channel|channels|thodu)\b",
    re.IGNORECASE,
)

_ENGINEERED_WATERCOURSE_CUES = re.compile(
    r"\b("
    r"stormwater\s+canal|drainage\s+canal|navigation\s+canal|irrigation\s+canal|"
    r"lined\s+canal|concrete\s+canal|concrete[\s-]+lined|lined\s+with|man[\s-]made|engineered|constructed|excavated|"
    r"retaining\s+wall|bund|sluice|culvert|outfall|embankment\w*|desilt\w*|pumping|rehabilitat\w*|widening"
    r")\b",
    re.IGNORECASE,
)

_NATURAL_WATERCOURSE_CUES = re.compile(
    r"\b("
    r"natural\s+watercourse|natural\s+stream|natural\s+channel|naturally\s+formed|"
    r"natural\s+river|unlined\s+natural\s+stream|natural\s+creek"
    r")\b",
    re.IGNORECASE,
)

_NEGATION_PREFIX_RE = re.compile(
    r"\b(not|no|never|neither|nor|without|isn't|aren't|wasn't|weren't|non[-\s]|unlined)\b",
    re.IGNORECASE,
)

_PROPOSED_OR_HYPOTHETICAL_CUE_RE = re.compile(
    r"\b("
    r"proposed|proposes|proposing|planned|plans?\s+to|planning\s+to|"
    r"to\s+be\s+(?:constructed|excavated|lined|widened|built|engineered|converted|rehabilitated)|"
    r"will\s+be\s+(?:constructed|excavated|lined|widened|built|engineered)|"
    r"would\s+be|could\s+be|may\s+be|might\s+be|should\s+be|"
    r"if\s+|under\s+consideration|feasibility|conceptual|hypothetical|envisioned|scheduled\s+to|intended\s+to"
    r")\b",
    re.IGNORECASE,
)

_NAMED_WATERCOURSE_MENTION_RE = re.compile(
    r"(?i:\b(?:canal|channel|thodu))\s+(?:[A-Z][A-Za-z0-9-]*|[A-Za-z0-9]*\d[A-Za-z0-9-]*)\b"
    r"|\b(?!(?:[Tt]he|[Aa]n?|[Tt]his|[Tt]hat|[Tt]hese|[Tt]hose|[Oo]ther|[Aa]nother|[Ee]ach|[Ee]very|"
    r"[Ss]ome|[Aa]ny|[Nn]o|[Nn]ot|[Nn]atural|[Cc]onstructed|[Ee]ngineered|[Ll]ined|[Uu]nlined|"
    r"[Ee]xcavated|[Ss]tormwater|[Dd]rainage|[Nn]avigation|[Ii]rrigation|[Cc]oncrete|[Mm]odified|[Hh]ybrid)\b)"
    r"[A-Za-z0-9][A-Za-z0-9-]*\s+(?i:canal|channel|thodu|river|stream|creek|lake|wetland|backwater|estuary)\b"
)

_ANAPHORIC_WATERCOURSE_START_RE = re.compile(
    r"^\s*(?:it|this\s+(?:canal|channel|watercourse)|the\s+(?:canal|channel|watercourse))\b",
    re.IGNORECASE,
)

_NON_EVENT_FOLLOWER_WORDS: Final[frozenset[str]] = frozenset(
    {
        "risk", "risks", "hazard", "hazards", "warning", "warnings", "alert", "alerts",
        "surge", "surges", "damage", "damages", "impact", "impacts", "zone", "zones",
        "season", "seasons", "belt", "prone", "exposure", "vulnerability",
        "mitigation", "preparedness", "management", "plan", "planning",
        "shelter", "shelters", "evacuation", "forecast", "forecasts",
        "projection", "projections", "scenario", "scenarios", "model", "models",
        "modeling", "modelling", "event", "events", "activity", "frequency",
        "intensity", "track", "tracks", "wind", "winds", "rainfall",
        "flood", "floods", "flooding", "inundation", "storm", "storms",
        "system", "systems", "watch", "advisory", "threat", "threats",
        "protection", "resilience", "insurance", "policy", "code",
        "area", "areas", "region", "regions", "assessment", "map", "mapping",
        "category", "index", "related", "induced", "driven", "history", "data",
    }
)

_GENERIC_MODIFIER_TITLE_TOKENS: Final[frozenset[str]] = frozenset(
    {
        "flood", "floods", "flooding", "flash", "monsoon", "coastal", "urban",
        "heavy", "extreme", "severe", "annual", "seasonal", "projected", "expected",
        "future", "hypothetical", "scenario", "risk", "hazard", "rain", "rainfall",
        "cyclone", "typhoon", "hurricane", "depression", "storm", "surge", "tidal",
        "sewer", "backflow", "dam", "levee", "river", "drainage", "stormwater",
        "waterlogging", "inundation", "weather", "historical", "observed",
    }
)

_NAMED_MET_EVENT_CANDIDATE_RE = re.compile(
    r"\b(?:cyclone|typhoon|hurricane|depression)\s+([A-Za-z][A-Za-z0-9-]{1,30})\b"
)

_HISTORICAL_PLACE_YEAR_MAX = 2026

_WEATHER_PHENOMENON_PATTERN = re.compile(
    r"\b("
    r"rain|rainfall|heavy\s+rainfall|downpour|cloudburst|precipitation|"
    r"storm|thunderstorm|thunderstorms|thundercloud|thunderclouds|monsoon|"
    r"cyclone|typhoon|hurricane|heatwave|snowmelt|runoff|rainwater|"
    r"ice\s+jam|ice\s+jams|water|high\s+water"
    r")\b",
    re.IGNORECASE,
)

_HAZARD_TYPE_PATTERN = re.compile(
    r"\b(flood|floods|flooding|flash\s+flood\w*|surge|failure|failures|risk|hazard|inundat\w*)\b",
    re.IGNORECASE,
)

_DATED_OR_MONTH_EVENT_PATTERN = re.compile(
    r"("
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(?:19|20)\d{2}\b"
    r"|\b\d{1,2}\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(?:19|20)\d{2}\b"
    r")",
    re.IGNORECASE,
)

_EPISODE_KEYWORD_PATTERN = re.compile(
    r"\b(event|episode|occurrence|incident|spell|deluge|cloudburst|downpour)\b",
    re.IGNORECASE,
)

_YEAR_LITERAL_PATTERN = re.compile(r"\b((?:19|20)\d{2})\b")

_HYPOTHETICAL_OR_PROJECTED_PATTERN = re.compile(
    r"\b(projected|hypothetical|scenario|modelled|modeled|expected|future|potential|return\s+period|\d+-year)\b",
    re.IGNORECASE,
)

_EXPLICIT_RISK_CATEGORY_PATTERN = re.compile(
    r"\b(risk|hazard|vulnerability|exposure|assessment|zonation|mapping)\b",
    re.IGNORECASE,
)

_NATURAL_OR_WEATHER_PATTERN = re.compile(
    r"\b("
    r"rain|rainfall|heavy\s+rainfall|downpour|cloudburst|precipitation|storm|thunderstorm|thunderstorms|monsoon|"
    r"cyclone|typhoon|hurricane|heatwave|runoff|rainwater|snowmelt|ice\s+jam|ice\s+jams|"
    r"flash\s+flood|flash\s+floods|flash\s+flooding|flood|floods|flooding|"
    r"river|rivers|stream|streams|creek|creeks|arroyo|canyon|canyons|"
    r"lake|lakes|wetland|wetlands|backwater|backwaters|estuary|estuaries|lagoon|lagoons|pond|ponds|marsh|marshes|"
    r"soil|soils|ground|mountain|mountains|hill|hills|valley|valleys|water|high\s+water"
    r")\b",
    re.IGNORECASE,
)

# Note: standalone 'canal'/'channel' are handled via assess_watercourse_classification()
# so natural or ambiguous watercourses are not unconditionally exempted.
_INFRASTRUCTURE_EXEMPT_PATTERN = re.compile(
    r"\b("
    r"drain|drains|drainage|sewer|sewers|culvert|culverts|levee|levees|dam|dams|"
    r"embankment|embankments|bridge|bridges|road|roads|highway|highways|"
    r"building|buildings|driveway|driveways|parking|garage|garages|underpass|underpasses|"
    r"basement|basements|pump|pumps|station|reservoir|pipe|pipes|"
    r"retaining\s+wall|floodwall|barrier|substation|hospital|school|power\s+plant|seawall|sea-wall|sluice|outfall"
    r")\b",
    re.IGNORECASE,
)

_LOCATION_AS_INFRA_PATTERN = re.compile(
    r"^(the\s+)?("
    r"united\s+states|usa|india|arizona|ward\s+\d+|cities|towns|cities\s+and\s+towns|"
    r"city|town|district|zone\s+\w+|low[\s-]lying\s+areas?|densely\s+populated\s+areas?|"
    r"bordering\s+land|low\s+spots?|urban\s+areas?|home|work|school"
    r")$",
    re.IGNORECASE,
)

_CURRENCY_AMOUNT_PATTERN = re.compile(
    r"^(inr|rs\.?|usd|\$|eur|€|gbp|£)\s*\d|\b\d+(?:[.,]\d+)?\s*(lakh|lakhs|crore|crores|million|billion|thousand)\b",
    re.IGNORECASE,
)

_SPECULATIVE_FUNDING_PATTERN = re.compile(
    r"\b(estimated|proposed|tentative|projected|expected|preliminary|potential|requested)\b",
    re.IGNORECASE,
)

_COMMITTED_FUNDING_PATTERN = re.compile(
    r"\b(approved|allocated|sanctioned|disbursed|funded|granted|released|spent|appropriated|committed)\b",
    re.IGNORECASE,
)

_POLICY_ASSERTION_CUE_PATTERN = re.compile(
    r"\b(regulat\w*|requir\w*|mandat\w*|appli\w*|govern\w*|prohibit\w*|must|shall|policy|code|rule|standard|ordinance|zoning)\b",
    re.IGNORECASE,
)

_STOPWORDS: Final[frozenset[str]] = frozenset(
    {
        "a", "an", "the", "of", "in", "on", "at", "to", "for", "and", "or", "by",
        "with", "from", "as", "is", "are", "was", "were", "be", "been", "being",
        "has", "have", "had", "that", "this", "these", "those", "its", "their",
        "proposed", "estimated", "recurring", "blocked", "sanctioned", "urban",
    }
)


def _content_stems(text: str) -> set[str]:
    """Extract normalized meaningful tokens/stems for conservative quote-endpoint alignment."""
    tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
    stems: set[str] = set()
    for tok in tokens:
        if tok in _STOPWORDS:
            continue
        if len(tok) <= 2 and not tok.isdigit():
            continue
        stems.add(tok)
        # Conservative morphological stems (e.g. flooding->flood, drains->drain, buildings->building)
        for suffix in ("ing", "ed", "es", "s"):
            if len(tok) > len(suffix) + 3 and tok.endswith(suffix):
                stems.add(tok[: -len(suffix)])
    return stems


def check_relationship_evidence_alignment(
    *,
    source_name: str,
    relationship_type: str,
    target_name: str,
    evidence_quote: str,
) -> list[str]:
    """
    Conservative semantic-support checks verifying whether the cited quotation
    actually mentions both endpoints and appropriate cues for policy/funding edges.

    Note: Passing these checks does NOT prove logical semantic entailment; failing
    them flags clearly unsupported or uncertain relationship assertions for review.
    """
    violations: list[str] = []
    quote_norm = re.sub(r"\s+", " ", (evidence_quote or "").lower()).strip()
    if not quote_norm:
        return violations

    quote_stems = _content_stems(quote_norm)
    src_stems = _content_stems(source_name)
    tgt_stems = _content_stems(target_name)

    if src_stems and not (src_stems & quote_stems):
        violations.append(
            f"EVIDENCE_MISSING_ENDPOINT_MENTION: Evidence quote does not mention source entity {source_name!r}."
        )
    if tgt_stems and not (tgt_stems & quote_stems):
        violations.append(
            f"EVIDENCE_MISSING_ENDPOINT_MENTION: Evidence quote does not mention target entity {target_name!r} "
            f"(cannot verify {relationship_type} support from cited quotation alone)."
        )

    if relationship_type in ("REGULATES", "APPLIES_TO", "REQUIRES"):
        if not _POLICY_ASSERTION_CUE_PATTERN.search(quote_norm):
            violations.append(
                f"UNCERTAIN_POLICY_ASSERTION: Evidence quote lacks an explicit regulatory/requirement cue "
                f"for {relationship_type}; routing to review."
            )

    return violations


# ---------------------------------------------------------------------------
# Preliminary Source Relevance Assessment (Not a Definitive Semantic Judge)
# ---------------------------------------------------------------------------

_RELEVANCE_SIGNAL_PATTERNS: Final[dict[str, re.Pattern[str]]] = {
    "flood_risk": re.compile(
        r"\b(flash\s+flood\w*|monsoon\s+flood\w*|flood\s+risk|flooding|floods|dam\s+failure\w*|levee\w*\s+fail\w*|tidal\s+surge|inundat\w*)\b",
        re.IGNORECASE,
    ),
    "built_infrastructure": _INFRASTRUCTURE_EXEMPT_PATTERN,
    "spatial_zone": re.compile(
        r"\b(ward\s+\d+|zone\s+\w+|district|cities|towns|densely\s+populated\s+areas?|coastal\s+\w+|floodplain|urban\s+areas?)\b",
        re.IGNORECASE,
    ),
    "policy_mitigation_project": re.compile(
        r"\b(policy|zoning|building\s+code|ordinance|regulation|rehabilitation\s+project|project|mitigation|retrofit\w*|detention\s+basin|early\s+warning|desilting|backflow\s+preventer\w*)\b",
        re.IGNORECASE,
    ),
    "budget_or_numeric_fact": re.compile(
        r"(\b(inr|rs\.?|usd|\$|budget|grant|allocation|lakh|crore|million|billion)\b|\b\d{1,3}(?:,\d{3})+\b|\b\d+\s*percent\b|\b19\d\d\b|\b20\d\d\b)",
        re.IGNORECASE,
    ),
}


@dataclass(frozen=True, slots=True)
class SourceRelevanceAssessment:
    """
    Preliminary heuristic indicators of whether source text contains extractable
    Project Oracle domain concepts or factual claim signals.

    Explicitly treated as a preliminary triage indicator rather than definitive
    semantic proof.
    """

    matched_signal_categories: tuple[str, ...]
    signal_hit_counts: dict[str, int]
    is_likely_domain_relevant: bool
    has_factual_claim_signals: bool
    is_preliminary_indicator: bool = True
    note: str = (
        "Preliminary relevance heuristic only; does not establish semantic truth "
        "or substitute for human/neuro-symbolic verification."
    )


def assess_source_relevance(source_text: str) -> SourceRelevanceAssessment:
    """Detect preliminary domain-relevance and factual-claim signals without using reference labels."""
    text = source_text or ""
    hit_counts: dict[str, int] = {}
    matched_cats: list[str] = []
    for cat, pat in _RELEVANCE_SIGNAL_PATTERNS.items():
        hits = len(pat.findall(text))
        if hits > 0:
            hit_counts[cat] = hits
            matched_cats.append(cat)

    # Require substantive multi-category or clear built-asset/policy/project/budget signals
    # so pure weather/terrain passages remain classified as non-relevant (legitimate abstention).
    core_domain_cats = {
        "flood_risk",
        "built_infrastructure",
        "spatial_zone",
        "policy_mitigation_project",
        "budget_or_numeric_fact",
    }
    matched_core = set(matched_cats) & core_domain_cats
    is_relevant = (
        len(matched_core) >= 2
        or bool(matched_core & {"built_infrastructure", "policy_mitigation_project"})
    )
    has_claim_signals = (
        "budget_or_numeric_fact" in hit_counts
        or "policy_mitigation_project" in hit_counts
        or (len(matched_core) >= 2 and len(text) >= 120)
    )
    return SourceRelevanceAssessment(
        matched_signal_categories=tuple(matched_cats),
        signal_hit_counts=hit_counts,
        is_likely_domain_relevant=is_relevant,
        has_factual_claim_signals=has_claim_signals,
    )


@dataclass(frozen=True, slots=True)
class WatercourseClassification:
    """Source-evidence-aware classification for rivers, lakes, canals, and ambiguous watercourses."""

    name: str
    classification: str  # engineered_infrastructure | natural_watercourse | ambiguous_watercourse | non_watercourse
    compatible_with_infrastructure: bool
    requires_review: bool
    reason: str


_SPATIAL_PROXIMITY_PREP_BEFORE_CUE_RE = re.compile(
    r"\b(?:beside|near|next\s+to|adjacent\s+to|alongside|opposite|behind|beyond|"
    r"close\s+to|past|across\s+from|toward|towards|under|underneath|beneath)\s+"
    r"(?:(?:the|an?|this|that|other|another|nearby|existing|local)\s+)*$",
    re.IGNORECASE,
)

_ADJACENT_STRUCTURAL_OBJECT_CUE_RE = re.compile(
    r"^(?:retaining\s+wall|bund|sluice|culvert|outfall|embankment\w*|pumping)$",
    re.IGNORECASE,
)

_COORDINATED_CLAUSE_SPLIT_RE = re.compile(
    r"\s*(?:;|,\s*(?:while|whereas|but|although|however|and)\b|\b(?:while|whereas|but|although|however)\b|,)\s*"
    r"|\s+\band\s+(?=[^,.;]*\b(?:is|are|was|were|has|have|had|runs|flows|requires|will|would|may|can|could|should|crosses|connects|drains)\b)",
    re.IGNORECASE,
)


def _isolate_target_span_around_other_watercourses(
    clause: str,
    target_re: re.Pattern[str],
    target_norm: str,
) -> str:
    """
    When a single clause mentions both ``target_name`` and another named watercourse
    (e.g., 'Canal A runs beside Canal B which was excavated and lined'), retain only
    the syntactic span governed by ``target_name`` so sibling-asset modifiers do not bleed.
    """
    t_match = target_re.search(clause)
    if t_match is None:
        return clause

    other_matches = [
        m
        for m in _NAMED_WATERCOURSE_MENTION_RE.finditer(clause)
        if re.sub(r"\s+", " ", m.group(0).strip().lower()) != target_norm
    ]
    if not other_matches:
        return clause

    start_cut = 0
    end_cut = len(clause)
    for m in other_matches:
        if m.start() >= t_match.end():
            end_cut = min(end_cut, m.start())
        elif m.end() <= t_match.start():
            # Keep text from after sibling relative/verb clause, starting at target mention
            start_cut = max(start_cut, t_match.start())
    return clause[start_cut:end_cut].strip()


def _extract_target_watercourse_clauses(target_name: str, source_text: str | None) -> list[str]:
    """
    Extract only clauses/sentences associated with ``target_name`` (plus bounded
    single-previous-subject anaphora) so cues from sibling assets do not leak.
    """
    if not source_text or not source_text.strip() or not target_name.strip():
        return []
    target_norm = re.sub(r"\s+", " ", target_name.strip().lower())
    target_re = re.compile(rf"\b{re.escape(target_norm)}\b", re.IGNORECASE)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", source_text) if s.strip()]
    selected: list[str] = []
    prev_sole_target = False

    for sent in sentences:
        mentions_target = bool(target_re.search(sent))
        other_named = [
            m.group(0).strip().lower()
            for m in _NAMED_WATERCOURSE_MENTION_RE.finditer(sent)
            if re.sub(r"\s+", " ", m.group(0).strip().lower()) != target_norm
        ]
        if mentions_target:
            # Split into clauses across contrast/coordination boundaries and isolate around sibling watercourses
            clauses = [
                c.strip()
                for c in _COORDINATED_CLAUSE_SPLIT_RE.split(sent)
                if c and c.strip()
            ]
            if len(clauses) > 1:
                for cl in clauses:
                    if target_re.search(cl):
                        isolated = _isolate_target_span_around_other_watercourses(cl, target_re, target_norm)
                        if isolated:
                            selected.append(isolated)
            else:
                isolated = _isolate_target_span_around_other_watercourses(sent, target_re, target_norm)
                if isolated:
                    selected.append(isolated)
            prev_sole_target = not bool(other_named)
        elif prev_sole_target and not other_named and _ANAPHORIC_WATERCOURSE_START_RE.search(sent):
            selected.append(sent)
            # Keep allowing contiguous anaphora only if no new watercourse intervened
        else:
            prev_sole_target = False

    return selected


def _has_affirmative_observed_cue(clauses: Sequence[str], cue_pattern: re.Pattern[str]) -> tuple[bool, bool]:
    """
    Inspect extracted clauses for affirmative existing cues vs negated/proposed/conditional cues.

    Ignores adjacent structural objects introduced solely by spatial proximity prepositions
    (e.g., ``Canal A runs beside a culvert``).

    Returns ``(has_affirmative_observed, has_negated_or_proposed_cue)``.
    """
    has_affirmative = False
    has_negated_or_proposed = False
    for clause in clauses:
        is_proposed = bool(_PROPOSED_OR_HYPOTHETICAL_CUE_RE.search(clause))
        for m in cue_pattern.finditer(clause):
            local_prefix = clause[: m.start()].split(",")[-1]
            if _ADJACENT_STRUCTURAL_OBJECT_CUE_RE.fullmatch(m.group(0).strip()) and _SPATIAL_PROXIMITY_PREP_BEFORE_CUE_RE.search(local_prefix):
                continue
            window = local_prefix[-60:]
            if _NEGATION_PREFIX_RE.search(window) or is_proposed:
                has_negated_or_proposed = True
            else:
                has_affirmative = True
    return has_affirmative, has_negated_or_proposed


def assess_watercourse_classification(
    name: str,
    *,
    source_text: str | None = None,
) -> WatercourseClassification:
    """
    Distinguish natural waterbodies from engineered drainage canals using
    entity-specific clause association and affirmative-vs-negated/proposed checks.
    """
    cleaned = (name or "").strip()
    if not cleaned:
        return WatercourseClassification(
            name=cleaned,
            classification="non_watercourse",
            compatible_with_infrastructure=False,
            requires_review=False,
            reason="Empty name.",
        )

    # Explicit built structures adjacent to waterbodies (e.g., "riverside drainage culverts") stay Infrastructure
    if _INFRASTRUCTURE_EXEMPT_PATTERN.search(cleaned):
        return WatercourseClassification(
            name=cleaned,
            classification="engineered_infrastructure",
            compatible_with_infrastructure=True,
            requires_review=False,
            reason="Name denotes an explicit engineered structural asset.",
        )

    # Strictly natural hydrological features (lakes, rivers, wetlands, streams, lagoons, backwaters)
    if _WATERBODY_NATURAL_STRICT_PATTERN.search(cleaned):
        return WatercourseClassification(
            name=cleaned,
            classification="natural_watercourse",
            compatible_with_infrastructure=False,
            requires_review=False,
            reason=f"{cleaned!r} denotes a natural waterbody/feature outside built Infrastructure.",
        )

    if _WATERCOURSE_CANAL_PATTERN.search(cleaned):
        # Evaluate target-specific clauses from source_text plus intrinsic name modifiers separately
        # so negated/proposed cues on the canal in source_text always take precedence over blind substring scans.
        target_clauses = _extract_target_watercourse_clauses(cleaned, source_text)
        name_eng = bool(_ENGINEERED_WATERCOURSE_CUES.search(cleaned))
        name_nat = bool(_NATURAL_WATERCOURSE_CUES.search(cleaned))

        ctx_eng_aff, ctx_eng_neg_or_prop = _has_affirmative_observed_cue(
            target_clauses, _ENGINEERED_WATERCOURSE_CUES
        )
        ctx_nat_aff, ctx_nat_neg_or_prop = _has_affirmative_observed_cue(
            target_clauses, _NATURAL_WATERCOURSE_CUES
        )

        # Affirmative engineering evidence exists only when affirmed for THIS canal (or in its name without conflicting/negated context)
        has_eng = (ctx_eng_aff or name_eng) and not (ctx_eng_neg_or_prop and not ctx_eng_aff)
        has_nat = (ctx_nat_aff or name_nat) and not (ctx_nat_neg_or_prop and not ctx_nat_aff)

        if has_nat and not has_eng:
            return WatercourseClassification(
                name=cleaned,
                classification="natural_watercourse",
                compatible_with_infrastructure=False,
                requires_review=False,
                reason=f"Target-specific context characterizes {cleaned!r} as a natural watercourse rather than engineered Infrastructure.",
            )
        if has_eng and not has_nat and not ctx_eng_neg_or_prop:
            return WatercourseClassification(
                name=cleaned,
                classification="engineered_infrastructure",
                compatible_with_infrastructure=True,
                requires_review=False,
                reason=f"Target-specific context provides affirmative engineered drainage/canal evidence for {cleaned!r}.",
            )
        if ctx_eng_neg_or_prop and not ctx_eng_aff:
            return WatercourseClassification(
                name=cleaned,
                classification="ambiguous_watercourse",
                compatible_with_infrastructure=True,
                requires_review=True,
                reason=(
                    f"Engineering cues associated with {cleaned!r} are negated, proposed, or conditional; "
                    "cannot confirm existing engineered Infrastructure without review."
                ),
            )
        return WatercourseClassification(
            name=cleaned,
            classification="ambiguous_watercourse",
            compatible_with_infrastructure=True,
            requires_review=True,
            reason=(
                f"Watercourse {cleaned!r} cannot be definitively separated into engineered asset vs "
                "natural watercourse from target-associated evidence; preserve uncertainty and flag for review."
            ),
        )

    return WatercourseClassification(
        name=cleaned,
        classification="non_watercourse",
        compatible_with_infrastructure=True,
        requires_review=False,
        reason="Not a watercourse term.",
    )


@dataclass(frozen=True, slots=True)
class HazardEventClassification:
    """Distinguish general/hypothetical flood Risks from specific time-bounded WeatherEvents."""

    name: str
    classification: str  # general_or_hypothetical_hazard | observed_weather_event | uncertain_hazard_or_event | non_event_or_meteorological
    compatible_with_risk: bool
    reason: str
    requires_review: bool = False


def _has_named_meteorological_event(text: str) -> str | None:
    """Return a proper storm/cyclone name only when not a generic hazard/risk noun."""
    for m in _NAMED_MET_EVENT_CANDIDATE_RE.finditer(text):
        follower = m.group(1)
        if follower.lower() in _NON_EVENT_FOLLOWER_WORDS:
            continue
        # Require proper-name capitalization or storm designation code (e.g., Ockhi, Katrina, BOB-03)
        if follower[0].isupper() or bool(re.match(r"^[A-Z]{2,}-\d+$", follower)):
            return follower
    return None


def _has_historical_place_year_event(text: str) -> bool:
    """
    Detect pattern-based historical event phrases like '2018 Kerala floods' or
    '2018 Kochi flood' without mistaking '2018 flood risk' or '2050 flood risk'.
    """
    years = [int(y) for y in _YEAR_LITERAL_PATTERN.findall(text)]
    if not years or not any(1900 <= y <= _HISTORICAL_PLACE_YEAR_MAX for y in years):
        return False
    tokens = re.findall(r"[A-Za-z]+", text)
    has_proper_place_or_entity = any(
        tok[0].isupper() and tok.lower() not in _GENERIC_MODIFIER_TITLE_TOKENS
        for tok in tokens
        if len(tok) >= 3
    )
    has_occurrence_noun = bool(_HAZARD_TYPE_PATTERN.search(text) or _WEATHER_PHENOMENON_PATTERN.search(text))
    return has_proper_place_or_entity and has_occurrence_noun


def classify_hazard_vs_event(
    name: str,
    *,
    source_text: str | None = None,
) -> HazardEventClassification:
    """
    Separate standing/hypothetical flood Risk types (e.g. 'Cyclone risk', 'Projected cyclone risk',
    'Projected 2050 flood risk', 'Monsoon flooding') from specific observed meteorological/historical
    event candidates (e.g. 'Cyclone Ockhi 2017', 'August 2018 rainfall event', '2018 Kerala floods').
    """
    cleaned = (name or "").strip()
    if not cleaned:
        return HazardEventClassification(
            name=cleaned,
            classification="non_event_or_meteorological",
            compatible_with_risk=False,
            reason="Empty name.",
        )

    named_storm = _has_named_meteorological_event(cleaned)
    has_dated_month = bool(_DATED_OR_MONTH_EVENT_PATTERN.search(cleaned))
    has_episode_word = bool(_EPISODE_KEYWORD_PATTERN.search(cleaned))
    years = [int(y) for y in _YEAR_LITERAL_PATTERN.findall(cleaned)]
    has_year = bool(years)
    has_weather_term = bool(_WEATHER_PHENOMENON_PATTERN.search(cleaned))
    has_hazard_word = bool(_HAZARD_TYPE_PATTERN.search(cleaned))
    has_projected_framing = bool(_HYPOTHETICAL_OR_PROJECTED_PATTERN.search(cleaned))
    has_risk_category_framing = bool(_EXPLICIT_RISK_CATEGORY_PATTERN.search(cleaned))

    # 1. Explicit projected/hypothetical or hazard-category framing without specific named/dated event
    if (has_projected_framing or has_risk_category_framing) and not named_storm and not has_dated_month:
        return HazardEventClassification(
            name=cleaned,
            classification="general_or_hypothetical_hazard",
            compatible_with_risk=True,
            requires_review=False,
            reason="General, risk-category, or projected hazard framing compatible with Risk.",
        )

    # 2. Specific named storm (e.g., 'Cyclone Ockhi 2017') or dated month+year ('August 2018 rainfall event')
    if named_storm or (has_dated_month and not has_projected_framing):
        return HazardEventClassification(
            name=cleaned,
            classification="observed_weather_event",
            compatible_with_risk=False,
            requires_review=False,
            reason=f"{cleaned!r} matches a named or calendar-dated WeatherEvent candidate rather than a standing Risk category.",
        )

    # 3. Explicit episode noun ('event', 'episode', 'deluge', 'cloudburst') with flood/weather/year context
    if (has_episode_word and (has_weather_term or has_year or has_hazard_word)) and not has_projected_framing:
        return HazardEventClassification(
            name=cleaned,
            classification="observed_weather_event",
            compatible_with_risk=False,
            requires_review=False,
            reason=f"{cleaned!r} matches an episodic WeatherEvent candidate rather than a general Risk hazard type.",
        )

    # 4. Supported historical place/event + year pattern (e.g., '2018 Kerala floods')
    if _has_historical_place_year_event(cleaned):
        return HazardEventClassification(
            name=cleaned,
            classification="observed_weather_event",
            compatible_with_risk=False,
            requires_review=False,
            reason=f"{cleaned!r} matches a year-and-place historical flood/weather event pattern rather than a general Risk type.",
        )

    # 5. Year-qualified bare weather/flood term without explicit projected/risk or historical-place disambiguation
    if has_year and (has_weather_term or has_hazard_word):
        src_low = (source_text or "").lower()
        if _HYPOTHETICAL_OR_PROJECTED_PATTERN.search(src_low) or _EXPLICIT_RISK_CATEGORY_PATTERN.search(src_low):
            return HazardEventClassification(
                name=cleaned,
                classification="general_or_hypothetical_hazard",
                compatible_with_risk=True,
                requires_review=False,
                reason="Source context supplies projected/risk framing for year-qualified hazard.",
            )
        if re.search(r"\b(occurred|struck|hit|experienced|recorded)\b", src_low) and all(y <= _HISTORICAL_PLACE_YEAR_MAX for y in years):
            return HazardEventClassification(
                name=cleaned,
                classification="observed_weather_event",
                compatible_with_risk=False,
                requires_review=False,
                reason=f"Source context characterizes {cleaned!r} as an observed historical episode.",
            )
        return HazardEventClassification(
            name=cleaned,
            classification="uncertain_hazard_or_event",
            compatible_with_risk=True,
            requires_review=True,
            reason=(
                f"Year-qualified term {cleaned!r} lacks explicit projected-risk or observed-event context; "
                "preserve uncertainty and flag for review."
            ),
        )

    if has_weather_term and not has_hazard_word:
        return HazardEventClassification(
            name=cleaned,
            classification="non_event_or_meteorological",
            compatible_with_risk=True,
            requires_review=False,
            reason="Meteorological factor without flood-risk framing; verify context carefully.",
        )

    return HazardEventClassification(
        name=cleaned,
        classification="general_or_hypothetical_hazard",
        compatible_with_risk=True,
        requires_review=False,
        reason="General or projected hazard/risk category compatible with Risk.",
    )


def check_entity_ontology_compatibility(
    name: str,
    entity_type: str,
    *,
    source_text: str | None = None,
) -> list[str]:
    """
    Run deterministic symbolic checks on a single extracted entity's label.

    Returns a list of violation codes/messages (empty list means ontology-compatible).
    """
    violations: list[str] = []
    cleaned = (name or "").strip()
    if not cleaned:
        return ["EMPTY_ENTITY_NAME: Entity name is empty."]

    type_res = resolve_entity_type(entity_type)
    if type_res.status == "malformed":
        return [f"MALFORMED_ENTITY_TYPE: {type_res.reason}"]
    if type_res.status == "provenance_not_domain":
        return [f"PROVENANCE_TYPE_NOT_DOMAIN: {type_res.reason}"]
    if type_res.status == "deferred_not_active":
        return [f"DEFERRED_ENTITY_TYPE_NOT_ACTIVE: {type_res.reason}"]
    if type_res.status != "canonical":
        # Non-canonical case/alias variants (e.g., 'zone', 'Agency') must not slip past strict schema validation
        return [f"UNSUPPORTED_ENTITY_TYPE: {entity_type!r} is not in canonical {ENTITY_TYPES}. ({type_res.reason})"]

    has_built_head = bool(_INFRASTRUCTURE_EXEMPT_PATTERN.search(cleaned))
    has_instrument_head = bool(_DOMAIN_INSTRUMENT_HEAD_PATTERN.search(cleaned))

    # 1. Organization / agency forced into ANY active domain category (without an instrument/asset head)
    if _ORGANIZATION_PATTERN.search(cleaned):
        allow_as_built = entity_type == "Infrastructure" and has_built_head
        allow_as_instrument = entity_type in ("Policy", "Mitigation", "Project", "Budget") and has_instrument_head
        if not allow_as_built and not allow_as_instrument:
            violations.append(
                f"OUT_OF_ONTOLOGY_ORGANIZATION: {cleaned!r} denotes an organization/agency "
                f"(deferred outside active 7-type ontology) and must not be classified as {entity_type!r}."
            )

    # 2. Natural features, hydrological bodies, weather phenomena, or dated weather events
    wc = assess_watercourse_classification(cleaned, source_text=source_text)
    if entity_type == "Infrastructure":
        if _LOCATION_AS_INFRA_PATTERN.match(cleaned):
            violations.append(
                f"MISCLASSIFIED_LOCATION_AS_INFRASTRUCTURE: {cleaned!r} is a geographic "
                "location/zone, not physical Infrastructure."
            )
        elif wc.classification == "natural_watercourse":
            violations.append(
                f"OUT_OF_ONTOLOGY_NATURAL_FEATURE: {wc.reason}"
            )
        elif (
            (_NATURAL_FEATURE_PATTERN.search(cleaned) or _WEATHER_PHENOMENON_PATTERN.search(cleaned) or _HAZARD_TYPE_PATTERN.search(cleaned))
            and not has_built_head
            and not _WATERCOURSE_CANAL_PATTERN.search(cleaned)
        ):
            violations.append(
                f"OUT_OF_ONTOLOGY_NATURAL_OR_HAZARD_AS_INFRASTRUCTURE: {cleaned!r} is a "
                "weather/hydrologic/natural/hazard concept, not built Infrastructure."
            )
    elif entity_type in ("Mitigation", "Project", "Budget", "Policy"):
        if wc.classification == "natural_watercourse" and not has_instrument_head:
            violations.append(
                f"OUT_OF_ONTOLOGY_NATURAL_FEATURE: {cleaned!r} denotes a natural hydrological feature, not {entity_type!r}."
            )
        elif _WEATHER_PHENOMENON_PATTERN.search(cleaned) and not has_built_head and not has_instrument_head and not _HAZARD_TYPE_PATTERN.search(cleaned):
            violations.append(
                f"OUT_OF_ONTOLOGY_WEATHER_EVENT: {cleaned!r} denotes a meteorological phenomenon rather than {entity_type!r}."
            )
    elif entity_type == "Zone":
        if wc.classification == "natural_watercourse" and not re.search(r"\b(basin|zone|belt|area|ward|district|region|corridor)\b", cleaned, re.IGNORECASE):
            violations.append(
                f"OUT_OF_ONTOLOGY_NATURAL_FEATURE: {cleaned!r} denotes a natural waterbody/feature rather than an administrative spatial Zone."
            )
        elif _WEATHER_PHENOMENON_PATTERN.search(cleaned) and not re.search(r"\b(zone|belt|area|region|district)\b", cleaned, re.IGNORECASE):
            violations.append(
                f"OUT_OF_ONTOLOGY_WEATHER_EVENT: {cleaned!r} denotes a meteorological phenomenon rather than a Zone."
            )
    elif entity_type == "Risk":
        ev_cls = classify_hazard_vs_event(cleaned, source_text=source_text)
        if not ev_cls.compatible_with_risk:
            violations.append(
                f"OUT_OF_ONTOLOGY_WEATHER_EVENT: {ev_cls.reason}"
            )

    # 3. Currency/financial amount misclassified outside Budget
    if _CURRENCY_AMOUNT_PATTERN.search(cleaned) and entity_type != "Budget":
        violations.append(
            f"MISCLASSIFIED_BUDGET: Financial amount {cleaned!r} must be classified as 'Budget', "
            f"not {entity_type!r}."
        )

    return violations


def check_relationship_ontology_compatibility(
    *,
    source_name: str,
    source_type: str | None,
    relationship_type: str,
    target_name: str,
    target_type: str | None,
    evidence_quote: str,
) -> list[str]:
    """
    Validate relationship type, endpoints, directionality, self-loops, and funding
    commitment semantics against the authoritative Project Oracle ontology.
    """
    violations: list[str] = []
    cleaned_source = (source_name or "").strip()
    cleaned_target = (target_name or "").strip()
    cleaned_rel = (relationship_type or "").strip()

    if not cleaned_source:
        violations.append("EMPTY_SOURCE_ENDPOINT: Source entity name is empty.")
    if not cleaned_target:
        violations.append("EMPTY_TARGET_ENDPOINT: Target entity name is empty.")

    rel_res = resolve_relationship_type(cleaned_rel)
    if rel_res.status == "legacy_alias":
        violations.append(
            f"LEGACY_RELATIONSHIP_TYPE: {cleaned_rel!r} is retired for new writes; "
            f"use canonical {rel_res.canonical_type!r}."
        )
        return violations
    if rel_res.status == "canonical_provenance":
        violations.append(
            f"PROVENANCE_RELATIONSHIP_NOT_DOMAIN: {cleaned_rel!r} is a provenance link, "
            f"not a domain relationship in {RELATIONSHIP_TYPES}."
        )
        return violations
    if rel_res.status != "canonical_domain":
        violations.append(
            f"UNSUPPORTED_RELATIONSHIP_TYPE: {cleaned_rel!r} not in {RELATIONSHIP_TYPES}. ({rel_res.reason})"
        )
        return violations

    if source_type is None:
        violations.append(f"MISSING_SOURCE_ENDPOINT: Source entity {cleaned_source!r} not found.")
    if target_type is None:
        violations.append(f"MISSING_TARGET_ENDPOINT: Target entity {cleaned_target!r} not found.")
    if source_type is None or target_type is None or not cleaned_source or not cleaned_target:
        return violations

    norm_src = re.sub(r"\s+", " ", cleaned_source.lower())
    norm_tgt = re.sub(r"\s+", " ", cleaned_target.lower())
    if norm_src == norm_tgt:
        violations.append(
            f"UNSUPPORTED_SELF_RELATION: Self-relationship ({cleaned_source!r} -[{cleaned_rel}]-> {cleaned_target!r}) is not permitted."
        )

    allowed_pairs = RELATIONSHIP_COMPATIBILITY_MATRIX[cleaned_rel]
    if (source_type, target_type) not in allowed_pairs:
        allowed_str = ", ".join(f"({s}->{t})" for s, t in sorted(allowed_pairs))
        # Detect reversed direction explicitly when swapping fixes compatibility
        if (target_type, source_type) in allowed_pairs:
            violations.append(
                f"REVERSED_RELATIONSHIP_DIRECTION: ({source_type} -[{cleaned_rel}]-> {target_type}) "
                f"is reversed; allowed direction(s): {allowed_str}."
            )
        else:
            violations.append(
                f"INCOMPATIBLE_RELATIONSHIP_TYPES: ({source_type} -[{cleaned_rel}]-> {target_type}) "
                f"is incompatible with ontology; allowed: {allowed_str}."
            )

    # Funding commitment guard: estimated/proposed budgets do not establish approved FUNDS edges
    if cleaned_rel == "FUNDS":
        quote_text = evidence_quote or ""
        if _SPECULATIVE_FUNDING_PATTERN.search(quote_text) and not _COMMITTED_FUNDING_PATTERN.search(quote_text):
            violations.append(
                "UNCONFIRMED_FUNDING_COMMITMENT: Evidence describes a proposed/estimated budget "
                "without approved/allocated funding; do not emit an approved FUNDS relationship."
            )

    return violations


# ---------------------------------------------------------------------------
# Knowledge Quality Gate Data Structures
# ---------------------------------------------------------------------------

class QualityGateStatus(str, Enum):
    """Explicit chunk-level outcome before any Neo4j persistence is permitted."""

    ACCEPTED = "ACCEPTED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    REJECTED = "REJECTED"


class CompletenessStatus(str, Enum):
    """Completeness-aware classification distinguishing legitimate abstention from false abstention."""

    VALID_NON_EMPTY = "VALID_NON_EMPTY"
    LEGITIMATE_ABSTENTION = "LEGITIMATE_ABSTENTION"
    SUSPICIOUS_EMPTY = "SUSPICIOUS_EMPTY"
    INCOMPLETE_EXTRACTION = "INCOMPLETE_EXTRACTION"
    FAILED_EXTRACTION = "FAILED_EXTRACTION"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"


@dataclass(frozen=True, slots=True)
class ProvenanceReport:
    """Explicit provenance audit verifying traceability of accepted records to source."""

    document_id: str
    chunk_id: str
    source_path: str
    page_number: int
    entity_count_with_chunk_id: int
    relationship_count_with_quote_and_chunk_id: int
    relationship_evidence_spans: tuple[tuple[str, tuple[int, int] | None, str], ...] = field(
        default_factory=tuple
    )
    claim_count_with_evidence_node: int = 0
    evidence_node_count: int = 0
    provenance_complete: bool = True
    architecture_note: str = (
        "Relationship quotations persist directly on ExtractedRelationship.description + "
        "source_chunk_id in Neo4j; Evidence nodes are created from Claims via "
        "(Claim)-[:SUPPORTED_BY]->(Evidence)-[:DERIVED_FROM]->(Chunk)."
    )


@dataclass(frozen=True, slots=True)
class QuarantinedRecord:
    """A rejected entity, relationship, or claim preserved for diagnostic audit."""

    record_kind: str  # "entity" | "relationship" | "claim"
    summary: str
    reasons: tuple[str, ...]
    raw_record: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class QualityGateDecision:
    """
    Complete deterministic quality-gate outcome for a single chunk.

    Clearly separates structural/ontology/evidence checks from completeness,
    semantic review, and uncalibrated model confidence scores.
    """

    status: QualityGateStatus
    policy: str
    schema_valid: bool
    ontology_compatible: bool
    evidence_matched: bool
    completeness_status: CompletenessStatus = CompletenessStatus.VALID_NON_EMPTY
    semantically_reviewed: bool = False
    semantically_entailed: bool = False
    confidence_calibration_status: str = "UNCALIBRATED_MODEL_REPORTED"
    accepted_entity_count: int = 0
    accepted_relationship_count: int = 0
    accepted_claim_count: int = 0
    quarantined_records: tuple[QuarantinedRecord, ...] = field(default_factory=tuple)
    chunk_violations: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)
    relevance_assessment: dict[str, object] = field(default_factory=dict)
    safe_for_persistence: bool = False
