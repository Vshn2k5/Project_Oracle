"""
Deterministic Contextual Applicability & Post-Context Evidence Coverage Engine
for Project Oracle (Rectification R1.3 / ISS-007B).

Operates strictly offline with zero LLM calls, zero Neo4j writes, and zero
query- or document-specific hardcoding. Distinguishes retrieval execution
success from contextual applicability, requirement coverage, partial evidence,
conflicting evidence, budget-truncated omissions, and unavailable components.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
import re
from typing import Any

from src.models.retrieval import QueryAnalysis, RetrievedChunk
from src.retrieval.entity_resolver import _surface_variants

APPLICABILITY_CONTRACT_VERSION = "r1.3_contextual_applicability_v1"

_FIN_TRIGGER_WORDS = frozenset(
    {
        "budget",
        "budgets",
        "allocation",
        "allocations",
        "allocate",
        "allocated",
        "fund",
        "funding",
        "funded",
        "funds",
        "sanction",
        "sanctioned",
        "grant",
        "expenditure",
        "cost",
        "costs",
        "financial",
        "financing",
        "crore",
        "lakh",
        "inr",
        "rupees",
    }
)
_FIN_APPROVAL_QUERY_WORDS = frozenset(
    {"approved", "approval", "sanctioned", "sanction", "allotted", "released", "cleared", "confirmed", "granted", "passed"}
)
_FIN_PROPOSED_WORDS = frozenset(
    {"proposed", "proposal", "request", "requested", "recommended", "recommends", "draft", "seeking", "sought", "planned", "consideration"}
)
_FIN_ESTIMATE_WORDS = frozenset({"estimate", "estimated", "estimates", "projected", "projection", "tentative", "approximate"})
_FIN_EXPENDITURE_WORDS = frozenset({"spent", "expenditure", "utilized", "disbursed", "incurred"})

_APPROVAL_TEXT_PATTERN = re.compile(
    r"\b(?:approved|approves|approving|sanctioned|sanctions|sanctioning|allotted|released|cleared|granted|confirmed|allocated)\b",
    re.IGNORECASE,
)
_REVISION_SUPERSEDE_PATTERN = re.compile(
    r"\b(?:revis(?:ed|es|ing|ion)|supersed(?:ed|es|ing)|amend(?:ed|s|ing)|extend(?:ed|s|ing)|replac(?:ed|es|ing))\b",
    re.IGNORECASE,
)
_APPROVAL_NEGATION_PATTERN = re.compile(
    r"(?:\b(?:not|no|never|without|neither|nor|awaiting|pending|unapproved|lacks?|lacking|missing)\b[^.!?;]{0,55}"
    r"\b(?:approved|approval|sanctioned|sanction|allocated|allocation|budget|funding|funds|granted)\b)"
    r"|(?:\b(?:approved|approval|sanctioned|allocated|budget|funding|funds|allocation|grant)\b[^.!?;]{0,55}"
    r"\b(?:not\s+yet|not\s+granted|not\s+approved|pending|unavailable|absent|withheld|rejected|denied|disapproved|refused|cancelled|canceled|revoked|rescinded|withdrawn|suspended|lapsed|nullified|excluded|unrelated|missing)\b)"
    r"|(?:\b(?:cancelled|canceled|revoked|rescinded|withdrawn|suspended|lapsed|denied|rejected|disapproved|refused)\b[^.!?;]{0,55}"
    r"\b(?:approved|approval|sanctioned|allocated|allocation|budget|funding|funds)\b)",
    re.IGNORECASE,
)
_APPROVAL_HYPOTHETICAL_PATTERN = re.compile(
    r"\b(?:if\s+(?:it\s+is\s+)?(?:approved|sanctioned|allocated|granted)|"
    r"would\s+be\s+(?:approved|sanctioned|allocated|granted)|"
    r"subject\s+to\s+(?:final\s+|board\s+|cabinet\s+|regulatory\s+|subsequent\s+)?approval|"
    r"contingent\s+(?:on|upon)\s+approval|conditional\s+approval|hypothetically)\b",
    re.IGNORECASE,
)
_PROPOSED_TEXT_PATTERN = re.compile(
    r"\b(?:proposed|proposal|recommended|recommends|seeking|sought|requested|draft|under\s+consideration|planned)\b",
    re.IGNORECASE,
)
_ESTIMATE_TEXT_PATTERN = re.compile(
    r"\b(?:estimated|estimate|estimates|projected|projection|tentative|approximate)\b",
    re.IGNORECASE,
)
_EXPENDITURE_TEXT_PATTERN = re.compile(
    r"\b(?:spent|expenditure|utilized|disbursed|incurred)\b",
    re.IGNORECASE,
)

_POLICY_TRIGGER_WORDS = frozenset(
    {
        "policy",
        "policies",
        "regulate",
        "regulates",
        "regulated",
        "regulation",
        "regulations",
        "regulatory",
        "guideline",
        "guidelines",
        "rule",
        "rules",
        "law",
        "laws",
        "statute",
        "statutory",
        "compliance",
        "requirement",
        "requirements",
        "mandate",
        "mandates",
        "ordinance",
        "bylaw",
        "act",
        "crz",
        "ndma",
        "sdma",
        "fema",
        "nfip",
    }
)
_POLICY_EVIDENCE_EXTRA_WORDS = frozenset({"permit", "permitting", "notification", "clearance", "setback", "section", "clause"})
_INFRA_CONDITION_WORDS = frozenset(
    {
        "condition",
        "status",
        "damage",
        "damaged",
        "blocked",
        "blockage",
        "silt",
        "vulnerable",
        "vulnerability",
        "capacity",
        "failure",
        "maintenance",
        "repair",
        "drain",
        "drains",
        "drainage",
        "canal",
        "pump",
        "pumps",
        "bridge",
        "bridges",
        "road",
        "roads",
        "underpass",
        "infrastructure",
    }
)
_RISK_WORDS = frozenset({"risk", "hazard", "hazards", "flood", "floods", "flooding", "inundation", "exposure", "severity"})
_MITIGATION_WORDS = frozenset({"mitigation", "preparedness", "measure", "measures", "prevention", "resilience", "guidance", "detention"})

_TEMPORAL_CURRENT_PATTERN = re.compile(
    r"\b(?:current|currently|latest|as\s+of\s+now|present(?:ly)?|up[\s-]to[\s-]date)\b",
    re.IGNORECASE,
)
_FY_PATTERN = re.compile(r"\b(?:FY\s*)?((?:19|20)\d{2})\s*[-–/]\s*(\d{2,4})\b", re.IGNORECASE)
_YEAR_PATTERN = re.compile(r"\b((?:19|20)\d{2})\b")
_TECH_ID_PATTERN = re.compile(r"\b[A-Z]{2,6}(?:-[A-Z]{2,8})*-\d{1,6}(?:-[A-Z0-9]+)*\b")
_CURRENCY_AMOUNT_PATTERN = re.compile(
    r"((?:rs\.?|inr|₹|\$|usd)\s*(\d+(?:,\d+)*(?:\.\d+)?)(?:\s*(crores?|lakhs?|millions?|billions?|thousands?))?)",
    re.IGNORECASE,
)
_DISTINCT_BUDGET_CATEGORIES = (
    "capital",
    "maintenance",
    "o&m",
    "operation",
    "operational",
    "recurring",
    "contingency",
    "land acquisition",
    "construction",
    "administrative",
)
_UNIT_MULTIPLIERS = {
    "crore": 10_000_000.0,
    "crores": 10_000_000.0,
    "lakh": 100_000.0,
    "lakhs": 100_000.0,
    "million": 1_000_000.0,
    "millions": 1_000_000.0,
    "billion": 1_000_000_000.0,
    "billions": 1_000_000_000.0,
    "thousand": 1_000.0,
    "thousands": 1_000.0,
}


def _normalize_monetary_match(match: re.Match[str]) -> tuple[str, float] | None:
    raw_full = match.group(1) or ""
    num_raw = (match.group(2) or "").replace(",", "")
    scale_raw = (match.group(3) or "").strip().lower()
    if not num_raw:
        return None
    try:
        base = float(num_raw)
    except ValueError:
        return None
    low_full = raw_full.lower()
    if any(tok in low_full for tok in ("$", "usd")):
        currency = "USD"
    else:
        currency = "INR"
    mult = _UNIT_MULTIPLIERS.get(scale_raw, 1.0)
    return currency, round(base * mult, 2)

# Proper noun geographic extraction anchored to prepositions or municipal suffixes (no hardcoded place names)
_NON_GEO_CAP_WORDS = frozenset(
    {
        "What",
        "Which",
        "Where",
        "When",
        "Why",
        "How",
        "Who",
        "Has",
        "Have",
        "Had",
        "Is",
        "Are",
        "Was",
        "Were",
        "Do",
        "Does",
        "Did",
        "The",
        "This",
        "That",
        "These",
        "Those",
        "Can",
        "Could",
        "Would",
        "Should",
        "Under",
        "For",
        "In",
        "Of",
        "At",
        "On",
        "By",
        "With",
        "FY",
        "CRZ",
        "NDMA",
        "SDMA",
        "DDMP",
        "SDMP",
        "NDMP",
        "FEMA",
        "NFIP",
        "DPR",
        "EIA",
        "NOAA",
        "National",
        "State",
        "Federal",
        "Central",
        "General",
        "Urban",
        "Flood",
        "Flooding",
        "Budget",
        "Project",
        "Infrastructure",
        "Policy",
        "Drainage",
        "Storm",
        "River",
        "Canal",
        "Page",
        "Section",
        "Appendix",
        "Figure",
        "Table",
        "Part",
        "Chapter",
        "Asset",
        "Code",
        "Report",
        "Manual",
        "Study",
        "Bulletin",
        "Register",
        "Ledger",
        "Order",
        "Plan",
        "Plans",
        "Standards",
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
        "Quarter",
        "Q1",
        "Q2",
        "Q3",
        "Q4",
        "Annual",
        "Monthly",
        "Quarterly",
        "Daily",
        "Weekly",
        "Semi",
        "Subsea",
        "Surface",
    }
)
_GEO_PREP_PATTERN = re.compile(
    r"\b(?:in|for|of|at|across|within|around|affect(?:ing|s|ed)?|near|along)\s+(?:the\s+)?"
    r"([A-Z][A-Za-z]{1,24}(?:\s+(?:[A-Z][A-Za-z0-9-]{0,20}|[0-9]{1,3})){0,3})\b"
)
_GEO_SUFFIX_PATTERN = re.compile(
    r"\b([A-Z][a-z]{2,20}(?:\s+[A-Z][a-z]{2,20})?)\s+"
    r"(?:Municipal\s+Corporation|Corporation|Municipality|District|City|Town|State|Panchayat|Harbor|Harbour|Bay|Lagoon|County|Province|Prefecture|Basin|Zone|Sector|Ward|Port|Region)"
    r"(?:\s+(?:[A-Z][A-Za-z0-9-]{0,16}|[0-9]{1,3}))?\b"
)
_ASSET_SUFFIX_PATTERN_PART = (
    r"(?i:barrier|flood\s+barrier|wall|flood\s+wall|seawall|gate|sluice|culvert|weir|"
    r"reservoir|tank|spillway|system|network|plant|facility|station|pump\s+station|"
    r"pumping\s+station|canal|channel|floodway|conduit|river|drain|drains|drainage|pump|pumps|bridge|corridor|"
    r"dam|levee|embankment|bund|dyke|dike|outfall|underpass|project|scheme|dredging|expansion|"
    r"upgrade|upgrades|safety\s+plan|preparedness\s+plan)"
)
_ASSET_TRAILING_QUALIFIER_STOP = frozenset(
    {
        "In", "For", "Of", "At", "On", "By", "With", "Under", "During", "Across",
        "Within", "Near", "Around", "Along", "From", "To", "Into", "Through",
        "Over", "Between", "And", "Or", "But", "The", "An", "Is", "Are", "Was",
        "Were", "Has", "Have", "Had", "Will", "Would", "Should", "Can", "Could",
        "Not", "No", "FY", "Q1", "Q2", "Q3", "Q4", "Approved", "Proposed",
        "Estimated", "Annual", "Monthly", "Quarterly", "Daily", "Weekly",
        "Section", "Table", "Figure", "Appendix", "Page",
    }
)
_ASSET_QUALIFIER_STOP_LOWER = frozenset(w.lower() for w in _ASSET_TRAILING_QUALIFIER_STOP)
_NAMED_ASSET_PATTERN = re.compile(
    rf"\b([A-Z][A-Za-z0-9-]{{1,24}}(?:\s+(?:[A-Z][A-Za-z0-9-]{{1,24}}|of)){{0,5}}\s+{_ASSET_SUFFIX_PATTERN_PART}"
    rf"(?:\s+(?:(?:Phase|Stage|Unit|Part|Line|Block|Sector|Zone)\s+[A-Z0-9][A-Za-z0-9-]{{0,12}}|[A-Z][A-Za-z0-9-]{{0,20}}|[0-9]{{1,3}}))?)\b"
)
_CUMULATIVE_OR_RECONCILE_QUERY_PATTERN = re.compile(
    r"\b(?:cumulative|combined|aggregate|total\s+(?:approved\s+)?(?:funding|budget|allocation)|reconcil(?:e|ing|iation))\b",
    re.IGNORECASE,
)
_UNLINKED_PERIOD_DISCLAIMER_PATTERN = re.compile(
    r"\b(?:no\s+footnote\s+explaining|"
    r"without\s+(?:stating|explaining|clarifying|specifying)\s+(?:whether|cumulative|total|revision|rollover|supersession)|"
    r"without\s+revision\s+or\s+rollover\s+linkage|"
    r"unlinked\s+(?:FY|20\d{2}|annex|table|budget|ledger|allocation)|"
    r"whether\s+.{0,45}\bis\s+a\s+revision)\b",
    re.IGNORECASE,
)
_EXPLICIT_CUMULATIVE_TOTAL_PATTERN = re.compile(
    r"\b(?:cumulative|combined|aggregate|grand)\s+total\b",
    re.IGNORECASE,
)
_BROADER_JURISDICTION_TOKENS = frozenset({"national", "india", "central", "federal", "ndma", "sdma", "kerala", "state"})

# Factual, quantitative, schedule, and temporal-mode requirement patterns (domain-general, zero sample hardcoding)
_RAINFALL_QUERY_PATTERN = re.compile(
    r"\b(?:(?:rainfall|precipitation|rain)\s+(?:amount|amounts|total|totals|volume|volumes|depth|depths|level|levels|intensity|data|figures|records)|"
    r"how\s+much\s+(?:rain|rainfall|precipitation))\b",
    re.IGNORECASE,
)
_RAINFALL_EVIDENCE_UNIT_PATTERN = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:mm|cm|millimet(?:er|re)s?|centimet(?:er|re)s?|inch(?:es)?|in\.|l/m2)\b",
    re.IGNORECASE,
)
_RAINFALL_CONTEXT_PATTERN = re.compile(
    r"\b(?:rain(?:fall)?|precipitation|monsoon|gauge|storm|downpour|cloudburst)\b",
    re.IGNORECASE,
)

_DISCHARGE_QUERY_PATTERN = re.compile(
    r"\b(?:(?:hydraulic|discharge|flow[\s-]?rate|flow|pumping|drainage|conveyance)\s+capacit(?:y|ies)|"
    r"discharge\s+rate|flow\s+rate|cubic\s+met(?:er|re)s\s+per\s+second|cumecs?|cusecs?|m3/s|m³/s)\b",
    re.IGNORECASE,
)
_DISCHARGE_UNIT_PATTERN = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:m3/s|m³/s|m3\s*/\s*s|cubic\s+met(?:er|re)s?\s+per\s+second|"
    r"cumecs?|cusecs?|cfs|l/s|lit(?:er|re)s?\s+per\s+second|gpm|mgd|ml/d|mld|kld|gallons?\s+per\s+minute)\b",
    re.IGNORECASE,
)

_DIMENSIONS_QUERY_PATTERN = re.compile(
    r"\b(?:dimensions?|physical\s+sizing|sizing|cross[\s-]?section(?:al)?(?:\s+area)?|width|depth|height|diameter|bore)\b",
    re.IGNORECASE,
)
_DIMENSION_UNIT_PATTERN = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:m|met(?:er|re)s?|cm|mm|km|ft|feet|foot|inch(?:es)?)\b(?!\s*(?:/\s*s|per\s+second))",
    re.IGNORECASE,
)
_DIMENSION_NOUN_PATTERN = re.compile(
    r"\b(?:diameter|width|wide|height|high|tall|depth|deep|length|long|bore|crest|reach|cross[\s-]?section|sizing|dimensions?)\b",
    re.IGNORECASE,
)

_SHELTER_CAP_QUERY_PATTERN = re.compile(
    r"\b(?:(?:emergency\s+)?shelter\s+capacit(?:y|ies)|shelters?\s+(?:can\s+)?accommodate|evacuee\s+capacit(?:y|ies)|bed\s+capacit(?:y|ies))\b",
    re.IGNORECASE,
)
_SHELTER_TERM_PATTERN = re.compile(
    r"\b(?:shelters?|evacuation\s+cent(?:er|re)s?|relief\s+camps?)\b",
    re.IGNORECASE,
)
_SHELTER_CAP_EVIDENCE_PATTERN = re.compile(
    r"(?:\b\d[\d,]*(?:\.\d+)?\s*(?:people|persons|residents|evacuees|occupants|beds|individuals|citizens|families|capacity)\b)"
    r"|(?:\b(?:accommodate|accommodates|capacity\s+of|housing|holds?)\s+\d[\d,]*(?:\.\d+)?\b)",
    re.IGNORECASE,
)

_PERCENTAGE_QUERY_PATTERN = re.compile(
    r"\b(?:percentage|proportion|what\s+percent)\b",
    re.IGNORECASE,
)
_PERCENTAGE_EVIDENCE_PATTERN = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:%|percent|percentage)\b",
    re.IGNORECASE,
)

_MAINT_SCHED_QUERY_PATTERN = re.compile(
    r"\b(?:maintenance\s+(?:schedule|timetable|calendar|frequency|interval|plan)|"
    r"(?:inspection|servicing)\s+(?:schedule|timetable)|"
    r"how\s+often\b.{0,40}\bmaintained|"
    r"what\s+timetable\b.{0,40}\bmaintained)\b",
    re.IGNORECASE,
)
_MAINT_TERM_PATTERN = re.compile(
    r"\b(?:maintenance|maintained|maintain|inspection|inspections|servicing|overhaul|valve-?check|upkeep)\b",
    re.IGNORECASE,
)
_SCHEDULE_CADENCE_PATTERN = re.compile(
    r"\b(?:daily|weekly|biweekly|bi-weekly|monthly|bimonthly|quarterly|semi-?annual(?:ly)?|"
    r"biannual(?:ly)?|annual(?:ly)?|yearly|every\s+(?:\d+|other)\s+(?:days?|weeks?|months?|years?)|"
    r"per\s+(?:day|week|month|quarter|year)|twice\s+(?:a|per)\s+(?:week|month|year)|once\s+(?:a|per)\s+(?:week|month|year))\b",
    re.IGNORECASE,
)

_IMPL_TIMELINE_QUERY_PATTERN = re.compile(
    r"\b(?:implementation\s+(?:timeline|schedule|plan|roadmap)|rollout\s+(?:schedule|timeline)|deployment\s+(?:timeline|schedule))\b",
    re.IGNORECASE,
)
_IMPL_TERM_PATTERN = re.compile(
    r"\b(?:implementation|implement|rollout|phase|phased|timeline|schedule|deploy|deployment|commence|completion|milestone)\b",
    re.IGNORECASE,
)
_TIMELINE_MILESTONE_PATTERN = re.compile(
    r"\b(?:Q[1-4]\s*(?:19|20)\d{2}|"
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+(?:19|20)\d{2}|"
    r"(?:19|20)\d{2}[-/]\d{2}(?:[-/]\d{2})?|"
    r"FY\s*(?:19|20)\d{2}\s*[-–/]\s*\d{2,4}|"
    r"within\s+\d+\s+(?:days?|weeks?|months?|years?)|"
    r"(?:19|20)\d{2}\s*(?:to|through|-|–)\s*(?:19|20)\d{2})\b",
    re.IGNORECASE,
)

_IMPL_RECORDED_QUERY_PATTERN = re.compile(
    r"\bwhen\s+(?:was|were|did)\b.{0,65}\b(?:implemented|commissioned|completed|built|constructed|installed|launched|deployed|established)\b",
    re.IGNORECASE,
)
_RECORDED_IMPL_VERB_PATTERN = re.compile(
    r"\b(?:implemented|commissioned|completed|built|constructed|installed|launched|deployed|established)\b",
    re.IGNORECASE,
)
_PROPOSED_DEADLINE_PATTERN = re.compile(
    r"\b(?:proposed|proposes|proposal|tentative|target\s+deadline|deadline|pending\s+approval|planned\s+for|scheduled\s+for|draft)\b",
    re.IGNORECASE,
)

_HISTORICAL_MODE_QUERY_PATTERN = re.compile(
    r"\b(?:historical|past|recorded|observed)\b.{0,45}\b(?:rain(?:fall)?|precipitation|flood(?:water)?|depth|water|storm|discharge|level|amounts?|totals?|data|records?)\b",
    re.IGNORECASE,
)
_PROJECTION_TEXT_PATTERN = re.compile(
    r"\b(?:climate\s+(?:scenarios?|models?|projections?)|project(?:s|ed|ing|ion|ions)?|forecast(?:s|ed|ing)?|could\s+reach|expected\s+(?:by|in)|scenarios?\s+project)\b",
    re.IGNORECASE,
)
_HISTORICAL_EVIDENCE_PATTERN = re.compile(
    r"\b(?:recorded|observed|measured|historical|past|logs?|documented|triggered|occurred)\b",
    re.IGNORECASE,
)
_NEGATED_RISK_PATTERN = re.compile(
    r"\b(?:without|no|zero|absence\s+of)\s+(?:[a-z]+\s+){0,3}(?:risk|risks|hazard|hazards|flood|floods|flooding)\b",
    re.IGNORECASE,
)


def _is_broader_jurisdiction_text(text: str) -> bool:
    low = text.lower()
    stripped = re.sub(r"\bunited\s+states(?:\s+of\s+america)?\b", " ", low)
    return any(_token_matches_phrase(tok, stripped) for tok in _BROADER_JURISDICTION_TOKENS)


def _normalize_fy(match_tuple: tuple[str, str]) -> str:
    start_year, end_raw = match_tuple
    end_two = end_raw[-2:] if len(end_raw) == 4 else end_raw.zfill(2)
    return f"{start_year}-{end_two}"


def _extract_temporal_tokens(text: str) -> tuple[set[str], set[str]]:
    """Return ``(normalized_fy_tokens, standalone_years)``."""
    fy_tokens: set[str] = set()
    years: set[str] = set()
    for m in _FY_PATTERN.finditer(text):
        fy = _normalize_fy((m.group(1), m.group(2)))
        fy_tokens.add(fy)
        years.add(m.group(1))
    for ym in _YEAR_PATTERN.finditer(text):
        years.add(ym.group(1))
    return fy_tokens, years


def _trim_trailing_stop_words(phrase: str, start: int, end: int) -> tuple[str, int, int]:
    """Strip trailing non-qualifier stop words captured by permissive capitalization windows."""
    cur = phrase.strip()
    cur_end = end
    while " " in cur:
        head, tail = cur.rsplit(" ", 1)
        if tail in _ASSET_TRAILING_QUALIFIER_STOP or tail.lower() in _ASSET_QUALIFIER_STOP_LOWER:
            cur = head.rstrip()
            cur_end = start + len(cur)
        else:
            break
    return cur, start, cur_end


def _extract_named_asset_matches(text: str) -> list[tuple[str, int, int]]:
    """Extract normalized named-asset spans while trimming non-qualifier trailing words."""
    out: list[tuple[str, int, int]] = []
    for m in _NAMED_ASSET_PATTERN.finditer(text):
        phrase, start, end = _trim_trailing_stop_words(m.group(1), m.start(1), m.end(1))
        if phrase:
            out.append((phrase, start, end))
    return out


def _asset_names_match(req_asset: str, obs_asset: str) -> bool:
    """
    Determine whether an observed named asset matches a requested asset without
    dropping or conflating distinguishing trailing designators/qualifiers (R52C-L01).
    """
    r = re.sub(r"\s+", " ", req_asset.strip().lower())
    o = re.sub(r"\s+", " ", obs_asset.strip().lower())
    if not r or not o:
        return False
    if r == o:
        return True
    r_toks = r.split()
    o_toks = o.split()
    # Allow singular/plural stem match (e.g., storm drains vs storm drain)
    if len(r_toks) == len(o_toks) and r_toks[:-1] == o_toks[:-1]:
        return r_toks[-1] == o_toks[-1] or (r_toks[-1].rstrip("s") == o_toks[-1].rstrip("s"))
    # Strict prefix of a requested qualified asset (e.g., req='... alpha', obs='...'): reject
    if r.startswith(o + " "):
        return False
    # Observed asset carries extra tokens beyond requested asset
    if o.startswith(r + " "):
        extra = o[len(r) + 1 :].split()
        if extra and (
            re.fullmatch(r"[a-z]{1,2}|[0-9]+|[a-z]+-\d+", extra[0])
            or extra[0] in {"alpha", "beta", "gamma", "delta", "epsilon", "zeta", "north", "south", "east", "west", "central", "phase", "stage", "unit", "part", "zone", "block", "sector"}
        ):
            return False
        return True
    if r in o or o in r:
        return r_toks[-1] == o_toks[-1] or (r_toks[-1].rstrip("s") == o_toks[-1].rstrip("s"))
    return False


def _token_matches_phrase(phrase: str, text_lower: str) -> bool:
    norm = re.sub(r"[^\w\s-]", " ", phrase.lower()).strip()
    norm = re.sub(r"\s+", " ", norm)
    if not norm:
        return False
    parts = [re.escape(p) for p in re.split(r"[\s-]+", norm) if p]
    if not parts:
        return False
    return bool(re.search(rf"\b{r'[\s-]+'.join(parts)}\b", text_lower))


def _split_clauses(text: str) -> list[str]:
    parts = re.split(r"(?:(?<!\d)\.(?!\d)|[!?\n;])+", text)
    return [p.strip() for p in parts if p.strip()]


@dataclass(frozen=True, slots=True)
class QueryRequirement:
    """One structured information dimension derived deterministically from a query."""

    dimension: str
    value: str
    mandatory: bool
    source: str  # "explicit_user_query" | "entity_resolver" | "deterministic_pattern"
    aliases: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "dimension": self.dimension,
            "value": self.value,
            "mandatory": self.mandatory,
            "source": self.source,
            "aliases": list(self.aliases),
        }


@dataclass(frozen=True, slots=True)
class QueryRequirements:
    """Complete deterministic requirement profile extracted from ``QueryAnalysis``."""

    topic_terms: tuple[str, ...]
    target_entities: tuple[str, ...]
    entity_aliases: dict[str, tuple[str, ...]]
    technical_identifiers: tuple[str, ...]
    geographic_scope: tuple[str, ...]
    financial_requirement: str | None
    temporal_requirement: str | None
    temporal_tokens: tuple[str, ...]
    policy_requirement: str | None
    multi_part_aspects: tuple[str, ...]
    general_guidance_query: bool
    requirements: tuple[QueryRequirement, ...]
    requested_attributes: tuple[str, ...] = ()
    schedule_requirements: tuple[str, ...] = ()
    temporal_mode: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic_terms": list(self.topic_terms),
            "target_entities": list(self.target_entities),
            "entity_aliases": {k: list(v) for k, v in self.entity_aliases.items()},
            "technical_identifiers": list(self.technical_identifiers),
            "geographic_scope": list(self.geographic_scope),
            "financial_requirement": self.financial_requirement,
            "temporal_requirement": self.temporal_requirement,
            "temporal_tokens": list(self.temporal_tokens),
            "policy_requirement": self.policy_requirement,
            "multi_part_aspects": list(self.multi_part_aspects),
            "general_guidance_query": self.general_guidance_query,
            "requested_attributes": list(self.requested_attributes),
            "schedule_requirements": list(self.schedule_requirements),
            "temporal_mode": self.temporal_mode,
            "requirements": [r.to_dict() for r in self.requirements],
        }


@dataclass(frozen=True, slots=True)
class RequirementAssessment:
    """Assessment of one extracted requirement against final retained context."""

    dimension: str
    requirement: str
    mandatory: bool
    status: str  # "covered" | "broader_applicable" | "partial" | "scope_mismatch" | "uncertain" | "missing" | "conflicting"
    reason: str
    supporting_evidence_ids: tuple[str, ...] = ()
    supporting_chunk_ids: tuple[str, ...] = ()
    background_evidence_ids: tuple[str, ...] = ()
    background_chunk_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "dimension": self.dimension,
            "requirement": self.requirement,
            "mandatory": self.mandatory,
            "status": self.status,
            "reason": self.reason,
            "supporting_evidence_ids": list(self.supporting_evidence_ids),
            "supporting_chunk_ids": list(self.supporting_chunk_ids),
            "background_evidence_ids": list(self.background_evidence_ids),
            "background_chunk_ids": list(self.background_chunk_ids),
        }


@dataclass(frozen=True, slots=True)
class EvidenceCoverageAssessment:
    """Post-context applicability and evidence-sufficiency assessment (R1.3)."""

    contract_version: str
    coverage_status: str
    recommended_retrieval_status: str
    evidence_basis: str
    applicability_summary: str
    query_requirements: QueryRequirements
    requirement_assessments: tuple[RequirementAssessment, ...]
    applicable_evidence_ids: tuple[str, ...]
    applicable_chunk_ids: tuple[str, ...]
    background_evidence_ids: tuple[str, ...]
    background_chunk_ids: tuple[str, ...]
    missing_requirements: tuple[str, ...]
    omitted_evidence_impact: dict[str, Any]
    potential_conflict_detected: bool
    ambiguity_preserved: bool
    component_degraded: bool
    diagnostic_reasons: tuple[str, ...]
    warnings: tuple[str, ...]
    epistemic_limitations: tuple[str, ...]
    retrieval_execution_status: str = "completed"
    conclusion_readiness: str = "insufficient_do_not_conclude"
    global_applicability_semantics: str = (
        "union_of_records_supporting_at_least_one_requirement_verify_requirement_assessments"
    )
    evidence_role_map: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "contract_version": self.contract_version,
            "coverage_status": self.coverage_status,
            "recommended_retrieval_status": self.recommended_retrieval_status,
            "retrieval_execution_status": self.retrieval_execution_status,
            "conclusion_readiness": self.conclusion_readiness,
            "global_applicability_semantics": self.global_applicability_semantics,
            "evidence_basis": self.evidence_basis,
            "applicability_summary": self.applicability_summary,
            "query_requirements": self.query_requirements.to_dict(),
            "requirement_assessments": [r.to_dict() for r in self.requirement_assessments],
            "applicable_evidence_ids": list(self.applicable_evidence_ids),
            "applicable_chunk_ids": list(self.applicable_chunk_ids),
            "background_evidence_ids": list(self.background_evidence_ids),
            "background_chunk_ids": list(self.background_chunk_ids),
            "evidence_role_map": {k: dict(v) for k, v in self.evidence_role_map.items()},
            "missing_requirements": list(self.missing_requirements),
            "omitted_evidence_impact": dict(self.omitted_evidence_impact),
            "potential_conflict_detected": self.potential_conflict_detected,
            "ambiguity_preserved": self.ambiguity_preserved,
            "component_degraded": self.component_degraded,
            "diagnostic_reasons": list(self.diagnostic_reasons),
            "epistemic_limitations": list(self.epistemic_limitations),
        }


def extract_query_requirements(query: QueryAnalysis) -> QueryRequirements:
    """Extract deterministic information requirements without query-specific hardcoding."""
    raw = query.original_query or ""
    tokens_lower = set(re.findall(r"[a-z0-9]+", query.normalized_query or ""))
    reqs: list[QueryRequirement] = []

    # 1. Geographic scope (only when explicitly requested)
    geo_list: list[str] = []
    entity_aliases: dict[str, tuple[str, ...]] = {}
    resolved_target_names: list[str] = []
    resolved_label_by_name: dict[str, str] = {}

    for ent in query.resolved_entities:
        label = str(ent.get("label") or "")
        name = str(ent.get("name") or "").strip()
        matched_phrase = str(ent.get("matched_phrase") or "").strip()
        aliases: list[str] = []
        if name:
            for v in sorted(_surface_variants(name.lower())):
                if v not in aliases:
                    aliases.append(v)
        if matched_phrase:
            for v in sorted(_surface_variants(matched_phrase.lower())):
                if v not in aliases:
                    aliases.append(v)
        if name:
            key = name.lower()
            entity_aliases[key] = tuple(aliases) or (key,)
            resolved_label_by_name[key] = label
            if label == "Zone":
                if key not in geo_list:
                    geo_list.append(key)
            else:
                if key not in resolved_target_names:
                    resolved_target_names.append(key)

    # First check: "<City> <AssetName> <canal|river...>" right after preposition, e.g. "for Kochi Perandoor canal"
    named_assets: list[str] = []
    title_asset_spans: list[tuple[int, int]] = []
    prep_two_cap = re.finditer(
        r"\b(?:in|for|at|across|within)\s+([A-Z][a-z]{2,20})\s+([A-Z][A-Za-z0-9]{1,20})\s+"
        r"(canal|channel|river|drain|drains|drainage|pump|station|bridge|corridor|project|scheme)\b",
        raw,
    )
    for m in prep_two_cap:
        place_tok, asset_head, asset_tail = m.group(1), m.group(2), m.group(3)
        if place_tok not in _NON_GEO_CAP_WORDS and place_tok.lower() not in geo_list:
            geo_list.append(place_tok.lower())
        asset_phrase = f"{asset_head} {asset_tail}".lower()
        if asset_phrase not in named_assets:
            named_assets.append(asset_phrase)

    tech_ids = tuple(dict.fromkeys(_TECH_ID_PATTERN.findall(raw)))
    tech_ids_lower = {t.lower() for t in tech_ids}
    for phrase, m_start, m_end in _extract_named_asset_matches(raw):
        words = phrase.split()
        while words and (
            words[0] in _NON_GEO_CAP_WORDS
            or words[0].lower() in geo_list
            or words[0].lower() in tech_ids_lower
        ):
            words = words[1:]
        if len(words) >= 2:
            asset_low = " ".join(words).lower()
            covered_by_specific = any(
                existing == asset_low or existing.startswith(asset_low + " ")
                for existing in (*resolved_target_names, *named_assets)
            )
            if not covered_by_specific:
                named_assets = [
                    existing
                    for existing in named_assets
                    if not asset_low.startswith(existing + " ")
                ]
                named_assets.append(asset_low)
            title_asset_spans.append((m_start, m_end))

    existing_geo_aliases = {al.lower() for g in geo_list for al in entity_aliases.get(g, (g,))}

    def _add_geo_candidate(place_low: str) -> None:
        if not place_low or place_low in existing_geo_aliases or place_low in resolved_target_names or place_low in named_assets:
            return
        if any(existing == place_low or existing.startswith(place_low + " ") for existing in geo_list):
            return
        geo_list[:] = [existing for existing in geo_list if not place_low.startswith(existing + " ")]
        geo_list.append(place_low)
        existing_geo_aliases.add(place_low)

    # Capture explicit geographic places even when absent from graph catalog
    for match in _GEO_PREP_PATTERN.finditer(raw):
        cand, c_start, c_end = _trim_trailing_stop_words(match.group(1), match.start(1), match.end(1))
        if not cand:
            continue
        if any(c_start >= s_start and c_end <= s_end for s_start, s_end in title_asset_spans):
            continue
        head = cand.split()[0]
        if head in _NON_GEO_CAP_WORDS:
            continue
        tail_words = raw[c_end:].lstrip().lower()
        if cand.lower() in {t.lower() for t in resolved_target_names} or cand.lower() in named_assets or cand.lower() in existing_geo_aliases:
            continue
        if any(tail_words.startswith(suffix) for suffix in ("canal", "river", "drain", "project", "scheme", "pump")):
            parts = cand.split()
            if parts[0].lower() not in geo_list and parts[0].lower() not in existing_geo_aliases:
                _add_geo_candidate(parts[0].lower())
            continue
        parts = cand.split()
        place = parts[0] if len(parts) == 2 and parts[1] not in {"A", "B", "C", "D"} and any(
            tail_words.startswith(suffix) for suffix in ("canal", "river", "drain", "project", "scheme", "pump")
        ) else cand
        place_low = place.lower()
        if not any(place_low == na or na.startswith(place_low + " ") for na in named_assets):
            _add_geo_candidate(place_low)

    for match in _GEO_SUFFIX_PATTERN.finditer(raw):
        full_phrase, c_start, c_end = _trim_trailing_stop_words(match.group(0), match.start(0), match.end(0))
        if any(c_start >= s_start and c_end <= s_end for s_start, s_end in title_asset_spans):
            continue
        toks = full_phrase.split()
        if not toks:
            continue
        keep_full = any(
            w.lower() in {"harbor", "harbour", "city", "district", "lagoon", "zone", "sector", "ward", "basin", "port", "region"}
            for w in toks
        )
        place = full_phrase if keep_full else match.group(1).strip()
        head = place.split()[0]
        if head not in _NON_GEO_CAP_WORDS:
            _add_geo_candidate(place.lower())

    if geo_list:
        for match in re.finditer(r"\b(?:and|vs\.?|versus)\s+([A-Z][a-z]{2,20})\b", raw):
            place = match.group(1).strip()
            if place not in _NON_GEO_CAP_WORDS:
                place_low = place.lower()
                if (
                    place_low not in geo_list
                    and place_low not in existing_geo_aliases
                    and place_low not in resolved_target_names
                    and place_low not in named_assets
                ):
                    geo_list.append(place_low)
                    existing_geo_aliases.add(place_low)

    target_entities = tuple(dict.fromkeys([*resolved_target_names, *named_assets, *(t.lower() for t in tech_ids)]))
    for g in geo_list:
        entity_aliases.setdefault(g, (g,))
    for t in target_entities:
        entity_aliases.setdefault(t, tuple(sorted(_surface_variants(t))) or (t,))

    # 2. Financial scope
    fin_req: str | None = None
    if tokens_lower & _FIN_TRIGGER_WORDS:
        if tokens_lower & _FIN_APPROVAL_QUERY_WORDS:
            fin_req = "approved_allocation"
        elif tokens_lower & _FIN_ESTIMATE_WORDS:
            fin_req = "project_estimate"
        elif tokens_lower & _FIN_PROPOSED_WORDS:
            fin_req = "proposed_allocation"
        elif tokens_lower & _FIN_EXPENDITURE_WORDS:
            fin_req = "actual_expenditure"
        else:
            fin_req = "general_financial"

    # 3. Temporal scope
    fy_tokens, year_tokens = _extract_temporal_tokens(raw)
    explicit_temporal_tokens = tuple(sorted(fy_tokens or year_tokens))
    temporal_req: str | None = None
    if fy_tokens or year_tokens:
        temporal_req = "explicit_period"
    elif _TEMPORAL_CURRENT_PATTERN.search(raw):
        temporal_req = "current_status"

    # 4. Policy scope
    policy_req: str | None = None
    if tokens_lower & _POLICY_TRIGGER_WORDS:
        if (tokens_lower & _FIN_APPROVAL_QUERY_WORDS) or fin_req == "approved_allocation" or (
            re.search(r"\bhas\b.+\bapproved\b", raw, re.IGNORECASE)
        ):
            policy_req = "policy_and_approval"
        else:
            policy_req = "policy_guidance"

    # 5. Requested factual attributes, schedules/timelines, and temporal observation mode
    requested_attrs: list[str] = []
    if _RAINFALL_QUERY_PATTERN.search(raw):
        requested_attrs.append("rainfall_amount")
    if _DISCHARGE_QUERY_PATTERN.search(raw):
        requested_attrs.append("discharge_capacity")
    if _DIMENSIONS_QUERY_PATTERN.search(raw):
        requested_attrs.append("dimensions")
    if _SHELTER_CAP_QUERY_PATTERN.search(raw):
        requested_attrs.append("shelter_capacity")
    if _PERCENTAGE_QUERY_PATTERN.search(raw):
        requested_attrs.append("percentage_share")

    schedule_reqs: list[str] = []
    if _MAINT_SCHED_QUERY_PATTERN.search(raw):
        schedule_reqs.append("maintenance_schedule")
    if _IMPL_TIMELINE_QUERY_PATTERN.search(raw):
        schedule_reqs.append("implementation_timeline")
    if _IMPL_RECORDED_QUERY_PATTERN.search(raw):
        schedule_reqs.append("recorded_implementation_date")

    temporal_mode: str | None = None
    if _HISTORICAL_MODE_QUERY_PATTERN.search(raw):
        temporal_mode = "historical_observation"

    # 6. Multi-part aspects
    aspects: list[str] = []
    if (tokens_lower & _INFRA_CONDITION_WORDS) and (
        "condition" in tokens_lower or "status" in tokens_lower or "blocked" in tokens_lower or "damage" in tokens_lower
    ):
        aspects.append("infrastructure_condition")
    if tokens_lower & _RISK_WORDS and ("risk" in tokens_lower or "hazard" in tokens_lower or "vulnerable" in tokens_lower or "severity" in tokens_lower):
        aspects.append("flood_risk")
    if fin_req is not None:
        aspects.append("financial_scope")
    if policy_req is not None:
        aspects.append("policy_scope")
    if tokens_lower & _MITIGATION_WORDS:
        aspects.append("mitigation_preparedness")
    aspects.extend(requested_attrs)
    aspects.extend(schedule_reqs)
    if temporal_mode is not None:
        aspects.append(temporal_mode)

    is_general_guidance = (
        not geo_list
        and not tech_ids
        and not named_assets
        and fin_req is None
        and temporal_req is None
        and not requested_attrs
        and not schedule_reqs
        and temporal_mode is None
    )

    # Assemble individual requirement objects
    reqs.append(
        QueryRequirement(
            dimension="topic",
            value=" ".join(query.keywords[:8]) or (query.normalized_query or ""),
            mandatory=True,
            source="explicit_user_query",
        )
    )
    for g in geo_list:
        reqs.append(
            QueryRequirement(
                dimension="geographic_scope",
                value=g,
                mandatory=True,
                source="entity_resolver" if g in {e.get("name", "").lower() for e in query.resolved_entities} else "deterministic_pattern",
                aliases=entity_aliases.get(g, (g,)),
            )
        )
    for tid in tech_ids:
        reqs.append(
            QueryRequirement(
                dimension="technical_identifier",
                value=tid.lower(),
                mandatory=True,
                source="deterministic_pattern",
                aliases=(tid.lower(),),
            )
        )
    for ent_name in target_entities:
        if ent_name in geo_list or ent_name in {t.lower() for t in tech_ids}:
            continue
        # Only mandate named entities/phrases that weren't generic catalog concepts when policy/general unless specifically requested
        reqs.append(
            QueryRequirement(
                dimension="target_entity",
                value=ent_name,
                mandatory=True,
                source="entity_resolver" if ent_name in resolved_target_names else "deterministic_pattern",
                aliases=entity_aliases.get(ent_name, (ent_name,)),
            )
        )
    if fin_req is not None:
        reqs.append(
            QueryRequirement(
                dimension="financial_scope",
                value=fin_req,
                mandatory=True,
                source="deterministic_pattern",
            )
        )
    if temporal_req is not None:
        reqs.append(
            QueryRequirement(
                dimension="temporal_scope",
                value=",".join(explicit_temporal_tokens) if explicit_temporal_tokens else "current_status",
                mandatory=True,
                source="deterministic_pattern",
            )
        )
    if policy_req is not None:
        reqs.append(
            QueryRequirement(
                dimension="policy_scope",
                value=policy_req,
                mandatory=True,
                source="deterministic_pattern",
            )
        )
    for attr_name in requested_attrs:
        reqs.append(
            QueryRequirement(
                dimension="factual_attribute",
                value=attr_name,
                mandatory=True,
                source="deterministic_pattern",
            )
        )
    for sched_name in schedule_reqs:
        reqs.append(
            QueryRequirement(
                dimension="schedule_scope",
                value=sched_name,
                mandatory=True,
                source="deterministic_pattern",
            )
        )
    if temporal_mode is not None:
        reqs.append(
            QueryRequirement(
                dimension="temporal_mode",
                value=temporal_mode,
                mandatory=True,
                source="deterministic_pattern",
            )
        )

    return QueryRequirements(
        topic_terms=tuple(query.keywords),
        target_entities=target_entities,
        entity_aliases=entity_aliases,
        technical_identifiers=tech_ids,
        geographic_scope=tuple(geo_list),
        financial_requirement=fin_req,
        temporal_requirement=temporal_req,
        temporal_tokens=explicit_temporal_tokens,
        policy_requirement=policy_req,
        multi_part_aspects=tuple(dict.fromkeys(aspects)),
        general_guidance_query=is_general_guidance,
        requirements=tuple(reqs),
        requested_attributes=tuple(requested_attrs),
        schedule_requirements=tuple(schedule_reqs),
        temporal_mode=temporal_mode,
    )


def _source_jurisdictions_for_chunk(
    chunk: RetrievedChunk,
    sources_by_id: Mapping[str, Mapping[str, Any]],
) -> set[str]:
    src = sources_by_id.get(chunk.document_id) or {}
    out: set[str] = set()
    for field_name in ("jurisdiction", "source_origin", "title", "source_title"):
        val = src.get(field_name)
        if isinstance(val, str) and val.strip():
            out.add(val.strip().lower())
    if chunk.source_title:
        out.add(chunk.source_title.strip().lower())
    if chunk.source_origin:
        out.add(chunk.source_origin.strip().lower())
    return out


def _detect_explicit_other_places(text: str, requested_places: set[str], entity_aliases: Mapping[str, tuple[str, ...]]) -> set[str]:
    req_all = set(requested_places)
    for rp in requested_places:
        req_all.update(entity_aliases.get(rp, ()))
    asset_spans = [(s, e) for _, s, e in _extract_named_asset_matches(text)]
    found: set[str] = set()
    for m in _GEO_PREP_PATTERN.finditer(text):
        p, m_start, m_end = _trim_trailing_stop_words(m.group(1), m.start(1), m.end(1))
        if not p or any(m_start >= s and m_end <= e for s, e in asset_spans):
            continue
        head = p.split()[0]
        if head in _NON_GEO_CAP_WORDS:
            continue
        p_low = p.lower()
        if p_low not in req_all and not any(alias == p_low or (len(alias) > 3 and alias in p_low) for alias in req_all):
            found.add(p_low)
    for m in _GEO_SUFFIX_PATTERN.finditer(text):
        full_phrase, m_start, m_end = _trim_trailing_stop_words(m.group(0), m.start(0), m.end(0))
        if not full_phrase or any(m_start >= s and m_end <= e for s, e in asset_spans):
            continue
        toks = full_phrase.split()
        keep_full = any(
            w.lower() in {"harbor", "harbour", "city", "district", "lagoon", "zone", "sector", "ward", "basin", "port", "region"}
            for w in toks
        )
        p = full_phrase if keep_full else m.group(1).strip()
        if p.split()[0] not in _NON_GEO_CAP_WORDS:
            p_low = p.lower()
            if p_low not in req_all and not any(alias == p_low or (len(alias) > 3 and alias in p_low) for alias in req_all):
                found.add(p_low)
    return found


def _clause_satisfies_attribute(attr: str, clause: str) -> bool:
    """Return True only when ``clause`` establishes a substantive fact/measurement for ``attr``."""
    if attr == "rainfall_amount":
        return bool(_RAINFALL_EVIDENCE_UNIT_PATTERN.search(clause) and _RAINFALL_CONTEXT_PATTERN.search(clause))
    if attr == "discharge_capacity":
        return bool(_DISCHARGE_UNIT_PATTERN.search(clause))
    if attr == "dimensions":
        return bool(_DIMENSION_UNIT_PATTERN.search(clause) and _DIMENSION_NOUN_PATTERN.search(clause))
    if attr == "shelter_capacity":
        return bool(_SHELTER_TERM_PATTERN.search(clause) and _SHELTER_CAP_EVIDENCE_PATTERN.search(clause))
    if attr == "percentage_share":
        return bool(_PERCENTAGE_EVIDENCE_PATTERN.search(clause))
    return False


def _clause_schedule_status(sched: str, clause: str) -> str | None:
    """Return ``'covered'`` or ``'partial'`` if ``clause`` addresses ``sched``, else ``None``."""
    if sched == "maintenance_schedule":
        if _MAINT_TERM_PATTERN.search(clause) and (
            _SCHEDULE_CADENCE_PATTERN.search(clause) or _TIMELINE_MILESTONE_PATTERN.search(clause)
        ):
            return "covered"
        return None
    if sched == "implementation_timeline":
        if _IMPL_TERM_PATTERN.search(clause) and _TIMELINE_MILESTONE_PATTERN.search(clause):
            return "covered"
        return None
    if sched == "recorded_implementation_date":
        has_date = bool(_TIMELINE_MILESTONE_PATTERN.search(clause) or _YEAR_PATTERN.search(clause))
        if not has_date:
            return None
        if _PROPOSED_DEADLINE_PATTERN.search(clause):
            return "partial"
        if _RECORDED_IMPL_VERB_PATTERN.search(clause):
            return "covered"
        return None
    return None


def assess_evidence_coverage(
    query: QueryAnalysis,
    *,
    chunks: Sequence[RetrievedChunk],
    entities: Sequence[Mapping[str, Any]],
    claims: Sequence[Mapping[str, Any]],
    evidence: Sequence[Mapping[str, Any]],
    sources: Sequence[Mapping[str, Any]],
    context_metadata: Mapping[str, Any],
    component_statuses: Mapping[str, str],
    vector_threshold: float = 0.62,
    had_retriever_errors: bool = False,
    all_db_failed: bool = False,
) -> EvidenceCoverageAssessment:
    """
    Evaluate contextual applicability and evidence coverage using ONLY the
    final retained context after R1.1 deduplication/quarantine/budget limits.
    """
    qreq = extract_query_requirements(query)
    reasons: list[str] = []
    warnings: list[str] = []

    epistemic_limits = (
        "Deterministic applicability checks evaluate surface entities, source metadata, and bounded linguistic patterns; they do not establish semantic entailment, legal compliance, or factual truth.",
        "Retrieval ranking and normalized scores remain heuristic ranking signals, not calibrated probabilities.",
    )

    degraded_comps = [
        k
        for k, v in component_statuses.items()
        if v in ("database_unavailable", "unavailable", "degraded") and k != "query_analyzer"
    ]
    component_degraded = bool(degraded_comps) or had_retriever_errors

    omitted_ids = {str(x) for x in (context_metadata.get("omitted_evidence_ids") or ()) if x}
    quarantined_ids = {str(x) for x in (context_metadata.get("conflicting_evidence_ids") or ()) if x}
    quarantined_chunk_ids = {str(x) for x in (context_metadata.get("quarantined_chunk_ids") or ()) if x}
    if quarantined_chunk_ids:
        chunks = [c for c in chunks if c.chunk_id not in quarantined_chunk_ids]
        evidence = [ev for ev in evidence if str(ev.get("chunk_id") or "") not in quarantined_chunk_ids]
    evidence_truncated = bool(context_metadata.get("evidence_truncated"))
    omitted_impact = {
        "omitted_evidence_count": int(context_metadata.get("omitted_evidence_count") or len(omitted_ids)),
        "omitted_evidence_ids": sorted(omitted_ids),
        "conflicting_evidence_ids": sorted(quarantined_ids),
        "quarantined_chunk_ids": sorted(quarantined_chunk_ids),
        "evidence_truncated": evidence_truncated,
        "truncation_reasons": list(context_metadata.get("truncation_reasons") or []),
    }

    # Blank or all-DB-down or empty-retrieval short circuits
    if not (query.original_query or "").strip():
        return EvidenceCoverageAssessment(
            contract_version=APPLICABILITY_CONTRACT_VERSION,
            coverage_status="empty_query",
            recommended_retrieval_status="no_relevant_context",
            retrieval_execution_status="rejected_empty",
            conclusion_readiness="insufficient_do_not_conclude",
            evidence_basis="none",
            applicability_summary="Empty query rejected cleanly before retrieval.",
            query_requirements=qreq,
            requirement_assessments=(),
            applicable_evidence_ids=(),
            applicable_chunk_ids=(),
            background_evidence_ids=(),
            background_chunk_ids=(),
            missing_requirements=(),
            omitted_evidence_impact=omitted_impact,
            potential_conflict_detected=False,
            ambiguity_preserved=False,
            component_degraded=False,
            diagnostic_reasons=("empty_query",),
            warnings=(),
            epistemic_limitations=epistemic_limits,
        )

    if all_db_failed:
        return EvidenceCoverageAssessment(
            contract_version=APPLICABILITY_CONTRACT_VERSION,
            coverage_status="unavailable_database",
            recommended_retrieval_status="database_unavailable",
            retrieval_execution_status="failed",
            conclusion_readiness="service_degraded_do_not_conclude",
            evidence_basis="none",
            applicability_summary="Database unavailable across active retrieval channels; evidence absence cannot be inferred.",
            query_requirements=qreq,
            requirement_assessments=(),
            applicable_evidence_ids=(),
            applicable_chunk_ids=(),
            background_evidence_ids=(),
            background_chunk_ids=(),
            missing_requirements=tuple(f"{r.dimension}:{r.value}" for r in qreq.requirements if r.mandatory),
            omitted_evidence_impact=omitted_impact,
            potential_conflict_detected=False,
            ambiguity_preserved=bool(query.ambiguous_entities),
            component_degraded=True,
            diagnostic_reasons=("database_unavailable",),
            warnings=(),
            epistemic_limitations=epistemic_limits,
        )

    if not chunks:
        if component_degraded:
            return EvidenceCoverageAssessment(
                contract_version=APPLICABILITY_CONTRACT_VERSION,
                coverage_status="degraded_no_candidates",
                recommended_retrieval_status="retrieval_component_unavailable",
                retrieval_execution_status="degraded",
                conclusion_readiness="service_degraded_do_not_conclude",
                evidence_basis="none",
                applicability_summary="One or more retrieval components were unavailable and remaining channels returned no candidates.",
                query_requirements=qreq,
                requirement_assessments=(),
                applicable_evidence_ids=(),
                applicable_chunk_ids=(),
                background_evidence_ids=(),
                background_chunk_ids=(),
                missing_requirements=tuple(f"{r.dimension}:{r.value}" for r in qreq.requirements if r.mandatory),
                omitted_evidence_impact=omitted_impact,
                potential_conflict_detected=False,
                ambiguity_preserved=bool(query.ambiguous_entities),
                component_degraded=True,
                diagnostic_reasons=("retrieval_component_unavailable", "no_candidates_retrieved"),
                warnings=("Cannot infer absence of evidence while retrieval components are degraded.",),
                epistemic_limitations=epistemic_limits,
            )
        return EvidenceCoverageAssessment(
            contract_version=APPLICABILITY_CONTRACT_VERSION,
            coverage_status="no_relevant_candidates",
            recommended_retrieval_status="no_relevant_context",
            retrieval_execution_status="completed",
            conclusion_readiness="insufficient_do_not_conclude",
            evidence_basis="none",
            applicability_summary="Active retrieval channels completed cleanly with zero candidates above configured thresholds.",
            query_requirements=qreq,
            requirement_assessments=(),
            applicable_evidence_ids=(),
            applicable_chunk_ids=(),
            background_evidence_ids=(),
            background_chunk_ids=(),
            missing_requirements=tuple(f"{r.dimension}:{r.value}" for r in qreq.requirements if r.mandatory),
            omitted_evidence_impact=omitted_impact,
            potential_conflict_detected=False,
            ambiguity_preserved=bool(query.ambiguous_entities),
            component_degraded=False,
            diagnostic_reasons=tuple(
                d for d in (
                    "no_candidates_above_threshold",
                    "evidence_identity_conflict_quarantined" if (quarantined_ids or quarantined_chunk_ids) else "",
                ) if d
            ),
            warnings=(),
            epistemic_limitations=epistemic_limits,
        )

    # Filter strictly to retained, non-omitted, non-quarantined evidence & claims (R22-R06)
    clean_evidence = [
        ev
        for ev in evidence
        if str(ev.get("id") or "") not in omitted_ids and str(ev.get("id") or "") not in quarantined_ids
    ]
    clean_ev_ids = {str(ev.get("id") or "") for ev in clean_evidence if ev.get("id")}
    clean_claims: list[Mapping[str, Any]] = []
    for cl in claims:
        cl_id = str(cl.get("id") or "")
        if "evidence_ids" in cl and isinstance(cl.get("evidence_ids"), (list, tuple)):
            surv_eids = [str(eid) for eid in cl.get("evidence_ids", ()) if str(eid) in clean_ev_ids]
            if not surv_eids:
                continue
        elif "evidence_links" in cl and isinstance(cl.get("evidence_links"), (list, tuple)):
            surv_eids = [
                str(lnk.get("evidence_id") or "")
                for lnk in cl.get("evidence_links", ())
                if isinstance(lnk, Mapping) and str(lnk.get("evidence_id") or "") in clean_ev_ids
            ]
            if not surv_eids:
                continue
        elif cl_id and omitted_ids | quarantined_ids:
            # Check whether this claim had any direct links exclusively in removed/quarantined evidence
            has_retained_ev = any(
                str(ev.get("claim_id") or "") == cl_id or cl_id in [str(x) for x in (ev.get("claim_ids") or ())]
                for ev in clean_evidence
            )
            had_removed_ev = any(
                str(ev.get("id") or "") in (omitted_ids | quarantined_ids)
                and (str(ev.get("claim_id") or "") == cl_id or cl_id in [str(x) for x in (ev.get("claim_ids") or ())])
                for ev in evidence
            )
            if had_removed_ev and not has_retained_ev:
                continue
        clean_claims.append(cl)

    sources_by_id = {str(s.get("id")): s for s in sources if s.get("id")}
    chunks_by_id = {c.chunk_id: c for c in chunks}
    claims_by_id = {str(cl.get("id")): cl for cl in clean_claims if cl.get("id")}

    # Determine evidence basis honestly (never reject text-only chunks lacking Claims)
    if clean_evidence and clean_claims:
        evidence_basis = "structured_claims_and_text"
    elif chunks:
        evidence_basis = "chunk_text_only"
    else:
        evidence_basis = "none"

    if quarantined_ids or quarantined_chunk_ids:
        reasons.append("evidence_identity_conflict_quarantined")
    if evidence_truncated and (omitted_ids or int(context_metadata.get("claims_omitted_count") or 0) > 0):
        reasons.append("evidence_omitted_under_context_limits")

    def _link_stance_for_pair(ev_obj: Mapping[str, Any], claim_obj: Mapping[str, Any] | None) -> str:
        ev_id_s = str(ev_obj.get("id") or "")
        cl_id_s = str(claim_obj.get("id") or "") if claim_obj is not None else ""
        if claim_obj is not None:
            for lnk in (claim_obj.get("evidence_links") or ()):
                if isinstance(lnk, Mapping) and str(lnk.get("evidence_id") or "") == ev_id_s:
                    pol_s = str(lnk.get("polarity") or "").strip().lower()
                    if pol_s in ("supports", "contradicts", "uncertain", "missing"):
                        return pol_s
                    if lnk.get("supports") is True:
                        return "supports"
                    if lnk.get("supports") is False:
                        return "contradicts"
            ep_map = claim_obj.get("evidence_polarities")
            if isinstance(ep_map, Mapping) and ev_id_s in ep_map:
                pol_s = str(ep_map[ev_id_s] or "").strip().lower()
                if pol_s in ("supports", "contradicts", "uncertain", "missing"):
                    return pol_s
        cp_map = ev_obj.get("claim_polarities")
        if isinstance(cp_map, Mapping) and cl_id_s and cl_id_s in cp_map:
            pol_s = str(cp_map[cl_id_s] or "").strip().lower()
            if pol_s in ("supports", "contradicts", "uncertain", "missing"):
                return pol_s
        if ev_obj.get("supports") is True:
            return "supports"
        if ev_obj.get("supports") is False:
            return "contradicts"
        pol_top = str(ev_obj.get("polarity") or "").strip().lower()
        return pol_top if pol_top in ("uncertain", "missing") else "missing"

    # Build text analysis units: each unit ties a chunk_id, optional evidence_id, combined text, and source metadata
    analysis_units: list[dict[str, Any]] = []
    seen_unit_chunks: set[str] = set()
    for ev in clean_evidence:
        ev_id = str(ev.get("id") or "")
        cid = str(ev.get("chunk_id") or "")
        chk = chunks_by_id.get(cid)
        raw_cl_refs = ev.get("claim_ids") or ([ev.get("claim_id")] if ev.get("claim_id") else [])
        cl_refs = [cref for cref in raw_cl_refs if str(cref) in claims_by_id]
        # Never concatenate contradicted claim statements as affirmative text
        cl_texts = [
            str(claims_by_id[cref].get("statement") or "")
            for cref in cl_refs
            if _link_stance_for_pair(ev, claims_by_id[cref]) != "contradicts"
        ]
        unit_text = " . ".join(
            part for part in (str(ev.get("text") or ""), *cl_texts, chk.text if chk else "") if part
        )
        seen_unit_chunks.add(cid)
        analysis_units.append(
            {
                "kind": "evidence",
                "evidence_id": ev_id,
                "chunk_id": cid,
                "chunk": chk,
                "text": unit_text,
                "text_lower": unit_text.lower(),
                "ev_text_lower": str(ev.get("text") or "").lower(),
                "supports": ev.get("supports"),
                "claim_ids": tuple(str(x) for x in cl_refs if x),
                "source_meta": sources_by_id.get(chk.document_id if chk else str(ev.get("document_id") or ""), {}),
            }
        )

    for chk in chunks:
        if chk.chunk_id not in seen_unit_chunks:
            analysis_units.append(
                {
                    "kind": "chunk_text",
                    "evidence_id": None,
                    "chunk_id": chk.chunk_id,
                    "chunk": chk,
                    "text": chk.text,
                    "text_lower": chk.text.lower(),
                    "ev_text_lower": chk.text.lower(),
                    "supports": None,
                    "claim_ids": (),
                    "source_meta": sources_by_id.get(chk.document_id, {}),
                }
            )

    retained_text_all = "\n".join(u["text"] for u in analysis_units)
    retained_text_lower = retained_text_all.lower()
    entity_id_to_names: dict[str, set[str]] = {}
    for ent_rec in (*entities, *query.resolved_entities):
        eid_r = str(ent_rec.get("id") or ent_rec.get("entity_id") or "").strip()
        nm_r = str(ent_rec.get("name") or ent_rec.get("title") or "").strip().lower()
        if eid_r and nm_r:
            entity_id_to_names.setdefault(eid_r, set()).update(_surface_variants(nm_r))
            entity_id_to_names[eid_r].add(nm_r)

    def _unit_matches_entity_aliases(unit: Mapping[str, Any], aliases_seq: Sequence[str]) -> bool:
        if any(_token_matches_phrase(al, unit["text_lower"]) for al in aliases_seq):
            return True
        chk_u = unit.get("chunk")
        if chk_u is not None:
            alias_set = {al.lower() for al in aliases_seq}
            for eid_c in getattr(chk_u, "entity_ids", ()) or ():
                if entity_id_to_names.get(str(eid_c), set()) & alias_set:
                    return True
        return False

    # If all linked evidence was quarantined and no clean chunks/text cover requirements, flag conflict
    if quarantined_ids and not clean_evidence and claims:
        warnings.append(
            "All Evidence records associated with retained claims were quarantined due to identity conflicts."
        )

    # Check claim-specific and query-relevant contradiction & uncertain polarity (R22-R05)
    def _claim_text_for_relevance(cl_obj: Mapping[str, Any], clean_eids_for_cl: list[str]) -> str:
        parts = [str(cl_obj.get("statement") or "")]
        clean_map = {str(e.get("id") or ""): e for e in clean_evidence if e.get("id")}
        for eid_c in clean_eids_for_cl:
            e_obj = clean_map.get(eid_c)
            if e_obj is not None:
                parts.append(str(e_obj.get("text") or ""))
        return " ".join(parts).lower()

    def _is_text_query_relevant(txt_low: str) -> bool:
        focus_targets = [
            t.lower() for t in (qreq.target_entities or ()) if t
        ] + [e.lower() for e in (query.entities or ()) if e]
        focus_geos = [g.lower() for g in (qreq.geographic_scope or ()) if g]
        focus_kws = [
            k.lower()
            for k in (query.keywords or ())
            if len(k) >= 3 and k.lower() not in {"was", "were", "what", "which", "where", "when", "with", "from", "have", "does", "approved", "funded", "budget"}
        ]
        if not (focus_targets or focus_geos or focus_kws):
            return True
        for ft in focus_targets:
            aliases = qreq.entity_aliases.get(ft, (ft,))
            if any(_token_matches_phrase(al, txt_low) or al in txt_low for al in aliases):
                return True
        if focus_targets:
            # Query named specific entity targets: unrelated claim lacking target entity is background
            return False
        for fg in focus_geos:
            aliases = qreq.entity_aliases.get(fg, (fg,))
            if any(_token_matches_phrase(al, txt_low) or al in txt_low for al in aliases):
                return True
        if any(_token_matches_phrase(kw, txt_low) or kw in txt_low for kw in focus_kws):
            return True
        return False

    potential_conflict = False
    contradiction_only_relevant = False
    uncertain_only_relevant = False
    ambiguous_shared_ids = {
        str(x) for x in (context_metadata.get("shared_evidence_ambiguous_polarity_ids") or ()) if x
    } & clean_ev_ids

    if clean_claims:
        clean_ev_map = {str(e.get("id") or ""): e for e in clean_evidence if e.get("id")}
        relevant_supp_claims: list[tuple[str, set[str], str, str]] = []
        relevant_cont_claims: list[tuple[str, set[str], str, str]] = []
        relevant_uncert_claims: list[str] = []
        background_conflict_claims: list[str] = []

        for cl in clean_claims:
            cid = str(cl.get("id") or "")
            raw_eids = list(cl.get("evidence_ids") or ())
            if not raw_eids and isinstance(cl.get("evidence_links"), (list, tuple)):
                raw_eids = [str(l.get("evidence_id") or "") for l in cl["evidence_links"] if isinstance(l, Mapping)]
            if not raw_eids:
                raw_eids = [
                    str(ev.get("id") or "")
                    for ev in clean_evidence
                    if str(ev.get("claim_id") or "") == cid or cid in [str(x) for x in (ev.get("claim_ids") or ())]
                ]
            surv_eids = [str(x) for x in raw_eids if str(x) in clean_ev_ids]
            if not surv_eids:
                continue

            pols: set[str] = set()
            for eid_s in surv_eids:
                ev_obj = clean_ev_map[eid_s]
                pols.add(_link_stance_for_pair(ev_obj, cl))

            cl_txt_low = _claim_text_for_relevance(cl, surv_eids)
            is_rel = _is_text_query_relevant(cl_txt_low)
            subj_id = str(cl.get("subject_entity_id") or "")

            if "supports" in pols and "contradicts" in pols:
                if is_rel:
                    potential_conflict = True
                    reasons.append("conflicting_evidence_polarity")
                    warnings.append(
                        f"Retained query-relevant claim {cid!r} has both supporting and contradicting evidence; preserved without forced resolution."
                    )
                else:
                    background_conflict_claims.append(cid)
            elif "supports" in pols and is_rel:
                relevant_supp_claims.append((cid, set(surv_eids), subj_id, cl_txt_low))
            elif "contradicts" in pols and is_rel:
                relevant_cont_claims.append((cid, set(surv_eids), subj_id, cl_txt_low))
            elif "contradicts" in pols and not is_rel:
                background_conflict_claims.append(cid)
            elif is_rel and (pols <= {"uncertain", "missing"} or (set(surv_eids) & ambiguous_shared_ids)):
                relevant_uncert_claims.append(cid)

        # Competing query-relevant claims (sharing evidence, sharing subject, or targeting the same asked entity/scope)
        if relevant_supp_claims and relevant_cont_claims:
            competing_found = False
            for s_cid, s_eids, s_subj, s_txt in relevant_supp_claims:
                for c_cid, c_eids, c_subj, c_txt in relevant_cont_claims:
                    if (s_eids & c_eids) or (s_subj and c_subj and s_subj == c_subj):
                        competing_found = True
                        break
                    # Check shared explicit query target entity in both claims
                    if qreq.target_entities and any(
                        _token_matches_phrase(t.lower(), s_txt) and _token_matches_phrase(t.lower(), c_txt)
                        for t in qreq.target_entities
                    ):
                        competing_found = True
                        break
                if competing_found:
                    break
            if competing_found:
                potential_conflict = True
                reasons.append("conflicting_evidence_polarity")
                warnings.append(
                    "Retained query-relevant claims/evidence contain both supporting and contradicting polarities; preserved without forced resolution."
                )

        if relevant_cont_claims and not relevant_supp_claims and not potential_conflict:
            contradiction_only_relevant = True
            reasons.append("contradicting_evidence_only")
            warnings.append(
                "Query-relevant retained claims contain only contradicting evidence without affirmative support."
            )

        if (relevant_uncert_claims or ambiguous_shared_ids) and not relevant_supp_claims and not potential_conflict and not contradiction_only_relevant:
            uncertain_only_relevant = True
            reasons.append("uncertain_or_missing_evidence_polarity")
            warnings.append(
                "Query-relevant evidence carries uncertain, missing, or malformed polarity and cannot support an affirmative conclusion."
            )

        if background_conflict_claims and not potential_conflict:
            warnings.append(
                f"Background claim(s) {sorted(background_conflict_claims)} carry contradicting polarity unrelated to primary query targets."
            )
    else:
        # Legacy claims-free fallback: check query-relevant clean evidence flags only
        rel_supports_flags: set[bool] = set()
        for ev in clean_evidence:
            ev_txt_low = str(ev.get("text") or "").lower()
            if _is_text_query_relevant(ev_txt_low):
                if ev.get("supports") is True:
                    rel_supports_flags.add(True)
                elif ev.get("supports") is False:
                    rel_supports_flags.add(False)
        if True in rel_supports_flags and False in rel_supports_flags:
            potential_conflict = True
            reasons.append("conflicting_evidence_polarity")
            warnings.append(
                "Retained evidence contains both supporting (supports=True) and contradicting (supports=False) records; preserved without forced resolution."
            )

    if qreq.financial_requirement is not None:
        normalized_money: dict[tuple[str, float], set[str]] = {}
        period_scoped_money: dict[str, set[tuple[str, float]]] = {}
        unbound_money: set[tuple[str, float]] = set()
        target_non_geo_check = [e for e in qreq.target_entities if e not in qreq.geographic_scope]
        req_all_targets_check = {t.lower() for t in target_non_geo_check}
        q_fy_chk, q_yrs_chk = (
            _extract_temporal_tokens(query.original_query)
            if qreq.temporal_requirement == "explicit_period"
            else (set(), set())
        )
        has_matching_period_unit = bool(
            qreq.temporal_requirement == "explicit_period"
            and any(
                (q_fy_chk and (q_fy_chk & _extract_temporal_tokens(u2["text"])[0]))
                or (not q_fy_chk and (q_yrs_chk & _extract_temporal_tokens(u2["text"])[1]))
                for u2 in analysis_units
            )
        )

        def _extract_period_spans(seg: str) -> list[tuple[int, int, str]]:
            fy_sp = [
                (pm.start(), pm.end(), _normalize_fy((pm.group(1), pm.group(2))))
                for pm in _FY_PATTERN.finditer(seg)
            ]
            yr_sp = [
                (ym.start(), ym.end(), ym.group(1))
                for ym in _YEAR_PATTERN.finditer(seg)
                if not any(ym.start() >= fs and ym.end() <= fe for fs, fe, _ in fy_sp)
                and not (ym.start() > 0 and seg[ym.start() - 1] in ("-", "/"))
            ]
            return sorted([*fy_sp, *yr_sp], key=lambda x: x[0])

        def _extract_amt_cats(seg: str) -> list[tuple[tuple[str, float], str | None]]:
            seg_low = seg.lower()
            matches = list(_CURRENCY_AMOUNT_PATTERN.finditer(seg))
            out_amts: list[tuple[tuple[str, float], str | None]] = []
            for idx_m, m in enumerate(matches):
                norm_amt = _normalize_monetary_match(m)
                if norm_amt is None:
                    continue
                next_start = matches[idx_m + 1].start() if idx_m + 1 < len(matches) else len(seg_low)
                prev_end = matches[idx_m - 1].end() if idx_m > 0 else 0
                after_seg = seg_low[m.end() : min(next_start, m.end() + 35)]
                before_seg = seg_low[max(prev_end, m.start() - 25) : m.start()]
                matched_cat = next(
                    (cat for cat in _DISTINCT_BUDGET_CATEGORIES if _token_matches_phrase(cat, after_seg)),
                    None,
                )
                if matched_cat is None:
                    matched_cat = next(
                        (cat for cat in _DISTINCT_BUDGET_CATEGORIES if _token_matches_phrase(cat, before_seg)),
                        None,
                    )
                out_amts.append((norm_amt, matched_cat))
            return out_amts

        for u in analysis_units:
            for clause in _split_clauses(u["text"]):
                if target_non_geo_check:
                    other_assets = {ph.lower() for ph, _, _ in _extract_named_asset_matches(clause)}
                    if other_assets and not any(
                        any(_asset_names_match(rt, oa) for rt in req_all_targets_check) for oa in other_assets
                    ):
                        continue
                cl_fy, cl_yrs = _extract_temporal_tokens(clause)
                if qreq.temporal_requirement == "explicit_period" and has_matching_period_unit:
                    if (cl_fy or cl_yrs) and not (
                        (q_fy_chk and (q_fy_chk & cl_fy)) or (not q_fy_chk and (q_yrs_chk & cl_yrs))
                    ):
                        continue
                amt_cats_clause = _extract_amt_cats(clause)
                if not amt_cats_clause:
                    continue
                if len(amt_cats_clause) >= 2:
                    cats_present = [c for _, c in amt_cats_clause if c is not None]
                    if len(cats_present) == len(amt_cats_clause) and len(set(cats_present)) == len(amt_cats_clause):
                        # Distinct labeled budget categories (e.g. capital vs maintenance) inside one scoped clause
                        continue
                for norm_amt, _ in amt_cats_clause:
                    normalized_money.setdefault(norm_amt, set()).add(f"{norm_amt[0]} {norm_amt[1]:,.0f}")

                clause_periods = _extract_period_spans(clause)
                if not clause_periods:
                    for norm_amt, _ in amt_cats_clause:
                        unbound_money.add(norm_amt)
                elif len({p for _, _, p in clause_periods}) == 1:
                    p_key = clause_periods[0][2]
                    for norm_amt, _ in amt_cats_clause:
                        period_scoped_money.setdefault(p_key, set()).add(norm_amt)
                else:
                    sub_clauses = [
                        s.strip()
                        for s in re.split(
                            r"(?:\b(?:and|while|whereas|alongside)\b|(?<!\d)\swith\s+(?=(?:INR|Rs\.?|USD|\$)\s*\d|\d))",
                            clause,
                            flags=re.IGNORECASE,
                        )
                        if s.strip()
                    ]
                    if len(sub_clauses) >= 2:
                        for sub in sub_clauses:
                            sub_amts = _extract_amt_cats(sub)
                            if not sub_amts:
                                continue
                            sub_periods = _extract_period_spans(sub)
                            distinct_sub_p = list(dict.fromkeys(p for _, _, p in sub_periods))
                            if len(distinct_sub_p) == 1:
                                for norm_amt, _ in sub_amts:
                                    period_scoped_money.setdefault(distinct_sub_p[0], set()).add(norm_amt)
                            elif len(distinct_sub_p) == len(sub_amts):
                                for idx_s, (norm_amt, _) in enumerate(sub_amts):
                                    period_scoped_money.setdefault(distinct_sub_p[idx_s], set()).add(norm_amt)
                            else:
                                for norm_amt, _ in sub_amts:
                                    unbound_money.add(norm_amt)
                    else:
                        distinct_cl_p = list(dict.fromkeys(p for _, _, p in clause_periods))
                        if len(distinct_cl_p) == len(amt_cats_clause):
                            for idx_c, (norm_amt, _) in enumerate(amt_cats_clause):
                                period_scoped_money.setdefault(distinct_cl_p[idx_c], set()).add(norm_amt)
                        else:
                            for norm_amt, _ in amt_cats_clause:
                                unbound_money.add(norm_amt)

        has_same_period_conflict = any(len(amts) >= 2 for amts in period_scoped_money.values())
        separate_valid_periods = (
            bool(clean_claims)
            and len(period_scoped_money) >= 2
            and not has_same_period_conflict
            and not unbound_money
            and not contradiction_only_relevant
        )
        if len(normalized_money) >= 2 and not separate_valid_periods:
            potential_conflict = True
            reasons.append("conflicting_financial_figures")
            warnings.append(
                f"Multiple distinct financial figures detected in retained context ({sorted(v for s in normalized_money.values() for v in s)}); preserved without majority-vote resolution."
            )
    else:
        period_scoped_money = {}
        has_same_period_conflict = False
        unbound_money = set()

    ambiguity_preserved = bool(query.ambiguous_entities)
    ambiguous_resolved_by_text = False
    if ambiguity_preserved:
        # Preserve uncertainty unless text mentions a unique resolved entity id/unique phrase
        reasons.append("ambiguous_entity_resolution")
        warnings.append(
            "Query entity resolution is ambiguous across multiple catalog candidates; applicability cannot be verified without disambiguation."
        )

    assessments: list[RequirementAssessment] = []
    applicable_ev_ids: list[str] = []
    applicable_chk_ids: list[str] = []
    background_ev_ids: list[str] = []
    background_chk_ids: list[str] = []
    missing_reqs: list[str] = []

    def _unit_id_key(u: Mapping[str, Any]) -> tuple[str | None, str]:
        return (u.get("evidence_id"), str(u.get("chunk_id") or ""))

    geo_matched_keys: dict[str, set[tuple[str | None, str]]] = {}
    ent_matched_keys: set[tuple[str | None, str]] = set()
    fin_approved_keys: set[tuple[str | None, str]] = set()
    temp_matched_keys: set[tuple[str | None, str]] = set()
    temp_other_keys: set[tuple[str | None, str]] = set()

    # Assess each requirement dimension systematically
    # 1. Topic relevance
    topic_terms = [t for t in qreq.topic_terms if len(t) > 2]
    topic_matched_units: list[dict[str, Any]] = []
    strong_semantic_any = False
    tech_ids_l = [t.lower() for t in qreq.technical_identifiers]
    for u in analysis_units:
        chk = u.get("chunk")
        term_hits = sum(1 for t in topic_terms if _token_matches_phrase(t, u["text_lower"]))
        tid_hit = any(_token_matches_phrase(tl, u["text_lower"]) for tl in tech_ids_l)
        has_kw_or_graph = bool(chk and ("keyword" in chk.retrieval_sources or "graph" in chk.retrieval_sources))
        strong_semantic = bool(chk and chk.vector_score_raw >= max(vector_threshold + 0.12, 0.74))
        if strong_semantic:
            strong_semantic_any = True
        if qreq.general_guidance_query:
            topic_ok = term_hits >= 1 or tid_hit or has_kw_or_graph or strong_semantic
        elif not qreq.requested_attributes and not qreq.schedule_requirements and qreq.temporal_mode is None:
            topic_ok = tid_hit or term_hits >= 1 or strong_semantic
        else:
            min_hits = 2 if len(topic_terms) >= 3 else 1
            topic_ok = tid_hit or term_hits >= min_hits or (term_hits >= 1 and strong_semantic)
        if topic_ok:
            topic_matched_units.append(u)

    if not topic_matched_units:
        assessments.append(
            RequirementAssessment(
                dimension="topic",
                requirement=" ".join(topic_terms[:6]) or query.normalized_query,
                mandatory=True,
                status="missing",
                reason="Retained chunks lack lexical, graph, or strong semantic topic alignment with the query.",
                background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in analysis_units if u.get("evidence_id"))),
                background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in analysis_units if u.get("chunk_id"))),
            )
        )
        missing_reqs.append("topic_relevance")
        reasons.append("topic_not_covered")
    else:
        ev_ids = tuple(dict.fromkeys(u["evidence_id"] for u in topic_matched_units if u.get("evidence_id")))
        chk_ids = tuple(dict.fromkeys(u["chunk_id"] for u in topic_matched_units if u.get("chunk_id")))
        assessments.append(
            RequirementAssessment(
                dimension="topic",
                requirement=" ".join(topic_terms[:6]) or query.normalized_query,
                mandatory=True,
                status="covered",
                reason="Topic addressed by retained chunks via lexical, graph, or semantic signals.",
                supporting_evidence_ids=ev_ids,
                supporting_chunk_ids=chk_ids,
            )
        )

    # 2. Geographic scope (per-place assessment when multiple places are requested)
    if qreq.geographic_scope:
        place_groups: list[tuple[str, tuple[str, ...]]] = (
            [(", ".join(qreq.geographic_scope), qreq.geographic_scope)]
            if len(qreq.geographic_scope) == 1
            else [(g, (g,)) for g in qreq.geographic_scope]
        )
        for req_label, target_places in place_groups:
            geo_matched: list[dict[str, Any]] = []
            broader_national: list[dict[str, Any]] = []
            explicit_mismatches: list[str] = []
            mismatch_units: list[dict[str, Any]] = []
            missing_geo_meta = False

            aliases_all: list[str] = []
            for g in target_places:
                aliases_all.extend(qreq.entity_aliases.get(g, (g,)))

            for u in analysis_units:
                chk = u.get("chunk")
                src_meta = u.get("source_meta") or {}
                src_jur = str(src_meta.get("jurisdiction") or "").strip().lower()
                if not src_jur:
                    missing_geo_meta = True
                if _unit_matches_entity_aliases(u, aliases_all) or (
                    src_jur and any(alias in src_jur for alias in aliases_all)
                ):
                    geo_matched.append(u)
                    geo_matched_keys.setdefault(req_label, set()).add(_unit_id_key(u))
                    continue

                jur_tokens = _source_jurisdictions_for_chunk(chk, sources_by_id) if chk else set()
                is_broader = any(_is_broader_jurisdiction_text(jt) for jt in jur_tokens) or bool(
                    re.search(r"\b(?:national\s+(?:guideline|policy|framework|disaster)|ndma|state\s+(?:disaster|policy))\b", u["text_lower"])
                )

                if is_broader and qreq.financial_requirement is None and (
                    qreq.policy_requirement is not None
                    or "preparedness" in u["text_lower"]
                    or "guideline" in u["text_lower"]
                    or "policy" in u["text_lower"]
                ):
                    broader_national.append(u)
                    geo_matched_keys.setdefault(req_label, set()).add(_unit_id_key(u))
                    continue

                other_places = _detect_explicit_other_places(
                    f"{u['text']} {src_meta.get('jurisdiction', '')}",
                    set(qreq.geographic_scope),
                    qreq.entity_aliases,
                )
                if src_jur and not is_broader and not any(a in src_jur for a in aliases_all):
                    other_places.add(src_jur)
                if other_places:
                    explicit_mismatches.extend(sorted(other_places))
                    mismatch_units.append(u)

            if geo_matched:
                ev_ids = tuple(dict.fromkeys(u["evidence_id"] for u in geo_matched if u.get("evidence_id")))
                chk_ids = tuple(dict.fromkeys(u["chunk_id"] for u in geo_matched if u.get("chunk_id")))
                assessments.append(
                    RequirementAssessment(
                        dimension="geographic_scope",
                        requirement=req_label,
                        mandatory=True,
                        status="covered",
                        reason="Geographic scope matched in retained text/entities or source jurisdiction (including supported aliases).",
                        supporting_evidence_ids=ev_ids,
                        supporting_chunk_ids=chk_ids,
                    )
                )
            elif broader_national:
                ev_ids = tuple(dict.fromkeys(u["evidence_id"] for u in broader_national if u.get("evidence_id")))
                chk_ids = tuple(dict.fromkeys(u["chunk_id"] for u in broader_national if u.get("chunk_id")))
                assessments.append(
                    RequirementAssessment(
                        dimension="geographic_scope",
                        requirement=req_label,
                        mandatory=True,
                        status="broader_applicable",
                        reason="Broader national/state guidance applies within the requested jurisdiction when not requesting local project expenditure.",
                        supporting_evidence_ids=ev_ids,
                        supporting_chunk_ids=chk_ids,
                    )
                )
                reasons.append("broader_guidance_qualified_not_local_fact")
                warnings.append(
                    "Retrieved evidence reflects broader national/state guidance rather than municipality-specific empirical measurements."
                )
            elif explicit_mismatches:
                mism_str = ", ".join(sorted(set(explicit_mismatches))[:4])
                assessments.append(
                    RequirementAssessment(
                        dimension="geographic_scope",
                        requirement=req_label,
                        mandatory=True,
                        status="scope_mismatch",
                        reason=f"Retained sources concern a different geographic scope ({mism_str}) rather than requested {req_label}.",
                        background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in mismatch_units if u.get("evidence_id"))),
                        background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in mismatch_units if u.get("chunk_id"))),
                    )
                )
                missing_reqs.append(f"geographic_scope:{','.join(target_places)}")
                reasons.append("geographic_scope_mismatch")
            else:
                assessments.append(
                    RequirementAssessment(
                        dimension="geographic_scope",
                        requirement=req_label,
                        mandatory=True,
                        status="uncertain" if missing_geo_meta else "missing",
                        reason=(
                            "Source geographic metadata and retrieved text do not establish applicability to the requested location."
                            if missing_geo_meta
                            else "Requested geographic scope was not found in retained context."
                        ),
                    )
                )
                missing_reqs.append(f"geographic_scope:{','.join(target_places)}")
                reasons.append("geographic_scope_not_established")

    # 3. Technical identifiers & target entities
    for tid in qreq.technical_identifiers:
        tid_low = tid.lower()
        tid_units = [u for u in analysis_units if _token_matches_phrase(tid_low, u["text_lower"])]
        if tid_units:
            assessments.append(
                RequirementAssessment(
                    dimension="technical_identifier",
                    requirement=tid,
                    mandatory=True,
                    status="covered",
                    reason=f"Exact technical identifier '{tid}' verified in retained context.",
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in tid_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in tid_units if u.get("chunk_id"))),
                )
            )
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="technical_identifier",
                    requirement=tid,
                    mandatory=True,
                    status="missing",
                    reason=f"Requested identifier '{tid}' was not found in retained context.",
                )
            )
            missing_reqs.append(f"technical_identifier:{tid}")
            reasons.append("requested_identifier_missing")

    resolved_labels = {
        str(e.get("name") or "").strip().lower(): str(e.get("label") or "")
        for e in query.resolved_entities
        if e.get("name")
    }
    ent_matched_units_by_name: dict[str, list[dict[str, Any]]] = {}
    for ent in qreq.target_entities:
        if ent in qreq.geographic_scope or ent in {t.lower() for t in qreq.technical_identifiers}:
            continue
        aliases = qreq.entity_aliases.get(ent, (ent,))
        ent_label = resolved_labels.get(ent, "")
        ent_units = [
            u
            for u in analysis_units
            if _unit_matches_entity_aliases(u, aliases)
            and not (ent_label == "Risk" and _NEGATED_RISK_PATTERN.search(u["text"]) and not any(_token_matches_phrase(al, re.sub(_NEGATED_RISK_PATTERN, " ", u["text_lower"])) for al in aliases))
        ]
        semantic_concept_ok = (
            not ent_units
            and strong_semantic_any
            and topic_matched_units
            and qreq.general_guidance_query
            and ent_label in ("Risk", "Mitigation")
        )
        if ent_units or semantic_concept_ok:
            used_units = ent_units or topic_matched_units
            ent_matched_units_by_name[ent] = list(used_units)
            for u in used_units:
                ent_matched_keys.add(_unit_id_key(u))
            assessments.append(
                RequirementAssessment(
                    dimension="target_entity",
                    requirement=ent,
                    mandatory=True,
                    status="uncertain" if ambiguity_preserved else "covered",
                    reason=(
                        f"Entity mention '{ent}' matched multiple ambiguous catalog candidates."
                        if ambiguity_preserved
                        else (
                            f"Concept entity '{ent}' addressed via strong semantic match."
                            if semantic_concept_ok
                            else f"Entity/project '{ent}' present in retained context."
                        )
                    ),
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in used_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in used_units if u.get("chunk_id"))),
                )
            )
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="target_entity",
                    requirement=ent,
                    mandatory=True,
                    status="missing",
                    reason=f"Requested target entity/project '{ent}' not covered by retained evidence.",
                )
            )
            missing_reqs.append(f"target_entity:{ent}")
            reasons.append("requested_entity_unresolved")

    # 4. Financial requirement (clause-scoped co-occurrence & approval-vs-proposal distinction)
    if qreq.financial_requirement is not None:
        fin_approved_units: list[dict[str, Any]] = []
        fin_proposed_units: list[dict[str, Any]] = []
        fin_estimate_units: list[dict[str, Any]] = []
        fin_expenditure_units: list[dict[str, Any]] = []
        fin_conditional_units: list[dict[str, Any]] = []
        fin_negated_units: list[dict[str, Any]] = []
        fin_unrelated_units: list[dict[str, Any]] = []
        fin_period_conflict_keys: set[str] = set()

        scope_terms: list[str] = list(qreq.geographic_scope) + [
            e for e in qreq.target_entities if e not in qreq.geographic_scope
        ]

        q_fy_fin, q_yrs_fin = (
            _extract_temporal_tokens(query.original_query)
            if qreq.temporal_requirement == "explicit_period"
            else (set(), set())
        )
        for u in analysis_units:
            clauses = _split_clauses(u["text"])
            for clause in clauses:
                cl_low = clause.lower()
                if not any(fw in cl_low for fw in _FIN_TRIGGER_WORDS) and not _CURRENCY_AMOUNT_PATTERN.search(clause):
                    continue

                if qreq.temporal_requirement == "explicit_period":
                    cl_fy, cl_yrs = _extract_temporal_tokens(clause)
                    if (cl_fy or cl_yrs) and not (
                        (q_fy_fin and (q_fy_fin & cl_fy)) or (not q_fy_fin and (q_yrs_fin & cl_yrs))
                    ):
                        # Clause explicitly binds financial statement to a non-requested period (CAV-F01)
                        fin_period_conflict_keys.add(_unit_id_key(u))
                        fin_unrelated_units.append(u)
                        continue

                # Verify clause/unit co-occurs with requested entity/geography if specified
                unit_or_clause_matches_scope = True
                if scope_terms:
                    matches_target = True
                    target_non_geo = [e for e in qreq.target_entities if e not in qreq.geographic_scope]
                    if target_non_geo:
                        matches_target = any(
                            any(_token_matches_phrase(al, u["text_lower"]) for al in qreq.entity_aliases.get(t, (t,)))
                            for t in target_non_geo
                        )
                        other_assets = {
                            ph.lower() for ph, _, _ in _extract_named_asset_matches(clause)
                        }
                        req_all_targets = {t.lower() for t in target_non_geo}
                        if other_assets and not any(
                            any(_asset_names_match(rt, oa) for rt in req_all_targets) for oa in other_assets
                        ):
                            matches_target = False
                    matches_geo = True
                    if qreq.geographic_scope:
                        u_juris = str((u.get("source_meta") or {}).get("jurisdiction") or "").strip().lower()
                        matches_geo = any(
                            any(
                                _token_matches_phrase(al, u["text_lower"])
                                or (u_juris and _token_matches_phrase(al, u_juris))
                                for al in qreq.entity_aliases.get(g, (g,))
                            )
                            for g in qreq.geographic_scope
                        )
                    unit_or_clause_matches_scope = matches_target and matches_geo

                if not unit_or_clause_matches_scope:
                    fin_unrelated_units.append(u)
                    continue

                if _APPROVAL_NEGATION_PATTERN.search(clause):
                    fin_negated_units.append(u)
                    continue
                if _APPROVAL_HYPOTHETICAL_PATTERN.search(clause):
                    fin_conditional_units.append(u)
                    continue
                has_approval = bool(_APPROVAL_TEXT_PATTERN.search(clause))
                has_proposal = bool(_PROPOSED_TEXT_PATTERN.search(clause)) and not has_approval
                has_estimate = bool(_ESTIMATE_TEXT_PATTERN.search(clause)) and not has_approval
                has_expend = bool(_EXPENDITURE_TEXT_PATTERN.search(clause)) and not has_approval

                if qreq.financial_requirement == "approved_allocation":
                    if has_approval and u.get("supports") is not False:
                        fin_approved_units.append(u)
                        fin_approved_keys.add(_unit_id_key(u))
                    elif has_proposal:
                        fin_proposed_units.append(u)
                    elif has_estimate:
                        fin_estimate_units.append(u)
                    elif has_expend:
                        fin_expenditure_units.append(u)
                else:
                    if has_approval or has_proposal or has_estimate or has_expend or _CURRENCY_AMOUNT_PATTERN.search(clause):
                        fin_approved_units.append(u)
                        fin_approved_keys.add(_unit_id_key(u))

        if fin_approved_units:
            assessments.append(
                RequirementAssessment(
                    dimension="financial_scope",
                    requirement=qreq.financial_requirement,
                    mandatory=True,
                    status="covered",
                    reason="Scoped financial information matching requested financial status found in retained evidence.",
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in fin_approved_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in fin_approved_units if u.get("chunk_id"))),
                )
            )
        elif fin_negated_units:
            assessments.append(
                RequirementAssessment(
                    dimension="financial_scope",
                    requirement=qreq.financial_requirement,
                    mandatory=True,
                    status="missing",
                    reason="Retained passage explicitly disclaims, cancels, denies, or negates approved allocation for the requested scope.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in fin_negated_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in fin_negated_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append(f"financial_scope:{qreq.financial_requirement}")
            reasons.append("approval_status_negated_or_disclaimed")
        elif fin_conditional_units:
            assessments.append(
                RequirementAssessment(
                    dimension="financial_scope",
                    requirement=qreq.financial_requirement,
                    mandatory=True,
                    status="partial",
                    reason="Available evidence describes only a conditional or hypothetical approval; unconditional approval is not established.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in fin_conditional_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in fin_conditional_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append("financial_scope:approved_allocation")
            reasons.append("approval_status_not_established_conditional_only")
        elif fin_proposed_units:
            assessments.append(
                RequirementAssessment(
                    dimension="financial_scope",
                    requirement=qreq.financial_requirement,
                    mandatory=True,
                    status="partial",
                    reason="Available evidence describes a proposed or requested allocation only; approved allocation is not established.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in fin_proposed_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in fin_proposed_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append("financial_scope:approved_allocation")
            reasons.append("approval_status_not_established_proposed_only")
        elif fin_estimate_units:
            assessments.append(
                RequirementAssessment(
                    dimension="financial_scope",
                    requirement=qreq.financial_requirement,
                    mandatory=True,
                    status="partial",
                    reason="Available evidence reports a project cost estimate rather than an approved budget allocation.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in fin_estimate_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in fin_estimate_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append("financial_scope:approved_allocation")
            reasons.append("approval_status_not_established_estimate_only")
        elif fin_expenditure_units:
            assessments.append(
                RequirementAssessment(
                    dimension="financial_scope",
                    requirement=qreq.financial_requirement,
                    mandatory=True,
                    status="partial",
                    reason="Available evidence mentions historical expenditure without establishing approved allocation status.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in fin_expenditure_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in fin_expenditure_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append("financial_scope:approved_allocation")
            reasons.append("approval_status_not_established_expenditure_only")
        elif fin_unrelated_units:
            assessments.append(
                RequirementAssessment(
                    dimension="financial_scope",
                    requirement=qreq.financial_requirement,
                    mandatory=True,
                    status="scope_mismatch",
                    reason="Budget figures in retained context concern an unrelated project or geographic scope.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in fin_unrelated_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in fin_unrelated_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append(f"financial_scope:{qreq.financial_requirement}")
            reasons.append("unrelated_project_budget")
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="financial_scope",
                    requirement=qreq.financial_requirement,
                    mandatory=True,
                    status="missing",
                    reason="No scoped financial or budget evidence found in retained context.",
                )
            )
            missing_reqs.append(f"financial_scope:{qreq.financial_requirement}")
            reasons.append("requested_financial_information_missing")

        if len(period_scoped_money) >= 2 and not has_same_period_conflict and not unbound_money:
            unlinked_disclaimer = any(
                _UNLINKED_PERIOD_DISCLAIMER_PATTERN.search(u["text"]) for u in analysis_units
            )
            explicit_supersession = (
                any(_REVISION_SUPERSEDE_PATTERN.search(u["text"]) for u in analysis_units)
                and not unlinked_disclaimer
            )
            explicit_cumulative = (
                any(_EXPLICIT_CUMULATIVE_TOTAL_PATTERN.search(u["text"]) for u in analysis_units)
                and not unlinked_disclaimer
            )
            asks_cum_or_reconcile = bool(
                _CUMULATIVE_OR_RECONCILE_QUERY_PATTERN.search(query.original_query or "")
            )
            if unlinked_disclaimer or (asks_cum_or_reconcile and not explicit_supersession and not explicit_cumulative):
                rec_status_req = "uncertain" if unlinked_disclaimer else "missing"
                assessments.append(
                    RequirementAssessment(
                        dimension="financial_reconciliation",
                        requirement="multi_period_linkage_or_cumulative_total",
                        mandatory=True,
                        status=rec_status_req,
                        reason=(
                            "Retained sources report figures across multiple fiscal periods without establishing whether later entries represent revisions, rollovers, or additive cumulative totals."
                        ),
                        background_evidence_ids=tuple(
                            dict.fromkeys(u["evidence_id"] for u in analysis_units if u.get("evidence_id"))
                        ),
                        background_chunk_ids=tuple(
                            dict.fromkeys(u["chunk_id"] for u in analysis_units if u.get("chunk_id"))
                        ),
                    )
                )
                missing_reqs.append("financial_reconciliation:multi_period_linkage_or_cumulative_total")
                reasons.append("multi_period_linkage_unestablished")

    # 5. Temporal scope (text period takes precedence over document publication_date)
    if qreq.temporal_requirement == "explicit_period":
        q_fy, q_years = _extract_temporal_tokens(query.original_query)
        matched_t: list[dict[str, Any]] = []
        mismatch_t: list[dict[str, Any]] = []
        observed_other_periods: set[str] = set()
        for u in analysis_units:
            u_fy_txt, u_years_txt = _extract_temporal_tokens(u["text"])
            if u_fy_txt or u_years_txt:
                u_fy, u_years = u_fy_txt, u_years_txt
            else:
                src_pub = str((u.get("source_meta") or {}).get("publication_date") or "")
                u_fy, u_years = _extract_temporal_tokens(src_pub)

            if (q_fy and (q_fy & u_fy)) or (not q_fy and (q_years & u_years)):
                matched_t.append(u)
                temp_matched_keys.add(_unit_id_key(u))
            else:
                other = u_fy or u_years
                if other:
                    observed_other_periods.update(other)
                    mismatch_t.append(u)
                    temp_other_keys.add(_unit_id_key(u))
        if matched_t:
            assessments.append(
                RequirementAssessment(
                    dimension="temporal_scope",
                    requirement=", ".join(qreq.temporal_tokens),
                    mandatory=True,
                    status="covered",
                    reason="Requested temporal period/financial year explicitly matched in retained context.",
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in matched_t if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in matched_t if u.get("chunk_id"))),
                )
            )
        elif observed_other_periods:
            assessments.append(
                RequirementAssessment(
                    dimension="temporal_scope",
                    requirement=", ".join(qreq.temporal_tokens),
                    mandatory=True,
                    status="scope_mismatch",
                    reason=(
                        f"Retained evidence refers to period(s) {', '.join(sorted(observed_other_periods))} "
                        f"rather than requested {', '.join(qreq.temporal_tokens)}."
                    ),
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in mismatch_t if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in mismatch_t if u.get("chunk_id"))),
                )
            )
            missing_reqs.append(f"temporal_scope:{','.join(qreq.temporal_tokens)}")
            reasons.append("temporal_scope_mismatch")
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="temporal_scope",
                    requirement=", ".join(qreq.temporal_tokens),
                    mandatory=True,
                    status="uncertain",
                    reason="Retained sources omit temporal metadata/dates for the requested period.",
                )
            )
            missing_reqs.append(f"temporal_scope:{','.join(qreq.temporal_tokens)}")
            reasons.append("requested_temporal_scope_not_established")
    elif qreq.temporal_requirement == "current_status":
        has_any_date = any(
            bool((u.get("source_meta") or {}).get("publication_date"))
            or bool(_YEAR_PATTERN.search(u["text"]))
            or bool(_TEMPORAL_CURRENT_PATTERN.search(u["text"]))
            for u in analysis_units
        )
        if not has_any_date:
            assessments.append(
                RequirementAssessment(
                    dimension="temporal_scope",
                    requirement="current_status",
                    mandatory=True,
                    status="uncertain",
                    reason="Query requests current status, but retained sources contain no date or currency metadata.",
                )
            )
            missing_reqs.append("temporal_scope:current_status")
            reasons.append("requested_temporal_scope_not_established")
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="temporal_scope",
                    requirement="current_status",
                    mandatory=True,
                    status="covered",
                    reason="Retained sources include explicit temporal indicators (currency remains bound to source date).",
                )
            )

    # 6. Policy & institutional scope
    if qreq.policy_requirement is not None:
        policy_units = [
            u
            for u in analysis_units
            if any(
                re.search(rf"\b{re.escape(pw)}\b", u["text_lower"])
                for pw in (_POLICY_TRIGGER_WORDS | _POLICY_EVIDENCE_EXTRA_WORDS)
            )
            or any(str(e.get("label") or "") == "Policy" for e in entities)
        ]
        if not policy_units:
            assessments.append(
                RequirementAssessment(
                    dimension="policy_scope",
                    requirement=qreq.policy_requirement,
                    mandatory=True,
                    status="missing",
                    reason="No applicable policy or regulatory evidence found in retained context.",
                )
            )
            missing_reqs.append(f"policy_scope:{qreq.policy_requirement}")
            reasons.append("policy_evidence_missing")
        elif qreq.policy_requirement == "policy_and_approval" and qreq.financial_requirement is None:
            # Query asks whether a project/activity is approved under policy, not general policy obligations
            has_proj_approval = any(
                _APPROVAL_TEXT_PATTERN.search(u["text"]) and not _APPROVAL_NEGATION_PATTERN.search(u["text"])
                for u in analysis_units
            )
            if not has_proj_approval:
                assessments.append(
                    RequirementAssessment(
                        dimension="policy_scope",
                        requirement="policy_and_approval",
                        mandatory=True,
                        status="partial",
                        reason="General policy requirements are present, but project-specific authorization/approval is not established.",
                        supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in policy_units if u.get("evidence_id"))),
                        supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in policy_units if u.get("chunk_id"))),
                    )
                )
                missing_reqs.append("policy_scope:project_approval")
                reasons.append("policy_obligation_does_not_establish_project_approval")
            else:
                assessments.append(
                    RequirementAssessment(
                        dimension="policy_scope",
                        requirement=qreq.policy_requirement,
                        mandatory=True,
                        status="covered",
                        reason="Policy and approval indicators present in retained context.",
                        supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in policy_units if u.get("evidence_id"))),
                        supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in policy_units if u.get("chunk_id"))),
                    )
                )
        else:
            # Verify whether institutional jurisdiction metadata is entirely missing vs applicable/mismatched
            if not qreq.geographic_scope and all(not (u.get("source_meta") or {}).get("jurisdiction") for u in policy_units):
                if any(bt in retained_text_lower for bt in _BROADER_JURISDICTION_TOKENS) or any(
                    pw in retained_text_lower for pw in ("crz", "setback", "guideline", "regulation", "coastal", "flood")
                ):
                    policy_status = "covered"
                    policy_reason = "Applicable policy guidance identified in retained text (structured jurisdiction field unavailable)."
                else:
                    policy_status = "uncertain"
                    policy_reason = "Policy jurisdiction applicability could not be verified from available metadata."
                    missing_reqs.append("policy_scope:jurisdiction_uncertain")
                    reasons.append("unknown_policy_applicability")
            else:
                policy_status = "covered"
                policy_reason = "Relevant policy guidance retained (jurisdiction/scope subject to statutory verification)."
            assessments.append(
                RequirementAssessment(
                    dimension="policy_scope",
                    requirement=qreq.policy_requirement,
                    mandatory=True,
                    status=policy_status,
                    reason=policy_reason,
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in policy_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in policy_units if u.get("chunk_id"))),
                )
            )

    # 7. Multi-part extra infrastructure condition check when paired with financial/policy
    if "infrastructure_condition" in qreq.multi_part_aspects and len(qreq.multi_part_aspects) >= 2:
        infra_units = [
            u
            for u in analysis_units
            if any(w in u["text_lower"] for w in ("blocked", "blockage", "silt", "damage", "capacity", "condition", "overflow", "desilting", "repair"))
        ]
        if infra_units:
            assessments.append(
                RequirementAssessment(
                    dimension="infrastructure_condition",
                    requirement="infrastructure_condition",
                    mandatory=True,
                    status="covered",
                    reason="Infrastructure condition aspect addressed by retained context.",
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in infra_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in infra_units if u.get("chunk_id"))),
                )
            )
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="infrastructure_condition",
                    requirement="infrastructure_condition",
                    mandatory=True,
                    status="missing",
                    reason="Infrastructure condition portion of multi-part query is not covered.",
                )
            )
            missing_reqs.append("infrastructure_condition")
            reasons.append("partial_query_coverage")

    # 8. Cross-requirement joint consistency check (R13-F05, RV-T24, RV-T25, RV-T26, CAV-F01)
    generic_ent_ids: set[str] = set()
    generic_labels = {"Zone", "Risk", "Mitigation", "Policy"}
    generic_names = set(qreq.geographic_scope) | _RISK_WORDS | _MITIGATION_WORDS
    for ent_obj in (*entities, *query.resolved_entities):
        eid_val = str(ent_obj.get("id") or ent_obj.get("entity_id") or "").strip()
        lbl_val = str(ent_obj.get("label") or "").strip()
        nm_val = str(ent_obj.get("name") or ent_obj.get("title") or "").strip().lower()
        if eid_val and (lbl_val in generic_labels or nm_val in generic_names):
            generic_ent_ids.add(eid_val)

    def _unit_tech_ids(u: Mapping[str, Any]) -> set[str]:
        return {m.group(0).lower() for m in _TECH_ID_PATTERN.finditer(u["text"])}

    def _units_are_linked(u1: Mapping[str, Any], u2: Mapping[str, Any]) -> bool:
        if _unit_id_key(u1) == _unit_id_key(u2):
            return True
        if set(u1.get("claim_ids") or ()) & set(u2.get("claim_ids") or ()):
            return True
        if _unit_tech_ids(u1) & _unit_tech_ids(u2):
            return True
        for tid in qreq.technical_identifiers:
            tl = tid.lower()
            if _token_matches_phrase(tl, u1["text_lower"]) and _token_matches_phrase(tl, u2["text_lower"]):
                return True
        c1, c2 = u1.get("chunk"), u2.get("chunk")
        eids1 = {str(x) for x in (getattr(c1, "entity_ids", ()) or ()) if str(x) not in generic_ent_ids}
        eids2 = {str(x) for x in (getattr(c2, "entity_ids", ()) or ()) if str(x) not in generic_ent_ids}
        if eids1 & eids2:
            target_non_geo_l = {e.lower() for e in qreq.target_entities if e not in qreq.geographic_scope}
            if target_non_geo_l:
                for unit in (u1, u2):
                    assets_u = {ph.lower() for ph, _, _ in _extract_named_asset_matches(unit["text"])}
                    if assets_u and not any(
                        any(_asset_names_match(rt, oa) for rt in target_non_geo_l) for oa in assets_u
                    ):
                        return False
            return True
        return False

    units_by_key = {_unit_id_key(u): u for u in analysis_units}

    # 7b. Requested factual attributes, schedules/timelines, and historical-vs-projected mode
    asset_targets = [
        e for e in qreq.target_entities if e not in qreq.geographic_scope and resolved_labels.get(e, "") != "Risk"
    ]
    q_fy_attr, q_yrs_attr = (
        _extract_temporal_tokens(query.original_query)
        if qreq.temporal_requirement == "explicit_period"
        else (set(), set())
    )

    def _clause_bound_targets(unit: Mapping[str, Any], clause: str) -> tuple[bool, set[str]]:
        cl_low_c = clause.lower()
        clause_assets = {ph.lower() for ph, _, _ in _extract_named_asset_matches(clause)}
        if asset_targets and clause_assets:
            if not any(any(_asset_names_match(t, oa) for t in asset_targets) for oa in clause_assets):
                return False, set()
        if not asset_targets:
            return True, set()
        direct = {
            t
            for t in asset_targets
            if any(_token_matches_phrase(al, cl_low_c) for al in qreq.entity_aliases.get(t, (t,)))
        }
        if direct:
            return True, direct
        linked_targets = {
            t
            for t in asset_targets
            if any(
                _unit_id_key(eu) != _unit_id_key(unit) and _units_are_linked(unit, eu)
                for eu in ent_matched_units_by_name.get(t, ())
            )
        }
        if linked_targets:
            return True, linked_targets
        return False, set()

    def _unit_geo_temporal_ok(unit: Mapping[str, Any], clause: str) -> bool:
        if qreq.temporal_requirement == "explicit_period":
            cl_fy, cl_yrs = _extract_temporal_tokens(clause)
            if (cl_fy or cl_yrs) and not (
                (q_fy_attr and (q_fy_attr & cl_fy)) or (not q_fy_attr and (q_yrs_attr & cl_yrs))
            ):
                return False
        if qreq.geographic_scope and not geo_matched_keys and "geographic_scope_mismatch" in reasons:
            return False
        if geo_matched_keys:
            uk = _unit_id_key(unit)
            for g_keys in geo_matched_keys.values():
                if not g_keys:
                    continue
                if uk not in g_keys and not any(_units_are_linked(unit, units_by_key[gk]) for gk in g_keys):
                    return False
        elif qreq.geographic_scope:
            src_jur_u = str((unit.get("source_meta") or {}).get("jurisdiction") or "").strip().lower()
            other_p = _detect_explicit_other_places(
                f"{clause} {src_jur_u}",
                set(qreq.geographic_scope),
                qreq.entity_aliases,
            )
            if other_p:
                return False
        return True

    for attr_name in qreq.requested_attributes:
        attr_units: list[dict[str, Any]] = []
        attr_proj_only_units: list[dict[str, Any]] = []
        attr_covered_targets: set[str] = set()
        for u in analysis_units:
            for clause in _split_clauses(u["text"]):
                if not _clause_satisfies_attribute(attr_name, clause):
                    continue
                bound_ok, bound_tgts = _clause_bound_targets(u, clause)
                if not bound_ok or not _unit_geo_temporal_ok(u, clause):
                    continue
                if qreq.temporal_mode == "historical_observation" and _PROJECTION_TEXT_PATTERN.search(clause):
                    attr_proj_only_units.append(u)
                    continue
                attr_units.append(u)
                attr_covered_targets.update(bound_tgts)

        missing_target_binding = bool(
            len(asset_targets) >= 2 and attr_units and not all(t in attr_covered_targets for t in asset_targets)
        )
        if attr_units and not missing_target_binding:
            assessments.append(
                RequirementAssessment(
                    dimension="factual_attribute",
                    requirement=attr_name,
                    mandatory=True,
                    status="covered",
                    reason=f"Requested factual attribute '{attr_name}' established with scoped quantitative/empirical evidence.",
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in attr_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in attr_units if u.get("chunk_id"))),
                )
            )
        elif attr_units and missing_target_binding:
            assessments.append(
                RequirementAssessment(
                    dimension="factual_attribute",
                    requirement=attr_name,
                    mandatory=True,
                    status="partial",
                    reason=f"Attribute '{attr_name}' is established only for a subset of requested target entities.",
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in attr_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in attr_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append(f"factual_attribute:{attr_name}")
            reasons.append("requested_attribute_partial_entity_coverage")
        elif attr_proj_only_units:
            assessments.append(
                RequirementAssessment(
                    dimension="factual_attribute",
                    requirement=attr_name,
                    mandatory=True,
                    status="scope_mismatch",
                    reason=f"Only future projections were found for '{attr_name}', not requested historical observations.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in attr_proj_only_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in attr_proj_only_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append(f"factual_attribute:{attr_name}")
            reasons.append("projected_value_instead_of_historical")
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="factual_attribute",
                    requirement=attr_name,
                    mandatory=True,
                    status="missing",
                    reason=f"Retained context lacks scoped factual/quantitative evidence establishing '{attr_name}'.",
                )
            )
            missing_reqs.append(f"factual_attribute:{attr_name}")
            reasons.append("requested_attribute_missing")

    for sched_name in qreq.schedule_requirements:
        sched_cov_units: list[dict[str, Any]] = []
        sched_partial_units: list[dict[str, Any]] = []
        for u in analysis_units:
            for clause in _split_clauses(u["text"]):
                st = _clause_schedule_status(sched_name, clause)
                if st is None:
                    continue
                bound_ok, _ = _clause_bound_targets(u, clause)
                if not bound_ok or not _unit_geo_temporal_ok(u, clause):
                    continue
                if st == "covered":
                    sched_cov_units.append(u)
                else:
                    sched_partial_units.append(u)
        if sched_cov_units:
            assessments.append(
                RequirementAssessment(
                    dimension="schedule_scope",
                    requirement=sched_name,
                    mandatory=True,
                    status="covered",
                    reason=f"Requested schedule/date '{sched_name}' established in scoped retained evidence.",
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in sched_cov_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in sched_cov_units if u.get("chunk_id"))),
                )
            )
        elif sched_partial_units:
            assessments.append(
                RequirementAssessment(
                    dimension="schedule_scope",
                    requirement=sched_name,
                    mandatory=True,
                    status="partial",
                    reason=f"Only proposed or tentative deadline found; recorded '{sched_name}' is not established.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in sched_partial_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in sched_partial_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append(f"schedule_scope:{sched_name}")
            reasons.append("proposed_deadline_not_recorded_implementation")
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="schedule_scope",
                    requirement=sched_name,
                    mandatory=True,
                    status="missing",
                    reason=f"Retained context lacks concrete dates, cadence, or milestones establishing '{sched_name}'.",
                )
            )
            missing_reqs.append(f"schedule_scope:{sched_name}")
            reasons.append("requested_schedule_missing")

    if qreq.temporal_mode == "historical_observation":
        hist_units: list[dict[str, Any]] = []
        proj_units: list[dict[str, Any]] = []
        for u in analysis_units:
            for clause in _split_clauses(u["text"]):
                if _PROJECTION_TEXT_PATTERN.search(clause):
                    proj_units.append(u)
                elif _HISTORICAL_EVIDENCE_PATTERN.search(clause) or (
                    _YEAR_PATTERN.search(clause)
                    and any(_clause_satisfies_attribute(a, clause) for a in qreq.requested_attributes)
                ):
                    bound_ok, _ = _clause_bound_targets(u, clause)
                    if bound_ok and _unit_geo_temporal_ok(u, clause):
                        hist_units.append(u)
        if hist_units:
            assessments.append(
                RequirementAssessment(
                    dimension="temporal_mode",
                    requirement="historical_observation",
                    mandatory=True,
                    status="covered",
                    reason="Historical/observed evidence verified in retained context.",
                    supporting_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in hist_units if u.get("evidence_id"))),
                    supporting_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in hist_units if u.get("chunk_id"))),
                )
            )
        elif proj_units:
            assessments.append(
                RequirementAssessment(
                    dimension="temporal_mode",
                    requirement="historical_observation",
                    mandatory=True,
                    status="scope_mismatch",
                    reason="Retained evidence contains future projections rather than historical observations.",
                    background_evidence_ids=tuple(dict.fromkeys(u["evidence_id"] for u in proj_units if u.get("evidence_id"))),
                    background_chunk_ids=tuple(dict.fromkeys(u["chunk_id"] for u in proj_units if u.get("chunk_id"))),
                )
            )
            missing_reqs.append("temporal_mode:historical_observation")
            reasons.append("projected_value_instead_of_historical")
        else:
            assessments.append(
                RequirementAssessment(
                    dimension="temporal_mode",
                    requirement="historical_observation",
                    mandatory=True,
                    status="missing",
                    reason="Retained context lacks historical/recorded observations for the requested period or measurement.",
                )
            )
            missing_reqs.append("temporal_mode:historical_observation")
            reasons.append("historical_observation_missing")
    if qreq.financial_requirement is not None:
        pass  # variable initialized safely below if needed
    fin_pconf_keys: set[str] = locals().get("fin_period_conflict_keys", set())

    # Check joint binding whenever financial_scope has approved or period-conflicting statements and at least one other scope/period/entity was requested
    if (fin_approved_keys or fin_pconf_keys) and (
        qreq.temporal_requirement == "explicit_period"
        or bool(qreq.geographic_scope)
        or any(e not in qreq.geographic_scope for e in qreq.target_entities)
    ):
        joint_fin_ok = False
        for fk in fin_approved_keys:
            uf = units_by_key[fk]
            # Check geography consistency if geo was covered
            geo_ok = True
            for g_keys in geo_matched_keys.values():
                if not g_keys:
                    continue
                if fk not in g_keys and not any(_units_are_linked(uf, units_by_key[gk]) for gk in g_keys):
                    geo_ok = False
                    break
            # Check target entity consistency if target entities exist and were matched
            ent_ok = True
            if ent_matched_keys:
                if fk not in ent_matched_keys and not any(_units_are_linked(uf, units_by_key[ek]) for ek in ent_matched_keys):
                    ent_ok = False
            # Check temporal consistency if explicit_period matched
            temp_ok = True
            if qreq.temporal_requirement == "explicit_period" and temp_matched_keys:
                if fk in temp_other_keys and fk not in temp_matched_keys:
                    # Financial record itself names a conflicting year/FY; only valid if linked to a superseding/revised approval
                    temp_ok = any(
                        _units_are_linked(uf, units_by_key[tk])
                        and bool(_REVISION_SUPERSEDE_PATTERN.search(units_by_key[tk]["text"]))
                        and tk in fin_approved_keys
                        for tk in temp_matched_keys
                    )
                elif fk not in temp_matched_keys:
                    temp_ok = any(_units_are_linked(uf, units_by_key[tk]) for tk in temp_matched_keys)
            if geo_ok and ent_ok and temp_ok:
                joint_fin_ok = True
                break

        if not joint_fin_ok:
            assessments.append(
                RequirementAssessment(
                    dimension="joint_consistency",
                    requirement="financial_scope_entity_temporal_binding",
                    mandatory=True,
                    status="scope_mismatch",
                    reason="Approved funding, target entity/location, and requested period appear only in separate unlinked documents or conflicting years.",
                )
            )
            missing_reqs.append("joint_consistency:financial_scope_entity_temporal_binding")
            reasons.append("cross_requirement_joint_consistency_unestablished")
    elif not fin_approved_keys and geo_matched_keys and ent_matched_keys:
        # Verify at least one target-entity record actually belongs to/links with the matched geography (RV-T26)
        joint_geo_ent_ok = False
        for ek in ent_matched_keys:
            ue = units_by_key[ek]
            if all(
                ek in g_keys or any(_units_are_linked(ue, units_by_key[gk]) for gk in g_keys)
                for g_keys in geo_matched_keys.values()
                if g_keys
            ):
                joint_geo_ent_ok = True
                break
        if not joint_geo_ent_ok:
            assessments.append(
                RequirementAssessment(
                    dimension="joint_consistency",
                    requirement="geographic_scope_entity_binding",
                    mandatory=True,
                    status="scope_mismatch",
                    reason="Requested geographic scope and target entity were found only in separate unlinked documents.",
                )
            )
            missing_reqs.append("joint_consistency:geographic_scope_entity_binding")
            reasons.append("cross_requirement_joint_consistency_unestablished")

    # Classify retained items cleanly into disjoint applicable vs background sets (R13-F03, R13-F06, R13-F07)
    valid_ev_ids = {str(ev.get("id")) for ev in clean_evidence if ev.get("id")}
    valid_chk_ids = set(chunks_by_id.keys())

    non_topic_assessments = [a for a in assessments if a.dimension != "topic"]
    non_topic_supported = any(
        a.status in ("covered", "broader_applicable", "partial") for a in non_topic_assessments
    )
    allow_topic_in_applicable = (not non_topic_assessments) or non_topic_supported

    covered_unit_ev_ids = {
        eid
        for a in assessments
        if a.status in ("covered", "broader_applicable", "partial")
        and (a.dimension != "topic" or allow_topic_in_applicable)
        for eid in a.supporting_evidence_ids
        if eid in valid_ev_ids
    }
    covered_unit_chk_ids = {
        cid
        for a in assessments
        if a.status in ("covered", "broader_applicable", "partial")
        and (a.dimension != "topic" or allow_topic_in_applicable)
        for cid in a.supporting_chunk_ids
        if cid in valid_chk_ids
    }
    for u in analysis_units:
        eid = u.get("evidence_id")
        cid = u.get("chunk_id")
        is_app = (eid and eid in covered_unit_ev_ids) or (cid and cid in covered_unit_chk_ids)
        if is_app:
            if eid and eid in valid_ev_ids and eid not in applicable_ev_ids:
                applicable_ev_ids.append(eid)
            if cid and cid in valid_chk_ids and cid not in applicable_chk_ids:
                applicable_chk_ids.append(cid)

    # Disjoint background complement: strictly excludes applicable IDs & excluded/omitted/quarantined IDs
    app_ev_set = set(applicable_ev_ids)
    app_chk_set = set(applicable_chk_ids)
    for u in analysis_units:
        eid = u.get("evidence_id")
        cid = u.get("chunk_id")
        if eid and eid in valid_ev_ids and eid not in app_ev_set and eid not in background_ev_ids:
            background_ev_ids.append(eid)
        if cid and cid in valid_chk_ids and cid not in app_chk_set and cid not in background_chk_ids:
            background_chk_ids.append(cid)

    # Build requirement-level evidence_role_map (R13-F03 / Phase C)
    role_map: dict[str, dict[str, Any]] = {}
    for item_type, item_ids, app_set in (
        ("evidence", [*applicable_ev_ids, *background_ev_ids], app_ev_set),
        ("chunk", [*applicable_chk_ids, *background_chk_ids], app_chk_set),
    ):
        for iid in item_ids:
            cov_dims = sorted({
                a.dimension
                for a in assessments
                if a.status in ("covered", "broader_applicable")
                and (iid in a.supporting_evidence_ids or iid in a.supporting_chunk_ids)
            })
            part_dims = sorted({
                a.dimension
                for a in assessments
                if a.status == "partial"
                and (iid in a.supporting_evidence_ids or iid in a.supporting_chunk_ids or iid in a.background_evidence_ids or iid in a.background_chunk_ids)
            })
            mism_dims = sorted({
                a.dimension
                for a in assessments
                if a.status in ("scope_mismatch", "missing", "uncertain")
                and (iid in a.background_evidence_ids or iid in a.background_chunk_ids)
            })
            role = "supporting" if iid in app_set else "background_only"
            role_map[iid] = {
                "record_type": item_type,
                "role": role,
                "covered_dimensions": cov_dims,
                "partial_dimensions": part_dims,
                "mismatched_or_unestablished_dimensions": mism_dims,
            }

    mandatory_statuses = {a.status for a in assessments if a.mandatory}
    all_mandatory_ok = bool(assessments) and all(
        a.status in ("covered", "broader_applicable") for a in assessments if a.mandatory
    )
    has_non_generic_concrete_unmet = any(
        a.mandatory
        and a.dimension in (
            "technical_identifier",
            "financial_scope",
            "policy_scope",
            "factual_attribute",
            "schedule_scope",
            "temporal_mode",
            "temporal_scope",
        )
        and a.status in ("missing", "scope_mismatch", "uncertain", "partial")
        for a in assessments
    )
    topic_covered = any(a.dimension == "topic" and a.status in ("covered", "broader_applicable") for a in assessments)
    some_mandatory_supported = any(
        a.status in ("covered", "broader_applicable", "partial")
        for a in assessments
        if a.mandatory
        and a.dimension != "topic"
        and not (
            a.dimension == "target_entity"
            and resolved_labels.get(a.requirement, "") in ("Risk", "Mitigation")
            and (not topic_covered or has_non_generic_concrete_unmet)
        )
    ) or ("covered" in mandatory_statuses and len(assessments) == 1)

    if potential_conflict and all_mandatory_ok:
        coverage_status = "conflicting_evidence"
        # Preserve existing compatible retrieval_status="success" when applicable records exist (R1.1 E001-E003 parity),
        # while explicitly setting conclusion_readiness="conflict_unresolved_do_not_conclude".
        rec_status = "success"
        conclusion_readiness = "conflict_unresolved_do_not_conclude"
        summary = "Retained context contains potentially conflicting evidence across applicable records; preserved without forced resolution."
    elif potential_conflict:
        coverage_status = "conflicting_evidence"
        rec_status = "insufficient_evidence"
        conclusion_readiness = "conflict_unresolved_do_not_conclude"
        summary = "Retained context contains potentially conflicting evidence and unmet query requirements; records preserved for explicit resolution."
    elif contradiction_only_relevant:
        coverage_status = "insufficient"
        rec_status = "insufficient_evidence"
        conclusion_readiness = "insufficient_do_not_conclude"
        summary = "Query-relevant retained claims contain only contradicting evidence without affirmative support."
    elif uncertain_only_relevant:
        coverage_status = "uncertain_applicability"
        rec_status = "insufficient_evidence"
        conclusion_readiness = "insufficient_do_not_conclude"
        summary = "Query-relevant retained evidence has uncertain, missing, or malformed polarity and cannot support an affirmative conclusion."
    elif ambiguity_preserved and not ambiguous_resolved_by_text:
        coverage_status = "uncertain_applicability"
        rec_status = "insufficient_evidence"
        conclusion_readiness = "insufficient_do_not_conclude"
        summary = "Entity ambiguity in the query remains unresolved; candidate evidence preserved with uncertainty."
    elif all_mandatory_ok:
        qualified = component_degraded or evidence_truncated or ("broader_guidance_qualified_not_local_fact" in reasons)
        coverage_status = "adequate_with_qualifications" if qualified else "adequate"
        rec_status = "success"
        conclusion_readiness = "qualified_for_synthesis" if qualified else "ready_for_synthesis"
        summary = (
            "Retained evidence covers supported query requirements (including broader applicable guidance)."
            if "broader_guidance_qualified_not_local_fact" in reasons
            else "Retained evidence covers supported query requirements within retrieved corpus bounds."
        )
    elif "uncertain" in mandatory_statuses and not (
        {"missing", "scope_mismatch", "partial"} & mandatory_statuses
    ):
        coverage_status = "uncertain_applicability"
        rec_status = "insufficient_evidence"
        conclusion_readiness = "insufficient_do_not_conclude"
        summary = "Retrieved context lacks necessary scope or temporal metadata to establish applicability."
    elif some_mandatory_supported:
        geo_covered_any = any(
            a.dimension == "geographic_scope" and a.status in ("covered", "broader_applicable")
            for a in assessments
        )
        has_fin_scope_missing = any(
            a.dimension == "financial_scope" and a.status in ("missing", "scope_mismatch")
            for a in assessments
        )
        has_fin_rec_uncertain = any(
            a.dimension == "financial_reconciliation" and a.status == "uncertain"
            for a in assessments
        )
        has_specific_attr_sched_or_fin = bool(
            qreq.requested_attributes or qreq.schedule_requirements or qreq.financial_requirement
        )
        specific_req_cov = any(
            a.dimension in ("factual_attribute", "schedule_scope", "financial_scope")
            and a.status in ("covered", "partial", "broader_applicable")
            for a in assessments
        )
        non_topic_cov_partial = any(
            a.dimension != "topic" and a.status in ("covered", "broader_applicable", "partial")
            for a in assessments
        )
        if "geographic_scope_mismatch" in reasons and not geo_covered_any and (
            (has_specific_attr_sched_or_fin and not specific_req_cov) or not non_topic_cov_partial
        ):
            coverage_status = "scope_mismatch"
        elif "multi_period_linkage_unestablished" in reasons:
            coverage_status = (
                "uncertain_applicability"
                if (has_fin_rec_uncertain and not has_fin_scope_missing)
                else "insufficient"
            )
        elif "geographic_scope_mismatch" in reasons or "temporal_scope_mismatch" in reasons or "unrelated_project_budget" in reasons or "cross_requirement_joint_consistency_unestablished" in reasons:
            coverage_status = "partial" if non_topic_cov_partial else "scope_mismatch"
        else:
            coverage_status = "partial" if (applicable_ev_ids or applicable_chk_ids) else "insufficient"
        rec_status = "insufficient_evidence"
        conclusion_readiness = "insufficient_do_not_conclude"
        if len(missing_reqs) > 0 and "partial_query_coverage" not in reasons and coverage_status == "partial":
            reasons.append("partial_query_coverage")
        summary = (
            f"Partial or mismatched coverage: {', '.join(missing_reqs[:4])} not adequately established in retained context."
            if missing_reqs
            else "Retrieved context does not adequately establish all explicit query requirements."
        )
    else:
        if "geographic_scope_mismatch" in reasons or "temporal_scope_mismatch" in reasons or "unrelated_project_budget" in reasons:
            coverage_status = "scope_mismatch"
        elif "uncertain" in mandatory_statuses:
            coverage_status = "uncertain_applicability"
        else:
            coverage_status = "insufficient"
        rec_status = "insufficient_evidence"
        conclusion_readiness = "insufficient_do_not_conclude"
        summary = "Retrieved context does not cover the essential requirements of the query."

    if missing_reqs and rec_status != "success":
        warnings.append(
            f"Retrieved context lacks adequate coverage for: {', '.join(dict.fromkeys(missing_reqs))}."
        )

    exec_status = "degraded" if component_degraded else "completed"

    return EvidenceCoverageAssessment(
        contract_version=APPLICABILITY_CONTRACT_VERSION,
        coverage_status=coverage_status,
        recommended_retrieval_status=rec_status,
        retrieval_execution_status=exec_status,
        conclusion_readiness=conclusion_readiness,
        evidence_basis=evidence_basis,
        applicability_summary=summary,
        query_requirements=qreq,
        requirement_assessments=tuple(assessments),
        applicable_evidence_ids=tuple(applicable_ev_ids),
        applicable_chunk_ids=tuple(applicable_chk_ids),
        background_evidence_ids=tuple(background_ev_ids),
        background_chunk_ids=tuple(background_chk_ids),
        evidence_role_map=role_map,
        missing_requirements=tuple(dict.fromkeys(missing_reqs)),
        omitted_evidence_impact=omitted_impact,
        potential_conflict_detected=potential_conflict,
        ambiguity_preserved=ambiguity_preserved,
        component_degraded=component_degraded,
        diagnostic_reasons=tuple(dict.fromkeys(reasons)),
        warnings=tuple(dict.fromkeys(warnings)),
        epistemic_limitations=epistemic_limits,
    )
