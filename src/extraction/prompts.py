"""
Domain-Aware Knowledge Extraction Prompts for Project Oracle (Stage 5.1 v3.1).

Fixes two confirmed live extraction defects from v3.0:
1. False abstention on general/educational flood passages (e.g. Floods.pdf Page 4)
   by clarifying that both named and general domain entities must be extracted,
   and that omitting out-of-ontology items applies only to those items—not the chunk.
2. Zero claim extraction by explicitly requesting independently meaningful factual
   claims (numbers, proposed/estimated budgets, causal/risk facts) with verbatim
   quotations and valid subject entities.

Full deterministic ontology validation remains enforced in ``src/extraction/ontology.py``
and ``src/extraction/pipeline.py``.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Final, Sequence

from src.extraction.ontology import (
    ENTITY_TYPES,
    RELATIONSHIP_COMPATIBILITY_MATRIX,
    RELATIONSHIP_CONTRACT_VERSION,
    RELATIONSHIP_TYPES,
)

PROMPT_VERSION = "oracle-flood-extraction-v3.1"

_NORMAL_ENTITY_GLOSSARY: dict[str, str] = {
    "Zone": "Zone (ward, city, town, densely populated or flood-prone area; NOT municipal corporations/agencies)",
    "Risk": "Risk (standing/projected flood hazard: monsoon flooding, flash floods, dam failures; NOT dated WeatherEvent episodes)",
    "Infrastructure": "Infrastructure (built assets: drains, storm drains, roads, highways, buildings, driveways, parking lots, underpasses, basements, levees, dams, engineered canals)",
    "Mitigation": "Mitigation (flood-reduction measure)",
    "Budget": "Budget (explicit monetary amount+currency)",
    "Policy": "Policy (statutory act/regulation/zoning/building rule/plan; NOT the issuing authority)",
    "Project": "Project (named/proposed engineering project)",
}
_NORMAL_ENTITIES_LINE = "; ".join(_NORMAL_ENTITY_GLOSSARY[t] for t in ENTITY_TYPES)
_COMPACT_ENTITIES_LINE = "|".join(
    "Infrastructure(built assets: drains,roads,buildings,levees,dams)"
    if t == "Infrastructure"
    else ("Budget(currency+amount)" if t == "Budget" else t)
    for t in ENTITY_TYPES
)

_RELATIONSHIP_RULE_NOTES: dict[str, tuple[str, str]] = {
    "FUNDS": (
        " ONLY if explicitly approved/allocated/sanctioned, NEVER estimated/proposed or non-Budget source",
        "; approved only; NEVER estimated/proposed",
    ),
}


def _format_relationship_signature(rel_type: str, *, compact: bool = False) -> str:
    """Derive deterministic relationship directionality signatures from the ontology matrix."""
    pairs = RELATIONSHIP_COMPATIBILITY_MATRIX[rel_type]
    sources = "|".join(sorted({src for src, _ in pairs}))
    targets = "|".join(sorted({tgt for _, tgt in pairs}))
    normal_note, compact_note = _RELATIONSHIP_RULE_NOTES.get(rel_type, ("", ""))
    note = compact_note if compact else normal_note
    return f"{rel_type}({sources}->{targets}{note})"


_NORMAL_RELS_LINE = "; ".join(
    _format_relationship_signature(r, compact=False) for r in RELATIONSHIP_TYPES
)
_COMPACT_RELS_LINE = ", ".join(
    _format_relationship_signature(r, compact=True) for r in RELATIONSHIP_TYPES
)

_FLOOD_SYSTEM_PROMPT_NORMAL = (
    "Extract urban flood knowledge-graph facts as compact single-line JSON (no indentation) matching the schema.\n"
    f"ENTITIES (extract BOTH named and general flood-domain concepts fitting the {len(ENTITY_TYPES)} active types [{', '.join(ENTITY_TYPES)}]; "
    "omit ONLY out-of-ontology/deferred items—never force agencies/departments into Policy/Infrastructure, "
    "natural waterbodies like rivers/lakes/wetlands into Infrastructure, dated weather episodes/rain/runoff into Risk/Infrastructure, "
    "or countries into Infrastructure; never skip valid entities in the same passage):\n"
    f"{_NORMAL_ENTITIES_LINE}.\n"
    "RELATIONSHIPS (strict Src->Tgt; evidence_quote MUST mention both endpoints and directly support the relation; return [] if unsupported):\n"
    f"{_NORMAL_RELS_LINE}.\n"
    "CLAIMS (extract independently meaningful factual assertions—especially numerical stats, dates, proposed/estimated budgets, "
    "and causal or vulnerability facts not captured by a single edge; do NOT duplicate every relationship; return [] only if none exist): "
    "each claim needs standalone claim_text, subject_entity matching an extracted entity, and verbatim evidence_quote.\n"
    "CONTRAST: VALID Ward 12 HAS_RISK monsoon flooding | INVALID rain FUNDS flash flood; Ward 12 LOCATED_IN monsoon flooding; "
    "KSDMA as Policy; Vembanad Lake as Infrastructure; estimated budget FUNDS proposed project (capture estimated budget as Budget + Claim instead).\n"
    "RULES: Use ONLY stated facts; preserve exact numbers/currency/qualifiers (proposed/estimated/approved); "
    "copy evidence_quote verbatim (spaces for line breaks); keep properties {} unless essential."
)

_FLOOD_SYSTEM_PROMPT_COMPACT = (
    "Output compact single-line JSON matching schema.\n"
    "Entities (named or general; omit organizations, natural waterbodies, dated weather/rain/runoff, countries): "
    f"{_COMPACT_ENTITIES_LINE}.\n"
    f"Rels (quote must mention both endpoints; [] if unsupported): {_COMPACT_RELS_LINE}.\n"
    "Claims: standalone factual/numerical/budget/risk claims with subject_entity in entities and verbatim evidence_quote ([] only if none).\n"
    "Stated facts only; exact numbers/qualifiers; {} properties."
)

PROMPT_CONTENT_SHA256: Final[str] = hashlib.sha256(
    json.dumps(
        {
            "version": PROMPT_VERSION,
            "relationship_contract": RELATIONSHIP_CONTRACT_VERSION,
            "relationship_types": list(RELATIONSHIP_TYPES),
            "normal": _FLOOD_SYSTEM_PROMPT_NORMAL,
            "compact": _FLOOD_SYSTEM_PROMPT_COMPACT,
            "recovery_entities_and_claims_rels": _COMPACT_RELS_LINE,
        },
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
).hexdigest()[:16]

PROMPT_FINGERPRINT: Final[str] = f"{PROMPT_VERSION}@{PROMPT_CONTENT_SHA256}"


def build_flood_extraction_messages(
    text: str,
    *,
    compact_mode: bool = False,
    retry_feedback: str | None = None,
) -> list[dict[str, str]]:
    """
    Build concise, ontology-aware chat messages for Project Oracle flood extraction.

    When ``compact_mode=True``, replaces the system prompt with a genuinely shorter
    instruction set rather than appending overhead.
    """
    system_msg = (
        _FLOOD_SYSTEM_PROMPT_COMPACT if compact_mode else _FLOOD_SYSTEM_PROMPT_NORMAL
    )
    user_msg = f"Source:\n{text}" if compact_mode else f"Extract from:\n{text}"
    if retry_feedback:
        concise_fb = " ".join(retry_feedback.split())[:160]
        user_msg += f"\nFix: {concise_fb}"
    return [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]


def build_targeted_recovery_messages(
    text: str,
    *,
    recovery_kind: str,
    existing_entity_names: Sequence[str] = (),
    compact_mode: bool = False,
    retry_feedback: str | None = None,
) -> list[dict[str, str]]:
    """
    Build a focused single-pass recovery prompt when primary extraction was
    suspiciously empty or omitted supported factual claims.

    Never fabricates facts; explicitly allows empty arrays when truly unsupported.
    """
    if recovery_kind == "claims_only":
        ent_list = ", ".join(existing_entity_names[:20])
        system_msg = (
            "Extract ONLY verifiable factual claims from the text as compact single-line JSON matching the schema.\n"
            "Keep 'entities': [] and 'relationships': [] (already extracted).\n"
            f"Valid subject_entity names: [{ent_list}].\n"
            "Extract standalone factual assertions supported by the text—especially numerical values, dates, "
            "estimated/proposed vs sanctioned budgets, infrastructure vulnerabilities, or policy obligations.\n"
            "Each claim MUST have subject_entity from the valid list above and a verbatim evidence_quote from the text. "
            "Do not invent facts; return 'claims': [] if no factual claim is supported."
        )
        user_msg = f"Extract grounded claims from:\n{text}"
    elif recovery_kind == "entities_and_claims":
        system_msg = (
            "The text below discusses urban flood preparedness, risks, or infrastructure. "
            f"Extract ALL concrete ontology-valid entities (both named and general: {', '.join(ENTITY_TYPES)}), "
            f"any directly supported canonical relationships ({', '.join(RELATIONSHIP_TYPES)}; quote must mention both endpoints), "
            "and standalone factual claims (with exact numbers/qualifiers and verbatim evidence_quote) as compact single-line JSON.\n"
            "Omit ONLY out-of-ontology/deferred items (agencies/organizations, natural lakes/rivers/wetlands, dated weather episodes/rain/runoff, countries); "
            "do NOT skip valid built assets, flood risks, or flood-prone areas. Return empty lists only if none truly appear."
        )
        user_msg = f"Extract entities, supported relationships, and factual claims from:\n{text}"
    else:
        raise ValueError(f"Unsupported recovery_kind: {recovery_kind!r}")

    if retry_feedback:
        user_msg += f"\nFix: {' '.join(retry_feedback.split())[:160]}"
    return [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_msg},
    ]


def inspect_prompt_construction(
    text: str,
    *,
    compact_mode: bool = False,
    retry_feedback: str | None = None,
) -> dict[str, Any]:
    """Return structured diagnostic metadata about the constructed extraction messages."""
    messages = build_flood_extraction_messages(
        text,
        compact_mode=compact_mode,
        retry_feedback=retry_feedback,
    )
    sys_text = messages[0]["content"]
    usr_text = messages[1]["content"]
    return {
        "prompt_version": PROMPT_VERSION,
        "prompt_mode": "compact" if compact_mode else "normal",
        "system_chars": len(sys_text),
        "user_chars": len(usr_text),
        "source_chars": len(text),
        "total_chars": len(sys_text) + len(usr_text),
        "messages": messages,
    }
