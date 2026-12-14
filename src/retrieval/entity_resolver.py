"""
Automatic Graph Entity Resolver for Project Oracle (Stage 8).

Maintains a TTL-cached catalog of canonical Neo4j domain entities and resolves
whole-word / phrase mentions in user queries without LLM calls or repeated
full-graph scans per request. Ambiguous matches are preserved rather than
silently resolved to an unsupported interpretation.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import re
import threading
import time
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from src.knowledge_graph.connection import DatabaseLifecycleManager, Neo4jConnection
from src.extraction.ontology import ENTITY_TYPES
from src.knowledge_graph.connection import _sanitize_error_text

from ._thread_state import ThreadLocalField

logger = logging.getLogger(__name__)

_DOMAIN_LABELS = frozenset(ENTITY_TYPES)
_DOMAIN_LABELS_PREDICATE = " OR ".join(f"e:{lbl}" for lbl in ENTITY_TYPES)
_DOMAIN_LABELS_CYPHER_LIST = "[" + ", ".join(repr(lbl) for lbl in ENTITY_TYPES) + "]"


def normalize_entity_surface(text: str) -> str:
    """Lowercase and normalize punctuation/whitespace for deterministic matching."""
    cleaned = re.sub(r"[^\w\s-]", " ", text.lower())
    cleaned = cleaned.replace("-", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def _surface_variants(normalized: str) -> set[str]:
    """Generate conservative singular/plural surface forms without stem-mangling."""
    if not normalized:
        return set()
    variants = {normalized}
    words = normalized.split()
    last = words[-1]
    if len(last) > 4 and last.endswith("es"):
        # e.g. underpasses -> underpass, crashes -> crash
        if last.endswith(("sses", "shes", "ches", "xes", "zes")):
            variants.add(" ".join([*words[:-1], last[:-2]]))
        elif not last.endswith(("ies",)):
            variants.add(" ".join([*words[:-1], last[:-1]]))
    elif len(last) > 3 and last.endswith("s") and not last.endswith("ss"):
        variants.add(" ".join([*words[:-1], last[:-1]]))
    elif len(last) > 3 and not last.endswith("s"):
        plural = f"{last}es" if last.endswith(("s", "x", "z", "ch", "sh")) else f"{last}s"
        variants.add(" ".join([*words[:-1], plural]))

    # Domain-safe suffix alias: e.g. 'flood insurance policy' -> also allow 'flood insurance'
    if normalized.endswith(" policy") and len(words) >= 3:
        variants.add(" ".join(words[:-1]))
    return {v for v in variants if len(v) >= 3}


@dataclass(frozen=True, slots=True)
class EntityCatalogEntry:
    """Canonical domain entity record cached from Neo4j."""

    entity_id: str
    label: str
    name: str
    normalized_name: str
    mention_count: int = 1
    surface_forms: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_id": self.entity_id,
            "label": self.label,
            "name": self.name,
            "mention_count": self.mention_count,
        }


@dataclass(frozen=True, slots=True)
class EntityResolutionResult:
    """Result returned by ``EntityResolver.resolve``."""

    resolved_names: tuple[str, ...]
    resolved_entities: tuple[dict[str, Any], ...]
    ambiguous_entities: tuple[dict[str, Any], ...]
    cache_hit: bool
    degraded: bool
    error: str | None = None


class EntityResolver:
    """
    Automatic, TTL-cached entity resolver backed by read-only Neo4j queries.

    Thread-safe cache with explicit ``invalidate()`` support for ingestion workflows.
    """

    CATALOG_CYPHER = f"""
    MATCH (e)
    WHERE {_DOMAIN_LABELS_PREDICATE}
    OPTIONAL MATCH (c:Chunk)-[:MENTIONS]->(e)
    RETURN
        e.id AS id,
        [lbl IN labels(e) WHERE lbl IN {_DOMAIN_LABELS_CYPHER_LIST}] AS labels,
        COALESCE(e.name, e.title, e.id) AS name,
        count(DISTINCT c) AS mention_count
    """

    last_error = ThreadLocalField(None)

    def __init__(
        self,
        connection: Neo4jConnection | None,
        *,
        ttl_seconds: float = 300.0,
        static_catalog: list[EntityCatalogEntry] | None = None,
        lifecycle_manager: DatabaseLifecycleManager | None = None,
    ) -> None:
        self._connection = connection
        self._ttl_seconds = float(ttl_seconds)
        self._lifecycle_manager = lifecycle_manager
        self._lock = threading.RLock()
        self._catalog: list[EntityCatalogEntry] = []
        self._surface_index: dict[str, list[EntityCatalogEntry]] = {}
        self._sorted_surfaces: list[str] = []
        self._last_loaded_monotonic: float | None = None
        self._loaded_connection_epoch: int | None = None
        self._catalog_stale: bool = True
        self.last_error = None

        if static_catalog is not None:
            self._build_index(static_catalog)
            self._last_loaded_monotonic = time.monotonic()
            self._catalog_stale = False

    @property
    def ttl_seconds(self) -> float:
        return self._ttl_seconds

    @property
    def is_catalog_stale(self) -> bool:
        """Return True when the cached entity catalog is unloaded, failed/degraded, TTL-expired, or from a superseded DB connection epoch."""
        with self._lock:
            if self._catalog_stale:
                return True
            if self._connection is not None:
                return not self._is_cache_valid()
            return False

    @property
    def catalog_size(self) -> int:
        with self._lock:
            return len(self._catalog)

    def invalidate(self) -> None:
        """Invalidate the cached entity catalog so newly ingested entities become discoverable."""
        with self._lock:
            self._last_loaded_monotonic = None
            self._catalog_stale = True

    def _is_cache_valid(self) -> bool:
        if self._last_loaded_monotonic is None:
            return False
        if self._ttl_seconds == 0:
            return False
        if (time.monotonic() - self._last_loaded_monotonic) >= self._ttl_seconds:
            return False
        if (
            self._lifecycle_manager is not None
            and self._loaded_connection_epoch != self._lifecycle_manager.connection_epoch
        ):
            return False
        return True

    def _build_index(self, entries: list[EntityCatalogEntry]) -> None:
        surface_index: dict[str, list[EntityCatalogEntry]] = {}
        for entry in entries:
            forms = entry.surface_forms or tuple(sorted(_surface_variants(entry.normalized_name)))
            for form in forms:
                bucket = surface_index.setdefault(form, [])
                if not any(existing.entity_id == entry.entity_id for existing in bucket):
                    bucket.append(entry)

        self._catalog = list(entries)
        self._surface_index = surface_index
        # Match longer multi-word entity phrases before shorter sub-phrases
        self._sorted_surfaces = sorted(
            surface_index.keys(),
            key=lambda s: (-len(s.split()), -len(s), s),
        )

    def refresh(self, *, force: bool = False) -> tuple[bool, bool, str | None]:
        """
        Ensure the entity catalog is populated.

        Returns ``(cache_hit, degraded, error_message)``.
        """
        with self._lock:
            if not force and self._is_cache_valid():
                self.last_error = None
                return (True, False, None)

            if self._connection is None:
                if self._catalog:
                    self.last_error = None
                    return (True, False, None)
                err_msg = "No Neo4j connection configured for EntityResolver."
                self.last_error = err_msg
                return (False, True, err_msg)

            if getattr(self._connection, "is_closed", False):
                err_msg = "Neo4j connection is closed; skipped entity catalog refresh."
                self._catalog_stale = True
                self.last_error = err_msg
                return (bool(self._catalog), True, err_msg)

            if not force and (
                (
                    self._lifecycle_manager is not None
                    and self._lifecycle_manager.is_in_recovery_cooldown
                )
                or bool(getattr(self._connection, "is_in_recovery_cooldown", False))
            ):
                err_msg = (
                    (self._lifecycle_manager.last_error if self._lifecycle_manager is not None else None)
                    or "Neo4j database unavailable (recovery cooldown active); skipped entity catalog refresh."
                )
                self._catalog_stale = True
                self.last_error = err_msg
                return (bool(self._catalog), True, err_msg)

            try:
                with self._connection.read_session() as session:
                    rows = session.execute_read(lambda tx: tx.run(self.CATALOG_CYPHER).data())

                entries: list[EntityCatalogEntry] = []
                for row in rows:
                    ent_id = str(row.get("id") or "").strip()
                    name = str(row.get("name") or "").strip()
                    labels = [lbl for lbl in (row.get("labels") or []) if lbl in _DOMAIN_LABELS]
                    label = labels[0] if labels else "Entity"
                    norm = normalize_entity_surface(name)
                    if not ent_id or not norm:
                        continue
                    forms = tuple(sorted(_surface_variants(norm)))
                    entries.append(
                        EntityCatalogEntry(
                            entity_id=ent_id,
                            label=label,
                            name=name,
                            normalized_name=norm,
                            mention_count=max(1, int(row.get("mention_count") or 1)),
                            surface_forms=forms,
                        )
                    )

                self._build_index(entries)
                self._last_loaded_monotonic = time.monotonic()
                self._loaded_connection_epoch = (
                    self._lifecycle_manager.connection_epoch
                    if self._lifecycle_manager is not None
                    else None
                )
                self._catalog_stale = False
                self.last_error = None
                return (False, False, None)
            except Exception as exc:
                conn_settings = getattr(self._connection, "settings", None)
                err_msg = (
                    _sanitize_error_text(exc, conn_settings)
                    if conn_settings is not None
                    else str(exc)
                )
                self._catalog_stale = True
                self.last_error = err_msg
                logger.warning("EntityResolver failed to refresh catalog from Neo4j: %s", err_msg)
                # Degrade gracefully: keep stale cache if available rather than crashing retrieval
                return (bool(self._catalog), True, err_msg)

    def get_known_entity_names(self) -> set[str]:
        self.refresh()
        with self._lock:
            return {e.name for e in self._catalog}

    def resolve(self, query_text: str) -> EntityResolutionResult:
        """
        Resolve whole-word/phrase entity mentions from ``query_text`` against the cached catalog.

        Ambiguous surface forms (mapping to >1 distinct canonical entities) are preserved
        in ``ambiguous_entities`` without discarding valid candidates.
        """
        normalized_query = normalize_entity_surface(query_text)
        if not normalized_query:
            return EntityResolutionResult(
                resolved_names=(),
                resolved_entities=(),
                ambiguous_entities=(),
                cache_hit=True,
                degraded=False,
            )

        cache_hit, degraded, err = self.refresh()
        with self._lock:
            resolved_names: list[str] = []
            resolved_entities: list[dict[str, Any]] = []
            ambiguous_entities: list[dict[str, Any]] = []
            seen_entity_ids: set[str] = set()
            matched_spans: list[tuple[int, int]] = []

            for surface in self._sorted_surfaces:
                pattern = re.compile(rf"\b{re.escape(surface)}\b")
                match = pattern.search(normalized_query)
                if not match:
                    continue

                span = match.span()
                # Skip shorter phrase completely subsumed by an already-matched longer phrase
                if any(s <= span[0] and span[1] <= e for s, e in matched_spans):
                    continue
                matched_spans.append(span)

                candidates = self._surface_index.get(surface, [])
                if not candidates:
                    continue

                is_ambiguous = len(candidates) > 1
                if is_ambiguous:
                    ambiguous_entities.append(
                        {
                            "matched_phrase": surface,
                            "candidates": [c.to_dict() for c in candidates],
                            "resolution_status": "ambiguous_multiple_candidates",
                        }
                    )

                for cand in candidates:
                    if cand.entity_id not in seen_entity_ids:
                        seen_entity_ids.add(cand.entity_id)
                        resolved_names.append(cand.name)
                        ent_dict = cand.to_dict()
                        ent_dict["matched_phrase"] = surface
                        ent_dict["ambiguous"] = is_ambiguous
                        resolved_entities.append(ent_dict)

            return EntityResolutionResult(
                resolved_names=tuple(resolved_names),
                resolved_entities=tuple(resolved_entities),
                ambiguous_entities=tuple(ambiguous_entities),
                cache_hit=cache_hit,
                degraded=degraded,
                error=err,
            )
