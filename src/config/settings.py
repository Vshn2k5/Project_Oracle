"""
Configuration management for Project Oracle.

Settings are created explicitly by the application rather than at import
time.  This allows tests and future API entry points to supply their own
configuration without environment-variable side effects.
"""

from dataclasses import dataclass, field
import logging
import math
import os
from urllib.parse import urlsplit

logger = logging.getLogger(__name__)


class ConfigurationError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def _get_required_env(name: str) -> str:
    """
    Read a required environment variable.

    Raises:
        ConfigurationError: If the variable is missing or empty.
    """
    value = os.getenv(name)

    if value is None or not value.strip():
        raise ConfigurationError(
            f"Required environment variable '{name}' is not configured."
        )

    return value.strip()


def _get_optional_bool_env(name: str) -> bool | None:
    """Parse an optional boolean environment variable."""
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return None
    normalized = raw.strip().lower()
    if normalized in ("true", "1", "yes"):
        return True
    if normalized in ("false", "0", "no"):
        return False
    raise ConfigurationError(
        f"Environment variable '{name}' must be a boolean ('true' or 'false'), got {raw!r}."
    )


def _get_float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(
            f"Environment variable '{name}' must be a valid number, got {raw!r}."
        ) from exc


def _get_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ConfigurationError(
            f"Environment variable '{name}' must be a valid integer, got {raw!r}."
        ) from exc


