"""Knowledge graph connection, schema, and repository layer for Project Oracle."""

from src.knowledge_graph.connection import (
    DatabaseConnectionError,
    DatabaseFailureCategory,
    DatabaseHealthStatus,
    DatabaseLifecycleManager,
    Neo4jConnection,
    create_neo4j_connection,
)
from src.knowledge_graph.repository import (
    DatabaseReadError,
    DatabaseWriteError,
    KnowledgeGraphRepository,
    KnowledgeGraphRepositoryError,
    NodeWriteResult,
    RelationshipWriteResult,
    create_repository,
)
from src.knowledge_graph.schema import (
    SCHEMA_STATEMENTS,
    SchemaApplicationError,
    SchemaApplyResult,
    SchemaStatement,
    apply_schema,
)

__all__ = [
    "DatabaseConnectionError",
    "DatabaseFailureCategory",
    "DatabaseHealthStatus",
    "DatabaseLifecycleManager",
    "Neo4jConnection",
    "create_neo4j_connection",
    "DatabaseReadError",
    "DatabaseWriteError",
    "KnowledgeGraphRepository",
    "KnowledgeGraphRepositoryError",
    "NodeWriteResult",
    "RelationshipWriteResult",
    "create_repository",
    "SCHEMA_STATEMENTS",
    "SchemaApplicationError",
    "SchemaApplyResult",
    "SchemaStatement",
    "apply_schema",
]
