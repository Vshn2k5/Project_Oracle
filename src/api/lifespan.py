"""
FastAPI Application Lifespan & Runtime Container (Stage 8).

Initializes and shares Settings, DatabaseLifecycleManager, CPU Embedder,
EntityResolver, KnowledgeGraphRepository, GraphReadService, and RetrievalPipeline.
Does NOT require remote Qwen / LLM infrastructure at startup and degrades
cleanly when Neo4j or embedding initialization fails.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from dataclasses import dataclass
import logging
from typing import Any

from fastapi import FastAPI

from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel, create_embedder
from src.ingestion.controlled import GraphReadService
from src.knowledge_graph.connection import DatabaseLifecycleManager, _sanitize_error_text
from src.knowledge_graph.repository import KnowledgeGraphRepository
from src.retrieval.entity_resolver import EntityResolver
from src.retrieval.pipeline import RetrievalPipeline

logger = logging.getLogger(__name__)


@dataclass
class OracleAppState:
    settings: Settings | None = None
    db_manager: DatabaseLifecycleManager | None = None
    embedder: EmbeddingModel | None = None
    entity_resolver: EntityResolver | None = None
    repository: KnowledgeGraphRepository | None = None
    graph_read_service: GraphReadService | None = None
    retrieval_pipeline: RetrievalPipeline | None = None
    startup_errors: dict[str, str] | None = None


def build_app_state(
    settings_override: Settings | None = None,
    *,
    embedder_override: EmbeddingModel | None = None,
) -> OracleAppState:
    errors: dict[str, str] = {}
    state = OracleAppState(startup_errors=errors)

    try:
        settings = settings_override or Settings.from_environment()
        state.settings = settings
    except Exception as exc:
        errors["settings"] = f"{type(exc).__name__}: {exc}"
        logger.error("Failed to load Settings at API startup: %s", exc)
        return state

    db_manager = DatabaseLifecycleManager(settings)
    state.db_manager = db_manager
    db_startup_failed = False
    try:
        db_manager.startup(verify=True)
    except Exception as exc:
        db_startup_failed = True
        errors["neo4j"] = f"{type(exc).__name__}: {_sanitize_error_text(exc, settings)}"
        logger.warning("API starting in degraded mode (Neo4j unavailable): %s", errors["neo4j"])

    # Always expose the lifecycle-managed proxy to long-lived services so
    # mid-run disconnect + recovery transparently switches to the replacement
    # driver without retaining stale raw connections.
    conn = db_manager.get_managed_connection()

    if conn is not None:
        state.repository = KnowledgeGraphRepository(conn, owns_connection=False)
        state.graph_read_service = GraphReadService(conn)
        state.entity_resolver = EntityResolver(
            conn,
            ttl_seconds=settings.entity_cache_ttl_seconds,
            lifecycle_manager=db_manager,
        )
        if not db_startup_failed:
            # Warm entity catalog only when initial Neo4j startup verification succeeded
            state.entity_resolver.refresh(force=False)

    try:
        state.embedder = embedder_override or create_embedder(settings)
        # Warm up CPU encoder once at startup so the first HTTP request avoids JIT/allocator overhead
        if embedder_override is None and state.embedder is not None:
            state.embedder.embed_text("flood risk")
    except Exception as exc:
        errors["embedder"] = f"{type(exc).__name__}: {exc}"
        logger.warning("API starting in degraded mode (Embedder unavailable): %s", exc)

    if conn is not None and state.embedder is not None:
        state.retrieval_pipeline = RetrievalPipeline(
            conn,
            settings,
            embedder=state.embedder,
            entity_resolver=state.entity_resolver,
        )

    return state


def create_lifespan(
    *,
    settings_override: Settings | None = None,
    embedder_override: EmbeddingModel | None = None,
):
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if getattr(app.state, "oracle", None) is None:
            app.state.oracle = build_app_state(
                settings_override=settings_override,
                embedder_override=embedder_override,
            )
        logger.info("Project Oracle FastAPI lifespan started (zero LLM dependency).")
        try:
            yield
        finally:
            oracle: OracleAppState | None = getattr(app.state, "oracle", None)
            if oracle is not None and oracle.db_manager is not None:
                oracle.db_manager.shutdown()
            logger.info("Project Oracle FastAPI lifespan shut down cleanly.")

    return lifespan
