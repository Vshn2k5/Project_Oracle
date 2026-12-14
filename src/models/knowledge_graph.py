"""
Knowledge-graph domain models for Project Oracle.

These models represent information *extracted* from source documents —
entities, relationships, claims, and evidence — before they are written
to Neo4j.  They serve as the contract between the extraction layer and
the knowledge-graph layer.
"""

from dataclasses import dataclass
import re
from typing import Final

# Authoritative R2.1 zero-dependency vocabulary definitions.
# Operational Neo4j schema/constraints support ONLY these 7 domain labels and
# 4 provenance labels. Candidate extensions (Organization, NaturalFeature,
# WeatherEvent) remain deferred in src/extraction/ontology.py until R2.2
# relationship contracts and authorized Neo4j schema migrations complete.
CANONICAL_DOMAIN_ENTITY_TYPES: Final[tuple[str, ...]] = (
    "Zone",
    "Risk",
    "Infrastructure",
    "Mitigation",
    "Budget",
    "Policy",
    "Project",
)

CANONICAL_PROVENANCE_NODE_TYPES: Final[tuple[str, ...]] = (
    "Document",
    "Chunk",
    "Claim",
    "Evidence",
)

CANONICAL_NODE_LABELS: Final[tuple[str, ...]] = (
    CANONICAL_DOMAIN_ENTITY_TYPES + CANONICAL_PROVENANCE_NODE_TYPES
)

# Authoritative R2.2 canonical relationship contract.
CANONICAL_DOMAIN_RELATIONSHIP_TYPES: Final[tuple[str, ...]] = (
    "HAS_RISK",
    "AFFECTS",
    "REQUIRES",
    "FUNDS",
    "LOCATED_IN",
    "ADDRESSES",
    "REGULATES",
    "APPLIES_TO",
)

CANONICAL_PROVENANCE_RELATIONSHIP_TYPES: Final[tuple[str, ...]] = (
    "CONTAINS",
    "MENTIONS",
    "ABOUT",
    "SUPPORTED_BY",
    "DERIVED_FROM",
)

CANONICAL_RELATIONSHIP_TYPES: Final[tuple[str, ...]] = (
    CANONICAL_DOMAIN_RELATIONSHIP_TYPES + CANONICAL_PROVENANCE_RELATIONSHIP_TYPES
)

SUPPORTED_BY_POLARITY_VALUES: Final[tuple[str, ...]] = (
    "supports",
    "contradicts",
    "uncertain",
    "missing",
)

_ALLOWED_LABEL_CHARS_RE = re.compile(r"^[A-Za-z][A-Za-z_\s-]{0,63}$")


@dataclass(frozen=True, slots=True)
class Entity:
    """
    An entity extracted from document text.

    Attributes:
        entity_id: Stable identifier for this entity.
        label: Canonical Neo4j domain node label (one of ``CANONICAL_DOMAIN_ENTITY_TYPES``).
        name: Human-readable name of the entity.
        entity_type: Subtype within the label (e.g. ``urban_flood`` for Risk).
        description: Free-text description extracted from the source.
        source_chunk_id: ID of the chunk the entity was extracted from.
    """

    entity_id: str
    label: str
    name: str
    entity_type: str
    description: str
    source_chunk_id: str

    def __post_init__(self) -> None:
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError(
                f"MALFORMED_ENTITY_LABEL: Entity label must be a non-empty string, got {self.label!r}."
            )
        if self.label != self.label.strip() or not _ALLOWED_LABEL_CHARS_RE.match(self.label):
            raise ValueError(
                f"MALFORMED_ENTITY_LABEL: Entity label {self.label!r} contains surrounding whitespace or malformed characters; "
                f"expected canonical domain label in {CANONICAL_DOMAIN_ENTITY_TYPES}."
            )
        if self.label in CANONICAL_PROVENANCE_NODE_TYPES:
            raise ValueError(
                f"PROVENANCE_TYPE_NOT_DOMAIN: Provenance node type {self.label!r} cannot be instantiated as a domain Entity."
            )
        if self.label not in CANONICAL_DOMAIN_ENTITY_TYPES:
            raise ValueError(
                f"UNSUPPORTED_ENTITY_LABEL: Entity label {self.label!r} is not in active canonical domain vocabulary {CANONICAL_DOMAIN_ENTITY_TYPES}."
            )


@dataclass(frozen=True, slots=True)
class ExtractedRelationship:
    """
    A relationship extracted between two entities.

    Attributes:
        source_entity_id: ID of the source entity.
        target_entity_id: ID of the target entity.
        relationship_type: Canonical domain relationship type (e.g. ``HAS_RISK``, ``FUNDS``).
        description: Optional description of the relationship.
        source_chunk_id: ID of the chunk the relationship was extracted from.
    """

    source_entity_id: str
    target_entity_id: str
    relationship_type: str
    description: str
    source_chunk_id: str

    def __post_init__(self) -> None:
        src = (self.source_entity_id or "").strip()
        tgt = (self.target_entity_id or "").strip()
        rel = (self.relationship_type or "").strip()
        chk = (self.source_chunk_id or "").strip()
        if not src:
            raise ValueError("ExtractedRelationship.source_entity_id must be a non-empty string.")
        if not tgt:
            raise ValueError("ExtractedRelationship.target_entity_id must be a non-empty string.")
        if src == tgt:
            raise ValueError("ExtractedRelationship cannot form a self-loop on the same entity_id.")
        if rel not in CANONICAL_DOMAIN_RELATIONSHIP_TYPES:
            raise ValueError(
                f"ExtractedRelationship.relationship_type {self.relationship_type!r} must be in "
                f"{CANONICAL_DOMAIN_RELATIONSHIP_TYPES}."
            )
        if not chk:
            raise ValueError("ExtractedRelationship.source_chunk_id must be a non-empty string.")
        object.__setattr__(self, "source_entity_id", src)
        object.__setattr__(self, "target_entity_id", tgt)
        object.__setattr__(self, "relationship_type", rel)
        object.__setattr__(self, "source_chunk_id", chk)


@dataclass(frozen=True, slots=True)
class Claim:
    """
    A factual assertion extracted from a source document.

    Claims are the atomic units that the verification engine checks
    against the knowledge graph.

    Attributes:
        claim_id: Stable identifier for this claim.
        statement: The natural-language claim text.
        subject_entity_id: ID of the entity the claim is about.
        source_chunk_id: ID of the chunk the claim originates from.
        confidence: Extraction confidence score (0.0–1.0).
    """

    claim_id: str
    statement: str
    subject_entity_id: str
    source_chunk_id: str
    confidence: float


@dataclass(frozen=True, slots=True)
class Evidence:
    """
    Supporting or contradicting evidence for a claim.

    Attributes:
        evidence_id: Stable identifier for this evidence record.
        claim_id: ID of the claim this evidence supports or contradicts.
        chunk_id: ID of the source chunk the evidence derives from.
        text: The relevant text excerpt.
        supports: ``True`` if the evidence supports the claim.
    """

    evidence_id: str
    claim_id: str
    chunk_id: str
    text: str
    supports: bool | None = None

    def __post_init__(self) -> None:
        if self.supports is not None and not isinstance(self.supports, bool):
            raise ValueError(f"Evidence.supports must be bool or None, got {self.supports!r}.")