@dataclass(frozen=True, slots=True)
class Settings:
    """
    Central configuration for Project Oracle.

    Create with ``Settings.from_environment()`` to load values from
    environment variables, or construct directly for testing.
    """

    neo4j_uri: str
    neo4j_username: str
    neo4j_password: str = field(repr=False)
    neo4j_database: str = "neo4j"
    neo4j_connection_timeout_seconds: float = 10.0
    neo4j_connection_acquisition_timeout_seconds: float = 15.0
    neo4j_max_connection_pool_size: int = 50
    neo4j_max_connection_lifetime_seconds: int = 3600
    neo4j_connect_retries: int = 2
    neo4j_retry_backoff_seconds: float = 0.5
    neo4j_max_transaction_retry_time_seconds: float = 2.0
    neo4j_startup_deadline_seconds: float = 15.0
    neo4j_recovery_cooldown_seconds: float = 2.0

    # LLM & Execution Mode Configuration
    extraction_mode: str = "live"
    fixture_seed_path: str | None = None
    llm_provider: str = "google-genai"
    llm_model: str = "gemini-2.5-flash"
    llm_api_key: str | None = field(default=None, repr=False)
    llm_base_url: str | None = None
    llm_timeout_seconds: float = 180.0
    llm_max_retries: int = 2
    llm_enable_thinking: bool | None = None
    llm_model_revision: str | None = None
    llm_max_concurrent_requests: int = 1
    llm_max_model_len: int | None = None
    llm_structured_output_mode: str = "auto"
    llm_require_bounded_context: bool = False

    # Embedding Configuration
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384
    embedding_device: str = "cpu"
    embedding_normalize: bool = True

    # Retrieval Fusion & Relevance Configuration (Stage 8)
    vector_weight: float = 0.5
    keyword_weight: float = 0.2
    graph_weight: float = 0.3
    vector_score_threshold: float = 0.62
    keyword_score_threshold: float = 0.60
    entity_cache_ttl_seconds: float = 300.0
    graph_max_hops: int = 1
    graph_max_nodes: int = 50
    context_max_entities: int = 25
    context_max_relationships: int = 25
    context_max_claims: int = 15
    context_max_evidence: int = 15
    context_max_chars: int = 12000

    # Backend API Configuration (Stage 8)
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    api_cors_origins: str = (
        "http://localhost:3000,http://127.0.0.1:3000,"
        "http://localhost:5173,http://127.0.0.1:5173"
    )
    api_request_timeout_seconds: float = 30.0

    # Foundational Storage, Cache, and AuraDB Capacity Controls (Part B)
    extraction_cache_dir: str | None = None
    embedding_cache_dir: str | None = None
    auradb_max_nodes_quota: int = 200_000
    auradb_max_relationships_quota: int = 400_000
    auradb_max_storage_bytes: int = 1_073_741_824
    capacity_budget_utilization: float = 0.70
    capacity_max_batch_chunks: int = 50
    capacity_max_projected_batch_growth_nodes: int = 2000
    capacity_unknown_storage_policy: str = "warn"

    def __post_init__(self) -> None:
        if not self.neo4j_database or not self.neo4j_database.strip():
            raise ConfigurationError("neo4j_database cannot be empty.")
        if self.neo4j_connection_timeout_seconds <= 0:
            raise ConfigurationError(
                f"neo4j_connection_timeout_seconds must be positive, got {self.neo4j_connection_timeout_seconds}."
            )
        if self.neo4j_connection_acquisition_timeout_seconds <= 0:
            raise ConfigurationError(
                "neo4j_connection_acquisition_timeout_seconds must be positive, "
                f"got {self.neo4j_connection_acquisition_timeout_seconds}."
            )
        if self.neo4j_max_connection_pool_size <= 0:
            raise ConfigurationError(
                f"neo4j_max_connection_pool_size must be positive, got {self.neo4j_max_connection_pool_size}."
            )
        if self.neo4j_max_connection_lifetime_seconds <= 0:
            raise ConfigurationError(
                "neo4j_max_connection_lifetime_seconds must be positive, "
                f"got {self.neo4j_max_connection_lifetime_seconds}."
            )
        if self.neo4j_connect_retries < 0:
            raise ConfigurationError(
                f"neo4j_connect_retries must be non-negative, got {self.neo4j_connect_retries}."
            )
        if self.neo4j_retry_backoff_seconds < 0:
            raise ConfigurationError(
                f"neo4j_retry_backoff_seconds must be non-negative, got {self.neo4j_retry_backoff_seconds}."
            )
        import math as _math

        if (
            isinstance(self.neo4j_max_transaction_retry_time_seconds, bool)
            or not _math.isfinite(float(self.neo4j_max_transaction_retry_time_seconds))
            or self.neo4j_max_transaction_retry_time_seconds <= 0
        ):
            raise ConfigurationError(
                "neo4j_max_transaction_retry_time_seconds must be positive and finite, "
                f"got {self.neo4j_max_transaction_retry_time_seconds}."
            )
        if (
            isinstance(self.neo4j_startup_deadline_seconds, bool)
            or not _math.isfinite(float(self.neo4j_startup_deadline_seconds))
            or self.neo4j_startup_deadline_seconds <= 0
        ):
            raise ConfigurationError(
                "neo4j_startup_deadline_seconds must be positive and finite, "
                f"got {self.neo4j_startup_deadline_seconds}."
            )
        if (
            isinstance(self.neo4j_recovery_cooldown_seconds, bool)
            or not _math.isfinite(float(self.neo4j_recovery_cooldown_seconds))
            or self.neo4j_recovery_cooldown_seconds < 0
        ):
            raise ConfigurationError(
                "neo4j_recovery_cooldown_seconds must be non-negative and finite, "
                f"got {self.neo4j_recovery_cooldown_seconds}."
            )

        normalized_mode = (self.extraction_mode or "").strip().lower()
        if normalized_mode not in ("live", "fixture_replay"):
            raise ConfigurationError(
                f"extraction_mode must be 'live' or 'fixture_replay', got {self.extraction_mode!r}."
            )
        normalized_provider = (self.llm_provider or "").strip().lower()
        if normalized_provider == "fixture_replay" and normalized_mode != "fixture_replay":
            raise ConfigurationError(
                "llm_provider='fixture_replay' cannot be enabled in live mode; "
                "explicitly set extraction_mode='fixture_replay'."
            )
        if normalized_mode == "fixture_replay" and (
            not self.fixture_seed_path or not self.fixture_seed_path.strip()
        ):
            raise ConfigurationError(
                "fixture_seed_path must be configured when extraction_mode='fixture_replay'."
            )

        if (
            isinstance(self.llm_timeout_seconds, bool)
            or not _math.isfinite(float(self.llm_timeout_seconds))
            or self.llm_timeout_seconds <= 0
        ):
            raise ConfigurationError(
                f"llm_timeout_seconds must be positive and finite, got {self.llm_timeout_seconds}."
            )
        if isinstance(self.llm_max_retries, bool) or self.llm_max_retries < 0:
            raise ConfigurationError(
                f"llm_max_retries must be non-negative, got {self.llm_max_retries}."
            )
        if not isinstance(self.llm_require_bounded_context, bool):
            raise ConfigurationError(
                f"llm_require_bounded_context must be a boolean, got {self.llm_require_bounded_context!r}."
            )
        if self.llm_base_url is not None:
            raw_url = self.llm_base_url
            if any(ord(ch) < 32 for ch in raw_url) or not raw_url.strip() or any(ch.isspace() for ch in raw_url.strip()):
                raise ConfigurationError(
                    "llm_base_url must be a valid non-empty http:// or https:// URL without whitespace or control characters."
                )
            try:
                parsed_url = urlsplit(raw_url.strip())
                port_val = parsed_url.port
            except ValueError as exc:
                raise ConfigurationError(
                    "llm_base_url contains an invalid host or port specification."
                ) from exc
            if (
                parsed_url.scheme.lower() not in ("http", "https")
                or not parsed_url.hostname
                or parsed_url.query
                or parsed_url.fragment
                or (port_val is not None and not (1 <= port_val <= 65535))
            ):
                raise ConfigurationError(
                    "llm_base_url must be a valid http:// or https:// URL with a valid hostname and port (1..65535)."
                )
        if isinstance(self.llm_max_concurrent_requests, bool) or self.llm_max_concurrent_requests < 1:
            raise ConfigurationError(
                f"llm_max_concurrent_requests must be >= 1, got {self.llm_max_concurrent_requests}."
            )
        if self.llm_max_model_len is not None and (
            isinstance(self.llm_max_model_len, bool) or self.llm_max_model_len <= 0
        ):
            raise ConfigurationError(
                f"llm_max_model_len must be positive when configured, got {self.llm_max_model_len}."
            )
        valid_structured_modes = ("auto", "structured_outputs", "response_format", "none")
        if (self.llm_structured_output_mode or "").strip().lower() not in valid_structured_modes:
            raise ConfigurationError(
                "llm_structured_output_mode must be one of "
                f"{valid_structured_modes}, got {self.llm_structured_output_mode!r}."
            )
        if self.llm_model_revision is not None and not self.llm_model_revision.strip():
            raise ConfigurationError("llm_model_revision cannot be whitespace-only; use None instead.")
        if self.embedding_dimension <= 0:
            raise ConfigurationError(
                f"embedding_dimension must be positive, got {self.embedding_dimension}."
            )
        if not self.embedding_device or not self.embedding_device.strip():
            raise ConfigurationError("embedding_device cannot be empty.")
        if not (
            not isinstance(self.vector_score_threshold, bool)
            and math.isfinite(self.vector_score_threshold)
            and 0.0 <= self.vector_score_threshold <= 1.0
        ):
            raise ConfigurationError(
                f"vector_score_threshold must be between 0.0 and 1.0, got {self.vector_score_threshold}."
            )
        if (
            isinstance(self.keyword_score_threshold, bool)
            or not math.isfinite(self.keyword_score_threshold)
            or self.keyword_score_threshold < 0.0
        ):
            raise ConfigurationError(
                f"keyword_score_threshold must be non-negative, got {self.keyword_score_threshold}."
            )
        for weight_name, weight_val in (
            ("vector_weight", self.vector_weight),
            ("keyword_weight", self.keyword_weight),
            ("graph_weight", self.graph_weight),
        ):
            if (
                isinstance(weight_val, bool)
                or not isinstance(weight_val, (int, float))
                or not math.isfinite(weight_val)
                or weight_val < 0.0
            ):
                raise ConfigurationError(
                    f"{weight_name} must be a finite non-negative number, got {weight_val!r}."
                )
        weight_sum = self.vector_weight + self.keyword_weight + self.graph_weight
        if weight_sum <= 0.0:
            raise ConfigurationError("At least one retrieval channel weight must be positive.")
        if not math.isclose(weight_sum, 1.0, rel_tol=0.0, abs_tol=1e-6):
            raise ConfigurationError(
                f"Retrieval channel weights must sum to 1.0 (±1e-6), got {weight_sum:.6f}."
            )
        if self.entity_cache_ttl_seconds < 0.0:
            raise ConfigurationError(
                f"entity_cache_ttl_seconds must be non-negative, got {self.entity_cache_ttl_seconds}."
            )
        if self.graph_max_hops not in (1, 2):
            raise ConfigurationError(
                f"graph_max_hops must be 1 or 2, got {self.graph_max_hops}."
            )
        if self.graph_max_nodes <= 0:
            raise ConfigurationError(
                f"graph_max_nodes must be positive, got {self.graph_max_nodes}."
            )
        if self.api_port <= 0 or self.api_port > 65535:
            raise ConfigurationError(
                f"api_port must be between 1 and 65535, got {self.api_port}."
            )
        if self.api_request_timeout_seconds <= 0:
            raise ConfigurationError(
                f"api_request_timeout_seconds must be positive, got {self.api_request_timeout_seconds}."
            )
        if self.auradb_max_nodes_quota <= 0 or self.auradb_max_relationships_quota <= 0:
            raise ConfigurationError("AuraDB node and relationship quotas must be positive.")
        if self.auradb_max_storage_bytes <= 0:
            raise ConfigurationError("auradb_max_storage_bytes must be positive.")
        if not (0.0 < self.capacity_budget_utilization <= 1.0):
            raise ConfigurationError(
                f"capacity_budget_utilization must be in (0.0, 1.0], got {self.capacity_budget_utilization}."
            )
        if self.capacity_max_batch_chunks <= 0 or self.capacity_max_projected_batch_growth_nodes <= 0:
            raise ConfigurationError("Capacity batch bounds must be positive.")
        if (self.capacity_unknown_storage_policy or "").strip().lower() not in ("warn", "block"):
            raise ConfigurationError(
                "capacity_unknown_storage_policy must be 'warn' or 'block'."
            )

    @classmethod
    def from_environment(cls) -> "Settings":
        """
        Build the application configuration from environment variables.

        Calls ``load_dotenv()`` to pick up a ``.env`` file if present.

        Raises:
            ConfigurationError: If a required variable is missing or invalid.
        """
        from dotenv import load_dotenv

        load_dotenv()

        logger.info("Loading Project Oracle configuration from environment.")

        return cls(
            neo4j_uri=_get_required_env("NEO4J_URI"),
            neo4j_username=_get_required_env("NEO4J_USERNAME"),
            neo4j_password=_get_required_env("NEO4J_PASSWORD"),
            neo4j_database=os.getenv("NEO4J_DATABASE", "neo4j").strip(),
            neo4j_connection_timeout_seconds=_get_float_env(
                "NEO4J_CONNECTION_TIMEOUT_SECONDS", 10.0
            ),
            neo4j_connection_acquisition_timeout_seconds=_get_float_env(
                "NEO4J_CONNECTION_ACQUISITION_TIMEOUT_SECONDS", 15.0
            ),
            neo4j_max_connection_pool_size=_get_int_env(
                "NEO4J_MAX_CONNECTION_POOL_SIZE", 50
            ),
            neo4j_max_connection_lifetime_seconds=_get_int_env(
                "NEO4J_MAX_CONNECTION_LIFETIME_SECONDS", 3600
            ),
            neo4j_connect_retries=_get_int_env("NEO4J_CONNECT_RETRIES", 2),
            neo4j_retry_backoff_seconds=_get_float_env(
                "NEO4J_RETRY_BACKOFF_SECONDS", 0.5
            ),
            neo4j_max_transaction_retry_time_seconds=_get_float_env(
                "NEO4J_MAX_TRANSACTION_RETRY_TIME_SECONDS", 2.0
            ),
            neo4j_startup_deadline_seconds=_get_float_env(
                "NEO4J_STARTUP_DEADLINE_SECONDS", 15.0
            ),
            neo4j_recovery_cooldown_seconds=_get_float_env(
                "NEO4J_RECOVERY_COOLDOWN_SECONDS", 2.0
            ),
            extraction_mode=os.getenv("EXTRACTION_MODE", "live").strip().lower(),
            fixture_seed_path=os.getenv("FIXTURE_SEED_PATH", "").strip() or None,
            llm_provider=os.getenv("LLM_PROVIDER", "google-genai").strip(),
            llm_model=os.getenv("LLM_MODEL", "gemini-2.5-flash").strip(),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip() or None,
            llm_base_url=os.getenv("LLM_BASE_URL", "").strip() or None,
            llm_timeout_seconds=_get_float_env("LLM_TIMEOUT_SECONDS", 180.0),
            llm_max_retries=_get_int_env("LLM_MAX_RETRIES", 2),
            llm_enable_thinking=_get_optional_bool_env("LLM_ENABLE_THINKING"),
            llm_model_revision=os.getenv("LLM_MODEL_REVISION", "").strip() or None,
            llm_max_concurrent_requests=_get_int_env("LLM_MAX_CONCURRENT_REQUESTS", 1),
            llm_max_model_len=(
                _get_int_env("LLM_MAX_MODEL_LEN", 0)
                if os.getenv("LLM_MAX_MODEL_LEN", "").strip()
                else None
            ),
            llm_structured_output_mode=(
                os.getenv("LLM_STRUCTURED_OUTPUT_MODE", "auto").strip().lower() or "auto"
            ),
            llm_require_bounded_context=(
                False
                if (bounded := _get_optional_bool_env("LLM_REQUIRE_BOUNDED_CONTEXT")) is None
                else bounded
            ),
            embedding_model=os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2").strip(),
            embedding_dimension=_get_int_env("EMBEDDING_DIMENSION", 384),
            embedding_device=os.getenv("EMBEDDING_DEVICE", "cpu").strip() or "cpu",
            embedding_normalize=(
                True
                if (norm := _get_optional_bool_env("EMBEDDING_NORMALIZE")) is None
                else norm
            ),
            vector_weight=_get_float_env("VECTOR_WEIGHT", 0.5),
            keyword_weight=_get_float_env("KEYWORD_WEIGHT", 0.2),
            graph_weight=_get_float_env("GRAPH_WEIGHT", 0.3),
            vector_score_threshold=_get_float_env("VECTOR_SCORE_THRESHOLD", 0.62),
            keyword_score_threshold=_get_float_env("KEYWORD_SCORE_THRESHOLD", 0.60),
            entity_cache_ttl_seconds=_get_float_env("ENTITY_CACHE_TTL_SECONDS", 300.0),
            graph_max_hops=_get_int_env("GRAPH_MAX_HOPS", 1),
            graph_max_nodes=_get_int_env("GRAPH_MAX_NODES", 50),
            context_max_entities=_get_int_env("CONTEXT_MAX_ENTITIES", 25),
            context_max_relationships=_get_int_env("CONTEXT_MAX_RELATIONSHIPS", 25),
            context_max_claims=_get_int_env("CONTEXT_MAX_CLAIMS", 15),
            context_max_evidence=_get_int_env("CONTEXT_MAX_EVIDENCE", 15),
            context_max_chars=_get_int_env("CONTEXT_MAX_CHARS", 12000),
            api_host=os.getenv("API_HOST", "127.0.0.1").strip() or "127.0.0.1",
            api_port=_get_int_env("API_PORT", 8000),
            api_cors_origins=os.getenv(
                "API_CORS_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173",
            ).strip(),
            api_request_timeout_seconds=_get_float_env("API_REQUEST_TIMEOUT_SECONDS", 30.0),
            extraction_cache_dir=os.getenv("EXTRACTION_CACHE_DIR", "").strip() or None,
            embedding_cache_dir=os.getenv("EMBEDDING_CACHE_DIR", "").strip() or None,
            auradb_max_nodes_quota=_get_int_env("AURADB_MAX_NODES_QUOTA", 200_000),
            auradb_max_relationships_quota=_get_int_env("AURADB_MAX_RELATIONSHIPS_QUOTA", 400_000),
            auradb_max_storage_bytes=_get_int_env("AURADB_MAX_STORAGE_BYTES", 1_073_741_824),
            capacity_budget_utilization=_get_float_env("CAPACITY_BUDGET_UTILIZATION", 0.70),
            capacity_max_batch_chunks=_get_int_env("CAPACITY_MAX_BATCH_CHUNKS", 50),
            capacity_max_projected_batch_growth_nodes=_get_int_env(
                "CAPACITY_MAX_PROJECTED_BATCH_GROWTH_NODES", 2000
            ),
            capacity_unknown_storage_policy=(
                os.getenv("CAPACITY_UNKNOWN_STORAGE_POLICY", "warn").strip().lower() or "warn"
            ),
        )