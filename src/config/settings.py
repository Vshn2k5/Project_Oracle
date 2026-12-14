"""
Configuration management for Project Oracle.

Settings are created explicitly by the application rather than at import
time.  This allows tests and future API entry points to supply their own
configuration without environment-variable side effects.
"""

from dataclasses import dataclass, field
import logging
import os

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

    # LLM Configuration
    llm_provider: str = "google-genai"
    llm_model: str = "gemini-2.5-flash"
    llm_api_key: str | None = field(default=None, repr=False)
    llm_base_url: str | None = None
    llm_timeout_seconds: float = 180.0
    llm_max_retries: int = 2
    llm_enable_thinking: bool | None = None

    # Embedding Configuration
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    # Retrieval Fusion Configuration
    vector_weight: float = 0.5
    keyword_weight: float = 0.2
    graph_weight: float = 0.3

    def __post_init__(self) -> None:
        if self.llm_timeout_seconds <= 0:
            raise ConfigurationError(
                f"llm_timeout_seconds must be positive, got {self.llm_timeout_seconds}."
            )
        if self.llm_max_retries < 0:
            raise ConfigurationError(
                f"llm_max_retries must be non-negative, got {self.llm_max_retries}."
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
            llm_provider=os.getenv("LLM_PROVIDER", "google-genai").strip(),
            llm_model=os.getenv("LLM_MODEL", "gemini-2.5-flash").strip(),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip() or None,
            llm_base_url=os.getenv("LLM_BASE_URL", "").strip() or None,
            llm_timeout_seconds=_get_float_env("LLM_TIMEOUT_SECONDS", 180.0),
            llm_max_retries=_get_int_env("LLM_MAX_RETRIES", 2),
            llm_enable_thinking=_get_optional_bool_env("LLM_ENABLE_THINKING"),
            embedding_model=os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2").strip(),
            embedding_dimension=_get_int_env("EMBEDDING_DIMENSION", 384),
            vector_weight=_get_float_env("VECTOR_WEIGHT", 0.5),
            keyword_weight=_get_float_env("KEYWORD_WEIGHT", 0.2),
            graph_weight=_get_float_env("GRAPH_WEIGHT", 0.3),
        )