"""
Conservative Cross-Document Entity Resolution and Safe Claim Canonicalization
for Project Oracle (Parts B5 and B6).

Ensures:
1. Verified aliases (e.g., 'Perandoor-Thevara Canal' / 'TP Canal' within Kochi/Ernakulam)
   resolve conservatively to a single canonical entity ID when jurisdiction agrees.
2. Same-name entities from distinct jurisdictions or ambiguous generic concepts are
   never merged silently (kept separate or flagged `review_required`).
3. Claims with identical meaning and qualifiers share a stable canonical identity while
   preserving independent supporting Evidence; contradictions, negation, currency/units,
   fiscal years, estimate vs approved, allocation vs expenditure, and applicability
   conditions remain strictly separate Claim nodes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import re
from typing import Any, Mapping

from src.extraction.ontology import ENTITY_TYPES, resolve_entity_type

_GENERIC_CONCEPT_NAMES: frozenset[str] = frozenset(
    {
        "canal",
        "canals",
        "drain",
        "drains",
        "storm drain",
        "storm drains",
        "drainage",
        "road",
        "roads",
        "bridge",
        "bridges",
        "dam",
        "dams",
        "pump",
        "pumps",
        "pumping station",
        "hospital",
        "hospitals",
        "school",
        "schools",
        "flood",
        "floods",
        "flooding",
        "zone",
        "zones",
        "ward",
        "wards",
        "municipality",
        "municipal corporation",
        "collectorate",
        "authority",
        "fund",
        "budget",
    }
)

# Verified canonical alias rules: ((label, alias_surface), (canonical_name, required_jurisdiction_scope))
# R2.1: Removed cross-category conflations that mapped organizations (KSDMA, NDMA, Ernakulam DDMA)
# under 'Policy' and mapped natural 'Chilavannoor Lake' into built 'Chilavannoor Canal'.
_VERIFIED_CANONICAL_ALIASES: dict[tuple[str, str], tuple[str, str]] = {
    ("Infrastructure", "thevara perandoor canal"): ("perandoor canal", "ernakulam"),
    ("Infrastructure", "thevara-perandoor canal"): ("perandoor canal", "ernakulam"),
    ("Infrastructure", "perandoor canal"): ("perandoor canal", "ernakulam"),
    ("Infrastructure", "tp canal"): ("perandoor canal", "ernakulam"),
    ("Infrastructure", "edappally thodu"): ("edappally canal", "ernakulam"),
    ("Infrastructure", "edappally canal"): ("edappally canal", "ernakulam"),
    ("Infrastructure", "mullassery thodu"): ("mullassery canal", "ernakulam"),
    ("Infrastructure", "mullassery canal"): ("mullassery canal", "ernakulam"),
    ("Infrastructure", "chilavannoor canal"): ("chilavannoor canal", "ernakulam"),
    ("Policy", "dm act 2005"): ("disaster management act 2005", "india"),
    ("Policy", "disaster management act, 2005"): ("disaster management act 2005", "india"),
    ("Policy", "disaster management act 2005"): ("disaster management act 2005", "india"),
    ("Project", "iurwts"): ("integrated urban regeneration and water transport system", "kochi"),
    ("Project", "integrated urban regeneration and water transport system"): (
        "integrated urban regeneration and water transport system",
        "kochi",
    ),
    ("Mitigation", "operation breakthrough"): ("operation breakthrough", "kochi"),
}

# Coarse jurisdiction hierarchy for safe alias scope checking.
# Institutional bodies (e.g. 'Kochi Municipal Corporation') are NOT equated to geographic zones.
_JURISDICTION_SYNONYMS: dict[str, tuple[str, ...]] = {
    "kochi": ("kochi", "cochin", "ernakulam", "kerala"),
    "ernakulam": ("ernakulam", "kochi", "cochin", "aluva", "kerala"),
    "kerala": ("kerala", "ernakulam", "kochi", "cochin", "trivandrum", "thiruvananthapuram"),
    "india": ("india", "national", "kerala", "ernakulam", "kochi"),
}

_INSTITUTIONAL_JURISDICTION_RE = re.compile(
    r"\b(municipal\s+corporation|corporation|municipality|authority|department|ministry|ddma|ksdma|ndma|board|commission)\b",
    re.IGNORECASE,
)

_LOCAL_SCOPED_LABELS: frozenset[str] = frozenset({"Zone", "Infrastructure", "Project", "Budget"})

_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|cannot|can't|won't|neither|nor|without|exempt|prohibited|lacks|absent|unlikely)\b",
    re.IGNORECASE,
)
_UNIT_AMOUNT_RE = re.compile(
    r"(?:inr|rs\.?|usd|\$|\u20b9)?\s*\b\d+(?:\.\d+)?\s*(?:crore|cr\.?|lakh|million|billion|km|m2|sq\.?\s*km|cumec|m3/s|mm|cm|m|ft|feet|%|percent|hours?|days?|years?)\b",
    re.IGNORECASE,
)
_YEAR_OR_FY_RE = re.compile(r"\b(?:FY\s*\d{4}(?:-\d{2,4})?|(?:19|20)\d{2}(?:-\d{2,4})?)\b", re.IGNORECASE)
_CONDITION_RE = re.compile(
    r"\b(?:if|unless|provided\s+that|subject\s+to|except|when|where|only\s+for|in\s+case\s+of)\b[^.;,]*",
    re.IGNORECASE,
)


def normalize_entity_name(name: str) -> str:
    cleaned = re.sub(r"\s+", " ", name.lower().strip())
    return cleaned


def _normalize_jurisdiction(jurisdiction: str | None) -> str | None:
    if not jurisdiction:
        return None
    val = re.sub(r"\s+", " ", jurisdiction.lower().strip())
    if not val or val in ("unknown", "unspecified", "none"):
        return None
    if _INSTITUTIONAL_JURISDICTION_RE.search(val):
        return val
    for canon, variants in _JURISDICTION_SYNONYMS.items():
        if any(v in val for v in variants):
            if canon == "india" and ("kerala" in val or "ernakulam" in val or "kochi" in val):
                continue
            if canon == "kerala" and ("ernakulam" in val or "kochi" in val):
                continue
            if canon == "ernakulam" and "kochi" in val:
                return "kochi"
            return canon
    return val


def _jurisdiction_compatible(doc_jurisdiction: str | None, required_scope: str) -> bool:
    norm = _normalize_jurisdiction(doc_jurisdiction)
    if norm is None:
        return False
    if norm == required_scope:
        return True
    allowed_parents = _JURISDICTION_SYNONYMS.get(norm, ())
    if required_scope in allowed_parents:
        return True
    # Ernakulam alias fits Kochi docs and vice versa for verified basin infrastructure
    if norm in ("kochi", "ernakulam") and required_scope in ("kochi", "ernakulam"):
        return True
    return False


@dataclass(frozen=True, slots=True)
class CanonicalEntityDecision:
    entity_id: str
    label: str
    canonical_name: str
    resolution_status: str
    jurisdiction_scope: str | None
    alias_matched: str | None = None
    ambiguity_reasons: tuple[str, ...] = ()


class CanonicalEntityResolver:
    """
    Deterministic, conservative canonicalizer for cross-document entities.

    Backward compatible: when no jurisdiction, admin ID, or verified alias rule
    triggers, produces the exact Stage 7.1 ID ``ENT-{sha256(f'{label}:{norm}')[:12]}``.
    """

    def __init__(
        self,
        *,
        extra_aliases: Mapping[tuple[str, str], tuple[str, str]] | None = None,
    ) -> None:
        self._aliases = dict(_VERIFIED_CANONICAL_ALIASES)
        if extra_aliases:
            for (lbl, alias), target in extra_aliases.items():
                self._aliases[(lbl, normalize_entity_name(alias))] = (
                    normalize_entity_name(target[0]),
                    normalize_entity_name(target[1]),
                )

    def resolve(
        self,
        *,
        label: str,
        raw_name: str,
        jurisdiction: str | None = None,
        admin_identifier: str | None = None,
        conflicting_jurisdiction: str | None = None,
    ) -> CanonicalEntityDecision:
        label_check = resolve_entity_type(label)
        if label_check.status != "canonical":
            raise ValueError(
                f"INVALID_CANONICAL_ENTITY_LABEL ({label_check.status}): {label_check.reason}"
            )
        norm = normalize_entity_name(raw_name)
        norm_jur = _normalize_jurisdiction(jurisdiction)
        clean_admin = re.sub(r"\s+", " ", (admin_identifier or "").strip().lower()) or None

        # Explicit admin/infrastructure code takes highest conservative priority when jurisdiction agrees
        if clean_admin:
            jur_part = f"@{norm_jur}" if norm_jur else ""
            ent_hash = hashlib.sha256(f"{label}:ADMIN:{clean_admin}{jur_part}".encode("utf-8")).hexdigest()[:12]
            return CanonicalEntityDecision(
                entity_id=f"ENT-{ent_hash}",
                label=label,
                canonical_name=norm,
                resolution_status="canonical_verified_admin_id",
                jurisdiction_scope=norm_jur,
                alias_matched=clean_admin,
            )

        # Generic concepts stay generic (never merged into named physical assets)
        if norm in _GENERIC_CONCEPT_NAMES:
            # Keep Stage 7.1 compatible ID when no specific jurisdiction separation is requested
            if norm_jur is None:
                ent_hash = hashlib.sha256(f"{label}:{norm}".encode("utf-8")).hexdigest()[:12]
                return CanonicalEntityDecision(
                    entity_id=f"ENT-{ent_hash}",
                    label=label,
                    canonical_name=norm,
                    resolution_status="generic_concept_unmerged",
                    jurisdiction_scope=None,
                )
            # Same-name generic local infrastructure/zone across distinct localities must stay separate
            ent_hash = hashlib.sha256(f"{label}:{norm}@{norm_jur}".encode("utf-8")).hexdigest()[:12]
            return CanonicalEntityDecision(
                entity_id=f"ENT-{ent_hash}",
                label=label,
                canonical_name=norm,
                resolution_status="jurisdiction_scoped",
                jurisdiction_scope=norm_jur,
                ambiguity_reasons=("GENERIC_CONCEPT_SCOPED_TO_JURISDICTION",),
            )

        # Verified alias lookup (requires compatible jurisdiction when alias is regionally scoped!)
        alias_rule = self._aliases.get((label, norm))
        if alias_rule is not None:
            canon_name, required_scope = alias_rule
            if norm_jur is None:
                # Ambiguous without jurisdiction -> do NOT silently merge across unknown locations
                ent_hash = hashlib.sha256(f"{label}:{norm}:unresolved_jur".encode("utf-8")).hexdigest()[:12]
                return CanonicalEntityDecision(
                    entity_id=f"ENT-{ent_hash}",
                    label=label,
                    canonical_name=norm,
                    resolution_status="review_required",
                    jurisdiction_scope=None,
                    ambiguity_reasons=(
                        f"ALIAS_REQUIRES_JURISDICTION: {raw_name!r} maps to {canon_name!r} only inside {required_scope!r}.",
                    ),
                )
            if _jurisdiction_compatible(norm_jur, required_scope):
                ent_hash = hashlib.sha256(f"{label}:{canon_name}@{required_scope}".encode("utf-8")).hexdigest()[:12]
                return CanonicalEntityDecision(
                    entity_id=f"ENT-{ent_hash}",
                    label=label,
                    canonical_name=canon_name,
                    resolution_status="canonical_verified_alias",
                    jurisdiction_scope=required_scope,
                    alias_matched=norm,
                )
            # Distinct non-compatible jurisdiction: separate entity ID!
            ent_hash = hashlib.sha256(f"{label}:{norm}@{norm_jur}".encode("utf-8")).hexdigest()[:12]
            return CanonicalEntityDecision(
                entity_id=f"ENT-{ent_hash}",
                label=label,
                canonical_name=norm,
                resolution_status="jurisdiction_isolated_non_matching_scope",
                jurisdiction_scope=norm_jur,
                ambiguity_reasons=(
                    f"JURISDICTION_MISMATCH_KEPT_SEPARATE: doc scope {norm_jur!r} != {required_scope!r}.",
                ),
            )

        # Explicit conflict check (e.g. same-name city/ward in two different cities)
        if conflicting_jurisdiction and _normalize_jurisdiction(conflicting_jurisdiction) != norm_jur:
            scoped = f"{label}:{norm}@{norm_jur or 'unknown'}"
            ent_hash = hashlib.sha256(scoped.encode("utf-8")).hexdigest()[:12]
            return CanonicalEntityDecision(
                entity_id=f"ENT-{ent_hash}",
                label=label,
                canonical_name=norm,
                resolution_status="review_required",
                jurisdiction_scope=norm_jur,
                ambiguity_reasons=("CONFLICTING_GEOGRAPHIC_SCOPE_KEPT_SEPARATE",),
            )

        # Scope non-alias local entities (Zone/Infrastructure/Project/Budget) by jurisdiction when specified
        if norm_jur is not None and label in _LOCAL_SCOPED_LABELS:
            ent_hash = hashlib.sha256(f"{label}:{norm}@{norm_jur}".encode("utf-8")).hexdigest()[:12]
            return CanonicalEntityDecision(
                entity_id=f"ENT-{ent_hash}",
                label=label,
                canonical_name=norm,
                resolution_status="jurisdiction_scoped",
                jurisdiction_scope=norm_jur,
            )

        # Default Stage 7.1 identity (preserves existing entities deterministically)
        ent_hash = hashlib.sha256(f"{label}:{norm}".encode("utf-8")).hexdigest()[:12]
        return CanonicalEntityDecision(
            entity_id=f"ENT-{ent_hash}",
            label=label,
            canonical_name=norm,
            resolution_status="exact_default",
            jurisdiction_scope=norm_jur,
        )


@dataclass(frozen=True, slots=True)
class ClaimCanonicalIdentity:
    claim_id: str
    canonical_statement: str
    subject_entity_id: str
    negated: bool
    qualifiers: dict[str, Any] = field(default_factory=dict)


def extract_claim_qualifiers(
    statement: str,
    *,
    jurisdiction: str | None = None,
    effective_date: str | None = None,
    financial_period: str | None = None,
    source_authority: str | None = None,
    conditions: str | None = None,
) -> tuple[bool, dict[str, Any]]:
    """Extract polarity and financial/temporal/regulatory qualifiers to prevent unsafe claim merges."""
    low = statement.lower()
    negated = bool(_NEGATION_RE.search(low))
    units_and_amounts = sorted({re.sub(r"\s+", " ", m.group(0).lower().strip()) for m in _UNIT_AMOUNT_RE.finditer(statement)})
    years = sorted({re.sub(r"\s+", " ", m.group(0).lower().strip()) for m in _YEAR_OR_FY_RE.finditer(statement)})
    conds = sorted({re.sub(r"\s+", " ", m.group(0).lower().strip()) for m in _CONDITION_RE.finditer(statement)})
    if conditions and conditions.strip():
        conds.append(conditions.strip().lower())

    if "allocation" in low or "allocated" in low or "outlay" in low:
        alloc_vs_exp = "allocation"
    elif "expenditure" in low or "spent" in low or "disbursed" in low:
        alloc_vs_exp = "expenditure"
    else:
        alloc_vs_exp = "unspecified"

    if "approved" in low or "sanctioned" in low:
        est_vs_app = "approved"
    elif "estimate" in low or "estimated" in low or "proposed" in low:
        est_vs_app = "estimate"
    else:
        est_vs_app = "unspecified"

    if "superseded" in low or "repealed" in low or "omitted" in low:
        reg_status = "superseded_or_repealed"
    elif "amended" in low or "substituted" in low:
        reg_status = "amended"
    else:
        reg_status = "current_or_unspecified"

    qualifiers = {
        "units_and_amounts": units_and_amounts,
        "years_or_fy": years,
        "allocation_vs_expenditure": alloc_vs_exp,
        "estimate_vs_approved": est_vs_app,
        "regulatory_status": reg_status,
        "jurisdiction": _normalize_jurisdiction(jurisdiction) or "",
        "effective_date": (effective_date or "").strip().lower(),
        "financial_period": (financial_period or "").strip().lower(),
        "source_authority": re.sub(r"\s+", " ", (source_authority or "").strip().lower()),
        "conditions": conds,
    }
    return negated, qualifiers


def compute_canonical_claim_identity(
    *,
    statement: str,
    subject_entity_id: str,
    jurisdiction: str | None = None,
    effective_date: str | None = None,
    financial_period: str | None = None,
    source_authority: str | None = None,
    conditions: str | None = None,
) -> ClaimCanonicalIdentity:
    """
    Compute a safe, qualifier-preserving canonical Claim ID.
    Only truly equivalent normalized assertions with matching polarity and qualifiers collide;
    contradictions, negation, different dates/FYs, estimate vs approved, and allocation vs
    expenditure receive separate canonical claim IDs.
    """
    norm_stmt = re.sub(r"[.\s]+$", "", re.sub(r"\s+", " ", statement.strip().lower()))
    negated, qualifiers = extract_claim_qualifiers(
        statement,
        jurisdiction=jurisdiction,
        effective_date=effective_date,
        financial_period=financial_period,
        source_authority=source_authority,
        conditions=conditions,
    )
    signature = "|".join(
        [
            subject_entity_id.strip(),
            norm_stmt,
            f"neg={int(negated)}",
            f"alloc={qualifiers['allocation_vs_expenditure']}",
            f"est={qualifiers['estimate_vs_approved']}",
            f"reg={qualifiers['regulatory_status']}",
            f"units={','.join(qualifiers['units_and_amounts'])}",
            f"years={','.join(qualifiers['years_or_fy'])}",
            f"jur={qualifiers['jurisdiction']}",
            f"eff={qualifiers['effective_date']}",
            f"fy={qualifiers['financial_period']}",
            f"auth={qualifiers['source_authority']}",
            f"cond={';'.join(qualifiers['conditions'])}",
        ]
    )
    digest = hashlib.sha256(signature.encode("utf-8")).hexdigest()[:12]
    return ClaimCanonicalIdentity(
        claim_id=f"CLM-{digest}",
        canonical_statement=norm_stmt,
        subject_entity_id=subject_entity_id.strip(),
        negated=negated,
        qualifiers=qualifiers,
    )
