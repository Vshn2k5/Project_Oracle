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
from typing import Final
import unicodedata

# ---------------------------------------------------------------------------
# Authoritative Entity & Relationship Ontology Definitions
# ---------------------------------------------------------------------------

ENTITY_TYPES: Final[tuple[str, ...]] = (
    "Zone",
    "Risk",
    "Infrastructure",
    "Mitigation",
    "Budget",
    "Policy",
    "Project",
)

RELATIONSHIP_TYPES: Final[tuple[str, ...]] = (
    "HAS_RISK",
    "AFFECTS",
    "REQUIRES",
    "FUNDS",
    "LOCATED_IN",
    "ADDRESSES",
    "REGULATES",
    "APPLIES_TO",
)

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

# Documented ontology coverage gaps (for transparency; do not expand Neo4j schema here)
KNOWN_ONTOLOGY_COVERAGE_GAPS: Final[tuple[str, ...]] = (
    "Organization / Agency (e.g., municipal engineering department, FEMA, NOAA)",
    "NaturalFeature / HydrologicFeature (e.g., rivers, small streams, canyons, soil, ground)",
    "WeatherEvent / HydrologicProcess / HazardFactor (e.g., rain, heavy rainfall, runoff, snowmelt)",
    "Causal / Contributing relationships (e.g., CAUSES, CONTRIBUTES_TO, INCREASES_RISK_OF)",
    "Estimated / Proposed Budget link distinct from approved FUNDS / ALLOCATES commitment",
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
    r"department|ministry|agency|authority|municipality|municipal\s+corporation|"
    r"council|board|administration|bureau|committee|commission|organization|institute|"
    r"noaa|fema|national\s+weather\s+service|weather\s+service|government"
    r")\b",
    re.IGNORECASE,
)

_NATURAL_OR_WEATHER_PATTERN = re.compile(
    r"\b("
    r"rain|rainfall|heavy\s+rainfall|storm|thunderstorm|thunderstorms|monsoon|"
    r"runoff|rainwater|snowmelt|ice\s+jam|ice\s+jams|"
    r"flash\s+flood|flash\s+floods|flash\s+flooding|flood|floods|flooding|"
    r"river|rivers|stream|streams|creek|creeks|arroyo|canyon|canyons|"
    r"soil|soils|ground|mountain|mountains|hill|hills|valley|valleys|water|high\s+water"
    r")\b",
    re.IGNORECASE,
)

_INFRASTRUCTURE_EXEMPT_PATTERN = re.compile(
    r"\b("
    r"drain|drains|drainage|sewer|sewers|culvert|culverts|levee|levees|dam|dams|"
    r"embankment|embankments|bridge|bridges|road|roads|highway|highways|"
    r"building|buildings|driveway|driveways|parking|garage|garages|underpass|underpasses|"
    r"basement|basements|pump|pumps|station|canal|channel|reservoir|pipe|pipes|"
    r"retaining\s+wall|floodwall|barrier|substation|hospital|school|power\s+plant"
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


def check_entity_ontology_compatibility(name: str, entity_type: str) -> list[str]:
    """
    Run deterministic symbolic checks on a single extracted entity's label.

    Returns a list of violation codes/messages (empty list means ontology-compatible).
    """
    violations: list[str] = []
    cleaned = (name or "").strip()
    if not cleaned:
        return ["EMPTY_ENTITY_NAME: Entity name is empty."]

    if entity_type not in ENTITY_TYPES:
        return [f"UNSUPPORTED_ENTITY_TYPE: {entity_type!r} is not in {ENTITY_TYPES}."]

    # 1. Organization / agency forced into physical/spatial/risk categories
    if _ORGANIZATION_PATTERN.search(cleaned) and not _INFRASTRUCTURE_EXEMPT_PATTERN.search(cleaned):
        if entity_type in ("Infrastructure", "Zone", "Risk", "Budget"):
            violations.append(
                f"OUT_OF_ONTOLOGY_ORGANIZATION: {cleaned!r} denotes an organization/agency "
                f"(outside current 7-type ontology) and must not be classified as {entity_type!r}."
            )

    # 2. Natural features, weather, or flood hazards forced into Infrastructure
    if entity_type == "Infrastructure":
        if _LOCATION_AS_INFRA_PATTERN.match(cleaned):
            violations.append(
                f"MISCLASSIFIED_LOCATION_AS_INFRASTRUCTURE: {cleaned!r} is a geographic "
                "location/zone, not physical Infrastructure."
            )
        elif _NATURAL_OR_WEATHER_PATTERN.search(cleaned) and not _INFRASTRUCTURE_EXEMPT_PATTERN.search(cleaned):
            violations.append(
                f"OUT_OF_ONTOLOGY_NATURAL_OR_HAZARD_AS_INFRASTRUCTURE: {cleaned!r} is a "
                "weather/hydrologic/natural/hazard concept, not built Infrastructure."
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

    if relationship_type not in RELATIONSHIP_TYPES:
        violations.append(
            f"UNSUPPORTED_RELATIONSHIP_TYPE: {relationship_type!r} not in {RELATIONSHIP_TYPES}."
        )
        return violations

    if source_type is None:
        violations.append(f"MISSING_SOURCE_ENDPOINT: Source entity {source_name!r} not found.")
    if target_type is None:
        violations.append(f"MISSING_TARGET_ENDPOINT: Target entity {target_name!r} not found.")
    if source_type is None or target_type is None:
        return violations

    norm_src = re.sub(r"\s+", " ", source_name.strip().lower())
    norm_tgt = re.sub(r"\s+", " ", target_name.strip().lower())
    if norm_src == norm_tgt:
        violations.append(
            f"UNSUPPORTED_SELF_RELATION: Self-relationship ({source_name!r} -[{relationship_type}]-> {target_name!r}) is not permitted."
        )

    allowed_pairs = RELATIONSHIP_COMPATIBILITY_MATRIX[relationship_type]
    if (source_type, target_type) not in allowed_pairs:
        allowed_str = ", ".join(f"({s}->{t})" for s, t in sorted(allowed_pairs))
        # Detect reversed direction explicitly when swapping fixes compatibility
        if (target_type, source_type) in allowed_pairs:
            violations.append(
                f"REVERSED_RELATIONSHIP_DIRECTION: ({source_type} -[{relationship_type}]-> {target_type}) "
                f"is reversed; allowed direction(s): {allowed_str}."
            )
        else:
            violations.append(
                f"INCOMPATIBLE_RELATIONSHIP_TYPES: ({source_type} -[{relationship_type}]-> {target_type}) "
                f"is incompatible with ontology; allowed: {allowed_str}."
            )

    # Funding commitment guard: estimated/proposed budgets do not establish approved FUNDS edges
    if relationship_type == "FUNDS":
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
