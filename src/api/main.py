"""
FastAPI Application Factory for Project Oracle (Stage 8).

Run locally (without Neo4j Desktop or remote LLM):
    .\\.venv\\Scripts\\python.exe -m uvicorn src.api.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import logging
import os

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.api.lifespan import create_lifespan
from src.api.routes import dashboard, documents, evidence, graph, health, retrieval
from src.config.settings import Settings
from src.embeddings.embedder import EmbeddingModel

logger = logging.getLogger(__name__)


def _parse_cors_origins(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app(
    *,
    settings: Settings | None = None,
    embedder: EmbeddingModel | None = None,
    cors_origins: list[str] | None = None,
) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    resolved_origins = cors_origins
    if resolved_origins is None:
        if settings is not None:
            resolved_origins = _parse_cors_origins(settings.api_cors_origins)
        else:
            resolved_origins = _parse_cors_origins(os.getenv("API_CORS_ORIGINS"))

    application = FastAPI(
        title="Project Oracle API",
        description=(
            "Neuro-symbolic urban flood GraphRAG retrieval and evidence provenance API "
            "(AuraDB + CPU Embeddings; remote LLM inference currently frozen)."
        ),
        version="0.8.0",
        lifespan=create_lifespan(
            settings_override=settings,
            embedder_override=embedder,
        ),
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "Accept"],
    )

    @application.exception_handler(Exception)
    async def _sanitized_unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.error("Unhandled backend exception on %s: %s", request.url.path, type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal backend error."},
        )

    prefix = "/api/v1"
    application.include_router(health.router, prefix=prefix)
    application.include_router(dashboard.router, prefix=prefix)
    application.include_router(documents.router, prefix=prefix)
    application.include_router(graph.router, prefix=prefix)
    application.include_router(retrieval.router, prefix=prefix)
    application.include_router(evidence.router, prefix=prefix)

    return application


app = create_app()
